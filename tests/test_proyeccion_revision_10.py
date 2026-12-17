# SPDX-License-Identifier: GPL-3.0-or-later
import unittest
from decimal import Decimal as D
from types import SimpleNamespace as N
from core.proyeccion_revision_10 import proyectar, proyectar_mediciones

def c(k,t,p):
    return N(codigo=k,clase=t,precio_0=D(p))

def r(p,h,q,i):
    return N(padre=p,hijo=h,valores_5=() if q is None else ((0,D(q)),),
             posicion=i,referencia_completa=True,campos_adicionales=(),
             fin_interpretado=0,fin_registro=1)

def s(p,h,i,q):
    m=N(identificador=i,padre=p,hijo=h,ordinal=None,posicion=i,referencia_completa=True,
        fin_registro=1,dimensiones=(None,None,None,None) if q is None else (D(q),None,None,None),comentario=b'')
    a=N(medicion=m,indicadores=((0,1),),subtotales=() if q is None else ((0,D(q)),),
        acumulados=(),parcial=None if q is None else D(q))
    return N(registro=a,expresion=None,factor=None,fin_interpretado=1)

class Revision10Test(unittest.TestCase):
    def datos(self):
        cs=[c(b'R',None,'10'),c(b'C',4,'10'),c(b'D',4,'0'),c(b'A',5,'5')]
        rs=[r(b'R',b'C','1',1),r(b'R',b'D',None,2),r(b'C',b'A','2',3),r(b'D',b'A',None,4)]
        return cs,rs

    def test_ocurrencias_independientes(self):
        cs,rs=self.datos(); p=proyectar(cs,rs,b'\0',raiz=b'R')
        self.assertEqual(p.calculado,D(10))
        self.assertEqual([(f.padre,f.cantidad_nativa) for f in p.filas if not f.titulo],[(b'C',D(2)),(b'D',None)])
        ms=proyectar_mediciones(p,[s(b'C',b'A',1,'2'),s(b'D',b'A',2,None)])
        self.assertEqual(ms[b'C',b'A'][0].parcial,D(2))
        self.assertEqual(ms[b'D',b'A'][0].parcial,D(0))
        self.assertFalse(p.importacion_autorizada)

    def test_rechaza_pareja_duplicada(self):
        cs,rs=self.datos()
        with self.assertRaisesRegex(ValueError,'repetido'):
            proyectar(cs,rs+[r(b'C',b'A','2',5)],b'\0',raiz=b'R')

    def test_rechaza_medicion_inconsistente(self):
        cs,rs=self.datos();p=proyectar(cs,rs,b'\0',raiz=b'R')
        with self.assertRaisesRegex(ValueError,'no conciliado'):
            proyectar_mediciones(p,[s(b'C',b'A',1,'3')])

if __name__=='__main__':unittest.main()
