# SPDX-License-Identifier: GPL-3.0-or-later
import struct
import unittest
from decimal import Decimal as D
from core.certificacion_historica_mixta import (
    leer_medcer_mixto, leer_resumen_v5_periodos, auditar_certificaciones_mixtas,
    VarianteNoContrastada,
)


def medcer(v, valores, inicio=0, precio=10, ref=None):
    base=5 if v==6 else 3
    b=bytearray(b'\xff\xff'+struct.pack('<HI',v,base+len(valores)))
    for i,q in enumerate([0]*base+list(valores)):
        if v==6 and i in (3,4):
            b+=b'\x02\0';continue
        b+={3:b'\0',4:b'\1',6:b'\x02\x01'}[v]
        b+=struct.pack('<dd',q,0)
        b+=(b'\x01\x0e\0'+ref) if ref and i==0 else b'\0'
        if v>=4:b+=bytes(2)
    b+=struct.pack('<d',precio)+bytes((1,len(valores)))+bytes(4)
    for i in range(inicio,inicio+len(valores)):b+=struct.pack('<H',i)+b'\1\0\0'
    if v>=4:b+=struct.pack('<I',2)+bytes(40)
    return bytes(b)


def cabecera(importes):
    b=bytearray(36)
    b[:8]=b'\xff\xff\x05\0\x01\0\0\x01'
    struct.pack_into('<I',b,32,len(importes))
    for i,importe in enumerate(importes):
        r=bytearray(46);r[0]=3;struct.pack_into('<dddI',r,1,16,importe,1,1060801+100*i)
        b+=r
    return bytes(b)+bytes(20)


class TestHistoricaMixta(unittest.TestCase):
    def test_tres_variantes_y_periodos(self):
        r={b'DG_DATCERTIF':cabecera([10,60,120]),
           b'MEDCER00000001':medcer(3,[1,2,3]),
           b'MEDCER00000002':medcer(4,[4,5],inicio=1),
           b'MEDCER00000003':medcer(6,[4],inicio=2)}
        a=auditar_certificaciones_mixtas(r)
        self.assertEqual(a['diferencias'],(0,0,0));self.assertFalse(a['importacion_autorizada'])
        self.assertIsNone(a['mediciones'][b'MEDCER00000003'].puestos[3])
    def test_referencia_ausente(self):
        r={b'DG_DATCERTIF':cabecera([10]),b'MEDCER00000001':medcer(3,[1],ref=b'TBLMED00000001')}
        with self.assertRaises(VarianteNoContrastada):auditar_certificaciones_mixtas(r)
    def test_periodo_no_contiguo(self):
        b=bytearray(medcer(3,[1,2]));b[-5:-3]=b'\x02\0'
        with self.assertRaises(VarianteNoContrastada):leer_medcer_mixto(bytes(b))
    def test_historial_incompleto(self):
        r={b'DG_DATCERTIF':cabecera([10,20]),b'MEDCER00000001':medcer(3,[1])}
        with self.assertRaises(VarianteNoContrastada):auditar_certificaciones_mixtas(r)
    def test_diferencia_no_se_corrige(self):
        r={b'DG_DATCERTIF':cabecera([15]),b'MEDCER00000001':medcer(3,[1])}
        self.assertEqual(auditar_certificaciones_mixtas(r)['diferencias'],(D(-5),))
    def test_truncamientos(self):
        with self.assertRaises(VarianteNoContrastada):leer_medcer_mixto(medcer(6,[1])[:-1])
        with self.assertRaises(VarianteNoContrastada):leer_resumen_v5_periodos(cabecera([10])[:-1])
