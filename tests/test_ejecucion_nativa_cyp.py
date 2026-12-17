# SPDX-License-Identifier: GPL-3.0-or-later
import sqlite3
import unittest
from contextlib import closing
from core.importacion_obra_cyp import preparar_obra_cyp,guardar_archivo_obra_cyp
from core.ejecucion_nativa_cyp import tiene_historial_nativo,consultar_ejecucion_nativa
from core.lector_cyp import FormatoCYPInvalido
from test_importacion_obra_cyp import componentes

class EjecucionNativaTest(unittest.TestCase):
    def test_historial_independiente_y_fuente_inmutable(self):
        with closing(sqlite3.connect(":memory:")) as c,c:
            self.assertFalse(tiene_historial_nativo(c,1))
            self.assertIsNone(consultar_ejecucion_nativa(c,1))
            p=preparar_obra_cyp(*componentes())
            a=guardar_archivo_obra_cyp(c,p,confirmar=True)
            c.execute("CREATE TABLE proyectos_nativos_cyp (proyecto_id INTEGER,archivo_id INTEGER,mapa_json TEXT)")
            c.execute("INSERT INTO proyectos_nativos_cyp VALUES (1,?,?)",(a,'{"alcance":"presupuesto_indexado"}'))
            r=consultar_ejecucion_nativa(c,1)
            self.assertEqual(r["acumulado"],"62.50")
            self.assertEqual(r["historial"],[{"ordinal":1,"acumulado":"62.5","impuesto_pct":"18.0"}])
            self.assertEqual(r["partidas"][0]["codigo"],"U")
            self.assertEqual(r["partidas"][0]["item"],"001.001")
            self.assertEqual(r["diferencia"],"0.00")
            self.assertFalse(r["integrado_en_valorizaciones"])
            self.assertIsNone(consultar_ejecucion_nativa(c,2))
            c.execute("UPDATE archivos_obra_cyp SET dat=? WHERE id=?",(b"alterado",a))
            with self.assertRaises(FormatoCYPInvalido):
                consultar_ejecucion_nativa(c,1)

if __name__=="__main__":
    unittest.main()
