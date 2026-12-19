# SPDX-License-Identifier: GPL-3.0-or-later
"""Intercambio SQLite entre instalaciones, sin copiar usuarios."""
from pathlib import Path
import sqlite3
import unittest
from core import database as d
from core.exporter import exportar_proyecto_db
from core.ingepresupuestos_db_importer import importar_proyecto_db_directo, listar_proyectos_db
from core.persistencia_nativa_ic import releer_estado_nativo
from core.precision_proyecto import leer_precision
from core.certificacion_nativa_v6 import VarianteNoContrastada
import test_materializacion_nativa_ic as base


class TestPortabilidadNativaIC(unittest.TestCase):
    def setUp(self):
        self.f=base.TestMaterializacionNativaIC()
        self.f.setUp()
        self.addCleanup(self.f.tearDown)
        self.origen=d.DB_PATH
        self.paquete=Path(self.f.temporal.name)/'portable.db'
        self.destino=Path(self.f.temporal.name)/'otra.sqlite'

    def preparar(self,r=None,*,editar=False,**kw):
        z=self.f.materializar(r or base.muestra(q=1.234,importe=2.54),**kw)
        pid=z['proyecto_id'];c=self.f.c
        fid=c.execute("INSERT INTO formulas(proyecto_id,numero,nombre) VALUES (?,1,'Prueba')",(pid,)).lastrowid
        c.execute('INSERT INTO formula_subpresupuestos VALUES (?,NULL)',(fid,))
        c.execute("INSERT INTO formula_monomios(proyecto_id,formula_id,coeficiente) VALUES (?,?,1)",(pid,fid))
        c.execute("INSERT INTO formula_monomio_iu(proyecto_id,formula_id,indice_inei,monto) VALUES (?,?,'01',1)",(pid,fid))
        c.execute("INSERT INTO pie_presupuesto(proyecto_id,rol,nombre) VALUES (?,'director','Prueba')",(pid,))
        if editar:
            f=c.execute('SELECT id FROM partidas WHERE proyecto_id=? AND es_titulo=0 AND es_subanalisis=0',(pid,)).fetchone()[0]
            c.execute('UPDATE partidas SET metrado=3 WHERE id=?',(f,))
        c.commit()
        exportar_proyecto_db(pid,str(self.paquete))
        return pid,d.calcular_totales(pid,c)[1]['total']

    def otra_base(self):
        d.DB_PATH=self.destino;d.init_db()
        c=d.get_db()
        self.addCleanup(c.close)
        c.execute("INSERT INTO usuarios(nombre,email,password_hash) VALUES ('Otro','otro@prueba.invalid','secreto')")
        u=c.execute("INSERT INTO usuarios(nombre,email,password_hash) VALUES ('Local','local@prueba.invalid','secreto')").lastrowid
        p=c.execute("INSERT INTO proyectos(nombre,usuario_id) VALUES ('Existente',?)",(u,)).lastrowid
        c.execute("INSERT INTO partidas(proyecto_id,item,descripcion) VALUES (?,'01','Existente')",(p,))
        c.execute("INSERT INTO formulas(proyecto_id,numero,nombre) VALUES (?,1,'Otra fórmula')",(p,))
        for r in self.f.c.execute('SELECT codigo,tipo,descripcion,unidad FROM recursos'):
            c.execute('INSERT INTO recursos(codigo,tipo,descripcion,unidad,precio) VALUES (?,?,?,?,999)',tuple(r))
        c.commit()
        return c,u

    def test_intercambio_reapertura_edicion_y_colisiones(self):
        pid,total=self.preparar(editar=True)
        with sqlite3.connect(self.paquete) as p:
            self.assertEqual(p.execute('PRAGMA foreign_key_check').fetchall(),[])
            self.assertEqual(p.execute('SELECT COUNT(*) FROM usuarios').fetchone()[0],0)
            self.assertIsNone(p.execute('SELECT propietario_id FROM nativa_ic_proyectos').fetchone()[0])
        self.assertEqual(listar_proyectos_db(str(self.paquete))[0]['cd'],total)
        c,u=self.otra_base()
        antes={x[0] for x in c.execute('SELECT id FROM recursos')}
        contenido=self.paquete.read_bytes()
        for _ in range(2):
            nuevo=importar_proyecto_db_directo(str(self.paquete),pid,propietario_id=u)
            self.assertNotEqual(nuevo,pid)
            self.assertEqual(leer_precision(c,nuevo),self.f.precision)
            self.assertEqual(d.calcular_totales(nuevo,c)[1]['total'],total)
            prop,iid=c.execute('SELECT propietario_id,instantanea_id FROM nativa_ic_proyectos WHERE proyecto_id=?',(nuevo,)).fetchone()
            self.assertEqual(prop,u)
            self.assertTrue(releer_estado_nativo(c,iid)['coincide_auditoria_archivada'])
            ids={r[0] for r in c.execute('SELECT recurso_id FROM nativa_ic_recursos_origen WHERE proyecto_id=?',(nuevo,))}
            self.assertTrue(ids and not ids & antes)
            antes.update(ids)
            f=c.execute('SELECT id FROM formulas WHERE proyecto_id=?',(nuevo,)).fetchone()[0]
            self.assertEqual(c.execute('SELECT formula_id FROM formula_monomios WHERE proyecto_id=?',(nuevo,)).fetchone()[0],f)
            self.assertEqual(c.execute('SELECT formula_id FROM formula_monomio_iu WHERE proyecto_id=?',(nuevo,)).fetchone()[0],f)
            self.assertEqual(c.execute('SELECT COUNT(*) FROM formula_subpresupuestos WHERE formula_id=?',(f,)).fetchone()[0],1)
            self.assertEqual(c.execute('SELECT nombre FROM pie_presupuesto WHERE proyecto_id=?',(nuevo,)).fetchone()[0],'Prueba')
        self.assertEqual(self.paquete.read_bytes(),contenido)
        self.assertEqual(c.execute('SELECT COUNT(*) FROM nativa_ic_instantaneas').fetchone()[0],1)
        self.assertEqual(c.execute('PRAGMA foreign_key_check').fetchall(),[])

    def test_propietario_y_manipulacion_rollback(self):
        pid,_=self.preparar()
        c,u=self.otra_base()
        for owner in (None,999):
            with self.assertRaises(ValueError):
                importar_proyecto_db_directo(str(self.paquete),pid,propietario_id=owner)
        with sqlite3.connect(self.paquete) as p:
            p.execute("UPDATE nativa_ic_blobs SET contenido=X'00' WHERE length(contenido)>0")
        with self.assertRaises(VarianteNoContrastada):
            importar_proyecto_db_directo(str(self.paquete),pid,propietario_id=u)
        self.assertEqual(c.execute('SELECT COUNT(*) FROM proyectos').fetchone()[0],1)
        self.assertIsNone(c.execute("SELECT name FROM sqlite_master WHERE name='nativa_ic_proyectos'").fetchone())

    def test_exportacion_atomica(self):
        pid,_=self.preparar()
        anterior=self.paquete.read_bytes()
        with self.assertRaises(ValueError):
            exportar_proyecto_db(pid,str(self.origen))
        self.f.c.execute("UPDATE nativa_ic_blobs SET contenido=X'00' WHERE length(contenido)>0")
        self.f.c.commit()
        with self.assertRaises(VarianteNoContrastada):
            exportar_proyecto_db(pid,str(self.paquete))
        self.assertEqual(self.paquete.read_bytes(),anterior)


    def test_auxiliar_repetido_y_recalculo(self):
        r=base.muestra(importe=6.24)
        r[b'ICPART']=(base.compuesto(p=(2.08,0,0),base=2.04,hijo=b'AUX'),b'')
        r[b'ICAUX']=(base.compuesto(),b'')
        r[b'IC01']=(base.cap(3,6.24,[base.relacion(b'PART',0x21,1),
                                    base.relacion(b'PART',0x21,2)]),b'')
        pid,total=self.preparar(r)
        c,u=self.otra_base()
        nuevo=importar_proyecto_db_directo(str(self.paquete),pid,propietario_id=u)
        aux=c.execute('SELECT id FROM partidas WHERE proyecto_id=? AND es_subanalisis=1',(nuevo,)).fetchone()[0]
        self.assertEqual(c.execute('SELECT COUNT(*) FROM acu_items WHERE sub_partida_id=?',(aux,)).fetchone()[0],2)
        padres=c.execute('SELECT acu_vinculo FROM partidas WHERE proyecto_id=? AND es_titulo=0 AND es_subanalisis=0',(nuevo,)).fetchall()
        self.assertIsNotNone(padres[0][0])
        self.assertEqual(padres[0][0],padres[1][0])
        d._recalcular_pu(c,aux)
        self.assertEqual(d.calcular_totales(nuevo,c)[1]['total'],total)

    def test_proyecto_historico_y_precision_explicita(self):
        c=self.f.c
        pid=c.execute("INSERT INTO proyectos(nombre,usuario_id) VALUES ('Histórico',?)",(self.f.u,)).lastrowid
        c.execute("INSERT INTO partidas(proyecto_id,item,descripcion,metrado,precio_unitario) VALUES (?,'01','Prueba',1.234,2.06)",(pid,))
        from core.precision_proyecto import guardar_precision
        guardar_precision(c,pid,self.f.precision)
        c.commit()
        exportar_proyecto_db(pid,str(self.paquete))
        c,u=self.otra_base()
        nuevo=importar_proyecto_db_directo(str(self.paquete),pid)
        self.assertIsNone(c.execute('SELECT usuario_id FROM proyectos WHERE id=?',(nuevo,)).fetchone()[0])
        self.assertEqual(leer_precision(c,nuevo),self.f.precision)
        self.assertEqual(d.calcular_totales(nuevo,c)[1]['cd'],2.54)
        self.assertEqual(listar_proyectos_db(str(self.paquete))[0]['cd'],2.54)
