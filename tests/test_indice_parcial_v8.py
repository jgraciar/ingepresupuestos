# SPDX-License-Identifier: GPL-3.0-or-later
import struct
import unittest
from core.lector_cyp import FormatoCYPInvalido
from core.indice_parcial_v8 import leer_indice_parcial


def tabla(tipo, registros, control=0):
    cab = bytearray(512)
    cab[:8] = b"FC\x00\x00\x01\x00\x00\x00"
    struct.pack_into("<H", cab, 8, 512)
    struct.pack_into("<HHH", cab, 20, *((1,13,19) if tipo=="C" else (3,28,50)))
    pagina = bytearray(512)
    pagina[:2] = b"\x00\x80" if tipo=="C" else b"\x00\x82"
    struct.pack_into("<HH", pagina, 4, control, len(registros))
    for j, r in enumerate(registros):
        if tipo == "C":
            p = 16+j*21
            pagina[p:p+13] = r.ljust(13, b" ")
        else:
            p = 16+j*36
            pagina[p:p+13] = r[0].ljust(13, b" ")
            pagina[p+13:p+26] = r[1].ljust(13, b" ")
            pagina[p+26:p+28] = b" 0"
    return bytes(cab+pagina)


class IndiceParcialTest(unittest.TestCase):
    def test_conceptos_y_duplicados(self):
        r = leer_indice_parcial(tabla("C", [b"A01", b"A02", b"A01"]), "C")
        self.assertEqual(r.claves, (b"A01", b"A02"))
        self.assertEqual((r.paginas_leidas, r.paginas_pendientes, r.duplicados), (1,0,1))

    def test_relaciones(self):
        r = leer_indice_parcial(tabla("R", [(b"U01", b"M01"), (b"U01", b"M02")]), "R")
        self.assertEqual(r.claves, ((b"U01", b"M01"), (b"U01", b"M02")))

    def test_no_interpretar_variantes(self):
        r = leer_indice_parcial(tabla("C", [b"A01"], control=1), "C")
        self.assertEqual(r.claves, ())
        self.assertEqual(r.paginas_pendientes, 1)

    def test_rechazo_cabecera_y_claves(self):
        for datos, tipo in [(tabla("C", [b"A01"]), "R"),
                            (tabla("C", [b"\x00"]), "C"),
                            (tabla("C", []), "C")]:
            with self.subTest(tipo=tipo), self.assertRaises(FormatoCYPInvalido):
                leer_indice_parcial(datos, tipo)


class ContrasteClavesTest(unittest.TestCase):
    def test_fuentes_independientes_e_indicadores(self):
        from core.indice_parcial_v8 import contrastar_claves_conceptos
        pagina = bytearray(512)
        pagina[:2] = b"\x00D"
        struct.pack_into("<HH", pagina, 4, 0x8004, 1)
        for j, (clave, indicador) in enumerate([(b"A01", 1), (b"A03", 1),
                                                (b"A03", 1), (b"A04", 0)]):
            p = 8 + j*19
            pagina[p:p+13] = clave.ljust(13, b" ")
            struct.pack_into("<H", pagina, p+17, indicador)
        r = contrastar_claves_conceptos(tabla("C", [b"A01", b"A02"]) + pagina)
        self.assertEqual(r.comunes, (b"A01",))
        self.assertEqual(r.solo_indice, (b"A02",))
        self.assertEqual(r.solo_datos, (b"A03",))
        self.assertEqual(r.duplicados_datos, 1)
        self.assertEqual(r.indicadores_pendientes, ((0, 1),))
        self.assertEqual(r.paginas_datos, 1)

    def test_variante_pendiente(self):
        from core.indice_parcial_v8 import contrastar_claves_conceptos
        pagina = bytearray(512)
        pagina[:2] = b"\x00D"
        struct.pack_into("<HH", pagina, 4, 0x801b, 1)
        r = contrastar_claves_conceptos(tabla("C", [b"A01"]) + pagina)
        self.assertEqual(r.paginas_datos_pendientes, 1)
        self.assertEqual(r.solo_indice, (b"A01",))


if __name__ == "__main__":
    unittest.main()
