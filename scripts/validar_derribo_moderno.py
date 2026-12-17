#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Contraste de la operación reutilizable de importación 12/11."""
from pathlib import Path
from tempfile import TemporaryDirectory
from contextlib import closing
from decimal import Decimal as D
from dataclasses import replace
import hashlib
import json
import os
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))


def validar(ruta):
    from core import database as db
    from core.proyecto_moderno_acu import preparar_proyecto_acu_moderno, importar_proyecto_acu_moderno
    from core.proyecto_moderno_simple import recuperar_fuente_moderno
    from core.proyeccion_derribo_moderno import proyectar_derribo, red
    from core.pie_nativo_moderno import calcular_pie_nativo, comprobar_pie_nativo
    datos=ruta.read_bytes();h=hashlib.sha256(datos).hexdigest()
    if h!='f43e314bfa24844400b801ce472a617a8cde26b7ffe9ade05cd0f43d36dcb26b':
        raise ValueError('Muestra de contraste diferente.')
    v=preparar_proyecto_acu_moderno(datos,raiz=b'2208')
    m,acus=proyectar_derribo(datos,raiz=b'2208')
    def r2(v):return red(D(str(v)),2)
    assert (v.capitulos,v.partidas,v.acus,v.componentes)==(12,106,3,14)
    assert v.pem==D('347922.66')
    assert all(x==0 for x in vars(v.pie).values())
    with TemporaryDirectory(prefix='ensayo-derribo-') as tmp:
        db.DB_PATH=Path(tmp)/'ensayo.sqlite';db.al_guardar=None;db.init_db()
        db.set_decimales_ppto(2);db.set_decimales_metrado(3);db.set_decimales_cant_acu(3)
        with closing(db.get_db()) as c,c:
            n=c.execute('SELECT count(*) FROM proyectos').fetchone()[0]
            nr=c.execute('SELECT count(*) FROM recursos').fetchone()[0]
            for vv,kw in ((v,{}),(replace(v,pem=D(1)),{'confirmar':True,'aceptar_clasificacion_provisional':True})):
                try:importar_proyecto_acu_moderno(c,vv,moneda='Euros',**kw)
                except ValueError:pass
                else:raise AssertionError('Importación no autorizada.')
                assert c.execute('SELECT count(*) FROM proyectos').fetchone()[0]==n
                assert c.execute('SELECT count(*) FROM recursos').fetchone()[0]==nr
            # Rechazar al final de la transacción, después de insertar partidas y ACU.
            from unittest.mock import patch
            with patch('core.proyecto_moderno_acu.configurar_pie_nativo',side_effect=ValueError('fallo de ensayo')):
                try:importar_proyecto_acu_moderno(c,v,moneda='Euros',confirmar=True,aceptar_clasificacion_provisional=True)
                except ValueError as e:assert str(e)=='fallo de ensayo'
                else:raise AssertionError('Rollback no ejecutado.')
            assert c.execute('SELECT count(*) FROM proyectos').fetchone()[0]==n
            assert c.execute('SELECT count(*) FROM recursos').fetchone()[0]==nr
            r=importar_proyecto_acu_moderno(c,v,moneda='Euros',confirmar=True,aceptar_clasificacion_provisional=True)
            pid=r['proyecto_id']
        with closing(db.get_db()) as c:
            b,mapa=recuperar_fuente_moderno(c,pid)
            assert b==datos and mapa['pie_nativo_importado'] and not mapa['certificaciones_activas_importadas']
            assert mapa['pie_origen']=={k:str(val) for k,val in vars(v.pie).items()}
            assert c.execute('SELECT count(*) FROM valorizaciones WHERE proyecto_id=?',(pid,)).fetchone()[0]==0
            ids={bytes.fromhex(f['codigo']):f['id'] for f in mapa['partidas']}
            esperados={ids[f.codigo]:f.importe for f in m.filas}
            acuid={bytes.fromhex(k):[x['id'] for x in ls] for k,ls in mapa['acus'].items()}
            def comprobar():
                filas,t=db.calcular_totales(pid,conn=c)
                assert {f['partida']['id']:r2(f['total']) for f in filas}==esperados
                comprobar_pie_nativo(t,calcular_pie_nativo(v.pem,v.pie))
                for k,items in acus.items():
                    reales,_=db.get_acu_items(c,ids[k]);por_id={x['id']:x for x in reales}
                    assert len(reales)==len(items)
                    assert all(r2(por_id[i]['parcial'])==x.parcial for i,x in zip(acuid[k],items))
            comprobar()
            k=b'C03.08';i=ids[k];f=next(f for f in m.filas if f.codigo==k)
            c.execute('SAVEPOINT editar')
            c.execute('UPDATE acu_items SET cantidad=cantidad+1 WHERE id=?',(acuid[k][0],))
            pu=r2(db._recalcular_pu(c,i))
            assert pu!=f.precio_proyectado
            _,nuevo=db.calcular_totales(pid,conn=c)
            editado=v.pem-f.importe+r2(f.cantidad_proyectada*pu)
            comprobar_pie_nativo(nuevo,calcular_pie_nativo(editado,v.pie))
            c.execute('ROLLBACK TO editar');c.execute('RELEASE editar')
            comprobar()
        return {**r,'sha256':h,'pem_editado':str(editado),'pu_editado':str(pu),
            'recursos_provisionales':len(v.clasificacion_provisional),'estado':'superado'}


if __name__=='__main__':
    with TemporaryDirectory(prefix='datos-aislados-') as tmp:
        os.environ['XDG_DATA_HOME']=tmp;os.environ['APPDATA']=tmp;os.environ['QT_QPA_PLATFORM']='offscreen'
        print(json.dumps(validar(Path(sys.argv[1]))))
