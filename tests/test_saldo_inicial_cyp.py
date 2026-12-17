# SPDX-License-Identifier: GPL-3.0-or-later
from pathlib import Path
from tempfile import TemporaryDirectory
import json
import unittest
from unittest.mock import patch
from core import database as db
from core import valorizacion as V
from core.importacion_obra_cyp import preparar_obra_cyp,guardar_archivo_obra_cyp
from core.saldo_inicial_cyp import activar_saldo_inicial,leer_saldo_inicial
from core.lector_cyp import FormatoCYPInvalido
from test_importacion_obra_cyp import componentes

class SaldoInicialCYPTest(unittest.TestCase):
    def setUp(self):
        tmp=TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        for k,v in (("DB_PATH",Path(tmp.name)/"test.sqlite"),("al_guardar",None),
                    ("_DECIMALES_PPTO",2),("_DECIMALES_METRADO",2),
                    ("_DECIMALES_CANT_ACU",{"MO":4,"MAT":4,"EQ":4,"SC":4})):
            p=patch.object(db,k,v)
            p.start()
            self.addCleanup(p.stop)
        db.init_db()
        self.c=db.get_db()
        self.addCleanup(self.c.close)
        c=self.c
        self.pid=c.execute("INSERT INTO proyectos (nombre,moneda) VALUES ('Obra de prueba','Euros')").lastrowid
        self.part=c.execute("""INSERT INTO partidas (proyecto_id,item,descripcion,unidad,metrado,precio_unitario)
            VALUES (?,'001.001','Unidad','ud',100,3.5)""",(self.pid,)).lastrowid
        p=preparar_obra_cyp(*componentes())
        a=guardar_archivo_obra_cyp(c,p,confirmar=True)
        c.execute("""CREATE TABLE proyectos_nativos_cyp (
            proyecto_id INTEGER PRIMARY KEY,archivo_id INTEGER,mapa_json TEXT)""")
        c.execute("INSERT INTO proyectos_nativos_cyp VALUES (?,?,?)",(self.pid,a,json.dumps({
            "alcance":"presupuesto_indexado","partidas":{"001.001":[self.part,b"ICU".hex()]}})))
        c.commit()

    def activar(self):
        return activar_saldo_inicial(self.c,self.pid,fecha_corte="2020-06-30",
            ultima_certificacion=4,confirmar=True)

    def test_saldo_historico_y_nuevos_periodos_sin_duplicar(self):
        d=self.activar()
        self.assertEqual(d["acumulado"],"62.50")
        self.assertEqual(leer_saldo_inicial(self.c,self.pid),d)
        with self.assertRaises(FormatoCYPInvalido):
            self.activar()
        self.c.commit()
        with patch("core.parte_diario.sincronizar_valorizacion"):
            with self.assertRaises(V.PeriodoInvalido):
                V.crear_valorizacion(self.pid,"2020-06-30","2020-07-31")
            with self.assertRaises(V.PeriodoInvalido):
                V.crear_valorizacion(self.pid)
            v=V.crear_valorizacion(self.pid,"2020-07-01","2020-07-31")
            self.assertEqual(V.get_valorizacion(v)["numero"],5)
            self.assertTrue(V.set_metrado_ejecutado(v,self.part,2))
            f,r=V.get_valorizacion_detalle(v,incluir_reajuste=False)
            self.assertEqual((r["ant_val"],r["act_val"],r["acu_val"],r["saldo_inicial"]),(62.5,7,69.5,62.5))
            self.assertEqual((f[0]["ant_metr"],f[0]["acu_metr"]),(25,27))
            V.cerrar_valorizacion(v)
            self.c.execute("UPDATE partidas SET precio_unitario=4 WHERE id=?",(self.part,))
            self.c.commit()
            v2=V.crear_valorizacion(self.pid,"2020-08-01","2020-08-31")
            V.set_metrado_ejecutado(v2,self.part,1)
            _,r=V.get_valorizacion_detalle(v2,incluir_reajuste=False)
            self.assertEqual((r["ant_val"],r["act_val"],r["acu_val"]),(69.5,4,73.5))

    def test_rechaza_periodos_previos_y_recuperacion_parcial(self):
        self.c.execute("UPDATE proyectos_nativos_cyp SET mapa_json=?",(json.dumps({
            "alcance":"recuperacion_indexada","partidas":{"001.001":[self.part,b"ICU".hex()]}}),))
        with self.assertRaises(FormatoCYPInvalido):
            self.activar()
        self.assertIsNone(leer_saldo_inicial(self.c,self.pid))
        self.c.execute("INSERT INTO valorizaciones (proyecto_id,numero) VALUES (?,1)",(self.pid,))
        with self.assertRaisesRegex(FormatoCYPInvalido,"Ya existen"):
            self.activar()

if __name__=="__main__":
    unittest.main()
