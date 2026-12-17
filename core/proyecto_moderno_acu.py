# SPDX-License-Identifier: GPL-3.0-or-later
"""Importación económica 12/11 con descompuestos y pie ordinario.

Las mediciones, textos extensos, certificaciones y catálogo residual se
preservan en el binario, pero no se convierten en registros editables.
La clasificación de recursos de clase 5 exige aceptación expresa.
"""
from dataclasses import dataclass
from decimal import Decimal as D
import hashlib
import json
from core.proyeccion_derribo_moderno import proyectar_derribo, red
from core.campos_conceptos_modernos import leer_campos_conceptos
from core.inventario_fases_f12 import inventariar_fases_f12
from core.pie_nativo_moderno import PieNativo, leer_pie_nativo, calcular_pie_nativo, configurar_pie_nativo


@dataclass(frozen=True)
class VistaPreviaACU:
    original: bytes
    sha256: str
    raiz: bytes
    pem: D
    pie: PieNativo
    capitulos: int
    partidas: int
    acus: int
    componentes: int
    clasificacion_provisional: tuple[bytes,...]
    conceptos_residuales: int
    alcance: str = 'presupuesto_acu_pie_sin_mediciones_textos_extensos_certificaciones'


def _modelo(datos, raiz):
    p,acus=proyectar_derribo(datos,raiz=raiz)
    if inventariar_fases_f12(datos).relaciones_clase_2:
        raise ValueError('Posibles certificaciones: revise la fuente antes de importar.')
    cs={c.codigo:c for c in leer_campos_conceptos(datos)}
    pie=leer_pie_nativo(datos)
    calcular_pie_nativo(p.declarado,pie)
    provisionales=tuple(sorted({x.codigo for ls in acus.values() for x in ls
                               if not x.porcentaje and cs[x.codigo].clase==5}))
    v=VistaPreviaACU(datos,hashlib.sha256(datos).hexdigest(),raiz,p.declarado,pie,
        sum(f.titulo for f in p.filas),sum(not f.titulo for f in p.filas),
        len(acus),sum(map(len,acus.values())),provisionales,len(p.conceptos_fuera_de_raiz))
    return v,p,acus,cs


def preparar_proyecto_acu_moderno(datos, *, raiz):
    return _modelo(datos,raiz)[0]


