# SPDX-License-Identifier: GPL-3.0-or-later
import struct
import unittest
from types import SimpleNamespace as N
from unittest.mock import patch
from core.lector_cyp import FormatoCYPInvalido
from core.textos_modernos import _leer_anexo, leer_textos_modernos

# Texto de ensayo propio codificado mediante literales Huffman adaptativos.
RTF = b"{\\rtf1 Texto de prueba}"
BLOQUE = struct.pack("<I", len(RTF)) + bytes.fromhex(
    "07f47f803e5bdd6783e20985fbbff85edbfe6180daf77b4240")


class TextosModernosTest(unittest.TestCase):
    def test_descompresion_exacta(self):
        self.assertEqual(_leer_anexo(BLOQUE), RTF)

    def test_anexos_y_conceptos_sin_texto(self):
        for familia in (10,12):
            i = N(familia=familia, conceptos=[
                N(codigo=b"U",fin_registro=0,fin_anexo=len(BLOQUE)),
                N(codigo=b"V",fin_registro=len(BLOQUE),fin_anexo=len(BLOQUE))])
            with patch("core.textos_modernos.leer_indice_conceptos", return_value=i):
                r = leer_textos_modernos(BLOQUE)
            self.assertEqual(dict(r), {b"U": RTF})
            with self.assertRaises(TypeError):
                r[b"V"] = b""

    def test_corrupcion_y_anexo_no_rtf(self):
        for b in (BLOQUE[:-1], BLOQUE+b"\0", b"\1", bytes(4),
                  struct.pack("<I",1)+bytes.fromhex("e780"),
                  struct.pack("<I",4194305)+b"\0"):
            with self.subTest(b=b), self.assertRaises(FormatoCYPInvalido):
                _leer_anexo(b)

    def test_limite_acumulado(self):
        i = N(conceptos=[N(codigo=b"U",fin_registro=0,fin_anexo=len(BLOQUE))])
        with patch("core.textos_modernos.leer_indice_conceptos", return_value=i), \
             patch("core.textos_modernos._MAX_TOTAL",len(RTF)-1):
            with self.assertRaises(FormatoCYPInvalido):
                leer_textos_modernos(BLOQUE)


if __name__ == "__main__":
    unittest.main()
