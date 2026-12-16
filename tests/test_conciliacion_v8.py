# SPDX-License-Identifier: GPL-3.0-or-later
import unittest
from decimal import Decimal as D
from core.economia_v8 import ConceptoV8
from core.relaciones_v8 import RelacionV8
from core.conciliacion_v8 import calcular_parcial, conciliar_precio
from core.lector_cyp import FormatoCYPInvalido


class ConciliacionV8Test(unittest.TestCase):
    def setUp(self):
        self.material = ConceptoV8(b"M01","ud","Material",D("53.18"),tipo=8)
        self.porcentaje = ConceptoV8(b"%01","%","Auxiliares",D("3"),tipo=9)
        self.padre = ConceptoV8(b"U01","ud","Partida",D("54.78"),tipo=5)
        self.r1 = RelacionV8(b"U01",b"M01","rendimiento",D("1"),b"")
        self.r2 = RelacionV8(b"U01",b"%01","porcentaje_pendiente",D("0.5318"),b"")

    def test_porcentaje_preserva_base_e_importe(self):
        r = calcular_parcial(self.r2,self.porcentaje)
        self.assertEqual(r.rendimiento,D(".03"))
        self.assertEqual(r.base_porcentaje,D("53.18"))
        self.assertEqual(r.tasa_porcentaje,D("3"))
        self.assertEqual(r.importe_sin_redondear,D("1.5954"))
        self.assertEqual(r.importe_redondeado,D("1.60"))

    def test_conciliacion_no_modifica_original(self):
        conceptos = {x.codigo:x for x in (self.material,self.porcentaje)}
        r = conciliar_precio(self.padre,[self.r1,self.r2],conceptos)
        self.assertTrue(r.coincide)
        self.assertEqual(r.suma_parciales,D("54.78"))
        self.assertEqual(r.suma_sin_redondear,D("54.7754"))
        otro = ConceptoV8(b"U01","ud","Partida",D("54.77"))
        r = conciliar_precio(otro,[self.r1,self.r2],conceptos)
        self.assertFalse(r.coincide)
        self.assertEqual(r.diferencia,D(".01"))
        self.assertEqual(r.precio_original,D("54.77"))

    def test_base_selectiva_no_se_sustituye(self):
        r = RelacionV8(b"U01",b"%01","porcentaje_pendiente",D(".10"),b"")
        p = calcular_parcial(r,self.porcentaje)
        self.assertEqual(p.base_porcentaje,D("10"))
        self.assertEqual(p.importe_redondeado,D(".30"))

    def test_ocurrencias_distintas_suman_ambas_lineas(self):
        otra = RelacionV8(b"U01",b"M01","rendimiento",D("2"),b"",b" 0")
        r = conciliar_precio(self.padre,[self.r1,otra],{b"M01":self.material})
        self.assertEqual(r.suma_parciales,D("159.54"))

    def test_rechaza_relaciones_y_tipos_no_confirmados(self):
        for r,c in ((self.r2,ConceptoV8(b"%01","ud","Otro",D(3),tipo=9)),
                    (RelacionV8(b"U01",b"M01","rendimiento",D(1),b"x"),self.material),
                    (RelacionV8(b"U01",b"%01","rendimiento",D(1),b""),self.porcentaje),
                    (RelacionV8(b"U01",b"M01","jerarquia",None,b""),self.material)):
            with self.assertRaises(FormatoCYPInvalido):
                calcular_parcial(r,c)
        with self.assertRaises(FormatoCYPInvalido):
            conciliar_precio(self.padre,[self.r1,self.r1],{b"M01":self.material})


if __name__ == "__main__":
    unittest.main()
