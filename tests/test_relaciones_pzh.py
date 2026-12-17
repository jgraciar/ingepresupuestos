# SPDX-License-Identifier: GPL-3.0-or-later
import struct
import unittest
from decimal import Decimal
from core.lector_cyp import FormatoCYPInvalido
from core.relaciones_pzh import leer_relaciones_pzh


def muestra():
    cab=bytearray(600)
    key=b"CAP".ljust(13,b" ")+b"U".ljust(15,b" ")
    filas=[]
    refs=[]
    p=len(cab)
    for i,cantidad in enumerate((2.5,-1.25)):
        r=key+b"\x01\x04\x00\x0e"+struct.pack("<d",cantidad)
        fila=struct.pack("<4I",len(r),i,1-i,i)+r
        refs.append(p)
        filas.append(fila)
        p+=len(fila)
    fin=p
    i1=b"".join(key[:13]+struct.pack("<I",x) for x in refs)
    i2=b"".join(key[13:26]+struct.pack("<I",x) for x in refs)
    i3=b"".join(key+struct.pack("<I",x) for x in refs)
    extra=key+struct.pack("<I",1)
    struct.pack_into("<5I",cab,122,2,len(cab),fin,fin+len(i1),fin+len(i1)+len(i2))
    struct.pack_into("<3I",cab,170,1,1,1)
    struct.pack_into("<I",cab,214,fin+len(i1+i2+i3+extra))
    return bytes(cab)+b"".join(filas)+i1+i2+i3+extra


class RelacionesPZHTest(unittest.TestCase):
    def test_repetidas_orden_y_seleccion(self):
        a,b=leer_relaciones_pzh(muestra())
        self.assertEqual((a.padre,a.hijo),(b"CAP",b"U"))
        self.assertEqual((a.orden,b.orden),(1,0))
        self.assertEqual((a.cantidad_presupuesto,b.cantidad_presupuesto),
                         (Decimal("2.5"),Decimal("-1.25")))
        self.assertEqual((a.seleccionada,b.seleccionada),(False,True))

    def test_rechaza_corrupcion(self):
        original=muestra()
        for offset in (600+16+28, len(original)-1):
            b=bytearray(original)
            b[offset]=255
            with self.assertRaises(FormatoCYPInvalido):
                leer_relaciones_pzh(bytes(b))
        with self.assertRaises(FormatoCYPInvalido):
            leer_relaciones_pzh(original[:-1])


if __name__=="__main__":
    unittest.main()
