# SPDX-License-Identifier: GPL-3.0-or-later
"""Pruebas sintéticas de lectura BC3 sin muestras ni código de terceros."""
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from core.bc3_importer import leer_bc3


def leer(*registros):
    with TemporaryDirectory() as carpeta:
        ruta = Path(carpeta) / "limite.bc3"
        ruta.write_text("\n".join(("~V||FIEBDC-3/2020|Prueba||ANSI|", *registros)), encoding="cp1252")
        return leer_bc3(str(ruta))


class RegistrosLimite(unittest.TestCase):
    def test_codigos_numericos_y_rendimientos(self):
        datos = leer(
            "~C|P|ud|Partida|0||0|",
            "~C|1001|ud|Recurso A|2||3|",
            "~C|1002|ud|Recurso B|2||3|",
            "~C|1003|ud|Recurso C|2||3|",
            r"~D|P|1001\1\-2.5\1002\1\0\1003\1\6990\|",
        )
        self.assertEqual([(h, r) for h, f, r, p in datos["descomp"]["P"]],
                         [("1001", -2.5), ("1002", 0), ("1003", 6990)])

    def test_rendimiento_vacio_explicito(self):
        datos = leer("~C|P|ud|Partida|0||0|",
                     "~C|A|ud|A|2||3|", "~C|B|ud|B|3||3|",
                     r"~D|P|A\1\\B\1\2\|")
        self.assertEqual(datos["descomp"]["P"],
                         [("A", 1.0, 1.0, []), ("B", 1.0, 2.0, [])])

    def test_medicion_complementaria(self):
        datos = leer("~C|P|ud|Partida|0||0|",
                     r"~M|CAP\P|1\1\|3|\Primera\1\\\\|",
                     r"~N|CAP\P|1\1\|3|\Segunda\2\\\\|")
        self.assertEqual(len(datos["mediciones"]), 1)
        self.assertEqual([x[1] for x in datos["mediciones"][0]["lineas"]],
                         ["Primera", "Segunda"])

    def test_descomposicion_complementaria(self):
        datos = leer("~C|P|ud|Partida|0||0|",
                     "~C|A|ud|A|2||3|", "~C|B|ud|B|3||3|",
                     r"~D|P|A\1\2\|", r"~Y|P|B\1\3\|")
        self.assertEqual(datos["descomp"]["P"],
                         [("A", 1.0, 2.0, []), ("B", 1.0, 3.0, [])])


if __name__ == "__main__":
    unittest.main()
