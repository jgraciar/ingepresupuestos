#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Prueba privada de importación histórica, persistencia y edición.
No requiere ni empaqueta documentos reales en el repositorio.
"""
from pathlib import Path
from tempfile import TemporaryDirectory
from contextlib import closing
from decimal import Decimal as D
from dataclasses import replace
import argparse
import json
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))


def validar(datos,raiz,esperado,bc3=None,*,intercambio=False):
    from core import database as db
    from core.proyecto_moderno_9_2 import preparar_proyecto_f10,importar_proyecto_92
    from core.proyecto_pzh_contrastado import preparar_proyecto_pzh_contrastado,importar_proyecto_pzh_contrastado
    from core.proyecto_moderno_simple import recuperar_fuente_moderno
    from core.acumulado_ejecucion_f10 import activar_saldo_inicial_f10
    from core.saldo_inicial_cyp import leer_saldo_inicial,validar_periodo_posterior
    from unittest.mock import patch
    if intercambio:
        from core.proyecto_bc3_conciliado import preparar_proyecto_bc3_conciliado,importar_proyecto_bc3_conciliado
        v=preparar_proyecto_bc3_conciliado(datos,raiz=raiz);importar=importar_proyecto_bc3_conciliado
    else:
        v=preparar_proyecto_f10(datos,raiz=raiz) if bc3 is None else preparar_proyecto_pzh_contrastado(datos,bc3,raiz=raiz)
        importar=importar_proyecto_92 if bc3 is None else importar_proyecto_pzh_contrastado
    assert v.pem==D(esperado)
    kw=dict(moneda='Euros',confirmar=True,aceptar_acu_parciales=True,aceptar_ausencias_proyectadas=True)
    dec=(db.get_decimales_ppto(),db.get_decimales_metrado(),{t:db.get_decimales_cant_acu(t) for t in ('MO','EQ','MAT','SC')})
    try:
        with TemporaryDirectory() as tmp,patch.object(db,'DB_PATH',Path(tmp)/'prueba.sqlite'),patch.object(db,'al_guardar',None):
            db.init_db();db.set_decimales_ppto(2);db.set_decimales_metrado(2);db.set_decimales_cant_acu(3)
            with closing(db.get_db()) as c,c:
                n=c.execute('SELECT count(*) FROM proyectos').fetchone()[0]
                for vv,kk in ((replace(v,pem=v.pem+1),kw),(v,dict(kw,confirmar=False))):
                    try:importar(c,vv,**kk)
                    except ValueError:pass
                    else:raise AssertionError('Importación inválida admitida.')
                    assert c.execute('SELECT count(*) FROM proyectos').fetchone()[0]==n
                with patch.object(db,'calcular_totales',side_effect=ValueError('fallo de ensayo')):
                    try:importar(c,v,**kw)
                    except ValueError as e:assert str(e)=='fallo de ensayo'
                    else:raise AssertionError('Falta rollback.')
                assert c.execute('SELECT count(*) FROM proyectos').fetchone()[0]==n
                r=importar(c,v,**kw);pid=r['proyecto_id']
            with closing(db.get_db()) as c,c:
                b,m=recuperar_fuente_moderno(c,pid)
                assert b==datos and not m['pie_nativo_importado'] and not m['certificaciones_activas_importadas']
                assert len(m['partidas'])==v.capitulos+v.partidas
                assert len(m['acus_archivados'])==len(v.acu_archivados)
                assert sum(len(ls) for ls in m['mediciones_editables'].values())==v.mediciones_editables
                assert len(m['textos_fuente'])==v.textos_concepto
                if bc3 is not None:
                    assert tuple(c.execute('SELECT bc3,sha256 FROM proyectos_nativos_contrastes WHERE proyecto_id=?',(pid,)).fetchone())==(bc3,v.sha256_bc3)
                assert D(str(db.calcular_totales(pid,conn=c)[1]['cd']))==v.pem
                # Las partidas sin ACU activo mantienen precio declarado editable.
                f=c.execute("""SELECT p.id,p.precio_unitario,p.metrado FROM partidas p
                    WHERE p.proyecto_id=? AND p.es_titulo=0 AND p.metrado>0 AND p.precio_unitario>0
                    AND NOT EXISTS(SELECT 1 FROM acu_items a WHERE a.partida_id=p.id) LIMIT 1""",(pid,)).fetchone()
                assert f is not None
                c.execute('SAVEPOINT editar')
                c.execute('UPDATE partidas SET precio_unitario=precio_unitario+1 WHERE id=?',(f['id'],))
                assert D(str(db.calcular_totales(pid,conn=c)[1]['cd']))==v.pem+D(str(f['metrado']))
                c.execute('ROLLBACK TO editar');c.execute('RELEASE editar')
                assert recuperar_fuente_moderno(c,pid)[0]==datos
                if v.acumulado_conciliado is not None:
                    assert leer_saldo_inicial(c,pid) is None
                    # Fecha y número ficticios, solo para la prueba aislada.
                    a=activar_saldo_inicial_f10(c,pid,fecha_corte='2000-01-01',ultima_certificacion=1,confirmar=True)
                    assert D(a['acumulado'])==v.acumulado_conciliado
                    assert validar_periodo_posterior(c,pid,'2000-01-02','2000-01-31')==a
                    try:validar_periodo_posterior(c,pid,'2000-01-01','2000-01-31')
                    except ValueError:pass
                    else:raise AssertionError('Período anterior admitido.')
                    r['saldo_inicial']=a['acumulado'];r['partidas_saldo']=len(a['partidas'])
            if v.acumulado_conciliado is not None:
                from core.valorizacion import crear_valorizacion,get_valorizacion_detalle
                vid=crear_valorizacion(pid,'2000-01-02','2000-01-31')
                _,resumen=get_valorizacion_detalle(vid,incluir_reajuste=False)
                assert resumen['numero']==2 and D(str(resumen['ant_val']))==v.acumulado_conciliado
                assert D(str(resumen['acu_val']))==v.acumulado_conciliado and resumen['act_val']==0
            with closing(db.get_db()) as c:
                assert D(str(db.calcular_totales(pid,conn=c)[1]['cd']))==v.pem
                assert recuperar_fuente_moderno(c,pid)[0]==datos
                if v.acumulado_conciliado is not None:assert leer_saldo_inicial(c,pid)==a
            return {**r,'estado':'superado'}
    finally:
        db.set_decimales_ppto(dec[0]);db.set_decimales_metrado(dec[1])
        for t,n in dec[2].items():db.set_decimales_cant_acu(n,t)


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('archivo',type=Path);p.add_argument('raiz');p.add_argument('pem')
    g=p.add_mutually_exclusive_group();g.add_argument('--contraste',type=Path);g.add_argument('--intercambio',action='store_true')
    a=p.parse_args()
    print(json.dumps(validar(a.archivo.read_bytes(),a.raiz.encode('cp1252'),a.pem,
        None if a.contraste is None else a.contraste.read_bytes(),intercambio=a.intercambio),ensure_ascii=False))
