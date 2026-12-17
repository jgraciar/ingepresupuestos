# SPDX-License-Identifier: GPL-3.0-or-later
import struct
import unittest
from decimal import Decimal as D
from core.cantidades_obra_v8 import interpretar_cantidades_obra,conciliar_cantidades_obra
from core.lector_cyp import FormatoCYPInvalido


def campo(tag,numero):
    return bytes([tag])+struct.pack("<d",numero)


class CantidadesObraV8Test(unittest.TestCase):
    def test_presupuesto_y_acumulado_independientes(self):
        r=interpretar_cantidades_obra(b"\x01\x15\x02"+campo(14,15024.84)+campo(15,15333.7))
        self.assertEqual(r.indicador,0x215)
        self.assertEqual(r.presupuesto,D("15024.84"))
        self.assertEqual(r.acumulado,D("15333.7"))
        self.assertEqual(conciliar_cantidades_obra({(b"A",b"U"):r},{b"U":D("2.42")}),D("36360.11"))

    def test_identidad_literal_y_ausencias(self):
        r=interpretar_cantidades_obra(campo(15,-24))
        self.assertIsNone(r.presupuesto)
        s=interpretar_cantidades_obra(campo(14,2)+campo(15,3)+campo(16,7))
        relaciones={(b"A",b" U"):r,(b"A",b"U"):s}
        precios={b" U":D("52.69"),b"U":D("10")}
        self.assertEqual(conciliar_cantidades_obra(relaciones,precios),D("20.00"))
        self.assertEqual(conciliar_cantidades_obra(relaciones,precios,acumulado=True),D("-1234.56"))
        self.assertEqual(s.campos_adicionales[16],D(7))
        with self.assertRaises(FormatoCYPInvalido):
            conciliar_cantidades_obra(relaciones,{b"U":D(10)},acumulado=True)

    def test_rechaza_corrupcion(self):
        for datos in (b"\x0e",campo(14,1)*2,campo(15,float("nan")),b"\x13"):
            with self.assertRaises(FormatoCYPInvalido):
                interpretar_cantidades_obra(datos)


if __name__=="__main__":
    unittest.main()
