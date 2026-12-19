# SPDX-License-Identifier: GPL-3.0-or-later
import struct
import unittest
from decimal import Decimal as D
from core.certificacion_nativa_v6 import VarianteNoContrastada
from core.vinculos_medicion_ic17 import (
    leer_vinculos_ic17, auditar_vinculos_medicion_ic17, contrastar_vinculos_ic17_bc3,
)
from test_certificacion_nativa_v6 import medicion
from test_certificacion_historica_mixta import medcer


def s(x):
    return struct.pack('<H',len(x))+x


def concepto(referencia=b'MEDIC_00000001', hijo=b'P1', valores=(1,3,7,0),
             desc=b'', tipo=3):
    cab=(struct.pack('<II',17,0)+s(b'')+bytes((0,tipo,0,0,0,1,0))+
         s(b'Capitulo')+s(desc)+bytes(52))
    d=56 if referencia.startswith(b'MEDIC_') else 68
    bloque=(bytes(2)+b'\x23\0'+bytes(2)+struct.pack('<4d',*valores)+
            bytes(d-3-38)+b'\1'+s(referencia)+bytes(2))
    return cab+b'\1'+s(hijo)+bloque+bytes(20)


def mapa(ref=b'MEDIC_00000001'):
    med=medicion(5,cantidad=0) if ref.startswith(b'MEDIC_') else medcer(3,[1])
    return {b'IC01':(concepto(ref),b''),b'ICP1':(b'',b''),
            ref:(med,b'')}


class TestVinculosIC17(unittest.TestCase):
    def test_dos_variantes(self):
        for ref in (b'MEDIC_00000001',b'MEDCER       1'):
            a=auditar_vinculos_medicion_ic17(mapa(ref))
            v=a['vinculadas'][ref]
            self.assertEqual((v.padre,v.hijo,v.medicion),(b'IC01',b'ICP1',ref))
            self.assertEqual(v.valores,(D(1),D(3),D(7),D(0)))
            self.assertEqual(a['comparaciones'][ref]['estado'],'coincide')
            self.assertEqual(a['sin_asociar'],())
            self.assertFalse(a['importacion_autorizada'])
    def test_descripcion_no_usada_como_relacion(self):
        ref=b'MEDIC_00000001'
        c=concepto(desc=b'\1'+s(ref))
        self.assertEqual(len(leer_vinculos_ic17(b'IC01',c,{b'ICP1'})),1)
    def test_hijo_ausente(self):
        r=mapa();r.pop(b'ICP1')
        a=auditar_vinculos_medicion_ic17(r)
        self.assertIn(b'IC01',a['errores'])
        self.assertEqual(a['sin_asociar'],(b'MEDIC_00000001',))
    def test_duplicado_no_se_asigna(self):
        r=mapa();r[b'IC02']=r[b'IC01']
        a=auditar_vinculos_medicion_ic17(r)
        self.assertFalse(a['vinculadas'])
        self.assertEqual(len(a['ambiguas'][b'MEDIC_00000001']),2)
    def test_medicion_ausente(self):
        r=mapa();r.pop(b'MEDIC_00000001')
        a=auditar_vinculos_medicion_ic17(r)
        self.assertEqual(a['mediciones_ausentes'],(b'MEDIC_00000001',))
    def test_version_tipo_y_final(self):
        b=concepto()
        for x in (b'\x10'+b[1:],concepto(tipo=2),b[:-21]):
            with self.assertRaises(VarianteNoContrastada):
                leer_vinculos_ic17(b'IC01',x,{b'ICP1'})
    def test_cantidad_no_reescrita(self):
        r=mapa();r[b'IC01']=(concepto(valores=(1,3,7,8)),b'')
        a=auditar_vinculos_medicion_ic17(r)
        f=a['comparaciones'][b'MEDIC_00000001']
        self.assertEqual((f['estado'],f['diferencia'],f['cantidad']),('diferencia',D(8),D(0)))
    def test_bc3_comparacion(self):
        a=auditar_vinculos_medicion_ic17(mapa())
        k=b'MEDIC_00000001'
        for lineas,estado in (([('P1',1,3,[])],'coincide'),([('P1',1,2,[])],'diferencia'),
                             ([], 'ausente'),([('P1',1,3,[])]*2,'ambiguo')):
            x=contrastar_vinculos_ic17_bc3(a,{'descomp':{'01':lineas}})
            self.assertEqual(x['relaciones'][k]['estado'],estado)
            self.assertFalse(x['importacion_autorizada'])
