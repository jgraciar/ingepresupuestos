# SPDX-License-Identifier: GPL-3.0-or-later
"""Intercambio de obras en ejecución con el esquema y motor reales."""
from pathlib import Path
import tempfile
import hashlib
import sqlite3
import unittest
from core import database as d
from core import valorizacion as v
from core.exporter import exportar_proyecto_db
from core.ingepresupuestos_db_importer import importar_proyecto_db_directo
from core.precision_proyecto import PrecisionProyecto, guardar_precision


class TestPortabilidadEjecucion(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.old=d.DB_PATH
        self.addCleanup(setattr,d,'DB_PATH',self.old)
        self.a=Path(self.temp.name)/'original.sqlite'
        self.b=Path(self.temp.name)/'destino.sqlite'
        self.p=Path(self.temp.name)/'proyecto.db'
        d.DB_PATH=self.a;d.init_db()
        c=self.c=d.get_db()
        self.addCleanup(c.close)
        self.pid=c.execute("INSERT INTO proyectos(nombre,estado) VALUES ('Obra','ejecutado')").lastrowid
        guardar_precision(c,self.pid,PrecisionProyecto(monto=2,pu=3,metrado=3))
        self.part=c.execute("""INSERT INTO partidas(proyecto_id,item,descripcion,unidad,metrado,precio_unitario)
                       VALUES (?,'01','Excavación','m3',100,2.06)""",(self.pid,)).lastrowid
        self.r=c.execute("""INSERT INTO recursos(codigo,tipo,descripcion,unidad,precio)
                        VALUES ('0200001','MAT','Material consumido','u',7)""").lastrowid
        self.v1=c.execute("""INSERT INTO valorizaciones(proyecto_id,numero,periodo_desde,periodo_hasta,estado,notas)
                        VALUES (?,1,'2026-03-01','2026-03-31','cerrada','Registro anterior')""",(self.pid,)).lastrowid
        c.execute("""INSERT INTO valorizacion_detalle(valorizacion_id,partida_id,metrado_periodo,origen,pu_cerrado)
                     VALUES (?,?,1.234,'diario',2.06)""",(self.v1,self.part))
        self.v2=c.execute("""INSERT INTO valorizaciones(proyecto_id,numero,periodo_desde,periodo_hasta)
                     VALUES (?,2,'2026-04-01','2026-04-30')""",(self.pid,)).lastrowid
        c.execute("INSERT INTO valorizacion_detalle(valorizacion_id,partida_id,metrado_periodo) VALUES (?,?,2.345)",(self.v2,self.part))
        # Un cambio posterior del presupuesto no debe revalorizar el cierre.
        c.execute('UPDATE partidas SET precio_unitario=3.123 WHERE id=?',(self.part,))
        parte=c.execute("INSERT INTO parte_diario(proyecto_id,fecha,estado,observaciones) VALUES (?,'2026-03-02','cerrado','Parte real de prueba')",(self.pid,)).lastrowid
        c.execute('INSERT INTO parte_diario_metrado(parte_id,partida_id,metrado_dia) VALUES (?,?,1.234)',(parte,self.part))
        c.execute("""INSERT INTO parte_diario_metrado_detalle
            (parte_id,partida_id,orden,descripcion,n_elementos,largo,parcial)
            VALUES (?,?,1,'Tramo',2,.617,1.234)""",(parte,self.part))
        c.execute("""INSERT INTO parte_diario_recurso(parte_id,clase,recurso_id,descripcion,unidad,cantidad)
            VALUES (?,'insumo',?,'Material consumido','u',1)""",(parte,self.r))
        c.execute("""INSERT INTO parte_diario_recurso(parte_id,clase,descripcion,unidad,cantidad)
            VALUES (?,'mo','Manual','hh',2)""",(parte,))
        req=c.execute("INSERT INTO requerimientos(proyecto_id,numero,estado) VALUES (?,1,'cerrado')",(self.pid,)).lastrowid
        c.execute("""INSERT INTO requerimiento_detalle(requerimiento_id,tipo,recurso_id,descripcion,unidad,cantidad)
            VALUES (?,'mat',?,'Material consumido','u',5)""",(req,self.r))
        c.execute("""INSERT INTO almacen_ingreso(proyecto_id,recurso_id,descripcion,unidad,cantidad)
            VALUES (?,?,'Material consumido','u',6)""",(self.pid,self.r))
        c.execute("INSERT INTO curva_reprogramada(proyecto_id,period_days,periodo_idx,pct_real) VALUES (?,31,1,7.125)",(self.pid,))
        documento='{"version":1,"prueba":"archivo congelado"}'
        c.execute("INSERT INTO complementos_certificaciones(proyecto_id,complemento,numero,contenido,huella) VALUES (?,'informes-espana',1,?,?)",
                  (self.pid,documento,hashlib.sha256(documento.encode()).hexdigest()))
        c.commit()

    def destino(self):
        d.DB_PATH=self.b;d.init_db()
        c=d.get_db();self.addCleanup(c.close)
        p=c.execute("INSERT INTO proyectos(nombre) VALUES ('Otro')").lastrowid
        f=c.execute("INSERT INTO partidas(proyecto_id,item,descripcion) VALUES (?,'01','Otra')",(p,)).lastrowid
        val=c.execute("INSERT INTO valorizaciones(proyecto_id,numero) VALUES (?,1)",(p,)).lastrowid
        c.execute("INSERT INTO valorizacion_detalle(valorizacion_id,partida_id,metrado_periodo) VALUES (?,?,100)",(val,f))
        c.execute("INSERT INTO parte_diario(proyecto_id,fecha) VALUES (?,'2026-03-02')",(p,))
        c.execute("INSERT INTO requerimientos(proyecto_id,numero) VALUES (?,1)",(p,))
        r=c.execute("INSERT INTO recursos(codigo,tipo,descripcion,unidad,precio) VALUES ('0200001','MAT','Material consumido','u',999)").lastrowid
        c.commit()
        return c,p,r

    def test_intercambio_cierre_y_diario(self):
        pre=[v.get_valorizacion_detalle(vid,incluir_reajuste=False,conn=self.c)[1] for vid in (self.v1,self.v2)]
        self.assertEqual(pre[0]['act_val'],2.54)
        self.assertEqual(pre[1]['ant_val'],2.54)
        self.assertEqual(pre[1]['act_val'],7.32)
        exportar_proyecto_db(self.pid,str(self.p))
        with sqlite3.connect(self.p) as e:
            self.assertEqual(e.execute('PRAGMA foreign_key_check').fetchall(),[])
            self.assertEqual(e.execute('SELECT COUNT(*) FROM recursos').fetchone()[0],1)
        c,p,r=self.destino()
        nuevo=importar_proyecto_db_directo(str(self.p),self.pid)
        self.assertNotEqual(nuevo,p)
        vals=c.execute('SELECT id FROM valorizaciones WHERE proyecto_id=? ORDER BY numero',(nuevo,)).fetchall()
        post=[v.get_valorizacion_detalle(x[0],incluir_reajuste=False,conn=c)[1] for x in vals]
        self.assertEqual(pre,post)
        self.assertEqual(tuple(c.execute('SELECT contenido,huella FROM complementos_certificaciones WHERE proyecto_id=?',(nuevo,)).fetchone()),tuple(self.c.execute('SELECT contenido,huella FROM complementos_certificaciones WHERE proyecto_id=?',(self.pid,)).fetchone()))
        parte=c.execute('SELECT id,estado FROM parte_diario WHERE proyecto_id=?',(nuevo,)).fetchone()
        self.assertEqual(parte['estado'],'cerrado')
        part=c.execute('SELECT id FROM partidas WHERE proyecto_id=?',(nuevo,)).fetchone()[0]
        self.assertEqual(tuple(c.execute('SELECT partida_id,parcial FROM parte_diario_metrado_detalle WHERE parte_id=?',(parte['id'],)).fetchone()),(part,1.234))
        recurso=c.execute('SELECT recurso_id FROM parte_diario_recurso WHERE parte_id=? AND clase=\'insumo\'',(parte['id'],)).fetchone()[0]
        self.assertNotEqual(recurso,r)
        self.assertEqual(c.execute('SELECT precio FROM recursos WHERE id=?',(recurso,)).fetchone()[0],7)
        self.assertIsNone(c.execute('SELECT recurso_id FROM parte_diario_recurso WHERE parte_id=? AND clase=\'mo\'',(parte['id'],)).fetchone()[0])
        self.assertEqual(c.execute('SELECT recurso_id FROM almacen_ingreso WHERE proyecto_id=?',(nuevo,)).fetchone()[0],recurso)
        self.assertEqual(c.execute('SELECT rd.recurso_id FROM requerimiento_detalle rd JOIN requerimientos q ON q.id=rd.requerimiento_id WHERE q.proyecto_id=?',(nuevo,)).fetchone()[0],recurso)
        self.assertEqual(c.execute('SELECT pct_real FROM curva_reprogramada WHERE proyecto_id=?',(nuevo,)).fetchone()[0],7.125)
        self.assertEqual(c.execute('PRAGMA foreign_key_check').fetchall(),[])
        # Revalorización explícita de la obra abierta tras una edición,
        # sin alterar el PU congelado ni la certificación antigua.
        c.execute('UPDATE partidas SET precio_unitario=8 WHERE id=?',(part,))
        self.assertEqual(v.get_valorizacion_detalle(vals[0][0],incluir_reajuste=False,conn=c)[1]['act_val'],2.54)
        self.assertEqual(v.get_valorizacion_detalle(vals[1][0],incluir_reajuste=False,conn=c)[1]['act_val'],18.76)

    def test_rechaza_precio_cierre_ausente(self):
        exportar_proyecto_db(self.pid,str(self.p))
        original=self.p.read_bytes()
        self.c.execute('UPDATE valorizacion_detalle SET pu_cerrado=NULL WHERE valorizacion_id=?',(self.v1,))
        self.c.commit()
        with self.assertRaisesRegex(ValueError,'precio histórico'):
            exportar_proyecto_db(self.pid,str(self.p))
        self.assertEqual(original,self.p.read_bytes())

    def test_rechaza_referencia_ajena_y_revierte(self):
        exportar_proyecto_db(self.pid,str(self.p))
        with sqlite3.connect(self.p) as e:
            externo=e.execute("INSERT INTO proyectos(nombre) VALUES ('Ajeno')").lastrowid
            part=e.execute("INSERT INTO partidas(proyecto_id,item,descripcion) VALUES (?,'01','Ajena')",(externo,)).lastrowid
            e.execute('UPDATE valorizacion_detalle SET partida_id=? WHERE valorizacion_id=?',(part,self.v1))
        c,p,r=self.destino()
        with self.assertRaisesRegex(ValueError,'sin correspondencia'):
            importar_proyecto_db_directo(str(self.p),self.pid)
        self.assertEqual(c.execute('SELECT COUNT(*) FROM proyectos').fetchone()[0],1)
        self.assertEqual(c.execute('SELECT COUNT(*) FROM valorizaciones').fetchone()[0],1)
        self.assertEqual(c.execute('SELECT COUNT(*) FROM recursos').fetchone()[0],1)


    def test_rechaza_archivo_complemento_alterado(self):
        exportar_proyecto_db(self.pid,str(self.p))
        with sqlite3.connect(self.p) as e:
            e.execute("UPDATE complementos_certificaciones SET contenido='alterado'")
        c,p,r=self.destino()
        with self.assertRaisesRegex(ValueError,'archivada alterada'):
            importar_proyecto_db_directo(str(self.p),self.pid)
        self.assertEqual(c.execute('SELECT COUNT(*) FROM proyectos').fetchone()[0],1)
