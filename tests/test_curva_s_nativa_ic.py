# SPDX-License-Identifier: GPL-3.0-or-later
"""Curva S con importes congelados, fechas acreditadas y rectificaciones."""
import unittest
from unittest.mock import patch
from core import database as d, curva_s as cs, valorizacion as v
import test_valorizaciones_nativas_ic as fixtures


class TestCurvaSNativaIC(unittest.TestCase):
    def setUp(self):
        self.f = fixtures.TestValorizacionesNativasIC()
        self.f.setUp()
        self.addCleanup(self.f.doCleanups)
        self.c, self.pid, self.part = self.f.c, self.f.pid, self.f.part
    
    def incorporar(self):
        ids = self.f.incorporar()
        self.c.commit()
        return ids

    def test_importes_fechas_y_sin_plan(self):
        # El coste al día no prueba el inicio. La fecha queda sin inventar.
        self.c.execute("UPDATE proyectos SET fecha_inicio='',costo_al='2027-01-01',plazo=1 WHERE id=?", (self.pid,))
        self.c.commit()
        self.incorporar()
        for base in ('semana','mes','mes_cal'):
            r = cs.curva_s_comparada(self.pid,base)
            self.assertEqual(r['fecha_inicio'],'')
            self.assertEqual(r['origen_eje'],'2026-01-31')
            self.assertEqual(r['origen_nativo'],'IC')
            self.assertEqual([x['hasta'] for x in r['reales']],['2026-01-31','2026-02-28'])
            self.assertEqual([x['act_val'] for x in r['reales']],[.51,.50])
            self.assertEqual([x['acu_val'] for x in r['reales']],[.51,1.01])
            self.assertEqual(len(r['real_pts']),2)
            self.assertGreater(r['reales'][1]['x'],r['reales'][0]['x'])
            self.assertEqual(round(sum(x['x_mon'] or 0 for x in r['filas']),2),1.01)
            self.assertTrue(all(x['p_acu'] is None and x['desviacion'] is None for x in r['filas']))
            self.assertIn('Inicio de obra no acreditado',r['nota_origen'])
            self.assertTrue(all(x['real_bloqueado'] for x in r['filas']))

    def test_override_previo_no_oculta_importes_y_override_nuevo_rechazado(self):
        self.assertTrue(cs.set_override(self.pid,'mes_cal',1,'real',99))
        self.incorporar()
        self.assertFalse(cs.set_override(self.pid,'mes_cal',2,'real',50))
        self.assertTrue(cs.set_override(self.pid,'mes_cal',2,'reprog',60))
        r=cs.curva_s_comparada(self.pid,'mes_cal')
        self.assertEqual(r['filas'][0]['x_mon'],.51)
        self.assertEqual(r['filas'][1]['x_mon'],.50)
        self.assertEqual(r['filas'][1]['r_acu'],60)
        self.assertTrue(cs.set_override(self.pid,'mes_cal',1,'real',None))
        self.assertIsNone(cs.get_overrides(self.pid,'mes_cal').get(1))

    def test_rectificacion_y_prolongacion_del_plazo(self):
        self.c.execute("UPDATE proyectos SET fecha_inicio='2026-01-01',plazo=14 WHERE id=?",(self.pid,))
        self.c.execute("INSERT INTO cronograma_partidas(partida_id,duracion,inicio_dia) VALUES (?,14,1)",(self.part,))
        self.c.commit();self.incorporar()
        c=v.crear_valorizacion(self.pid,'2026-03-01','2026-03-10')
        v.set_metrado_ejecutado(c,self.part,1)
        c=v.crear_valorizacion(self.pid,'2026-03-11','2026-03-20')
        v.set_metrado_ejecutado(c,self.part,-.5)
        r=cs.curva_s_comparada(self.pid,'mes_cal')
        self.assertEqual(r['labels'][:3],['Ene 26','Feb 26','Mar 26'])
        self.assertEqual([x['x_mon'] for x in r['filas'][:3]],[.51,.50,.50])
        self.assertAlmostEqual(r['filas'][2]['x_acu'],1.51/3.03*100)
        self.assertLess(r['reales'][-1]['pct_real'],r['reales'][-2]['pct_real'])
        self.assertEqual(r['filas'][2]['ultimo_corte_real'],'2026-03-20')
        self.assertAlmostEqual(r['filas'][0]['p_acu'],100)
        self.assertAlmostEqual(r['filas'][2]['p_acu'],100)
        self.assertTrue(all(b>a for (a,_),(b,_) in zip(r['real_pts'],r['real_pts'][1:])))

    def test_precision_propia_y_presupuesto_vigente(self):
        self.c.execute("UPDATE partidas SET metrado=3.123,precio_unitario=8 WHERE id=?",(self.part,))
        self.c.commit();self.incorporar()
        previo=d.get_decimales_metrado()
        try:
            d.set_decimales_metrado(0)
            r=cs.curva_s_comparada(self.pid,'mes_cal')
            self.assertEqual(r['total_general'],24.98)
            self.assertEqual(r['decimales_monto'],2)
            self.assertEqual(r['reales'][-1]['acu_val'],1.01)
            self.assertAlmostEqual(r['reales'][-1]['pct_real'],1.01/24.98*100)
            self.assertEqual(d.get_decimales_metrado(),0)
        finally: d.set_decimales_metrado(previo)

    def test_presupuesto_cero_y_escala_de_excesos(self):
        self.incorporar()
        self.c.execute("UPDATE partidas SET metrado=0 WHERE id=?",(self.part,))
        self.c.commit()
        r=cs.curva_s_comparada(self.pid,'mes_cal')
        self.assertEqual(r['filas'][0]['x_mon'],.51)
        self.assertIsNone(r['filas'][0]['x_acu'])
        self.assertFalse(r['real_pts'])
        marcas=cs.marcas_porcentaje({'real_pts':[(1,-20),(2,145)]})
        self.assertLessEqual(marcas[0],-20)
        self.assertGreaterEqual(marcas[-1],145)

    def test_informe_html_mantiene_fechas_y_montos(self):
        self.incorporar()
        r=cs.curva_s_comparada(self.pid,'mes_cal')
        from core import pdf_reports
        proy=dict(self.c.execute("SELECT * FROM proyectos WHERE id=?",(self.pid,)).fetchone())
        # Se aísla solo el render de Qt; el HTML y sus cifras son reales.
        with patch.object(pdf_reports,'_png_curva_s_real_b64',return_value=''):
            html=pdf_reports._html_curva_s(proy,r)
        self.assertIn('Origen IC',html)
        self.assertIn('2026-01-31',html)
        self.assertIn('2026-02-28',html)
        self.assertIn('0.51',html)
        self.assertIn('0.50',html)
        self.assertIn('1.01',html)

    def test_informe_docx_contenido(self):
        import base64
        from io import BytesIO
        from PIL import Image
        from pathlib import Path
        from docx import Document
        from core import pdf_reports, word_reports
        self.incorporar()
        png=BytesIO()
        Image.new('RGB',(16,16),'white').save(png,format='PNG')
        destino=Path(self.f.f.f.temporal.name)/'curva.docx'
        # Se excluyen únicamente el gráfico Qt y el ajuste tipográfico Qt.
        with patch.object(pdf_reports,'_png_curva_s_real_b64',
                          return_value=base64.b64encode(png.getvalue()).decode()), \
             patch.object(word_reports,'_guardar_doc',side_effect=lambda doc,ruta:doc.save(ruta)):
            word_reports.generar_word_curva_s(self.pid,str(destino))
        doc=Document(destino)
        self.assertTrue(any('Origen IC' in p.text for p in doc.paragraphs))
        celdas=[c.text for tabla in doc.tables for fila in tabla.rows for c in fila.cells]
        self.assertTrue(any('2026-01-31' in c for c in celdas))
        self.assertTrue(any('2026-02-28' in c for c in celdas))
        self.assertIn('0.50',celdas)
        self.assertIn('1.01',celdas)

    def test_programacion_con_inicio_posterior_y_calendario_laboral(self):
        self.c.execute("UPDATE proyectos SET fecha_inicio='2026-02-01',plazo=7,"
                       "salta_no_laborables=1,feriados='2026-02-03' WHERE id=?",(self.pid,))
        self.c.execute("INSERT INTO cronograma_partidas(partida_id,duracion,inicio_dia) VALUES (?,7,1)",(self.part,))
        self.c.commit();self.incorporar()
        r=cs.curva_s_comparada(self.pid,'semana')
        self.assertEqual(r['origen_eje'],'2026-01-31')
        # La primera ventana acaba 6/2: domingo 1 y festivo 3 se excluyen.
        self.assertAlmostEqual(r['filas'][0]['p_acu'],4/7*100)
        self.assertAlmostEqual(r['filas'][1]['p_acu'],100)
        self.assertEqual(r['reales'][0]['hasta'],'2026-01-31')
