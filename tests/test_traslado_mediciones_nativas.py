# SPDX-License-Identifier: GPL-3.0-or-later
"""Pruebas del traslado selectivo mediante las API públicas SQLite."""
import os
from decimal import Decimal as D
from pathlib import Path
from tempfile import TemporaryDirectory
import sqlite3
import unittest
from unittest.mock import patch

from core import exporter, ingepresupuestos_db_importer as importer
from core import cuadrillas, bim_modelo
from core.planilla_nativa_ole import activar_planilla_ole, leer_planilla_ole, editar_planilla_ole
from core.revision_mediciones_ole import (
    crear_revision_ole, preparar_revision_ole, editar_fila_revision_ole, _sha)
from test_planilla_nativa_ole import conectar, esquema, partida
from test_revision_mediciones_ole import grupo


def crear_base(ruta):
    """Esquema de prueba con tablas requeridas por las API reales."""
    c = conectar(ruta)
    esquema(c)
    c.executescript('''
        ALTER TABLE sub_presupuestos ADD COLUMN proyecto_id INTEGER;
        ALTER TABLE sub_presupuestos ADD COLUMN nombre TEXT;
        ALTER TABLE partidas ADD COLUMN rendimiento REAL DEFAULT 1;
        CREATE TABLE recursos(id INTEGER PRIMARY KEY, codigo TEXT, descripcion TEXT, tipo TEXT,
                              unidad TEXT, precio REAL);
        CREATE TABLE acu_items(id INTEGER PRIMARY KEY, partida_id INTEGER, recurso_id INTEGER,
                               sub_partida_id INTEGER, cuadrilla REAL, cantidad REAL,
                               precio REAL, desperdicio REAL);
        CREATE TABLE complementos_certificaciones(id INTEGER PRIMARY KEY, proyecto_id INTEGER,
                    complemento TEXT, numero INTEGER, contenido TEXT, huella TEXT);
        CREATE TABLE biblioteca_cu(id INTEGER PRIMARY KEY, descripcion TEXT, unidad TEXT,
                    rendimiento REAL, costo_unitario REAL, grupo TEXT, especificaciones TEXT, usos INTEGER);
        CREATE TABLE biblioteca_acu_items(id INTEGER PRIMARY KEY, cu_id INTEGER, recurso_id INTEGER,
                    cuadrilla REAL, cantidad REAL, precio REAL, desperdicio REAL);
    ''')
    c.executescript(cuadrillas.TABLAS_SQL)
    c.executescript(bim_modelo.TABLAS_SQL)
    c.commit()
    return c


def iguales(g, h):
    """Identidades SQL locales pueden cambiar; estado y procedencia no."""
    excl = {'partida_id', 'revision_id', 'ids'}
    return {k:v for k,v in g.items() if k not in excl} == {k:v for k,v in h.items() if k not in excl}


