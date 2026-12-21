# SPDX-License-Identifier: GPL-3.0-or-later
from decimal import Decimal as D
import unittest

from core.mediciones_pzh import MedicionPZH, MedicionPZHAuditada
from core.planilla_nativa_pzh import preparar_planilla_pzh, _origen, _recalcular


class CalculoPlanillaPZH(unittest.TestCase):
    def fila(self,i,dims,*,indicador=None,valor=None,comentario=b'',marca=0):
        m=MedicionPZH(b'CAP',b'P',i,comentario,*map(lambda x:D(x) if x is not None else None,dims),
                      indicador=indicador,valor_auxiliar=D(valor) if valor is not None else None)
        return MedicionPZHAuditada(m,marca)

    def test_subtotal_no_es_otra_medicion_y_ausencias(self):
        filas=[self.fila(1,('2','3',None,None),comentario=b' A '),
               self.fila(2,('-1','1',None,None),indicador=2,valor='5'),
               self.fila(3,(None,'8','9',None),indicador=2),
               self.fila(4,(None,None,None,None))]
        o=_origen(preparar_planilla_pzh(filas,D(5)))
        a=_recalcular(o)
        self.assertEqual(D(a['total']),D(5))
        self.assertEqual([D(x['parcial']) for x in a['filas']],[D(6),D(-1),D(0),D(0)])
        self.assertEqual([x['subtotal'] for x in a['filas']],[None,'5.00','0.00',None])
        self.assertEqual(bytes.fromhex(a['filas'][0]['comentario_hex']),b' A ')
        self.assertIsNone(o[2]['subtotal_origen'])
        # El valor ausente solo es admitido en el subtotal contrastado a cero.
        filas[2]=self.fila(3,('1','8','9',None),indicador=2)
        with self.assertRaises(ValueError):preparar_planilla_pzh(filas,D(77))

    def test_subtotal_discrepante_marca_desconocida_y_redondeo(self):
        f=self.fila(1,('1','1.005',None,None),indicador=2,valor='1.01')
        a=_recalcular(_origen(preparar_planilla_pzh([f],D('1.01'))))
        self.assertEqual(a['total'],'1.01')
        with self.assertRaises(ValueError):
            preparar_planilla_pzh([self.fila(1,('1','1.005',None,None),indicador=2,valor='1')],D('1.01'))
        with self.assertRaises(ValueError):
            preparar_planilla_pzh([self.fila(1,('1',None,None,None),marca=1)],D(1))
