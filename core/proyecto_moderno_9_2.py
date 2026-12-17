# SPDX-License-Identifier: GPL-3.0-or-later
"""Importación económica parcial 12/9 y 10/2.

Solo activa ACU planos con regla de cálculo representable. Las demás
líneas se archivan íntegras con su motivo de exclusión. Las cantidades y
precios ausentes no se transforman en datos nativos. No importa periodos
de certificación ni mediciones activas. No se expone aún en la interfaz.
"""
from collections import defaultdict
from dataclasses import dataclass, asdict
from decimal import Decimal as D
import hashlib
import json
from core.proyeccion_revision_9_2 import proyectar_revision_9_2
from core.descompuestos_revision_9_2 import leer_acus_revision_9_2
from core.proyeccion_derribo_moderno import red
from core.campos_conceptos_modernos import leer_campos_conceptos
from core.pie_nativo_moderno import PieNativo, leer_pie_nativo, calcular_pie_nativo, configurar_pie_nativo


def _jsonable(x):
    if isinstance(x,bytes):return x.hex()
    if isinstance(x,D):return str(x)
    if isinstance(x,dict):return {k:_jsonable(v) for k,v in x.items()}
    if isinstance(x,(tuple,list)):return [_jsonable(v) for v in x]
    return x


def motivos_acu(g):
    """Prueba de representabilidad, no solamente de igualdad inicial."""
    motivos=set()
    if g.estado!='conciliado':motivos.add(g.estado)
    if g.declarado is None:motivos.add('precio_grupo_ausente')
    if not g.lineas:motivos.add('vacio')
    if len({x.codigo for x in g.lineas})!=len(g.lineas):motivos.add('recurso_repetido')
    acumulado=D(0)
    for x in g.lineas:
        if x.auxiliar:motivos.add('auxiliar_anidado')
        if x.cantidad_nativa is None or x.precio_nativo is None:motivos.add('dato_ausente')
        if x.requiere_revision:motivos.add('regla_no_contrastada')
        if x.diferencia_redondeo:motivos.add('redondeo_porcentual')
        if x.porcentaje:
            # %prev se aplica a TODOS los anteriores. Una máscara que
            # coincide casualmente en importe no acredita esa semántica.
            if not x.codigo.startswith(b'%') or x.base_observada!=acumulado:
                motivos.add('base_porcentual_no_equivalente')
            if x.precio_nativo is not None and x.precio_nativo!=red(x.precio_nativo,2):
                motivos.add('precision_tasa')
        else:
            if x.clase not in (5,6,7,8):motivos.add('clase_no_contrastada')
            if x.unidad is None or not x.unidad or x.unidad.startswith(b'%'):
                motivos.add('unidad_no_contrastada')
        acumulado+=x.parcial
    return tuple(sorted(motivos))


@dataclass(frozen=True)
class VistaPrevia92:
    original: bytes
    sha256: str
    raiz: bytes
    familia: int
    revision: int
    pem: D
    pie: PieNativo
    capitulos: int
    partidas: int
    acu_editables: tuple[bytes,...]
    acu_archivados: tuple[tuple[bytes,tuple[str,...]],...]
    conceptos_residuales: int
    ausencias_presupuesto: int
    alcance: str='presupuesto_pie_y_acu_parciales_sin_certificaciones_ni_mediciones'


def _modelo(datos,raiz):
    j=proyectar_revision_9_2(datos,raiz=raiz)
    p=j.presupuesto
    grupos=leer_acus_revision_9_2(datos,raiz=raiz)
    cs={c.codigo:c for c in leer_campos_conceptos(datos)}
    pie=leer_pie_nativo(datos)
    calcular_pie_nativo(p.declarado,pie)
    con_partida=set(j.con_descompuesto)
    activos=[];archivados=[]
    for g in grupos:
        m=set(motivos_acu(g))
        if g.codigo not in con_partida:m.add('auxiliar_sin_partida')
        if m:archivados.append((g.codigo,tuple(sorted(m))))
        else:activos.append(g.codigo)
    v=VistaPrevia92(datos,hashlib.sha256(datos).hexdigest(),raiz,j.familia,j.revision,p.declarado,pie,
        sum(f.titulo for f in p.filas),sum(not f.titulo for f in p.filas),
        tuple(activos),tuple(archivados),len(p.conceptos_fuera_de_raiz),
        sum(f.cantidad_nativa is None or f.precio_nativo is None for f in p.filas))
    return v,j,grupos,cs


def preparar_proyecto_92(datos,*,raiz):
    return _modelo(datos,raiz)[0]


