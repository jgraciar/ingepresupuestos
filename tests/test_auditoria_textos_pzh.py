# SPDX-License-Identifier: GPL-3.0-or-later
"""Pruebas propias, sin binarios de obras de terceros."""
import struct
import unittest
from core.textos_pzh import leer_registros_textos_pzh, leer_textos_pzh


def muestra(tipo=1, datos=b'Hola', longitud=None, cola=b''):
    s=570
    l=17+len(datos)
    e=s+l
    final=e+17
    b=bytearray(final+len(cola))
    struct.pack_into('<4I',b,210,1,s,e,0)
    if cola:
        struct.pack_into('<I',b,302,final)
    struct.pack_into('<IIBII',b,s,l,0,tipo,len(datos) if longitud is None else longitud,len(datos))
    b[s+17:e]=datos
    b[e:e+13]=b'A'.ljust(13,b' ')
    struct.pack_into('<I',b,e+13,s)
    b[final:]=cola
    return bytes(b)


class AuditoriaTextosPZHTest(unittest.TestCase):
    def test_plano_y_rtf(self):
        for tipo, datos in ((1,b'Instalaci\xf3n'),(2,b'{\\rtf1 Texto}')):
            b=muestra(tipo,datos,cola=b'otra tabla')
            r,=leer_registros_textos_pzh(b,ampliar=True)
            self.assertEqual((r.codigo_nativo,r.tipo,r.contenido,r.comprimido),
                             (b'A',tipo,datos,False))
            with self.assertRaises(ValueError):
                leer_textos_pzh(b)
        r,=leer_textos_pzh(muestra(2,b'{\\rtf1 Texto}'))
        self.assertEqual(r.rtf,b'{\\rtf1 Texto}')

    def test_compresion(self):
        b=muestra(1,b'\x01\x00\x00\x00\xe7\x80',longitud=1)
        r,=leer_registros_textos_pzh(b,ampliar=True)
        self.assertEqual((r.contenido,r.comprimido),(b'C',True))

    def test_rechazar_corrupcion(self):
        b=muestra(1,b'Hola',cola=b'otra tabla')
        for off in (302,570,574,578,583,570+17+4+13):
            x=bytearray(b);x[off]^=128
            with self.subTest(off=off), self.assertRaises(ValueError):
                leer_registros_textos_pzh(bytes(x),ampliar=True)
        for b in (muestra(1,b'\x02\x00\x00\x00\xe7\x80',longitud=1),
                  muestra(1,b'\x01\x00\x00\x00\xe7',longitud=1),
                  muestra(2,b'No RTF')):
            with self.assertRaises(ValueError):
                leer_registros_textos_pzh(b,ampliar=True)


if __name__=='__main__':
    unittest.main()
