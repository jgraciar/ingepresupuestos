# SPDX-License-Identifier: GPL-3.0-or-later
import struct
import unittest
from core.textos_v8 import leer_textos_v8
from core.lector_cyp import FormatoCYPInvalido


def muestra(texto=b"Texto de prueba\r\nDescripci\xf3n", longitud=None, indicador=0,
            discordante=False, enlace=b"\xff"*4):
    cab = bytearray(512)
    cab[:8] = b"FC\x00\x00\x01\x00\x00\x00"
    struct.pack_into("<H",cab,8,512)
    struct.pack_into("<HHH",cab,20,1,34,48)
    i = bytearray(512)
    i[:2] = b"\x00\x80"
    struct.pack_into("<H",i,6,1)
    clave = b"\x03"+b"U01".ljust(13,b" ")
    i[16:30] = clave
    struct.pack_into("<HH",i,30,1,6)
    d = bytearray(512)
    d[:2] = b"\x00D"
    struct.pack_into("<H",d,2,128)
    d[8:22] = clave
    if discordante:
        d[9] = ord("X")
    struct.pack_into("<I",d,26,len(texto) if longitud is None else longitud)
    d[42:46] = b"\x00\x34\x12\x00"
    struct.pack_into("<H",d,54,indicador)
    v = bytearray(512)
    v[:2] = b"\x00V"
    struct.pack_into("<H",v,2,0x1234)
    struct.pack_into("<H",v,10,1)
    bloque = enlace+texto
    v[12:12+len(bloque)] = bloque
    struct.pack_into("<HH",v,508,12+len(bloque),12)
    return bytes(cab+i+d+v)


class TextosV8Test(unittest.TestCase):
    def test_textos_exactos_e_indicadores(self):
        for indicador in (0,1):
            r = leer_textos_v8(muestra(indicador=indicador))
            self.assertEqual(r.textos[b"U01"], b"Texto de prueba\r\nDescripci\xf3n")
            self.assertFalse(r.pendientes)

    def test_codificacion_no_inventada(self):
        r = leer_textos_v8(muestra(struct.pack("<I",100)+b"datos",longitud=100))
        self.assertFalse(r.textos)
        self.assertIn(b"U01", r.pendientes)

    def test_lzhuf_literal_y_limites(self):
        from core.lzhuf_v8 import descomprimir_lzhuf
        # Código inicial de C (111001111), seguido de siete bits de relleno.
        self.assertEqual(descomprimir_lzhuf(bytes.fromhex("e780"),1),b"C")
        for datos, longitud in ((bytes.fromhex("e7"),1),
                                (bytes.fromhex("e781"),1),
                                (bytes.fromhex("e78000"),1),(b"",0),(b"",4194305)):
            with self.subTest(datos=datos,longitud=longitud):
                with self.assertRaises(FormatoCYPInvalido):
                    descomprimir_lzhuf(datos,longitud)

    def test_pagina_repetida_corroborada(self):
        original = muestra()
        variable = bytearray(original[1536:2048])
        # Diferencia fuera de los límites del fragmento referenciado.
        variable[400] = 23
        self.assertEqual(leer_textos_v8(original+variable).textos[b"U01"],
                         b"Texto de prueba\r\nDescripci\xf3n")
        # Dos contenidos incompatibles para la misma referencia.
        variable[17] ^= 1
        self.assertIn(b"U01",leer_textos_v8(original+variable).pendientes)

    def test_longitud_y_referencias(self):
        for datos in (muestra(longitud=40),muestra(discordante=True),
                      muestra(enlace=b"\x00\x34\x12\x00"),muestra(indicador=9)):
            r = leer_textos_v8(datos)
            self.assertFalse(r.textos)
            self.assertIn(b"U01",r.pendientes)

    def test_cabecera_invalida(self):
        with self.assertRaises(FormatoCYPInvalido):
            leer_textos_v8(b"incorrecto")


if __name__ == "__main__":
    unittest.main()
