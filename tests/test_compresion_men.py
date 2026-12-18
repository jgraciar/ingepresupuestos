# SPDX-License-Identifier: GPL-3.0-or-later
import struct
import unittest
from decimal import Decimal as D
from core.compresion_men import descomprimir_men, FIRMA, MAX_BLOQUE
from core.contenedor_cfb import CFBInvalido
from core.cabecera_men import leer_cabecera_men
from core.lectura_men import BloqueMEN, LecturaMEN, RelacionMEN, contenido_men, texto_men
from core.mediciones_men import auditar_mediciones_men, leer_medicion_men
from test_mediciones_men import bloque


def empaquetar_literales(datos):
    # Sin comprimir referencias; bit 0 + literal LSB, seguido del código
    # de terminación (símbolo 15, 8 bits extra de valor 255).
    bits = []
    for byte in datos:
        bits += [0] + [(byte >> j) & 1 for j in range(8)]
    bits += [1] + [0]*7 + [1]*8
    out = bytearray((len(bits)+7)//8)
    for i, bit in enumerate(bits):
        out[i//8] |= bit << (i%8)
    return FIRMA + b'\0\x04' + out


class TestCompresionMEN(unittest.TestCase):
    def test_vector_publico(self):
        # Vector de ejemplo del formato DCL binario.
        b=FIRMA+bytes.fromhex('00 04 82 24 25 8f 80 7f')
        self.assertEqual(descomprimir_men(b,13),b'AIAIAIAIAIAIA')
        for d in (0,12,14,MAX_BLOQUE+1):
            with self.assertRaises(CFBInvalido):descomprimir_men(b,d)
        for t in (b[:-1],b+b'\0',b'\0'+b[1:],b[:4]+b'\x01'+b[5:]):
            with self.assertRaises(CFBInvalido):descomprimir_men(t,13)

    def test_literal_y_texto(self):
        b=b'Edificaci\xf3n'
        c=empaquetar_literales(b)
        x=BloqueMEN(1,len(b),(0,0,0),c)
        self.assertEqual(contenido_men(x),b)
        self.assertEqual(texto_men(x),'Edificación')
        self.assertEqual(x.contenido,c)
        self.assertIsNone(texto_men(BloqueMEN(1,100,(0,0,0),b'err')))

    def test_medicion_comprimida(self):
        orig=bloque(3,6,[(0,(2,3,None,None),b'Muro')])
        b=BloqueMEN(1,orig.longitud_original,(0,0,0),empaquetar_literales(orig.contenido))
        self.assertEqual(leer_medicion_men(b),leer_medicion_men(orig))
        r=RelacionMEN(1,1,2,b'B',D(6),True,b'')
        l=LecturaMEN((),(r,),0,0,(),(b,),b'')
        a=auditar_mediciones_men(l)[0]
        self.assertEqual(a['estado'],'conciliada')
        self.assertEqual(a['cantidad_calculada'],D(6))

    def test_cabecera(self):
        b=bytearray(1104);b[:12]=b'MEN250897\0\0\0'
        struct.pack_into('<8I',b,960,2,2,3,3,2,2,2,3)
        struct.pack_into('<6d',b,1008,.03,.13,.06,1.23457,.987654,.16)
        raw=struct.pack('<2I',5,len(b))+empaquetar_literales(b)
        c=leer_cabecera_men(raw)
        self.assertEqual(c.precisiones,(2,2,3,3,2,2,2,3))
        self.assertEqual(c.coeficientes,tuple(map(D,('0.03','0.13','0.06','1.23457','0.987654','0.16'))))
        self.assertEqual(c.registro,b)
        self.assertEqual(c.original,raw)
        self.assertFalse(c.importacion_autorizada)
        for t in (raw[:-1],raw[:4]+bytes(4)+raw[8:],raw[:8]+empaquetar_literales(bytes(1104))):
            with self.assertRaises(CFBInvalido):leer_cabecera_men(t)

    def test_fin_invalido(self):
        b=empaquetar_literales(b'ABC')
        with self.assertRaises(CFBInvalido):descomprimir_men(b+b'\x01',3)
        with self.assertRaises(CFBInvalido):descomprimir_men(b,4)
        with self.assertRaises(CFBInvalido):descomprimir_men(b[:6],3)
