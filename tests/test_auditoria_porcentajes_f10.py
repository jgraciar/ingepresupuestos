# SPDX-License-Identifier: GPL-3.0-or-later
import unittest
from decimal import Decimal as D
from types import SimpleNamespace as N
from core.auditoria_porcentajes_f10 import auditar_grupos

def c(k,t,p):return N(codigo=k,clase=t,precio_0=None if p is None else D(p))
def r(h,q,pos,ref=True):return N(padre=b'A',hijo=h,valores_5=() if q is None else ((0,D(q)),),posicion=pos,referencia_completa=ref)

class PorcentajesF10Test(unittest.TestCase):
    def test_porcentajes_encadenados_en_orden(self):
        cs=[c(b'A',5,'121.80'),c(b'M',8,'100'),c(b'%1',9,'10'),c(b'L',6,'6'),c(b'%2',9,'5')]
        rs=[r(b'M','1',1),r(b'%1',None,2),r(b'L','1',3),r(b'%2',None,4)]
        a,exc=auditar_grupos(cs,list(reversed(rs)))
        self.assertEqual(exc,())
        self.assertEqual(a[0].calculado,D('121.80'))
        self.assertEqual([x.base for x in a[0].bases_inferidas],[D(100),D(116)])

    def test_mascara_y_cero_explicito(self):
        cs=[c(b'A',5,'42'),c(b'M',8,'20'),c(b'L',6,'20'),c(b'M%1',9,'10'),c(b'%2',9,'10')]
        a,_=auditar_grupos(cs,[r(b'M','1',1),r(b'L','1',2),r(b'M%1',None,3),r(b'%2','0',4)])
        self.assertEqual(a[0].calculado,D(42))
        self.assertEqual(len(a[0].bases_inferidas),1)

    def test_conserva_diferencias_y_excluye_referencias(self):
        cs=[c(b'A',5,'20'),c(b'M',8,None)]
        a,_=auditar_grupos(cs,[r(b'M',None,1)])
        self.assertEqual((a[0].declarado,a[0].calculado,a[0].ausencias_ordinarias),(D(20),D(0),1))
        self.assertEqual(auditar_grupos(cs,[r(b'X',None,1,False)]),((),(b'A',)))

    def test_coincidencia_con_ausencia_no_es_conciliacion(self):
        cs=[c(b'A',5,'0'),c(b'M',8,None),c(b'M%1',9,'10'),c(b'%2',9,'5')]
        a,_=auditar_grupos(cs,[r(b'M','1',1),r(b'M%1',None,2),r(b'%2',None,3)])
        self.assertEqual(a[0].calculado,a[0].declarado)
        self.assertEqual(a[0].estado,'incompleto')
        self.assertEqual([x.completa for x in a[0].bases_inferidas],[False,False])

    def test_mascara_excluye_ausencias_no_pertinentes(self):
        cs=[c(b'A',5,'22'),c(b'M',8,'20'),c(b'L',6,None),c(b'M%1',9,'10')]
        a,_=auditar_grupos(cs,[r(b'M','1',1),r(b'L',None,2),r(b'M%1',None,3)])
        self.assertTrue(a[0].bases_inferidas[0].completa)
        self.assertEqual(a[0].estado,'incompleto')

    def test_estados_con_datos_completos(self):
        cs=[c(b'A',5,'22'),c(b'M',8,'20'),c(b'M%1',9,'10')]
        a,_=auditar_grupos(cs,[r(b'M','1',1),r(b'M%1',None,2)])
        self.assertEqual(a[0].estado,'conciliado_en_auditoria')
        a,_=auditar_grupos(cs,[r(b'M','1',1),r(b'M%1','0',2)])
        self.assertEqual(a[0].estado,'discrepancia')

if __name__=='__main__':unittest.main()
