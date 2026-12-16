# SPDX-License-Identifier: GPL-3.0-or-later
"""Pruebas del diálogo y de la reutilización real en un presupuesto."""
from contextlib import closing
from pathlib import Path
import shutil
import sqlite3
import time
from unittest.mock import patch
from PySide6.QtWidgets import QApplication
from PySide6.QtTest import QTest
import test_biblioteca_v8 as fixture
from core import database as db
from core.importacion_biblioteca_v8 import preparar_importacion_v8,importar_preparacion_v8
from views import importar_v8_dialog as vista
from views import catalogos_v8_dialog as archivo


def _esperar(dlg):
    limite=time.monotonic()+15
    while dlg._trabajo is not None and time.monotonic()<limite:
        QTest.qWait(20)
    assert dlg._trabajo is None


def test_revision_confirmacion_y_consulta_ui():
    app=QApplication.instance() or QApplication([])
    f=fixture.BibliotecaV8Test()
    f.setUp()
    try:
        with patch.object(vista,"tr",lambda s:s),patch.object(archivo,"tr",lambda s:s):
            dlg=vista.DialogoImportarV8()
            try:
                assert not dlg.confirmar.isEnabled()
                dlg.ruta.setText(str(f.origen))
                dlg.revisar.click()
                _esperar(dlg)
                assert dlg.preparacion is not None,dlg.estado.text()
                assert dlg.confirmar.isEnabled()
                assert "Precios descompuestos que se importarán: 1" in dlg.informe.toPlainText()
                dlg.divisa.setText("USD")
                assert not dlg.confirmar.isEnabled()
                dlg.divisa.setText("EUR")
                dlg.revisar.click()
                _esperar(dlg)
                dlg.confirmar.click()
                _esperar(dlg)
                assert dlg.resultado["n_creados"]==1,dlg.estado.text()
            finally:
                dlg.close()
                dlg.deleteLater()
                app.processEvents()
            consulta=archivo.DialogoCatalogosV8()
            try:
                consulta.buscar.setText("Material")
                assert consulta.tabla.rowCount()==1
                assert consulta.tabla.item(0,0).text()=="M01"
                consulta.tabla.selectRow(0)
                assert consulta.incorporar.isEnabled()
            finally:
                consulta.close()
                consulta.deleteLater()
                app.processEvents()
    finally:
        f.doCleanups()


def test_precio_importado_utilizable_en_presupuesto(tmp_path):
    from core.partidas_ops import insertar_desde_biblioteca
    from core.database import _recalcular_pu
    from zipfile import ZipFile
    from test_integracion_v8 import tabla_b,tabla_c,tabla_r
    seed=Path(__file__).resolve().parent.parent/"presupuestos_seed.db"
    destino=tmp_path/"proyecto.db"
    shutil.copyfile(seed,destino)
    fuente=tmp_path/"nativo.zip"
    with ZipFile(fuente,"w") as z:
        z.writestr("obra.pz8",b"8.0 ")
        for n,t in (("B",tabla_b),("C",tabla_c),("R",tabla_r)):
            z.writestr("obra"+n+".pt8",t())
    with patch.object(db,"DB_PATH",destino),patch.object(db,"al_guardar",None):
        with patch.object(db,"_DECIMALES_PPTO",2),patch.object(db,"_DECIMALES_METRADO",2),patch.object(db,"_DECIMALES_CANT_ACU",{"MO":4,"MAT":4,"EQ":4,"SC":4}):
            db.init_db()
            p=preparar_importacion_v8(fuente,divisa="EUR")
            r=importar_preparacion_v8(p,confirmar=True)
            from core.catalogos_archivados_v8 import cargar_catalogo_v8
            _,mapa=cargar_catalogo_v8(r["id_importacion_nativa"])
            with closing(db.get_db()) as c,c:
                pid=c.execute("SELECT id FROM proyectos ORDER BY id LIMIT 1").fetchone()[0]
                partida=insertar_desde_biblioteca(c,pid,mapa["U01"][0],"99999.01",None)
                assert partida is not None
                assert _recalcular_pu(c,partida)==10.0
                assert c.execute("SELECT cantidad,precio FROM acu_items WHERE partida_id=?",(partida,)).fetchone()[0]==2
