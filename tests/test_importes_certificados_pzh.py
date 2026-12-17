# SPDX-License-Identifier: GPL-3.0-or-later
import struct
import unittest
from decimal import Decimal as D
from core.mediciones_pzh import MedicionPZH
from core.importes_certificados_pzh import leer_precios_pzh,resumir_certificaciones
from core.lector_cyp import FormatoCYPInvalido


class ImportesCertificadosTest(unittest.TestCase):
    def test_precio_tres_decimales_y_codigo_extendidos(self):
        cab=bytearray(600)
        struct.pack_into("<I",cab,16,2)
        k=b"U TEST".ljust(13,b" ")
        reg=k+b"\x02\x05\x06Prueba\x00\x09"+struct.pack("<d",9.918)+b"\x3a\x01"
        rec=struct.pack("<II",len(reg),0)+reg
        fin=len(cab)+len(rec)
        struct.pack_into("<IIII",cab,34,1,len(cab),fin,0)
        struct.pack_into("<I",cab,126,fin+17)
        datos=bytes(cab)+rec+k+struct.pack("<I",len(cab))
        self.assertEqual(leer_precios_pzh(datos)[b"U TEST"],D("9.918"))
        with self.assertRaises(FormatoCYPInvalido):
            leer_precios_pzh(datos[:-1]+b"\xff")

    def test_redondeo_de_parciales_configurable(self):
        lineas=[MedicionPZH(b"A",b"U",i,b"",D("1.005"),None,None,None)
                for i in range(2)]
        precios={b"U":D("4")}
        self.assertEqual(resumir_certificaciones(lineas,precios)[0][1],D("8.04"))
        self.assertEqual(resumir_certificaciones(lineas,precios,decimales_parcial=2)[0][1],D("8.08"))

    def test_acumulado_por_partida_con_deducciones(self):
        def m(p,i,q,f,aux=None):
            return MedicionPZH(p,b"U",i,b"",D(q),None,None,None,f,
                               valor_auxiliar=aux)
        r=resumir_certificaciones([m(b"A",0,"1",1),m(b"A",1,"1",1),
                                   m(b"B",2,"1",1),m(b"A",3,"-1",2,D(99))],
                                   {b"U":D("9.918")})
        self.assertEqual(r,((1,D("29.76"),D("0"),D("29.76")),
                            (2,D("19.84"),D("29.76"),D("-9.92"))))
        with self.assertRaises(FormatoCYPInvalido):
            resumir_certificaciones([m(b"A",0,"1",1)],{})


if __name__=="__main__":
    unittest.main()
