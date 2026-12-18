# SPDX-License-Identifier: GPL-3.0-or-later
"""Procedencia del registro económico: no equiparar ausencia y cero."""
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from core.bc3_importer import leer_bc3, import_bc3_presupuesto


class PorcentajesOrigen(unittest.TestCase):
    def leer(self, *registros):
        with TemporaryDirectory() as carpeta:
            ruta = Path(carpeta) / 'obra.bc3'
            ruta.write_text('\n'.join((
                '~V||FIEBDC-3/2002|Prueba||ANSI|',
                '~C|RAIZ##||Obra|20||0|', '~C|CAP#||Capítulo|20||0|',
                '~C|P|ud|Partida|10||0|', r'~D|RAIZ|CAP\1\1\|',
                r'~D|CAP|P\1\2\|', *registros)), encoding='cp1252')
            return leer_bc3(str(ruta))

    def test_sin_registro_k(self):
        datos = self.leer()
        self.assertTrue(all(v == {'texto': None, 'valor': None}
                            for v in datos['k_origen'].values()))

    def test_formato_corto_omite_porcentajes(self):
        datos = self.leer(r'~K|\2\2\3\2\2\2\2\EUR\|0|')
        self.assertEqual(datos['k_origen']['ci'], {'texto': '0', 'valor': 0.0})
        self.assertEqual(datos['k_origen']['gg'], {'texto': None, 'valor': None})
        self.assertEqual(datos['k_origen']['iva'], {'texto': None, 'valor': None})
        self.assertEqual(datos['k']['gg'], 0.0)
        self.assertEqual(datos['divisa'], 'EUR')

    def test_ceros_explicitos(self):
        datos = self.leer(r'~K||0\0\0\0\0|')
        self.assertTrue(all(v == {'texto': '0', 'valor': 0.0}
                            for v in datos['k_origen'].values()))

    def test_vacio_interno_y_decimal(self):
        datos = self.leer(r'~K||0\13,5\\0\21.5|')
        self.assertEqual(datos['k_origen']['bi'], {'texto': '', 'valor': None})
        self.assertEqual(datos['k_origen']['gg'], {'texto': '13,5', 'valor': 13.5})
        self.assertEqual(datos['k']['iva'], 21.5)

    def test_invalido_no_se_convierte_en_numero(self):
        datos = self.leer(r'~K||0\13%\NaN\0\2+3|')
        for k in ('gg', 'bi', 'iva'):
            self.assertIsNone(datos['k_origen'][k]['valor'])
            self.assertNotEqual(datos['k_origen'][k]['texto'], '')
            self.assertEqual(datos['k'][k], 0)

    def test_registros_sucesivos(self):
        datos = self.leer(r'~K||0\13\6\0\21|', r'~K||0|')
        self.assertIsNone(datos['k_origen']['gg']['valor'])
        self.assertEqual(datos['k']['gg'], 0)

    def test_proyeccion_advierte_sin_activar_pie(self):
        datos = self.leer(r'~K||0\13\\0\error|')
        with (patch('core.database.get_decimales_metrado', return_value=2),
              patch('core.bc3_importer._asignar_codigos')):
            info, *_ = import_bc3_presupuesto('obra.bc3', datos)
        self.assertFalse(info['pie_activo_default'])
        self.assertEqual(info['gf_pct'], 13)
        self.assertEqual(info['bc3_k_origen'], datos['k_origen'])
        self.assertTrue(any('no declarados' in a and 'BI' in a for a in info['bc3_avisos']))
        self.assertTrue(any('inválidos' in a and 'IVA' in a for a in info['bc3_avisos']))


if __name__ == '__main__':
    unittest.main()