def importar_proyecto_acu_moderno(conn,v,*,confirmar=False,moneda,aceptar_clasificacion_provisional=False):
    from core import database as db
    from core.config import MONEDAS
    if confirmar is not True:raise ValueError('Confirme el alcance parcial de importación.')
    if moneda not in MONEDAS:raise ValueError('Moneda no reconocida.')
    if (db.get_decimales_ppto()!=2 or db.get_decimales_metrado()!=3
            or any(db.get_decimales_cant_acu(t)!=3 for t in ('MO','EQ','MAT','SC'))):
        raise ValueError('Precisión activa incompatible: se requieren importes 2, mediciones y ACU 3.')
    nuevo,p,acus,cs=_modelo(v.original,v.raiz)
    if nuevo!=v:raise ValueError('Vista previa alterada.')
    if v.clasificacion_provisional and aceptar_clasificacion_provisional is not True:
        raise ValueError('Confirme la clasificación provisional de recursos de clase 5.')
    def txt(x):return x.decode('cp1252') if isinstance(x,bytes) else x or ''
    def r2(x):return red(D(str(x)),2)
    conn.execute('SAVEPOINT importar_moderno_acu')
    try:
        pid=conn.execute("""INSERT INTO proyectos(nombre,moneda,gf_pct,utilidad_pct,igv_pct)
            VALUES (?,?,0,0,0)""",(txt(cs[p.raiz].resumen) or txt(p.raiz),moneda)).lastrowid
        ids={};recursos={};esperados={};acuid={};traza=[]
        for f in p.filas:
            cc=cs[f.codigo];item='.'.join(str(i).zfill(3) for i in f.ruta)
            i=conn.execute("""INSERT INTO partidas(proyecto_id,item,descripcion,unidad,metrado,precio_unitario,nivel,es_titulo)
                VALUES (?,?,?,?,?,?,?,?)""",(pid,item,txt(cc.resumen) or txt(f.codigo),
                '' if f.titulo else txt(cc.unidad),0 if f.titulo else float(f.cantidad_proyectada),
                0 if f.titulo else float(f.precio_proyectado),len(f.ruta),int(f.titulo))).lastrowid
            ids[f.codigo]=i;esperados[i]=f.importe
            traza.append({'id':i,'codigo':f.codigo.hex(),'padre':f.padre.hex(),'ruta':f.ruta,
                'cantidad_nativa':str(f.cantidad_nativa),'precio_nativo':str(f.precio_nativo)})
        for k,items in acus.items():
            acuid[k]=[]
            for orden,x in enumerate(items):
                cc=cs[x.codigo]
                if x.codigo not in recursos:
                    unidad=('%ci_prev' if x.codigo==b'%CI' else '%prev') if x.porcentaje else txt(cc.unidad)
                    tipo='MO' if cc.clase==6 else 'EQ' if cc.clase==7 else 'MAT'
                    # Un recurso nuevo por fuente; no reutilizar ni alterar uno existente.
                    codigo=txt(x.codigo); candidato=codigo; sufijo=0
                    while conn.execute('SELECT 1 FROM recursos WHERE codigo=?',(candidato,)).fetchone():
                        sufijo+=1;candidato=f'{codigo}-N{sufijo}'
                    recursos[x.codigo]=conn.execute("""INSERT INTO recursos(codigo,descripcion,tipo,unidad,precio)
                        VALUES (?,?,?,?,?)""",(candidato,txt(cc.resumen) or codigo,tipo,unidad,float(x.precio_nativo))).lastrowid
                aid=conn.execute("""INSERT INTO acu_items(partida_id,recurso_id,cantidad,precio,orden)
                    VALUES (?,?,?,?,?)""",(ids[k],recursos[x.codigo],float(x.cantidad),float(x.precio_nativo),orden)).lastrowid
                acuid[k].append(aid)
            if r2(db._recalcular_pu(conn,ids[k]))!=r2(cs[k].precio_0):
                raise ValueError('El ACU de destino no conserva el precio.')
            reales,_=db.get_acu_items(conn,ids[k]); por_id={r['id']:r for r in reales}
            if len(reales)!=len(items) or any(r2(por_id[i]['parcial'])!=x.parcial for i,x in zip(acuid[k],items)):
                raise ValueError('El ACU de destino no conserva los parciales.')
        filas,t=db.calcular_totales(pid,conn=conn)
        if {f['partida']['id']:r2(f['total']) for f in filas}!=esperados or r2(t['cd'])!=v.pem:
            raise ValueError('Importes de destino diferentes.')
        pie=configurar_pie_nativo(conn,pid,v.pem,v.pie,confirmar=True)
        conn.execute("""CREATE TABLE IF NOT EXISTS proyectos_nativos_modernos (
            proyecto_id INTEGER PRIMARY KEY REFERENCES proyectos(id) ON DELETE CASCADE,
            original BLOB NOT NULL, sha256 TEXT NOT NULL, mapa_json TEXT NOT NULL)""")
        modelo={'version':2,'revision':11,'raiz':v.raiz.hex(),'alcance':v.alcance,
            'pie_nativo_importado':True,'certificaciones_activas_importadas':False,
            'pie_origen':{k:None if val is None else str(val) for k,val in vars(v.pie).items()},
            'conceptos_residuales':[k.hex() for k in p.conceptos_fuera_de_raiz],
            'clasificacion_provisional':[k.hex() for k in v.clasificacion_provisional],
            'partidas':traza,'recursos':{k.hex():i for k,i in recursos.items()},
            'acus':{k.hex():[{'id':i,'codigo':x.codigo.hex(),'cantidad_nativa':str(x.cantidad_nativa),
                 'precio_nativo':str(x.precio_nativo),'porcentaje':x.porcentaje}
                 for i,x in zip(acuid[k],ls)] for k,ls in acus.items()}}
        conn.execute('INSERT INTO proyectos_nativos_modernos VALUES (?,?,?,?)',
            (pid,v.original,v.sha256,json.dumps(modelo,ensure_ascii=True,sort_keys=True)))
        from core.proyecto_moderno_simple import recuperar_fuente_moderno
        if recuperar_fuente_moderno(conn,pid)!=(v.original,json.loads(json.dumps(modelo))):
            raise ValueError('Fuente archivada diferente.')
        conn.execute('RELEASE importar_moderno_acu')
        return {'proyecto_id':pid,'pem':str(v.pem),'total':str(pie.total),
            'capitulos':v.capitulos,'partidas':v.partidas,'acus':v.acus,
            'componentes':v.componentes,'alcance':v.alcance}
    except BaseException:
        conn.execute('ROLLBACK TO importar_moderno_acu')
        conn.execute('RELEASE importar_moderno_acu')
        raise
