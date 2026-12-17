# SPDX-License-Identifier: GPL-3.0-or-later
import struct
import unittest
from decimal import Decimal as D
from types import SimpleNamespace
from core.lector_cyp import RegistroCYP, FormatoCYPInvalido
from core.economia_historica_cyp import leer_concepto_historico,catalogar_historico


def campo(b):
    return struct.pack("<H",len(b))+b


def registro(variante,tipo,relaciones=(),codigo=b"U01"):
    r=struct.pack("<II",variante,0)+campo(b"ud")+bytes((0,tipo,0))
    r+=campo(b"Partida")+campo(b"Descripcion extensa")+bytes(8)+struct.pack("<d",12.5)
    if relaciones:
        r+=bytes(19 if variante==10 else 15)+struct.pack("<I",len(relaciones))
        for k,v,f in relaciones:
            r+=campo(k)+bytes(3)+struct.pack("<dd",v,f)+bytes(8)
        r+=bytes(4)
    else:
        r+=bytes(23)
    return RegistroCYP(b"IC"+codigo,memoryview(r),memoryview(b""))


class HistoricoCYPTest(unittest.TestCase):
    def test_variantes_con_precio_y_relaciones(self):
        for v in (7,10):
            c=leer_concepto_historico(registro(v,2,((b"M01",2,1),(b"%01",3,5.25))))
            self.assertEqual(c.precio,D("12.5"))
            self.assertEqual(c.descripcion,b"Descripcion extensa")
            self.assertEqual(c.relaciones[0].valor,D(2))
            self.assertEqual(c.relaciones[1].factor,D("5.25"))
            self.assertEqual(c.relaciones[1].clave,b"IC%01")

    def test_agrupacion_y_recurso(self):
        a=registro(7,3,((b"U01",0,1),),b"CAP")
        b=registro(7,48,codigo=b"M01")
        c=registro(10,64,codigo=b"%01")
        validos,pendientes=catalogar_historico(SimpleNamespace(registros={r.clave:r for r in (a,b,c)}))
        self.assertEqual(len(validos),3)
        self.assertFalse(pendientes)
        self.assertEqual(validos[a.clave].relaciones[0].clave,b"ICU01")

    def test_conciliacion_base_porcentual(self):
        from dataclasses import replace
        from core.economia_historica_cyp import conciliar_historico
        a=leer_concepto_historico(registro(7,48,codigo=b"M01"))
        p=leer_concepto_historico(registro(7,64,codigo=b"%01"))
        p=replace(p,unidad=b"%",precio=D(3))
        b=leer_concepto_historico(registro(10,2,((b"M01",2,1),(b"%01",0.03,25))))
        b=replace(b,precio=D("25.75"))
        conceptos={x.clave:x for x in (a,p,b)}
        fila=conciliar_historico(conceptos)[0]
        self.assertEqual(fila.estado,"conciliado por parciales")
        self.assertEqual(fila.calculado,D("25.75"))
        conceptos[b.clave]=replace(b,precio=D("25.76"))
        self.assertEqual(conciliar_historico(conceptos)[0].diferencia,D("-0.01"))
        del conceptos[p.clave]
        self.assertEqual(conciliar_historico(conceptos)[0].estado,"referencia ausente")

    def test_base_porcentual_error_binario_no_es_cambio_de_precio(self):
        from dataclasses import replace
        from core.economia_historica_cyp import conciliar_historico
        a=replace(leer_concepto_historico(registro(7,48,codigo=b"M01")),precio=D("21.10"))
        p=replace(leer_concepto_historico(registro(7,64,codigo=b"%01")),unidad=b"%")
        b=replace(leer_concepto_historico(registro(10,2,
                  ((b"M01",1,1),(b"%01",0.05,21.099999999999998)))),
                  precio=D("22.16"))
        cs={x.clave:x for x in (a,p,b)}
        self.assertEqual(conciliar_historico(cs)[0].estado,"conciliado por parciales")
        rr=replace(b.relaciones[1],factor=D("21.101"))
        cs[b.clave]=replace(b,relaciones=(b.relaciones[0],rr))
        self.assertEqual(conciliar_historico(cs)[0].estado,
                         "base porcentual de precisión no contrastada")

    def test_rechaza_corrupcion(self):
        a=registro(10,2,((b"M01",1,1),))
        for p in (a.principal[:-1],bytes(a.principal[:-1])+b"x"):
            with self.assertRaises(FormatoCYPInvalido):
                leer_concepto_historico(RegistroCYP(a.clave,memoryview(p),a.secundario))


if __name__=="__main__":
    unittest.main()
