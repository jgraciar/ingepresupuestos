# SPDX-License-Identifier: GPL-3.0-or-later
import struct
import unittest
from decimal import Decimal as D
from types import SimpleNamespace as N
from unittest.mock import patch
from core.mediciones_modernas import leer_mediciones_modernas


def muestra(familia, padre=b'A', tipo_tabla=None):
    k=1 if familia==10 else 2
    s=24+23+8*k
    cab=bytearray(s)
    struct.pack_into('<HHI',cab,0,familia,1,24)
    pref=lambda t:bytes((t,)) if familia==10 else bytes((t,1))
    payload=pref(1)+padre+b'\0'+pref(2)+b'U\0'
    payload+=pref(7 if familia==10 else 9)+b'Longitud\0'
    payload+=bytes((15 if familia==10 else 16,))+struct.pack('<d',2.5)
    payload+=b'\x14\0\x01\0\0'
    h=(len(payload),0) if familia==10 else (len(payload),99,0,0)
    r=struct.pack('<'+'I'*len(h),*h)+payload
    a=len(r)
    idx=padre.ljust(18,b' ')+b'U'.ljust(18,b' ')+bytes(8) if familia==10 else bytes(16)
    ix=(a,) if familia==10 else (a,a+8)
    struct.pack_into('<HBQQI'+'Q'*k,cab,24,tipo_tabla or (6 if familia==10 else 5),k,s,a+len(idx),1,*ix)
    return bytes(cab)+r+idx


class MedicionesModernasTest(unittest.TestCase):
    def leer(self,b,f):
        with patch('core.mediciones_modernas.leer_indice_conceptos',return_value=N(familia=f,conceptos=[N(codigo=b'A'),N(codigo=b'U')])):
            return leer_mediciones_modernas(b)

    def test_comentarios_dimensiones_y_sufijo(self):
        for f in (10,12):
            b=muestra(f);r=self.leer(b,f)[0]
            self.assertEqual((r.padre,r.hijo,r.comentario),(b'A',b'U',b'Longitud'))
            self.assertEqual(r.dimensiones,(D('2.5'),None,None,None))
            self.assertEqual(b[r.fin_interpretado:r.fin_registro],b'\x14\0\x01\0\0')
            self.assertTrue(r.referencia_completa)

    def test_referencia_ausente_y_tabla_ausente(self):
        for f in (10,12):
            self.assertFalse(self.leer(muestra(f,b'X'),f)[0].referencia_completa)
            self.assertEqual(self.leer(muestra(f,tipo_tabla=99),f),())

    def test_rechaza_corrupcion(self):
        for f in (10,12):
            b=muestra(f)
            with self.assertRaises(ValueError):self.leer(b[:-1],f)
            c=bytearray(b);c[-8]=1
            with self.assertRaises(ValueError):self.leer(bytes(c),f)
            c=bytearray(b);c[24+2]=0
            with self.assertRaises(ValueError):self.leer(bytes(c),f)


if __name__=='__main__':
    unittest.main()
