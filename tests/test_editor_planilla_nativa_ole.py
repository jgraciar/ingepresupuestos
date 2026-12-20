# SPDX-License-Identifier: GPL-3.0-or-later
"""Pruebas del editor con Qt offscreen y base SQLite temporal."""
import os
os.environ.setdefault('QT_QPA_PLATFORM','offscreen')
from pathlib import Path
from tempfile import TemporaryDirectory
from decimal import Decimal as D
import unittest
from unittest.mock import patch
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QApplication,QDialog,QMessageBox
from core.revision_mediciones_ole import crear_revision_ole,_sha
from core.planilla_nativa_ole import activar_planilla_ole,leer_planilla_ole,editar_planilla_ole
from test_planilla_nativa_ole import conectar,esquema,partida
from test_revision_mediciones_ole import grupo
from views.planilla_nativa_ole_dialog import PlanillaNativaOLEDialog
from utils.i18n import set_idioma


class EditorNativoOLE(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app=QApplication.instance() or QApplication([])
        set_idioma('es')

    def setUp(self):
        self.tmp=TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
        self.ruta=Path(self.tmp.name)/'editor.db'
        c=conectar(self.ruta);esquema(c)
        c.execute("ALTER TABLE proyectos ADD COLUMN estado TEXT DEFAULT 'elaboracion'")
        g=grupo(2,15,[(69,(D('1.125'),D(2),D(1),D(0)),b'a*b'),
                      (0,(D(4),D(3),D(1),D(0)),b''),
                      (80,(D(0),)*4,b'')])
        b=b'fuente sintetica'
        with patch('core.revision_mediciones_ole.preparar_revision_ole',
            return_value={'sha256':_sha(b),'precision':3,'grupos':[g]}):
            rev=crear_revision_ole(c,b,confirmar=True)
        self.p=partida(c,g);activar_planilla_ole(c,rev,2,self.p,version=0,confirmar=True)
        c.commit();c.close()
        self.db=patch('views.planilla_nativa_ole_dialog.get_db',side_effect=lambda:conectar(self.ruta))
        self.db.start();self.addCleanup(self.db.stop)
        self.warn=patch.object(QMessageBox,'warning');self.warn.start();self.addCleanup(self.warn.stop)

    def leer(self):
        c=conectar(self.ruta)
        try:return leer_planilla_ole(c,self.p)
        finally:c.close()

    def dialogo(self,editable=True):
        d=PlanillaNativaOLEDialog(self.p,editable=editable)
        self.addCleanup(d.deleteLater)
        return d

    def test_previsualizar_editar_y_guardar_lote(self):
        d=self.dialogo()
        original=self.leer()
        self.assertEqual(d.tabla.item(0,3).text(),'1,125')
        self.assertEqual(d.tabla.item(0,6).text(),'0')
        self.assertFalse(d.tabla.item(2,3).flags() & Qt.ItemIsEditable)
        d.tabla.item(0,2).setText('a*b*2')
        d.tabla.item(0,3).setText('2,125')
        self.assertEqual(d.tabla.item(1,7).text(),'24,000')
        self.assertEqual(d.grupo['actual']['total'],'32.500')
        self.assertEqual(self.leer(),original)
        d._guardar()
        self.assertEqual(d.result(),QDialog.Accepted)
        g=self.leer()
        self.assertEqual(g['actual']['total'],'32.500')
        self.assertEqual(g['ids'],original['ids'])
        self.assertEqual(g['version'],1)

    def test_formula_invalida_y_cancelar(self):
        d=self.dialogo();original=self.leer()
        d.tabla.item(0,2).setText('a/0')
        self.assertEqual(d.tabla.item(0,2).text(),'a*b')
        self.assertEqual(d.cambios,[])
        d.tabla.item(0,3).setText('2,125')
        with patch.object(QMessageBox,'question',return_value=QMessageBox.Yes):
            d.reject()
        self.assertEqual(self.leer(),original)

    def test_solo_lectura_y_estado_cambiado(self):
        ro=self.dialogo(False)
        self.assertFalse(ro.tabla.item(0,2).flags() & Qt.ItemIsEditable)
        d=self.dialogo();original=self.leer()
        d.tabla.item(0,3).setText('2')
        c=conectar(self.ruta)
        c.execute("UPDATE proyectos SET estado='aprobado'");c.commit();c.close()
        d._guardar()
        self.assertEqual(self.leer(),original)
        self.assertNotEqual(d.result(),QDialog.Accepted)

    def test_version_obsoleta(self):
        d=self.dialogo();d.tabla.item(0,3).setText('2')
        c=conectar(self.ruta)
        otro=editar_planilla_ole(c,self.p,1,version=0,dimensiones=['3','2','1','0'])
        c.commit();c.close()
        d._guardar()
        self.assertEqual(self.leer(),otro)


if __name__=='__main__':unittest.main()
