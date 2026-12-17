# SPDX-License-Identifier: GPL-3.0-or-later
import os
os.environ.setdefault("QT_QPA_PLATFORM","offscreen")
import unittest
from unittest.mock import patch
from PySide6.QtWidgets import QApplication
from views.importar_cyp_dialog import DialogoImportarCYP
from core.importacion_obra_cyp import leer_preparacion
from test_proyecto_obra_cyp import fuente

class DialogoCYPTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app=QApplication.instance() or QApplication([])

    def test_revision_huecos_confirmacion_y_mediciones(self):
        with patch("views.importar_cyp_dialog.tr",side_effect=lambda x:x):
            dlg=DialogoImportarCYP()
            try:
                self.assertFalse(dlg.confirmar.isEnabled())
                dlg.ruta.setText("obra.dbd")
                p=fuente(hueco=True)
                dlg.preparacion=p
                dlg.modelo=leer_preparacion(p)
                dlg._mostrar_obra(dlg.modelo)
                dlg._habilitar()
                self.assertFalse(dlg.confirmar.isEnabled())
                self.assertTrue(dlg.archivar.isEnabled())
                self.assertEqual(dlg.tabla.rowCount(),1)
                combo=next(iter(dlg._mediciones.values()))
                self.assertIsNone(combo.currentData())
                combo.setCurrentIndex(1)
                self.assertEqual(combo.currentData(),0)
                dlg.aceptar_riesgo.setChecked(True)
                self.assertTrue(dlg.confirmar.isEnabled())
                with patch.object(dlg,"_iniciar") as iniciar:
                    dlg._confirmar()
                    iniciar.assert_called_once()
                dlg.ruta.setText("otra.dbd")
                self.assertFalse(dlg.confirmar.isEnabled())
                self.assertIsNone(dlg.preparacion)
            finally:
                dlg.close()
                dlg.deleteLater()

if __name__=="__main__":
    unittest.main()
