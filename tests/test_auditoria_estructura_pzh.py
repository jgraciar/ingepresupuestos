# SPDX-License-Identifier: GPL-3.0-or-later
import struct
import unittest
from types import SimpleNamespace
from core.lector_cyp import FormatoCYPInvalido
from core.auditoria_estructura_pzh import leer_identidades_pzh, auditar_jerarquia


def conceptos(*codigos):
    cab=bytearray(600)
    filas=[]
    refs=[]
    p=len(cab)
    for i,k in enumerate(codigos):
        r=k.ljust(13,b" ")
        refs.append(r+struct.pack("<I",p))
        f=struct.pack("<2I",len(r),i)+r
        filas.append(f)
        p+=len(f)
    struct.pack_into("<4I",cab,34,len(filas),600,p,0)
    struct.pack_into("<I",cab,126,p+17*len(filas))
    return bytes(cab)+b"".join(filas+refs)


def rel(a,b):
    return SimpleNamespace(padre=a,hijo=b)


class AuditoriaPZHTest(unittest.TestCase):
    def test_colisiones_conservadas(self):
        c=leer_identidades_pzh(conceptos(b"A",b"U",b"U"))
        r=auditar_jerarquia(c,[rel(b"A",b"U"),rel(b"A",b"U")])
        self.assertEqual(len(c),3)
        self.assertEqual(r["codigos_colisionados"],{b"U":2})
        self.assertEqual(r["relaciones_ambiguas"],2)
        self.assertEqual(r["relaciones_repetidas"],1)
        self.assertFalse(r["identidad_y_grafo_sin_ambiguedad"])
        self.assertFalse(r["importacion_autorizada"])

    def test_grafo_simple_y_ciclo(self):
        c=leer_identidades_pzh(conceptos(b"R",b"A",b"U"))
        r=auditar_jerarquia(c,[rel(b"R",b"A"),rel(b"A",b"U")])
        self.assertEqual(r["raices"],(b"R",))
        self.assertTrue(r["identidad_y_grafo_sin_ambiguedad"])
        self.assertFalse(r["importacion_autorizada"])
        r=auditar_jerarquia(c,[rel(b"R",b"A"),rel(b"A",b"U"),rel(b"U",b"A")])
        self.assertEqual(r["nodos_no_ordenables"],(b"A",b"U"))
        self.assertFalse(r["identidad_y_grafo_sin_ambiguedad"])

    def test_ausentes_e_indice_invalido(self):
        c=leer_identidades_pzh(conceptos(b"A"))
        r=auditar_jerarquia(c,[rel(b"A",b"X")])
        self.assertEqual(r["codigos_ausentes"],(b"X",))
        self.assertFalse(r["identidad_y_grafo_sin_ambiguedad"])
        b=bytearray(conceptos(b"A",b"B"))
        b[-1]=255
        with self.assertRaises(FormatoCYPInvalido):
            leer_identidades_pzh(bytes(b))


if __name__=="__main__":
    unittest.main()
