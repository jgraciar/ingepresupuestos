# SPDX-License-Identifier: GPL-3.0-or-later
import struct
import unittest
from decimal import Decimal
from types import SimpleNamespace
from core.campos_conceptos_modernos import _prefijo


def registro(familia,payload):
    b=bytes(12 if familia==10 else 16)+payload
    c=SimpleNamespace(posicion=0,fin_registro=len(b),fin_anexo=len(b),
                      codigo=b"U",identificador=0)
    return b,c


class CamposModernosTest(unittest.TestCase):
    def test_campos_y_precio_familia_10(self):
        p=b"\x01U\0\x02\x08\x06m\0\x07Resumen\0\x08EUR\0"
        p+=b"\x0a\x00"+struct.pack("<d",2.5)+b"\x0a\x01"+struct.pack("<d",3)
        p+=b"\x18\x01"
        r=_prefijo(*registro(10,p),10)
        self.assertEqual((r.unidad,r.resumen,r.moneda),(b"m",b"Resumen",b"EUR"))
        self.assertEqual((r.precio_0,r.precio_1),(Decimal("2.5"),Decimal("3")))
        self.assertEqual(r.fin_registro-r.fin_prefijo,2)

    def test_unicode_y_precio_ausente(self):
        p=b"\x01\x01U\0\x05\x01ud\0\x06\x00"+"Línea – acero".encode("utf-16le")+b"\0\0"
        p+=b"\x07\x01"+struct.pack("<d",0)
        r=_prefijo(*registro(12,p),12)
        self.assertEqual(r.resumen,"Línea – acero")
        self.assertIsNone(r.precio_0)
        self.assertEqual(r.precio_1,Decimal(0))

    def test_rechaza_corrupcion(self):
        for p in (b"\x01U\0\x06m",
                  b"\x01U\0\x0a\x00\x01",
                  b"\x01U\0\x0a\x00"+struct.pack("<d",float("nan")),
                  b"\x01U\0\x06m\0\x06m\0"):
            with self.subTest(p=p),self.assertRaises(ValueError):
                _prefijo(*registro(10,p),10)


if __name__=="__main__":
    unittest.main()
