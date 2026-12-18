# SPDX-License-Identifier: GPL-3.0-or-later
import unittest
from decimal import Decimal as D
from types import SimpleNamespace as N
from scripts.auditar_revision_12_11 import contrastar_mediciones, suma_parciales


def fila(q, *, marcado=True, indicador=True):
    m=N(padre=b'A',hijo=b'U',comentario=None,dimensiones=(q,None,None,None))
    return N(registro=N(medicion=m,parcial=q,indicadores=((0,1),) if indicador else (),
                       subtotales=()),campos=((27,b'\1'),) if marcado else ())


class Contraste1211Test(unittest.TestCase):
    def test_comparacion_no_confunde_ausencia_y_cero(self):
        self.assertIsNone(suma_parciales([fila(None)]))
        self.assertEqual(suma_parciales([fila(D(0))]),D(0))

    def test_contraste_hipotesis_y_dimension(self):
        a=[fila(D(2)),fila(D(3),marcado=False),fila(D(4),indicador=False)]
        b=[dict(padre='A',hijo='U',total=2,lineas=[['','','2','','','']])]
        r=[N(padre=b'A',hijo=b'U',valores_5=((0,D(2)),))]
        out=contrastar_mediciones(a,r,b)
        self.assertEqual(out['cantidades'],{'suma_parciales_seleccionados':1,
                       'suma_parciales_todos':0,'relacion_comun':1})
        self.assertEqual(out['filas']['dimensiones_y_comentario'],1)
        self.assertEqual(out['incidencias'],[])
        # Una hipótesis no puede borrar ni alterar registros originales.
        self.assertEqual(len(a),3)

    def test_referencia_duplicada(self):
        b=dict(padre='A',hijo='U',total=2,lineas=[])
        with self.assertRaises(ValueError):contrastar_mediciones([],[],[b,b])


if __name__=='__main__':unittest.main()
