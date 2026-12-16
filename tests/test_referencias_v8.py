# SPDX-License-Identifier: GPL-3.0-or-later
import struct
import unittest
from decimal import Decimal
from core.referencias_v8 import cruzar_referencias
from core.relaciones_v8 import leer_relaciones_v8, interpretar_relacion
from core.lector_cyp import FormatoCYPInvalido


def tabla(tipo, indicador=0, clave_distinta=False, desplazamiento=0, contenido=None):
    ancho, fijo = (21,19) if tipo=="C" else (36,50)
    cab = bytearray(512)
    cab[:8] = b"FC\x00\x00\x01\x00\x00\x00"
    struct.pack_into("<H",cab,8,512)
    struct.pack_into("<HHH",cab,20,*((1,13,19) if tipo=="C" else (3,28,50)))
    idx = bytearray(512)
    idx[:2] = b"\x00\x80" if tipo=="C" else b"\x00\x82"
    struct.pack_into("<HH",idx,4,0,1)
    clave = b"U01".ljust(13,b" ")
    if tipo=="R":
        clave += b"M01".ljust(13,b" ")+b"  "
    idx[16:16+len(clave)] = clave
    # Dirección lógica de página 128, posición 8, menos los dos bytes.
    direccion = 128*512+6+desplazamiento
    struct.pack_into("<HH",idx,16+ancho-8,direccion>>16,direccion&65535)
    d = bytearray(512)
    d[:2] = b"\x00D"
    struct.pack_into("<H",d,2,128)
    d[8:8+len(clave)] = clave
    if clave_distinta:
        d[8] = ord("X")
    pos = 8+(13 if tipo=="C" else 28)
    d[pos:pos+4] = b"\x00\x34\x12\x00"
    struct.pack_into("<H",d,8+fijo-2,indicador)
    v = bytearray(512)
    v[:2] = b"\x00V"
    struct.pack_into("<H",v,2,0x1234)
    struct.pack_into("<H",v,10,1)
    if contenido is None:
        contenido = b"\x0e"+struct.pack("<d",2.5)
    fragmento = b"\xff"*4+contenido
    v[12:12+len(fragmento)] = fragmento
    struct.pack_into("<HH",v,508,12+len(fragmento),12)
    return bytes(cab+idx+d+v)


class ReferenciasV8Test(unittest.TestCase):
    def test_direccion_y_clave(self):
        for tipo,k in (("C",b"U01"),("R",(b"U01",b"M01"))):
            for indicador in (0,1):
                r=cruzar_referencias(tabla(tipo,indicador),tipo)
                self.assertIn(k,r.registros)
                self.assertFalse(r.pendientes)

    def test_incoherencias(self):
        for d in (tabla("C",clave_distinta=True),tabla("C",desplazamiento=1),
                  tabla("C",indicador=2)):
            r=cruzar_referencias(d,"C")
            self.assertFalse(r.registros)
            self.assertIn(b"U01",r.pendientes)

    def test_paginas_repetidas(self):
        original = tabla("C")
        pagina = bytearray(original[1024:1536])
        pagina[8] = ord("X")
        r = cruzar_referencias(original+pagina,"C")
        self.assertIn(b"U01",r.registros)
        self.assertTrue(r.incidencias)
        pagina = bytearray(original[1024:1536])
        pagina[8+14] ^= 1
        r = cruzar_referencias(original+pagina,"C")
        self.assertFalse(r.registros)
        self.assertIn(b"U01",r.pendientes)

    def test_indicadores_distintos_mismo_contenido(self):
        original = tabla("C", indicador=1)
        copia = bytearray(original[1024:1536])
        struct.pack_into("<H", copia, 25, 2)
        r = cruzar_referencias(original+copia,"C")
        self.assertIn(b"U01",r.registros)
        self.assertTrue(r.incidencias)

    def test_ocurrencias_separadas(self):
        original = tabla("R")
        idx = bytearray(original[512:1024])
        d = bytearray(original[1024:1536])
        struct.pack_into("<H",idx,6,2)
        idx[52:88] = idx[16:52]
        idx[52+26:52+28] = b" 0"
        struct.pack_into("<HH",idx,52+28,1,56)
        d[58:108] = d[8:58]
        d[58+26:58+28] = b" 0"
        datos = original[:512]+idx+d+original[1536:]
        r = leer_relaciones_v8(datos, conservar_ocurrencias=True)
        self.assertEqual(len(r.relaciones),2)
        self.assertFalse(r.pendientes)
        self.assertEqual({x.ocurrencia for x in r.relaciones.values()},
                         {b"  ",b" 0"})

    def test_lectura_estricta_de_precio(self):
        from core.economia_v8 import leer_economia_v8
        contenido = b"\x05ud\x00\x06Resumen\x00\x09"+struct.pack("<d",12.5)+b"\x3a\x01"
        r = leer_economia_v8(tabla("C",contenido=contenido),exigir_indice=True)
        self.assertEqual(r.conceptos[b"U01"].precio,Decimal("12.5"))

    def test_recupera_precio_con_indicador_pendiente(self):
        from core.economia_v8 import leer_economia_v8
        contenido = b"\x05ud\x00\x06Resumen\x00\x09"+struct.pack("<d",12.5)+b"\x3a\x01"
        r = leer_economia_v8(tabla("C",indicador=2,contenido=contenido),exigir_indice=True)
        self.assertFalse(r.conceptos)
        self.assertIn(b"U01",r.pendientes)
        self.assertEqual(r.conceptos_en_revision[b"U01"].precio,Decimal("12.5"))

    def test_agrupacion_sin_precio_explicito(self):
        from core.economia_v8 import leer_economia_v8
        contenido = b"\x01\x10\x00\x02\x04\x06Capitulo\x00\x07EUR\x00\x08\x2e\x22\x3a\x01"
        r = leer_economia_v8(tabla("C",contenido=contenido),exigir_indice=True)
        self.assertFalse(r.conceptos)
        self.assertFalse(r.pendientes)
        c = r.conceptos_sin_precio[b"U01"]
        self.assertIsNone(c.precio)
        self.assertEqual((c.resumen,c.tipo,c.divisa),("Capitulo",4,"EUR"))

    def test_relacion_verificada(self):
        r=leer_relaciones_v8(tabla("R"))
        self.assertEqual(r.relaciones[b"U01",b"M01"].valor_explicito,Decimal("2.5"))
        self.assertEqual(r.relaciones[b"U01",b"M01"].clase,"rendimiento")
        self.assertFalse(r.pendientes)

    def test_jerarquia_y_porcentajes(self):
        r=interpretar_relacion((b"U01",b"M01"),b"\x01\x04\x00")
        self.assertEqual(r.clase,"jerarquia")
        self.assertIsNone(r.valor_explicito)
        r=interpretar_relacion((b"U01",b"%001"),b"\x0e"+struct.pack("<d",0.125))
        self.assertEqual(r.clase,"porcentaje_pendiente")
        self.assertEqual(r.valor_explicito,Decimal("0.125"))
        with self.assertRaises(FormatoCYPInvalido):
            interpretar_relacion((b"U01",b"M01"),b"")


if __name__ == "__main__":
    unittest.main()
