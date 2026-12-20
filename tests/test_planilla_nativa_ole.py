# SPDX-License-Identifier: GPL-3.0-or-later
import os
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from decimal import Decimal as D

from core import database as db
from core import partidas_ops as ops
from core.revision_mediciones_ole import crear_revision_ole, preparar_revision_ole, _sha
from core.planilla_nativa_ole import activar_planilla_ole, leer_planilla_ole, editar_planilla_ole
from test_revision_mediciones_ole import grupo


def conectar(p):
    c=sqlite3.connect(p);c.row_factory=sqlite3.Row
    c.execute('PRAGMA foreign_keys=ON')
    return c


def esquema(c):
    c.executescript("""
      CREATE TABLE proyectos(id INTEGER PRIMARY KEY,gf_pct REAL,utilidad_pct REAL,igv_pct REAL);
      CREATE TABLE sub_presupuestos(id INTEGER PRIMARY KEY,orden INTEGER);
      CREATE TABLE partidas(id INTEGER PRIMARY KEY,proyecto_id INTEGER REFERENCES proyectos(id),
          item TEXT,descripcion TEXT,unidad TEXT,metrado REAL,precio_unitario REAL,
          es_titulo INTEGER DEFAULT 0,es_subanalisis INTEGER DEFAULT 0,
          metrado_redondeo TEXT DEFAULT 'fila',sub_presupuesto_id INTEGER);
      CREATE VIEW partidas_ppto AS SELECT * FROM partidas WHERE es_subanalisis=0;
      CREATE TABLE metrados_detalle(id INTEGER PRIMARY KEY,partida_id INTEGER REFERENCES partidas(id) ON DELETE CASCADE,
          orden INTEGER,descripcion TEXT,n_estructuras REAL,n_elementos REAL,
          area REAL,largo REAL,ancho REAL,alto REAL,parcial REAL);
      CREATE TABLE acero_detalle(partida_id INTEGER REFERENCES partidas(id) ON DELETE CASCADE);
      CREATE TABLE pie_rubros(proyecto_id INTEGER);
      INSERT INTO proyectos VALUES(1,0,0,0);
    """)


def partida(c,o):
    return c.execute('''INSERT INTO partidas(proyecto_id,item,descripcion,unidad,metrado,precio_unitario)
                        VALUES (1,?,?,?,?,100)''',
        (str(c.execute('SELECT count(*) FROM partidas').fetchone()[0]+1),
         bytes.fromhex(o['resumen_hex']).decode('cp1252'),
         bytes.fromhex(o['unidad_hex']).decode('cp1252'),float(o['original']['total']))).lastrowid


