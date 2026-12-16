# SPDX-License-Identifier: GPL-3.0-or-later
import struct
import unittest
from decimal import Decimal as D
from core.lector_cyp import RegistroCYP, FormatoCYPInvalido
from core.tablas_medicion_cyp import leer_tabla_medicion

def txt(b):
    return struct.pack("<H",len(b))+b

def linea(mask,valores,comentario=b"",formula=b"",v=5):
    m=len(valores)
    b=b"\0"+struct.pack("<BH",m,mask)+struct.pack("<"+"d"*m,*valores)+b"\xff"*(m*4)+txt(comentario)
    if v==5:
        b+=txt(formula)+b"\0\0\xff"
    return b

def tabla(lineas,v=5,grupos=1):
    b=b"\xff\xff"+struct.pack("<H",v)+struct.pack("<IHI",grupos,0,len(lineas))+b"".join(lineas)
    return RegistroCYP(b"TBLME_00000000" if v==5 else b"TBLMED       0",memoryview(b),memoryview(b""))

class TablaMedicionTest(unittest.TestCase):
    def test_dimensiones_y_redondeo(self):
        for v in (2,5):
            r=tabla([linea(10,[2.5,0.402],b"Tramo",v=v),
                     linea(1,[-0.001],v=v)],v)
            t=leer_tabla_medicion(r)
            self.assertEqual(t.lineas[0].dimensiones,(None,D("2.5"),None,D("0.402")))
            self.assertEqual(t.lineas[0].comentario,b"Tramo")
            self.assertEqual(t.total(2),D("1.01"))
            self.assertEqual(t.total(3),D("1.004"))

    def test_grupos_y_formula(self):
        cabeza=b"\1\0\0\1"+txt(b"columnas")+b"\0\0\0\0\xff"
        cierre=b"\2"+bytes(9)+b"\xff"
        t=leer_tabla_medicion(tabla([cabeza,linea(1,[2]),cierre,
            cabeza,linea(10,[8.4,2],formula=b"ALT"),cierre],grupos=2))
        self.assertEqual([x.clase for x in t.lineas],[1,0,2,1,0,2])
        self.assertEqual(t.lineas[4].formula,b"ALT")
        with self.assertRaises(FormatoCYPInvalido):
            t.total(2)

    def test_truncamiento_mascara_y_grupos(self):
        r=tabla([linea(1,[1])])
        for rr in (RegistroCYP(r.clave,r.principal[:-1],r.secundario),
                   tabla([linea(3,[1])]),tabla([linea(1,[1])],grupos=2)):
            with self.assertRaises(FormatoCYPInvalido):
                leer_tabla_medicion(rr)

if __name__=="__main__":
    unittest.main()
