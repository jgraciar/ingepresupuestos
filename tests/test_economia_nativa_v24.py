# SPDX-License-Identifier: GPL-3.0-or-later
import struct
import unittest
from decimal import Decimal as D
from core.economia_nativa_v24 import (
    _PREFIJO_34, _PREFIJO_43, leer_economia_v24,
)
from core.certificacion_nativa_v6 import VarianteNoContrastada


def datos(n, etiqueta=b'TVA'):
    p=_PREFIJO_34 if n==232 else _PREFIJO_43
    off=len(p)
    b=bytearray(n);b[:off]=p
    struct.pack_into('<6d',b,off,10,0,0,35,7,20)
    struct.pack_into('<H',b,off+48,len(etiqueta))
    b[off+50:off+50+len(etiqueta)]=etiqueta
    b[off+50+len(etiqueta):off+52+len(etiqueta)]=b'\1\3'
    if n==248:struct.pack_into('<d',b,147,5)
    return bytes(b)


class TestEconomiaV24(unittest.TestCase):
    def test_siete_longitudes(self):
        for n in (232,245,248,396,537,566,729):
            x=leer_economia_v24(datos(n,b'' if n==245 else b'TVA'))
            self.assertEqual((x.gastos_generales,x.beneficio_industrial,x.impuesto),(D(35),D(7),D(20)))
            self.assertEqual(x.porcentajes_costes,(D(10),D(0),D(0)))
            self.assertEqual(x.retencion,D(5) if n==248 else None)
    def test_etiqueta_iva(self):
        self.assertEqual(leer_economia_v24(datos(537,b'IVA')).etiqueta_impuesto,b'IVA')
    def test_unknown_rejected(self):
        for b in (datos(248)[:-1],datos(537,b'XXX'),b'\x11'+datos(248)[1:]):
            with self.assertRaises(VarianteNoContrastada):leer_economia_v24(b)
    def test_valores_ausentes_no_inferidos(self):
        x=leer_economia_v24(datos(729))
        self.assertIsNone(x.retencion)
