# SPDX-License-Identifier: GPL-3.0-or-later
import struct
import unittest
from decimal import Decimal as D
from core.mediciones_tblme import (
    leer_tblme, leer_rflmed_v11, leer_enlaces_tblme, calcular_tblme,
    auditar_tablas_medicion,
)
from core.certificacion_nativa_v6 import VarianteNoContrastada
from test_certificacion_nativa_v6 import medicion


def s(b):
    return struct.pack('<H',len(b))+b


def fin(v):
    return {4:b'',5:b'\xff',11:b'\xff\0'}[v]


def tabla(v, filas, grupos=(), inicio=True):
    return (b'\xff\xff'+struct.pack('<HHI',v,1,len(grupos))+
            b''.join(s(k)+struct.pack('<d',x) for k,x in grupos)+
            struct.pack('<I',len(filas))+(b'\1\0\0' if inicio else b'')+
            b''.join(filas))


def dims(m,valores):
    return bytes((len(valores),))+struct.pack('<H',m)+struct.pack('<'+'d'*len(valores),*valores)+b'\xff'*(4*len(valores))


def numerica(v,t,m,vals,texto=b'',com=b'',extra=b'\0\0'):
    return bytes((t,))+dims(m,vals)+s(texto)+s(com)+extra+fin(v)


def texto(v,t,txt=b'',com=b'',ext=b'\0\0'):
    return bytes((t,))+(b'\0'*3 if t in (2,4,9,10) else b'')+s(txt)+s(com)+ext+fin(v)


def enlace(v,k):
    return texto(v,4,k)


class TestTblme(unittest.TestCase):
    def test_dimensiones_ausentes_redondeo_y_subtotal(self):
        b=tabla(5,[texto(5,1,b'Cabecera'),numerica(5,0,3,(1,.0055)),
                    numerica(5,0,3,(1,.0055)),texto(5,2)])
        t=leer_tblme(b)
        self.assertEqual(t.filas[1].dimensiones,(D(1),D('.0055'),None,None))
        self.assertEqual(t.filas[1].identificadores,(0xffffffff,0xffffffff))
        self.assertEqual(calcular_tblme(t,{},{},decimales=3),D('.012'))
        self.assertEqual(t.registro,b)
        self.assertFalse(t.importacion_autorizada)
    def test_v11_formula_y_deduccion(self):
        f=tabla(11,[texto(11,1,b'Encabezado'),
                    numerica(11,5,0x0207,(8,.799,2.85),b'(A*B*C)/4\tSoporte'),
                    numerica(11,5,0x8203,(-1,.52),b'\t'),
                    texto(11,2)])
        t=leer_tblme(f)
        self.assertEqual(calcular_tblme(t,{},{},decimales=3),D('4.034'))
    def test_formula_no_ejecutable(self):
        for expr in (b'__import__("os")',b'A.__class__',b'A**9',b'B/0'):
            t=leer_tblme(tabla(11,[numerica(11,5,0x0203,(1,2),expr+b'\t')]))
            with self.assertRaises(VarianteNoContrastada):
                calcular_tblme(t,{},{},decimales=3)
    def test_factor_final_y_secciones(self):
        b=tabla(5,[texto(5,1,b'A'),numerica(5,0,3,(2,3)),texto(5,2),
                    b'\1\0\0'+texto(5,0,b'B'),numerica(5,0,3,(1,4)),
                    texto(5,2),numerica(5,3,1,(1.2,),b'Coeficiente')])
        t=leer_tblme(b)
        self.assertTrue(t.filas[3].inicio_seccion)
        self.assertEqual(calcular_tblme(t,{},{},decimales=3),D(12))
    def test_referencia_v4_y_linea_compartida(self):
        k=b'TBLMED       1';r=b'RFLMED00000000'
        f=struct.pack('<H',11)+dims(11,(1,273.48,2.65))+s(b'Suelo')+s(b'')+b'\0\0\xff\0'
        compartida=leer_rflmed_v11(f)
        t=leer_tblme(tabla(11,[texto(11,1),b'\x06'+s(r),texto(11,2)]))
        v4=leer_tblme(tabla(4,[enlace(4,k)],inicio=False))
        self.assertEqual(calcular_tblme(v4,{k:t},{r:compartida},decimales=3),D('724.722'))
        with self.assertRaises(VarianteNoContrastada):calcular_tblme(v4,{k:v4},{},decimales=3)
        with self.assertRaises(VarianteNoContrastada):calcular_tblme(v4,{},{},decimales=3)
    def test_no_inventa_subtotal_con_valor(self):
        t=leer_tblme(tabla(11,[numerica(11,0,3,(1,10)),numerica(11,2,8,(2,))]))
        with self.assertRaises(VarianteNoContrastada):calcular_tblme(t,{},{},decimales=3)
    def test_enlaces_secundarios(self):
        k=b'TBLME_00000001'
        x=b'\xff'*4+b'\0'+struct.pack('<I',1)+bytes((len(k),))+k
        y=b'\xff'*4+bytes(5)
        self.assertEqual(leer_enlaces_tblme(x+y),((k,),()))
        for b in (x+y[:-1],x+x+b'\0'):
            with self.assertRaises(VarianteNoContrastada):leer_enlaces_tblme(b)
    def test_truncamientos_y_version(self):
        b=tabla(11,[texto(11,1,b'Encabezado'),numerica(11,0,3,(1,2)),texto(11,2)])
        for p in (b[:-1],b[:10],b[:2]+b'\x0c\0'+b[4:],b+b'\0'):
            with self.assertRaises(VarianteNoContrastada):leer_tblme(p)
    def test_auditoria_cantidades_y_configuracion(self):
        k=b'TBLME_00000001'
        t=tabla(11,[numerica(11,0,3,(1,4)),texto(11,2)])
        m=medicion(n=6,cantidad=4,ref=k)
        # El registro de prueba contiene la tabla en su primer puesto,
        # cuya cantidad es cero; la diferencia no se oculta.
        a=auditar_tablas_medicion({k:(t,b''),b'MEDIC_00000001':(m,b''),
                                  b'MEDIC_00000001_CFG':(b'\0',b'')},decimales=3)
        self.assertEqual(a['puestos'][0]['estado'],'diferencia')
        self.assertEqual(a['puestos'][0]['cantidad_nativa'],D(0))
        self.assertEqual(a['puestos'][0]['diferencia'],D(4))
        self.assertEqual(a['configuraciones_medicion'],(b'MEDIC_00000001_CFG',))
        self.assertFalse(a['importacion_autorizada'])
