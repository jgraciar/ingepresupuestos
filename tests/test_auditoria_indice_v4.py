# SPDX-License-Identifier: GPL-3.0-or-later
import struct
import unittest
from core.auditoria_indice_v4 import auditar_reserva_indice_v4
from core.certificacion_nativa_v6 import VarianteNoContrastada


def indice(libres, offset=0, tam=4, tam2=0, variante=b'\xff\xff'):
    return (b'\xff\xff\x04\0'+variante+struct.pack('<IIH',10,1,1)+b'K'+
            struct.pack('<III',offset,tam,tam2)+(struct.pack('<I',9) if tam2 else b'')+
            struct.pack('<I',len(libres))+b''.join(struct.pack('<II',*x) for x in libres)+bytes(4))


class TestReservaV4(unittest.TestCase):
    def test_externo_separado(self):
        original=indice([(4,6),(10,9)])
        for variante in (b'\xff\xff',b'\x0e\0'):
            a=auditar_reserva_indice_v4(indice([(4,6),(10,9)],variante=variante),bytes(10))
            self.assertEqual(a.reservas_externas,((10,9),))
            self.assertEqual(a.indice_temporal,indice([(4,6)],variante=variante))
            self.assertFalse(a.importacion_autorizada)
        self.assertEqual(original,indice([(4,6),(10,9)]))
    def test_registro_invalido_no_se_recorta(self):
        with self.assertRaises(VarianteNoContrastada):auditar_reserva_indice_v4(indice([],offset=10),bytes(10))
        with self.assertRaises(VarianteNoContrastada):auditar_reserva_indice_v4(indice([],tam2=2),bytes(10))
    def test_reserva_no_contigua_o_multiple(self):
        for libres in ([(11,1)],[(9,3)],[(10,1),(10,2)]):
            with self.assertRaises(VarianteNoContrastada):auditar_reserva_indice_v4(indice(libres),bytes(10))
    def test_solapamiento(self):
        with self.assertRaises(VarianteNoContrastada):auditar_reserva_indice_v4(indice([(3,7)]),bytes(10))
    def test_sin_reservas(self):
        i=indice([(4,6)])
        a=auditar_reserva_indice_v4(i,bytes(10))
        self.assertEqual(a.indice_temporal,i);self.assertEqual(a.reservas_externas,())
