# SPDX-License-Identifier: GPL-3.0-or-later
import struct
import unittest
from core.inventario_fases_f12 import _fecha, _fase, _registros, Inventario12


class InventarioFases12Test(unittest.TestCase):
    def test_calendario_no_es_certificacion(self):
        f=_fecha(b'\x0120240229\x02\x01\x00\x03\x05\x24\x03\x00')
        r=_fase(b'\x01\x01A\x00\x02\x01B\x00\x03\x01\x00\x04\x01\x00')
        a=Inventario12((f,),(r,))
        self.assertEqual((f.fecha,f.numero,f.clase,f.sufijo),(b'20240229',1,5,b'\x24\x03\x00'))
        self.assertEqual(a.relaciones_clase_2,())
        self.assertFalse(a.importacion_autorizada)

    def test_clase_2_no_autoriza_importacion(self):
        r=_fase(b'\x01\x01A\x00\x02\x01B\x00\x03\x01\x00\x04\x02\x07\x01\x00')
        a=Inventario12((),(r,))
        self.assertEqual(a.relaciones_clase_2,(r,))
        self.assertEqual(r.sufijo,b'\x07\x01\x00')
        self.assertFalse(a.importacion_autorizada)

    def test_fecha_invalida_y_clave_truncada(self):
        with self.assertRaises(ValueError):_fecha(b'\x0120230229\x03\x05\x00')
        with self.assertRaises(ValueError):_fase(b'\x01\x01A\x00')

    def test_indices_reciprocos(self):
        b=b'\x03\x01\x00'; rec=struct.pack('<5I',len(b),1,0,0,0)+b
        n=len(rec); tabla=(3,0,n+24,1,(n,n+8,n+16))
        datos=rec+struct.pack('<3Q',0,0,0)
        self.assertEqual(tuple(_registros(datos,tabla,3,20)),(b,))
        with self.assertRaises(ValueError):tuple(_registros(rec+struct.pack('<3Q',0,1,0),tabla,3,20))

if __name__=='__main__':unittest.main()
