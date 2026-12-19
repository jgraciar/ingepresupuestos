# SPDX-License-Identifier: GPL-3.0-or-later
import struct
import unittest
from core.certificacion_nativa_v6 import VarianteNoContrastada
from core.indice_relaciones_ic import leer_indice_relaciones_ic, contrastar_indice_relaciones_ic
from core.auditoria_obra_nativa import auditar_estado_nativo
from test_descompuestos_obra_ic import registros
from test_catalogo_ic17 import muestra as catalogo


def lista(rs):
    return b'\xff'*4+b'\0'+struct.pack('<I',len(rs))+b''.join(bytes((len(r),))+r for r in rs)


def idx(ps,hs,cola=b''):
    return lista(ps)+lista(hs)+cola


def con_indices(r,h):
    return {k:(v,idx([p for p,cs in h.items() if k in cs],h[k]) if k in h else b'')
            for k,v in r.items()}


G={b'IC\x01':(b'IC01',),b'IC01':(b'ICPART',),b'ICPART':(b'ICR1',b'ICR2',b'IC%',b'ICopA'),
   b'ICR1':(),b'ICR2':(),b'IC%':(),b'ICopA':()}


class TestIndiceRelacionesIC(unittest.TestCase):
    def test_prefijo_y_cola_no_activa(self):
        b=idx([b'IC\x01'],[b'ICR1',b'ICR2'],bytes(5)+idx([b'ICFALSO'],[]))
        i=leer_indice_relaciones_ic(b)
        self.assertEqual(i.padres,(b'IC\x01',))
        self.assertEqual(i.hijos,(b'ICR1',b'ICR2'))
        self.assertEqual(i.cola_no_interpretada,bytes(5)+idx([b'ICFALSO'],[]))
        self.assertEqual(i.registro,b)

    def test_indice_obra_todos(self):
        r=con_indices(registros(),G)
        x=auditar_estado_nativo(r,decimales=3)['indice_relaciones_ic']
        self.assertEqual((x['estado'],x['conceptos'],x['indices_leidos'],x['relaciones']),
                         ('conciliado',7,7,6))
        self.assertFalse(x['importacion_autorizada'])

    def test_catalogo_con_recursos_compartidos(self):
        h={b'IC\x01':(b'IC01',),b'IC01':(b'ICPART',b'ICR2',b'ICR1'),
           b'ICPART':(b'ICR1',b'ICR2'),b'ICR1':(),b'ICR2':()}
        r=con_indices(catalogo(),h)
        x=auditar_estado_nativo(r,decimales=3)['indice_relaciones_ic']
        self.assertEqual((x['estado'],x['relaciones']),('conciliado',6))
        self.assertEqual(set(x['indices'][b'ICR1'].padres),{b'IC01',b'ICPART'})

    def test_ausencia_aislada_y_con_relaciones(self):
        r=con_indices(registros(),G)
        r[b'ICR1']=(r[b'ICR1'][0],b'')
        r[b'ICAISLADO']=(b'',b'')
        h=dict(G);h[b'ICAISLADO']=()
        x=contrastar_indice_relaciones_ic(r,h)
        self.assertEqual(x['estado'],'diferencia')
        self.assertEqual(x['aislados_sin_indice'],(b'ICAISLADO',))
        self.assertEqual(x['ausentes_con_relaciones'],(b'ICR1',))

    def test_diferencias_en_ambos_sentidos(self):
        r=con_indices(registros(),G)
        r[b'ICPART']=(r[b'ICPART'][0],idx([b'ICFALSO'],[b'ICR1',b'ICR2',b'IC%',b'ICFALSO']))
        x=contrastar_indice_relaciones_ic(r,G)
        self.assertEqual(x['diferencias'][b'ICPART'],{'padres_ausentes':(b'IC01',),
             'padres_sobrantes':(b'ICFALSO',),'hijos_ausentes':(b'ICopA',),'hijos_sobrantes':(b'ICFALSO',)})

    def test_orden_no_es_identidad(self):
        r=con_indices(registros(),G)
        r[b'ICPART']=(r[b'ICPART'][0],idx([b'IC01'],list(reversed(G[b'ICPART']))))
        self.assertEqual(contrastar_indice_relaciones_ic(r,G)['estado'],'conciliado')

    def test_truncados_duplicados_y_no_ic(self):
        for b in (idx([b'IC01'],[])[:-1],idx([b'IC01']*2,[]),idx([], [b'NOx']),
                  idx([], [b'IC\0']),b'\xff'*4+b'\0'+struct.pack('<I',999999)):
            with self.subTest(b=b):
                with self.assertRaises(VarianteNoContrastada):leer_indice_relaciones_ic(b)

    def test_indice_invalido_no_elimina_economia(self):
        r=con_indices(registros(),G);r[b'ICPART']=(r[b'ICPART'][0],b'\0')
        x=auditar_estado_nativo(r,decimales=3)
        self.assertEqual(x['indice_relaciones_ic']['estado'],'pendiente')
        self.assertEqual(x['descompuestos_obra']['estado'],'conciliado_principal')
