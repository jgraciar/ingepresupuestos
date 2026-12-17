#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Ensayo SQLite aislado de obra de derribo con ACU editables.
No importa mediciones, certificaciones, pie de origen ni biblioteca residual.
La clasificación MAT de conceptos ordinarios de clase 5 es provisional.
"""
from pathlib import Path
from tempfile import TemporaryDirectory
from contextlib import closing
from decimal import Decimal as D
import hashlib
import json
import os
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))


def validar(ruta):
    from core import database as db
    from core.proyeccion_derribo_moderno import proyectar_derribo, red
    from core.campos_conceptos_modernos import leer_campos_conceptos
    datos=ruta.read_bytes()
    h=hashlib.sha256(datos).hexdigest()
    if h!='f43e314bfa24844400b801ce472a617a8cde26b7ffe9ade05cd0f43d36dcb26b':
        raise ValueError('Muestra de contraste diferente.')
    m,acus=proyectar_derribo(datos,raiz=b'2208')
    cs={c.codigo:c for c in leer_campos_conceptos(datos)}
    def txt(v):
        return v.decode('cp1252') if isinstance(v,bytes) else v or ''
    def r2(v):
        return red(D(str(v)),2)
    with TemporaryDirectory(prefix='ensayo-derribo-') as tmp:
        db.DB_PATH=Path(tmp)/'ensayo.sqlite'
        db.al_guardar=None
        db.init_db()
        db.set_decimales_ppto(2);db.set_decimales_metrado(3);db.set_decimales_cant_acu(3)
        ids={}; recursos={}; esperados={}; acuid={}
        with closing(db.get_db()) as c,c:
            pid=c.execute("INSERT INTO proyectos(nombre,moneda,gf_pct,utilidad_pct,igv_pct) VALUES (?,'Euros',0,0,0)",(txt(cs[m.raiz].resumen),)).lastrowid
            for f in m.filas:
                cc=cs[f.codigo]
                item='.'.join(str(i).zfill(3) for i in f.ruta)
                i=c.execute("""INSERT INTO partidas(proyecto_id,item,descripcion,unidad,metrado,precio_unitario,nivel,es_titulo)
                    VALUES (?,?,?,?,?,?,?,?)""",(pid,item,txt(cc.resumen),'' if f.titulo else txt(cc.unidad),0 if f.titulo else float(f.cantidad_proyectada),
                    0 if f.titulo else float(f.precio_proyectado),len(f.ruta),int(f.titulo))).lastrowid
                ids[f.codigo]=i;esperados[i]=f.importe
            for k,items in acus.items():
                acuid[k]=[]
                for orden,x in enumerate(items):
                    cc=cs[x.codigo]
                    if x.codigo not in recursos:
                        unidad=('%ci_prev' if x.codigo==b'%CI' else '%prev') if x.porcentaje else txt(cc.unidad)
                        tipo='MO' if cc.clase==6 else 'EQ' if cc.clase==7 else 'MAT'
                        recursos[x.codigo]=c.execute("INSERT INTO recursos(codigo,descripcion,tipo,unidad,precio) VALUES (?,?,?,?,?)",
                            (txt(x.codigo),txt(cc.resumen),tipo,unidad,float(x.precio_nativo))).lastrowid
                    aid=c.execute("INSERT INTO acu_items(partida_id,recurso_id,cantidad,precio,orden) VALUES (?,?,?,?,?)",
                        (ids[k],recursos[x.codigo],float(x.cantidad),float(x.precio_nativo),orden)).lastrowid
                    acuid[k].append(aid)
                if r2(db._recalcular_pu(c,ids[k]))!=r2(cs[k].precio_0):raise ValueError('ACU de destino diferente.')
            c.execute("CREATE TABLE ensayo_original(sha256 TEXT, original BLOB, mapa TEXT)")
            c.execute("INSERT INTO ensayo_original VALUES (?,?,?)",(h,datos,json.dumps({'partidas':{k.hex():v for k,v in ids.items()},'recursos':{k.hex():v for k,v in recursos.items()}})))
        with closing(db.get_db()) as c:
            def comprobar():
                filas,t=db.calcular_totales(pid,conn=c)
                if {f['partida']['id']:r2(f['total']) for f in filas}!=esperados or r2(t['cd'])!=m.declarado:raise ValueError('Importes persistidos distintos.')
                for k,items in acus.items():
                    reales,_=db.get_acu_items(c,ids[k])
                    por_id={r['id']:r for r in reales}
                    if len(reales)!=len(items) or any(r2(por_id[i]['parcial'])!=x.parcial for i,x in zip(acuid[k],items)):
                        raise ValueError('Parciales de ACU persistidos distintos.')
            comprobar()
            if tuple(c.execute("SELECT sha256,original FROM ensayo_original").fetchone())!=(h,datos):raise ValueError('Original no conservado.')
            k=b'C03.08';i=ids[k]
            f=next(f for f in m.filas if f.codigo==k)
            c.execute("SAVEPOINT editar")
            c.execute("UPDATE acu_items SET cantidad=cantidad+1 WHERE id=?",(acuid[k][0],))
            pu=r2(db._recalcular_pu(c,i))
            if pu==f.precio_proyectado:raise ValueError('La edición no modifica el ACU.')
            _,nuevo=db.calcular_totales(pid,conn=c)
            if r2(nuevo['cd'])!=m.declarado-f.importe+r2(f.cantidad_proyectada*pu):raise ValueError('Edición no repercute en PEM.')
            c.execute("ROLLBACK TO editar");c.execute("RELEASE editar")
            comprobar()
        return {'sha256':h,'pem':str(m.declarado),'pem_editado':str(r2(nuevo['cd'])),'pu_editado':str(pu),'partidas':len(m.filas),'acus':len(acus),'componentes':sum(map(len,acus.values())),'alcance':'ensayo_economico_sin_mediciones_ni_certificaciones_ni_pie_nativo'}


if __name__=='__main__':
    with TemporaryDirectory(prefix='datos-aislados-') as tmp:
        os.environ['XDG_DATA_HOME']=tmp;os.environ['APPDATA']=tmp;os.environ['QT_QPA_PLATFORM']='offscreen'
        print(json.dumps(validar(Path(sys.argv[1]))))