class MotorNativo(unittest.TestCase):
    def setUp(self):
        self.c=conectar(':memory:');self.addCleanup(self.c.close)
        esquema(self.c)
        self.old=db.get_decimales_metrado();self.addCleanup(db.set_decimales_metrado,self.old)
        self.oldp=db.get_decimales_ppto();self.addCleanup(db.set_decimales_ppto,self.oldp)
        db.set_decimales_metrado(2);db.set_decimales_ppto(2)
        formula=grupo(2,15,[(69,(D(2),D(3),D(1),D(0)),b'a*b'),
                            (0,(D(4),D(3),D(1),D(0)),b''),(80,(D(0),)*4,b'')])
        cero=grupo(3,3,[(0,(D('1.125'),D(0),None,None),b'Cero neutro')])
        b=b'fuente sintetica'
        with patch('core.revision_mediciones_ole.preparar_revision_ole',
             return_value={'sha256':_sha(b),'precision':3,'grupos':[formula,cero]}):
            self.i=crear_revision_ole(self.c,b,confirmar=True)
        self.p=partida(self.c,formula);self.q=partida(self.c,cero)

    def test_formula_en_grupo_edicion_y_version(self):
        g=activar_planilla_ole(self.c,self.i,2,self.p,version=0,confirmar=True)
        h=editar_planilla_ole(self.c,self.p,1,version=0,comentario='a*b*2')
        self.assertEqual(h['actual']['total'],'36.000')
        self.assertEqual(h['instantanea_activada']['total'],'18.000')
        self.assertEqual(h['ids'],g['ids'])
        self.assertEqual(h['actual']['filas'][1]['parcial_redondeado'],'24.000')
        with self.assertRaises(ValueError):
            editar_planilla_ole(self.c,self.p,1,version=0,comentario='a')
        with self.assertRaises(ValueError):
            editar_planilla_ole(self.c,self.p,1,version=1,comentario='a/0')
        self.assertEqual(leer_planilla_ole(self.c,self.p),h)

    def test_cero_neutro_precision_y_coste(self):
        g=activar_planilla_ole(self.c,self.i,3,self.q,version=0,confirmar=True)
        self.assertEqual(g['actual']['total'],'1.125')
        self.assertEqual(tuple(self.c.execute('SELECT largo,parcial FROM metrados_detalle').fetchone()),(0,1.125))
        with patch('core.paises.impuesto',return_value=('IVA',0)):
            ls,tot=db.calcular_totales(1,conn=self.c)
        self.assertEqual({x['partida']['id']:x['total'] for x in ls}[self.q],112.5)
        self.assertEqual(tot['cd'],1912.5)
        self.assertEqual(db.parcial_wysiwyg(1.125,100),113)
        with patch.object(db,'get_acu_hojas',return_value=[{
                'recurso_id':1,'tipo':'MAT','descripcion':'Material','precio':100,
                'cantidad':1,'parcial':100}]):
            self.assertEqual(db.get_insumos_para_partidas(self.c,[self.q])[0]['parcial_total'],112.5)
        h=editar_planilla_ole(self.c,self.q,1,version=0,dimensiones=['2.127','0',None,None])
        self.assertEqual(h['actual']['total'],'2.127')
        self.assertEqual(db.get_decimales_metrado(),2)
        db.set_decimales_metrado(1)
        with patch('core.paises.impuesto',return_value=('IVA',0)):
            ls,_=db.calcular_totales(1,conn=self.c)
        self.assertEqual({x['partida']['id']:x['total'] for x in ls}[self.q],212.7)

    def test_proteccion_compatibilidad_rollback_y_cascada(self):
        with self.assertRaises(ValueError):
            activar_planilla_ole(self.c,self.i,3,self.q,version=0)
        g=activar_planilla_ole(self.c,self.i,3,self.q,version=0,confirmar=True)
        for sql,args in (
            ('UPDATE partidas SET metrado=0 WHERE id=?',(self.q,)),
            ('DELETE FROM metrados_detalle WHERE partida_id=?',(self.q,)),
            ('UPDATE metrados_detalle SET parcial=0 WHERE partida_id=?',(self.q,)),
            ('INSERT INTO acero_detalle VALUES (?)',(self.q,)),
            ('DELETE FROM planillas_nativas_ole WHERE partida_id=?',(self.q,))):
            with self.subTest(sql=sql),self.assertRaises(sqlite3.IntegrityError):
                self.c.execute(sql,args)
        with self.assertRaises(sqlite3.IntegrityError):
            ops.guardar_planilla(self.c,self.q,[dict(n_elementos=1)])
        self.assertEqual(ops.multiplicar_metrados(self.c,[self.q],2)['omitidas'],[self.q])
        self.assertEqual(leer_planilla_ole(self.c,self.q),g)
        self.assertEqual(ops.guardar_planilla(self.c,self.p,[dict(n_elementos=2,largo=0)]),0)
        self.c.execute('DELETE FROM partidas WHERE id=?',(self.q,))
        self.assertEqual(self.c.execute('SELECT count(*) FROM planillas_nativas_ole').fetchone()[0],0)
        self.assertEqual(self.c.execute('SELECT count(*) FROM metrados_detalle WHERE partida_id=?',(self.q,)).fetchone()[0],0)

    def test_fallo_materializacion_revierte(self):
        g=activar_planilla_ole(self.c,self.i,3,self.q,version=0,confirmar=True)
        # Una dimensión decimal que no cabe exactamente en la representación REAL.
        with self.assertRaises(ValueError):
            editar_planilla_ole(self.c,self.q,1,version=0,dimensiones=['1.123456789012345678','0',None,None])
        self.assertEqual(leer_planilla_ole(self.c,self.q),g)
        self.assertEqual(self.c.execute('SELECT en_edicion FROM planillas_nativas_ole').fetchone()[0],0)


