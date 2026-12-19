# SPDX-License-Identifier: GPL-3.0-or-later
import struct
import unittest
from decimal import Decimal as D
from core.certificacion_nativa_v6 import VarianteNoContrastada
from core.presupuesto_historico_mixto import (
    leer_capitulo_historico, leer_partida_v16, contrastar_presupuesto_historico,
)
from core.auditoria_obra_nativa import auditar_estado_nativo
from test_contraste_certificacion_v17 import texto,cabecera
from test_economia_nativa_v24 import datos
from test_certificacion_historica_mixta import medcer


def partida(p=10,p2=20,p3=0):
    return (struct.pack('<II',16,0)+texto(b'm')+bytes.fromhex('00020000060100')+
            texto(b'Partida')+texto(b'')+bytes(5)+struct.pack('<3d',p,p2,p3))


def relacion(hijo,q,ref=None,extra=False,q_alt=None,aux=None):
    f=bytearray(53);f[2]=0x23 if ref else 0x29
    struct.pack_into('<4d',f,6,1,q,q if q_alt is None else q_alt,0)
    f[-1]=bool(ref)
    if ref:
        post=(b'\1'+bytes(3)+struct.pack('<d',q if aux is None else aux)+b'\1'+texto(ref)+bytes(2))
    else:post=bytes(1)
    extension=b'\1'+struct.pack('<3d',1,0,0) if ref or extra else b'\0'
    return b'\1'+texto(hijo)+f+post+bytes(1)+extension


def cap(tipo,p,p2,rs,etiqueta=None,pie=bytes(8)):
    h=bytearray(48);struct.pack_into('<3d',h,5,p,p2,0)
    if etiqueta:h[44:48]=b'\1\0\0\0'
    extra=b'\0\1'+texto(etiqueta) if etiqueta else b''
    return cabecera(tipo)+h+extra+struct.pack('<I',len(rs))+b''.join(rs)+pie


def muestra():
    ref=b'MEDCER00000001'
    eco=bytearray(datos(729));struct.pack_into('<3d',eco,43,3,3,3)
    p=30.9;p2=61.8
    return {b'DG_DATOSBDARQ':bytes(eco),
            b'IC\x01':cap(7,p,p2,[relacion(b'01',1,extra=True)],pie=b'\1\1'+bytes(14)+b'\1\1'+bytes(8)),
            b'IC01':cap(3,p,p2,[relacion(b'PART',3,ref=ref,aux=3.12)],etiqueta=b'CRL',
                        pie=b'\1\1'+bytes(14)+b'\1\1'+bytes(3)+b'\2\0No'+bytes(3)),
            b'ICPART':partida(),ref:medcer(3,[1])}


class TestPresupuestoHistoricoMixto(unittest.TestCase):
    def test_estructura_y_dos_presupuestos(self):
        r=muestra();a=contrastar_presupuesto_historico(r)
        self.assertEqual(a['estado'],'coincide_con_coste_candidato')
        self.assertEqual(a['estado_segunda_estructura'],'coincide_con_coste_candidato')
        self.assertEqual((a['total_directo'],a['total_declarado']),(D(30),D('30.9')))
        self.assertEqual((a['segunda_total_directo'],a['segunda_total_declarado']),(D(60),D('61.8')))
        self.assertEqual(a['filas'][0]['cantidad_auxiliar'],D('3.12'))
        self.assertEqual(a['filas'][0]['cantidad'],D(3))
        self.assertFalse(a['importacion_autorizada'])
    def test_pies_etiquetas_y_raw(self):
        r=muestra();c=leer_capitulo_historico(r[b'IC01']);p=leer_partida_v16(r[b'ICPART'])
        self.assertEqual(c.etiqueta_cabecera,b'CRL')
        self.assertEqual(c.relaciones[0].medicion,b'MEDCER00000001')
        self.assertEqual(c.registro,r[b'IC01']);self.assertEqual(p.registro,r[b'ICPART'])
        self.assertEqual(p.unidad,b'm')
        self.assertEqual(p.precios,(D(10),D(20),D(0)))
        self.assertIsNone(leer_capitulo_historico(r[b'IC\x01']).etiqueta_cabecera)
    def test_rechaza_variantes_no_contrastadas(self):
        r=muestra();ref=b'MEDCER00000001'
        for b in (r[b'IC01'][:-1],cap(3,30.9,61.8,[relacion(b'PART',3,ref=ref)],etiqueta=b'ZZZ'),
                  r[b'IC01'][:-1]+b'\1'):
            with self.assertRaises(VarianteNoContrastada):leer_capitulo_historico(b)
        for b in (r[b'ICPART'][:-1],b'\x11'+r[b'ICPART'][1:]):
            with self.assertRaises(VarianteNoContrastada):leer_partida_v16(b)
    def test_no_asocia_por_importe(self):
        r=muestra();r[b'IC01']=cap(3,30.9,61.8,[relacion(b'OTRO',3,ref=b'MEDCER00000001')])
        with self.assertRaises(VarianteNoContrastada):contrastar_presupuesto_historico(r)
        r=muestra();r[b'ICOTRO']=partida()
        with self.assertRaises(VarianteNoContrastada):contrastar_presupuesto_historico(r)
    def test_rechaza_medicion_duplicada_o_ausente(self):
        r=muestra();r[b'IC01']=cap(3,61.8,123.6,[relacion(b'PART',3,ref=b'MEDCER00000001')]*2)
        with self.assertRaises(VarianteNoContrastada):contrastar_presupuesto_historico(r)
        r=muestra();del r[b'MEDCER00000001']
        with self.assertRaises(VarianteNoContrastada):contrastar_presupuesto_historico(r)
    def test_no_generaliza_segunda_estructura(self):
        r=muestra();b=bytearray(r[b'DG_DATOSBDARQ']);struct.pack_into('<d',b,51,4)
        r[b'DG_DATOSBDARQ']=bytes(b)
        with self.assertRaises(VarianteNoContrastada):contrastar_presupuesto_historico(r)
        r=muestra();r[b'IC01']=cap(3,30.9,61.8,[relacion(b'PART',3,ref=b'MEDCER00000001',q_alt=4)])
        with self.assertRaises(VarianteNoContrastada):contrastar_presupuesto_historico(r)
    def test_conserva_diferencias_monetarias(self):
        r=muestra();r[b'ICPART']=partida(10,21)
        x=contrastar_presupuesto_historico(r)
        self.assertEqual(x['estado'],'coincide_con_coste_candidato')
        self.assertEqual(x['estado_segunda_estructura'],'diferencia')
        self.assertEqual(x['segunda_total_declarado'],D('61.8'))
        self.assertEqual(x['segunda_total_con_coste_candidato'],D('64.89'))
    def test_integracion_con_auditoria(self):
        r=muestra();r={k:(v,b'') for k,v in r.items()}
        a=auditar_estado_nativo(r,decimales=3)
        self.assertTrue(a['presupuesto']['version_mixta'])
        self.assertEqual(a['presupuesto']['estado'],'coincide_con_coste_candidato')
        self.assertFalse(a['importacion_autorizada'])
