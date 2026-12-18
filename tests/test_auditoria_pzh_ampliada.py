# SPDX-License-Identifier: GPL-3.0-or-later
"""Pruebas propias de variantes PZH: ningún dato de obras de terceros."""
import struct
import unittest
from decimal import Decimal as D
from types import SimpleNamespace as N
from core.lector_cyp import FormatoCYPInvalido
from core.mediciones_pzh import (
    MedicionPZH, MedicionPZHAuditada, auditar_mediciones_pzh, leer_mediciones_pzh)
from core.relaciones_pzh import auditar_relaciones_pzh, leer_relaciones_pzh
from core.importes_certificados_pzh import _prefijo_economico_pzh
from core.auditoria_pzh_ampliada import contrastar_grupos_medicion, contrastar_capitulos
from test_mediciones_pzh import muestra as muestra_medicion


def relacion(sufijo=b''):
    cab = bytearray(600)
    padre = b'CAP'.ljust(13, b' ')
    hijo = b'U'.ljust(15, b' ')
    clave = padre + hijo
    reg = clave + b'\x0e' + struct.pack('<d', 2.5) + sufijo
    fila = struct.pack('<4I', len(reg), 0, 0, 0) + reg
    ptr = struct.pack('<I', len(cab))
    i1 = padre + ptr
    i2 = hijo[:13] + ptr
    i3 = clave + ptr
    fin = len(cab) + len(fila)
    struct.pack_into('<5I', cab, 122, 1, len(cab), fin, fin+len(i1), fin+len(i1+i2))
    struct.pack_into('<I', cab, 214, fin+len(i1+i2+i3))
    return bytes(cab)+fila+i1+i2+i3


class VariantesTest(unittest.TestCase):
    def test_marca_medicion_aislada(self):
        b = bytearray(muestra_medicion())
        b[600+12] = 1
        a, c = auditar_mediciones_pzh(bytes(b))
        self.assertEqual((a.marca, c.marca), (1, 0))
        self.assertEqual(a.medicion.parcial, D(0))
        with self.assertRaises(FormatoCYPInvalido):
            leer_mediciones_pzh(bytes(b))
        b[600+12] = 2
        with self.assertRaises(FormatoCYPInvalido):
            auditar_mediciones_pzh(bytes(b))

    def test_sufijo_relacion_aislado(self):
        b = relacion(b'\x1d\x01\x00')
        r, = auditar_relaciones_pzh(b)
        self.assertEqual(r.relacion.cantidad_presupuesto, D('2.5'))
        self.assertEqual(r.sufijo_opaco, b'\x1d\x01\x00')
        with self.assertRaises(FormatoCYPInvalido):
            leer_relaciones_pzh(b)
        for sufijo in (b'\x1d\x01', b'\x1d\x01\x00\x00', b'\xff\x01\x00'):
            with self.assertRaises(FormatoCYPInvalido):
                auditar_relaciones_pzh(relacion(sufijo))
        with self.assertRaises(FormatoCYPInvalido):
            auditar_relaciones_pzh(b[:-1])

    def test_campo_opaco_no_es_precio(self):
        c = N(identificador=0, codigo=b'A')
        base = b'A'.ljust(13,b' ')
        valor = struct.pack('<d', 12.5)
        r = base + b'\x2a' + valor + b'\x2b' + valor + b'\x3a\x01'
        c2 = _prefijo_economico_pzh(r,c,auditoria=True)
        self.assertIsNone(c2.precio)
        self.assertEqual(dict(c2.campos_previos)[42],valor)
        self.assertEqual(dict(c2.campos_previos)[43],valor)
        with self.assertRaises(FormatoCYPInvalido):
            _prefijo_economico_pzh(r,c)
        for roto in (base+b'\x2a'+valor,base+b'\x2b'+valor,
                     base+b'\x2a'+valor+b'\x2b'+valor[:-1]):
            with self.assertRaises(FormatoCYPInvalido):
                _prefijo_economico_pzh(roto,c,auditoria=True)


class ContrasteTest(unittest.TestCase):
    @staticmethod
    def linea(i, q, marca):
        return MedicionPZHAuditada(
            MedicionPZH(b'CAP',b'U',i,b'',q,None,None,None),marca)

    def test_marca_y_redondeo_por_parcial(self):
        ms = [self.linea(0,D('3.125'),1),self.linea(1,D('1.125'),0),
              self.linea(2,None,1)]
        rs = [N(padre=b'CAP',hijo=b'U',cantidad_presupuesto=D('4.26'))]
        ids = [N(codigo=b'CAP'),N(codigo=b'U')]
        g, = contrastar_grupos_medicion(ms,rs,ids,decimales=2)
        self.assertEqual((g.suma_bruta,g.suma_parciales_redondeados,g.suma_sin_marca),
                         (D('4.250'),D('4.26'),D('1.13')))
        self.assertEqual((g.con_dimensiones,g.marcadas,g.estado),(2,2,'conciliado_a_precision'))
        g, = contrastar_grupos_medicion(ms,rs+rs,ids,decimales=2)
        self.assertEqual(g.estado,'relacion_no_univoca')
        g, = contrastar_grupos_medicion(ms,rs,ids+ids,decimales=2)
        self.assertEqual(g.estado,'identidad_no_univoca')
        g, = contrastar_grupos_medicion(ms[2:],rs,ids,decimales=2)
        self.assertIsNone(g.suma_bruta)
        self.assertEqual(g.estado,'sin_dimensiones')
        g, = contrastar_grupos_medicion(ms,rs,ids,decimales=3)
        self.assertEqual(g.estado,'discrepancia')

    def test_capitulos_ausencia_y_relacion_repetida(self):
        cs = [N(codigo=b'CAP',precio=D('4.26'),campos_previos=((2,b'\x04'),)),
              N(codigo=b'U',precio=D('2.125'),campos_previos=()),
              N(codigo=b'Z',precio=None,campos_previos=())]
        rs = [N(padre=b'CAP',hijo=b'U',cantidad_presupuesto=D(2))]
        c, = contrastar_capitulos(cs,rs)
        self.assertEqual((c.suma_parciales_conocidos,c.estado),(D('4.26'),'conciliado_a_centimos'))
        c, = contrastar_capitulos(cs,rs+[N(padre=b'CAP',hijo=b'Z',cantidad_presupuesto=D(1))])
        self.assertEqual((c.suma_parciales_conocidos,c.incompletas,c.estado),
                         (D('4.26'),1,'incompleto'))
        c, = contrastar_capitulos(cs,rs+rs)
        self.assertIsNone(c.suma_parciales_conocidos)
        self.assertEqual(c.estado,'incompleto')


if __name__ == '__main__':
    unittest.main()
