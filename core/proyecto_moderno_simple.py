# SPDX-License-Identifier: GPL-3.0-or-later
"""Importación económica parcial de presupuestos modernos simples, 12/0 y 12/10.

Importa el pie ordinario cuando está contrastado; no importa certificaciones
ni catálogo residual editable. Exige
confirmación explícita de ese alcance y conserva el original íntegro.
"""
from dataclasses import dataclass
from decimal import Decimal as D
import hashlib
import json

from core.indice_conceptos_moderno import leer_indice_conceptos
from core.campos_conceptos_modernos import leer_campos_conceptos
from core.proyeccion_presupuesto_simple_moderno import proyectar_presupuesto_simple, _r2
from core.detalle_presupuesto_simple_moderno import leer_detalle_simple
from core.proyeccion_revision_10 import proyectar_arlegui
from core.textos_modernos import leer_textos_modernos
from core.rtf_texto_moderno import extraer_texto_rtf
from core.inventario_fases_f12 import inventariar_fases_f12
from core.pie_nativo_moderno import PieNativo, leer_pie_nativo, calcular_pie_nativo, configurar_pie_nativo


@dataclass(frozen=True)
class VistaPreviaModerna:
    original: bytes
    sha256: str
    raiz: bytes
    revision: int
    pem: D
    capitulos: int
    partidas: int
    mediciones: int
    cantidades_ausentes: int
    conceptos_residuales: int
    alcance: str = 'presupuesto_textos_mediciones_sin_pie_ni_certificaciones'
    pie: PieNativo | None = None


def _modelo(datos, raiz):
    i=leer_indice_conceptos(datos)
    if (i.familia,i.revision)==(12,0):
        p=proyectar_presupuesto_simple(datos,raiz=raiz)
        ms,ts=leer_detalle_simple(datos,p)
    elif (i.familia,i.revision)==(12,10):
        p,ms=proyectar_arlegui(datos,raiz=raiz)
        ts={k:extraer_texto_rtf(v) for k,v in leer_textos_modernos(datos).items()}
    else:
        raise ValueError('Variante fuera del alcance editable simple.')
    inventario=inventariar_fases_f12(datos)
    if inventario.relaciones_clase_2:
        raise ValueError('Hay posibles certificaciones: utilice revisión del archivo.')
    cs={c.codigo:c for c in leer_campos_conceptos(datos)}
    pie=leer_pie_nativo(datos)
    calcular_pie_nativo(p.declarado,pie)
    v=VistaPreviaModerna(datos,hashlib.sha256(datos).hexdigest(),raiz,i.revision,p.declarado,
        sum(f.titulo for f in p.filas),sum(not f.titulo for f in p.filas),
        sum(map(len,ms.values())),sum(not f.titulo and f.cantidad_nativa is None for f in p.filas),
        len(p.conceptos_fuera_de_raiz),'presupuesto_textos_mediciones_pie_ordinario_sin_certificaciones',pie)
    return v,p,ms,ts,cs


def preparar_proyecto_moderno(datos, *, raiz):
    return _modelo(datos,raiz)[0]


