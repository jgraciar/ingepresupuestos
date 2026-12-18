# SPDX-License-Identifier: GPL-3.0-or-later
import struct
import unittest
from decimal import Decimal as D
from core.contenedor_cfb import CFBInvalido
from core.lectura_men import BloqueMEN, LecturaMEN, RelacionMEN
from core.mediciones_men import (
    leer_medicion_men, calcular_medicion_men, auditar_mediciones_men,
)


def bloque(m, total, filas):
    n=len(filas); b=bytearray(32)
    b[:4]=bytes((1,2,3,m));struct.pack_into('<I',b,4,n);struct.pack_into('<d',b,24,total)
    b+=bytes(f for f,v,t in filas)
    for i in range(4):
        if m & (1<<i):
            for f,v,t in filas:b+=struct.pack('<d',v[i])
    for f,v,t in filas:b+=t+b'\0'
    return BloqueMEN(1,len(b),(0,0,0),bytes(b))


class TestMedicionesMEN(unittest.TestCase):
    def test_columnas_ausentes_y_ceros(self):
        b=bloque(11,7.50,[(0,(2,3,None,0),b'A'),(0,(1,0,None,1.5),b'B')])
        m=leer_medicion_men(b)
        self.assertEqual(m.lineas[0].dimensiones,(D(2),D(3),None,D(0)))
        self.assertEqual(calcular_medicion_men(m),(D('7.50'),(D('6.00'),D('1.50'))))
    def test_formula_y_subtotal(self):
        b=bloque(15,35.00,[(71,(0,0,0,0),b'Grupo'),(69,(1,2,3,4),b'(b+c)/2*d'),
                           (0,(1,8,2,4),b''),(80,(0,0,0,0),b''),
                           (0,(1,5,0,0),b'')])
        self.assertEqual(calcular_medicion_men(leer_medicion_men(b)),
                         (D(35),(None,D(10),D(20),None,D(5))))
    def test_redondeo_parcial(self):
        b=bloque(3,.02,[(0,(1,.005,None,None),b''),(0,(1,.005,None,None),b'')])
        self.assertEqual(calcular_medicion_men(leer_medicion_men(b))[0],D('.02'))
    def test_formula_no_ejecutable(self):
        for f in (b'__import__("os")',b'a.__class__',b'a**9999',b'a/(b-b)',b'a[0]'):
            b=bloque(3,0,[(69,(1,2,None,None),f)])
            with self.assertRaises(CFBInvalido):calcular_medicion_men(leer_medicion_men(b))
    def test_bloque_invalido(self):
        b=bloque(1,1,[(0,(1,None,None,None),b'')])
        for r in (b.contenido[:-1],bytes(5),b.contenido[:32]+b'X'+b.contenido[33:]):
            with self.assertRaises(CFBInvalido):leer_medicion_men(BloqueMEN(1,len(r),(0,0,0),r))
    def test_auditoria_no_sustituye_datos(self):
        b=bloque(1,2,[(0,(1,None,None,None),b'')])
        r=RelacionMEN(1,1,2,b'B',D('3'),True,b'')
        l=LecturaMEN((),(r,),0,0,(),(b,),b'')
        a=auditar_mediciones_men(l)[0]
        self.assertEqual(a['estado'],'diferencia')
        self.assertEqual(a['diferencia_calculo'],D(-1))
        self.assertEqual(a['diferencia_relacion'],D(-1))
    def test_comprimido_pendiente(self):
        b=BloqueMEN(1,100,(0,0,0),b'abc')
        r=RelacionMEN(1,1,2,b'B',D('3'),True,b'')
        l=LecturaMEN((),(r,),0,0,(),(b,),b'')
        self.assertEqual(auditar_mediciones_men(l)[0]['estado'],'comprimida_pendiente')
