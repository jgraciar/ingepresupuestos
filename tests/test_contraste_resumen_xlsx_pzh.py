# SPDX-License-Identifier: GPL-3.0-or-later
import unittest
from types import SimpleNamespace as N
from decimal import Decimal as D
from scripts.contrastar_resumen_xlsx_pzh import contrastar_resumen
from core.lector_cyp import FormatoCYPInvalido


class ResumenTest(unittest.TestCase):
    def datos(self):
        cs=[N(codigo=b'P',precio=D('10')),N(codigo=b'A',precio=D('5'))]
        rs=[N(padre=b'P',hijo=b'A',cantidad_presupuesto=D(2),campos={})]
        header=('Código','Nat',None,None,None,None,None,None,None,None,'CanPres','PrPres','ImpPres')
        fila=('A','Capítol')+(None,)*8+(2,5,D('9.99'))
        total=(None,)*9+('P',1,D('9.99'),D('9.99'))
        return cs,rs,[header,fila,total]

    def test_distingue_conciliacion_interna_y_diferencia(self):
        cs,rs,filas=self.datos()
        r=contrastar_resumen(cs,rs,filas,b'P')
        self.assertTrue(r['totales_internos_conciliados'])
        self.assertFalse(r['formatos_coinciden'])
        self.assertEqual(r['diferencia'],'0.01')
        self.assertEqual(r['hijos_contrastados'],1)

    def test_no_asume_total_ausente_ni_codigo_repetido(self):
        cs,rs,filas=self.datos()
        with self.assertRaises(FormatoCYPInvalido):contrastar_resumen(cs,rs,filas[:-1],b'P')
        r=contrastar_resumen(cs,rs,filas+[filas[1]],b'P')
        self.assertFalse(r['totales_internos_conciliados'])
        self.assertEqual(r['hijos_contrastados'],0)


if __name__=='__main__':unittest.main()
