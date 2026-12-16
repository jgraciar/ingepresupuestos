# SPDX-License-Identifier: GPL-3.0-or-later
import struct
import unittest
from decimal import Decimal as D
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from zipfile import ZipFile
from core.catalogo_v8 import leer_catalogo_v8, auditar_catalogo
from core.economia_v8 import ConceptoV8
from core.relaciones_v8 import RelacionV8
from core.lector_cyp import FormatoCYPInvalido
from test_referencias_v8 import tabla
from test_textos_v8 import muestra


class CatalogoV8Test(unittest.TestCase):
    def test_carga_del_zip_y_dependencias_ausentes(self):
        with TemporaryDirectory() as d:
            ruta = Path(d)/"nativo.zip"
            contenido = b"\x05ud\x00\x06Resumen\x00\x09"+struct.pack("<d",12.5)+b"\x3a\x01"
            with ZipFile(ruta,"w") as z:
                z.writestr("obra.pz8",b"8.0 ")
                z.writestr("obraC.pt8",tabla("C",contenido=contenido))
                z.writestr("obraR.pt8",tabla("R"))
                z.writestr("obraB.pt8",muestra())
            original = ruta.read_bytes()
            r = leer_catalogo_v8(ruta, exigir_directorio=False)
            self.assertEqual(ruta.read_bytes(),original)
            self.assertEqual(r.incidencias["conceptos con precio"],1)
            self.assertEqual(r.incidencias["relaciones recuperadas"],1)
            self.assertEqual(r.incidencias["textos recuperados"],1)
            self.assertEqual(r.incidencias["relaciones con concepto ausente"],1)
            self.assertIn(b"U01",r.padres_pendientes)
            self.assertFalse(r.conciliaciones)

    def test_rechaza_conjunto_incompleto(self):
        with TemporaryDirectory() as d:
            ruta = Path(d)/"nativo.zip"
            with ZipFile(ruta,"w") as z:
                z.writestr("obra.pz8",b"8.0 ")
                z.writestr("obraC.pt8",tabla("C"))
            with self.assertRaises(FormatoCYPInvalido):
                leer_catalogo_v8(ruta)

    def test_auditoria_distingue_precio_y_diferencias(self):
        c = ConceptoV8(b"M01","ud","Material",D(2),tipo=8)
        a = ConceptoV8(b"U01","ud","Unidad",D(6),tipo=5)
        b = ConceptoV8(b"U02","ud","Otra",D(7),tipo=5)
        eco = SimpleNamespace(conceptos={x.codigo:x for x in (a,b,c)},
                              conceptos_sin_precio={}, pendientes={})
        rs = [RelacionV8(p.codigo,c.codigo,"rendimiento",D(3),b"") for p in (a,b)]
        rel = SimpleNamespace(relaciones={(r.padre,r.hijo,r.ocurrencia):r for r in rs},
                              pendientes={})
        tex = SimpleNamespace(textos={},pendientes={})
        r = auditar_catalogo(eco,rel,tex)
        self.assertEqual(r.incidencias["descomposiciones conciliadas"],1)
        self.assertEqual(r.incidencias["descomposiciones con diferencias"],1)
        self.assertEqual(r.conciliaciones[b"U02"].diferencia,D(-1))
        self.assertEqual(r.economia.conceptos[b"U02"].precio,D(7))


if __name__ == "__main__":
    unittest.main()
