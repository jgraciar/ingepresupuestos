# SPDX-License-Identifier: GPL-3.0-or-later
import unittest
from decimal import Decimal as D
from types import SimpleNamespace as N
from core.formulas_mediciones_modernas import _leer_sufijo, reglas_parcial


def leer(b, dims=(D('20'),None,None,None), parcial=D('160')):
    m=N(fin_registro=len(b),dimensiones=dims)
    return _leer_sufijo(b,N(fin_interpretado=0,medicion=m,parcial=parcial))


class FormulasModernasTest(unittest.TestCase):
    def test_factor_literal_y_metadatos(self):
        b=b'\x1b'+bytes(10)+b'\x31\x01A\0\x39\x018\0\x43\x01\0'
        s=leer(b)
        self.assertEqual(s.expresion,b'8')
        self.assertEqual(s.factor,D(8))
        self.assertEqual(dict(s.campos)[49],b'A')
        self.assertIn((None,2),reglas_parcial(s))

    def test_precision_no_se_inventa(self):
        s=leer(b'\0',(D('4'),D('84.52566'),None,None),D('338.12'))
        self.assertEqual(reglas_parcial(s),((2,2),(2,3)))
        self.assertEqual(reglas_parcial(leer(b'\0',parcial=None)),())

    def test_expresiones_no_ejecutadas_y_sufijo_opaco(self):
        for b in (b'\x39\x01a*2\0\x43\x01\0',b'\x39\x018\0\x43\x02\0',b'\x39\x018\0\x44\0'):
            s=leer(b)
            self.assertIsNone(s.factor)
            self.assertEqual(reglas_parcial(s),())

    def test_corrupcion(self):
        for b in (b'\x1b\0',b'\x39\x018',b'\x39\x028\0',b'\0X',b'\x43\x01\x39\x018\0\0'):
            with self.subTest(b=b),self.assertRaises(ValueError):leer(b)


if __name__=='__main__':unittest.main()
