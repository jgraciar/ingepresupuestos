# SPDX-License-Identifier: GPL-3.0-or-later
import unittest
from decimal import Decimal
from types import SimpleNamespace
from unittest.mock import patch
from scripts import auditar_muestras_presto as a


class AuditoriaMuestrasTest(unittest.TestCase):
    def test_error_de_relaciones_no_oculta_certificaciones(self):
        concepto = SimpleNamespace(codigo=b'P',precio=Decimal('2'))
        linea = SimpleNamespace(fase=3,parcial=Decimal('4'))
        with patch.object(a,'auditar_pie_pzh',side_effect=ValueError('pie desconocido')), \
             patch.object(a,'leer_identidades_pzh',return_value=[concepto]), \
             patch.object(a,'auditar_conceptos_economicos_pzh',return_value=[concepto]), \
             patch.object(a,'auditar_relaciones_pzh',side_effect=ValueError('campo desconocido')), \
             patch.object(a,'auditar_mediciones_pzh',return_value=[]), \
             patch.object(a,'leer_certificaciones_pzh',return_value=[linea]), \
             patch.object(a,'auditar_obra_pzh_ampliada',side_effect=ValueError('campo desconocido')), \
             patch.object(a,'resumir_certificaciones',return_value=((1,Decimal(0),0,0),(2,Decimal(0),0,0),(3,Decimal(8),0,8))):
            r=a.auditar_archivo(bytes(4))
        c=r['componentes']
        self.assertEqual(c['relaciones']['estado'],'no_contrastado')
        self.assertEqual(c['registros_certificacion']['datos']['numericos_por_fase'],{3:1})
        self.assertEqual(c['importes_provisionales_precios_actuales']['datos'],[{'fase':3,'importe_calculado':Decimal(8)}])
        self.assertFalse(r['importacion_autorizada'])

    def test_no_deduce_formato_por_extension(self):
        r=a.auditar_archivo(b'MZ'+bytes(50))
        self.assertEqual(r['formato'],'no_contrastado')
        self.assertFalse(r['importacion_autorizada'])


if __name__=='__main__':unittest.main()
