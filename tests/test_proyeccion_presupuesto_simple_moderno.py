# SPDX-License-Identifier: GPL-3.0-or-later
import unittest
from decimal import Decimal as D
from types import SimpleNamespace as N
from core.proyeccion_presupuesto_simple_moderno import proyectar


def concepto(k,clase,p):
    return N(codigo=k,clase=clase,precio_0=D(p) if p is not None else None)

def rel(p,h,q,ordinal=None,pos=0):
    return N(padre=p,hijo=h,valores_5=() if q is None else ((0,D(q)),),
             campos_adicionales=() if ordinal is None else ((3,ordinal.to_bytes(4,'little')),), referencia_completa=True,
             posicion=pos,fin_interpretado=0,fin_registro=5)


class ProyeccionSimpleTest(unittest.TestCase):
    def datos(self):
        c=[concepto(b'R',None,'15'),concepto(b'A',4,'15'),concepto(b'U',5,'5'),
           concepto(b'V',5,None),concepto(b'PLAN',219,'100')]
        rs=[rel(b'R',b'A',None),rel(b'A',b'U','3',2,1),rel(b'A',b'V',None,1,2)]
        return c,rs

    def test_economia_orden_y_ausencias(self):
        c,rs=self.datos();m=proyectar(c,rs,bytes.fromhex('1304140400'),raiz=b'R')
        self.assertEqual(m.calculado,D('15.00'))
        self.assertEqual(m.conceptos_fuera_de_raiz,(b'PLAN',))
        self.assertEqual([x.codigo for x in m.filas],[b'A',b'V',b'U'])
        self.assertIsNone(m.filas[1].cantidad_nativa)
        self.assertIsNone(m.filas[1].precio_nativo)
        self.assertEqual(m.filas[1].importe,D(0))
        self.assertFalse(m.importacion_autorizada)

    def test_rechaza_capitulo_no_conciliado(self):
        c,rs=self.datos();c[1].precio_0=D('14.99')
        with self.assertRaises(ValueError):
            proyectar(c,rs,bytes.fromhex('1304140400'),raiz=b'R')

    def test_rechaza_cola_y_orden_ambiguos(self):
        c,rs=self.datos()
        with self.assertRaises(ValueError):proyectar(c,rs,b'\0'*5,raiz=b'R')
        rs[2].campos_adicionales=rs[1].campos_adicionales
        with self.assertRaises(ValueError):proyectar(c,rs,bytes.fromhex('1304140400'),raiz=b'R')

    def test_rechaza_repeticion_descomposicion_y_precision(self):
        c,rs=self.datos();b=bytes.fromhex('1304140400')
        for extra in (rel(b'A',b'U','1',3,4),rel(b'U',b'V','1',1,4)):
            with self.assertRaises(ValueError):proyectar(c,rs+[extra],b,raiz=b'R')
        rs[1].valores_5=((0,D('3.001')),)
        with self.assertRaises(ValueError):proyectar(c,rs,b,raiz=b'R')

if __name__=='__main__':unittest.main()
