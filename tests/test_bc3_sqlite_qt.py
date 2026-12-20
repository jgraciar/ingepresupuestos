# SPDX-License-Identifier: GPL-3.0-or-later
"""Regresión de fase 7A: SQLite -> BC3 -> SQLite -> BC3 y entrada Qt.

No usa binarios propietarios ni presupuestos privados.
"""
from pathlib import Path
import shutil
import pytest


@pytest.fixture
def obra(tmp_path, monkeypatch):
    from core import database as db, config
    ruta=tmp_path/'prueba.db'
    shutil.copyfile(Path(__file__).resolve().parents[1]/'presupuestos_seed.db',ruta)
    monkeypatch.setattr(db,'DB_PATH',ruta)
    monkeypatch.setattr(config,'DB_PATH',ruta)
    db.init_db()
    prev=(db.get_decimales_ppto(),db.get_decimales_metrado(),
          {t:db.get_decimales_cant_acu(t) for t in ('MO','MAT','EQ','SC')})
    db.set_decimales_ppto(2)
    db.set_decimales_metrado(2)
    db.set_decimales_cant_acu(4)
    conn=db.get_db()
    try:
        propietario=conn.execute(
            "INSERT INTO usuarios(nombre,email,password_hash,rol) VALUES ('Propietario prueba','prueba-bc3@test.invalid','no-login','usuario')").lastrowid
        pid=conn.execute(
            "INSERT INTO proyectos(nombre,moneda,gf_pct,utilidad_pct,igv_pct,usuario_id) VALUES ('Obra prueba BC3','Euros',13,6,21,?)",
            (propietario,)).lastrowid
        conn.execute(
            "INSERT INTO partidas(proyecto_id,item,descripcion,es_titulo,nivel,especificaciones) VALUES (?,'01','Albañilería',1,1,?)",
            (pid,'Código BC3: CAP-ALB'))
        p=conn.execute(
            "INSERT INTO partidas(proyecto_id,item,descripcion,unidad,metrado,precio_unitario,nivel,especificaciones) VALUES (?,'01.01','Fábrica de ladrillo','m2',2,17.50,2,?)",
            (pid,'Código BC3: E07LAD001\n\nDescripción técnica')).lastrowid
        for nombre,tipo,unidad,precio,cantidad in [('Oficial BC3','MO','h',20,.5),('Ladrillo BC3','MAT','ud',7.5,1)]:
            rid=conn.execute("INSERT INTO recursos(descripcion,tipo,unidad,precio) VALUES (?,?,?,?)",
                             (nombre,tipo,unidad,precio)).lastrowid
            conn.execute("INSERT INTO acu_items(partida_id,recurso_id,cantidad,precio) VALUES (?,?,?,?)",
                         (p,rid,cantidad,precio))
        conn.execute("INSERT INTO metrados_detalle(partida_id,orden,descripcion,n_elementos,largo,parcial) VALUES (?,1,'Muro norte',1,2,2)",(p,))
        conn.commit()
    finally:
        conn.close()
    try:
        yield db,pid,p,ruta,propietario
    finally:
        db.set_decimales_ppto(prev[0])
        db.set_decimales_metrado(prev[1])
        for t,n in prev[2].items():
            db.set_decimales_cant_acu(n,t)


@pytest.mark.parametrize('porcentajes',[False,True])
def test_ida_vuelta_sqlite(obra,tmp_path,porcentajes):
    from core.bc3_presupuesto import exportar_presupuesto_bc3
    from core.bc3_importer import leer_bc3, guardar_presupuesto_bc3
    db,pid,p,_,_=obra
    if porcentajes:
        conn=db.get_db()
        try:
            for nombre,tipo,unidad,tasa in [('Costes indirectos','SC','%ci',2),('Herramientas','EQ','%mo',10)]:
                rid=conn.execute("INSERT INTO recursos(descripcion,tipo,unidad,precio) VALUES (?,?,?,0)",
                                 (nombre,tipo,unidad)).lastrowid
                conn.execute("INSERT INTO acu_items(partida_id,recurso_id,cantidad,precio) VALUES (?,?,?,0)",
                             (p,rid,tasa))
            db._recalcular_pu(conn,p)
            conn.commit()
        finally:
            conn.close()
    primera=tmp_path/'primera.bc3'
    exportar_presupuesto_bc3(pid,primera)
    m=leer_bc3(str(primera))
    pu,total=(18.85,37.70) if porcentajes else (17.50,35.00)
    assert m['conceptos']['OBRA']['precio']==total
    assert m['conceptos']['E07LAD001']['precio']==pu
    assert m['descomp']['OBRA'][0][0]=='CAP-ALB'
    assert m['descomp']['CAP-ALB'][0][0]=='E07LAD001'
    assert m['k']['gg']==13 and m['k']['bi']==6 and m['k']['iva']==21
    assert m['mediciones'][0]['total']==2
    nuevo,_,_=guardar_presupuesto_bc3(str(primera))
    filas,totales=db.calcular_totales(nuevo)
    partidas=[x['partida'] for x in filas if not x['partida']['es_titulo']]
    assert len(partidas)==1
    assert partidas[0]['metrado']==2 and partidas[0]['precio_unitario']==pu
    assert totales['cd']==total and totales['total']==total  # pie nominal inactivo al importar
    conn=db.get_db()
    try:
        proy=conn.execute("SELECT moneda,gf_pct,utilidad_pct,igv_pct FROM proyectos WHERE id=?",(nuevo,)).fetchone()
        assert tuple(proy)==('Euros',13,6,21)
        met=conn.execute("SELECT descripcion,n_elementos,largo,parcial FROM metrados_detalle WHERE partida_id=?",(partidas[0]['id'],)).fetchone()
        assert tuple(met)==('Muro norte',1,2,2)
        assert partidas[0]['especificaciones']=='Código BC3: E07LAD001\n\nDescripción técnica'
        if porcentajes:
            acu,_=db.get_acu_items(conn,partidas[0]['id'])
            assert {x['unidad']:x['cantidad'] for x in acu if x['unidad'].startswith('%')}=={'%ci':2,'%mo':10}
    finally:
        conn.close()
    segunda=tmp_path/'segunda.bc3'
    exportar_presupuesto_bc3(nuevo,segunda)
    releido=leer_bc3(str(segunda))
    assert releido['conceptos']['OBRA']['precio']==total
    assert releido['k']==m['k']
    assert releido['textos']['E07LAD001']==m['textos']['E07LAD001']
    assert releido['textos']['CAP-ALB']==m['textos']['CAP-ALB']


