# SPDX-License-Identifier: GPL-3.0-or-later
import struct
import unittest
from decimal import Decimal as D
from core.contraste_certificacion_v17 import (
    leer_capitulo_v17, contrastar_certificacion_v17, VarianteNoContrastada,
)
from test_certificacion_nativa_v6 import resumen, condiciones, medicion


def texto(b):
    return struct.pack('<H',len(b))+b


def cabecera(tipo):
    return b'\x11\0\0\0'+bytes(4)+texto(b'')+bytes((0,tipo,0,0,0,1,0))+texto(b'')+texto(b'')


def capitulo(tipo, hijo, importe, q=1, ref=None):
    h=bytearray(52);struct.pack_into('<2d',h,5,importe,importe);struct.pack_into('<I',h,48,1)
    f=bytearray(53);f[2:4]=b'\x23\0' if ref else b'\x29\0'
    struct.pack_into('<3d',f,6,1,q,q+1 if ref else q)
    return (cabecera(tipo)+h+b'\1'+texto(hijo)+f+
            (b'\1'+texto(ref)+bytes(2) if ref else b'\0')+bytes(2)+bytes(8))


def datos():
    ref=b'MEDIC_00000001'
    c=bytearray(condiciones());struct.pack_into('<d',c,43,3)
    r={b'DG_DATOSBDARQ':bytes(c),b'DG_DATCERTIF':resumen([(1260131,30.9)]),
       b'IC\x01':capitulo(7,b'01',30.9),b'IC01':capitulo(3,b'PART',30.9,3,ref),
       b'ICPART':cabecera(2),ref:medicion(cantidad=3,precio=10.30)}
    bc={'raiz':'RAIZ','conceptos':{'RAIZ':{'precio':30.9},'01':{'precio':30.9},'PART':{'precio':10}},
        'descomp':{'RAIZ':[('01',1,1,[])],'01':[('PART',1,3,[])]},
        'k_origen':{k:{'valor':v} for k,v in [('ci',3),('gg',13),('bi',7),('iva',21)]},
        'mediciones':[{'padre':'01','hijo':'PART','total':3}],'decimales_medicion':3}
    return r,bc


class TestContrasteV17(unittest.TestCase):
    def test_contraste_completo(self):
        r,b=datos();a=contrastar_certificacion_v17(r,b)
        self.assertEqual(a['total'],D('30.90'))
        self.assertEqual(a['diferencia_total'],0)
        self.assertEqual(a['filas'][0]['diferencia_precio'],0)
        self.assertEqual(a['filas'][0]['cantidad_alternativa'],D(4))
        self.assertFalse(a['importacion_autorizada'])
    def test_sin_medicion_bc3_no_inventa(self):
        r,b=datos();b['mediciones']=[]
        self.assertIsNone(contrastar_certificacion_v17(r,b)['filas'][0]['diferencia_cantidad_m'])
    def test_preserva_discrepancias(self):
        r,b=datos();b['conceptos']['PART']['precio']=11
        a=contrastar_certificacion_v17(r,b)
        self.assertNotEqual(a['filas'][0]['diferencia_precio'],0)
        self.assertNotEqual(a['diferencia_total'],0)
    def test_asociacion_inequivoca(self):
        r,b=datos();b['descomp']['01'][0]=('OTRA',1,3,[])
        with self.assertRaises(VarianteNoContrastada):contrastar_certificacion_v17(r,b)
    def test_campos_ausentes_y_cero(self):
        r,b=datos();b['k_origen']['gg']['valor']=None
        self.assertIsNone(contrastar_certificacion_v17(r,b)['diferencias_porcentajes']['gg'])
        b['k_origen']['gg']['valor']=0
        self.assertEqual(contrastar_certificacion_v17(r,b)['diferencias_porcentajes']['gg'],D(-13))
    def test_truncado(self):
        r,b=datos()
        with self.assertRaises(VarianteNoContrastada):leer_capitulo_v17(r[b'IC01'][:-1])
