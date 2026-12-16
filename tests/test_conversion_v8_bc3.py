# SPDX-License-Identifier: GPL-3.0-or-later
import unittest
from decimal import Decimal as D
from types import SimpleNamespace
from core.economia_v8 import ConceptoV8
from core.relaciones_v8 import RelacionV8, interpretar_relacion
from core.conversion_v8_bc3 import convertir_v8
from core.lector_cyp import FormatoCYPInvalido


def catalogo(precio="10.30", *, revision=False, sin_base=False, desorden=False):
    raiz=ConceptoV8(b"RAIZ","","Catalogo",None,tipo=4)
    unidad=ConceptoV8(b"U01","ud","Partida",D(precio),tipo=5)
    recurso=ConceptoV8(b"M01","ud","Material",D(5),tipo=8)
    pct=ConceptoV8(b"%01","%","Auxiliares",D(3),tipo=9)
    rr=[RelacionV8(b"RAIZ",b"U01","jerarquia",None,b""),
        RelacionV8(b"RAIZ",b"M01","jerarquia",None,b""),
        RelacionV8(b"RAIZ",b"%01","jerarquia",None,b""),
        RelacionV8(b"U01",b"M01","rendimiento",D(1),b""),
        RelacionV8(b"U01",b"M01","rendimiento",D(1),b"",b" 0"),
        RelacionV8(b"U01",b"%01","porcentaje_sin_base" if sin_base else "porcentaje_pendiente",
                    None if sin_base else D(".10"),b"")]
    relaciones={(r.padre,r.hijo,r.ocurrencia):r for r in rr}
    ordenes={k:tuple(x for x in relaciones if x[0]==k) for k in (b"RAIZ",b"U01")}
    if desorden:
        ordenes[b"U01"]=ordenes[b"U01"][:-1]
    ec=SimpleNamespace(conceptos={x.codigo:x for x in (unidad,recurso,pct)},
                        conceptos_sin_precio={raiz.codigo:raiz},
                        conceptos_en_revision={},pendientes={})
    if revision:
        ec.conceptos_en_revision[unidad.codigo]=ec.conceptos.pop(unidad.codigo)
        ec.pendientes[unidad.codigo]="Indicador nativo pendiente."
    return SimpleNamespace(economia=ec,
        relaciones=SimpleNamespace(relaciones=relaciones,pendientes={}),
        textos=SimpleNamespace(textos={b"U01":b"Descripcion extensa"},pendientes={}),
        orden=SimpleNamespace(ordenes=ordenes,pendientes={}))


class ConversionV8Test(unittest.TestCase):
    def test_estructura_precio_porcentajes_y_duplicados(self):
        r=convertir_v8(catalogo(),divisa="EUR")
        self.assertEqual((r.conceptos,r.relaciones,r.raiz),(4,6,"RAIZ"))
        self.assertTrue(r.importacion_autorizada)
        self.assertFalse(r.conciliacion)
        self.assertIn(b"~C|RAIZ##",r.contenido)
        self.assertIn(b"~D|U01|M01\\1\\1\\M01\\1\\1\\%01\\1\\0.03\\|",r.contenido)

    def test_discrepancia_no_altera_precio_declarado(self):
        r=convertir_v8(catalogo("10.31"),divisa="EUR")
        self.assertFalse(r.importacion_autorizada)
        self.assertEqual(r.conciliacion["U01"],("10.31","10.3","-0.01"))
        self.assertIn(b"|10.31||0|",r.contenido)

    def test_recalculo_explicito_conserva_trazabilidad(self):
        r=convertir_v8(catalogo("10.31"),divisa="EUR",modo_precio="recalculado")
        self.assertTrue(r.importacion_autorizada)
        self.assertEqual(r.modo_precio,"recalculado")
        self.assertEqual(r.conciliacion["U01"],("10.31","10.3","-0.01"))
        self.assertIn(b"|10.3||0|",r.contenido)
        with self.assertRaises(FormatoCYPInvalido):
            convertir_v8(catalogo(),divisa="EUR",modo_precio="automatico")

    def test_conceptos_revision_y_base_ausente(self):
        for c in (catalogo(revision=True),catalogo(sin_base=True)):
            r=convertir_v8(c,divisa="EUR")
            self.assertFalse(r.importacion_autorizada)
            self.assertEqual(r.conceptos,4)
            self.assertTrue(r.incidencias)
        self.assertEqual(interpretar_relacion((b"U01",b"%01"),b"").clase,
                         "porcentaje_sin_base")

    def test_orden_incompleto_bloquea_exportacion(self):
        with self.assertRaises(FormatoCYPInvalido):
            convertir_v8(catalogo(desorden=True),divisa="EUR")

    def test_no_inventar_precio_ausente(self):
        c=catalogo()
        c.economia.conceptos[b"M01"]=ConceptoV8(b"M01","ud","Material",None,tipo=8)
        r=convertir_v8(c,divisa="EUR")
        self.assertFalse(r.importacion_autorizada)
        self.assertIn(b"~C|M01|ud|Material|||0|",r.contenido)
        self.assertTrue(any("Precio no" in razon for _,razon in r.incidencias))


if __name__=="__main__":
    unittest.main()
