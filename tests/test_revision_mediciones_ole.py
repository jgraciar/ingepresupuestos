# SPDX-License-Identifier: GPL-3.0-or-later
import os
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from decimal import Decimal as D

from core.revision_mediciones_ole import (
    crear_revision_ole, preparar_revision_ole, leer_grupo_revision_ole,
    editar_fila_revision_ole, obtener_original_ole, proyectar_grupo_ole,
    trasladar_grupo_ole, _sha)
from core.mediciones_ole_41000 import calcular_filas_41000


def grupo(r, mascara, entradas, precision=3):
    filas,n,q,_=calcular_filas_41000(mascara,entradas,precision)
    return {'relacion':r,'padre':1,'hijo':r,'codigo_padre_hex':'43',
            'codigo_hijo_hex':str(r).encode().hex(),'variante_parametrica':False,
            'unidad_hex':'6d','resumen_hex':'50617274696461','mascara':mascara,
            'cantidad_relacion':str(q),'cantidad_bloque':str(q),'compresion':'ninguna',
            'offset':32,'original':{'filas':filas,'grupos_formula':n,'total':str(q)}}


def esquema_destino(conn):
    conn.executescript("""
         CREATE TABLE partidas(id INTEGER PRIMARY KEY,descripcion TEXT,unidad TEXT,metrado REAL,
             es_titulo INTEGER,es_subanalisis INTEGER,metrado_redondeo TEXT);
         CREATE TABLE metrados_detalle(id INTEGER PRIMARY KEY,partida_id INTEGER,orden INTEGER,
             descripcion TEXT,n_estructuras REAL,n_elementos REAL,area REAL,largo REAL,ancho REAL,alto REAL,parcial REAL);
         CREATE TABLE acero_detalle(partida_id INTEGER);
        """)


class RevisionOLETest(unittest.TestCase):
    def setUp(self):
        self.tmp=TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
        self.ruta=Path(self.tmp.name)/'revision.db'
        self.c=sqlite3.connect(self.ruta);self.addCleanup(lambda:self.c.close())
        self.g1=grupo(2,15,[(69,(D(2),D(3),D(1),D(0)),b'a*b'),
                            (0,(D(4),D(3),D(1),D(0)),b''),
                            (80,(D(0),)*4,b'')])
        self.g2=grupo(3,3,[(0,(D('1.125'),D(2),None,None),b'Tramo')])
        self.g3=grupo(4,3,[(0,(D(3),D(0),None,None),b'Cero neutro')])
        self.original=b'fixture sintetico'
        self.m={'sha256':_sha(self.original),'precision':3,'grupos':[self.g1,self.g2,self.g3]}
        self.patch=patch('core.revision_mediciones_ole.preparar_revision_ole',return_value=self.m)
        self.patch.start();self.addCleanup(self.patch.stop)
        self.i=crear_revision_ole(self.c,self.original,confirmar=True)

    def test_persistencia_reapertura_edicion_y_origen(self):
        g=editar_fila_revision_ole(self.c,self.i,2,1,version=0,comentario='a*b*2')
        self.assertEqual(g['actual']['total'],'36.000')
        self.assertEqual(g['origen']['original']['total'],'18.000')
        self.assertEqual(g['actual']['filas'][1]['parcial_redondeado'],'24.000')
        self.assertEqual(crear_revision_ole(self.c,self.original,confirmar=True),self.i)
        self.c.commit();self.c.close();self.c=sqlite3.connect(self.ruta)
        self.assertEqual(leer_grupo_revision_ole(self.c,self.i,2),g)
        self.assertEqual(obtener_original_ole(self.c,self.i),self.original)

    def test_rechazos_y_rollback(self):
        antes=leer_grupo_revision_ole(self.c,self.i,2)
        for kwargs in ({'version':1,'comentario':'a'}, {'version':0,'comentario':'a/0'},
                       {'version':0,'comentario':'__import__("os")'},
                       {'version':0,'dimensiones':('NaN','3','1','0')},
                       {'version':0,'dimensiones':('2','3',None,'0')}):
            with self.subTest(kwargs=kwargs),self.assertRaises(ValueError):
                editar_fila_revision_ole(self.c,self.i,2,1,**kwargs)
        self.assertEqual(antes,leer_grupo_revision_ole(self.c,self.i,2))
        with self.assertRaises(ValueError):
            editar_fila_revision_ole(self.c,self.i,2,3,version=0,dimensiones=['1']*4)
        self.c.execute('UPDATE revisiones_mediciones_ole SET original=? WHERE id=?',(b'alterado',self.i))
        with self.assertRaises(ValueError):obtener_original_ole(self.c,self.i)

    def test_decimales_cero_y_comentario(self):
        g=editar_fila_revision_ole(self.c,self.i,4,1,version=0,dimensiones=['4.125','0',None,None],
                                  comentario='Sótano')
        self.assertEqual(g['actual']['total'],'4.125')
        self.assertEqual(g['actual']['filas'][0]['dimensiones'],['4.125','0',None,None])
        self.assertEqual(g['actual']['filas'][0]['comentario_hex'],'53f374616e6f')

    def test_planilla_y_traslado_explicito(self):
        from core import database as db
        anterior=db.get_decimales_metrado()
        self.addCleanup(db.set_decimales_metrado,anterior)
        db.set_decimales_metrado(2)
        g=leer_grupo_revision_ole(self.c,self.i,3)
        with self.assertRaises(ValueError):proyectar_grupo_ole(g)
        db.set_decimales_metrado(3)
        self.assertEqual(proyectar_grupo_ole(g)[0]['n_elementos'],1.125)
        for r in (2,4):
            with self.assertRaises(ValueError):proyectar_grupo_ole(leer_grupo_revision_ole(self.c,self.i,r))
        esquema_destino(self.c)
        self.c.executescript("""
         INSERT INTO partidas VALUES (1,'Partida','m',2.25,0,0,'fila');
         INSERT INTO partidas VALUES (2,'Otra','m',2.25,0,0,'fila');
        """)
        with self.assertRaises(ValueError):
            trasladar_grupo_ole(self.c,self.i,3,2,version=0,confirmar=True)
        with self.assertRaises(ValueError):
            trasladar_grupo_ole(self.c,self.i,3,1,version=0)
        self.assertEqual(trasladar_grupo_ole(self.c,self.i,3,1,version=0,confirmar=True),1)
        self.assertEqual(self.c.execute('SELECT parcial FROM metrados_detalle').fetchone()[0],2.25)
        with self.assertRaises(ValueError):
            trasladar_grupo_ole(self.c,self.i,3,1,version=0,confirmar=True)
        self.assertEqual(self.c.execute('SELECT count(*) FROM metrados_detalle').fetchone()[0],1)


