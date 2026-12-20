# SPDX-License-Identifier: GPL-3.0-or-later
import unittest
from dataclasses import replace
from decimal import Decimal as D
from types import SimpleNamespace as S
from core.contraste_fases_pzh import contrastar_fases_y_mediciones, contrastar_mediciones_iguales, _igual
from core.auditoria_patrones_presto import RegistroFasePZH
from core.mediciones_pzh import MedicionPZH, MedicionPZHAuditada


def f(n,**v):
    return RegistroFasePZH(b'CAP',b'PART',n,n-1,n-1,
                          tuple((int(k[1:]),D(x) if k!='t1' else int(x)) for k,x in v.items()),False)


def m(n,q):
    return S(padre=b'CAP',hijo=b'PART',fase=n,parcial=D(q) if q is not None else None)


def p(q,n=1,ref=None):
    return S(medicion=m(n,q),referencia=ref)


def r(q=None,marca=525):
    return S(padre=b'CAP',hijo=b'PART',campos={1:marca,15:D(q) if q is not None else None})


class ContrasteFasesPZHTest(unittest.TestCase):
    def auditar(self,fs,ms,cs,rs,gs=()):
        return contrastar_fases_y_mediciones(fs,ms,cs,gs,rs)

    def test_acumulado_y_correccion_negativa(self):
        fases=[f(1,t1=1,t2='2',t7='2'),f(2,t1=2,t3='5',t7='2',t8='5'),
               f(3,t7='2',t8='5'),f(4,t1=2,t3='-1',t7='2',t8='4')]
        a=self.auditar(fases,[p('2')],[m(2,'5'),m(4,'-1')],[r('4',541)])
        self.assertEqual(a['conteos']['campo8_acumulado_desde_lineas_coincide'],4)
        self.assertEqual(a['conteos']['campo3_cantidad_periodo_coincide'],4)
        self.assertEqual(a['conteos']['relacion_cantidad15_cert_acumulada_coincide'],1)
        self.assertEqual([x['cantidad_lineas'] for x in a['eventos_certificacion']],['5','-1'])
        self.assertFalse(a['importacion_autorizada'])

    def test_linea_vacia_no_es_cero(self):
        fs=[f(1,t1=3,t2='2',t7='2'),f(2,t7='2')]
        a=self.auditar(fs,[p('2')],[m(1,None)],[r()])
        self.assertEqual(a['conteos']['mascara_lineas_coincide'],2)
        self.assertEqual(a['conteos']['grupos_certificacion_sin_cantidad'],1)
        self.assertEqual(a['conteos']['campo8_acumulado_desde_lineas_coincide'],2)
        self.assertEqual(a['eventos_certificacion'],[])
        # Un cero registrado es numérico y no puede igualar ausencia.
        a=self.auditar(fs,[p('2')],[m(1,'0')],[r()])
        self.assertEqual(a['conteos']['campo3_cantidad_periodo_difiere'],1)
        self.assertEqual(a['conteos']['campo8_acumulado_desde_lineas_difiere'],2)

    def test_precision_mixta(self):
        fs=[f(1,t1=1,t2='68.646',t7='68.65')]
        a=self.auditar(fs,[p('51'),p('17.646')],[],[r()])
        self.assertEqual(a['precision_campo2'],{'por_linea_3':1})
        fs=[f(1,t1=1,t2='68.65',t7='68.65')]
        a=self.auditar(fs,[p('51'),p('17.646')],[],[r()])
        self.assertEqual(a['precision_campo2'],{'por_linea_2':1})
        self.assertTrue(_igual(D('552.5100000000001'),D('552.51')))
        self.assertFalse(_igual(D('1000000000000000.1'),D('1000000000000000')))

    def test_discrepancia_sin_arreglo(self):
        fs=[f(1,t1=1,t2='181.44',t7='181.44')]
        a=self.auditar(fs,[p('18.72'),p('68'),p('76')],[],[r()])
        self.assertEqual(a['conteos']['campo2_medicion_no_conciliado'],1)
        self.assertEqual(a['discrepancias_campo2'][0]['mediciones']['por_linea_2'],'162.72')
        self.assertEqual(a['conteos']['campo7_acumulado_campo2_coincide'],1)

    def test_identidad_y_referencia(self):
        fs=[f(1,t1=1,t2='3.00',t7='3')]
        a=self.auditar(fs,[p('1',ref=(b'A',b'B'))],[m(2,'1')],[r()])
        self.assertEqual(a['conteos']['certificaciones_sin_fase'],1)
        self.assertEqual(a['conteos']['campo2_medicion_no_conciliado'],1)
        a=self.auditar(fs,[p('1',ref=(b'A',b'B'))],[],[r()],
                      [S(padre=b'CAP',hijo=b'PART',estado='conciliado_a_precision',
                         suma_parciales_redondeados=D('3'))])
        self.assertEqual(a['precision_campo2'],{'referencia_a_2':1})
        with self.assertRaises(ValueError):
            self.auditar(fs+fs,[p('3')],[],[r()])

    def test_igual_dimension_distinta_precision(self):
        a=f(1,t1=1,t2='17.646',t7='17.65')
        b=replace(f(1,t1=1,t2='17.65',t7='17.65'),hijo=b'PART2')
        m=MedicionPZH(b'CAP',b'PART',1,b'',D(1),D('3.46'),D('1.7'),D(3))
        ms=[MedicionPZHAuditada(m,0),MedicionPZHAuditada(replace(m,hijo=b'PART2'),0)]
        res=contrastar_mediciones_iguales([a,b],ms)
        self.assertEqual(len(res),1)
        self.assertEqual([x['campo2'] for x in res[0]],['17.646','17.65'])
        ms[1]=MedicionPZHAuditada(replace(m,hijo=b'PART2',comentario=b'Otro'),0)
        self.assertEqual(contrastar_mediciones_iguales([a,b],ms),[])

    def test_no_confundir_acumulado_y_periodo(self):
        fs=[f(1,t1=1,t2='2',t7='2'),f(2,t1=2,t3='5',t7='2',t8='5'),
            f(3,t3='5',t7='2',t8='10')]
        a=self.auditar(fs,[p('2')],[m(2,'5')],[r('5',541)])
        self.assertEqual(a['conteos']['campo3_cantidad_periodo_difiere'],1)
        self.assertEqual(a['conteos']['campo8_acumulado_desde_lineas_difiere'],1)


if __name__=='__main__':
    unittest.main()
