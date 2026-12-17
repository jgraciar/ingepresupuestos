# SPDX-License-Identifier: GPL-3.0-or-later
import struct
import unittest
from core.indice_conceptos_moderno import leer_indice_conceptos


def muestra(familia):
    cab=bytearray(100)
    struct.pack_into("<HHI",cab,0,familia,1,24)
    filas=[]
    claves=[]
    offsets=[]
    off=0
    for i,k in enumerate((b"CAP",b"U")):
        payload=(b"\1" if familia==10 else b"\1\1")+k+b"\0"
        campos=(len(payload),i,1-i) if familia==10 else (len(payload),123,i,1-i)
        r=struct.pack("<"+"I"*len(campos),*campos)+payload
        offsets.append(off)
        claves.append(k.ljust(18,b" ")+struct.pack("<Q",off) if familia==10 else struct.pack("<Q",off))
        if i==0:
            r+=b"anexo opaco"
        filas.append(r)
        off+=len(r)
    a=off
    ia=b"".join(claves)
    ib=b"".join((b"\4" if familia==10 else b"")+struct.pack("<Q",o) for o in reversed(offsets))
    b=a+len(ia)
    struct.pack_into("<HBQQIQQ",cab,24,1,2,len(cab),b+len(ib),2,a,b)
    return bytes(cab)+b"".join(filas)+ia+ib


class IndiceConceptosTest(unittest.TestCase):
    def test_ambas_familias_y_anexo(self):
        for f in (10,12):
            with self.subTest(f=f):
                b=muestra(f)
                r=leer_indice_conceptos(b)
                self.assertEqual([x.codigo for x in r.conceptos],[b"CAP",b"U"])
                c=r.conceptos[0]
                self.assertEqual(b[c.fin_registro:c.fin_anexo],b"anexo opaco")
                self.assertFalse(r.importacion_autorizada)

    def test_indice_repetido_y_truncamiento(self):
        for f in (10,12):
            b=bytearray(muestra(f))
            with self.assertRaises(ValueError):
                leer_indice_conceptos(bytes(b[:-1]))
            b[-8:]=b[-(17 if f==10 else 16):-(9 if f==10 else 8)]
            with self.assertRaises(ValueError):
                leer_indice_conceptos(bytes(b))

    def test_codigo_corrupto(self):
        b=bytearray(muestra(10))
        b[113]=ord("X")
        with self.assertRaises(ValueError):
            leer_indice_conceptos(bytes(b))


if __name__=="__main__":
    unittest.main()
