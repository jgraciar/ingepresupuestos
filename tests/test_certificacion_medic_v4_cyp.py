# SPDX-License-Identifier: GPL-3.0-or-later
import struct
import unittest
from decimal import Decimal as D
from types import SimpleNamespace
from core.lector_cyp import RegistroCYP, FormatoCYPInvalido
from core.certificacion_medic_v4_cyp import leer_medic_v4,auditar_medic_v4

def registro():
    clave=b"MEDIC_00000000"
    tabla=b"TBLME_00000001"
    datos=b"\xff\xff\x04\x00"+struct.pack("<I",5)
    for i,q in enumerate((20,25,0,10,25)):
        datos+=b"\1"+struct.pack("<dd",q,0)
        datos+=(b"\1"+struct.pack("<H",len(tabla))+tabla if i==4 else b"\0")
        datos+=bytes(2)
    datos+=struct.pack("<d",2.5)+b"\x01\x02"+bytes(4)
    datos+=b"\x01\0\x01\0\0\x02\0\x06\0\0"+bytes(4)
    return RegistroCYP(clave,memoryview(datos),memoryview(b""))

class MedicV4Test(unittest.TestCase):
    def test_acumulado_y_referencia(self):
        r=registro()
        m=leer_medic_v4(r)
        self.assertEqual(m.importe,D("62.50"))
        self.assertEqual(m.puestos[3].cantidad,D(10))
        self.assertEqual(m.puestos[4].tabla,b"TBLME_00000001")
        t=RegistroCYP(b"TBLME_00000001",memoryview(b"\xff\xff\x05\x00"),memoryview(b""))
        b=b"\xff\xff\x05\x00\x0c\x00\x00\x01"+bytes(24)+struct.pack("<I",1)
        b+=b"\x03"+struct.pack("<dd",18,62.5)+bytes(29)+bytes(20)
        s=RegistroCYP(b"DG_DATCERTIF",memoryview(b),memoryview(b""))
        base=SimpleNamespace(registros={x.clave:x for x in (r,t,s)},huecos_no_indexados=())
        resultado=auditar_medic_v4(base)
        self.assertEqual(resultado["diferencia_resumen"],D(0))
        self.assertFalse(resultado["importacion_autorizada"])
        del base.registros[t.clave]
        with self.assertRaises(FormatoCYPInvalido):
            auditar_medic_v4(base)

    def test_copia_con_versiones_mixtas(self):
        from core.certificacion_medic_cyp import auditar_medic
        from test_certificacion_medic_cyp import registro as registro_v3
        a=registro()
        b=registro_v3(4,clave=b"MEDIC_00000002")
        t=RegistroCYP(b"TBLME_00000001",memoryview(b"\xff\xff\x05\x00"),memoryview(b""))
        base=SimpleNamespace(registros={x.clave:x for x in (a,b,t)},huecos_no_indexados=())
        resultado=auditar_medic(base)
        self.assertEqual(resultado["versiones"],{3:1,4:1})
        self.assertEqual(resultado["acumulado"],D("87.50"))
        self.assertIsNone(resultado["diferencia_resumen"])
        self.assertFalse(resultado["importacion_autorizada"])
        base.registros[b.clave]=RegistroCYP(b.clave,memoryview(b"\xff\xff\x09\x00"),memoryview(b""))
        with self.assertRaises(FormatoCYPInvalido):
            auditar_medic(base)

    def test_rechaza_truncamiento(self):
        r=registro()
        with self.assertRaises(FormatoCYPInvalido):
            leer_medic_v4(RegistroCYP(r.clave,r.principal[:-1],r.secundario))

if __name__=="__main__":
    unittest.main()
