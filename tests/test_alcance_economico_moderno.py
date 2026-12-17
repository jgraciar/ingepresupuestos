# SPDX-License-Identifier: GPL-3.0-or-later
import unittest
from decimal import Decimal as D
from types import SimpleNamespace as N
from core.alcance_economico_moderno import separar_alcance


def c(k,t,p):
    return N(codigo=k,clase=t,precio_0=None if p is None else D(p))


def r(p,h,i,ref=True):
    return N(padre=p,hijo=h,posicion=i,referencia_completa=ref,valores_5=((0,D(1)),))


class AlcanceTest(unittest.TestCase):
    def test_obra_y_catalogo_comparten_recurso(self):
        cs=[c(b'R',None,'10'),c(b'A',5,'10'),c(b'B',5,'15'),c(b'M',8,'10')]
        rs=[r(b'R',b'A',1),r(b'A',b'M',2),r(b'B',b'M',3)]
        a=separar_alcance(cs,rs,raiz=b'R')
        self.assertEqual(a.activos,(b'A',b'M',b'R'))
        self.assertEqual(a.fuera_de_raiz,(b'B',))
        self.assertEqual(a.grupos_activos[0].estado,'conciliado_en_auditoria')
        self.assertEqual(a.grupos_residuales[0].estado,'discrepancia')
        self.assertFalse(a.importacion_autorizada)

    def test_exclusiones_y_referencias(self):
        cs=[c(b'R',None,'0'),c(b'A',5,'0'),c(b'B',5,None)]
        rs=[r(b'R',b'A',1),r(b'A',b'X',2,False),r(b'B',b'Y',3,False)]
        a=separar_alcance(cs,rs,raiz=b'R')
        self.assertEqual(a.referencias_ausentes,(b'X',))
        self.assertEqual(a.relaciones_incompletas,(2,))
        self.assertEqual(a.excluidos_activos,(b'A',))
        self.assertEqual(a.excluidos_residuales,(b'B',))

    def test_ciclo_no_bloquea_auditoria_ni_autoriza_importacion(self):
        cs=[c(b'R',None,'0'),c(b'A',5,'0')]
        a=separar_alcance(cs,[r(b'R',b'A',1),r(b'A',b'R',2)],raiz=b'R')
        self.assertEqual(a.activos,(b'A',b'R'))
        self.assertFalse(a.importacion_autorizada)
        with self.assertRaises(ValueError):
            separar_alcance(cs,[],raiz=b'A')


if __name__=='__main__':unittest.main()
