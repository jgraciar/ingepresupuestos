# SPDX-License-Identifier: GPL-3.0-or-later
import unittest
from decimal import Decimal as D
from types import SimpleNamespace as N
from core.proyeccion_derribo_moderno import proyectar


def c(k,t,p,u=b'ud'):
    return N(codigo=k,clase=t,precio_0=D(p) if p is not None else None,unidad=u)


def r(p,h,q,i):
    return N(padre=p,hijo=h,valores_5=() if q is None else ((0,D(q)),),posicion=i,referencia_completa=True,campos_adicionales=())


class DerriboTest(unittest.TestCase):
    def datos(self):
        cs=[c(b'R',None,'115.50'),c(b'C',4,'115.50'),c(b'A',5,'115.50'),c(b'M',8,'100'),c(b'%X',8,'10',b'%'),c(b'%CI',9,'5',b'%'),c(b'RESIDUAL',5,'99')]
        rs=[r(b'R',b'C','1',1),r(b'C',b'A','1',2),r(b'A',b'M','1',3),r(b'A',b'%X','1',4),r(b'A',b'%CI','1.1',5)]
        return cs,rs

    def test_porcentaje_por_unidad_y_base_encadenada(self):
        cs,rs=self.datos(); p,a=proyectar(cs,rs,raiz=b'R')
        self.assertEqual(p.calculado,D('115.50'))
        self.assertEqual([x.parcial for x in a[b'A']],[D(100),D(10),D('5.50')])
        self.assertEqual([x.porcentaje for x in a[b'A']],[False,True,True])
        self.assertEqual(p.conceptos_fuera_de_raiz,(b'RESIDUAL',))
        self.assertFalse(p.importacion_autorizada)

    def test_rechaza_base_incorrecta(self):
        cs,rs=self.datos();rs[-1]=r(b'A',b'%CI','1',5)
        with self.assertRaisesRegex(ValueError,'Base porcentual'):
            proyectar(cs,rs,raiz=b'R')

    def test_rechaza_precio_o_cantidad_ausentes(self):
        cs,rs=self.datos();rs[2]=r(b'A',b'M',None,3)
        with self.assertRaisesRegex(ValueError,'ausentes'):
            proyectar(cs,rs,raiz=b'R')

if __name__=='__main__':unittest.main()
