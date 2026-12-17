# SPDX-License-Identifier: GPL-3.0-or-later
import struct
import unittest
from decimal import Decimal as D
from core.lector_cyp import RegistroCYP,FormatoCYPInvalido
from core.certificacion_medic_cyp import leer_resumen_certificaciones
from core.proyecto_obra_cyp import _normalizar_binario

def resumen(v,importes):
    b=b"\xff\xff"+struct.pack("<H",v)+b"\x01\x00\x00\x01"
    b+=bytes(20 if v==4 else 24)+struct.pack("<I",len(importes))
    for iva,importe in importes:
        b+=bytes([1 if v==4 else 3])+struct.pack("<ddd",iva,importe,1)
        b+=bytes(7 if v==4 else 21)
    b+=bytes(20)
    return RegistroCYP(b"DG_DATCERTIF",memoryview(b),memoryview(b""))

class ResumenCertificacionTest(unittest.TestCase):
    def test_versiones_y_cambio_fiscal(self):
        for v in (4,5):
            self.assertEqual(leer_resumen_certificaciones(resumen(v,[])),())
            filas=leer_resumen_certificaciones(resumen(v,[(16,100),(18,150)]))
            self.assertEqual([(x["ordinal"],x["acumulado"],x["impuesto_pct"]) for x in filas],
                [(1,D(100),D(16)),(2,D(150),D(18))])

    def test_rechaza_corrupcion(self):
        for v in (4,5):
            r=resumen(v,[(18,100)])
            for mal in (resumen(v,[(101,100)]),RegistroCYP(r.clave,r.principal[:-1],r.secundario)):
                with self.assertRaises(FormatoCYPInvalido):
                    leer_resumen_certificaciones(mal)

    def test_tolerancia_binaria_no_redondea_cantidades_reales(self):
        self.assertEqual(_normalizar_binario(D("0.013999999999999999"),4),D("0.014"))
        self.assertEqual(_normalizar_binario(D("79.456"),2),D("79.456"))
        self.assertEqual(_normalizar_binario(D("0.014001"),4),D("0.014001"))

if __name__=="__main__":
    unittest.main()