@unittest.skipUnless(os.environ.get('OLE_ORIGINALES'),'Requiere originales del artefacto.')
class MotorOriginales(unittest.TestCase):
    def test_activacion_reapertura_total_y_edicion(self):
        from core.auditoria_mediciones_menfis import auditar_mediciones_menfis
        from core.auditoria_menfis_ole import CFB
        old=db.get_decimales_metrado();self.addCleanup(db.set_decimales_metrado,old)
        db.set_decimales_metrado(2)
        with TemporaryDirectory() as tmp:
            ruta=Path(tmp)/'nativas.db';c=conectar(ruta);esquema(c)
            refs=[];archivos=0
            for p in sorted(Path(os.environ['OLE_ORIGINALES']).glob('*.men')):
                b=p.read_bytes()
                if not b.startswith(CFB) or auditar_mediciones_menfis(b) is None:continue
                m=preparar_revision_ole(b);i=crear_revision_ole(c,b,confirmar=True);archivos+=1
                for o in m['grupos']:
                    pid=partida(c,o)
                    g=activar_planilla_ole(c,i,o['relacion'],pid,version=0,confirmar=True)
                    refs.append((pid,m['precision'],o,g['ids']))
            c.commit();c.close();c=conectar(ruta)
            try:
                n=0;ediciones=0;formulas=0;neutros=0;esperados={}
                for pid,prec,o,ids in refs:
                    g=leer_planilla_ole(c,pid)
                    self.assertEqual((g['precision'],g['actual'],g['ids']),(prec,o['original'],ids))
                    n+=len(ids)
                    fs=g['actual']['filas']
                    if any(f['marca']==69 for f in fs):
                        f=next(f for f in fs if f['marca']==69)
                        h=editar_planilla_ole(c,pid,f['fila'],version=0,comentario='('+f['comentario_cp1252']+')*2')
                        self.assertEqual(h['ids'],ids);formulas+=1
                    elif any(f['marca']==0 and any(x is not None and D(x)==0 for x in f['dimensiones'][1:]) for f in fs):
                        f=next(f for f in fs if f['marca']==0 and any(x is not None and D(x)==0 for x in f['dimensiones'][1:]))
                        dims=f['dimensiones'].copy();dims[0]=str(D(dims[0])+1)
                        h=editar_planilla_ole(c,pid,f['fila'],version=0,dimensiones=dims)
                        self.assertEqual(h['ids'],ids);neutros+=1
                    else:
                        f=next((x for x in fs if x['marca']==0),None)
                        if f is None:
                            h=editar_planilla_ole(c,pid,1,version=0,comentario=fs[0]['comentario_cp1252']+' revisión')
                        else:
                            dims=f['dimensiones'].copy();dims[0]=str(D(dims[0])+1)
                            h=editar_planilla_ole(c,pid,f['fila'],version=0,dimensiones=dims)
                        self.assertEqual(h['ids'],ids)
                    self.assertNotEqual(h['actual'],g['actual'])
                    esperados[pid]=(D(h['actual']['total'])*100).quantize(D('.01'))
                    self.assertEqual(leer_planilla_ole(c,pid)['version'],1);ediciones+=1
                self.assertEqual((archivos,len(refs),n,ediciones),(10,336,3730,336))
                self.assertGreater(formulas,0);self.assertGreater(neutros,0)
                c.commit();c.close();c=conectar(ruta)
                self.assertEqual(c.execute('SELECT count(*) FROM planillas_nativas_ole WHERE version=1').fetchone()[0],336)
                self.assertEqual(c.execute('SELECT count(*) FROM metrados_detalle').fetchone()[0],3730)
                self.assertEqual(db.get_decimales_metrado(),2)
                with patch('core.paises.impuesto',return_value=('IVA',0)):
                    calculadas,_=db.calcular_totales(1,conn=c)
                self.assertEqual({x['partida']['id']:D(str(x['total'])) for x in calculadas},esperados)
            finally:c.close()


if __name__=='__main__':unittest.main()