def importar_proyecto_92(conn,v,*,moneda,confirmar=False,aceptar_acu_parciales=False):
    from core import database as db
    from core.config import MONEDAS
    if confirmar is not True or aceptar_acu_parciales is not True:
        raise ValueError('Confirme alcance parcial, clasificación provisional y ACU no convertidos.')
    if moneda not in MONEDAS:raise ValueError('Moneda no reconocida.')
    if (db.get_decimales_ppto()!=2 or db.get_decimales_metrado()!=3 or
            any(db.get_decimales_cant_acu(t)!=3 for t in ('MO','EQ','MAT','SC'))):
        raise ValueError('Precisión activa incompatible.')
    nuevo,j,grupos,cs=_modelo(v.original,v.raiz)
    if nuevo!=v:raise ValueError('Vista previa alterada.')
    p=j.presupuesto;editables=set(v.acu_editables)
    def txt(x):return x.decode('cp1252') if isinstance(x,bytes) else x or ''
    def r2(x):return red(D(str(x)),2)
    conn.execute('SAVEPOINT importar_92')
    try:
        pid=conn.execute("""INSERT INTO proyectos(nombre,moneda,gf_pct,utilidad_pct,igv_pct)
            VALUES (?,?,0,0,0)""",(txt(cs[p.raiz].resumen) or txt(p.raiz),moneda)).lastrowid
        ids=defaultdict(list);esperados={};traza=[];recursos={};acu_map={}
        for f,r in zip(p.filas,j.relaciones):
            if (f.ruta,f.codigo,f.padre)!=(r.ruta,r.hijo,r.padre):
                raise ValueError('Traza jerárquica incompatible.')
            c=cs[f.codigo]
            i=conn.execute("""INSERT INTO partidas
                (proyecto_id,item,descripcion,unidad,metrado,precio_unitario,nivel,es_titulo)
                VALUES (?,?,?,?,?,?,?,?)""",(pid,'.'.join(str(n).zfill(3) for n in f.ruta),
                txt(c.resumen) or txt(f.codigo),'' if f.titulo else txt(c.unidad),
                0 if f.titulo else float(f.cantidad_proyectada),0 if f.titulo else float(f.precio_proyectado),
                len(f.ruta),int(f.titulo))).lastrowid
            if not f.titulo:ids[f.codigo].append(i)
            esperados[i]=f.importe
            traza.append({'id':i,'codigo':f.codigo.hex(),'padre':f.padre.hex(),'ruta':f.ruta,
                'cantidad_nativa':_jsonable(f.cantidad_nativa),'precio_nativo':_jsonable(f.precio_nativo),
                'relacion':_jsonable(asdict(r)),'acu_editable':not f.titulo and f.codigo in editables})
        for g in grupos:
            if g.codigo not in editables:continue
            for i in ids[g.codigo]:
                lines=[]
                for orden,x in enumerate(g.lineas):
                    c=cs[x.codigo]
                    unidad='%prev' if x.porcentaje else txt(x.unidad)
                    tipo='MO' if x.clase==6 else 'EQ' if x.clase==7 else 'MAT'
                    key=(x.codigo,unidad,tipo)
                    if key not in recursos:
                        codigo=txt(x.codigo);candidato=codigo;sufijo=0
                        while conn.execute('SELECT 1 FROM recursos WHERE codigo=?',(candidato,)).fetchone():
                            sufijo+=1;candidato=f'{codigo}-N{sufijo}'
                        recursos[key]=conn.execute("""INSERT INTO recursos(codigo,descripcion,tipo,unidad,precio)
                            VALUES (?,?,?,?,?)""",(candidato,txt(c.resumen) or codigo,tipo,unidad,
                            float(red(x.precio_nativo,2)))).lastrowid
                    cantidad=red(x.precio_nativo,2) if x.porcentaje else red(x.cantidad_nativa,3)
                    aid=conn.execute("""INSERT INTO acu_items(partida_id,recurso_id,cantidad,precio,orden)
                        VALUES (?,?,?,?,?)""",(i,recursos[key],float(cantidad),float(red(x.precio_nativo,2)),orden)).lastrowid
                    lines.append((aid,x))
                if r2(db._recalcular_pu(conn,i))!=red(g.declarado,2):
                    raise ValueError('PU de destino diferente: '+repr(g.codigo))
                reales,_=db.get_acu_items(conn,i);por_id={a['id']:a for a in reales}
                if len(reales)!=len(lines) or any(r2(por_id[k]['parcial'])!=x.parcial for k,x in lines):
                    raise ValueError('Parciales de destino diferentes: '+repr(g.codigo))
                acu_map[str(i)]=[{'id':k,'codigo':x.codigo.hex(),'parcial':str(x.parcial)} for k,x in lines]
        filas,tot=db.calcular_totales(pid,conn=conn)
        if {f['partida']['id']:r2(f['total']) for f in filas}!=esperados or r2(tot['cd'])!=v.pem:
            raise ValueError('Presupuesto de destino diferente.')
        pie=configurar_pie_nativo(conn,pid,v.pem,v.pie,confirmar=True)
        conn.execute("""CREATE TABLE IF NOT EXISTS proyectos_nativos_modernos (
            proyecto_id INTEGER PRIMARY KEY REFERENCES proyectos(id) ON DELETE CASCADE,
            original BLOB NOT NULL, sha256 TEXT NOT NULL, mapa_json TEXT NOT NULL)""")
        modelo={'version':2,'familia':v.familia,'revision':v.revision,'raiz':v.raiz.hex(),
            'alcance':v.alcance,'pie_nativo_importado':True,'certificaciones_activas_importadas':False,
            'pie_origen':_jsonable(asdict(v.pie)),'partidas':traza,'acus_editables':acu_map,
            'clasificacion_provisional':True,'conceptos_residuales':[k.hex() for k in p.conceptos_fuera_de_raiz],
            'acus_archivados':_jsonable(v.acu_archivados),
            'acus_fuente':[_jsonable(asdict(g)) for g in grupos]}
        conn.execute('INSERT INTO proyectos_nativos_modernos VALUES (?,?,?,?)',
            (pid,v.original,v.sha256,json.dumps(modelo,ensure_ascii=True,sort_keys=True)))
        from core.proyecto_moderno_simple import recuperar_fuente_moderno
        if recuperar_fuente_moderno(conn,pid)!=(v.original,json.loads(json.dumps(modelo))):
            raise ValueError('Fuente archivada diferente.')
        conn.execute('RELEASE importar_92')
        return {'proyecto_id':pid,'pem':str(v.pem),'total':str(pie.total),'capitulos':v.capitulos,
            'partidas':v.partidas,'acu_editables':len(v.acu_editables),'acu_archivados':len(v.acu_archivados),
            'acu_ocurrencias_editables':len(acu_map),'alcance':v.alcance}
    except BaseException:
        conn.execute('ROLLBACK TO importar_92')
        conn.execute('RELEASE importar_92')
        raise
