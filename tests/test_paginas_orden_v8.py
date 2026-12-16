# SPDX-License-Identifier: GPL-3.0-or-later
import struct
import unittest
from core.paginas_activas_v8 import seleccionar_paginas_activas
from core.orden_v8 import leer_orden_v8
from core.lector_cyp import FormatoCYPInvalido
from test_referencias_v8 import tabla


def directorio(direccion=5):
    cab = bytearray(tabla("C")[:512])
    struct.pack_into("<H",cab,76,1)
    actual = bytearray(cab)
    struct.pack_into("<I",actual,4,2)
    p1 = bytearray(512)
    p1[:2] = b"PP"
    struct.pack_into("<HH",p1,2,1,1)
    p1[8:10] = b"\x00D"
    struct.pack_into("<H",p1,10,4)
    p2 = bytearray(p1)
    struct.pack_into("<H",p2,4,2)
    struct.pack_into("<H",p2,10,direccion)
    vieja = bytearray(512)
    vieja[:4] = b"\x00D\x01\x00"
    nueva = bytearray(vieja)
    nueva[100] = 7
    return bytes(cab+actual+p1+p2+vieja+nueva)


class DirectorioV8Test(unittest.TestCase):
    def test_seleccion_vigente(self):
        r = seleccionar_paginas_activas(directorio(),"C")
        self.assertEqual((r.generacion,r.directorios,r.paginas_activas),(2,1,1))
        self.assertEqual(len(r.datos),1024)
        self.assertEqual(r.datos[512+100],7)

    def test_direccion_incoherente(self):
        with self.assertRaises(FormatoCYPInvalido):
            seleccionar_paginas_activas(directorio(7),"C")


class OrdenV8Test(unittest.TestCase):
    def datos(self, enlace_incorrecto=False):
        original = tabla("R")
        d = bytearray(original[1024:1536])
        d[8+32:8+40] = b"\xff"*8
        d[58:108] = d[8:58]
        d[58+13:58+26] = b"M02".ljust(13,b" ")
        a,b = struct.pack("<HH",1,6),struct.pack("<HH",1,56)
        d[8+36:8+40] = b
        d[58+32:58+36] = b"\xff"*4 if enlace_incorrecto else a
        p = bytearray(512)
        p[:2] = b"\x00\x80"
        struct.pack_into("<H",p,6,1)
        p[16:29] = b"U01".ljust(13,b" ")
        p[29:33],p[33:37] = a,b
        return original[:1024]+d+original[1536:]+p

    def test_secuencia(self):
        r = leer_orden_v8(self.datos())
        self.assertEqual(r.ordenes[b"U01"],((b"U01",b"M01",b"  "),
                                            (b"U01",b"M02",b"  ")))
        self.assertFalse(r.pendientes)

    def test_enlace_incoherente(self):
        r = leer_orden_v8(self.datos(True))
        self.assertFalse(r.ordenes)
        self.assertIn(b"U01",r.pendientes)


if __name__ == "__main__":
    unittest.main()
