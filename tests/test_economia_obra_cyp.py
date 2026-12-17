# SPDX-License-Identifier: GPL-3.0-or-later
import struct
import unittest
from decimal import Decimal as D
from types import SimpleNamespace
from core.lector_cyp import RegistroCYP, FormatoCYPInvalido
from core.economia_obra_cyp import leer_condiciones_obra,conciliar_obra
from test_conceptos_obra_cyp import concepto

def configuracion(v=19,ci=2):
    b=bytearray(72)
    struct.pack_into("<I",b,0,v)
    if v==15:
        off,dm=33,20
        prefijo=(4,7,10,13,16,22,25,28,31,32)
    else:
        off,dm=34,21
        prefijo=(4,5,8,11,14,17,23,26,29,32,33)
    for i in prefijo:
        b[i]=1
    b[dm]=3
    struct.pack_into("<dddd",b,off,ci,13,6,18)
    return RegistroCYP(b"DG_DATOSBDARQ",memoryview(b),memoryview(b""))

def base(v=19,ci=2):
    v_ic=12 if v==15 else 13
    a=concepto(v_ic,b"\1",7,[(b"CAP",None,1)])
    c=concepto(v_ic,b"CAP",3,[(b"U",None,2.5)])
    u=concepto(v_ic,b"U",0)
    conf=configuracion(v,ci)
    return SimpleNamespace(registros={r.clave:r for r in (a,c,u,conf)})

class EconomiaObraTest(unittest.TestCase):
    def test_configuraciones(self):
        for v in (15,19):
            c=leer_condiciones_obra(base(v))
            self.assertEqual((c.version,c.indirectos,c.gastos_generales,c.beneficio_industrial,c.impuesto,c.decimales_medicion),
                             (v,D(2),D(13),D(6),D(18),3))

    def test_indirectos_sobre_unitario_y_conciliacion(self):
        r=conciliar_obra(base())
        p,=r["partidas"]
        self.assertEqual(p["precio_directo"],D("12.5"))
        self.assertEqual(p["precio_venta"],D("12.75"))
        self.assertEqual(p["importe"],D("31.88"))
        self.assertEqual(r["calculado"],D("31.88"))
        self.assertEqual(r["diferencia"],D("19.38"))
        self.assertFalse(r["importacion_autorizada"])

    def test_redondea_cantidad_antes_del_importe_sin_perder_original(self):
        b=base(v=15,ci=0)
        conf=configuracion(15,0)
        bruto=bytearray(conf.principal)
        bruto[20]=2
        b.registros[conf.clave]=RegistroCYP(conf.clave,memoryview(bruto),conf.secundario)
        cap=concepto(12,b"CAP",3,[(b"U",None,1.235)])
        b.registros[cap.clave]=cap
        p,=conciliar_obra(b)["partidas"]
        self.assertEqual(p["cantidad_original"],D("1.235"))
        self.assertEqual(p["cantidad"],D("1.24"))
        self.assertEqual(p["importe"],D("15.50"))

    def test_no_infiere_condiciones(self):
        with self.assertRaises(FormatoCYPInvalido):
            leer_condiciones_obra(base(ci=float("nan")))
        b=base()
        del b.registros[b"DG_DATOSBDARQ"]
        with self.assertRaises(FormatoCYPInvalido):
            conciliar_obra(b)

if __name__=="__main__":
    unittest.main()
