# SPDX-License-Identifier: GPL-3.0-or-later
"""Índices auxiliares de relaciones: solo auditoría y enlaces exactos."""
import struct
import unittest
from core.lector_cyp import FormatoCYPInvalido
from core.relaciones_pzh import auditar_relaciones_pzh, leer_relaciones_pzh

def muestra():
    cab=bytearray(600);filas=[];claves=[];refs=[];p=600;n=4
    for i in range(n):
        k=f'P{i}'.encode().ljust(13,b' ')+f'H{i}'.encode().ljust(15,b' ')
        r=k+b'\x0e'+struct.pack('<d',i+1)
        fila=struct.pack('<4I',len(r),i,i,i)+r
        claves.append(k);refs.append(p);filas.append(fila);p+=len(fila)
    fin=p
    i1=b''.join(k[:13]+struct.pack('<I',pos) for k,pos in zip(claves,refs))
    a1=b''.join(claves[i][:13]+struct.pack('<I',i) for i in (1,3))
    i2=b''.join(k[13:26]+struct.pack('<I',pos) for k,pos in zip(claves,refs))
    a2=claves[2][13:26]+struct.pack('<I',2)
    i3=b''.join(k+struct.pack('<I',pos) for k,pos in zip(claves,refs))
    sel=claves[3]+struct.pack('<I',3)
    segundo=fin+len(i1+a1);tercero=segundo+len(i2+a2)
    struct.pack_into('<5I',cab,122,n,600,fin,segundo,tercero)
    struct.pack_into('<3I',cab,170,2,1,1)
    struct.pack_into('<I',cab,214,tercero+len(i3+sel))
    return bytearray(bytes(cab)+b''.join(filas)+i1+a1+i2+a2+i3+sel),fin+len(i1),segundo+len(i2)

class IndicesAuxiliaresRelacionesPZH(unittest.TestCase):
    def test_auditoria_corroborada_no_importacion(self):
        b,_,_=muestra()
        r=auditar_relaciones_pzh(bytes(b))
        self.assertEqual(len(r),4)
        self.assertTrue(r[3].relacion.seleccionada)
        with self.assertRaises(FormatoCYPInvalido):
            leer_relaciones_pzh(bytes(b))

    def test_rechazar_clave_auxiliar(self):
        for j in (1,2):
            b,*pos=muestra();b[pos[j-1]]=ord('X')
            with self.assertRaises(FormatoCYPInvalido):
                auditar_relaciones_pzh(bytes(b))

    def test_rechazar_orden_auxiliar(self):
        b,p,_=muestra();struct.pack_into('<I',b,p+13,3)
        with self.assertRaises(FormatoCYPInvalido):
            auditar_relaciones_pzh(bytes(b))

    def test_rechazar_numero_auxiliar(self):
        b,_,_=muestra();struct.pack_into('<I',b,170,1)
        with self.assertRaises(FormatoCYPInvalido):
            auditar_relaciones_pzh(bytes(b))

if __name__=='__main__':unittest.main()
