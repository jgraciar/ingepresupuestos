# SPDX-License-Identifier: GPL-3.0-or-later
import struct
import unittest
from datetime import date
from decimal import Decimal as D
from types import SimpleNamespace
from core.resumen_certificaciones_cyp_v6 import leer_resumen_certificaciones_v6
from core.lector_cyp import FormatoCYPInvalido


def registro(filas):
    b=b'\xff\xff\x06\x00\x01\x00\x00\x01'+bytes(24)+struct.pack('<I',len(filas))
    for iva,acum,f in filas:
        b+=b'\x03'+struct.pack('<3dI',iva,acum,1,f)+bytes(17)
    b+=bytes(18)+struct.pack('<H',3)+b'abc'+struct.pack('<I',1200930)
    return SimpleNamespace(clave=b'DG_DATCERTIF',principal=b,secundario=b'')


class ResumenV6Test(unittest.TestCase):
    def test_certificaciones(self):
        filas=leer_resumen_certificaciones_v6(registro([(20,2654.39,1201030),(20,18509.97,1201130),(20,26145.08,1201231)]))
        self.assertEqual([x.fecha for x in filas],[date(2020,10,30),date(2020,11,30),date(2020,12,31)])
        self.assertEqual([x.importe_periodo for x in filas],list(map(D,('2654.39','15855.58','7635.11'))))
        self.assertEqual(filas[-1].acumulado,D('26145.08'))
        self.assertEqual(leer_resumen_certificaciones_v6(registro([])),())

    def test_rechazos(self):
        for f in [(101,1,1201030),(20,1.321,1201030),(20,1,1200230),(20,float('nan'),1201030)]:
            with self.subTest(f=f),self.assertRaises(FormatoCYPInvalido):
                leer_resumen_certificaciones_v6(registro([f]))
        r=registro([(20,10,1201030)]);r.principal=r.principal[:-1]
        with self.assertRaises(FormatoCYPInvalido):leer_resumen_certificaciones_v6(r)


if __name__=='__main__':unittest.main()
