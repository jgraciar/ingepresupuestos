# SPDX-License-Identifier: GPL-3.0-or-later
"""Pruebas dirigidas sobre el esquema real de la app (SQLite temporal)."""
from decimal import Decimal as D
from pathlib import Path
import sqlite3
import tempfile
import unittest
from core import database as d
from core.certificacion_nativa_v6 import VarianteNoContrastada
from core.materializacion_nativa_ic import materializar_presupuesto_archivado
from core.persistencia_nativa_ic import archivar_estado_nativo
from core.precision_proyecto import (
    PrecisionProyecto, leer_precision, guardar_precision, usar_precision_proyecto,
)
from test_proyeccion_presupuesto_nativo_ic import muestra
from test_descompuestos_obra_ic import compuesto, recurso, linea
from test_contraste_presupuesto_ic17 import cap, relacion


class TestMaterializacionNativaIC(unittest.TestCase):
    def setUp(self):
        self.temporal=tempfile.TemporaryDirectory()
        self.path=d.DB_PATH;self.dm=d.get_decimales_metrado();self.dp=d.get_decimales_ppto()
        self.ac={t:d.get_decimales_cant_acu(t) for t in ('MO','MAT','EQ','SC','OTRO')}
        d.DB_PATH=Path(self.temporal.name)/'base.sqlite';d.init_db()
        self.c=d.get_db()
        self.u=self.c.execute("""INSERT INTO usuarios(nombre,email,password_hash)
                VALUES ('Prueba','p@contraste.invalid','sin-autenticacion')""").lastrowid
        self.c.commit()
        self.precision=PrecisionProyecto(metrado=3,pu=3)

    def tearDown(self):
        self.c.close();d.DB_PATH=self.path
        d.set_decimales_metrado(self.dm);d.set_decimales_ppto(self.dp)
        for t,n in self.ac.items():d.set_decimales_cant_acu(n,t)
        self.temporal.cleanup()

    def archivar(self,r):
        return archivar_estado_nativo(self.c,r,origen='prueba',decimales=3)

    def materializar(self,r,**kw):
        return materializar_presupuesto_archivado(self.c,self.archivar(r),propietario_id=self.u,
                    precision=self.precision,**kw)

    def test_precision_independiente_reapertura_y_edicion(self):
        z=self.materializar(muestra(q=1.234,importe=2.54))
        pid=z['proyecto_id'];self.assertEqual(z['total'],D('2.54'))
        otro=self.c.execute("INSERT INTO proyectos(nombre,usuario_id) VALUES ('Anterior',?)",(self.u,)).lastrowid
        self.c.execute("INSERT INTO partidas(proyecto_id,item,descripcion,metrado,precio_unitario) VALUES (?,'01','Prueba',1.234,2.06)",(otro,))
        self.c.commit();self.c.close();self.c=d.get_db()
        d.set_decimales_metrado(2);d.set_decimales_cant_acu(2)
        self.assertEqual(leer_precision(self.c,pid),self.precision)
        self.assertEqual(d.calcular_totales(pid,self.c)[1]['total'],2.54)
        self.assertEqual(d.calcular_totales(otro,self.c)[1]['cd'],2.53)
        self.assertEqual(d.get_decimales_metrado(),2)
        with usar_precision_proyecto(self.c,pid):
            self.assertEqual(d.get_decimales_pu(),3)
            self.assertEqual(d.get_decimales_metrado(),3)
            with usar_precision_proyecto(self.c,otro):
                self.assertEqual(d.get_decimales_metrado(),2)
            self.assertEqual(d.get_decimales_metrado(),3)
        f=self.c.execute("SELECT id FROM partidas WHERE proyecto_id=? AND es_titulo=0",(pid,)).fetchone()[0]
        self.assertEqual(len(d.get_acu_items(self.c,f)[0]),3)
        self.assertEqual(round(sum(x['parcial_total'] for x in d.get_insumos_para_partidas(self.c,[f])),2),2.54)
        ai=self.c.execute('SELECT MIN(id) FROM acu_items WHERE partida_id=?',(f,)).fetchone()[0]
        self.c.execute('UPDATE acu_items SET cantidad=.756 WHERE id=?',(ai,))
        self.assertEqual(d._recalcular_pu(self.c,f),2.58)
        self.assertEqual(next(x['cantidad_neta'] for x in d.get_acu_items(self.c,f)[0] if x['id']==ai),.756)
        self.assertEqual(d.calcular_totales(pid,self.c)[1]['total'],3.18)
        self.assertEqual(d.get_decimales_cant_acu('MO'),2)
        self.assertEqual(self.c.execute('SELECT COUNT(*) FROM nativa_ic_partidas_origen WHERE proyecto_id=?',(pid,)).fetchone()[0],2)

    def test_coste_candidato_explicito_y_pie_inactivo(self):
        z=self.materializar(muestra(q=0,importe=0,ci=10),escenario_economico='con_coste_candidato')
        pid=z['proyecto_id'];f=self.c.execute('SELECT id FROM partidas WHERE proyecto_id=? AND es_titulo=0',(pid,)).fetchone()[0]
        self.assertEqual(z['procedencia'],'eleccion_explicita')
        items,_=d.get_acu_items(self.c,f)
        self.assertEqual(len(items),4)
        self.assertEqual(next(i['parcial'] for i in items if i['unidad']=='%ci_prev'),.21)
        self.c.execute('UPDATE partidas SET metrado=3 WHERE id=?',(f,))
        self.assertEqual(d.calcular_totales(pid,self.c)[1]['total'],6.81)
        self.assertEqual(self.c.execute('SELECT COUNT(*) FROM pie_rubros WHERE proyecto_id=? AND activo=1',(pid,)).fetchone()[0],0)

    def test_precision_de_tres_decimales_en_pu_simple(self):
        r=muestra(q=0,importe=0,ci=3)
        r[b'ICPART']=(recurso(0,(403.583,0,0),u=b'U'),b'')
        z=self.materializar(r,escenario_economico='directo')
        f=self.c.execute('SELECT id,precio_unitario FROM partidas WHERE proyecto_id=? AND es_titulo=0',(z['proyecto_id'],)).fetchone()
        self.assertEqual(D(str(f['precio_unitario'])),D('403.583'))
        self.c.execute('UPDATE partidas SET metrado=1 WHERE id=?',(f['id'],))
        self.assertEqual(d.calcular_totales(z['proyecto_id'],self.c)[1]['total'],403.58)

    def test_auxiliar_recalculable_y_excluido_del_presupuesto(self):
        r=muestra(importe=2.08)
        r[b'ICPART']=(compuesto(p=(2.08,0,0),base=2.04,hijo=b'AUX'),b'')
        r[b'ICAUX']=(compuesto(),b'')
        z=self.materializar(r);pid=z['proyecto_id']
        self.assertEqual(z['auxiliares'],1)
        self.assertEqual(len(d.calcular_totales(pid,self.c)[0]),2)
        aux=self.c.execute('SELECT id FROM partidas WHERE proyecto_id=? AND es_subanalisis=1',(pid,)).fetchone()[0]
        self.assertEqual(d._recalcular_pu(self.c,aux),2.06)
        self.assertEqual(d.calcular_totales(pid,self.c)[1]['total'],2.08)

    def test_acu_repetido_conserva_ocurrencias_y_propaga_edicion(self):
        r=muestra(importe=6.18)
        r[b'IC01']=(cap(3,6.18,[relacion(b'PART',0x21,1),relacion(b'PART',0x21,2)]),b'')
        z=self.materializar(r);pid=z['proyecto_id']
        rows=self.c.execute('SELECT id,acu_vinculo,metrado FROM partidas WHERE proyecto_id=? AND es_titulo=0 ORDER BY item',(pid,)).fetchall()
        self.assertIsNotNone(rows[0]['acu_vinculo'])
        self.assertEqual(rows[0]['acu_vinculo'],rows[1]['acu_vinculo'])
        self.assertEqual([x['metrado'] for x in rows],[1,2])
        first=rows[0]['id'];ai=self.c.execute('SELECT MIN(id) FROM acu_items WHERE partida_id=?',(first,)).fetchone()[0]
        self.c.execute('UPDATE acu_items SET cantidad=.75 WHERE id=?',(ai,))
        d._recalcular_pu(self.c,first)
        self.assertEqual(d.calcular_totales(pid,self.c)[1]['total'],7.71)

    def test_importa_otro_en_grupo_independiente(self):
        r=muestra();r[b'ICPART']=(compuesto().replace(linea(b'R2',(.5,0,0)),linea(b'R2',(.5,0,0),t=2),1),b'')
        r[b'ICR2']=(recurso(0,(2.01,0,0)),b'')
        z=self.materializar(r)
        f=self.c.execute('SELECT id FROM partidas WHERE proyecto_id=? AND es_titulo=0',(z['proyecto_id'],)).fetchone()[0]
        self.c.commit();self.c.close();self.c=d.get_db()
        items,tot=d.get_acu_items(self.c,f)
        otros=[i for i in items if i['tipo']=='OTRO']
        self.assertEqual(len(otros),1)
        self.assertEqual(otros[0]['parcial'],1.01)
        self.assertEqual(tot['OTRO'],1.01)
        self.assertEqual(tot['MAT'],0)
        self.assertEqual(otros[0]['indice_inei'],'')
        self.assertEqual(d._recalcular_pu(self.c,f),2.06)
        self.assertEqual(d.calcular_totales(z['proyecto_id'],self.c)[1]['total'],2.06)

    def test_otros_no_forma_parte_de_base_materiales(self):
        items=[{'tipo':'MAT','unidad':'u','cantidad':2,'precio':10},
               {'tipo':'OTRO','unidad':'u','cantidad':1,'precio':30},
               {'tipo':'EQ','unidad':'%mat','cantidad':10,'precio':0},
               {'tipo':'EQ','unidad':'%prev','cantidad':10,'precio':0}]
        self.assertEqual(d._pu_desde_items(items),57.2)
        self.assertEqual(d._pu_desde_items(items[:-1]),52)
        self.assertFalse(d.admite_desperdicio('OTRO','u'))

    def test_no_importa_tipo_desconocido_ni_ambiguedad_sin_eleccion(self):
        r=muestra();r[b'ICR2']=(recurso(0,(2.01,0,0)),b'')
        for s in (r,muestra(q=0,importe=0,ci=10)):
            with self.assertRaises(VarianteNoContrastada):self.materializar(s)
        self.assertEqual(self.c.execute('SELECT COUNT(*) FROM proyectos').fetchone()[0],0)
        self.assertEqual(self.c.execute('SELECT COUNT(*) FROM recursos').fetchone()[0],0)

    def test_rollback_y_no_confirmar_transaccion_ajena(self):
        iid=self.archivar(muestra())
        self.c.execute("CREATE TRIGGER rechazo BEFORE INSERT ON acu_items BEGIN SELECT RAISE(ABORT,'fallo de prueba'); END")
        self.c.execute("INSERT INTO proyectos(nombre) VALUES ('Ajeno')")
        with self.assertRaises(sqlite3.IntegrityError):
            materializar_presupuesto_archivado(self.c,iid,propietario_id=self.u,precision=self.precision)
        self.assertEqual(self.c.execute('SELECT nombre FROM proyectos').fetchall()[0][0],'Ajeno')
        self.assertEqual(self.c.execute('SELECT COUNT(*) FROM proyectos').fetchone()[0],1)
        self.assertEqual(self.c.execute('SELECT COUNT(*) FROM recursos').fetchone()[0],0)
        self.assertTrue(self.c.in_transaction)
        self.c.rollback()
        self.assertEqual(self.c.execute('SELECT COUNT(*) FROM proyectos').fetchone()[0],0)

    def test_propietario_y_catalogo_no_se_modifican(self):
        iid=self.archivar(muestra())
        with self.assertRaises(VarianteNoContrastada):
            materializar_presupuesto_archivado(self.c,iid,propietario_id=999,precision=self.precision)
        self.c.execute("INSERT INTO recursos(codigo,descripcion,tipo,unidad,precio) VALUES ('0100001','Original','MO','',123)")
        z=materializar_presupuesto_archivado(self.c,iid,propietario_id=self.u,precision=self.precision)
        self.assertEqual(self.c.execute("SELECT precio FROM recursos WHERE codigo='0100001'").fetchone()[0],123)
        self.assertEqual(self.c.execute('SELECT usuario_id FROM proyectos WHERE id=?',(z['proyecto_id'],)).fetchone()[0],self.u)

    def test_migracion_precision_hereda_materiales(self):
        from core.precision_proyecto import crear_tabla_precision
        pid=self.c.execute("INSERT INTO proyectos(nombre) VALUES ('Anterior')").lastrowid
        self.c.execute('DROP TABLE precision_proyectos')
        self.c.execute('CREATE TABLE precision_proyectos(proyecto_id INTEGER PRIMARY KEY,monto INTEGER,pu INTEGER,metrado INTEGER,mo INTEGER,mat INTEGER,eq INTEGER,sc INTEGER)')
        self.c.execute('INSERT INTO precision_proyectos VALUES (?,?,?,?,?,?,?,?)',(pid,2,2,3,2,5,2,4))
        self.assertEqual(leer_precision(self.c,pid).otro,5)
        crear_tabla_precision(self.c)
        self.assertEqual(leer_precision(self.c,pid).otro,5)
        self.assertEqual(self.c.execute('SELECT otro FROM precision_proyectos').fetchone()[0],5)

    def test_precision_invalida_y_restauracion_por_excepcion(self):
        with self.assertRaises(ValueError):PrecisionProyecto(metrado=7)
        with self.assertRaises(ValueError):PrecisionProyecto(pu=True)
        pid=self.c.execute("INSERT INTO proyectos(nombre) VALUES ('Prueba')").lastrowid
        guardar_precision(self.c,pid,self.precision)
        anterior=d.get_decimales_metrado()
        with self.assertRaises(RuntimeError):
            with usar_precision_proyecto(self.c,pid):raise RuntimeError('prueba')
        self.assertEqual(d.get_decimales_metrado(),anterior)
        with self.assertRaises(sqlite3.IntegrityError):guardar_precision(self.c,pid,self.precision)


if __name__=='__main__':unittest.main()
