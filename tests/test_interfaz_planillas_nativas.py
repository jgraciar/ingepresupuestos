# SPDX-License-Identifier: GPL-3.0-or-later
"""Contratos del editor y exportación de planillas nativas en escritorio."""
from contextlib import closing
from decimal import Decimal
import importlib.util
import os
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory
import unittest

from core import database as db
from core.bc3_importer import guardar_presupuesto_bc3
from core.bc3_presupuesto import exportar_presupuesto_bc3
from core.bc3_revision_acu_historica import generar_revision_acu_bc3_historica
from core.interfaz_planillas_nativas import (
    tipo_planilla, modalidad_revision, opciones_importacion_bc3, leer_planilla,
    interpretar_dimension, previsualizar, guardar_planilla)
from test_acu_historico_bc3 import ejemplo


class Rutas(unittest.TestCase):
    def test_tablas_opcionales_y_ambiguedad(self):
        with closing(sqlite3.connect(':memory:')) as c:
            c.execute('CREATE TABLE partidas(id INT, proyecto_id INT)')
            c.execute('INSERT INTO partidas VALUES (7,1),(8,1),(9,2)')
            self.assertIsNone(tipo_planilla(c,7))
            self.assertIsNone(modalidad_revision(c,1))
            for tabla in ('planillas_nativas_ole','planillas_nativas_pzh','planillas_historicas_bc3'):
                c.execute(f'CREATE TABLE {tabla}(partida_id INT)')
            c.execute('INSERT INTO planillas_nativas_ole VALUES (7)')
            self.assertEqual(tipo_planilla(c,7),'ole')
            self.assertIsNone(modalidad_revision(c,1))
            c.execute('INSERT INTO planillas_nativas_pzh VALUES (8)')
            self.assertEqual(tipo_planilla(c,8),'pzh')
            self.assertEqual(modalidad_revision(c,1),'revision_mediciones_pzh')
            c.execute('INSERT INTO planillas_historicas_bc3 VALUES (9)')
            self.assertEqual(tipo_planilla(c,9),'bc3')
            self.assertEqual(modalidad_revision(c,2),'revision_mediciones_historicas')
            c.execute('CREATE TABLE bc3_acu_historicos(proyecto_id INT)')
            c.execute('INSERT INTO bc3_acu_historicos VALUES (2)')
            self.assertEqual(modalidad_revision(c,2),'revision_acu_historicos')
            c.execute('INSERT INTO planillas_historicas_bc3 VALUES (8)')
            with self.assertRaises(ValueError): tipo_planilla(c,8)
            with self.assertRaises(ValueError): modalidad_revision(c,1)

    def test_opciones_explicitas_y_precision(self):
        self.assertEqual(opciones_importacion_bc3('historicos'),dict(
            politica_precios='declarados',mediciones_historicas=True,acu_historicos=True))
        self.assertEqual(opciones_importacion_bc3('recalculados'),{'politica_precios':'recalculados'})
        self.assertEqual(opciones_importacion_bc3('declarados'),{'politica_precios':'declarados'})
        with self.assertRaises(ValueError): opciones_importacion_bc3('otro')
        for tipo in ('bc3','pzh'):
            self.assertIsNone(interpretar_dimension(' ',tipo))
            self.assertEqual(Decimal(interpretar_dimension('0',tipo)),0)
            self.assertEqual(interpretar_dimension('1,25',tipo),'1.25')
            for texto in ('1,234','1.000,00','nan','1e99'):
                with self.assertRaises(ValueError): interpretar_dimension(texto,tipo)


