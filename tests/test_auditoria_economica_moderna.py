# SPDX-License-Identifier: GPL-3.0-or-later
from decimal import Decimal as D
from types import SimpleNamespace as N
import unittest
from core.auditoria_economica_moderna import auditar_descompuestos


def c(k,clase,p):
    return N(codigo=k,clase=clase,precio_0=D(p) if p is not None else None)


def r(a,b,q,pos):
    return N(padre=a,hijo=b,valores_5=((0,D(q)),) if q is not None else (),posicion=pos)


class AuditoriaEconomicaTest(unittest.TestCase):
    def test_porcentaje_orden_y_redondeo(self):
        cs=[c(b'A',5,'10.20'),c(b'U',8,'10'),c(b'%',9,'2')]
        rs=[r(b'A',b'%', '0.1',2),r(b'A',b'U','1',1)]
        a=auditar_descompuestos(cs,rs)
        x=a.descompuestos[0]
        self.assertEqual((x.calculado,x.diferencia),(D('10.20'),D(0)))
        self.assertEqual((x.bases_porcentuales,x.bases_coincidentes),(1,1))
        self.assertFalse(a.importacion_autorizada)

    def test_no_ajusta_diferencias_ni_oculta_ausentes(self):
        cs=[c(b'A',5,'1.01'),c(b'U',8,'1'),c(b'V',8,None)]
        a=auditar_descompuestos(cs,[r(b'A',b'U','1',0),r(b'A',b'V',None,1)])
        x=a.descompuestos[0]
        self.assertEqual(x.diferencia,D('-.01'))
        self.assertEqual((x.cantidades_ausentes,x.precios_ausentes),(1,1))

    def test_capitulos_y_referencia_ausente(self):
        cs=[c(b'A',4,None),c(b'B',5,None),c(b'U',8,'1')]
        a=auditar_descompuestos(cs,[r(b'A',b'U','1',0),r(b'B',b'U','1',1)])
        self.assertEqual(a.grupos_sin_precio,(b'B',))
        self.assertEqual(a.descompuestos,())
        with self.assertRaises(ValueError):
            auditar_descompuestos(cs,[r(b'A',b'X','1',0)])

    def test_ruido_binario_cantidad_en_punto_medio(self):
        cs=[c(b'A',5,'283.82'),c(b'U',8,'267.75'),c(b'%',9,'6')]
        a=auditar_descompuestos(cs,[r(b'A',b'U','1',0),
                                   r(b'A',b'%','2.6774999999999993',1)])
        x=a.descompuestos[0]
        self.assertEqual(x.calculado,D('283.82'))
        self.assertEqual(x.diferencia,D(0))

    def test_componentes_insertados_despues_del_porcentaje(self):
        cs=[c(b'A',5,'115.50'),c(b'U',8,'80'),c(b'V',8,'20'),
            c(b'%1',9,'5'),c(b'%2',9,'10')]
        rs=[r(b'A',b'U','1',0),r(b'A',b'%1','1',1),
            r(b'A',b'%2','1.05',2),r(b'A',b'V','1',3)]
        x=auditar_descompuestos(cs,rs).descompuestos[0]
        self.assertEqual(x.diferencia,D(0))
        self.assertEqual((x.bases_porcentuales,x.bases_coincidentes),(2,2))
        self.assertEqual(rs[1].valores_5,((0,D('1')),))


if __name__=='__main__':
    unittest.main()
