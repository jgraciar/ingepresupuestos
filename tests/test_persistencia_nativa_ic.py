# SPDX-License-Identifier: GPL-3.0-or-later
import sqlite3
import tempfile
import sys
from types import SimpleNamespace
import unittest
from pathlib import Path
from unittest.mock import patch
from decimal import Decimal as D
from core.certificacion_nativa_v6 import VarianteNoContrastada
from core.persistencia_nativa_ic import (
    archivar_estado_nativo, archivar_componentes_nativos, archivar_revisiones_nativas,
    archivar_archivo_nativo, archivar_archivo_nativo_en_aplicacion,
    crear_tablas_nativas_ic, releer_estado_nativo,
)
from core.auditoria_obra_nativa import auditar_estado_nativo
from test_descompuestos_obra_ic import registros, externo
from test_documentos_conceptos_ic import compuesto,pie
from test_indice_relaciones_ic import G,con_indices
from test_lectura_dbz import componentes,dbz,estado


def muestra():
    r=registros()
    r[b'ICPART']=compuesto()[:-2]+pie(17)
    return con_indices(r,G)


class TestPersistenciaNativaIC(unittest.TestCase):
    def setUp(self):
        self.temporal=tempfile.TemporaryDirectory()
        self.ruta=Path(self.temporal.name)/'base.sqlite'
        self.c=sqlite3.connect(self.ruta)
        self.c.execute('PRAGMA foreign_keys=ON')

    def tearDown(self):
        self.c.close();self.temporal.cleanup()

    def reabrir(self):
        self.c.close()
        self.c=sqlite3.connect(self.ruta)
        self.c.row_factory=sqlite3.Row
        self.c.execute('PRAGMA foreign_keys=ON')

    def test_reapertura_exacta_documentos_economia_e_indice(self):
        r=muestra();b=externo();b['textos']={}
        i=archivar_estado_nativo(self.c,r,origen='muestra',decimales=3,bc3=b)
        self.reabrir()
        x=releer_estado_nativo(self.c,i)
        self.assertEqual(x['registros'],r)
        self.assertEqual(x['bc3'],b)
        self.assertEqual(x['auditoria']['descompuestos_obra']['descompuestos'][b'ICPART']['calculados_por_linea'][0],D('2.06'))
        self.assertEqual(x['auditoria']['documentos_conceptos_ic']['documentos'][b'ICPART'].grupos[0].valores,(0,1,500))
        self.assertEqual(x['auditoria']['indice_relaciones_ic']['estado'],'conciliado')
        self.assertTrue(x['coincide_auditoria_archivada'])
        self.assertFalse(x['importacion_autorizada'])

    def test_idempotencia_y_revision_no_se_mezclan(self):
        r=muestra()
        a=archivar_estado_nativo(self.c,r,origen='obra',decimales=3,revision=0)
        n=self.c.execute('SELECT COUNT(*) FROM nativa_ic_blobs').fetchone()[0]
        self.assertEqual(a,archivar_estado_nativo(self.c,dict(reversed(list(r.items()))),
                                                 origen='obra',decimales=3,revision=0))
        b=archivar_estado_nativo(self.c,r,origen='obra',decimales=3,revision=1)
        c=archivar_estado_nativo(self.c,r,origen='obra',decimales=2,revision=1)
        self.assertEqual(len({a,b,c}),3)
        self.assertEqual(self.c.execute('SELECT COUNT(*) FROM nativa_ic_blobs').fetchone()[0],n)
        self.assertEqual(releer_estado_nativo(self.c,b)['revision'],1)

    def test_no_modifica_tablas_operativas(self):
        self.c.execute('CREATE TABLE proyectos(id INTEGER PRIMARY KEY,nombre TEXT)')
        self.c.execute("INSERT INTO proyectos VALUES(1,'existente')");self.c.commit()
        archivar_estado_nativo(self.c,muestra(),origen='obra',decimales=3)
        self.assertEqual(self.c.execute('SELECT * FROM proyectos').fetchall(),[(1,'existente')])

    def test_rollback_atomicidad_y_transaccion_externa(self):
        crear_tablas_nativas_ic(self.c)
        self.c.execute('CREATE TABLE ajena(x INTEGER)');self.c.commit()
        self.c.execute('INSERT INTO ajena VALUES(1)')
        archivar_estado_nativo(self.c,muestra(),origen='obra',decimales=3)
        self.assertTrue(self.c.in_transaction)
        self.c.rollback()
        self.assertEqual(self.c.execute('SELECT COUNT(*) FROM nativa_ic_instantaneas').fetchone()[0],0)
        self.assertEqual(self.c.execute('SELECT COUNT(*) FROM ajena').fetchone()[0],0)
        self.c.execute("""CREATE TRIGGER provocar_fallo BEFORE INSERT ON nativa_ic_registros
            BEGIN SELECT RAISE(ABORT,'fallo simulado'); END""")
        with self.assertRaises(sqlite3.IntegrityError):
            archivar_estado_nativo(self.c,muestra(),origen='obra',decimales=3)
        for t in ('nativa_ic_instantaneas','nativa_ic_blobs','nativa_ic_registros'):
            self.assertEqual(self.c.execute('SELECT COUNT(*) FROM '+t).fetchone()[0],0)

    def test_fuentes_idx_dat_dbd_exactas(self):
        r=registros();idx,dat=componentes(r);dbd=b'\xfe\xffauxiliar'
        i=archivar_componentes_nativos(self.c,idx,dat,dbd=dbd,origen='obra.dbd',decimales=3)
        self.reabrir()
        x=releer_estado_nativo(self.c,i)
        self.assertEqual(x['fuentes'],{'idx':idx,'dat':dat,'dbd':dbd})
        self.assertEqual(x['registros'],{k:(v,b'') for k,v in r.items()})
        self.assertTrue(x['coincide_auditoria_archivada'])

    def test_dbz_revisiones_atomicas_y_archivo_unico(self):
        b=dbz([estado([]),estado([(1260131,37.02)],3)])
        ids=archivar_revisiones_nativas(self.c,b,origen='obra.dbz',decimales=3)
        self.reabrir()
        self.assertEqual(len(ids),2)
        xs=[releer_estado_nativo(self.c,i) for i in ids]
        self.assertEqual([x['revision'] for x in xs],[0,1])
        self.assertEqual([x['metadatos']['descripcion'] for x in xs],['revisión 0','revisión 1'])
        self.assertEqual([x['auditoria']['certificaciones']['estado'] for x in xs],['sin_periodos','conciliada'])
        self.assertTrue(all(x['fuentes']['dbz']==b and x['coincide_auditoria_archivada'] for x in xs))
        self.assertEqual(self.c.execute('SELECT COUNT(DISTINCT huella) FROM nativa_ic_fuentes').fetchone()[0],1)
        self.assertEqual(ids,archivar_revisiones_nativas(self.c,b,origen='obra.dbz',decimales=3))

    def test_dbz_fallo_segunda_revision_revierte_primera(self):
        b=dbz([estado([]),estado([(1260131,37.02)],3)])
        crear_tablas_nativas_ic(self.c)
        self.c.execute("""CREATE TRIGGER fallo_rev BEFORE INSERT ON nativa_ic_instantaneas
             WHEN NEW.revision=1 BEGIN SELECT RAISE(ABORT,'fallo simulado'); END""")
        with self.assertRaises(sqlite3.IntegrityError):
            archivar_revisiones_nativas(self.c,b,origen='obra.dbz',decimales=3)
        self.assertEqual(self.c.execute('SELECT COUNT(*) FROM nativa_ic_instantaneas').fetchone()[0],0)
        self.assertEqual(self.c.execute('SELECT COUNT(*) FROM nativa_ic_blobs').fetchone()[0],0)

    def test_detecta_modificacion_del_registro(self):
        i=archivar_estado_nativo(self.c,muestra(),origen='obra',decimales=3)
        self.c.execute("""UPDATE nativa_ic_blobs SET contenido=? WHERE huella=(SELECT primario
              FROM nativa_ic_registros WHERE instantanea_id=? AND clave=?)""",(b'alterado',i,b'ICPART'))
        with self.assertRaises(VarianteNoContrastada):releer_estado_nativo(self.c,i)

    def test_detecta_modificacion_de_auditoria_y_fuente(self):
        i=archivar_estado_nativo(self.c,muestra(),origen='obra',decimales=3)
        self.c.execute('UPDATE nativa_ic_instantaneas SET auditoria=? WHERE id=?',(b'alterado',i))
        with self.assertRaises(VarianteNoContrastada):releer_estado_nativo(self.c,i)
        self.c.rollback()
        idx,dat=componentes(registros())
        j=archivar_componentes_nativos(self.c,idx,dat,origen='obra.dbd',decimales=3)
        self.c.execute("""UPDATE nativa_ic_blobs SET contenido=? WHERE huella=(SELECT huella FROM
            nativa_ic_fuentes WHERE instantanea_id=? AND clase='idx')""",(b'alterado',j))
        with self.assertRaises(VarianteNoContrastada):releer_estado_nativo(self.c,j)

    def test_diferencia_en_una_reauditoria_no_sobrescribe(self):
        i=archivar_estado_nativo(self.c,muestra(),origen='obra',decimales=3)
        a=releer_estado_nativo(self.c,i)
        def distinto(*args,**kw):
            x=auditar_estado_nativo(*args,**kw);x['otro_resultado']=True;return x
        with patch('core.persistencia_nativa_ic.auditar_estado_nativo',side_effect=distinto):
            y=releer_estado_nativo(self.c,i)
        self.assertFalse(y['coincide_auditoria_archivada'])
        self.assertEqual(a['huella_auditoria'],y['huella_auditoria'])
        self.assertTrue(releer_estado_nativo(self.c,i)['coincide_auditoria_archivada'])

    def test_archivo_triplete_y_dbz(self):
        p=Path(self.temporal.name);idx,dat=componentes(registros())
        (p/'Obra.DBD').write_bytes(b'original')
        (p/'Obra.IDX').write_bytes(idx);(p/'Obra.dat').write_bytes(dat)
        a,=archivar_archivo_nativo(self.c,p/'Obra.DBD',decimales=3)
        b,=archivar_archivo_nativo(self.c,p/'Obra.dat',decimales=3)
        self.assertEqual(a,b)
        self.assertEqual(releer_estado_nativo(self.c,a)['fuentes']['dbd'],b'original')
        (p/'revisiones.dbz').write_bytes(dbz([estado([])]))
        i,=archivar_archivo_nativo(self.c,p/'revisiones.dbz',decimales=3)
        self.assertEqual(releer_estado_nativo(self.c,i)['revision'],0)
        with self.assertRaises(VarianteNoContrastada):
            archivar_archivo_nativo(self.c,p/'revisiones.dbz',decimales=3,bc3={})

    def test_variante_pendiente_tambien_se_archiva(self):
        r=muestra();r[b'ICPART']=(b'\xff',r[b'ICPART'][1])
        i=archivar_estado_nativo(self.c,r,origen='obra no contrastada',decimales=3)
        x=releer_estado_nativo(self.c,i)
        self.assertEqual(x['registros'],r)
        self.assertTrue(x['coincide_auditoria_archivada'])
        self.assertNotEqual(x['auditoria']['presupuesto']['estado'],'coincide_con_coste_candidato')
        self.assertFalse(x['importacion_autorizada'])

    def test_api_aplicacion_usa_conexion_configurada(self):
        p=Path(self.temporal.name);idx,dat=componentes(registros())
        (p/'obra.idx').write_bytes(idx);(p/'obra.dat').write_bytes(dat)
        ruta_app=p/'aplicacion.sqlite'
        # Se sustituye únicamente la conexión configurada, evitando tocar
        # la base de datos real del usuario durante la prueba.
        db=SimpleNamespace(get_db=lambda:sqlite3.connect(ruta_app))
        with patch.dict(sys.modules,{'core.database':db}):
            iid,=archivar_archivo_nativo_en_aplicacion(p/'obra.idx',decimales=3)
        c=sqlite3.connect(ruta_app)
        try:
            self.assertTrue(releer_estado_nativo(c,iid)['coincide_auditoria_archivada'])
            self.assertIsNone(c.execute("SELECT name FROM sqlite_master WHERE name='partidas'").fetchone())
        finally:c.close()
