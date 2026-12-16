# SPDX-License-Identifier: GPL-3.0-or-later
"""Pruebas de persistencia real, sin sustituir el importador BC3."""
import gzip
from contextlib import closing
import json
import sqlite3
import unittest
from dataclasses import replace
from pathlib import Path
from tempfile import TemporaryDirectory
from types import MappingProxyType
from unittest.mock import patch
from zipfile import ZipFile
from core import database as db
from core.lector_cyp import FormatoCYPInvalido
from core.importacion_biblioteca_v8 import (
    preparar_importacion_v8, importar_preparacion_v8, exportar_revision_v8)
from test_integracion_v8 import tabla_b, tabla_c, tabla_r


class BibliotecaV8Test(unittest.TestCase):
    def setUp(self):
        self.temporal=TemporaryDirectory()
        self.addCleanup(self.temporal.cleanup)
        self.dir=Path(self.temporal.name)
        self.db=self.dir/"prueba.sqlite"
        self.origen=self.dir/"obra.zip"
        with closing(sqlite3.connect(self.db)) as c, c:
            c.executescript("""
                CREATE TABLE recursos (
                  id INTEGER PRIMARY KEY AUTOINCREMENT, codigo TEXT,
                  descripcion TEXT, tipo TEXT, unidad TEXT, precio REAL,
                  indice_inei TEXT);
                CREATE TABLE biblioteca_cu (
                  id INTEGER PRIMARY KEY AUTOINCREMENT, descripcion TEXT,
                  unidad TEXT, rendimiento REAL, costo_unitario REAL,
                  grupo TEXT, especificaciones TEXT, usos INTEGER);
                CREATE TABLE biblioteca_acu_items (
                  id INTEGER PRIMARY KEY AUTOINCREMENT,
                  cu_id INTEGER REFERENCES biblioteca_cu(id) ON DELETE CASCADE,
                  recurso_id INTEGER REFERENCES recursos(id),
                  cuadrilla REAL, cantidad REAL, precio REAL);
            """)
        with ZipFile(self.origen,"w") as z:
            z.writestr("obra.pz8",b"8.0 ")
            z.writestr("obraB.pt8",tabla_b())
            z.writestr("obraC.pt8",tabla_c())
            z.writestr("obraR.pt8",tabla_r())
        for nombre,valor in (("DB_PATH",self.db),("al_guardar",None),
                             ("_DECIMALES_PPTO",2),("_DECIMALES_METRADO",2),
                             ("_DECIMALES_CANT_ACU",{"MO":4,"MAT":4,"EQ":4,"SC":4})):
            p=patch.object(db,nombre,valor)
            p.start()
            self.addCleanup(p.stop)

    def test_importacion_y_traza_real(self):
        original=self.origen.read_bytes()
        p=preparar_importacion_v8(self.origen,divisa="EUR")
        self.assertEqual((p.conceptos,p.relaciones,p.cu),(3,3,1))
        self.assertEqual(p.precios["U01"],"10.0")
        with closing(sqlite3.connect(self.db)) as c, c:
            self.assertEqual(c.execute("SELECT COUNT(*) FROM biblioteca_cu").fetchone()[0],0)
        informe=self.dir/"revision.json"
        exportar_revision_v8(p,informe)
        self.assertEqual(json.loads(informe.read_text("utf-8"))["resumen"]["cu"],1)
        with self.assertRaises(FormatoCYPInvalido):
            importar_preparacion_v8(p)
        r=importar_preparacion_v8(p,confirmar=True)
        self.assertEqual(r["n_creados"],1)
        self.assertEqual(r["n_conceptos_archivados"],3)
        with closing(sqlite3.connect(self.db)) as c, c:
            cu=c.execute("SELECT id,costo_unitario,especificaciones FROM biblioteca_cu").fetchone()
            self.assertEqual(cu[1],10.0)
            self.assertIn("Descripcion completa",cu[2])
            self.assertEqual(c.execute("SELECT cantidad,precio FROM biblioteca_acu_items").fetchone(),
                             (2.0,5.0))
            modelo,mapa=c.execute("SELECT modelo_gzip,mapa_cu_json FROM importaciones_nativas_v8").fetchone()
            modelo=json.loads(gzip.decompress(modelo))
            self.assertEqual(modelo["conceptos"]["U01"]["precio"],"10.0")
            self.assertEqual(len(modelo["conceptos"]),3)
            self.assertEqual(json.loads(mapa)["U01"],[cu[0],"creado","10.0"])
        self.assertEqual(self.origen.read_bytes(),original)
        r=importar_preparacion_v8(p,confirmar=True,modo="solo_nuevos")
        self.assertEqual(r["n_ignorados"],1)

    def test_consulta_e_incorporacion_simple(self):
        from core.catalogos_archivados_v8 import (listar_catalogos_v8,cargar_catalogo_v8,
            buscar_conceptos_v8,exportar_catalogo_archivado_v8,incorporar_simple_v8)
        self.assertEqual(listar_catalogos_v8(),[])
        p=preparar_importacion_v8(self.origen,divisa="EUR")
        r=importar_preparacion_v8(p,confirmar=True)
        identificador=r["id_importacion_nativa"]
        self.assertEqual(listar_catalogos_v8()[0]["id"],identificador)
        modelo,mapa=cargar_catalogo_v8(identificador)
        self.assertEqual(buscar_conceptos_v8(modelo,mapa,texto="mater",limite=1)["filas"][0]["codigo"],"M01")
        self.assertEqual(buscar_conceptos_v8(modelo,mapa,solo_con_precio=True)["total"],2)
        with self.assertRaises(FormatoCYPInvalido):
            incorporar_simple_v8(identificador,"RAIZ",confirmar=True)
        with self.assertRaises(FormatoCYPInvalido):
            incorporar_simple_v8(identificador,"U01",confirmar=True)
        with self.assertRaises(FormatoCYPInvalido):
            incorporar_simple_v8(identificador,"M01")
        r=incorporar_simple_v8(identificador,"M01",confirmar=True)
        self.assertEqual(r["destino"],"recurso")
        r2=incorporar_simple_v8(identificador,"M01",confirmar=True)
        self.assertEqual(r["id"],r2["id"])
        self.assertTrue(r2["existente"])
        with closing(sqlite3.connect(self.db)) as c,c:
            self.assertEqual(c.execute("SELECT COUNT(*) FROM recursos").fetchone()[0],1)
            self.assertEqual(c.execute("SELECT precio FROM recursos WHERE id=?",(r["id"],)).fetchone()[0],5.0)
        destino=self.dir/"modelo.json"
        exportar_catalogo_archivado_v8(identificador,destino)
        self.assertEqual(json.loads(destino.read_text("utf-8"))["modelo"],modelo)

    def test_rollback_si_el_coste_no_coincide(self):
        p=preparar_importacion_v8(self.origen,divisa="EUR")
        p=replace(p,precios=MappingProxyType({"U01":"999"}))
        with self.assertRaises(FormatoCYPInvalido):
            importar_preparacion_v8(p,confirmar=True)
        with closing(sqlite3.connect(self.db)) as c, c:
            for t in ("biblioteca_cu","biblioteca_acu_items","recursos"):
                self.assertEqual(c.execute("SELECT COUNT(*) FROM "+t).fetchone()[0],0)
            self.assertFalse(c.execute("SELECT name FROM sqlite_master WHERE name='importaciones_nativas_v8'").fetchall())

    def test_cabecera_y_tablas_contiguas(self):
        with ZipFile(self.origen) as z:
            z.extractall(self.dir)
        p=preparar_importacion_v8(self.dir/"obra.pz8",divisa="EUR")
        self.assertEqual(p.cu,1)
        self.assertEqual(p.precios["U01"],"10.0")

    def test_cambio_de_precision_exige_nueva_revision(self):
        p=preparar_importacion_v8(self.origen,divisa="EUR")
        with patch.object(db,"_DECIMALES_PPTO",3):
            with self.assertRaises(FormatoCYPInvalido):
                importar_preparacion_v8(p,confirmar=True)


if __name__=="__main__":
    unittest.main()
