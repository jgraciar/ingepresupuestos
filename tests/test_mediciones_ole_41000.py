# SPDX-License-Identifier: GPL-3.0-or-later
import struct
import unittest
from core.mediciones_ole_41000 import leer_lineas_41000


def payload(mascara, total, filas):
    n = len(filas)
    columnas = [k for k in range(4) if mascara & (1 << k)]
    return (b'\x01\x02\x03' + bytes([mascara]) + struct.pack('<I', n)
            + bytes(16) + struct.pack('<d', total)
            + bytes(f[0] for f in filas)
            + b''.join(struct.pack('<d', f[1][k]) for k in columnas for f in filas)
            + b''.join(f[2] + b'\0' for f in filas))


class LineasOLE41000Test(unittest.TestCase):
    def test_columnas_y_ceros(self):
        datos = payload(11, 12.5, [
            (0, (1, 2.5, 0, 0), b'S\xf3tano'),
            (0, (2, 0, 0, 5), b''),
        ])
        r = leer_lineas_41000(datos)
        self.assertEqual(r['estado'], 'ambos')
        self.assertEqual(r['filas'][0]['dimensiones'], ['1.0', '2.5', None, '0.0'])
        self.assertEqual(r['filas'][0]['comentario_cp1252'], 'Sótano')
        self.assertEqual(r['filas'][0]['comentario_hex'], '53f374616e6f')
        self.assertFalse(r['importacion_autorizada'])

    def test_redondeo_por_fila_y_al_final(self):
        filas = [(0, (1, .005, 0, 0), b'')]*3
        self.assertEqual(leer_lineas_41000(payload(3, .03, filas))['estado'], 'fila')
        self.assertEqual(leer_lineas_41000(payload(3, .02, filas))['estado'], 'final')
        self.assertEqual(leer_lineas_41000(payload(3, .01, filas))['estado'], 'diferente')

    def test_marcas_y_formula_con_cierre(self):
        filas = [
            (ord('G'), (0,0,0,0), b'Grupo'),
            (ord('E'), (2,3,4,0), b'a*b*p/4*0.785/100*c^2'),
            (0, (4,3,4,0), b''),
            (ord('P'), (0,0,0,0), b''),
            (0, (1,2,0,0), b''),
        ]
        # 0.591876... + 1.18375... -> 0.59 + 1.18 + 2 = 3.77
        r = leer_lineas_41000(payload(15, 3.77, filas))
        self.assertEqual(r['estado'], 'fila')
        self.assertEqual(r['grupos_formula'], 1)
        self.assertEqual(r['filas'][1]['parcial_redondeado'], '0.59')
        self.assertEqual(r['filas'][2]['formula_hex'], filas[1][2].hex())
        self.assertIsNone(r['filas'][4]['formula_hex'])

    def test_formula_no_ejecutable(self):
        for formula in (b'__import__("os")', b'a.__class__', b'a/0', b'a^1000',
                        b'a//b', b'1e9', b'x+1', b'a[0]'):
            with self.subTest(formula=formula), self.assertRaises(ValueError):
                leer_lineas_41000(payload(15, 0, [
                    (ord('E'), (1,1,1,1), formula), (ord('P'), (0,0,0,0), b'')]))

    def test_variantes_y_corrupcion(self):
        base = payload(1, 1, [(0, (1,0,0,0), b'')])
        for bad in (base[:-1], base + b'\0', base[:3]+b'\x80'+base[4:],
                    base[:4]+struct.pack('<I', 100001)+base[8:],
                    base[:8]+b'\x01'+base[9:],
                    payload(1, 1, [(99, (1,0,0,0), b'')]),
                    payload(1, 1, [(ord('G'), (1,0,0,0), b'')]),
                    payload(1, 1, [(0, (float('nan'),0,0,0), b'')]),
                    payload(15, 1, [(ord('E'), (1,1,1,1), b'a')])):
            with self.subTest(bad=bad[:40]), self.assertRaises(ValueError):
                leer_lineas_41000(bad)


if __name__ == '__main__':
    unittest.main()
