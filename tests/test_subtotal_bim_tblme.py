# SPDX-License-Identifier: GPL-3.0-or-later
import struct
import unittest
from decimal import Decimal as D
from core.certificacion_nativa_v6 import VarianteNoContrastada
from core.mediciones_tblme import leer_tblme, calcular_tblme, auditar_tablas_medicion
from core.subtotal_bim_tblme import reconstruir_subtotal_bim
from test_mediciones_tblme import tabla, texto, numerica, s
from test_certificacion_nativa_v6 import medicion


def extension(enlace=b'', extra=b''):
    return struct.pack('<H',2000)+s(enlace)+extra


def pareja(expr=b'B+(0.52/3)', enlace_deduccion=b'1002;2000', factor=2):
    grupo=b'grupo:1000'
    cuerpo=[texto(11,10,b'Nivel',ext=extension(extra=b'\0'))]
    f=texto(11,3,expr+b'\t\tGrupo',ext=extension(grupo,b'\2\0'))
    g=texto(11,1,b'\tGrupo',ext=extension(grupo,b'\2\0'))
    nueva=[f]+cuerpo
    base=[g]+cuerpo
    for area,enlace in ((10,b'1001'),(20,b'1002')):
        nueva.append(numerica(11,5,0x0203,(1,area),expr+b'\t',extra=extension(enlace)))
        base.append(numerica(11,0,3,(1,area),extra=extension(enlace)))
    separador=b'\x09\0\0\x80'+s(b'Deducciones')+s(b'')+extension(extra=b'\2\0')+b'\xff\0'
    ded=numerica(11,0,0x8003,(-1,2),b'Hueco',extra=extension(enlace_deduccion))
    nueva.extend([separador,ded,numerica(11,2,8,(factor,),extra=extension())])
    base.extend([separador,ded,texto(11,2,ext=extension())])
    return tabla(11,nueva),tabla(11,base)


def muestras(total=56.346):
    b,a=pareja()
    k1,k2=b'TBLME_00000001',b'TBLME_00000002'
    def m(k,c):
        bruto=bytearray(medicion(5,cantidad=0,ref=k))
        struct.pack_into('<d',bruto,10,c)
        return bytes(bruto)
    return {k1:(b,b''),k2:(a,b''),
            b'MEDIC_00000001':(m(k1,total),b''),
            b'MEDIC_00000002':(m(k2,28),b'')}


class TestSubtotalBim(unittest.TestCase):
    def test_formula_y_deduccion(self):
        b,a=map(leer_tblme,pareja())
        f=reconstruir_subtotal_bim(b,a,decimales=3)
        self.assertEqual(f['subtotal_base'],D(28))
        self.assertEqual(f['subtotal_formula'],D('28.173'))
        self.assertEqual(f['parciales'][-1]['parcial_formula'],D('-2.173'))
        self.assertEqual(f['cantidad_calculada'],D('56.346'))
        self.assertTrue(f['regla_inferida'])
        self.assertFalse(f['importacion_autorizada'])
        # El lector estricto sigue rechazando la semántica general no probada.
        with self.assertRaises(VarianteNoContrastada):
            calcular_tblme(b,{},{},decimales=3)

    def test_no_otras_variables_ni_geometria_inconexa(self):
        for datos in (pareja(expr=b'A*B'),pareja(enlace_deduccion=b'9999;2000')):
            with self.assertRaises(VarianteNoContrastada):
                reconstruir_subtotal_bim(*map(leer_tblme,datos),decimales=3)

    def test_distingue_conciliacion_inferida(self):
        a=auditar_tablas_medicion(muestras(),decimales=3)
        f=a['puestos'][0]
        self.assertEqual(f['estado'],'conciliada_formula_inferida')
        self.assertEqual(f['diferencia'],0)
        self.assertEqual(f['tabla_contraste'],b'TBLME_00000002')
        self.assertEqual(a['puestos'][1]['estado'],'conciliada')

    def test_no_fuerza_total_a_cuadrar(self):
        a=auditar_tablas_medicion(muestras(22),decimales=3)
        f=a['puestos'][0]
        self.assertEqual(f['estado'],'diferencia_formula_inferida')
        self.assertEqual(f['cantidad_nativa'],D(22))
        self.assertEqual(f['cantidad_calculada'],D('56.346'))

    def test_sin_tabla_base_conciliada(self):
        r=muestras();r.pop(b'MEDIC_00000002')
        a=auditar_tablas_medicion(r,decimales=3)
        self.assertEqual(a['puestos'][0]['estado'],'pendiente')

    def test_ambiguedad_contraparte(self):
        r=muestras();k=b'TBLME_00000003'
        r[k]=r[b'TBLME_00000002']
        m=r[b'MEDIC_00000002'][0].replace(b'TBLME_00000002',k)
        r[b'MEDIC_00000003']=(m,b'')
        a=auditar_tablas_medicion(r,decimales=3)
        self.assertEqual(a['puestos'][0]['estado'],'pendiente')
