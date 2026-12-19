# SPDX-License-Identifier: GPL-3.0-or-later
"""Pruebas dirigidas de presentación y exportación de recursos Otros."""
import unittest
from unittest.mock import patch
from decimal import Decimal as D
from openpyxl import load_workbook
from core import database as d, exporter, pdf_reports
from core.formula_polinomica import calcular_por_iu
from core.precision_proyecto import usar_precision_por_id
import test_materializacion_nativa_ic as base
from test_proyeccion_presupuesto_nativo_ic import muestra
from test_descompuestos_obra_ic import compuesto, recurso, linea


class TestReportesOtrosIC(unittest.TestCase):
    def setUp(self):
        self.fixture=base.TestMaterializacionNativaIC()
        self.fixture.setUp()
        self.addCleanup(self.fixture.tearDown)
        r=muestra(q=1.234,importe=2.54)
        r[b'ICPART']=(compuesto().replace(linea(b'R2',(.5,0,0)),
                        linea(b'R2',(.5,0,0),t=2),1),b'')
        r[b'ICR2']=(recurso(0,(2.01,0,0)),b'')
        self.pid=self.fixture.materializar(r)['proyecto_id']
        self.fixture.c.commit()
        self.proy=dict(self.fixture.c.execute('SELECT * FROM proyectos WHERE id=?',(self.pid,)).fetchone())
        d.set_decimales_metrado(2)
        d.set_decimales_ppto(2)
        d.set_decimales_cant_acu(2)

    def test_xlsx_presupuesto_precisiones_separadas(self):
        ws=load_workbook(exporter.exportar_presupuesto(self.pid)).active
        fila=next(f for f in ws.iter_rows() if f[4].value==1.234)
        self.assertTrue(fila[4].number_format.endswith('.000'))
        self.assertTrue(fila[5].number_format.endswith('.000'))
        self.assertEqual(fila[6].value,2.54)
        self.assertTrue(fila[6].number_format.endswith('.00'))
        self.assertEqual(d.get_decimales_metrado(),2)
        self.assertEqual(d.get_decimales_pu(),2)

    def test_xlsx_otros_no_pierde_importes(self):
        ws=load_workbook(exporter.exportar_acus(self.pid)).active
        otros=next(f for f in ws.iter_rows() if f[0].value=='OTRO')
        self.assertEqual(otros[7].value,1.01)
        self.assertTrue(otros[5].number_format.endswith('.0000'))
        self.assertEqual(next(f[7].value for f in ws.iter_rows()
                              if f[0].value=='COSTO UNITARIO TOTAL'),2.06)
        ws=load_workbook(exporter.exportar_insumos(self.pid)).active
        self.assertEqual(next(f[5].value for f in ws.iter_rows()
                              if f[0].value=='OTRO   Otros'),1.25)
        self.assertEqual(next(f[5].value for f in ws.iter_rows()
                              if f[0].value=='TOTAL COSTO DIRECTO'),2.54)
        self.assertEqual(d.get_decimales_cant_acu('OTRO'),2)

    def test_cuerpo_html_otros_y_precisiones(self):
        items,tot=d.calcular_totales(self.pid)
        # Solo se sustituye la medición tipográfica; no se prueba Qt ni
        # la maquetación aquí. El cuerpo HTML y los datos sí son reales.
        with patch.object(pdf_reports,'_ancho_codigo_px',return_value=100):
            h=pdf_reports._html_presupuesto(self.pid,self.proy,items,tot)
        self.assertIn('1,234',h)
        self.assertIn('2,060',h)
        h=pdf_reports._html_acus(self.pid,self.proy,items)
        self.assertIn('OTROS',h);self.assertIn('pill-otro',h);self.assertIn('1,01',h)
        h=pdf_reports._html_insumos(self.pid,self.proy)
        self.assertIn('Subtotal Otros',h);self.assertIn('1,25',h)
        self.assertIn('2,54',h)

    def test_indice_no_asignado_no_genera_formula(self):
        resultado=calcular_por_iu(self.pid)
        self.assertFalse(resultado['ok'])
        self.assertFalse(resultado['monomios'])
        fila=next(r for r in resultado['ius'] if r['tipo']=='OTRO')
        self.assertEqual(fila['codigo'],'00')
        self.assertEqual(D(str(fila['monto'])),D('1.25'))
        self.assertFalse(fila['asignado'])

    def test_contexto_presentacion_restaurado(self):
        with self.assertRaises(RuntimeError):
            with usar_precision_por_id(self.pid):
                self.assertEqual(d.get_decimales_metrado(),3)
                self.assertEqual(d.get_decimales_cant_acu('OTRO'),4)
                raise RuntimeError('prueba')
        self.assertEqual(d.get_decimales_metrado(),2)
        self.assertEqual(d.get_decimales_cant_acu('OTRO'),2)


if __name__=='__main__':unittest.main()
