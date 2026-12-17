# SPDX-License-Identifier: GPL-3.0-or-later
import sqlite3
import unittest
from contextlib import closing
from decimal import Decimal as D
from dataclasses import replace
from unittest.mock import patch
from core.mediciones_pzh import MedicionPZH
from core.importacion_obra_pzh import (preparar_pzh,leer_preparacion_pzh,
                                      archivar_pzh,recuperar_pzh)
from core.lector_cyp import FormatoCYPInvalido

class ArchivoPZHTest(unittest.TestCase):
    def test_revision_archivo_y_rollback(self):
        precios={b"CAP":None,b"U":D("2.50")}
        l=MedicionPZH(b"CAP",b"U",0,b"Tramo",D(2),None,None,None)
        with patch("core.importacion_obra_pzh.leer_precios_pzh",return_value=precios), \
             patch("core.importacion_obra_pzh.leer_mediciones_pzh",return_value=(l,)), \
             patch("core.importacion_obra_pzh.leer_certificaciones_pzh",return_value=(l,)):
            p=preparar_pzh(b"fuente simulada")
            m=leer_preparacion_pzh(p)
            self.assertFalse(m["importacion_autorizada"])
            self.assertEqual(m["resumen_certificaciones"],[[1,"5.00","0","5.00"]])
            with closing(sqlite3.connect(":memory:")) as c:
                with self.assertRaises(FormatoCYPInvalido):
                    archivar_pzh(c,p)
                c.execute("BEGIN")
                i=archivar_pzh(c,p,confirmar=True)
                self.assertEqual(recuperar_pzh(c,i),p)
                self.assertEqual(archivar_pzh(c,p,confirmar=True),i)
                c.rollback()
                self.assertIsNone(c.execute("SELECT 1 FROM sqlite_master WHERE name='archivos_obra_pzh'").fetchone())
                i=archivar_pzh(c,p,confirmar=True)
                with self.assertRaises(FormatoCYPInvalido):
                    archivar_pzh(c,replace(p,original=b"alterado"),confirmar=True)
                c.execute("UPDATE archivos_obra_pzh SET original=? WHERE id=?",(b"alterado",i))
                with self.assertRaises(FormatoCYPInvalido):
                    recuperar_pzh(c,i)

if __name__=="__main__":
    unittest.main()
