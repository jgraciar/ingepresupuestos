# SPDX-License-Identifier: GPL-3.0-or-later
import struct
import unittest
from decimal import Decimal as D
from types import SimpleNamespace
from unittest.mock import patch
from core import pie_nativo_moderno as p

def campo(t,v):
    return t+v+b'\0'

def definicion(k,n):
    return campo(b'\x01\x01',k)+campo(b'\x02\x01',n)+campo(b'\x03\x01',b'Descripcion')+b'\x04\x05\x05\x01\x17\x0a\x00\x00'

def valor(k,v):
    return campo(b'\x01\x01',k)+b'\x02\x01\x05\x05\x08\x00'+struct.pack('<d',v)+b'\0'

class PieNativoTest(unittest.TestCase):
    def leer(self,defs,vals):
        with patch.object(p,'leer_indice_conceptos',return_value=SimpleNamespace(familia=12,revision=10)), \
             patch.object(p,'_tablas',return_value={24:defs,30:vals}), \
             patch.object(p,'_registros',side_effect=lambda b,t,f:t):
            return p.leer_pie_nativo(b'')

    def test_union_por_identificador_y_cero_explicito(self):
        ds=[definicion(b'A',b'PorGastosGenerales'),definicion(b'B',b'PorBenIndustrial'),
            definicion(b'C',b'PorIVAEjecuci\xf3n'),definicion(b'D',b'PorIVA')]
        self.assertEqual(self.leer(ds,[valor(b'C',21),valor(b'A',10.5),valor(b'B',0)]),
                         p.PieNativo(D('10.5'),D(0),D(21),None))

    def test_rechaza_duplicados_y_no_finitos(self):
        ds=[definicion(b'A',b'PorGastosGenerales')]
        for vs in ([valor(b'A',10),valor(b'A',11)],[valor(b'A',float('nan'))],[valor(b'A',101)]):
            with self.assertRaises(ValueError):self.leer(ds,vs)
        with self.assertRaises(ValueError):self.leer(ds+ds,[])

    def test_descripcion_utf16_y_pie_hospitalario(self):
        ds=[]
        for k,n,texto in ((b'A',b'PorGastosGenerales','Percentatge de despeses generals'),
                          (b'B',b'PorBenIndustrial','Percentatge de benefici industrial'),
                          (b'C',b'PorIVAEjecuci\xf3n','Percentatge d’IVA sobre execució material'),
                          (b'D',b'PorIVA','Percentatge d’IVA sobre honoraris')):
            pref=campo(b'\x01\x01',k)+campo(b'\x02\x01',n)
            ds.append(pref+b'\x03\x00'+texto.encode('utf-16-le')+b'\0\0'+b'\x04\x05\x05\x01\x17\x0a\x00\x00')
        pie=self.leer(ds,[valor(b'A',13),valor(b'B',6),valor(b'C',21),valor(b'D',21)])
        a=p.calcular_pie_nativo(D('852967.69'),pie)
        self.assertEqual((a.gg,a.bi,a.subtotal,a.iva,a.total),
                         tuple(map(D,('110885.80','51178.06','1015031.55','213156.63','1228188.18'))))

    def test_descripcion_utf16_invalida_o_truncada(self):
        pref=campo(b'\x01\x01',b'A')+campo(b'\x02\x01',b'PorGastosGenerales')+b'\x03\x00'
        suf=b'\x04\x05\x05\x01\x17\x0a\x00\x00'
        for ds in ([pref+b'A\0'],[pref+b'\0\xd8\0\0'+suf],
                   [pref+b'A\0\0\0'+suf+b'X']):
            with self.assertRaises(ValueError):self.leer(ds,[valor(b'A',13)])

    def test_importes_reales_y_cero(self):
        for pem,pct,esperado in (
            ('382106.37',(6,9,0,0),('22926.38','34389.57','439422.32','0.00','439422.32')),
            ('147405.85',(10,6,21,21),('14740.59','8844.35','170990.79','35908.07','206898.86')),
            ('347922.66',(0,0,0,0),('0.00','0.00','347922.66','0.00','347922.66'))):
            a=p.calcular_pie_nativo(D(pem),p.PieNativo(*map(D,pct)))
            self.assertEqual((a.gg,a.bi,a.subtotal,a.iva,a.total),tuple(map(D,esperado)))

    def test_familia_10_textual(self):
        r=campo(b'\x01',b'PorGastosGenerales')+campo(b'\x02',b'13,5')+campo(b'\x03',b'Descripcion')+b'\x04\x05\x05\x08\x06\x01\x00'
        with patch.object(p,'leer_indice_conceptos',return_value=SimpleNamespace(familia=10,revision=2)), \
             patch.object(p,'_tablas',return_value={31:[r]}), \
             patch.object(p,'_registros',side_effect=lambda b,t,f:t):
            self.assertEqual(p.leer_pie_nativo(b''),p.PieNativo(D('13.5'),None,None,None))

if __name__=='__main__':unittest.main()

