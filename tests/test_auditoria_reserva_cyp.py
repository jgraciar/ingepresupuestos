# SPDX-License-Identifier: GPL-3.0-or-later
import struct
import unittest
from core.auditoria_reserva_cyp import auditar_indice_reserva_final
from core.lector_cyp import _indexar, FormatoCYPInvalido


def muestra(*libres,offset=0):
    # DAT real de 4 bytes, registro vivo A de 2 y 2 bytes libres.
    cab=b'\xff\xff\x04\x00\xff\xff'+struct.pack('<2I',4,1)
    registro=struct.pack('<H',1)+b'A'+struct.pack('<3I',offset,2,0)
    return cab+registro+struct.pack('<I',len(libres))+b''.join(struct.pack('<2I',*l) for l in libres)+bytes(4)


class ReservaTest(unittest.TestCase):
    def test_reserva_final(self):
        idx=muestra((2,2),(4,9))
        r=auditar_indice_reserva_final(idx,b'abcd')
        self.assertEqual((r.offset,r.capacidad,r.registros_activos,r.bloques_libres_reales),(4,9,1,1))
        self.assertFalse(r.importacion_autorizada)
        with self.assertRaises(FormatoCYPInvalido):_indexar(idx,memoryview(b'abcd'))

    def test_rechaza_fuera_y_huecos(self):
        for idx in (muestra((2,2),(5,9)),muestra((2,2),(4,9),(4,8)),
                    muestra((3,1),(4,9)),muestra((1,3),(4,9)),
                    muestra((2,2),(4,9),offset=4)):
            with self.subTest(idx=idx),self.assertRaises(FormatoCYPInvalido):
                auditar_indice_reserva_final(idx,b'abcd')


if __name__=='__main__':unittest.main()
