# SPDX-License-Identifier: GPL-3.0-or-later
import struct
import unittest
from decimal import Decimal
from types import SimpleNamespace as N
from unittest.mock import patch
from core.relaciones_modernas import leer_relaciones_modernas


def muestra(familia):
    cab=bytearray(180)
    struct.pack_into('<HHI',cab,0,familia,1,24)
    for d,t in ((24,1),(63,3 if familia==10 else 2)):
        struct.pack_into('<HBQQIQQ',cab,d,t,2,180,0,0,0,0)
    pref=lambda t:bytes((t,)) if familia==10 else bytes((t,1))
    datos=[]
    offsets=[]
    claves=[]
    for i,(a,b) in enumerate(((b'R',b'A'),(b'A',b'U'))):
        offsets.append(sum(map(len,datos)))
        claves.append((a,b))
        payload=pref(1)+a+b'\0'+pref(2)+b+b'\0'+b'\x05\x00'+struct.pack('<d',2.5)+b'\xff'
        h=(len(payload),i,1-i,i) if familia==10 else (len(payload),7+i,i,1-i,i)
        datos.append(struct.pack('<'+'I'*len(h),*h)+payload)
    anchos=(26,26,44) if familia==10 else (8,8,8)
    base=sum(map(len,datos));ix=[]
    for idx,w in enumerate(anchos):
        ix.append(base)
        for o,(a,b) in zip(offsets,claves):
            k=(a.ljust(18,b' '),b.ljust(18,b' '))
            dato=(k[idx] if idx<2 else b''.join(k)) if familia==10 else b''
            datos.append(dato+struct.pack('<Q',o))
        base+=2*w
    struct.pack_into('<HBQQIQQQ',cab,102,5 if familia==10 else 4,3,180,base,2,*ix)
    return bytes(cab)+b''.join(datos)


class RelacionesModernasTest(unittest.TestCase):
    def leer(self,b,f):
        with patch('core.relaciones_modernas.leer_indice_conceptos',
                   return_value=N(familia=f,conceptos=[N(codigo=k) for k in (b'R',b'A',b'U')])):
            return leer_relaciones_modernas(b)

    def test_ambas_variantes_y_campos_opacos(self):
        for f in (10,12):
            b=muestra(f);r=self.leer(b,f)
            self.assertEqual([(x.padre,x.hijo) for x in r],[(b'R',b'A'),(b'A',b'U')])
            self.assertEqual(r[0].valores_5,((0,Decimal('2.5')),))
            self.assertEqual(b[r[0].fin_interpretado:r[0].fin_registro],b'\xff')

    def test_rechaza_puntero_repetido_y_truncamiento(self):
        for f in (10,12):
            b=bytearray(muestra(f));b[-8:]=bytes(8)
            with self.assertRaises(ValueError):
                self.leer(bytes(b),f)
            with self.assertRaises(ValueError):
                self.leer(muestra(f)[:-1],f)

    def test_rechaza_referencia_a_concepto_ausente(self):
        b=bytearray(muestra(10));b[180+17]=ord('X')
        with self.assertRaises(ValueError):
            self.leer(bytes(b),10)


if __name__=='__main__':
    unittest.main()