class Traslado(unittest.TestCase):
    def setUp(self):
        self.tmp = TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.src = Path(self.tmp.name)/'origen.db'
        self.dst = Path(self.tmp.name)/'destino.db'
        self.arc = Path(self.tmp.name)/'proyecto.db'
        self.c = crear_base(self.src)
        self.addCleanup(self.c.close)
        self.d = crear_base(self.dst)
        self.addCleanup(self.d.close)
        # Forzar cambio de identidades del proyecto, partidas, filas y revisiones.
        self.d.execute("INSERT INTO partidas VALUES (100,1,'100','otra partida','m',1,1,0,0,'fila',NULL,1)")
        self.d.execute("INSERT INTO metrados_detalle VALUES (100,100,1,'otra',NULL,1,NULL,NULL,NULL,NULL,1)")
        self.d.commit()

    def exportar(self):
        with patch.object(exporter,'get_db',lambda: conectar(self.src)):
            return exporter.exportar_proyecto_db(1,str(self.arc))

    def importar(self):
        with patch.object(importer,'get_db',lambda: conectar(self.dst)):
            return importer.importar_proyecto_db_directo(str(self.arc),1)

    def cargar_sintetico(self):
        a = grupo(2,15,[(69,(D(2),D(3),D(1),D(0)),b'a*b'),
                        (0,(D(4),D(3),D(1),D(0)),b''),(80,(D(0),)*4,b'')])
        b = grupo(3,3,[(0,(D('1.125'),D(0),None,None),b'Cero neutro')])
        fuente = b'fuente sintetica'
        contexto = patch('core.revision_mediciones_ole.preparar_revision_ole',
                        return_value={'sha256':_sha(fuente),'precision':3,'grupos':[a,b]})
        contexto.start()
        self.addCleanup(contexto.stop)
        rid = crear_revision_ole(self.c,fuente,confirmar=True)
        p = partida(self.c,a)
        activar_planilla_ole(self.c,rid,2,p,version=0,confirmar=True)
        editar_planilla_ole(self.c,p,1,version=0,comentario='a*b*2')
        editar_fila_revision_ole(self.c,rid,2,1,version=0,comentario='a*b*3')
        q = partida(self.c,b)
        activar_planilla_ole(self.c,rid,3,q,version=0,confirmar=True)
        self.c.execute('INSERT INTO proyectos VALUES(2,0,0,0)')
        self.c.execute('UPDATE partidas SET proyecto_id=2 WHERE id=?',(q,))
        self.c.commit()
        return p,q,rid

    def test_selectivo_reversible_versiones_conflicto(self):
        p,q,rid = self.cargar_sintetico()
        self.exportar()
        a = conectar(self.arc)
        try:
            self.assertEqual(a.execute('SELECT count(*) FROM planillas_nativas_ole').fetchone()[0],1)
            self.assertEqual(a.execute('SELECT count(*) FROM grupos_revision_mediciones_ole').fetchone()[0],2)
            self.assertTrue(iguales(leer_planilla_ole(self.c,p),leer_planilla_ole(a,p)))
            self.assertEqual(a.execute('PRAGMA foreign_key_check').fetchall(),[])
            with self.assertRaises(sqlite3.IntegrityError):
                a.execute('UPDATE metrados_detalle SET parcial=0 WHERE partida_id=?',(p,))
        finally:
            a.close()
        # Insert a distinct revision ID to force remapping without inventing
        # an origin that collides by hash; only its identifier is needed here.
        self.d.execute('CREATE TABLE revisiones_mediciones_ole(id INTEGER PRIMARY KEY,sha256 TEXT UNIQUE,original BLOB,precision INTEGER)')
        self.d.execute('INSERT INTO revisiones_mediciones_ole VALUES(50,?,?,2)',(_sha(b'otro'),b'otro'))
        self.d.commit()
        nuevo = self.importar()
        h = self.d.execute('SELECT id FROM partidas WHERE proyecto_id=?',(nuevo,)).fetchone()[0]
        g = leer_planilla_ole(self.d,h)
        self.assertTrue(iguales(leer_planilla_ole(self.c,p),g))
        self.assertNotEqual(p,h)
        self.assertNotEqual(rid,g['revision_id'])
        self.assertNotEqual(leer_planilla_ole(self.c,p)['ids'],g['ids'])
        self.assertEqual(self.d.execute('PRAGMA foreign_key_check').fetchall(),[])
        self.assertEqual(g['actual']['total'],'36.000')
        self.assertEqual(g['version_origen'],0)
        self.assertEqual(g['version'],1)
        # Identical shared revision can be reused without duplicating.
        nuevo2 = self.importar()
        self.assertNotEqual(nuevo,nuevo2)
        self.assertEqual(self.d.execute('SELECT count(*) FROM revisiones_mediciones_ole').fetchone()[0],2)
        # Source draft and destination draft become different; don't merge.
        editar_fila_revision_ole(self.d,g['revision_id'],2,1,version=1,comentario='a*b*4')
        self.d.commit()
        antes = self.d.execute('SELECT count(*) FROM proyectos').fetchone()[0]
        with self.assertRaisesRegex(ValueError,'revisión distinta'):
            self.importar()
        self.assertEqual(self.d.execute('SELECT count(*) FROM proyectos').fetchone()[0],antes)
        self.assertEqual(g,leer_planilla_ole(self.d,h))
        self.assertEqual(self.d.execute('SELECT count(*) FROM planillas_nativas_ole').fetchone()[0],2)
        # Edit a restored planilla; its row identities and original persist.
        editada=editar_planilla_ole(self.d,h,1,version=1,comentario='a*b*5')
        self.assertEqual(editada['actual']['total'],'90.000')
        self.assertEqual(editada['ids'],g['ids'])

    def test_adulteracion_y_atomica(self):
        p,_,_ = self.cargar_sintetico()
        self.exportar()
        anterior = self.arc.read_bytes()
        # Corrupt source materialization deliberately bypassing its trigger.
        self.c.execute('DROP TRIGGER ole_proteger_metrados_detalle_update')
        self.c.execute('UPDATE metrados_detalle SET parcial=999 WHERE partida_id=?',(p,))
        self.c.commit()
        with self.assertRaises(ValueError):
            self.exportar()
        self.assertEqual(self.arc.read_bytes(),anterior)
        self.assertEqual(list(self.arc.parent.glob('.proyecto-*')),[])
        # Corrupt the portable file; import must roll back a partially copied project.
        a = conectar(self.arc)
        a.execute('DROP TRIGGER ole_proteger_metrados_detalle_update')
        a.execute('UPDATE metrados_detalle SET parcial=999 WHERE partida_id=?',(p,))
        a.commit()
        a.close()
        with self.assertRaises(ValueError):
            self.importar()
        self.assertEqual(self.d.execute('SELECT count(*) FROM proyectos').fetchone()[0],1)
        self.assertEqual(self.d.execute('SELECT count(*) FROM partidas').fetchone()[0],1)
        self.assertFalse(self.d.execute("SELECT 1 FROM sqlite_master WHERE name='planillas_nativas_ole'").fetchone())

    def test_ordinario(self):
        self.c.execute("INSERT INTO partidas(proyecto_id,item,descripcion,unidad,metrado) VALUES(1,'01','normal','m',2)")
        self.c.commit()
        self.exportar()
        nuevo = self.importar()
        self.assertEqual(self.d.execute('SELECT descripcion,metrado FROM partidas WHERE proyecto_id=?',(nuevo,)).fetchone()[:],('normal',2))
        self.assertFalse(self.d.execute("SELECT 1 FROM sqlite_master WHERE name='planillas_nativas_ole'").fetchone())

    @unittest.skipUnless(os.environ.get('OLE_ORIGINALES'),'Requiere originales del artefacto.')
    def test_originales_reimportados(self):
        from core.auditoria_mediciones_menfis import auditar_mediciones_menfis
        from core.auditoria_menfis_ole import CFB
        refs = {}
        archivos = 0
        for path in sorted(Path(os.environ['OLE_ORIGINALES']).glob('*.men')):
            datos=path.read_bytes()
            if not datos.startswith(CFB) or auditar_mediciones_menfis(datos) is None:
                continue
            m=preparar_revision_ole(datos)
            rid=crear_revision_ole(self.c,datos,confirmar=True)
            archivos+=1
            for o in m['grupos']:
                p=partida(self.c,o)
                g=activar_planilla_ole(self.c,rid,o['relacion'],p,version=0,confirmar=True)
                refs[p]=g
        self.c.commit()
        self.exportar()
        nuevo=self.importar()
        n=0
        for r in self.d.execute('SELECT id,item FROM partidas WHERE proyecto_id=?',(nuevo,)):
            g=leer_planilla_ole(self.d,r[0])
            self.assertTrue(iguales(refs[int(r[1])],g))
            n+=len(g['ids'])
        self.assertEqual((archivos,len(refs),n),(10,336,3730))
        self.assertEqual(self.d.execute('PRAGMA foreign_key_check').fetchall(),[])
