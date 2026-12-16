# SPDX-License-Identifier: GPL-3.0-or-later
import struct
import unittest
from decimal import Decimal as D
from types import SimpleNamespace
from core.lector_cyp import RegistroCYP, FormatoCYPInvalido
from core.conceptos_obra_cyp import leer_concepto_obra,reconstruir_obra

def txt(b):
    return struct.pack("<H",len(b))+b

def concepto(v,k,t,relaciones=()):
    b=struct.pack("<II",v,0)+txt(b"ud")+bytes((0,t,0))+txt(b"Resumen")+txt(b"Descripcion")
    b+=bytes(8)+struct.pack("<d",12.5)+bytes(13)+txt(b"")+bytes(4)+struct.pack("<I",len(relaciones))
    for h,m,q in relaciones:
        b+=txt(h)+bytes(2)+(b"\1"+txt(m) if m else b"\0")+struct.pack("<dd",q,1)
        b+=bytes((8 if v==12 else 10) if t==2 else (20 if v==12 else 22))
    b+=bytes(15 if v==12 else 17)
    return RegistroCYP(b"IC"+k,memoryview(b),memoryview(b""))

class ConceptosObraTest(unittest.TestCase):
    def test_asociacion_en_ambas_variantes(self):
        for v in (12,13):
            m=b"MEDCER00000001" if v==12 else b"MEDIC_00000001"
            a=concepto(v,b"\1",7,[(b"CAP",None,1)])
            c=concepto(v,b"CAP",3,[(b"U",m,2.5)])
            u=concepto(v,b"U",2,[(b"MAT",None,3)])
            mat=concepto(v,b"MAT",48)
            ref=RegistroCYP(m,memoryview(b""),memoryview(b""))
            base=SimpleNamespace(registros={r.clave:r for r in (a,c,u,mat,ref)})
            modelo=reconstruir_obra(base)
            self.assertEqual(modelo["raiz"],b"IC\1")
            self.assertEqual(modelo["referencias_medicion"][m],(b"ICCAP",b"ICU",0))
            self.assertEqual(modelo["conceptos"][b"ICU"].relaciones[0].cantidad,D(3))
            self.assertFalse(modelo["importacion_autorizada"])
            del base.registros[m]
            with self.assertRaises(FormatoCYPInvalido):
                reconstruir_obra(base)

    def test_truncamiento(self):
        r=concepto(13,b"U",0)
        with self.assertRaises(FormatoCYPInvalido):
            leer_concepto_obra(RegistroCYP(r.clave,r.principal[:-1],r.secundario))

if __name__=="__main__":
    unittest.main()
