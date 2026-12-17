# SPDX-License-Identifier: GPL-3.0-or-later
import json
import sqlite3
import unittest
from contextlib import closing
from dataclasses import replace
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from core import database as db
from core.lector_cyp import FormatoCYPInvalido
from core.importacion_catalogo_cyp import preparar_catalogo_cyp,importar_catalogo_cyp
from test_conversion_historica_cyp import base
from test_lector_cyp import entrada,indice

class CatalogoCYPTest(unittest.TestCase):
    def setUp(self):
        tmp=TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.ruta=Path(tmp.name)/"catalogo.dbd"
        self.db=Path(tmp.name)/"biblioteca.sqlite"
        with closing(sqlite3.connect(self.db)) as c,c:
            c.executescript("""
              CREATE TABLE recursos (id INTEGER PRIMARY KEY,codigo TEXT,descripcion TEXT,
                tipo TEXT,unidad TEXT,precio REAL,indice_inei TEXT);
              CREATE TABLE biblioteca_cu (id INTEGER PRIMARY KEY,descripcion TEXT,unidad TEXT,
                rendimiento REAL,costo_unitario REAL,grupo TEXT,especificaciones TEXT,usos INTEGER);
              CREATE TABLE biblioteca_acu_items (id INTEGER PRIMARY KEY,cu_id INTEGER,
                recurso_id INTEGER,cuadrilla REAL,cantidad REAL,precio REAL);
            """)
        for nombre,valor in (("DB_PATH",self.db),("al_guardar",None),
            ("_DECIMALES_PPTO",2),("_DECIMALES_METRADO",2),
            ("_DECIMALES_CANT_ACU",{"MO":4,"MAT":4,"EQ":4,"SC":4})):
            p=patch.object(db,nombre,valor)
            p.start()
            self.addCleanup(p.stop)

    def fuente(self,precio):
        dat=b""
        es=[]
        for r in base(precio).registros.values():
            es.append(entrada(r.clave,len(dat),len(r.principal)))
            dat+=bytes(r.principal)
        partes=(b"descriptor",indice(dat,es),dat)
        for ext,datos in zip((".dbd",".idx",".dat"),partes):
            self.ruta.with_suffix(ext).write_bytes(datos)
        return partes

    def test_importa_real_y_conserva_precio_original(self):
        partes=self.fuente(20.61)
        p=preparar_catalogo_cyp(self.ruta,divisa="EUR",codigo_raiz="CAT")
        self.assertEqual(p.precios[0][0:2],("U","20.61"))
        self.assertTrue(p.diferencias)
        with self.assertRaises(FormatoCYPInvalido):
            importar_catalogo_cyp(p,confirmar=True)
        r=importar_catalogo_cyp(p,confirmar=True,aceptar_diferencias=True)
        self.assertEqual(r["n_creados"],1)
        with closing(sqlite3.connect(self.db)) as c:
            f=c.execute("SELECT dbd,idx,dat,revision_json,mapa_cu_json FROM catalogos_nativos_cyp").fetchone()
            self.assertEqual(f[:3],partes)
            self.assertEqual(json.loads(f[3])["precios"][0][1],"20.61")
            i,estado,real=json.loads(f[4])["U"]
            self.assertEqual(estado,"creado")
            self.assertEqual(float(real),c.execute("SELECT costo_unitario FROM biblioteca_cu WHERE id=?",(i,)).fetchone()[0])
            self.assertGreater(c.execute("SELECT COUNT(*) FROM biblioteca_acu_items").fetchone()[0],0)

    def test_rollback_si_destino_no_coincide(self):
        self.fuente(20.6)
        p=preparar_catalogo_cyp(self.ruta,divisa="EUR")
        p=replace(p,precios=(("U","20.6","20.6","999"),))
        with self.assertRaises(FormatoCYPInvalido):
            importar_catalogo_cyp(p,confirmar=True,aceptar_diferencias=True)
        with closing(sqlite3.connect(self.db)) as c:
            for t in ("recursos","biblioteca_cu","biblioteca_acu_items"):
                self.assertEqual(c.execute("SELECT COUNT(*) FROM "+t).fetchone()[0],0)
            self.assertIsNone(c.execute("SELECT name FROM sqlite_master WHERE name='catalogos_nativos_cyp'").fetchone())

if __name__=="__main__":
    unittest.main()
