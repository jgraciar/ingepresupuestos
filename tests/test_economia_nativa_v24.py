# SPDX-License-Identifier: GPL-3.0-or-later
import struct
import unittest
from decimal import Decimal as D
from core.economia_nativa_v24 import (
    _PREFIJO_34, _PREFIJO_43, leer_economia_v24,
)
from core.certificacion_nativa_v6 import VarianteNoContrastada


def datos(n, etiqueta=b'TVA'):
    p=_PREFIJO_34 if n==232 else _PREFIJO_43
    off=len(p)
    b=bytearray(n);b[:off]=p
    struct.pack_into('<6d',b,off,10,0,0,35,7,20)
    struct.pack_into('<H',b,off+48,len(etiqueta))
    b[off+50:off+50+len(etiqueta)]=etiqueta
    b[off+50+len(etiqueta):off+52+len(etiqueta)]=b'\1\3'
    if n==248:struct.pack_into('<d',b,147,5)
    return bytes(b)


class TestEconomiaV24(unittest.TestCase):
    def test_siete_longitudes(self):
        for n in (232,245,248,396,537,566,729):
            x=leer_economia_v24(datos(n,b'' if n==245 else b'TVA'))
            self.assertEqual((x.gastos_generales,x.beneficio_industrial,x.impuesto),(D(35),D(7),D(20)))
            self.assertEqual(x.porcentajes_costes,(D(10),D(0),D(0)))
            self.assertEqual(x.retencion,D(5) if n==248 else None)
    def test_etiqueta_iva(self):
        self.assertEqual(leer_economia_v24(datos(537,b'IVA')).etiqueta_impuesto,b'IVA')
    def test_unknown_rejected(self):
        for b in (datos(248)[:-1],datos(537,b'XXX'),b'\x11'+datos(248)[1:]):
            with self.assertRaises(VarianteNoContrastada):leer_economia_v24(b)
    def test_valores_ausentes_no_inferidos(self):
        x=leer_economia_v24(datos(729))
        self.assertIsNone(x.retencion)


def datos_prefijo(n, prefijo, etiqueta, vals):
    b = bytearray(n)
    off = len(prefijo)
    b[:off] = prefijo
    struct.pack_into('<' + 'd'*len(vals), b, off, *vals)
    pos = off + 8*len(vals)
    struct.pack_into('<H', b, pos, len(etiqueta))
    b[pos+2:pos+4+len(etiqueta)] = etiqueta + b'\1\3'
    return bytes(b)


class TestNuevasVariantes(unittest.TestCase):
    def test_longitudes_adicionales(self):
        from core.economia_nativa_v24 import _PREFIJO_34_NUEVO
        for n in (239,387,567,242,576,690,738):
            p = _PREFIJO_34_NUEVO if n in (239,387,567) else _PREFIJO_43
            x = leer_economia_v24(datos_prefijo(n,p,b'TVA',(3,3,3,13,6,20)))
            self.assertEqual(x.desplazamiento,len(p))
            self.assertEqual(x.porcentajes_costes,(D(3),)*3)
            self.assertEqual((x.gastos_generales,x.beneficio_industrial,x.impuesto),(D(13),D(6),D(20)))
            self.assertIsNone(x.retencion)

    def test_v24_brasil(self):
        from core.economia_nativa_v24 import _PREFIJOS_BR
        for p in _PREFIJOS_BR:
            x = leer_economia_v24(datos_prefijo(255,p,b'Impostos Diversos',(3,3,3,13,6,17)))
            self.assertEqual(x.etiqueta_impuesto,b'Impostos Diversos')
            self.assertEqual(x.impuesto,D(17))
            self.assertIsNone(x.retencion)
            for a in (datos_prefijo(255,p,b'IVA',(3,3,3,13,6,17)),
                      datos_prefijo(255,_PREFIJO_43,b'Impostos Diversos',(3,3,3,13,6,17))):
                with self.assertRaises(VarianteNoContrastada):
                    leer_economia_v24(a)

    def test_v19_catalogo(self):
        from core.economia_nativa_v24 import _PREFIJO_V19_BR, leer_economia_v19_catalogo
        b = datos_prefijo(120,_PREFIJO_V19_BR,b'Impostos Diversos',(3,13,6,16))
        x = leer_economia_v19_catalogo(b)
        self.assertEqual(x.porcentajes,(D(3),D(13),D(6),D(16)))
        self.assertFalse(x.importacion_autorizada)
        with self.assertRaises(VarianteNoContrastada):
            leer_economia_v19_catalogo(b[:-1])
        with self.assertRaises(VarianteNoContrastada):
            leer_economia_v24(b)

    def test_contraste_ausencia_cero_precision(self):
        from core.economia_nativa_v24 import contrastar_economia_v24_bc3
        e = leer_economia_v24(datos_prefijo(396,_PREFIJO_43,b'TVA',(3.0000000000000004,3,3,13,6,20)))
        k = {'k_origen': {
            'ci': {'valor': 3, 'texto':'3'},
            'gg': {'valor': 0, 'texto':'0'},
            'bi': {'valor': None, 'texto':''},
            'iva': {'valor': 20, 'texto':'20'},
        }}
        x = contrastar_economia_v24_bc3(e,k)
        f = x['porcentajes']
        self.assertEqual(f['ci']['estado'],'coincide')
        self.assertEqual(f['gg']['diferencia'],D(-13))
        self.assertEqual(f['gg']['estado'],'diferencia')
        self.assertEqual(f['bi']['estado'],'sin_declaracion')
        self.assertIsNone(f['bi']['diferencia'])
        self.assertEqual(f['iva']['estado'],'coincide')
        self.assertFalse(x['importacion_autorizada'])
        self.assertTrue(x['ci_candidato'])
        for val in ('NaN','garbage'):
            k['k_origen']['ci']['valor']=val
            with self.assertRaises(VarianteNoContrastada):
                contrastar_economia_v24_bc3(e,k)

    def test_impuesto_generico_no_equivale_iva(self):
        from core.economia_nativa_v24 import _PREFIJOS_BR, contrastar_economia_v24_bc3
        e = leer_economia_v24(datos_prefijo(255,_PREFIJOS_BR[0],b'Impostos Diversos',(3,3,3,13,6,17)))
        with self.assertRaises(VarianteNoContrastada):
            contrastar_economia_v24_bc3(e,{'k_origen': {}})
