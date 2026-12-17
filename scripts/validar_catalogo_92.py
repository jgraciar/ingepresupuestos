#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Ensayo real de catálogo residual, migración y ciclo de vida independiente."""
import hashlib
import json
import os
import sys
from contextlib import closing
from decimal import Decimal as D
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))


def validar(datos,raiz,bc3):
    from core import database as db
    from core.catalogo_residual_92 import (preparar_catalogo_92,importar_catalogo_92,
        recuperar_catalogo_92,migrar_catalogos_92)
    from core.proyecto_moderno_9_2 import preparar_proyecto_92,importar_proyecto_92
    from core.proyeccion_derribo_moderno import red
    cat=preparar_catalogo_92(datos,bc3,raiz=raiz)
    v=preparar_proyecto_92(datos,raiz=raiz,bc3_contraste=bc3,incluir_mediciones=True)
    esperado=(8,3,24,35,0) if v.familia==12 else (584,253,115,1828,48)
    derivadas=sum(x.porcentaje and x.cantidad_nativa is None for g in cat.analisis for x in g.lineas)
    assert (len(cat.recursos),len(cat.analisis),len(cat.archivados),len(cat.relaciones),derivadas)==esperado
    h=hashlib.sha256(datos).hexdigest()
    kw=dict(moneda='Euros',confirmar=True,aceptar_acu_parciales=True,aceptar_ausencias_proyectadas=True)
    autorizacion=dict(confirmar=True,aceptar_sin_naturaleza=True)
    def r2(x):return red(D(str(x)),2)
    def contar(c):return tuple(c.execute('SELECT count(*) FROM '+t).fetchone()[0]
                              for t in ('recursos','biblioteca_cu','biblioteca_acu_items','partidas'))
    with TemporaryDirectory() as tmp:
        db.DB_PATH=Path(tmp)/'catalogo.sqlite';db.al_guardar=None;db.init_db()
        db.set_decimales_ppto(2);db.set_decimales_metrado(2);db.set_decimales_cant_acu(3)
        # La configuración debe sobrevivir también al reinicio de la aplicación.
        for clave in ('decimales_cantidad_mo','decimales_cantidad_mat','decimales_cantidad_eq','decimales_cantidad_sc'):
            db.set_config(clave,'3')
        with closing(db.get_db()) as c,c:
            pid=importar_proyecto_92(c,v,**kw)['proyecto_id'];antes=db.calcular_totales(pid,conn=c)
            n=contar(c)
            try:importar_catalogo_92(c,pid)
            except ValueError:pass
            else:raise AssertionError('Catálogo sin autorización.')
            assert contar(c)==n
            with patch('core.database.calcular_totales',side_effect=[antes,ValueError('fallo de ensayo')]):
                try:importar_catalogo_92(c,pid,**autorizacion)
                except ValueError as e:assert str(e)=='fallo de ensayo'
                else:raise AssertionError('Falta rollback.')
            assert contar(c)==n
            r=importar_catalogo_92(c,pid,**autorizacion)
            n=contar(c)
            assert antes==db.calcular_totales(pid,conn=c)
            try:importar_catalogo_92(c,pid,**autorizacion)
            except ValueError as e:assert str(e)=='Catálogo ya importado.'
            else:raise AssertionError('Catálogo duplicado.')
            assert contar(c)==n
            orig,ref,m=recuperar_catalogo_92(c,h)
            assert (orig,ref)==(datos,bc3)
            assert m==json.loads(c.execute('SELECT mapa_json FROM catalogos_nativos_92 WHERE proyecto_id=?',(pid,)).fetchone()[0])
            assert len(m['conceptos'])==len(m['recursos_residuales'])+len(m['analisis'])+len(m['archivados'])
            assert len(m['relaciones'])==esperado[3]
            # Simular una base creada con el primer importador, sin copia global.
            c.execute('DELETE FROM fuentes_catalogos_92 WHERE sha256=?',(h,))
            c.execute('SAVEPOINT fuente_invalida')
            c.execute('UPDATE proyectos_nativos_contrastes SET bc3=? WHERE proyecto_id=?',(b'invalido',pid))
            try:migrar_catalogos_92(c)
            except ValueError:pass
            else:raise AssertionError('Migración con fuente alterada.')
            assert c.execute('SELECT count(*) FROM fuentes_catalogos_92').fetchone()[0]==0
            c.execute('ROLLBACK TO fuente_invalida');c.execute('RELEASE fuente_invalida')
        # La migración se ejecuta en init_db, no exige importar otra obra.
        db.init_db()
        with closing(db.get_db()) as c,c:
            assert recuperar_catalogo_92(c,h)==(datos,bc3,m)
            assert contar(c)==n
            assert antes==db.calcular_totales(pid,conn=c)
            migrar_catalogos_92(c)
            assert c.execute('SELECT count(*) FROM fuentes_catalogos_92').fetchone()[0]==1
            c.execute('SAVEPOINT mapa_invalido')
            c.execute("UPDATE fuentes_catalogos_92 SET mapa_json='{}' WHERE sha256=?",(h,))
            try:recuperar_catalogo_92(c,h)
            except ValueError:pass
            else:raise AssertionError('Mapa alterado no detectado.')
            c.execute('ROLLBACK TO mapa_invalido');c.execute('RELEASE mapa_invalido')
            # Un cambio en un recurso global del catálogo no afecta al original.
            i=next(iter(m['recursos']))
            c.execute('SAVEPOINT editar_catalogo')
            c.execute('UPDATE recursos SET precio=precio+1 WHERE id=?',(int(i),))
            assert antes==db.calcular_totales(pid,conn=c)
            c.execute('ROLLBACK TO editar_catalogo');c.execute('RELEASE editar_catalogo')
            c.execute('DELETE FROM proyectos WHERE id=?',(pid,))
            assert not c.execute('SELECT 1 FROM catalogos_nativos_92 WHERE proyecto_id=?',(pid,)).fetchone()
            assert not c.execute('SELECT 1 FROM proyectos_nativos_modernos WHERE proyecto_id=?',(pid,)).fetchone()
            assert not c.execute('SELECT 1 FROM proyectos_nativos_contrastes WHERE proyecto_id=?',(pid,)).fetchone()
        # Reabrir tras confirmar el borrado: el archivo y la biblioteca sobreviven.
        with closing(db.get_db()) as c,c:
            assert recuperar_catalogo_92(c,h)==(datos,bc3,m)
            assert all(c.execute('SELECT id FROM recursos WHERE id=?',(int(i),)).fetchone() for i in m['recursos'])
            np=c.execute("INSERT INTO proyectos(nombre,moneda,gf_pct,utilidad_pct,igv_pct) VALUES ('Copia','Euros',0,0,0)").lastrowid
            editado=False
            for n,g in enumerate(cat.analisis):
                x=m['analisis'][g.codigo.hex()];i=x['id']
                items=[dict(z) for z in c.execute("""SELECT a.id,a.cantidad,a.precio,a.desperdicio,r.unidad,r.tipo,r.codigo
                    FROM biblioteca_acu_items a JOIN recursos r ON r.id=a.recurso_id WHERE a.cu_id=? ORDER BY a.id""",(i,))]
                assert [z['id'] for z in items]==x['lineas']
                assert r2(db._pu_desde_items(items))==red(g.declarado,2)
                assert r2(c.execute('SELECT costo_unitario FROM biblioteca_cu WHERE id=?',(i,)).fetchone()[0])==red(g.declarado,2)
                a=db.acu_de_pool(c,'bib',i)
                parte=c.execute('INSERT INTO partidas(proyecto_id,item,descripcion,unidad,metrado,precio_unitario,nivel,es_titulo) VALUES (?,?,?,?,1,0,1,0)',
                    (np,str(n+1),'Prueba','ud')).lastrowid
                assert db.copiar_items_acu(c,parte,a['items'],proyecto_id=np)==len(g.lineas)
                assert r2(db._recalcular_pu(c,parte))==red(g.declarado,2)
                if not editado and any(l.porcentaje and l.cantidad_nativa is None for l in g.lineas):
                    filas=c.execute('SELECT id FROM acu_items WHERE partida_id=? ORDER BY id',(parte,)).fetchall()
                    pos=next(i for i,l in enumerate(g.lineas) if not l.porcentaje and l.precio_nativo>0)
                    c.execute('UPDATE acu_items SET cantidad=cantidad+1 WHERE id=?',(filas[pos][0],))
                    total=D(0)
                    for i,l in enumerate(g.lineas):
                        if l.porcentaje:
                            base=total/100
                            if l.cantidad_nativa is not None:base=red(base,3)
                            parcial=red(base*red(l.precio_nativo,2),2)
                        else:parcial=red((red(l.cantidad_nativa,3)+(1 if i==pos else 0))*red(l.precio_nativo,2),2)
                        total+=parcial
                    assert total!=red(g.declarado,2)
                    assert r2(db._recalcular_pu(c,parte))==total
                    editado=True
            assert editado==(v.familia==10)
            # La deduplicación se mantiene incluso al reimportar el original.
            c.execute('SAVEPOINT reimportar_fuente')
            nuevo=importar_proyecto_92(c,v,**kw)['proyecto_id']
            n=contar(c)
            try:importar_catalogo_92(c,nuevo,**autorizacion)
            except ValueError as e:assert str(e)=='Catálogo ya importado.'
            else:raise AssertionError('Duplicado tras eliminar origen.')
            assert contar(c)==n
            c.execute('ROLLBACK TO reimportar_fuente');c.execute('RELEASE reimportar_fuente')
            assert recuperar_catalogo_92(c,h)==(datos,bc3,m)
            assert not c.execute('PRAGMA foreign_key_check').fetchall()
        return {**r,'familia':v.familia,'revision':v.revision,'estado':'superado','conceptos':len(cat.conceptos),
                'relaciones':len(cat.relaciones),'porcentajes_derivados':derivadas,'origen_eliminado':True}

if __name__=='__main__':
    with TemporaryDirectory() as tmp:
        os.environ['XDG_DATA_HOME']=tmp;os.environ['APPDATA']=tmp;os.environ['QT_QPA_PLATFORM']='offscreen'
        print(json.dumps(validar(Path(sys.argv[1]).read_bytes(),sys.argv[2].encode('ascii'),Path(sys.argv[3]).read_bytes())))
