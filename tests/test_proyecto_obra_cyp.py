# SPDX-License-Identifier: GPL-3.0-or-later
import struct
import json
import unittest
from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from core import database as db
from core.config import MONEDAS
from core.lector_cyp import RegistroCYP,FormatoCYPInvalido
from core.importacion_obra_cyp import preparar_obra_cyp,recuperar_archivo_obra_cyp
from core.proyecto_obra_cyp import importar_proyecto_cyp
from test_conceptos_obra_cyp import concepto
from test_economia_obra_cyp import configuracion
from test_tablas_medicion_cyp import tabla,linea
from test_lector_cyp import entrada,indice

def con(k,t,p,rel=()):
    r=concepto(12,k,t,rel)
    bruto=bytes(r.principal).replace(struct.pack("<d",12.5),struct.pack("<d",p),1)
    return RegistroCYP(r.clave,memoryview(bruto),r.secundario)

def fuente(diferencia=False,hueco=False):
    med=b"MEDCER00000001"
    tab=b"TBLMED00000001"
    t=tabla([linea(1,[2.5],b"Tramo",v=2)],v=2)
    t=RegistroCYP(tab,t.principal,t.secundario)
    bruto=b"\xff\xff\x02\x00"+struct.pack("<I",1)+b"\0"+struct.pack("<dd",2.5,0)
    bruto+=b"\1"+struct.pack("<H",len(tab))+tab+bytes(9)
    m=RegistroCYP(med,memoryview(bruto),memoryview(b""))
    rs=[con(b"\1",7,31.89 if diferencia else 31.88,[(b"CAP",None,1)]),
        con(b"CAP",3,31.88,[(b"U",med,2.5)]),
        con(b"U",2,12.5,[(b"AUX",None,1.25)]),
        con(b"AUX",2,10,[(b"M",None,2)]),con(b"M",48,5),
        configuracion(15,2),t,m]
    dat=b"residuo" if hueco else b""
    es=[]
    for r in rs:
        es.append(entrada(r.clave,len(dat),len(r.principal)))
        dat+=bytes(r.principal)
    return preparar_obra_cyp(b"descriptor",indice(dat,es),dat)

class ProyectoObraCYPTest(unittest.TestCase):
    def setUp(self):
        tmp=TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        for k,v in (("DB_PATH",Path(tmp.name)/"test.sqlite"),("al_guardar",None),
                    ("_DECIMALES_PPTO",2),("_DECIMALES_METRADO",3),
                    ("_DECIMALES_CANT_ACU",{"MO":4,"MAT":4,"EQ":4,"SC":4})):
            p=patch.object(db,k,v)
            p.start()
            self.addCleanup(p.stop)
        db.init_db()
        # La inicialización carga los valores persistidos, que tienen prioridad.
        db.set_config('decimales_metrado','3')
        db.set_decimales_metrado(3)
        self.assertEqual(db.get_decimales_metrado(),3)

    def test_proyecto_editable_auxiliar_indirectos_y_medicion(self):
        p=fuente()
        with closing(db.get_db()) as c,c:
            r=importar_proyecto_cyp(c,p,confirmar=True,moneda=next(iter(MONEDAS)),
                                    seleccion_mediciones={b"MEDCER00000001".hex():0})
            self.assertEqual((r["partidas"],r["capitulos"],r["auxiliares"],r["mediciones_editables"]),(1,1,1,1))
            self.assertEqual(r["pem"],"31.88")
            pid=r["proyecto_id"]
            filas,total=db.calcular_totales(pid,conn=c)
            self.assertAlmostEqual(total["cd"],31.88)
            part=next(x["partida"] for x in filas if not x["partida"]["es_titulo"])
            self.assertEqual(part["precio_unitario"],12.75)
            self.assertEqual(c.execute("SELECT COUNT(*) FROM acu_items WHERE partida_id=? AND sub_partida_id IS NOT NULL",(part["id"],)).fetchone()[0],1)
            self.assertEqual(c.execute("SELECT parcial FROM metrados_detalle WHERE partida_id=?",(part["id"],)).fetchone()[0],2.5)
            self.assertEqual(c.execute("SELECT COUNT(*) FROM proyectos_nativos_cyp").fetchone()[0],1)
            self.assertEqual(c.execute("SELECT COUNT(*) FROM valorizaciones WHERE proyecto_id=?",(pid,)).fetchone()[0],0)

    def test_recuperacion_indexada_explicita_y_original_intacto(self):
        p=fuente(hueco=True)
        with closing(db.get_db()) as c,c:
            with self.assertRaisesRegex(FormatoCYPInvalido,"huecos no indexados"):
                importar_proyecto_cyp(c,p,confirmar=True,moneda="Euros")
            with self.assertRaisesRegex(FormatoCYPInvalido,"diferencias económicas"):
                importar_proyecto_cyp(c,fuente(diferencia=True,hueco=True),
                    confirmar=True,moneda="Euros",aceptar_recuperacion_indexada=True)
            r=importar_proyecto_cyp(c,p,confirmar=True,moneda="Euros",
                aceptar_recuperacion_indexada=True)
            self.assertEqual(r["alcance"],"recuperacion_indexada")
            self.assertEqual(r["bytes_no_indexados"],7)
            original=recuperar_archivo_obra_cyp(c,r["archivo_id"])
            self.assertEqual(original.componentes,p.componentes)
            traza=json.loads(c.execute("SELECT mapa_json FROM proyectos_nativos_cyp WHERE proyecto_id=?",
                (r["proyecto_id"],)).fetchone()[0])
            self.assertEqual(traza["huecos_no_indexados"],[[0,7]])
            self.assertEqual(traza["alcance"],"recuperacion_indexada")
            self.assertFalse(traza["certificaciones_activas_importadas"])

    def test_rechaza_precision_distinta(self):
        with closing(db.get_db()) as c,c, patch.object(db,"_DECIMALES_METRADO",2):
            with self.assertRaisesRegex(FormatoCYPInvalido,"precisión activa"):
                importar_proyecto_cyp(c,fuente(),confirmar=True,moneda="Euros")

    def test_rollback_y_no_fuerza_diferencias(self):
        with closing(db.get_db()) as c,c:
            antes=c.execute("SELECT COUNT(*) FROM proyectos").fetchone()[0]
            for p,sel in ((fuente(True),{}),(fuente(),{b"MEDCER00000001".hex():99})):
                with self.assertRaises(FormatoCYPInvalido):
                    importar_proyecto_cyp(c,p,confirmar=True,moneda=next(iter(MONEDAS)),
                                            seleccion_mediciones=sel)
                self.assertEqual(c.execute("SELECT COUNT(*) FROM proyectos").fetchone()[0],antes)
                self.assertIsNone(c.execute("SELECT name FROM sqlite_master WHERE name='archivos_obra_cyp'").fetchone())

if __name__=="__main__":
    unittest.main()
