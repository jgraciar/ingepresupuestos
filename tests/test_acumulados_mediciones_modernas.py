# SPDX-License-Identifier: GPL-3.0-or-later
import struct
import unittest
from decimal import Decimal as D
from types import SimpleNamespace as N
from core.acumulados_mediciones_modernas import _leer_campos, sumar_subtotales_observados


def registro(b,f=12):
    m=N(fin_interpretado=0,fin_registro=len(b),padre=b'A',hijo=b'U')
    return _leer_campos(b,m,f)


def valor(tag,i,v):return bytes((tag,i))+struct.pack('<d',v)


class AcumuladosModernosTest(unittest.TestCase):
    def test_subtotal_acumulado_y_parcial_independientes(self):
        b=b'\x14\0\1\0'+valor(21,0,10)+valor(23,0,10)+bytes((26,))+struct.pack('<d',2)+b'\x1b\0'
        r=registro(b)
        self.assertEqual(r.subtotales,((0,D('10')),))
        self.assertEqual(r.acumulados,((0,D('10')),))
        self.assertEqual(r.parcial,D('2'))
        self.assertEqual(b[r.fin_interpretado:],b'\x1b\0')

    def test_orden_fisico_no_es_total_y_ausencia(self):
        a=registro(b'\x14\0\1\0'+valor(21,0,30)+valor(23,0,30)+b'\0')
        b=registro(b'\x14\0\1\0'+valor(23,0,20)+b'\0')
        self.assertEqual(sumar_subtotales_observados([a,b]),{(b'A',b'U'):D(30)})
        self.assertEqual(sumar_subtotales_observados([b]),{(b'A',b'U'):None})

    def test_segundo_indice_no_se_mezcla(self):
        r=registro(b'\x14\0\3\0\x14\1\1\0\x16\2'+valor(24,1,26.1)+b'\0',10)
        self.assertEqual(r.indicadores,((0,3),(1,1)))
        self.assertEqual(r.acumulados,((1,D('26.1')),))
        self.assertIsNone(r.parcial)

    def test_rechaza_corrupcion(self):
        for b in (b'\x14\0',b'\x14\0\1\0'+valor(23,0,float('nan'))+b'\0',b'\x14\0\1\0'+valor(23,0,2)+valor(23,0,3)+b'\0',b'\x14\0\1\0\0X'):
            with self.subTest(b=b),self.assertRaises(ValueError):registro(b)

if __name__=='__main__':unittest.main()
