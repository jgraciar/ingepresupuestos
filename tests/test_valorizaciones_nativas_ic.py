# SPDX-License-Identifier: GPL-3.0-or-later
"""Integración transaccional de certificaciones de origen en el motor."""
import sqlite3
from pathlib import Path
import unittest
from core import database as d, valorizacion as v
from core.certificacion_nativa_v6 import VarianteNoContrastada
from core.precision_proyecto import PrecisionProyecto, guardar_precision
from core.persistencia_nativa_ic import archivar_revisiones_nativas, archivar_estado_nativo
from core.valorizaciones_nativas_ic import incorporar_certificaciones_nativas, verificar_valorizaciones_nativas
from core.exporter import exportar_proyecto_db
from core.ingepresupuestos_db_importer import importar_proyecto_db_directo
import test_historial_nativo_ic as base
from test_proyeccion_certificaciones_nativas import rev,dbz


class TestValorizacionesNativasIC(unittest.TestCase):
    def setUp(self):
        self.f=base.TestHistorialNativoIC();self.f.setUp()
        self.addCleanup(self.f.doCleanups)
        self.c=self.f.c;self.owner=self.f.f.u
        # Dos incrementos de 0,5 a PU 1,01: 0,51 y 0,50.
        p1=[(1260131,.51)];p2=p1+[(1260228,1.01)]
        ids=archivar_revisiones_nativas(self.c,dbz([rev([],0,1.01),rev(p1,.5,1.01),rev(p2,1,1.01)]),
                                      origen='prueba.dbz',decimales=3)
        self.pid,self.part=self.f.asociar(ids[2])
        self.c.execute("UPDATE proyectos SET estado='ejecutado' WHERE id=?",(self.pid,))
        guardar_precision(self.c,self.pid,PrecisionProyecto(monto=2,pu=3,metrado=3))
        self.c.execute('UPDATE partidas SET metrado=3,precio_unitario=1.01 WHERE id=?',(self.part,))
        self.c.commit()

    def incorporar(self):
        return incorporar_certificaciones_nativas(self.c,self.pid,propietario_id=self.owner)

    def test_importes_congelados_y_nuevo_periodo(self):
        a,b=self.incorporar()
        self.c.commit()
        self.assertEqual(v.get_valorizacion_detalle(a,conn=self.c)[1]['act_val'],.51)
        res=v.get_valorizacion_detalle(b,conn=self.c)[1]
        self.assertEqual((res['ant_val'],res['act_val'],res['acu_val']),(.51,.50,1.01))
        self.assertFalse(res['reajuste']['aplica'])
        self.assertEqual(self.c.execute('SELECT periodo_desde FROM valorizaciones WHERE id=?',(a,)).fetchone()[0],'')
        with self.assertRaises(v.PeriodoInvalido):v.reabrir_valorizacion(a)
        with self.assertRaises(v.PeriodoInvalido):v.cerrar_valorizacion(a)
        with self.assertRaises(v.PeriodoInvalido):v.crear_valorizacion(self.pid,'2026-02-01','2026-03-01')
        with self.assertRaises(sqlite3.IntegrityError):
            self.c.execute('DELETE FROM partidas WHERE id=?',(self.part,))
        self.c.rollback()
        with self.assertRaises(sqlite3.IntegrityError):
            self.c.execute('UPDATE partidas SET es_titulo=1 WHERE id=?',(self.part,))
        self.c.rollback()
        self.c.execute('UPDATE partidas SET precio_unitario=8 WHERE id=?',(self.part,))
        self.c.commit()
        nuevo=v.crear_valorizacion(self.pid,'2026-03-01','2026-03-31')
        self.assertTrue(v.set_metrado_ejecutado(nuevo,self.part,.5))
        res=v.get_valorizacion_detalle(nuevo,conn=self.c,incluir_reajuste=False)[1]
        self.assertEqual((res['ant_val'],res['act_val'],res['acu_val']),(1.01,4,5.01))
        self.assertEqual(v.get_valorizacion_detalle(b,conn=self.c)[1]['act_val'],.50)

    def test_propietario_y_repeticion(self):
        with self.assertRaises(VarianteNoContrastada):
            incorporar_certificaciones_nativas(self.c,self.pid,propietario_id=999)
        self.incorporar()
        with self.assertRaises(VarianteNoContrastada):
            self.incorporar()
        self.assertEqual(len(verificar_valorizaciones_nativas(self.c,self.pid,contra_archivo=True)),2)
        self.c.execute('DELETE FROM proyectos WHERE id=?',(self.pid,))
        self.assertEqual(self.c.execute('SELECT COUNT(*) FROM valorizaciones').fetchone()[0],0)

    def test_importacion_manipulada_revierte(self):
        self.incorporar();self.c.commit()
        paquete=Path(self.f.f.temporal.name)/'obra.db'
        exportar_proyecto_db(self.pid,str(paquete))
        with sqlite3.connect(paquete) as c:
            c.execute("UPDATE valorizacion_detalle SET importe_nativo='9.99'")
        d.DB_PATH=Path(self.f.f.temporal.name)/'destino.sqlite';d.init_db()
        c=d.get_db();self.addCleanup(c.close)
        owner=c.execute("INSERT INTO usuarios(nombre,email,password_hash) VALUES ('Destino','d@prueba.invalid','sin-autenticacion')").lastrowid
        c.commit()
        with self.assertRaises(VarianteNoContrastada):
            importar_proyecto_db_directo(str(paquete),self.pid,propietario_id=owner)
        self.assertEqual(c.execute('SELECT COUNT(*) FROM proyectos').fetchone()[0],0)

    def test_vinculo_ausente_revierte_serie(self):
        self.c.execute('DELETE FROM partidas WHERE id=?',(self.part,));self.c.commit()
        with self.assertRaises(VarianteNoContrastada):
            self.incorporar()
        self.assertEqual(self.c.execute('SELECT COUNT(*) FROM valorizaciones').fetchone()[0],0)

    def test_informe_indica_origen_y_conserva_importe(self):
        _,b=self.incorporar();self.c.commit()
        from core.exporter import exportar_valorizacion
        from core.pdf_reports import _html_valorizacion
        from openpyxl import load_workbook
        wb=load_workbook(exportar_valorizacion(b),data_only=True)
        try:
            ws=wb.active
            self.assertTrue(any('Origen IC' in str(cell.value) for row in ws for cell in row))
            fila=next(row for row in ws.iter_rows() if row[1].value=='Partida operativa')
            self.assertEqual(fila[10].value,.50)
            self.assertEqual(fila[13].value,1.01)
            self.assertEqual(fila[4].number_format,'#,##0.000')
        finally:wb.close()
        filas,res=v.get_valorizacion_detalle(b,conn=self.c)
        proy=dict(self.c.execute('SELECT * FROM proyectos WHERE id=?',(self.pid,)).fetchone())
        html=_html_valorizacion(v.get_valorizacion(b),proy,filas,res)
        self.assertIn('Origen IC',html)
        self.assertIn('inicio, aprobación y pago no acreditados',html)


    def test_detecta_serie_entera_omitida(self):
        self.incorporar();self.c.commit()
        paquete=Path(self.f.f.temporal.name)/'obra.db'
        exportar_proyecto_db(self.pid,str(paquete))
        with sqlite3.connect(paquete) as c:
            c.execute('DELETE FROM valorizacion_detalle')
            c.execute('DELETE FROM valorizaciones')
        d.DB_PATH=Path(self.f.f.temporal.name)/'destino.sqlite';d.init_db()
        c=d.get_db();self.addCleanup(c.close)
        owner=c.execute("INSERT INTO usuarios(nombre,email,password_hash) VALUES ('Destino','d@prueba.invalid','sin-autenticacion')").lastrowid
        c.commit()
        with self.assertRaisesRegex(VarianteNoContrastada,'Falta la serie'):
            importar_proyecto_db_directo(str(paquete),self.pid,propietario_id=owner)
        self.assertEqual(c.execute('SELECT COUNT(*) FROM proyectos').fetchone()[0],0)
