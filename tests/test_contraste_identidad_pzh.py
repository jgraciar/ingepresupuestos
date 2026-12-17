# SPDX-License-Identifier: GPL-3.0-or-later
import struct
import unittest
from core.contraste_identidad_pzh import contrastar_identidades_pzh
from core.lector_cyp import FormatoCYPInvalido


def muestra(*resumenes):
    cab = bytearray(600)
    k = b"1234567890123"
    filas, indices = [], []
    pos = 600
    for i, resumen in enumerate(resumenes):
        payload = k+b"\x05ud\x00\x06"+resumen+b"\x00"
        fila = struct.pack("<2I",len(payload),i)+payload
        filas.append(fila)
        indices.append(k+struct.pack("<I",pos))
        pos += len(fila)
    struct.pack_into("<4I",cab,34,len(filas),600,pos,0)
    struct.pack_into("<I",cab,126,pos+17*len(filas))
    return bytes(cab)+b"".join(filas+indices)


class ContrasteIdentidadTest(unittest.TestCase):
    def test_exactitud_y_no_autorizacion(self):
        p = muestra(b"Uno",b"Dos")
        bc = b"~V|origen|\n~C|12345678901231|ud|Uno|3|\n~C|12345678901232|ud|Dos|4|\n"
        r = contrastar_identidades_pzh(p,bc)
        self.assertEqual([x.codigo_contrastado for x in r.identidades],
                         [b"12345678901231",b"12345678901232"])
        self.assertFalse(r.importacion_autorizada)
        self.assertEqual(len(r.sha256_pzh),64)

    def test_rechaza_asignacion_ambigua_y_unidad_distinta(self):
        p = muestra(b"Uno",b"Uno",b"Dos")
        bc = b"~V|origen|\n~C|12345678901231|ud|Uno|3|\n~C|12345678901232|m|Dos|4|\n"
        r = contrastar_identidades_pzh(p,bc)
        self.assertTrue(all(x.codigo_contrastado is None for x in r.identidades))
        self.assertEqual(r.identidades[-1].candidatos,())

    def test_rechaza_codigo_bc3_repetido(self):
        p = muestra(b"Uno",b"Dos")
        bc = b"~V|origen|\n~C|12345678901231|ud|Uno|3|\n~C|12345678901231|ud|Dos|4|\n"
        self.assertTrue(all(x.codigo_contrastado is None for x in
                            contrastar_identidades_pzh(p,bc).identidades))
        with self.assertRaises(FormatoCYPInvalido):
            contrastar_identidades_pzh(p,b"no BC3")


if __name__=="__main__":
    unittest.main()