def importar_proyecto_moderno(conn,v,*,confirmar=False,moneda):
    from core import database as db
    from core.config import MONEDAS
    if confirmar is not True:
        raise ValueError('Confirme la importación parcial sin certificaciones ni catálogo residual editable.')
    if moneda not in MONEDAS:
        raise ValueError('Moneda no reconocida.')
    if db.get_decimales_ppto()!=2 or db.get_decimales_metrado()!=2:
        raise ValueError('La precisión activa debe ser de dos decimales; no se modifica automáticamente.')
    nuevo,p,ms,ts,cs=_modelo(v.original,v.raiz)
    if nuevo!=v:raise ValueError('Vista previa alterada.')
    def txt(x):
        return x.decode('cp1252') if isinstance(x,bytes) else x or ''
    def dec(x):
        return _r2(D(str(x)))
    conn.execute('SAVEPOINT importar_moderno')
    try:
        # Crear el proyecto sin pie hasta conciliar las partidas.
        proyecto=conn.execute("""INSERT INTO proyectos(nombre,moneda,gf_pct,utilidad_pct,igv_pct)
            VALUES (?,?,0,0,0)""",(txt(cs[v.raiz].resumen) or txt(v.raiz),moneda)).lastrowid
        esperados={}; traza=[]; detalles={}
        for f in p.filas:
            c=cs[f.codigo]
            item='.'.join(str(i).zfill(3) for i in f.ruta)
            pid=conn.execute("""INSERT INTO partidas
                (proyecto_id,item,descripcion,unidad,metrado,precio_unitario,nivel,es_titulo,especificaciones)
                VALUES (?,?,?,?,?,?,?,?,?)""",(proyecto,item,txt(c.resumen) or txt(f.codigo),
                '' if f.titulo else txt(c.unidad),0 if f.titulo else float(f.cantidad_proyectada),
                0 if f.titulo else float(f.precio_proyectado),len(f.ruta),int(f.titulo),ts.get(f.codigo,''))).lastrowid
            esperados[pid]=f.importe
            lineas=ms.get((f.padre,f.codigo),()) if not f.titulo else ()
            vals=[(None,j,l.comentario or '',None,
                None if l.dimensiones[0] is None else float(l.dimensiones[0]),None,
                *[None if x is None else float(x) for x in l.dimensiones[1:]],float(l.parcial))
                for j,l in enumerate(lineas)]
            ids=db.guardar_filas_metrado(conn,pid,vals) if vals else []
            detalles[pid]=tuple((i,*x[1:]) for i,x in zip(ids,vals))
            traza.append({'id':pid,'ruta':f.ruta,'codigo':f.codigo.hex(),'padre':f.padre.hex(),
                'cantidad_nativa':None if f.cantidad_nativa is None else str(f.cantidad_nativa),
                'precio_nativo':None if f.precio_nativo is None else str(f.precio_nativo),
                'mediciones':[(i,l.identificador) for i,l in zip(ids,lineas)]})
        filas,tot=db.calcular_totales(proyecto,conn=conn)
        if {f['partida']['id']:dec(f['total']) for f in filas}!=esperados or dec(tot['cd'])!=v.pem or dec(tot['total'])!=v.pem:
            raise ValueError('El motor de destino no conserva los importes.')
        for pid,ls in detalles.items():
            reales=tuple(tuple(r) for r in conn.execute("""SELECT id,orden,descripcion,n_estructuras,n_elementos,
                area,largo,ancho,alto,parcial FROM metrados_detalle WHERE partida_id=? ORDER BY orden""",(pid,)))
            if reales!=ls:raise ValueError('Medición persistida diferente.')
        pie_importado=configurar_pie_nativo(conn,proyecto,v.pem,v.pie,confirmar=True) if v.pie is not None else None
        conn.execute("""CREATE TABLE IF NOT EXISTS proyectos_nativos_modernos (
            proyecto_id INTEGER PRIMARY KEY REFERENCES proyectos(id) ON DELETE CASCADE,
            original BLOB NOT NULL, sha256 TEXT NOT NULL, mapa_json TEXT NOT NULL)""")
        modelo={'version':2,'raiz':v.raiz.hex(),'revision':v.revision,'alcance':v.alcance,
            'pie_nativo_importado':pie_importado is not None,'certificaciones_activas_importadas':False,
            'pie_origen':None if v.pie is None else {k:None if val is None else str(val) for k,val in vars(v.pie).items()},
            'conceptos_residuales':[k.hex() for k in p.conceptos_fuera_de_raiz],'partidas':traza}
        conn.execute('INSERT INTO proyectos_nativos_modernos VALUES (?,?,?,?)',
            (proyecto,v.original,v.sha256,json.dumps(modelo,ensure_ascii=True,sort_keys=True)))
        if recuperar_fuente_moderno(conn,proyecto)!=(v.original,modelo):
            # Las tuplas se normalizan al serializar JSON.
            original,mapa=recuperar_fuente_moderno(conn,proyecto)
            if original!=v.original or mapa!=json.loads(json.dumps(modelo)):
                raise ValueError('Fuente archivada diferente.')
        conn.execute('RELEASE importar_moderno')
        return {'proyecto_id':proyecto,'pem':str(v.pem),'partidas':v.partidas,'capitulos':v.capitulos,
            'mediciones':v.mediciones,'alcance':v.alcance,'total':str(pie_importado.total if pie_importado is not None else v.pem)}
    except BaseException:
        conn.execute('ROLLBACK TO importar_moderno')
        conn.execute('RELEASE importar_moderno')
        raise


def recuperar_fuente_moderno(conn,proyecto):
    r=conn.execute('SELECT original,sha256,mapa_json FROM proyectos_nativos_modernos WHERE proyecto_id=?',(proyecto,)).fetchone()
    if r is None or hashlib.sha256(r[0]).hexdigest()!=r[1]:
        raise ValueError('Fuente inexistente o alterada.')
    m=json.loads(r[2])
    if m.get('version') not in (1,2) or type(m.get('pie_nativo_importado')) is not bool or m.get('certificaciones_activas_importadas') is not False:
        raise ValueError('Mapa de procedencia incompatible.')
    if m['version']==1 and m['pie_nativo_importado']:
        raise ValueError('Mapa de procedencia incompatible.')
    if m['version']==2 and m['pie_nativo_importado']!=(m.get('pie_origen') is not None):
        raise ValueError('Procedencia del pie incoherente.')
    return r[0],m
