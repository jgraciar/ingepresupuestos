# SPDX-License-Identifier: GPL-3.0-or-later
from decimal import Decimal as D
from types import SimpleNamespace as N
import unittest
from core.contraste_cantidades_modernas import cantidad_contraste


def concepto(clase, precio=None):
    return N(clase=clase, precio_0=D(precio) if precio is not None else None)


def relacion(q=None):
    return N(valores_5=() if q is None else ((0,D(q)),))


class ContrasteCantidadesTest(unittest.TestCase):
    def test_porcentaje_base_minima_y_ruido(self):
        a, b = concepto(5), concepto(9,'11.200000000000001')
        self.assertEqual(cantidad_contraste(10,a,b,relacion('.0003'),b'\0'),D(0))
        self.assertEqual(cantidad_contraste(12,a,b,relacion('.0005'),b'\0'),D('.112'))
        self.assertIsNone(cantidad_contraste(12,a,b,relacion(),b'\0'))

    def test_patrones_capitulos_ambas_variantes(self):
        a = concepto(4)
        for f, cola in ((10,bytes.fromhex('06000112010000')),
                        (12,bytes.fromhex('0600010c01004501310000'))):
            self.assertEqual(cantidad_contraste(f,a,a,relacion('1'),cola),D(0))
            self.assertEqual(cantidad_contraste(f,a,a,relacion(),b'\0'),D(1))
            self.assertIsNone(cantidad_contraste(f,a,a,relacion(),b'\xff'))
            self.assertEqual(cantidad_contraste(f,a,concepto(5),relacion('1'),cola),D(1))

    def test_cantidad_ausente_no_es_cero(self):
        a,b = concepto(4),concepto(5)
        self.assertIsNone(cantidad_contraste(10,a,b,relacion(),b'\0'))
        self.assertEqual(cantidad_contraste(10,a,b,relacion('0'),b'\0'),D(0))
        with self.assertRaises(ValueError):
            cantidad_contraste(8,a,b,relacion(),b'\0')


if __name__ == '__main__':
    unittest.main()
