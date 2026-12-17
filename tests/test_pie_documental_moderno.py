# SPDX-License-Identifier: GPL-3.0-or-later
from decimal import Decimal as D
import unittest
from core.pie_documental_moderno import leer_pie_documentado


def muestra():
    return {'sha256':'a'*64, 'url':'https://example.invalid/documento.pdf', 'hallazgos':[
        {'pagina':2,'lineas':['PRESUPUESTO DE EJECUCIÓN MATERIAL:  382.106,37',
            'GASTOS GENERALES Y B.I. (15%):  57.315,96',
            'TOTAL PRESUPUESTO CONTRATA:  439.422,33']},
        {'pagina':57,'lineas':['PRESUPUESTO DE EJECUCIÓN MATERIAL  382.106,37',
            '6,00 % Gastos generales ........ 22.926,38',
            '9,00 % Beneficio industrial...... 34.389,57',
            'Suma..................................................... 57.315,95',
            'PRESUPUESTO GENERAL 439.422,32']} ]}


class PieDocumentalTest(unittest.TestCase):
    def leer(self,e,pem=D('382106.37')):
        return leer_pie_documentado(e,pagina_detalle=57,pagina_portada=2,pem_esperado=pem)

    def test_redondeo_separado_y_portada(self):
        p=self.leer(muestra())
        self.assertEqual((p.gg_pct,p.bi_pct),(D(6),D(9)))
        self.assertEqual((p.gg,p.bi),(D('22926.38'),D('34389.57')))
        self.assertEqual(p.total_sin_impuestos,D('439422.32'))
        self.assertEqual(p.diferencia_portada,D('.01'))

    def test_no_infiere_porcentajes(self):
        e=muestra();e['hallazgos'][1]['lineas'].pop(1)
        with self.assertRaises(ValueError):self.leer(e)

    def test_rechaza_discrepancia_y_procedencia(self):
        for indice,nuevo in ((1,'6,00 % Gastos generales ........ 22.926,39'),(4,'PRESUPUESTO GENERAL 439.422,33')):
            e=muestra();e['hallazgos'][1]['lineas'][indice]=nuevo
            with self.assertRaises(ValueError):self.leer(e)
        e=muestra();e['sha256']='sin huella'
        with self.assertRaises(ValueError):self.leer(e)
        with self.assertRaises(ValueError):self.leer(muestra(),D('382106.38'))

    def test_hallazgo_repetido_no_es_ambiguo(self):
        e=muestra();e['hallazgos'].append(e['hallazgos'][1].copy());self.leer(e)
        e['hallazgos'].append({'pagina':57,'lineas':['PRESUPUESTO GENERAL 439.422,33']})
        with self.assertRaises(ValueError):self.leer(e)


if __name__=='__main__':unittest.main()
