# SPDX-License-Identifier: GPL-3.0-or-later
import struct
import unittest
from decimal import Decimal
from types import SimpleNamespace as N
from unittest.mock import patch
from core.relaciones_modernas import leer_relaciones_modernas


def muestra(familia, *, extra=b'', hijo=b'U'):
    cab=bytearray(180)
    struct.pack_into('<HHI',cab,0,familia,1,24)
    for d,t in ((24,1),(63,3 if familia==10 else 2)):
        struct.pack_into('<HBQQIQQ',cab,d,t,2,180,0,0,0,0)
    pref=lambda t:bytes((t,)) if familia==10 else bytes((t,1))
    datos=[]
    offsets=[]
    claves=[]
    for i,(a,b) in enumerate(((b'R',b'A'),(b'A',hijo))):
        offsets.append(sum(map(len,datos)))
        claves.append((a,b))
        payload=pref(1)+a+b'\0'+pref(2)+b+b'\0'+b'\x05\x00'+struct.pack('<d',2.5)+extra+b'\xff'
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
    def leer(self,b,f,*,revision=False):
        with patch('core.relaciones_modernas.leer_indice_conceptos',
                   return_value=N(familia=f,conceptos=[N(codigo=k) for k in (b'R',b'A',b'U')])):
            return leer_relaciones_modernas(b,revision=revision)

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

    def test_revision_conserva_referencia_ausente(self):
        for f in (10,12):
            b=muestra(f,hijo=b'X')
            with self.assertRaises(ValueError):
                self.leer(b,f)
            r=self.leer(b,f,revision=True)
            self.assertTrue(r[0].referencia_completa)
            self.assertFalse(r[1].referencia_completa)
            self.assertEqual(r[1].hijo,b'X')

    def test_revision_conserva_indices_y_campos_adicionales(self):
        for f in (10,12):
            tag=19 if f==10 else 13
            extra=b'\x05\x03'+struct.pack('<d',4.5)+bytes((tag,))+struct.pack('<d',1)
            b=muestra(f,extra=extra)
            with self.assertRaises(ValueError):
                self.leer(b,f)
            r=self.leer(b,f,revision=True)[0]
            self.assertEqual(r.valores_5,((0,Decimal('2.5')),(3,Decimal('4.5'))))
            self.assertEqual(dict(r.campos_adicionales)[tag],struct.pack('<d',1))
            self.assertEqual(b[r.fin_interpretado:r.fin_registro],b'\xff')

    def test_revision_rechaza_indice_repetido_o_no_contrastado(self):
        for f in (10,12):
            for i in (0,5):
                with self.assertRaises(ValueError):
                    self.leer(muestra(f,extra=bytes((5,i))+struct.pack('<d',1)),f,revision=True)


if __name__=='__main__':
    unittest.main()
