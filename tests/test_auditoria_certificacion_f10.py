# SPDX-License-Identifier: GPL-3.0-or-later
import unittest
from decimal import Decimal as D
from types import SimpleNamespace as N
from core.auditoria_certificacion_f10 import auditar_fases

ROOT=b'$$$$RAIZ$$$$'
def fecha(n, valor=None):
    return N(numero=n,clase=5,fecha=b'20110131',campos=() if valor is None else (((8,1),D(valor)),))
def rel(a,b,n,tag,v):
    return N(padre=a,hijo=b,fase=n,clase=2,campos=(((tag,1),D(v)),))
def medir(q):
    return N(indicadores=((0,3),(1,1)),medicion=N(padre=b'C',hijo=b'U'),acumulados=((1,D(q)),))

class AuditoriaCertificacionTest(unittest.TestCase):
    def datos(self):
        return ([fecha(1,'4683.65'),fecha(2)],
                [rel(b'###',ROOT,1,7,'4683.65'),rel(ROOT,b'C',1,7,'4683.65'),
                 rel(b'C',b'U',1,6,'26.1'),rel(b'OTRO',b'C',1,7,'89.84')],
                [N(codigo=ROOT,precio_1=D('4683.65')),N(codigo=b'U',precio_1=D('179.45'))], [medir('26.1')])
    def test_importes_y_otros_padres(self):
        a=auditar_fases(*self.datos()); f=a.fases[0]
        self.assertEqual(f.total_partidas_hipotesis,D('4683.65'))
        self.assertEqual(f.relaciones_de_otros_padres,((b'OTRO',b'C',D('89.84')),))
        self.assertEqual(f.incidencias,())
        self.assertIsNone(a.fases[1].importe_raiz)
        self.assertEqual(a.total_raiz,a.acumulado_concepto_raiz)
        self.assertFalse(a.importacion_autorizada)
    def test_discrepancia_no_se_corrige(self):
        f,r,c,m=self.datos(); c[1].precio_1=D('170'); m[0]=medir('25')
        a=auditar_fases(f,r,c,m).fases[0]
        self.assertEqual(a.importe_raiz,D('4683.65'))
        self.assertIn('partidas_raiz_no_conciliadas',a.incidencias)
        self.assertIn('medicion_secundaria_no_conciliada',a.incidencias)
    def test_fases_ambiguas(self):
        f,r,c,m=self.datos()
        with self.assertRaises(ValueError):auditar_fases(f+[fecha(1)],r,c,m)
        with self.assertRaises(ValueError):auditar_fases(f,r+[r[0]],c,m)
        with self.assertRaises(ValueError):auditar_fases(f,r+[rel(ROOT,b'C',3,7,'1')],c,m)

if __name__=='__main__':unittest.main()
