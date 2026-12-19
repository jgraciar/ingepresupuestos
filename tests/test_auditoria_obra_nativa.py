# SPDX-License-Identifier: GPL-3.0-or-later
import unittest
from decimal import Decimal as D
from core.auditoria_obra_nativa import (
    auditar_estado_nativo, auditar_componentes_nativos, auditar_revisiones_nativas,
)
from test_economia_nativa_v24 import datos
from test_certificacion_nativa_v6 import resumen, medicion
from test_certificacion_historica_mixta import cabecera, medcer
from test_vinculos_medicion_ic17 import concepto
from test_lectura_dbz import componentes, dbz


def base(periodos=None):
    r={b'DG_DATOSBDARQ':datos(248),b'IC01':concepto(),b'ICP1':bytes(1),
       b'MEDIC_00000001':medicion(6 if periodos else 5),
       b'MEDIC_00000001_CFG':b'\0'}
    if periodos is not None:
        r[b'DG_DATCERTIF']=resumen(periodos)
    return r


class TestAuditoriaObraNativa(unittest.TestCase):
    def test_componentes_integrados(self):
        b=base([(1260131,37.02)])
        s=auditar_componentes_nativos(*componentes(b),decimales=3)
        a=s['auditoria']
        self.assertEqual(a['economia']['estado'],'leida')
        self.assertEqual(a['certificaciones']['estado'],'conciliada')
        self.assertEqual(len(a['vinculos']['vinculadas']),1)
        self.assertEqual(a['tablas']['configuraciones_medicion'],(b'MEDIC_00000001_CFG',))
        self.assertFalse(s['importacion_autorizada'])
    def test_ausencia_y_cero_explicito(self):
        s=auditar_revisiones_nativas(dbz([base(),base([]),base([(1260131,37.02)])]),decimales=3)
        cs=[r['auditoria']['certificaciones'] for r in s['revisiones']]
        self.assertEqual([x['estado'] for x in cs],['sin_cabecera','sin_periodos','conciliada'])
        self.assertIsNone(cs[0]['periodos'])
        self.assertEqual(cs[1]['periodos'],())
    def test_variante_pendiente_conserva_otros_resultados(self):
        b=base();b[b'DG_DATCERTIF']=b'\xff\xff\x99\0'
        r=auditar_estado_nativo({k:(v,b'') for k,v in b.items()},decimales=3)
        self.assertEqual(r['certificaciones']['estado'],'pendiente')
        self.assertEqual(r['economia']['estado'],'leida')
        self.assertEqual(len(r['vinculos']['vinculadas']),1)
    def test_v5(self):
        b={b'DG_DATCERTIF':cabecera([10]),b'MEDCER00000001':medcer(3,[1]),
           b'IC01':concepto(b'MEDCER00000001'),b'ICP1':bytes(1)}
        r=auditar_estado_nativo({k:(v,b'') for k,v in b.items()},decimales=3)
        self.assertEqual(r['certificaciones']['estado'],'conciliada')
        self.assertEqual(r['certificaciones']['datos']['diferencias'],(D(0),))
        self.assertEqual(r['economia']['estado'],'ausente')

    def test_familias_simultaneas_no_generalizadas(self):
        b=base([(1260131,37.02)])
        b[b'MEDCER00000001']=medcer(3,[1])
        r=auditar_estado_nativo({k:(v,b'') for k,v in b.items()},decimales=3)
        self.assertEqual(r['certificaciones']['estado'],'pendiente')
        self.assertEqual(len(r['vinculos']['vinculadas']),1)
