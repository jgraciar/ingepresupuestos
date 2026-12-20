# SPDX-License-Identifier: GPL-3.0-or-later
import struct
import unittest
from decimal import Decimal as D
from types import SimpleNamespace
from core.compresion_dcl import descomprimir_dcl
from core.cabecera_ole_50000 import auditar_cabecera_50000
from core.auditoria_mediciones_menfis import auditar_flujo_mediciones


def empaquetar(bits):
    return bytes(sum(int(b)<<i for i,b in enumerate(bits[k:k+8]))
                 for k in range(0,len(bits),8))


def literales(b):
    return ''.join('0'+format(x,'08b')[::-1] for x in b)


def literal_dcl(b):
    return b'\x00\x04'+empaquetar(literales(b)+'1000000011111111')


class CompresionDCLTest(unittest.TestCase):
    def test_vector_documentado(self):
        # Vector público de prueba del formato: no procede de un binario de terceros.
        self.assertEqual(descomprimir_dcl(bytes.fromhex('00048224258f807f'),13),
                         b'AIAIAIAIAIAIA')

    def test_referencia_solapada_y_medicion(self):
        raw = (b'\x01\x02\x03\x01'+struct.pack('<I',1)+bytes(16)+
               struct.pack('<d',2)+b'\0'+struct.pack('<d',2)+b'\0')
        # Tras siete literales, el código observado representa 17 ceros
        # por referencia a los dos ceros anteriores.
        bits=literales(raw[:7])+'100010100111000'+literales(raw[24:])+'1000000011111111'
        v=bytes.fromhex('15cd5b07')+b'\x00\x04'+empaquetar(bits)
        self.assertLess(len(v),len(raw))
        self.assertEqual(descomprimir_dcl(v[4:],len(raw)),raw)
        marca=bytes.fromhex('15cd5b07b168de3a')
        relleno=(-len(v))%32
        bloque=marca+struct.pack('<6I',0,4,len(raw),len(v),relleno,1)+v+bytes(relleno)
        flujo=marca+struct.pack('<6I',len(bloque),1,len(raw),len(v),0,0)+bloque
        r=auditar_flujo_mediciones(flujo,None,struct.pack('<II',4,32),
                                   {4:SimpleNamespace(campo44=D('2'))},precision=2)
        self.assertEqual(r['compresiones'],{'DCL':1})
        self.assertEqual(r['estados_precision'],{'exacto':1})
        self.assertEqual(r['estados_detalle'],{'ambos':1})
        self.assertFalse(r['importacion_autorizada'])

    def test_rechazos(self):
        b=bytes.fromhex('00048224258f807f')
        for datos,n in ((b,12),(b,14),(b[:-1],13),(b+b'\0',13),
                        (b'\x01'+b[1:],13),(b'\x00\x03'+b[2:],13),
                        (b'\x00\x04'+empaquetar('100010100111000'+'1000000011111111'),17),
                        (b,256*1024*1024+1)):
            with self.subTest(datos=datos[:8],n=n), self.assertRaises(ValueError):
                descomprimir_dcl(datos,n)

    def test_cabecera_y_precision(self):
        raw=bytearray(1104);raw[:9]=bytes.fromhex('4d454e323530383937')
        struct.pack_into('<12i',raw,960,2,2,3,3,2,2,2,3,0,0,0,0)
        struct.pack_into('<6d',raw,1008,0,.13,.06,0,0,.16)
        f=lambda: struct.pack('<II',16,len(raw))+bytes.fromhex('15cd5b07')+literal_dcl(bytes(raw))
        r=auditar_cabecera_50000(f())
        self.assertEqual(r['precision_medicion_candidata'],3)
        self.assertEqual(r['candidatos_economicos'],{'gg_fraccion':'0.13','bi_fraccion':'0.06','iva_fraccion':'0.16'})
        self.assertFalse(r['aplicacion_economica_autorizada'])
        struct.pack_into('<i',raw,988,2)
        self.assertIsNone(auditar_cabecera_50000(f())['precision_medicion_candidata'])
        struct.pack_into('<i',raw,968,-1)
        struct.pack_into('<i',raw,988,-1)
        self.assertIsNone(auditar_cabecera_50000(f())['precision_medicion_candidata'])
        with self.assertRaises(ValueError):
            auditar_cabecera_50000(f()[:-1])


if __name__ == '__main__':
    unittest.main()
