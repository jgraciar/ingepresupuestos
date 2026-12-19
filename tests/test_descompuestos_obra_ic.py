# SPDX-License-Identifier: GPL-3.0-or-later
import struct
import unittest
from decimal import Decimal as D
from core.certificacion_nativa_v6 import VarianteNoContrastada
from core.descompuestos_obra_ic import leer_concepto_economico_ic, contrastar_descompuestos_obra
from core.auditoria_obra_nativa import auditar_estado_nativo
from test_contraste_certificacion_v17 import texto
from test_contraste_presupuesto_ic17 import muestra,bc3


def cab(t,v=17,u=b''):
    return struct.pack('<II',v,0)+texto(u)+bytes((0,t,0,0,0,1,0))+texto(b'')+texto(b'')


def recurso(t,p,v=17,u=b''):
    return cab(t,v,u)+bytes(5)+struct.pack('<3d',*p)+bytes(23)


def linea(h,q,t=0,bases=None,v=17):
    f=bytearray(43 if v==17 else 42)
    struct.pack_into('<H3d',f,2,t,*q)
    if bases is not None:f[-1]=1
    return bytes((int(v==17),))+texto(h)+f+(struct.pack('<3d',*bases) if bases is not None else b'')


def compuesto(v=17,p=(2.06,0,0),base=2.02,aux=b'opA',hijo=b'R1',etiqueta=None):
    h=bytearray(34);struct.pack_into('<3d',h,5,*p);struct.pack_into('<I',h,30,4)
    ext=struct.pack('<I',int(etiqueta is not None))
    if etiqueta is not None:ext+=b'\0\1'+texto(etiqueta)
    pie=b'\1\1'+bytes(15) if v==16 else bytes(5)
    pie+=b'\1'+struct.pack('<I',1)+texto(aux) if aux is not None else b'\0'
    return (cab(2,v)+h+texto(b'alias')+ext+struct.pack('<I',3)+
            linea(hijo,(.5,0,0),v=v)+linea(b'R2',(.5,0,0),v=v)+
            linea(b'%',(.02,0,0),64,(base,0,0),v=v)+pie+bytes(2))


def registros(v=17,**kw):
    r=muestra(q=1,precio=2.06,ci=0,importe=2.06)
    r.update({b'ICPART':compuesto(v,**kw),b'ICR1':recurso(16,(2.01,0,0),v),
              b'ICR2':recurso(48,(2.01,0,0),v),b'IC%':recurso(64,(0,0,0),v,b'%'),
              b'ICopA':recurso(112,(0,0,0),v)})
    return r


P={'filas':[{'partida':b'ICPART'}],'capitulos':[{'codigo':b'IC\x01'},{'codigo':b'IC01'}]}


def externo():
    b=bc3(importe=2.06,q=1,precio=2.06,ci=0)
    for c in b['conceptos'].values():c['tipo']=0
    b['conceptos'].update({'R1':{'precio':2.01,'tipo':1},'R2':{'precio':2.01,'tipo':3},
                          '%':{'precio':0,'tipo':4},'opA':{'precio':0,'tipo':7}})
    b['descomp']['PART']=[('R1',1,.5,[]),('R2',1,.5,[]),('%',1,.02,[]),('opA',1,1,[])]
    return b


class TestDescompuestosObraIC(unittest.TestCase):
    def test_versiones_y_redondeo(self):
        for v in (16,17):
            with self.subTest(v=v):
                x=contrastar_descompuestos_obra(registros(v),presupuesto=P)
                d=x['descompuestos'][b'ICPART']
                self.assertEqual(x['estado'],'conciliado_principal')
                self.assertEqual(d['calculados_por_linea'][0],D('2.06'))
                self.assertEqual(d['calculados_redondeo_final'][0],D('2.05'))
                self.assertEqual(d['complementos'],(b'ICopA',))
                self.assertEqual(d['estado_estructuras'],('conciliado','sin_magnitud','sin_magnitud'))
                self.assertEqual(d['filas'][2]['bases_porcentaje'][0],D('2.02'))
                self.assertEqual(x['diferencias_bases'],())
                self.assertFalse(x['importacion_autorizada'])

    def test_alias_etiqueta_y_cola(self):
        b=compuesto(etiqueta=b'FSC')
        x=leer_concepto_economico_ic(b'ICPART',b)
        self.assertEqual((x.alias,x.etiqueta,x.cola_no_interpretada,x.registro),
                         (b'alias',b'FSC',bytes(2),b))

    def test_base_no_reconciliada(self):
        x=contrastar_descompuestos_obra(registros(base=2),presupuesto=P)
        self.assertEqual(x['estado'],'diferencia')
        self.assertEqual(x['diferencias_bases'],((b'ICPART',b'IC%',0,D('-.02')),))

    def test_alternativa_no_inventada(self):
        x=contrastar_descompuestos_obra(registros(p=(2.06,99,0)),presupuesto=P)
        self.assertEqual(x['estado'],'conciliado_principal')
        self.assertEqual(x['descompuestos'][b'ICPART']['diferencias'],(0,99,0))
        self.assertEqual(x['descompuestos'][b'ICPART']['estado_estructuras'],
                         ('conciliado','precio_sin_rendimientos','sin_magnitud'))

    def test_hijo_ausente_ciclo_y_complemento(self):
        for r in (registros(hijo=b'FALTA'),registros(hijo=b'PART'),registros(aux=b'auNO')):
            with self.assertRaises(VarianteNoContrastada):
                contrastar_descompuestos_obra(r,presupuesto=P)

    def test_variante_truncada(self):
        with self.assertRaises(VarianteNoContrastada):
            leer_concepto_economico_ic(b'ICPART',compuesto()[:-2])

    def test_contraste_bc3(self):
        b=externo()
        x=contrastar_descompuestos_obra(registros(),presupuesto=P,bc3=b)['contraste_bc3']
        self.assertEqual((x['conceptos_comparados'],x['lineas_economicas_comparadas'],
                          x['complementos_comparados']),(7,3,1))
        self.assertEqual(x['diferencias'],())
        b['conceptos']['R1']['tipo']=3
        b['descomp']['PART'][0]=('R1',1,.4,[])
        x=contrastar_descompuestos_obra(registros(),presupuesto=P,bc3=b)['contraste_bc3']
        self.assertEqual({d[1] for d in x['diferencias']},{'tipo','rendimiento'})

    def test_referencia_externa_ausente(self):
        b=externo();del b['conceptos']['opA'];b['descomp']['PART'].pop()
        x=contrastar_descompuestos_obra(registros(),presupuesto=P,bc3=b)['contraste_bc3']
        self.assertEqual(x['ausentes_bc3'],('opA',))
        self.assertEqual(x['diferencias'][0][1],'relaciones')

    def test_integrado(self):
        r=registros()
        x=auditar_estado_nativo({k:(v,b'') for k,v in r.items()},decimales=3,bc3=externo())
        self.assertEqual(x['descompuestos_obra']['estado'],'conciliado_principal')
        self.assertEqual(x['descompuestos_obra']['contraste_bc3']['diferencias'],())
        self.assertFalse(x['importacion_autorizada'])
        r[b'ICPART']=compuesto()[:-2]
        x=auditar_estado_nativo({k:(v,b'') for k,v in r.items()},decimales=3)
        self.assertEqual(x['descompuestos_obra']['estado'],'pendiente')
        self.assertNotEqual(x['presupuesto']['estado'],'pendiente')