class Edicion(unittest.TestCase):
    def setUp(self):
        self.tmp=TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
        self.addCleanup(setattr,db,'DB_PATH',db.DB_PATH)
        self.addCleanup(setattr,db,'al_guardar',db.al_guardar)
        self.addCleanup(db.set_decimales_ppto,db.get_decimales_ppto())
        self.addCleanup(db.set_decimales_metrado,db.get_decimales_metrado())
        for t in ('MO','EQ','MAT','SC'):
            self.addCleanup(db.set_decimales_cant_acu,db.get_decimales_cant_acu(t),t)
        db.DB_PATH=str(Path(self.tmp.name)/'obra.db');db.al_guardar=None
        db.set_decimales_ppto(2);db.set_decimales_metrado(2);db.set_decimales_cant_acu(4)
        db.init_db()
        self.ruta=Path(self.tmp.name)/'original.bc3';self.ruta.write_bytes(ejemplo())
        self.pid,_,_=guardar_presupuesto_bc3(str(self.ruta),**opciones_importacion_bc3('historicos'))
        with closing(db.get_db()) as c:
            self.i=c.execute('SELECT partida_id FROM bc3_acu_historicos WHERE proyecto_id=?',
                             (self.pid,)).fetchone()[0]

    def test_previsualizar_editar_exportar_y_proteger(self):
        with closing(db.get_db()) as c:
            tipo=tipo_planilla(c,self.i)
            self.assertEqual(tipo,'bc3')
            self.assertEqual(modalidad_revision(c,self.pid),'revision_acu_historicos')
            g=leer_planilla(c,self.i,tipo)
            self.assertEqual(generar_revision_acu_bc3_historica(c,self.pid),ejemplo())
            f=g['actual']['filas'][0];i=f['identificador']
            cambios={i:{'comentario':'Medición revisada','dimensiones':['3',None,None,None]}}
            previsto=previsualizar(g,cambios,tipo)
            self.assertEqual(leer_planilla(c,self.i,tipo),g) # cancelar no escribe
            for com in ('a|b','a\\b','a~b','a\nb','x'*65,'漢'):
                with self.assertRaises(ValueError): previsualizar(g,{i:{'comentario':com}},tipo)
            with self.assertRaises(sqlite3.IntegrityError):
                c.execute('UPDATE metrados_detalle SET parcial=42 WHERE partida_id=?',(self.i,))
            c.rollback()
            with c:
                c.execute('BEGIN IMMEDIATE')
                result=guardar_planilla(c,self.i,tipo,g,cambios)
            self.assertEqual(result['actual'],previsto)
            self.assertEqual(result['ids'],g['ids'])
            self.assertEqual(result['version'],g['version']+1)
            with self.assertRaises(ValueError), c:
                c.execute('BEGIN IMMEDIATE')
                guardar_planilla(c,self.i,tipo,g,cambios)
            with c:
                c.execute('UPDATE proyectos SET estado=? WHERE id=?',('aprobado',self.pid))
            with self.assertRaises(ValueError), c:
                c.execute('BEGIN IMMEDIATE')
                guardar_planilla(c,self.i,tipo,result,cambios)
            self.assertEqual(leer_planilla(c,self.i,tipo),result)
            with c:
                c.execute('UPDATE proyectos SET estado=? WHERE id=?',('elaboracion',self.pid))
        salida=Path(self.tmp.name)/'revision.bc3'
        exportar_presupuesto_bc3(self.pid,salida,**{modalidad_revision_for(self.pid):True})
        self.assertNotEqual(salida.read_bytes(),ejemplo())
        self.assertEqual(self.ruta.read_bytes(),ejemplo())
        with self.assertRaises(ValueError):
            exportar_presupuesto_bc3(self.pid,salida,revision_acu_historicos=True)
        nuevo,_,_=guardar_presupuesto_bc3(str(salida),**opciones_importacion_bc3('historicos'))
        with closing(db.get_db()) as c:
            self.assertEqual(generar_revision_acu_bc3_historica(c,nuevo),salida.read_bytes())

    @unittest.skipUnless(os.environ.get('PZH_DECLARADO_ORIGINAL') and
                         os.environ.get('BC3_DECLARADO_ORIGINAL'),
                         'Requiere originales PZH y BC3 contrastados.')
    def test_pzh_real_editor_y_revision(self):
        from core.proyecto_pzh_ampliado import (preparar_proyecto_pzh_ampliado,
                                               importar_proyecto_pzh_ampliado)
        raw=Path(os.environ['BC3_DECLARADO_ORIGINAL']).read_bytes()
        v=preparar_proyecto_pzh_ampliado(
            Path(os.environ['PZH_DECLARADO_ORIGINAL']).read_bytes(),raw,
            politica_precios='declarados',habilitar_acu_documentados=True,
            habilitar_planillas_pzh=True)
        with closing(db.get_db()) as c:
            pid=importar_proyecto_pzh_ampliado(c,v,confirmar=True,
                aceptar_parciales=True,aceptar_precios_declarados=True,
                aceptar_acu_documentados=True,aceptar_planillas_pzh=True)['proyecto_id']
            c.commit()
            self.assertEqual(modalidad_revision(c,pid),'revision_mediciones_pzh')
            partida=c.execute("""SELECT n.partida_id FROM planillas_nativas_pzh n
                JOIN partidas p ON p.id=n.partida_id WHERE p.proyecto_id=?
                ORDER BY n.partida_id LIMIT 1""",(pid,)).fetchone()[0]
            self.assertEqual(tipo_planilla(c,partida),'pzh')
            g=leer_planilla(c,partida,'pzh')
            f=next(x for x in g['actual']['filas'] if x['indicador']==2 and
                   x['dimensiones'][0] is not None)
            dims=f['dimensiones'].copy()
            dims[0]=str(Decimal(dims[0])+1)
            cambios={f['identificador']:{'dimensiones':dims}}
            previsto=previsualizar(g,cambios,'pzh')
            self.assertEqual(leer_planilla(c,partida,'pzh'),g)
            with c:
                c.execute('BEGIN IMMEDIATE')
                result=guardar_planilla(c,partida,'pzh',g,cambios)
            self.assertEqual(result['actual'],previsto)
            self.assertEqual(result['ids'],g['ids'])
            self.assertEqual([x['indicador'] for x in result['actual']['filas']],
                             [x['indicador'] for x in g['actual']['filas']])
        salida=Path(self.tmp.name)/'pzh-revision.bc3'
        exportar_presupuesto_bc3(pid,salida,**{modalidad_revision_for(pid):True})
        self.assertNotEqual(salida.read_bytes(),raw)

    @unittest.skipUnless(importlib.util.find_spec('PySide6'),'Requiere PySide6.')
    def test_dialogo_qt_borrador_y_guardado(self):
        os.environ.setdefault('QT_QPA_PLATFORM','offscreen')
        from PySide6.QtWidgets import QApplication, QDialog
        from PySide6.QtCore import Qt
        from views.planilla_nativa_dialog import PlanillaSubtotalesDialog
        app=QApplication.instance() or QApplication([])
        dlg=PlanillaSubtotalesDialog(self.i,'bc3')
        self.assertFalse(dlg.tabla.item(0,1).flags() & Qt.ItemIsEditable)
        self.assertFalse(dlg.tabla.item(0,8).flags() & Qt.ItemIsEditable)
        dlg.tabla.item(0,3).setText('3')
        self.assertTrue(dlg.guardar.isEnabled())
        with closing(db.get_db()) as c:
            self.assertEqual(leer_planilla(c,self.i,'bc3')['version'],0)
        dlg._guardar()
        self.assertEqual(dlg.result(),QDialog.Accepted)
        with closing(db.get_db()) as c:
            self.assertEqual(leer_planilla(c,self.i,'bc3')['version'],1)
        lectura=PlanillaSubtotalesDialog(self.i,'bc3',editable=False)
        self.assertFalse(lectura.tabla.item(0,3).flags() & Qt.ItemIsEditable)
        lectura.close()
        app.processEvents()


def modalidad_revision_for(pid):
    with closing(db.get_db()) as c:
        return modalidad_revision(c,pid)
