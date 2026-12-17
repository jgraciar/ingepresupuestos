# SPDX-License-Identifier: GPL-3.0-or-later
from contextlib import closing
from dataclasses import replace
from pathlib import Path
import sqlite3
import struct
from tempfile import TemporaryDirectory
import unittest
from core.lector_cyp import RegistroCYP, FormatoCYPInvalido
from core.importacion_obra_cyp import (preparar_obra_cyp,preparar_archivo_obra_cyp,
    leer_preparacion,guardar_archivo_obra_cyp,recuperar_archivo_obra_cyp)
from test_conceptos_obra_cyp import concepto
from test_economia_obra_cyp import configuracion
from test_certificacion_medic_v4_cyp import registro
from test_tablas_medicion_cyp import tabla,linea
from test_lector_cyp import entrada,indice

def componentes(hueco=False):
    m=registro()
    t=tabla([linea(1,[25],b"Tramo")])
    t=RegistroCYP(b"TBLME_00000001",t.principal,t.secundario)
    resumen=b"\xff\xff\x05\x00\x0c\x00\x00\x01"+bytes(24)+struct.pack("<I",1)
    resumen+=b"\x03"+struct.pack("<dd",18,62.5)+bytes(29)+bytes(20)
    s=RegistroCYP(b"DG_DATCERTIF",memoryview(resumen),memoryview(b""))
    rs=[concepto(13,b"\1",7,[(b"CAP",None,1)]),
        concepto(13,b"CAP",3,[(b"U",m.clave,2.5)]),
        concepto(13,b"U",2,[(b"MAT",None,3)]),concepto(13,b"MAT",48),
        configuracion(),m,t,s,RegistroCYP(b"OTRO",memoryview(b"opaco"),memoryview(b""))]
    dat=b"?" if hueco else b""
    es=[]
    for r in rs:
        es.append(entrada(r.clave,len(dat),len(r.principal)))
        dat+=bytes(r.principal)
    return b"descriptor",indice(dat,es),dat

class ImportacionObraCYPTest(unittest.TestCase):
    def test_persistencia_y_relectura(self):
        partes=componentes(hueco=True)
        p=preparar_obra_cyp(*partes)
        m=leer_preparacion(p)
        self.assertEqual(m["acumulado_certificado"],"62.50")
        self.assertEqual(m["historial_declarado"],[[1,"62.5"]])
        self.assertEqual(m["certificados"][0]["hijo"],b"ICU".hex())
        self.assertEqual(m["revision_mediciones"]["coincidencias"],1)
        self.assertEqual(m["huecos_no_indexados"],[[0,1]])
        self.assertEqual(m["economia"]["calculado"],"31.88")
        self.assertFalse(m["importacion_autorizada"])
        with TemporaryDirectory() as d:
            ruta=Path(d)/"obra.dbd"
            for ext,x in zip((".dbd",".IDX",".DAT"),partes):
                ruta.with_suffix(ext).write_bytes(x)
            self.assertEqual(preparar_archivo_obra_cyp(ruta),p)
            db=Path(d)/"archivo.sqlite"
            with closing(sqlite3.connect(db)) as c, c:
                with self.assertRaises(FormatoCYPInvalido):
                    guardar_archivo_obra_cyp(c,p)
                i=guardar_archivo_obra_cyp(c,p,confirmar=True)
                self.assertEqual(guardar_archivo_obra_cyp(c,p,confirmar=True),i)
            with closing(sqlite3.connect(db)) as c, c:
                recuperado=recuperar_archivo_obra_cyp(c,i)
                self.assertEqual(recuperado.componentes,partes)
                self.assertEqual(leer_preparacion(recuperado),m)
                self.assertEqual(c.execute("SELECT COUNT(*) FROM archivos_obra_cyp").fetchone()[0],1)

    def test_transaccion_externa_y_corrupcion(self):
        p=preparar_obra_cyp(*componentes())
        with closing(sqlite3.connect(":memory:")) as c, c:
            c.execute("CREATE TABLE ajeno (x INTEGER)")
            c.execute("INSERT INTO ajeno VALUES (1)")
            guardar_archivo_obra_cyp(c,p,confirmar=True)
            c.rollback()
            self.assertEqual(c.execute("SELECT COUNT(*) FROM ajeno").fetchone()[0],0)
            self.assertIsNone(c.execute("SELECT name FROM sqlite_master WHERE name='archivos_obra_cyp'").fetchone())
            i=guardar_archivo_obra_cyp(c,p,confirmar=True)
            with self.assertRaises(FormatoCYPInvalido):
                guardar_archivo_obra_cyp(c,replace(p,huella_modelo="incorrecta"),confirmar=True)
            c.execute("UPDATE archivos_obra_cyp SET dat=? WHERE id=?",(b"alterado",i))
            with self.assertRaises(FormatoCYPInvalido):
                recuperar_archivo_obra_cyp(c,i)

if __name__=="__main__":
    unittest.main()
