# SPDX-License-Identifier: GPL-3.0-or-later
"""Pruebas de representación sin depender de un escritorio gráfico."""
from decimal import Decimal as D
from html.parser import HTMLParser
from io import BytesIO
import os
from pathlib import Path
import unittest

from openpyxl import Workbook, load_workbook
from core.reporte_mediciones_nativas import (
    CABECERAS, datos_planilla, hoja_nativa, numero_excel, tabla_html, decimal_texto)
from core.planilla_nativa_ole import activar_planilla_ole, leer_planilla_ole
from core.revision_mediciones_ole import crear_revision_ole, preparar_revision_ole
from test_planilla_nativa_ole import conectar, esquema, partida


class Tabla(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.rows = []
        self.row = None
        self.cell = None

    def handle_starttag(self, tag, attrs):
        if tag == 'tr':
            self.row = []
        elif tag in ('td', 'th'):
            self.cell = ''

    def handle_endtag(self, tag):
        if tag in ('td', 'th'):
            self.row.append(self.cell)
            self.cell = None
        elif tag == 'tr':
            self.rows.append(self.row)
            self.row = None

    def handle_data(self, data):
        if self.cell is not None:
            self.cell += data


class ComprobarInforme:
    def comprobar(self, c, ids):
        grupos = []
        for pid in ids:
            p = c.execute('SELECT * FROM partidas WHERE id=?', (pid,)).fetchone()
            g = datos_planilla(c, pid)
            a = leer_planilla_ole(c, pid)['actual']
            self.assertEqual(g['total'], a['total'])
            tabla = Tabla()
            tabla.feed(tabla_html(g, p['unidad'], ','))
            self.assertEqual(tabla.rows[0], list(CABECERAS))
            self.assertEqual(len(tabla.rows), len(a['filas']) + 2)
            for fila, fuente, html in zip(g['filas'], a['filas'], tabla.rows[1:-1]):
                self.assertEqual(fila[1], bytes.fromhex(fuente['comentario_hex']).decode('cp1252'))
                self.assertEqual(fila[2], bytes.fromhex(fuente['formula_hex'] or '').decode('cp1252'))
                self.assertEqual(list(fila[3:7]), fuente['dimensiones'])
                self.assertEqual(fila[7], fuente['parcial_redondeado'])
                self.assertEqual(html, list(fila[:3]) + [decimal_texto(v, ',') for v in fila[3:]])
            self.assertEqual(tabla.rows[-1][-1], decimal_texto(g['total'], ','))
            grupos.append((p, g))
        w = Workbook()
        ws = hoja_nativa(w, {'nombre': 'Prueba'}, grupos)
        buf = BytesIO()
        w.save(buf)
        buf.seek(0)
        ws = load_workbook(buf)['Metrados nativos']
        r = 4
        for p, g in grupos:
            self.assertEqual(ws.cell(r, 1).value, f"{p['item'] or ''}   {p['descripcion'] or ''}")
            self.assertIn(f"{g['precision']} decimales", ws.cell(r+1, 1).value)
            self.assertEqual([ws.cell(r+2, i).value for i in range(1, 9)], list(CABECERAS))
            r += 3
            for fila in g['filas']:
                for i, v in enumerate(fila, 1):
                    celda = ws.cell(r, i)
                    self.assertNotEqual(celda.data_type, 'f')
                    if i <= 3:
                        self.assertEqual(celda.value or '', v)
                    elif v is None:
                        self.assertIsNone(celda.value)
                    else:
                        self.assertEqual(D(str(celda.value)), D(v))
                r += 1
            self.assertEqual(D(str(ws.cell(r, 8).value)), D(g['total']))
            r += 2
        return sum(len(g['filas']) for _, g in grupos)


class InformeSintetico(unittest.TestCase, ComprobarInforme):
    def test_formula_heredada_ceros_y_ausencias(self):
        from test_planilla_nativa_ole import MotorNativo
        m = MotorNativo()
        m.setUp()
        try:
            activar_planilla_ole(m.c, m.i, 2, m.p, version=0, confirmar=True)
            activar_planilla_ole(m.c, m.i, 3, m.q, version=0, confirmar=True)
            self.assertEqual(self.comprobar(m.c, [m.p, m.q]), 4)
            self.assertEqual(datos_planilla(m.c, m.p)['filas'][1][2], 'a*b')
            self.assertEqual(datos_planilla(m.c, m.q)['filas'][0][4:], ('0', None, None, '1.125'))
        finally:
            m.doCleanups()

    def test_textos_no_ejecutables_y_precision(self):
        g = {'filas': [('1', '=1+2<&', '+1', '123456789012345.6', '0', None, '1.20', '1.200')],
             'total': '1.200', 'precision': 3, 'version': 0}
        w = Workbook()
        hoja_nativa(w, {'nombre': '=2+2'}, [({'id': 1, 'item': '1', 'descripcion': '=a', 'unidad': 'm'}, g)])
        b = BytesIO()
        w.save(b)
        w = load_workbook(b)
        ws = w['Metrados nativos']
        self.assertEqual(ws['B7'].value, '=1+2<&')
        self.assertEqual(ws['B7'].data_type, 's')
        self.assertEqual(ws['C7'].data_type, 's')
        self.assertEqual(ws['D7'].value, '123456789012345.6')
        self.assertEqual(ws['D7'].data_type, 's')
        self.assertEqual(ws['E7'].value, 0)
        self.assertIsNone(ws['F7'].value)
        self.assertEqual(ws['G7'].number_format, '0.00')
        self.assertEqual(ws['H7'].number_format, '0.000')
        self.assertIn('=1+2&lt;&amp;', tabla_html(g))


@unittest.skipUnless(os.environ.get('OLE_ORIGINALES'), 'Requiere originales del artefacto.')
class InformeOriginales(unittest.TestCase, ComprobarInforme):
    def test_reapertura_xlsx_y_html(self):
        from core.auditoria_mediciones_menfis import auditar_mediciones_menfis
        from core.auditoria_menfis_ole import CFB
        c = conectar(':memory:')
        self.addCleanup(c.close)
        esquema(c)
        ids = []
        archivos = 0
        for p in sorted(Path(os.environ['OLE_ORIGINALES']).glob('*.men')):
            b = p.read_bytes()
            if not b.startswith(CFB) or auditar_mediciones_menfis(b) is None:
                continue
            m = preparar_revision_ole(b)
            i = crear_revision_ole(c, b, confirmar=True)
            archivos += 1
            for o in m['grupos']:
                pid = partida(c, o)
                activar_planilla_ole(c, i, o['relacion'], pid, version=0, confirmar=True)
                ids.append(pid)
        self.assertEqual((archivos, len(ids), self.comprobar(c, ids)), (10, 336, 3730))


class IntegracionInformes(unittest.TestCase):
    def test_exportacion_mixta_y_seleccion_de_subpresupuesto(self):
        from tempfile import TemporaryDirectory
        from unittest.mock import patch
        from core import database as db, exporter, pdf_reports, temas
        from test_planilla_nativa_ole import MotorNativo
        m = MotorNativo()
        m.setUp()
        try:
            activar_planilla_ole(m.c, m.i, 2, m.p, version=0, confirmar=True)
            activar_planilla_ole(m.c, m.i, 3, m.q, version=0, confirmar=True)
            m.c.executescript("""
              ALTER TABLE proyectos ADD COLUMN nombre TEXT DEFAULT 'Prueba';
              ALTER TABLE proyectos ADD COLUMN moneda TEXT DEFAULT 'PEN';
              ALTER TABLE proyectos ADD COLUMN sub_presupuesto TEXT DEFAULT 'Principal';
              ALTER TABLE sub_presupuestos ADD COLUMN proyecto_id INTEGER;
              ALTER TABLE sub_presupuestos ADD COLUMN nombre TEXT;
              ALTER TABLE acero_detalle ADD COLUMN id INTEGER;
              ALTER TABLE acero_detalle ADD COLUMN orden INTEGER;
              INSERT INTO sub_presupuestos VALUES(2,1,1,'Secundario');
              INSERT INTO partidas(proyecto_id,item,descripcion,unidad,metrado,precio_unitario)
              VALUES(1,'99','Medición convencional','m',12,1);
            """)
            m.c.execute('UPDATE partidas SET sub_presupuesto_id=2 WHERE id=?', (m.q,))
            m.c.commit()
            with TemporaryDirectory() as tmp:
                ruta = Path(tmp)/'prueba.db'
                dest = conectar(ruta)
                m.c.backup(dest)
                dest.close()
                def abrir():
                    return conectar(ruta)
                with patch.object(db, 'get_db', abrir), patch.object(exporter, 'get_db', abrir), \
                     patch.object(pdf_reports, 'get_db', abrir), patch.object(temas, 'activo', return_value=None), \
                     patch.object(pdf_reports, 'get_formato', return_value={'rep_encabezado_oculto': '1',
                                                                          'rep_pie_oculto': '1'}):
                    wb = load_workbook(exporter.exportar_metrados(1))
                    self.assertEqual(wb.sheetnames, ['Metrados', 'Metrados nativos'])
                    self.assertEqual(wb['Metrados nativos'].page_setup.orientation, 'landscape')
                    values = lambda ws: [c.value for row in ws for c in row if c.value is not None]
                    native = values(wb['Metrados nativos'])
                    normal = values(wb['Metrados'])
                    self.assertIn('a*b', native)
                    self.assertIn('Secundario', native)
                    self.assertNotIn('a*b', normal)
                    self.assertTrue(any('Medición convencional' in str(v) for v in normal))
                    wb2 = load_workbook(exporter.exportar_metrados(1, sub=2))
                    self.assertNotIn('a*b', values(wb2['Metrados nativos']))
                    self.assertIn(1.125, values(wb2['Metrados nativos']))
                    c = abrir()
                    items = [{'partida': dict(p)} for p in c.execute('SELECT * FROM partidas')]
                    proy = dict(c.execute('SELECT * FROM proyectos').fetchone())
                    c.close()
                    html = pdf_reports._html_metrados(1, proy, items)
                    self.assertIn('Expresión activa', html)
                    self.assertIn('a*b', html)
                    self.assertIn('1.125', html)
                    self.assertIn('Medición convencional', html)
                    self.assertIn('Secundario', html)
                    self.assertNotIn('a*b', pdf_reports._html_metrados(1, proy, items, solo_acero=True))
                    salida = Path(tmp)/'destino.db'
                    salida.write_bytes(b'no eliminar')
                    with self.assertRaises(ValueError):
                        exporter.exportar_proyecto_db(1, str(salida))
                    self.assertEqual(salida.read_bytes(), b'no eliminar')
        finally:
            m.doCleanups()
