# SPDX-License-Identifier: GPL-3.0-or-later
import struct
import unittest
from decimal import Decimal
from core.economia_v8 import leer_economia_v8
from core.lector_cyp import FormatoCYPInvalido


def muestra(precio=12.34, enlace=b"\xff"*4, duplicada=False, tag=b"\x09"):
    cab = bytearray(512)
    cab[:8] = b"FC\x00\x00\x01\x00\x00\x00"
    struct.pack_into("<H", cab, 8, 512)
    struct.pack_into("<HHH", cab, 20, 1, 13, 19)
    datos = bytearray(512)
    datos[:2] = b"\x00D"
    struct.pack_into("<HH", datos, 4, 0x8001, 1)
    datos[8:21] = b"U01".ljust(13, b" ")
    # Referencia de cuatro bytes: prefijo cero, página LE, número de registro.
    datos[21:25] = b"\x00\x34\x12\x00"
    struct.pack_into("<H", datos, 25, 1)
    variable = bytearray(512)
    variable[:2] = b"\x00V"
    struct.pack_into("<H", variable, 2, 0x1234)
    struct.pack_into("<H", variable, 10, 1)
    registro = enlace + b"\x01\x11\x00\x02\x08\x04BASE\x00\x05ud\x00\x06Unidad\x00\x08\x2e\x22" + tag + struct.pack("<d", precio) + b"\x3a\x01"
    variable[12:12+len(registro)] = registro
    struct.pack_into("<HH", variable, 508, 12+len(registro), 12)
    return bytes(cab+datos+variable+(variable if duplicada else bytearray()))


class EconomiaV8Test(unittest.TestCase):
    def test_precio_y_referencia(self):
        r = leer_economia_v8(muestra())
        c = r.conceptos[b"U01"]
        self.assertEqual((c.unidad,c.resumen,c.precio), ("ud","Unidad",Decimal("12.34")))
        self.assertFalse(r.pendientes)

    def test_pendientes_sin_inventar_precios(self):
        for datos in (muestra(float("nan")), muestra(enlace=b"\x00\x00\x01\x00"),
                      muestra(duplicada=True), muestra(tag=b"\x0a")):
            with self.subTest():
                r = leer_economia_v8(datos)
                self.assertFalse(r.conceptos)
                self.assertIn(b"U01",r.pendientes)

    def test_precio_cero_explicito(self):
        r = leer_economia_v8(muestra(0))
        self.assertEqual(r.conceptos[b"U01"].precio, Decimal(0))

    def test_fragmentos_y_ciclos(self):
        def pagina(numero, contenido):
            p = bytearray(512)
            p[:2] = b"\x00V"
            struct.pack_into("<H", p, 2, numero)
            struct.pack_into("<H", p, 10, 1)
            p[12:12+len(contenido)] = contenido
            struct.pack_into("<HH", p, 508, 12+len(contenido), 12)
            return bytes(p)

        original = muestra()
        fin = struct.unpack_from("<H", original, 1024+508)[0]
        registro = original[1024+16:1024+fin]
        # El enlace puede dividir incluso el campo de precio.
        corte = len(registro)-6
        enlace = b"\x00\x35\x12\x00"
        primero = pagina(0x1234, enlace+registro[:corte])
        segundo = pagina(0x1235, b"\xff"*4+registro[corte:])
        r = leer_economia_v8(original[:1024]+primero+segundo)
        self.assertEqual(r.conceptos[b"U01"].precio, Decimal("12.34"))
        for ultimo in (pagina(0x1235, b"\x00\x34\x12\x00"+registro[corte:]),
                       pagina(0x1235, b"\xff"*4+registro[corte:-2]+b"xx")):
            r = leer_economia_v8(original[:1024]+primero+ultimo)
            self.assertFalse(r.conceptos)
            self.assertIn(b"U01", r.pendientes)

    def test_cabecera_invalida(self):
        with self.assertRaises(FormatoCYPInvalido):
            leer_economia_v8(b"incorrecto")


if __name__ == "__main__":
    unittest.main()
