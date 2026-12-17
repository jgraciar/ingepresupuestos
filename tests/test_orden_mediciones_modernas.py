# SPDX-License-Identifier: GPL-3.0-or-later
import unittest
from types import SimpleNamespace as N
from core.orden_mediciones_modernas import ordenar_mediciones


def fila(i, ordinal, padre=b'A', hijo=b'U'):
    return N(identificador=i,posicion=i*100,padre=padre,hijo=hijo,ordinal=ordinal)


class OrdenMedicionesModernasTest(unittest.TestCase):
    def test_ordena_por_ordinal_no_por_identificador(self):
        r = ordenar_mediciones([fila(1,1),fila(2,3),fila(3,2)])[0]
        self.assertEqual([x.identificador for x in r.registros],[1,3,2])
        self.assertEqual(r.criterio,'ordinal_consecutivo')
        self.assertTrue(r.reordenado)

    def test_huecos_no_se_rellenan(self):
        r = ordenar_mediciones([fila(1,9),fila(2,2)])[0]
        self.assertEqual([x.ordinal for x in r.registros],[2,9])
        self.assertEqual(r.criterio,'ordinal_con_huecos')

    def test_ausencia_y_ambiguedad(self):
        for a,b,criterio in ((None,None,'fisico_sin_ordinal'),(None,1,'ambiguo'),(2,2,'ambiguo'),(0,1,'ambiguo')):
            r=ordenar_mediciones([fila(2,b),fila(1,a)])[0]
            self.assertEqual(r.criterio,criterio)
            self.assertEqual([x.identificador for x in r.registros],[1,2])
            self.assertFalse(r.reordenado)

    def test_grupos_separados_y_duplicado(self):
        r=ordenar_mediciones([fila(1,1),fila(2,1,hijo=b'V')])
        self.assertEqual(len(r),2)
        with self.assertRaises(ValueError):
            ordenar_mediciones([fila(1,1),fila(1,2)])

if __name__=='__main__':unittest.main()
