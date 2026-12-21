# SPDX-License-Identifier: GPL-3.0-or-later
"""Contraste sintético de índice completo y auxiliar disperso PZH."""
import struct
import unittest
from core.auditoria_estructura_pzh import leer_identidades_pzh
from core.lector_cyp import FormatoCYPInvalido

def muestra(n=1030, auxiliar=True):
    b=bytearray(600)
    claves=[]; registros=[]
    for i in range(n):
        k=f'C{i:06d}'.encode().ljust(13,b' ')
        claves.append(k);registros.append(len(b))
        b+=struct.pack('<II',13,i)+k
    fin=len(b)
    for k,p in zip(claves,registros):
        b+=k+struct.pack('<I',p)
    principal_fin=len(b)
    if auxiliar:
        for i in range(n//256,n,n//256):
            b+=claves[i]+struct.pack('<I',i)
    struct.pack_into('<IIII',b,34,n,600,fin,0)
    struct.pack_into('<I',b,126,len(b))
    return b,fin,principal_fin

class IndiceAuxiliarPZH(unittest.TestCase):
    def test_sin_auxiliar(self):
        b,_,_=muestra(auxiliar=False)
        self.assertEqual(len(leer_identidades_pzh(bytes(b))),1030)

    def test_auxiliar_corroborado(self):
        for n in (1030,27336,28901):
            b,_,_=muestra(n)
            r=leer_identidades_pzh(bytes(b))
            self.assertEqual(len(r),n)
            self.assertEqual(r[-1].codigo,f'C{n-1:06d}'.encode())

    def test_rechazar_codigo_erroneo(self):
        b,_,p=muestra()
        b[p]=ord('D')
        with self.assertRaises(FormatoCYPInvalido):
            leer_identidades_pzh(bytes(b))

    def test_rechazar_id_erroneo(self):
        b,_,p=muestra()
        struct.pack_into('<I',b,p+13,5)
        with self.assertRaises(FormatoCYPInvalido):
            leer_identidades_pzh(bytes(b))

    def test_rechazar_longitud_erronea(self):
        b,_,_=muestra()
        b.append(0)
        struct.pack_into('<I',b,126,len(b))
        with self.assertRaises(FormatoCYPInvalido):
            leer_identidades_pzh(bytes(b))

    def test_rechazar_indice_principal_erroneo(self):
        b,fin,_=muestra()
        b[fin]=ord('D')
        with self.assertRaises(FormatoCYPInvalido):
            leer_identidades_pzh(bytes(b))

if __name__=='__main__':unittest.main()
