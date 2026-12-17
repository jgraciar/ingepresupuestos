# SPDX-License-Identifier: GPL-3.0-or-later
import unittest
from decimal import Decimal as D
from types import SimpleNamespace as N
from core.detalle_presupuesto_simple_moderno import proyectar_mediciones


def linea(i=1, dims=(D('2'),D('3'),None,None), subtotal=D('6'), expresion=None, ordinal=None):
    m=N(identificador=i,padre=b'C',hijo=b'U',referencia_completa=True,dimensiones=dims,
        comentario=b'Medici\xf3n',ordinal=ordinal,posicion=i*10,fin_registro=10+i*10)
    r=N(medicion=m,indicadores=((0,1),),subtotales=() if subtotal is None else ((0,subtotal),),
        acumulados=(),parcial=None)
    return N(registro=r,expresion=expresion,fin_interpretado=m.fin_registro)


def presupuesto(q='6'):
    return N(filas=[N(padre=b'C',codigo=b'U',titulo=False,cantidad_proyectada=D(q))])


class DetallePresupuestoSimpleTest(unittest.TestCase):
    def test_dimensiones_y_comentario(self):
        r=proyectar_mediciones(presupuesto(),[linea()])[(b'C',b'U')][0]
        self.assertEqual(r.parcial,D('6'))
        self.assertEqual(r.comentario,'Medición')
        self.assertIsNone(r.dimensiones[2])

    def test_linea_sin_dimensiones_y_orden(self):
        a=linea(1,ordinal=2)
        b=linea(2,dims=(None,)*4,subtotal=None,ordinal=1)
        ls=proyectar_mediciones(presupuesto(),[a,b])[(b'C',b'U')]
        self.assertEqual([x.identificador for x in ls],[2,1])
        self.assertEqual(ls[0].parcial,D(0))

    def test_rechaza_discrepancia_y_formula(self):
        for r in (linea(subtotal=D('7')),linea(expresion=b'2'),linea(dims=(D('2.001'),D(3),None,None))):
            with self.assertRaises(ValueError):proyectar_mediciones(presupuesto(),[r])
        with self.assertRaises(ValueError):proyectar_mediciones(presupuesto('7'),[linea()])

    def test_rechaza_indice_secundario_y_duplicado(self):
        a=linea();a.registro.indicadores=((0,3),(1,1))
        with self.assertRaises(ValueError):proyectar_mediciones(presupuesto(),[a])
        a=linea()
        with self.assertRaises(ValueError):proyectar_mediciones(presupuesto(),[a,a])


if __name__=='__main__':unittest.main()
