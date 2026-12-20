# SPDX-License-Identifier: GPL-3.0-or-later
import struct
import unittest
from decimal import Decimal as D
from types import SimpleNamespace
from unittest.mock import patch
from core import pie_pzh_auditoria as p
from core.lector_cyp import FormatoCYPInvalido


def campo(t, v):
    return bytes([t])+struct.pack('<d',v)


def muestra(campos, *, ancla=p._ANCLAS[0], raiz=b'OBRA', sufijo=b'\x68\x01\x00'):
    r=b'\x018.0\0\x02\x05\x03'+raiz+b'\0'+ancla+campos+sufijo
    b=bytearray(p._CONFIG+4+len(r))
    struct.pack_into('<I',b,38,len(b))
    struct.pack_into('<I',b,p._CONFIG,len(r))
    b[p._CONFIG+4:]=r
    return bytes(b)


class PiePZHAuditadoTest(unittest.TestCase):
    def leer(self,b,ids=(b'OBRA',)):
        with patch.object(p,'leer_identidades_pzh',return_value=[SimpleNamespace(codigo=k) for k in ids]):
            return p.auditar_pie_pzh(b)

    def test_urroz_y_orden_de_campos(self):
        datos=muestra(b''.join(campo(t,v) for t,v in ((95,9),(96,6),(97,21),(98,16))))
        r=self.leer(datos)
        self.assertEqual((r.gg,r.bi,r.iva_ejecucion,r.campo_98),tuple(map(D,(9,6,21,16))))
        self.assertEqual([datos[o] for _,o in r.offsets],[95,96,97,98])
        self.assertFalse(r.importacion_autorizada)

    def test_ausencia_y_cero_no_equivalentes(self):
        r=self.leer(muestra(campo(97,21)))
        self.assertEqual((r.gg,r.bi,r.iva_ejecucion,r.campo_98),(None,None,D(21),None))
        r=self.leer(muestra(campo(95,0),ancla=p._ANCLAS[1]))
        self.assertEqual(r.gg,D(0))
        self.assertIsNone(r.bi)

    def test_rechaza_campos_invalidos(self):
        for campos in (campo(95,1)+campo(95,2),campo(97,21)+campo(95,9),
                       campo(95,float('nan')),campo(95,101),campo(95,-1),b'\x5f'):
            with self.subTest(campos=campos):
                with self.assertRaises(FormatoCYPInvalido):self.leer(muestra(campos))

    def test_estructura_no_contrastada(self):
        b=muestra(campo(95,9))
        for ids in ((),(b'OTRA',),(b'OBRA',b'OBRA')):
            with self.assertRaises(FormatoCYPInvalido):self.leer(b,ids)
        for datos in (b[:-1],muestra(campo(95,9),ancla=b'\x51desconocido\0'),
                      muestra(campo(95,9),sufijo=b'\x70\x01'),
                      muestra(campo(95,9),ancla=p._ANCLAS[0]*2)):
            with self.assertRaises(FormatoCYPInvalido):self.leer(datos)


if __name__=='__main__':unittest.main()
