# SPDX-License-Identifier: GPL-3.0-or-later
import struct
import unittest
from decimal import Decimal as D
from core.catalogo_ic17 import leer_catalogo_ic17, leer_concepto_catalogo_ic17
from core.certificacion_nativa_v6 import VarianteNoContrastada
from core.auditoria_obra_nativa import auditar_estado_nativo
from test_contraste_certificacion_v17 import texto,cabecera
from test_economia_nativa_v24 import datos


def relacion(codigo,tipo=0x22,v1=0,v2=0):
    f=bytearray(39);struct.pack_into('<H',f,2,tipo)
    struct.pack_into('<2d',f,4,v1,v2)
    if tipo==0x40:f[-1]=1
    return b'\1'+texto(codigo)+f+(bytes(24) if tipo==0x40 else b'')


def cap(tipo,p,rs):
    h=bytearray(44 if tipo==2 else 36)
    struct.pack_into('<d',h,5,p);struct.pack_into('<I',h,len(h)-4,len(rs))
    return cabecera(tipo)+h+b''.join(rs)+bytes(8)


def recurso(tipo,p):
    return cabecera(tipo)+bytes(5)+struct.pack('<d',p)+bytes(39)


def muestra():
    return {b'DG_DATOSBDARQ':datos(729),
            b'IC\x01':cap(7,0,[relacion(b'01',0x29)]),
            b'IC01':cap(3,0,[relacion(b'PART',0x23),relacion(b'R2',0x40),
                             relacion(b'R1',0x22,v1=1.1)]),
            b'ICPART':cap(2,10.01,[relacion(b'R1',2,2),relacion(b'R2',2,1)]),
            b'ICR1':recurso(16,3),b'ICR2':recurso(64,4.01)}


class TestCatalogoIC17(unittest.TestCase):
    def test_catalogo_completo_y_recursos_compartidos(self):
        r=muestra();x=leer_catalogo_ic17(r)
        self.assertEqual(x['estado'],'leido')
        self.assertEqual(x['relaciones'],6)
        self.assertEqual(x['conteo_tipos'],{7:1,3:1,2:1,16:1,64:1})
        self.assertEqual(x['descompuestos'][b'ICPART']['estado'],'coinciden_ambos')
        self.assertEqual(x['conceptos'][b'ICR2'].precio,D('4.01'))
        self.assertEqual(x['conceptos'][b'IC01'].relaciones[-1].valor_1,D('1.1'))
        self.assertEqual(x['conceptos'][b'IC01'].registro,r[b'IC01'])
        self.assertFalse(x['importacion_autorizada'])
    def test_no_interpreta_precisiones_ni_codigos(self):
        r=muestra();r[b'ICR1']=recurso(0,3.456)
        x=leer_catalogo_ic17(r)
        self.assertEqual(x['conceptos'][b'ICR1'].tipo,0)
        self.assertEqual(x['conceptos'][b'ICR1'].precio,D('3.456'))
        self.assertEqual(x['estado'],'diferencia')
    def test_capitulos_vacios(self):
        r=muestra();r[b'IC01']=cap(3,0,[relacion(b'PART',0x23),relacion(b'R2',0x40),
                                      relacion(b'R1',0x22),relacion(b'02',0x29)])
        r[b'IC02']=cap(3,0,[])
        x=leer_catalogo_ic17(r)
        self.assertEqual(x['conteo_tipos'][3],2)
    def test_rechaza_hijo_ausente_duplicado_o_ciclo(self):
        for rs in ([relacion(b'ZZ',0x29)],[relacion(b'01',0x29)],
                   [relacion(b'R1')]*2):
            r=muestra();r[b'IC01']=cap(3,0,rs)
            with self.assertRaises(VarianteNoContrastada):leer_catalogo_ic17(r)
        r=muestra();r[b'ICR3']=recurso(48,1)
        with self.assertRaises(VarianteNoContrastada):leer_catalogo_ic17(r)
    def test_marca_diferencias_descompuestos(self):
        r=muestra();r[b'ICPART']=cap(2,10.02,[relacion(b'R1',2,2),relacion(b'R2',2,1)])
        x=leer_catalogo_ic17(r)
        self.assertEqual(x['diferencias_descompuestos'],(b'ICPART',))
        self.assertEqual(x['descompuestos'][b'ICPART']['diferencia_lineas'],D('-.01'))
    def test_no_confunde_mediciones_con_catalogo(self):
        r=muestra();r[b'MEDIC_00000001']=b''
        with self.assertRaises(VarianteNoContrastada):leer_catalogo_ic17(r)
    def test_rechaza_extension_no_contrastada(self):
        r=muestra();b=r[b'IC01']
        with self.assertRaises(VarianteNoContrastada):leer_concepto_catalogo_ic17(b'IC01',b[:-1])
        with self.assertRaises(VarianteNoContrastada):leer_concepto_catalogo_ic17(b'IC01',b[:-1]+b'\1')
    def test_integracion_clasifica_catalogo(self):
        r=muestra();x=auditar_estado_nativo({k:(v,b'') for k,v in r.items()},decimales=3)
        self.assertEqual(x['presupuesto']['estado'],'no_aplica_catalogo')
        self.assertEqual(x['catalogo']['estado'],'leido')
        self.assertFalse(x['importacion_autorizada'])
