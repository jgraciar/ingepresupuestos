# SPDX-License-Identifier: GPL-3.0-or-later
import struct
import unittest
from core.auditoria_menfis_ole import leer_tablas_menfis,auditar_tablas_menfis,auditar_menfis,JET


def concepto(c,p,q,clase=40):
    b=bytearray(148);struct.pack_into('<I',b,0,1);b[4:4+len(c)]=c;b[71]=clase
    struct.pack_into('<3d',b,124,p,q,0)
    return bytes(b)


def rel(p,h,c,q):
    b=bytearray(100);struct.pack_into('<Iii',b,0,1,p,h);b[12:12+len(c)]=c
    struct.pack_into('<d',b,44,q)
    return bytes(b)


def muestra():
    return {'30000':concepto(b'##',6,1)+concepto(b'A',3,2,6)+bytes(148),
            'c30000':struct.pack('<5I',2,148,16,3,0),
            'i30000':struct.pack('<I',1)+b'##'.ljust(16,b'\0')+struct.pack('<I',2)+b'A'.ljust(16,b'\0'),
            '20000':rel(1,2,b'A',2)+bytes(100),
            'c20000':struct.pack('<4I',1,100,2,0)}


class MenfisTest(unittest.TestCase):
    def test_estructura_y_capitulo(self):
        r=auditar_tablas_menfis(muestra())
        self.assertEqual((r['conceptos'],r['relaciones'],r['conceptos_libres'],r['relaciones_libres']),(2,1,1,1))
        self.assertEqual(r['contraste_capitulos']['capitulo_coincide'],1)
        self.assertFalse(r['importacion_autorizada'])

    def test_parametrico(self):
        d=muestra();d['30000']=concepto(b'##',6,1)+concepto(b'A$',3,2,6)+bytes(148)
        d['i30000']=d['i30000'][:24]+b'A$'.ljust(16,b'\0')
        d['20000']=rel(1,-2,b'Aaa',2)+bytes(100)
        self.assertEqual(leer_tablas_menfis(d)['relaciones'][0].hijo,-2)
        self.assertEqual(auditar_tablas_menfis(d)['variantes_parametricas'],1)

    def test_corruptos(self):
        for k,pos in [('c30000',12),('i30000',4),('20000',8),('c20000',8)]:
            d=muestra();v=bytearray(d[k]);v[pos]^=64;d[k]=bytes(v)
            with self.subTest(k=k),self.assertRaises(ValueError):leer_tablas_menfis(d)

    def test_jet_no_se_fuerza(self):
        r=auditar_menfis(JET.ljust(512,b'\0'))
        self.assertEqual(r['formato'],'Jet/Access')
        self.assertFalse(r['importacion_autorizada'])


if __name__=='__main__':unittest.main()
