#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Contraste de persistencia, reversión y edición con las muestras 9 y 2."""
import json
import os
import sys
from pathlib import Path
from tempfile import TemporaryDirectory
from contextlib import closing
from decimal import Decimal as D
from dataclasses import replace
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))


def validar(datos,raiz,bc3=None):
    from core import database as db
    from core.proyecto_moderno_9_2 import preparar_proyecto_92,importar_proyecto_92
    from core.proyecto_moderno_simple import recuperar_fuente_moderno
    from core.proyeccion_revision_9_2 import proyectar_revision_9_2
    from core.descompuestos_revision_9_2 import leer_acus_revision_9_2
    from core.pie_nativo_moderno import calcular_pie_nativo,comprobar_pie_nativo
    from core.proyeccion_derribo_moderno import red
    v=preparar_proyecto_92(datos,raiz=raiz,bc3_contraste=bc3)
    j=proyectar_revision_9_2(datos,raiz=raiz)
    grupos=leer_acus_revision_9_2(datos,raiz=raiz)
    assert len(v.acu_editables)+len(v.auxiliares_editables)+len(v.acu_archivados)==len(grupos)
    assert v.acu_editables
    if bc3 is not None:
        assert len(v.ausencias_proyectadas)==(10 if v.familia==12 else 0)
        assert [k for k,_ in v.acu_archivados]==([] if v.familia==12 else [b'JURCAB'])
    def r2(x):return red(D(str(x)),2)
    with TemporaryDirectory() as tmp:
        db.DB_PATH=Path(tmp)/'prueba.sqlite';db.al_guardar=None;db.init_db()
        db.set_decimales_ppto(2);db.set_decimales_metrado(3);db.set_decimales_cant_acu(3)
        with closing(db.get_db()) as c,c:
            def contar():return tuple(c.execute('SELECT count(*) FROM '+t).fetchone()[0] for t in
                ('proyectos','partidas','recursos','acu_items','pie_rubros'))
            n=contar()
            for vv,kw in ((v,{}),(replace(v,pem=D(1)),{'confirmar':True,'aceptar_acu_parciales':True})):
                try:importar_proyecto_92(c,vv,moneda='Euros',**kw)
                except ValueError:pass
                else:raise AssertionError('Importación no autorizada.')
                assert contar()==n
            if v.ausencias_proyectadas:
                try:importar_proyecto_92(c,v,moneda='Euros',confirmar=True,aceptar_acu_parciales=True)
                except ValueError as e:assert 'ceros de intercambio' in str(e)
                else:raise AssertionError('Proyección de ausencias sin consentimiento.')
                assert contar()==n
            with patch('core.proyecto_moderno_9_2.configurar_pie_nativo',side_effect=ValueError('fallo de ensayo')):
                try:importar_proyecto_92(c,v,moneda='Euros',confirmar=True,aceptar_acu_parciales=True,aceptar_ausencias_proyectadas=True)
                except ValueError as e:assert str(e)=='fallo de ensayo',str(e)
                else:raise AssertionError('Rollback no ejecutado.')
            assert contar()==n
            r=importar_proyecto_92(c,v,moneda='Euros',confirmar=True,aceptar_acu_parciales=True,aceptar_ausencias_proyectadas=True)
            pid=r['proyecto_id']
        with closing(db.get_db()) as c:
            b,m=recuperar_fuente_moderno(c,pid)
            assert b==datos and m['pie_nativo_importado'] and not m['certificaciones_activas_importadas']
            assert len(m['acus_fuente'])==len(grupos)
            if bc3 is not None:
                import hashlib
                assert tuple(c.execute('SELECT bc3,sha256 FROM proyectos_nativos_contrastes WHERE proyecto_id=?',(pid,)).fetchone())==(bc3,hashlib.sha256(bc3).hexdigest())
                assert m['sha256_bc3_contraste']==hashlib.sha256(bc3).hexdigest()
                assert len(m['ausencias_proyectadas'])==len(v.ausencias_proyectadas)
                fuente={g['codigo']:g for g in m['acus_fuente']}
                for k,campos in m['ausencias_proyectadas']:
                    for h,nombres in campos:
                        if 'precio_grupo' in nombres:assert fuente[k]['declarado'] is None
                        else:
                            x=next(x for x in fuente[k]['lineas'] if x['codigo']==h)
                            for campo in nombres:assert x[campo+'_nativa' if campo=='cantidad' else 'precio_nativo'] is None
            assert len(m['acus_archivados'])==len(v.acu_archivados)
            assert len(m['auxiliares_editables'])==len(v.auxiliares_editables)
            assert len(m['auxiliares_compartidos'])==len(v.auxiliares_compartidos)
            assert c.execute('SELECT count(*) FROM partidas WHERE proyecto_id=? AND es_subanalisis=1',(pid,)).fetchone()[0]==len(v.auxiliares_editables)+len(v.auxiliares_compartidos)
            for k,si in {**m['auxiliares_editables'],**m['auxiliares_compartidos']}.items():
                assert c.execute('SELECT count(*) FROM acu_items WHERE sub_partida_id=?',(si,)).fetchone()[0]>0
                reales,_=db.get_acu_items(c,si);por_id={a['id']:a for a in reales}
                assert all(r2(por_id[x['id']]['parcial'])==D(x['parcial']) for x in m['acus_editables'][str(si)])
            assert c.execute('SELECT count(*) FROM valorizaciones WHERE proyecto_id=?',(pid,)).fetchone()[0]==0
            esperados={t['id']:f.importe for t,f in zip(m['partidas'],j.presupuesto.filas)}
            filas,tot=db.calcular_totales(pid,conn=c)
            assert {f['partida']['id']:r2(f['total']) for f in filas}==esperados
            comprobar_pie_nativo(tot,calcular_pie_nativo(v.pem,v.pie))
            for t in m['partidas']:
                ls=m['acus_editables'].get(str(t['id']))
                assert t['acu_editable']==bool(ls)
                assert c.execute('SELECT count(*) FROM acu_items WHERE partida_id=?',(t['id'],)).fetchone()[0]==len(ls or [])
                if ls:
                    reales,_=db.get_acu_items(c,t['id']);por_id={a['id']:a for a in reales}
                    assert all(r2(por_id[x['id']]['parcial'])==D(x['parcial']) for x in ls)
            for k,sid in m['auxiliares_compartidos'].items():
                usos=[x['id'] for x in m['partidas'] if x['codigo']==k and x['acu_editable']]
                assert usos
                for i in usos:
                    assert [tuple(x) for x in c.execute('SELECT sub_partida_id,cantidad FROM acu_items WHERE partida_id=?',(i,))]==[(sid,1)]
                a=c.execute("""SELECT a.id FROM acu_items a JOIN recursos r ON r.id=a.recurso_id
                    WHERE a.partida_id=? AND a.precio>0 AND substr(r.unidad,1,1)!='%' AND a.sub_partida_id IS NULL ORDER BY a.id LIMIT 1""",(sid,)).fetchone()
                if a:
                    c.execute('SAVEPOINT editar_compartido')
                    c.execute('UPDATE acu_items SET cantidad=cantidad+1 WHERE id=?',(a[0],))
                    pu=r2(db._recalcular_pu(c,sid))
                    for i in usos:
                        assert r2(c.execute('SELECT precio_unitario FROM partidas WHERE id=?',(i,)).fetchone()[0])==pu
                    assert all(r2(x[0])==pu for x in c.execute('SELECT precio FROM acu_items WHERE sub_partida_id=?',(sid,)))
                    _,tt=db.calcular_totales(pid,conn=c)
                    comprobar_pie_nativo(tt,calcular_pie_nativo(r2(tt['cd']),v.pie))
                    c.execute('ROLLBACK TO editar_compartido');c.execute('RELEASE editar_compartido')
                    comprobar_pie_nativo(db.calcular_totales(pid,conn=c)[1],calcular_pie_nativo(v.pem,v.pie))
            # Editar la cantidad de una partida con ACU, sin alterar los precios
            # ni propagar a otra ocurrencia del mismo código.
            f=next(a['partida'] for a in filas if str(a['partida']['id']) in m['acus_editables'] and a['partida']['precio_unitario']>0)
            i=f['id']
            c.execute('SAVEPOINT edicion')
            c.execute('UPDATE partidas SET metrado=metrado+1 WHERE id=?',(i,))
            _,nuevo=db.calcular_totales(pid,conn=c)
            comprobar_pie_nativo(nuevo,calcular_pie_nativo(v.pem+D(str(f['precio_unitario'])),v.pie))
            c.execute('ROLLBACK TO edicion');c.execute('RELEASE edicion')
            comprobar_pie_nativo(db.calcular_totales(pid,conn=c)[1],calcular_pie_nativo(v.pem,v.pie))
            # Modificar una línea ordinaria en un ACU y comprobar su recálculo.
            candidatos=c.execute("""SELECT a.id,a.partida_id,p.metrado,p.precio_unitario
                FROM acu_items a JOIN recursos r ON r.id=a.recurso_id JOIN partidas p ON p.id=a.partida_id
                WHERE p.proyecto_id=? AND p.metrado>0 AND a.precio>0 AND a.sub_partida_id IS NULL AND substr(r.unidad,1,1)!='%' 
                ORDER BY a.id""",(pid,)).fetchall()
            assert candidatos
            a=candidatos[0]
            c.execute('SAVEPOINT editar_acu')
            c.execute('UPDATE acu_items SET cantidad=cantidad+1 WHERE id=?',(a['id'],))
            pu=r2(db._recalcular_pu(c,a['partida_id']))
            assert pu!=r2(a['precio_unitario'])
            nuevo_pem=v.pem-esperados[a['partida_id']]+r2(D(str(a['metrado']))*pu)
            comprobar_pie_nativo(db.calcular_totales(pid,conn=c)[1],calcular_pie_nativo(nuevo_pem,v.pie))
            c.execute('ROLLBACK TO editar_acu');c.execute('RELEASE editar_acu')
            comprobar_pie_nativo(db.calcular_totales(pid,conn=c)[1],calcular_pie_nativo(v.pem,v.pie))
            # Edición de un auxiliar hoja: los padres reciben su nuevo precio,
            # y los auxiliares no aparecen como partidas del presupuesto.
            hijos=c.execute("""SELECT p.id,p.precio_unitario,a.id AS linea
                FROM partidas p JOIN acu_items a ON a.partida_id=p.id
                JOIN recursos re ON re.id=a.recurso_id
                WHERE p.proyecto_id=? AND p.es_subanalisis=1 AND a.sub_partida_id IS NULL
                AND a.precio>0 AND substr(re.unidad,1,1)!='%'
                AND NOT EXISTS (SELECT 1 FROM acu_items b WHERE b.partida_id=p.id AND b.sub_partida_id IS NOT NULL)
                ORDER BY p.id,a.id""",(pid,)).fetchall()
            if hijos:
                hijo=hijos[0];sid=hijo['id']
                c.execute('SAVEPOINT editar_aux')
                c.execute('UPDATE acu_items SET cantidad=cantidad+1 WHERE id=?',(hijo['linea'],))
                pu_aux=r2(db._recalcular_pu(c,sid))
                assert pu_aux!=r2(hijo['precio_unitario'])
                enlaces=c.execute('SELECT precio FROM acu_items WHERE sub_partida_id=?',(sid,)).fetchall()
                assert enlaces and all(r2(e[0])==pu_aux for e in enlaces)
                ff,tt=db.calcular_totales(pid,conn=c)
                assert sid not in {x['partida']['id'] for x in ff}
                assert r2(tt['cd'])==sum((r2(x['total']) for x in ff if not x['partida']['es_titulo']),D(0))
                comprobar_pie_nativo(tt,calcular_pie_nativo(r2(tt['cd']),v.pie))
                c.execute('ROLLBACK TO editar_aux');c.execute('RELEASE editar_aux')
                comprobar_pie_nativo(db.calcular_totales(pid,conn=c)[1],calcular_pie_nativo(v.pem,v.pie))

        return {**r,'familia':v.familia,'revision':v.revision,'sha256':v.sha256,
            'estado':'superado','pem_editado_acu':str(nuevo_pem)}

if __name__=='__main__':
    with TemporaryDirectory() as tmp:
        os.environ['XDG_DATA_HOME']=tmp;os.environ['APPDATA']=tmp;os.environ['QT_QPA_PLATFORM']='offscreen'
        print(json.dumps(validar(Path(sys.argv[1]).read_bytes(),sys.argv[2].encode('ascii'),Path(sys.argv[3]).read_bytes() if len(sys.argv)>3 else None)))
