# SPDX-License-Identifier: GPL-3.0-or-later
from contextlib import closing
from dataclasses import replace
from decimal import Decimal as D
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
import hashlib
import json
import sqlite3
import unittest
from core.archivo_certificacion_f10 import (
    preparar_archivo_f10, leer_archivo_f10, archivar_certificacion_f10,
    recuperar_certificacion_f10)
from core.certificacion_moderna_f10 import FechaNativa
from core.auditoria_certificacion_f10 import AuditoriaCertificaciones


class ArchivoCertificacionTest(unittest.TestCase):
    def setUp(self):
        valores = dict(leer_fechas_f10=(FechaNativa(b'20110131',1,5,None,(((8,1),D('4.80')),)),),
            leer_relaciones_fase_f10=(), leer_campos_conceptos=(),
            leer_acumulados_modernos=(),
            auditar_fases=AuditoriaCertificaciones((),D('4.80'),D('4.80')))
        for k,v in valores.items():
            p=patch('core.archivo_certificacion_f10.'+k,return_value=v)
            p.start(); self.addCleanup(p.stop)
        self.p=preparar_archivo_f10(b'original de prueba')

    def test_persistencia_idempotente_y_reapertura(self):
        with TemporaryDirectory() as d:
            ruta=Path(d)/'revision.sqlite'
            with closing(sqlite3.connect(ruta)) as c:
                i=archivar_certificacion_f10(c,self.p,confirmar=True)
                self.assertEqual(archivar_certificacion_f10(c,self.p,confirmar=True),i)
                self.assertEqual(c.execute('SELECT count(*) FROM archivos_certificacion_f10').fetchone()[0],1)
            with closing(sqlite3.connect(ruta)) as c:
                p=recuperar_certificacion_f10(c,i)
                self.assertEqual(p,self.p)
                m=leer_archivo_f10(p)
                self.assertEqual(m['auditoria']['total_raiz'],{'decimal':'4.80'})
                self.assertEqual(m['fechas'][0]['fecha'],{'hex':b'20110131'.hex()})
                self.assertFalse(m['importacion_autorizada'])
                self.assertEqual(c.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall(),[('archivos_certificacion_f10',)])

    def test_confirmacion_y_rollback_exterior(self):
        with closing(sqlite3.connect(':memory:')) as c:
            with self.assertRaises(ValueError): archivar_certificacion_f10(c,self.p)
            c.execute('BEGIN')
            archivar_certificacion_f10(c,self.p,confirmar=True)
            c.rollback()
            self.assertIsNone(c.execute("SELECT name FROM sqlite_master WHERE name='archivos_certificacion_f10'").fetchone())

    def test_rechaza_manipulacion_y_modelo_no_reproducible(self):
        with closing(sqlite3.connect(':memory:')) as c:
            with self.assertRaises(ValueError): leer_archivo_f10(replace(self.p,original=b'alterado'))
            m=json.loads(self.p.modelo_json); m['fechas']=[]
            b=json.dumps(m,sort_keys=True,separators=(',',':')).encode('ascii')
            p=replace(self.p,modelo_json=b,modelo_sha256=hashlib.sha256(b).hexdigest())
            with self.assertRaises(ValueError): archivar_certificacion_f10(c,p,confirmar=True)
            i=archivar_certificacion_f10(c,self.p,confirmar=True)
            c.execute('UPDATE archivos_certificacion_f10 SET modelo_json=? WHERE id=?',(b'{}',i))
            with self.assertRaises(ValueError): recuperar_certificacion_f10(c,i)

    def test_archivo_ampliado_raiz_explicita_y_version(self):
        from types import SimpleNamespace as N
        from core.archivo_certificacion_f10 import preparar_archivo_f10_ampliado
        with patch('core.indice_conceptos_moderno.leer_indice_conceptos',return_value=N(familia=10,revision=0)),              patch('core.archivo_certificacion_f10.leer_campos_conceptos',return_value=(N(codigo=b'R',clase=None),)):
            a=preparar_archivo_f10_ampliado(b'original de prueba',raiz=b'R')
            m=leer_archivo_f10(a)
            self.assertEqual((m['version'],m['formato'],m['raiz']),(2,'10/0','52'))
            with closing(sqlite3.connect(':memory:')) as c:
                i=archivar_certificacion_f10(c,a,confirmar=True)
                self.assertEqual(recuperar_certificacion_f10(c,i),a)
            with self.assertRaises(ValueError):preparar_archivo_f10_ampliado(b'original de prueba',raiz=b'X')

if __name__=='__main__':unittest.main()
