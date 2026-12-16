# SPDX-License-Identifier: GPL-3.0-or-later
import hashlib
import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from zipfile import ZipFile
from test_conversion_v8_bc3 import catalogo
from core.conversion_v8_bc3 import convertir_v8
from core.paquete_v8 import preparar_paquete, contrastar_referencia
from core.lector_cyp import FormatoCYPInvalido


class PaqueteV8Test(unittest.TestCase):
    def test_paquete_preserva_modelo_y_original(self):
        c=catalogo("10.31")
        c.economia.indicadores_pendientes={}
        c.directorios={}
        c.incidencias={"conceptos":4}
        with TemporaryDirectory() as d:
            origen=Path(d)/"origen.zip"
            destino=Path(d)/"resultado.zip"
            referencia=Path(d)/"referencia.bc3"
            origen.write_bytes(b"datos de prueba")
            referencia.write_bytes(convertir_v8(c,divisa="EUR",modo_precio="recalculado").contenido)
            with patch("core.paquete_v8.leer_catalogo_v8",return_value=c):
                informe=preparar_paquete(origen,destino,divisa="EUR",
                                        modo_precio="recalculado",referencia=referencia)
                self.assertEqual(origen.read_bytes(),b"datos de prueba")
                self.assertTrue(informe["importacion_autorizada"])
                self.assertEqual(informe["contraste_bc3"]["coinciden_recalculo"],["U01"])
                self.assertEqual(informe["diferencias"]["U01"],("10.31","10.3","-0.01"))
                with ZipFile(destino) as z:
                    bc=z.read("catalogo.bc3")
                    self.assertIn(b"|10.3||0|",bc)
                    self.assertEqual(hashlib.sha256(bc).hexdigest(),informe["sha256_bc3"])
                    modelo=json.loads(z.read("modelo_recuperado.json"))
                    self.assertEqual(modelo["conceptos"]["U01"]["precio"],"10.31")
                    self.assertEqual(len(modelo["relaciones_ordenadas"]),6)
                    self.assertEqual(json.loads(z.read("informe.json"))["modo_precio"],"recalculado")
                anterior=destino.read_bytes()
                with self.assertRaises(FormatoCYPInvalido):
                    preparar_paquete(origen,destino,divisa="EUR")
                self.assertEqual(destino.read_bytes(),anterior)

    def test_referencia_no_reemplaza_precio_nativo(self):
        c=catalogo("10.31")
        r=convertir_v8(c,divisa="EUR")
        with TemporaryDirectory() as d:
            p=Path(d)/"referencia.bc3"
            p.write_bytes(r.contenido)
            prueba=contrastar_referencia(r,p)
            self.assertFalse(prueba["coinciden_recalculo"])
            self.assertEqual(prueba["pendientes"],{"U01":"10.31"})


if __name__=="__main__":
    unittest.main()
