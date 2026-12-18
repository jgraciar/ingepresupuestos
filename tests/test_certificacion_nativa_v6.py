# SPDX-License-Identifier: GPL-3.0-or-later
"""Registros sintéticos reproducibles, sin distribuir binarios de terceros."""
import struct
import unittest
from decimal import Decimal as D
from datetime import date
from core.certificacion_nativa_v6 import (
    VarianteNoContrastada, leer_condiciones_v24, leer_resumen_v6,
    leer_medicion_v6, auditar_v6,
)


def condiciones():
    b=bytearray(248)
    b[:4]=b'\x18\0\0\0'; b[91:96]=b'\x03\0TVA'
    struct.pack_into('<3d',b,67,13,7,21); struct.pack_into('<d',b,147,4)
    return bytes(b)


def resumen(filas):
    b=bytearray(36)
    b[:8]=b'\xff\xff\x06\0\x01\0\0\x01'
    struct.pack_into('<I',b,32,len(filas))
    for f, importe in filas:
        r=bytearray(46);r[0]=3
        struct.pack_into('<dddI',r,1,21,importe,1,f)
        b+=r
    b+=bytes(24)
    return bytes(b)


def medicion(n=6, cantidad=3, precio=12.34, ref=None):
    b=bytearray(b'\xff\xff\x06\0'+struct.pack('<I',n))
    for j in range(n):
        b+=b'\x02\x01'+struct.pack('<dd',cantidad if j==n-1 else 0,0)
        if ref and j==0:
            b+=b'\x01\x0e\0'+ref
        else:
            b+=b'\0'
        b+=b'\0\0'
    if n==5:
        b+=bytes(14)
    else:
        cola=bytearray(23+5*(n-6))
        struct.pack_into('<d',cola,0,precio);cola[8]=1;cola[9]=n-5
        b+=cola
    return bytes(b)


class TestNativaV6(unittest.TestCase):
    def test_condiciones(self):
        c=leer_condiciones_v24(condiciones())
        self.assertEqual((c.gastos_generales,c.beneficio_industrial,c.impuesto,c.retencion),
                         (D(13),D(7),D(21),D(4)))
    def test_periodos(self):
        p=leer_resumen_v6(resumen([(1260131,37.02),(1260228,42.22)]))
        self.assertEqual(p[0].fecha,date(2026,1,31))
        self.assertEqual(p[1].incremento,D('5.20'))
    def test_medicion_y_conciliacion(self):
        r={b'DG_DATOSBDARQ':condiciones(),b'DG_DATCERTIF':resumen([(1260131,37.02)]),
           b'MEDIC_00000001':medicion()}
        a=auditar_v6(r)
        self.assertEqual(a['diferencia'],D(0));self.assertFalse(a['importacion_autorizada'])
    def test_ausencia_y_cero(self):
        r={b'DG_DATOSBDARQ':condiciones(),b'MEDIC_00000001':medicion(5)}
        self.assertIsNone(auditar_v6(r)['acumulado_declarado'])
        r[b'DG_DATCERTIF']=resumen([])
        self.assertEqual(auditar_v6(r)['acumulado_declarado'],D(0))
    def test_referencia_ausente(self):
        r={b'DG_DATOSBDARQ':condiciones(),b'MEDIC_00000001':medicion(ref=b'TBLME_00000001')}
        with self.assertRaises(VarianteNoContrastada):auditar_v6(r)
    def test_truncamientos_y_version(self):
        for fn,b in ((leer_resumen_v6,resumen([(1260131,1)])),
                     (leer_medicion_v6,medicion()),(leer_condiciones_v24,condiciones())):
            with self.assertRaises(VarianteNoContrastada):fn(b[:-1])
            with self.assertRaises(VarianteNoContrastada):fn(b'\x00'+b[1:])
    def test_diferencia_sin_alterar(self):
        r={b'DG_DATOSBDARQ':condiciones(),b'DG_DATCERTIF':resumen([(1260131,40)]),
           b'MEDIC_00000001':medicion()}
        self.assertEqual(auditar_v6(r)['diferencia'],D('-2.98'))
    def test_fecha_invalida(self):
        with self.assertRaises(VarianteNoContrastada):leer_resumen_v6(resumen([(1260231,1)]))