@unittest.skipUnless(os.environ.get('OLE_ORIGINALES'),'Requiere originales del artefacto.')
class OriginalesOLE(unittest.TestCase):
    def test_originales_reapertura_y_recalculo(self):
        from core.auditoria_mediciones_menfis import auditar_mediciones_menfis
        from core.auditoria_menfis_ole import CFB
        from core import database as db
        anterior=db.get_decimales_metrado();self.addCleanup(db.set_decimales_metrado,anterior)
        with TemporaryDirectory() as tmp:
            ruta=Path(tmp)/'revision.db'
            c=sqlite3.connect(ruta)
            refs=[];n=filas=proyectables=filas_p=0
            for p in sorted(Path(os.environ['OLE_ORIGINALES']).glob('*.men')):
                b=p.read_bytes()
                if not b.startswith(CFB) or auditar_mediciones_menfis(b) is None:continue
                m=preparar_revision_ole(b);i=crear_revision_ole(c,b,confirmar=True)
                refs.append((i,b,m))
            c.commit();c.close()
            c=sqlite3.connect(ruta)
            try:
                esquema_destino(c)
                for i,b,m in refs:
                    self.assertEqual(obtener_original_ole(c,i),b)
                    db.set_decimales_metrado(m['precision'])
                    for f in m['grupos']:
                        g=leer_grupo_revision_ole(c,i,f['relacion'])
                        self.assertEqual(g['origen'],f)
                        self.assertEqual(g['actual'],f['original'])
                        n+=1;filas+=len(g['actual']['filas'])
                        try: ls=proyectar_grupo_ole(g)
                        except ValueError: continue
                        proyectables+=1;filas_p+=len(ls)
                        o=g['origen']
                        partida=c.execute("INSERT INTO partidas VALUES (NULL,?,?,?,0,0,'fila')",
                            (bytes.fromhex(o['resumen_hex']).decode('cp1252'),
                             bytes.fromhex(o['unidad_hex']).decode('cp1252'),
                             float(g['actual']['total']))).lastrowid
                        self.assertEqual(trasladar_grupo_ole(c,i,f['relacion'],partida,version=0,confirmar=True),len(ls))
                c.commit()
                self.assertEqual(c.execute('SELECT count(*) FROM metrados_detalle').fetchone()[0],660)
                self.assertEqual(c.execute('SELECT count(*) FROM traslados_mediciones_ole').fetchone()[0],212)
                self.assertEqual((len(refs),n,filas,proyectables,filas_p),(10,336,3730,212,660))
            finally:c.close()


if __name__=='__main__':unittest.main()
