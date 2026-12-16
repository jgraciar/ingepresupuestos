# SPDX-License-Identifier: GPL-3.0-or-later
import struct
import unittest
from decimal import Decimal
from core.mediciones_v8 import leer_tabla_mu
from core.lector_cyp import FormatoCYPInvalido
from test_integracion_v8 import construir_tabla,pagina,p16,direccion,referencia,variable

FIN=b"\xff"*4


def muestra(tabla,corrupta=False):
    a=pagina(b"\0\x80",1)
    b=pagina(b"\0\x81",2)
    d=pagina(b"\0D",3)
    p16(a,6,1)
    p16(b,6,1)
    par=b"A".ljust(13,b" ")+b"U".ljust(15,b" ")
    clave=(b"\x02"+par if tabla=="M" else par)+b"\x01"
    ref=direccion(3,8)
    if tabla=="M":
        ka,kb=clave[:-1],clave
        bruto=b"\x02\x01\x04Medicion\0\x0c"+struct.pack("<d",-2)
        r=clave+referencia(4,0)+FIN*4+b"\x02\x00"
        esquema=(2,30,52)
    else:
        ka,kb=clave,clave[:-1]
        bruto=b"\x01\x02\x00\x03"+struct.pack("<d",-2)+b"\x08"+struct.pack("<d",-2)
        r=clave+referencia(4,0)+FIN*2+b"\x02\x00"
        esquema=(2,29,43)
    d[8:8+len(r)]=r
    for p,k,directa in ((a,ka,tabla=="U"),(b,kb,False)):
        e=k+ref+(b"" if directa else ref)+FIN
        p[16:16+len(e)]=e
    if corrupta:
        b[16]=0xff
    return construir_tabla(esquema,(a,b,d,variable(4,[bruto])))


class MedicionesV8Test(unittest.TestCase):
    def test_tablas_m_u(self):
        m,=leer_tabla_mu(muestra("M"),"M")
        u,=leer_tabla_mu(muestra("U"),"U")
        self.assertEqual((m.padre,m.hijo,m.clase,m.fase),(b"A",b"U",2,1))
        self.assertEqual(m.campos[4],b"Medicion")
        self.assertEqual(m.campos[12],Decimal(-2))
        self.assertEqual(u.campos[3],Decimal(-2))
        self.assertEqual(u.campos[8],Decimal(-2))

    def test_rechaza_indice_corrupto(self):
        for t in ("M","U"):
            with self.assertRaises(FormatoCYPInvalido):
                leer_tabla_mu(muestra(t,True),t)

    def test_auditoria_parciales_no_reemplaza_cantidad_declarada(self):
        from dataclasses import replace
        from core.mediciones_v8 import auditar_parciales_mu
        m,=leer_tabla_mu(muestra("M"),"M")
        u,=leer_tabla_mu(muestra("U"),"U")
        lineas=[replace(m,campos={13:Decimal(150)}),
                replace(m,campos={12:Decimal("1.005")}),
                replace(m,campos={12:Decimal("1.005")})]
        cantidad=replace(u,campos={3:Decimal("2.02")})
        r=auditar_parciales_mu(lineas,[cantidad])
        self.assertEqual((r["comparables"],r["coincidentes"]),(1,1))
        cantidad=replace(u,campos={3:Decimal("2.01")})
        r=auditar_parciales_mu(lineas,[cantidad])
        self.assertEqual(r["diferencias"][0][1:],(Decimal("2.02"),Decimal("2.01")))
        self.assertFalse(r["importacion_autorizada"])

    def test_slot_liberado(self):
        datos=bytearray(muestra("M"))
        # El último desplazamiento pasa al slot siguiente, dejando un
        # marcador FFFF entre el registro referenciado y su límite.
        inicio=6*512
        fin=struct.unpack_from("<H",datos,inicio+508)[0]
        struct.pack_into("<H",datos,inicio+10,2)
        struct.pack_into("<H",datos,inicio+508,65535)
        struct.pack_into("<H",datos,inicio+506,fin)
        m,=leer_tabla_mu(bytes(datos),"M")
        self.assertEqual(m.campos[12],Decimal(-2))


if __name__=="__main__":
    unittest.main()
