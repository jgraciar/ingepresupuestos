# SPDX-License-Identifier: GPL-3.0-or-later
import os
os.environ.setdefault("QT_QPA_PLATFORM","offscreen")
import sqlite3
import unittest
from unittest.mock import patch
from PySide6.QtWidgets import QApplication
from views.ejecucion_nativa_dialog import DialogoEjecucionNativa

def datos(alcance="presupuesto_indexado"):
    return {"acumulado":"62.50","diferencia":"0.00","sin_asociar":[],
        "partidas":[{"codigo":"U","descripcion":"Unidad","unidad":"ud","cantidad":"25",
                     "precio":"2.5","importe":"62.50"}],"historial":[],"avisos":[],"alcance":alcance}

class DialogoSaldoCYPTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app=QApplication.instance() or QApplication([])

    def test_confirmacion_explicita_y_activacion(self):
        d=DialogoEjecucionNativa(datos(),proyecto_id=1,permitir_activar=True)
        try:
            self.assertFalse(d.btn_activar.isEnabled())
            self.assertEqual(d.fecha_corte.text(),"")
            self.assertEqual(d.ultima.value(),0)
            d.fecha_corte.setText("2020-06-30")
            d.ultima.setValue(4)
            self.assertFalse(d.btn_activar.isEnabled())
            d.confirmacion.setChecked(True)
            self.assertTrue(d.btn_activar.isEnabled())
            with patch("core.database.get_db",return_value=sqlite3.connect(":memory:")), \
                 patch("core.saldo_inicial_cyp.activar_saldo_inicial",side_effect=ValueError("error")):
                d._activar()
            self.assertFalse(d.activado)
            self.assertEqual(d.error_activacion.text(),"error")
            self.assertTrue(d.btn_activar.isEnabled())
            with patch("core.database.get_db",return_value=sqlite3.connect(":memory:")), \
                 patch("core.saldo_inicial_cyp.activar_saldo_inicial",return_value={"acumulado":"62.50"}) as activar:
                d._activar()
                self.assertEqual(activar.call_args.kwargs,{"fecha_corte":"2020-06-30",
                    "ultima_certificacion":4,"confirmar":True})
            self.assertTrue(d.activado)
        finally:
            d.close()
            d.deleteLater()

    def test_solo_consulta_si_no_autorizado_o_incompleto(self):
        for kwargs,fuente in (({},datos()),({"proyecto_id":1,"permitir_activar":True},datos("recuperacion_indexada")),
            ({"proyecto_id":1,"permitir_activar":True,"saldo":{"fecha_corte":"2020-06-30",
             "ultima_certificacion":4}},datos())):
            d=DialogoEjecucionNativa(fuente,**kwargs)
            try:
                self.assertFalse(hasattr(d,"btn_activar"))
            finally:
                d.close()
                d.deleteLater()

if __name__=="__main__":
    unittest.main()
