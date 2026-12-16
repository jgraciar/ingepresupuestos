# SPDX-License-Identifier: GPL-3.0-or-later
import io
import struct
import unittest
from zipfile import ZipFile
from core.lector_cyp import FormatoCYPInvalido
from core.lector_tablas_v8 import inspeccionar_conjunto, inspeccionar_tabla


def tabla(pagina=512):
    b = bytearray(pagina * 3)
    b[:8] = b"FC\x00\x00\x01\x00\x00\x00"
    struct.pack_into("<H", b, 8, pagina)
    struct.pack_into("<HHH", b, 20, 1, 2, 8)
    return bytes(b)


def conjunto(miembros):
    f = io.BytesIO()
    with ZipFile(f, "w") as z:
        for nombre, contenido in miembros:
            z.writestr(nombre, contenido)
    f.seek(0)
    return f


class TablasV8Test(unittest.TestCase):
    def test_paginas_y_campos(self):
        for p in (512, 1024):
            t = inspeccionar_tabla(tabla(p)[:26], 3*p, "A")
            self.assertEqual((t.bytes_pagina, t.paginas, t.campos_cabecera),
                             (p, 3, (1, 2, 8)))

    def test_conjunto(self):
        f = conjunto([("obra.pz8", b"8.0 "+bytes(30)),
                      ("obraA.pt8", tabla()), ("obraB.pt8", tabla(1024)),
                      ("obraA.LCK", b"")])
        r = inspeccionar_conjunto(f)
        self.assertEqual([(t.identificador, t.bytes_pagina) for t in r],
                         [("A", 512), ("B", 1024)])

    def test_rechazos(self):
        cab = ("obra.pz8", b"8.0 ")
        for miembros in ([cab], [cab, ("otraA.pt8", tabla())],
                         [cab, ("obraA.pt8", tabla()[:-1])],
                         [cab, ("obraA.pt8", b"desconocido")],
                         [cab, ("../obraA.pt8", tabla())],
                         [cab, ("OBRA.PZ8", b"8.0 "), ("obraA.pt8", tabla())],
                         [("obra.pz8", b"9.0 "), ("obraA.pt8", tabla())]):
            with self.subTest(miembros=[n for n, _ in miembros]):
                with self.assertRaises(FormatoCYPInvalido):
                    inspeccionar_conjunto(conjunto(miembros))


if __name__ == "__main__":
    unittest.main()
