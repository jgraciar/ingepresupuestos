# SPDX-License-Identifier: GPL-3.0-or-later
import unittest
from decimal import Decimal as D
from core.certificacion_nativa_v6 import VarianteNoContrastada
from core.lectura_dbz import leer_dbz
from core.proyeccion_certificaciones_nativas import (
    proyectar_certificaciones_historicas, proyectar_certificaciones_revisiones,
)
from core.auditoria_obra_nativa import auditar_revisiones_nativas, auditar_estado_nativo
from test_lectura_dbz import estado, dbz
from test_certificacion_nativa_v6 import medicion
from test_certificacion_historica_mixta import cabecera, medcer
from test_vinculos_medicion_ic17 import concepto


def rev(periodos, qty=0, precio=12.34, hijo=b'P1'):
    r=estado(periodos,qty)
    r[b'MEDIC_00000001']=medicion(5+len(periodos),cantidad=qty,precio=precio)
    r[b'MEDIC_00000001_CFG']=b'\0'
    r[b'IC01']=concepto(hijo=hijo)
    r[b'IC'+hijo]=b'\0'
    return r


class TestProyeccionCertificaciones(unittest.TestCase):
    def test_dbz_identidad_y_precio_por_revision(self):
        p1=[(1260131,37.02)];p2=p1+[(1260228,60)]
        d=dbz([rev([]),rev(p1,3),rev(p2,4,15)])
        a=proyectar_certificaciones_revisiones(leer_dbz(d))
        self.assertTrue(a['conciliada'])
        self.assertFalse(a['importacion_autorizada'])
        f=a['periodos'][1]['partidas'][0]
        self.assertEqual((f['padre'],f['hijo']),(b'IC01',b'ICP1'))
        self.assertEqual((f['precio_anterior'],f['precio']),(D('12.34'),D(15)))
        self.assertEqual((f['incremento_cantidad'],f['incremento_importe']),(D(1),D('22.98')))
        self.assertEqual(f['diferencia_incremento_precio_actual'],D('7.98'))

    def test_dbz_redondeo_acumulado(self):
        p1=[(1260131,.51)];p2=p1+[(1260228,1.01)]
        d=dbz([rev([]),rev(p1,.5,1.01),rev(p2,1,1.01)])
        a=auditar_revisiones_nativas(d,decimales=3)['serie_certificaciones']
        f=a['periodos'][1]['partidas'][0]
        self.assertEqual(f['incremento_importe'],D('.50'))
        self.assertEqual(f['importe_incremento_a_precio_actual'],D('.51'))
        self.assertEqual(f['diferencia_incremento_precio_actual'],D('-.01'))

    def test_rechaza_cambio_de_partida(self):
        p1=[(1260131,37.02)]
        d=dbz([rev([]),rev(p1,3,hijo=b'P2')])
        with self.assertRaises(VarianteNoContrastada):
            proyectar_certificaciones_revisiones(leer_dbz(d))
        a=auditar_revisiones_nativas(d,decimales=3)
        self.assertEqual(a['serie_certificaciones']['estado'],'pendiente')

    def test_historica_periodos_sin_fabricar_cero(self):
        r={b'DG_DATCERTIF':cabecera([10,60]),
           b'MEDCER00000001':medcer(3,[1,2]),b'MEDCER00000002':medcer(4,[4],inicio=1),
           b'IC01':concepto(b'MEDCER00000001'),
           b'IC02':concepto(b'MEDCER00000002',hijo=b'P2'),
           b'ICP1':b'\0',b'ICP2':b'\0'}
        regs={k:(v,b'') for k,v in r.items()}
        a=proyectar_certificaciones_historicas(regs)
        self.assertEqual([len(p['partidas']) for p in a['periodos']],[1,2])
        self.assertEqual(a['periodos'][1]['incremento_calculado'],D(50))
        self.assertIsNone(a['periodos'][1]['partidas'][1]['cantidad_anterior'])
        self.assertTrue(a['conciliada'])
        b=auditar_estado_nativo(regs,decimales=3)['certificaciones']
        self.assertTrue(b['proyeccion']['conciliada'])

    def test_no_proyecta_huerfana_y_conserva_diferencias(self):
        r={b'DG_DATCERTIF':cabecera([11]),b'MEDCER00000001':medcer(3,[1])}
        rr={k:(v,b'') for k,v in r.items()}
        with self.assertRaises(VarianteNoContrastada):
            proyectar_certificaciones_historicas(rr)
        rr.update({b'IC01':(concepto(b'MEDCER00000001'),b''),b'ICP1':(b'\0',b'')})
        a=proyectar_certificaciones_historicas(rr)
        self.assertFalse(a['conciliada'])
        self.assertEqual(a['periodos'][0]['diferencia_incremento'],D(-1))
