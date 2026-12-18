# SPDX-License-Identifier: GPL-3.0-or-later
import struct
import unittest
from decimal import Decimal as D
from types import SimpleNamespace as N
from core.acumulados_mediciones_modernas import _leer_campos
from core.formulas_mediciones_modernas import (
    _leer_sufijo, auditar_formulas_mediciones_12_11, reglas_parcial)


def campo(t, v, i=0):
    return bytes((t,i))+struct.pack('<d',v)


def sufijo(extra=b'', marcador=True):
    return (b'\x1b\x01' if marcador else b'')+extra+b'\x2c'+bytes(8)+b'\x31\x01000001\0\0'


def leer(b):
    m=N(fin_interpretado=0,fin_registro=len(b),dimensiones=(D(10),None,None,None))
    r=_leer_campos(b,m,12,auditoria_12_11=True)
    return _leer_sufijo(b,r,variante_12_11=True)


class Mediciones1211Test(unittest.TestCase):
    def test_sufijo_campos_separados(self):
        s=leer(b'\x14\0\1\0'+campo(23,10)+bytes((26,))+struct.pack('<d',10)
               +sufijo(b'\x1c\x01\x1d\x00'))
        self.assertEqual(dict(s.campos),{27:b'\x01',28:b'\x01',29:b'\0',
                                         44:bytes(8),49:b'000001'})
        self.assertIn((None,2),reglas_parcial(s))

    def test_indicador_ausente_no_equivale_a_cero(self):
        b=campo(23,10)+bytes((26,))+struct.pack('<d',10)+sufijo(marcador=False)
        s=leer(b)
        self.assertEqual(s.registro.indicadores,())
        self.assertEqual(s.registro.acumulados,((0,D(10)),))
        self.assertEqual(s.registro.parcial,D(10))
        with self.assertRaises(ValueError):
            _leer_campos(b,s.registro.medicion,12)

    def test_indicador_ausente_solo_variante_observada(self):
        for b in (campo(23,10,1)+sufijo(), campo(21,10)+campo(23,10)+sufijo(),
                  b'\x14\x01\x01\0'+campo(23,10)+sufijo(),sufijo()):
            with self.subTest(b=b),self.assertRaises(ValueError):leer(b)

    def test_sufijo_rechaza_desconocidos_y_truncados(self):
        for b in (sufijo()[:-1],sufijo()[:-1]+b'\x46\0',
                  b'\x1b\1\x31\x01A\0\0',sufijo(b'\x1b\x01')):
            with self.subTest(b=b),self.assertRaises(ValueError):
                leer(b'\x14\0\1\0'+campo(23,10)+b)

    def test_cabecera_explicita(self):
        for b in (b'',struct.pack('<HH',12,9),struct.pack('<HH',10,11)):
            with self.subTest(b=b),self.assertRaises(ValueError):
                auditar_formulas_mediciones_12_11(b)


if __name__=='__main__':unittest.main()
