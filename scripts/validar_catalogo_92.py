#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Ensayo real de catálogo residual y su independencia del presupuesto."""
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
    from core.catalogo_residual_92 import preparar_catalogo_92,importar_catalogo_92
    from core.proyecto_moderno_9_2 import preparar_proyecto_92,importar_proyecto_92
    from core.proyeccion_derribo_moderno import red
    cat=preparar_catalogo_92(datos,bc3,raiz=raiz)
    v=preparar_proyecto_92(datos,raiz=raiz,bc3_contraste=bc3,incluir_mediciones=True)
    esperado=(8,3,24,35) if v.familia==12 else (584,228,140,1828)
    assert (len(cat.recursos),len(cat.analisis),len(cat.archivados),len(cat.relaciones))==esperado
    with TemporaryDirectory() as tmp:
        db.DB_PATH=Path(tmp)/'catalogo.sqlite';db.al_guardar=None;db.init_db()
        db.set_decimales_ppto(2);db.set_decimales_metrado(2);db.set_decimales_cant_acu(3)
        with closing(db.get_db()) as c,c:
            p=importar_proyecto_92(c,v,moneda='Euros',confirmar=True,aceptar_acu_parciales=True,aceptar_ausencias_proyectadas=True)
            pid=p['proyecto_id'];antes=db.calcular_totales(pid,conn=c)
            def contar():return tuple(c.execute('SELECT count(*) FROM '+t).fetchone()[0] for t in ('recursos','biblioteca_cu','biblioteca_acu_items','partidas'))
            n=contar()
            try:importar_catalogo_92(c,pid)
            except ValueError:pass
            else:raise AssertionError('Catálogo sin autorización.')
            assert contar()==n
            # Forzar un fallo al finalizar, después de escribir el catálogo.
            with patch('core.database.calcular_totales',side_effect=[antes,ValueError('fallo de ensayo')]):
                try:importar_catalogo_92(c,pid,confirmar=True,aceptar_sin_naturaleza=True)
                except ValueError as e:assert str(e)=='fallo de ensayo'
                else:raise AssertionError('Falta rollback.')
            assert contar()==n
            r=importar_catalogo_92(c,pid,confirmar=True,aceptar_sin_naturaleza=True)
            assert antes==db.calcular_totales(pid,conn=c)
            n=contar()
            try:importar_catalogo_92(c,pid,confirmar=True,aceptar_sin_naturaleza=True)
            except ValueError as e:assert str(e)=='Catálogo ya importado.'
            else:raise AssertionError('Catálogo duplicado.')
            assert contar()==n
        with closing(db.get_db()) as c:
            m=json.loads(c.execute('SELECT mapa_json FROM catalogos_nativos_92 WHERE proyecto_id=?',(pid,)).fetchone()[0])
            assert len(m['conceptos'])==len(m['recursos_residuales'])+len(m['analisis'])+len(m['archivados'])
            assert len(m['relaciones'])==esperado[3]
            assert antes==db.calcular_totales(pid,conn=c)
            assert all(c.execute('SELECT id FROM recursos WHERE id=?',(int(i),)).fetchone() for i in m['recursos'])
            c.execute('SAVEPOINT copia_catalogo')
            np=c.execute("INSERT INTO proyectos(nombre,moneda,gf_pct,utilidad_pct,igv_pct) VALUES ('Copia','Euros',0,0,0)").lastrowid
            for n,g in enumerate(cat.analisis):
                x=m['analisis'][g.codigo.hex()];i=x['id']
                items=[dict(r) for r in c.execute("""SELECT a.id,a.cantidad,a.precio,a.desperdicio,r.unidad,r.tipo,r.codigo
                    FROM biblioteca_acu_items a JOIN recursos r ON r.id=a.recurso_id WHERE a.cu_id=? ORDER BY a.id""",(i,))]
                assert [z['id'] for z in items]==x['lineas']
                assert red(D(str(db._pu_desde_items(items))),2)==red(g.declarado,2)
                assert red(D(str(c.execute('SELECT costo_unitario FROM biblioteca_cu WHERE id=?',(i,)).fetchone()[0])),2)==red(g.declarado,2)
                a=db.acu_de_pool(c,'bib',i)
                parte=c.execute('INSERT INTO partidas(proyecto_id,item,descripcion,unidad,metrado,precio_unitario,nivel,es_titulo) VALUES (?,?,?,?,1,0,1,0)',
                    (np,str(n+1),'Prueba','ud')).lastrowid
                assert db.copiar_items_acu(c,parte,a['items'],proyecto_id=np)==len(g.lineas)
                assert red(D(str(db._recalcular_pu(c,parte))),2)==red(g.declarado,2)
            c.execute('ROLLBACK TO copia_catalogo');c.execute('RELEASE copia_catalogo')
            assert antes==db.calcular_totales(pid,conn=c)
            # Editar un precio de un recurso residual aislado de los recursos
            # del proyecto, comprobar que no altera ninguna partida.
            i=next(iter(m['recursos']))
            c.execute('SAVEPOINT editar_catalogo')
            c.execute('UPDATE recursos SET precio=precio+1 WHERE id=?',(int(i),))
            assert antes==db.calcular_totales(pid,conn=c)
            c.execute('ROLLBACK TO editar_catalogo');c.execute('RELEASE editar_catalogo')
        return {**r,'familia':v.familia,'revision':v.revision,'estado':'superado','conceptos':len(cat.conceptos),'relaciones':len(cat.relaciones)}

if __name__=='__main__':
    with TemporaryDirectory() as tmp:
        os.environ['XDG_DATA_HOME']=tmp;os.environ['APPDATA']=tmp;os.environ['QT_QPA_PLATFORM']='offscreen'
        print(json.dumps(validar(Path(sys.argv[1]).read_bytes(),sys.argv[2].encode('ascii'),Path(sys.argv[3]).read_bytes())))
