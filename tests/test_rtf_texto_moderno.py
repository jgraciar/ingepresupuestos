# SPDX-License-Identifier: GPL-3.0-or-later
import unittest
from core.lector_cyp import FormatoCYPInvalido
from core.rtf_texto_moderno import extraer_texto_rtf


class RtfTextoModernoTest(unittest.TestCase):
    def test_unicode_y_ansi(self):
        datos = br"{\rtf1\ansi\ansicpg1252\uc1 Caf\'e9 y medici\u243?n\par}"
        self.assertEqual(extraer_texto_rtf(datos), "Café y medición\n")
        self.assertEqual(extraer_texto_rtf(br"{\rtf1\uc1\u-10179?\u-8704?}"), "😀")

    def test_destinos_y_separaciones(self):
        datos = br"{\rtf1{\fonttbl{\f0 Arial;}}{\header Ocultar}{\*\generator Interno}A\tab B\par C\{D\}}"
        self.assertEqual(extraer_texto_rtf(datos), "A\tB\nC{D}")
        self.assertEqual(extraer_texto_rtf(br"{\rtf1 A}" + b"\r\n\0"), "A")

    def test_tabla_y_comillas(self):
        datos=br"{\rtf1\ldblquote T\rdblquote\par\trowd\cellx1000\cellx2000\pard\intbl A\cell B\cell\row\pard C}"
        self.assertEqual(extraer_texto_rtf(datos),"“T”\nA\tB\t\nC")
        self.assertEqual(extraer_texto_rtf(br"{\rtf1\lquote A\rquote}"),"‘A’")

    def test_rechaza_variantes_no_interpretadas(self):
        for datos in (br"{\rtf1 A", br"{\rtf1\ansicpg1251 A}",
                      br"{\rtf1\object A}", br"{\rtf1{\*\objdata\bin1 X}}",
                      br"{\rtf1\u243}", br"{\rtf1\'zz}", br"{\rtf1 A}X",
                      br"{\rtf1 A}"+b"\0\0"):
            with self.subTest(datos=datos), self.assertRaises(FormatoCYPInvalido):
                extraer_texto_rtf(datos)

if __name__=="__main__":
    unittest.main()
