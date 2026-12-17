# SPDX-License-Identifier: GPL-3.0-or-later
import struct
import unittest
from types import SimpleNamespace
from core.lector_cyp import RegistroCYP, FormatoCYPInvalido
from core.conversion_historica_cyp import convertir_historico


def campo(b):
    return struct.pack("<H",len(b))+b


def registro(codigo,tipo,precio,relaciones=(),unidad=b"ud",resumen=b"Concepto"):
    r=struct.pack("<II",10,0)+campo(unidad)+bytes((0,tipo,0))
    r+=campo(resumen)+campo(b"Texto completo")+bytes(8)+struct.pack("<d",precio)
    if relaciones:
        r+=bytes(19)+struct.pack("<I",len(relaciones))
        for k,v,f in relaciones:
            r+=campo(k)+bytes(3)+struct.pack("<dd",v,f)+bytes(8)
        r+=bytes(4)
    else:
        r+=bytes(23)
    return RegistroCYP(b"IC"+codigo,memoryview(r),memoryview(b""))


def base(precio=20.6, *, cantidad=0):
    rs=[registro(b"\x01",7,0,((b"A",0,1),),unidad=b""),
        registro(b"A",3,0,((b"U",cantidad,1),(b"M",0,1),(b"%01",0,0)),unidad=b""),
        registro(b"U",2,precio,((b"M",1,1),(b"M",1,1),(b"%01",0.03,20))),
        registro(b"M",48,10),registro(b"%01",64,0,unidad=b"%")]
    return SimpleNamespace(registros={r.clave:r for r in rs})


class ConversionHistoricaTest(unittest.TestCase):
    def test_jerarquia_y_relectura(self):
        r=convertir_historico(base(),divisa="EUR",codigo_raiz="CAT")
        self.assertEqual((r.conceptos,r.relaciones,r.raiz),(5,7,"CAT"))
        self.assertIn(b"~C|CAT##",r.contenido)
        self.assertIn(b"~D|U|M\\1\\1.0\\M\\1\\1.0\\%01\\1\\0.03\\|",r.contenido)
        self.assertEqual(r.bases_porcentuales,(("U",2,"%01","0.03","20.0"),))
        self.assertFalse(r.diferencias)
        self.assertFalse(r.importacion_autorizada)

    def test_discrepancia_preserva_precio_declarado(self):
        r=convertir_historico(base(20.61),divisa="EUR")
        self.assertEqual(r.diferencias["U"],("20.61","20.6","-0.01"))
        self.assertIn(b"|20.61||0|",r.contenido)

    def test_no_inventa_mediciones(self):
        with self.assertRaises(FormatoCYPInvalido):
            convertir_historico(base(cantidad=2),divisa="EUR")
        with self.assertRaises(FormatoCYPInvalido):
            convertir_historico(base(),divisa="EUR",codigo_raiz="A")


if __name__=="__main__":
    unittest.main()
