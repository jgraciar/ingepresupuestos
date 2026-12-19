# SPDX-License-Identifier: GPL-3.0-or-later
import struct
import unittest
from datetime import date
from core.certificacion_nativa_v6 import VarianteNoContrastada
from core.descompuestos_obra_ic import leer_concepto_economico_ic
from core.catalogo_ic17 import leer_concepto_catalogo_ic17
from core.documentos_conceptos_ic import leer_documento_concepto_ic, auditar_documentos_conceptos_ic
from core.auditoria_obra_nativa import auditar_estado_nativo
from test_descompuestos_obra_ic import compuesto, registros
from test_contraste_certificacion_v17 import texto


def recursos(v=17,fecha=1240712,alias=b'ORIG',nota=b'Importe\r\n20,10',ref=b'REF',extension=False,ids=(7,8)):
    h=(struct.pack('<II',v,len(ids))+b''.join(struct.pack('<I',i) for i in ids)+
       texto(b'm\xb2')+bytes((0,48,0,0,0,1,0))+texto(b'Pe\xf1a')+texto(b'Texto\r\ncontinuado'))
    p=struct.pack('<I',fecha)+b'\0'+struct.pack('<3d',15,30,40)+bytes(5)+texto(alias)
    if v==16:
        p+=bytes(12)+b'\1\1\0\0\0\2\0Si\0\0' if extension else bytes(15)
    else:
        p+=bytes(9)+texto(nota)+bytes(3)
        p+=(b'\1'+texto(ref) if ref else b'\0')+b'\0'
    return h+p


def pie(v):
    b=b'\1'+(b'\0' if v==16 else b'')+texto(b'GBD010b')
    if v==17:b+=b'\1\1'+texto(b'GBD010')
    b+=b'\1'+bytes(5)+struct.pack('<I',2)
    for name,val in ((b'grupo A',(0,1,500)),(b'grupo B',(2,0))):
        b+=b'\0'+texto(name)+b'\0'+struct.pack('<I',len(val))+struct.pack('<'+'I'*len(val),*val)
    return b+(bytes(5) if v==17 else b'')


def doc(b,k=b'ICR'):
    return leer_documento_concepto_ic(k,leer_concepto_economico_ic(k,b))


class TestDocumentosConceptosIC(unittest.TestCase):
    def test_fecha_y_textos_cp1252_sin_perdida(self):
        b=recursos();d=doc(b)
        self.assertEqual((d.fecha,d.fecha_original),(date(2024,7,12),1240712))
        self.assertEqual((d.unidad,d.resumen,d.descripcion),('m²','Peña','Texto\r\ncontinuado'))
        self.assertEqual(d.identificadores,(7,8))
        self.assertEqual(d.registro,b)
        self.assertFalse(d.grupos)

    def test_fecha_nula_e_invalida(self):
        self.assertIsNone(doc(recursos(fecha=0)).fecha)
        with self.assertRaises(VarianteNoContrastada):doc(recursos(fecha=1230231))

    def test_alias_nota_y_referencia_independientes(self):
        d=doc(recursos())
        self.assertEqual((d.referencia_cabecera,d.nota,d.referencia_1),('ORIG','Importe\r\n20,10','REF'))
        self.assertEqual(d.codigo,b'ICR')
        self.assertEqual(d.estado_pie,'leido')

    def test_extension_historica_no_es_nota(self):
        d=doc(recursos(v=16,extension=True,alias=b''))
        self.assertEqual(d.estado_pie,'extension_historica_preservada')
        self.assertEqual(d.texto_extension_historica,'Si')
        self.assertIsNone(d.nota)
        self.assertIsNone(d.referencia_1)

    def test_grupos_de_partida_v16_v17(self):
        for v in (16,17):
            with self.subTest(v=v):
                b=compuesto(v)[:-2]+pie(v)
                d=doc(b,b'ICPART')
                self.assertEqual(d.referencia_1,'GBD010b')
                self.assertEqual(d.referencia_2,'GBD010' if v==17 else None)
                self.assertEqual(d.referencia_cabecera,'alias')
                self.assertEqual([(g.nombre,g.valores) for g in d.grupos],
                                 [('grupo A',(0,1,500)),('grupo B',(2,0))])
                self.assertEqual(d.pie_original,pie(v))
                self.assertEqual(d.registro,b)

    def test_rechaza_pie_desconocido(self):
        for b in (compuesto()[:-2]+pie(17)[:-1],recursos()[:-1]+b'\1',
                  recursos(v=16,extension=True)[:-1]+b'\1'):
            with self.subTest(b=b[-20:]):
                with self.assertRaises(VarianteNoContrastada):doc(b)

    def test_catalogo_recurso_con_nota(self):
        # El catálogo conserva el precio único y sus metadatos de recurso.
        # Longitud de cola de recurso tipo 48 = 59 en este caso.
        b=recursos(alias=b'ORIG123',nota=b'',ref=b'',ids=())
        c=leer_concepto_catalogo_ic17(b'ICR',b)
        d=leer_documento_concepto_ic(b'ICR',c,es_catalogo=True)
        self.assertEqual(d.referencia_cabecera,'ORIG123')
        self.assertEqual(d.fecha,date(2024,7,12))

    def test_contraste_documental_no_modifica_original(self):
        b=recursos();c=leer_concepto_economico_ic(b'ICR',b)
        bc={'raiz':'RAIZ','conceptos':{'R':{'unidad':'m²','resumen':'Peña','fecha':'120724'}},
            'textos':{'R':'Texto continuado'}}
        x=auditar_documentos_conceptos_ic(descompuestos={'conceptos':{b'ICR':c}},catalogo={},bc3=bc)
        self.assertEqual(x['contraste_bc3']['diferencias'],())
        self.assertEqual(x['contraste_bc3']['fechas_coincidentes'],1)
        self.assertEqual(x['documentos'][b'ICR'].descripcion,'Texto\r\ncontinuado')
        bc['conceptos']['R']['fecha']='130724'
        x=auditar_documentos_conceptos_ic(descompuestos={'conceptos':{b'ICR':c}},catalogo={},bc3=bc)
        self.assertEqual(x['contraste_bc3']['diferencias'][0][1],'fecha')

    def test_auditoria_integrada_conserva_economia_si_falla_documento(self):
        r=registros()
        r[b'ICPART']=compuesto()[:-2]+pie(17)
        x=auditar_estado_nativo({k:(v,b'') for k,v in r.items()},decimales=3)
        self.assertEqual(x['documentos_conceptos_ic']['estado'],'leido')
        self.assertEqual(x['documentos_conceptos_ic']['grupos'],2)
        r[b'ICPART']=compuesto()[:-2]+pie(17)[:-1]
        x=auditar_estado_nativo({k:(v,b'') for k,v in r.items()},decimales=3)
        self.assertEqual(x['documentos_conceptos_ic']['estado'],'pendiente')
        self.assertEqual(x['descompuestos_obra']['estado'],'conciliado_principal')
        self.assertIn(b'ICPART',x['documentos_conceptos_ic']['pendientes'])
