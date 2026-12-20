# SPDX-License-Identifier: GPL-3.0-or-later
import struct
import unittest
from decimal import Decimal as D
from types import SimpleNamespace
from core.auditoria_mediciones_menfis import auditar_flujo_mediciones

def bloque(q=1550.,rel=4,comprimido=False):
    marca=bytes.fromhex('15cd5b07b168de3a')
    v=b'\x01\x02\x03\x07'+bytes(20)+struct.pack('<d',q)
    orig=len(v)+(16 if comprimido else 0)
    fila=marca+struct.pack('<6I',0,rel,orig,len(v),0,1)+v
    return marca+struct.pack('<6I',len(fila),1,orig,len(v),0,0)+fila

class MedicionesMenfisTest(unittest.TestCase):
    def test_indices(self):
        rel={4:SimpleNamespace(campo44=D('1550'))}
        for i,j in [(struct.pack('<4I',0,0,0,32),None),(None,struct.pack('<2I',4,32))]:
            r=auditar_flujo_mediciones(bloque(),i,j,rel)
            self.assertEqual(r['estados'],{'exacto':1})
            self.assertFalse(r['importacion_autorizada'])

    def test_comprimido_y_redondeo(self):
        j=struct.pack('<2I',4,32)
        rel={4:SimpleNamespace(campo44=D('1550.003'))}
        self.assertEqual(auditar_flujo_mediciones(bloque(),None,j,rel)['estados'],{'redondeo_2':1})
        r=auditar_flujo_mediciones(bloque(comprimido=True),None,j,rel)
        self.assertEqual(r['estados'],{'comprimido':1})
        self.assertNotIn('cantidad_bloque',r['filas'][0])

    def test_rechazos(self):
        r={4:SimpleNamespace(campo44=D('1550'))}
        for j in [struct.pack('<2I',5,32),struct.pack('<2I',4,33),b'bad']:
            with self.assertRaises(ValueError):auditar_flujo_mediciones(bloque(),None,j,r)
        with self.assertRaises(ValueError):
            auditar_flujo_mediciones(bloque()[:-1],None,struct.pack('<2I',4,32),r)

if __name__=='__main__':unittest.main()
