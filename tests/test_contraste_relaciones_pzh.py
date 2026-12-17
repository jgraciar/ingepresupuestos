# SPDX-License-Identifier: GPL-3.0-or-later
import unittest
from decimal import Decimal
from types import SimpleNamespace as N
from core.contraste_relaciones_pzh import conciliar_relaciones
from core.contraste_identidad_pzh import ContrastePZH, ContrasteIdentidad


class ContrasteRelacionesTest(unittest.TestCase):
    def setUp(self):
        self.k=b"1234567890123"
        self.a=self.k+b"1"
        self.b=self.k+b"2"
        self.conceptos=[N(codigo=b"CAP"),N(codigo=self.k),N(codigo=self.k)]
        self.relaciones=[N(padre=b"CAP",hijo=self.k,identificador=i,
                           orden=1-i,cantidad_presupuesto=Decimal(5)) for i in range(2)]
        self.c=ContrastePZH("a","b",tuple(
            ContrasteIdentidad(i,self.k,(k,),k) for i,k in enumerate((self.a,self.b))))
        self.bc=b"~V|origen|\n~D|CAP#|"+self.a+b"\\1\\5\\"+self.b+b"\\1\\5\\|\n"

    def test_respeta_orden_y_no_autoriza(self):
        r=conciliar_relaciones(self.conceptos,self.relaciones,self.c,self.bc)
        self.assertEqual([x.hijo_contrastado for x in r.relaciones],[self.b,self.a])
        self.assertEqual(r.pendientes,())
        self.assertFalse(r.importacion_autorizada)

    def test_discrepancia_impide_grupo_completo(self):
        for bc in (self.bc.replace(b"\\1\\5",b"\\1\\6",1),
                   self.bc.replace(self.b,self.a),
                   self.bc+self.bc.splitlines()[1]+b"\n",
                   self.bc.replace(b"\\1\\5",b"\\2\\2.5",1)):
            r=conciliar_relaciones(self.conceptos,self.relaciones,self.c,bc)
            self.assertEqual(r.relaciones,())
            self.assertEqual(r.pendientes,(0,1))

    def test_identidad_incompleta(self):
        c=ContrastePZH("a","b",self.c.identidades[:1])
        r=conciliar_relaciones(self.conceptos,self.relaciones,c,self.bc)
        self.assertEqual(r.pendientes,(0,1))


if __name__=="__main__":
    unittest.main()