@pytest.mark.parametrize('caso,mensaje',[
    ('metrado','metrado almacenado'),
    ('rendimiento','cantidad de recurso'),
    ('desperdicio','desperdicio'),
    ('pie','pie efectivo'),
])
def test_rechazo_sin_sobrescribir(obra,tmp_path,caso,mensaje):
    from core.bc3_presupuesto import exportar_presupuesto_bc3
    from core.bc3_exporter import ErrorExportacionBC3
    db,pid,p,_,_=obra
    conn=db.get_db()
    try:
        if caso=='metrado':
            conn.execute("UPDATE partidas SET metrado=2.001 WHERE id=?",(p,))
        elif caso=='rendimiento':
            conn.execute("UPDATE acu_items SET cantidad=0.50001 WHERE partida_id=? AND id=(SELECT MIN(id) FROM acu_items WHERE partida_id=?)",(p,p))
        elif caso=='desperdicio':
            conn.execute("UPDATE acu_items SET desperdicio=5 WHERE partida_id=?",(p,))
        else:
            conn.execute("INSERT INTO pie_rubros(proyecto_id,codigo,nombre,pct,tipo,activo,orden) VALUES (?,'AJUSTE','Ajuste',5,'pct_cd',1,1)",(pid,))
        conn.commit()
    finally:
        conn.close()
    destino=tmp_path/'previo.bc3'
    destino.write_bytes(b'previo')
    with pytest.raises(ErrorExportacionBC3,match=mensaje):
        exportar_presupuesto_bc3(pid,destino)
    assert destino.read_bytes()==b'previo'


def test_proteccion_bd_y_permisos(obra,tmp_path):
    from core.bc3_presupuesto import exportar_presupuesto_bc3
    from core.bc3_exporter import ErrorExportacionBC3
    from core.comparar_presupuestos import ComparacionInvalida
    from models.usuario import Usuario
    _,pid,_,ruta,propietario=obra
    with pytest.raises(ErrorExportacionBC3,match='base activa'):
        exportar_presupuesto_bc3(pid,ruta)
    destino=tmp_path/'denegado.bc3'
    externo=Usuario(id=propietario+100000,nombre='Externo',rol='usuario')
    with pytest.raises(ComparacionInvalida):
        exportar_presupuesto_bc3(pid,destino,externo)
    assert not destino.exists()


def test_exportar_desde_qt(obra,tmp_path,monkeypatch):
    from PySide6.QtWidgets import QApplication,QFileDialog,QMessageBox
    from views.exportar_view import ExportarView,_ExportWorker
    from models.usuario import Usuario
    from core.bc3_importer import leer_bc3
    _,pid,_,_,propietario=obra
    app=QApplication.instance() or QApplication([])
    destino=tmp_path/'interfaz.bc3'
    errores=[]
    monkeypatch.setattr('views.aviso_partidas_dialog.confirmar_salida',lambda *a:True)
    monkeypatch.setattr(QMessageBox,'question',lambda *a,**k:QMessageBox.No)
    monkeypatch.setattr(QMessageBox,'information',lambda *a,**k:None)
    monkeypatch.setattr(QMessageBox,'critical',lambda *a,**k:errores.append(a[-1]))
    monkeypatch.setattr(QFileDialog,'getSaveFileName',lambda *a,**k:(str(destino),''))
    monkeypatch.setattr(_ExportWorker,'start',lambda self:self.run())
    vista=ExportarView(usuario=Usuario(id=propietario,nombre='Prueba',rol='usuario'))
    try:
        vista.cmb_proy.setCurrentIndex(vista.cmb_proy.findData(pid))
        assert vista._cards['bc3'].isEnabled()
        vista._cards['bc3'].click()
        assert not destino.exists()
        respuestas=iter([QMessageBox.Yes,QMessageBox.No])
        monkeypatch.setattr(QMessageBox,'question',lambda *a,**k:next(respuestas))
        vista._cards['bc3'].click()
        assert not errores
        assert destino.exists()
        assert leer_bc3(str(destino))['conceptos']['OBRA']['precio']==35.0
    finally:
        vista.close()
