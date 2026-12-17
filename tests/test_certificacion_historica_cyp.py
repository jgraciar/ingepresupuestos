# SPDX-License-Identifier: GPL-3.0-or-later
import struct
import unittest
from decimal import Decimal as D
from types import SimpleNamespace
from core.lector_cyp import RegistroCYP, FormatoCYPInvalido
from core.certificacion_historica_cyp import leer_medcer,auditar_certificacion


def puesto(q,tabla=None):
    r=b"\0"+struct.pack("<dd",q,0)
    return r+(b"\1"+struct.pack("<H",len(tabla))+tabla if tabla else b"\0")


def registro(clave=b"MEDCER00000001",q=-24,precio=52.69,tabla=b"TBLMED00000001"):
    b=b"\xff\xff\x02\x00"+struct.pack("<I",4)
    b+=puesto(0)+puesto(25)+puesto(0)+puesto(q,tabla)
    b+=struct.pack("<d",precio)+b"\x01\x01"+bytes(6)+b"\x01\x00"
    return RegistroCYP(clave,memoryview(b),memoryview(b""))


class CertificacionHistoricaTest(unittest.TestCase):
    def test_deduccion_y_precio_certificado(self):
        r=registro()
        m=leer_medcer(r)
        self.assertEqual(m.cantidad_certificada,D(-24))
        self.assertEqual(m.precio_certificado,D("52.69"))
        self.assertEqual(m.importe,D("-1264.56"))
        self.assertEqual(m.cantidades[1].cantidad,D(25))
        self.assertEqual(m.cantidades[3].tabla,b"TBLMED00000001")

    def test_no_confunde_presupuesto_y_certificacion(self):
        b=b"\xff\xff\x02\x00"+struct.pack("<I",2)+puesto(0)+puesto(100)+bytes(9)
        r=RegistroCYP(b"MEDCER00000002",memoryview(b),memoryview(b""))
        self.assertIsNone(leer_medcer(r).importe)

    def test_total_y_referencia_ausente(self):
        a,b=registro(),registro(b"MEDCER00000002",37.44,2.96)
        t=RegistroCYP(b"TBLMED00000001",memoryview(b""),memoryview(b""))
        base=SimpleNamespace(registros={r.clave:r for r in (a,b,t)})
        res=auditar_certificacion(base)
        self.assertEqual(res["importe_certificado"],D("-1153.74"))
        self.assertEqual(res["partidas_certificadas"],2)
        self.assertEqual(res["deducciones"],1)
        del base.registros[t.clave]
        with self.assertRaises(FormatoCYPInvalido):
            auditar_certificacion(base)

    def test_rechaza_truncamiento_e_indicadores_no_contrastados(self):
        r=registro()
        for b in (bytes(r.principal[:-1]),bytes(r.principal[:-1])+b"x"):
            with self.assertRaises(FormatoCYPInvalido):
                leer_medcer(RegistroCYP(r.clave,memoryview(b),r.secundario))


if __name__=="__main__":
    unittest.main()
