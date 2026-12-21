# SPDX-License-Identifier: GPL-3.0-or-later
"""Revisión conjunta de ACU y mediciones BC3 históricas."""
from contextlib import closing, redirect_stdout
from decimal import Decimal as D
from io import StringIO
import hashlib
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from core import database as db
from core.bc3_importer import guardar_presupuesto_bc3
from core.bc3_precios_declarados import leer_fuente_declarada
from core.bc3_revision_acu_historica import (generar_revision_acu_bc3_historica,
    exportar_revision_acu_bc3_historica, aplicar_revision_acu_bc3_historica)
from core.bc3_revision_historica import generar_revision_bc3_historica
from core.bc3_presupuesto import exportar_presupuesto_bc3
from core.bc3_exporter import ErrorExportacionBC3
from core.planilla_historica_bc3 import leer_planilla_historica,guardar_ediciones_planilla_historica
from core.contraste_factor_pzh import _descomposiciones
from core.contraste_precios_pzh import _conceptos_bc3
from test_acu_historico_bc3 import ejemplo


class Pruebas(unittest.TestCase):
    def setUp(self):
        self.tmp=TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
        self.addCleanup(setattr,db,'DB_PATH',db.DB_PATH)
        self.addCleanup(setattr,db,'al_guardar',db.al_guardar)
        self.addCleanup(db.set_decimales_ppto,db.get_decimales_ppto())
        self.addCleanup(db.set_decimales_metrado,db.get_decimales_metrado())
        for t in ('MO','EQ','MAT','SC'):
            self.addCleanup(db.set_decimales_cant_acu,db.get_decimales_cant_acu(t),t)
        db.DB_PATH=str(Path(self.tmp.name)/'obra.db');db.al_guardar=None
        db.set_decimales_ppto(2);db.set_decimales_metrado(2);db.set_decimales_cant_acu(4)
        db.init_db();self.ruta=Path(self.tmp.name)/'original.bc3';self.ruta.write_bytes(ejemplo())

    def importar(self):
        return guardar_presupuesto_bc3(str(self.ruta),politica_precios='declarados',
                                       mediciones_historicas=True,acu_historicos=True)

    def traza(self,c,pid):
        return [(r[0],json.loads(r[1])) for r in c.execute(
            'SELECT partida_id,detalle_json FROM bc3_acu_historicos WHERE proyecto_id=? ORDER BY partida_id',(pid,))]

    def test_revision_conjunta_y_aplicacion_protegida(self):
        from scripts.planillas_bc3_historicas import main
        raw=ejemplo();sha=hashlib.sha256(raw).hexdigest()
        pid,_,_=self.importar();otro,_,_=self.importar()
        salida=Path(self.tmp.name)/'rev.bc3'
        with closing(db.get_db()) as c,c:
            self.assertEqual(generar_revision_acu_bc3_historica(c,pid),raw)
            i,a=self.traza(c,pid)[0];j,z=self.traza(c,otro)[0]
            fs=a['filas'];otros=z['filas'];g2=leer_planilla_historica(c,j)
            c.execute('UPDATE acu_items SET cantidad=2 WHERE id=?',(fs[0]['id'],))
            c.execute('UPDATE acu_items SET precio=3 WHERE id=?',(fs[1]['id'],))
            c.execute('UPDATE acu_items SET cantidad=25 WHERE id=?',(fs[3]['id'],))
            self.assertEqual(db._recalcular_pu(c,i),7.58)
            g=leer_planilla_historica(c,i)
            f=g['actual']['filas'][0]
            guardar_ediciones_planilla_historica(c,i,[{'identificador':f['identificador'],'dimensiones':['3',None,None,None]}],version=0)
            datos=generar_revision_acu_bc3_historica(c,pid)
            self.assertEqual(db.calcular_totales(pid,conn=c)[1]['cd'],27.74)
            cs=_conceptos_bc3(datos);dd=_descomposiciones(datos)
            self.assertEqual(cs[b'A'][2],D('7.58'))
            self.assertEqual(cs[b'F1'][2],D(3))
            self.assertEqual(cs[b'%Z'][2],D(25))
            self.assertEqual(dd[b'A'][0][2],D(2))
            self.assertEqual(dd[b'A'][3][2],D('.25'))
            with self.assertRaises(ErrorExportacionBC3):
                generar_revision_bc3_historica(c,pid)
            with self.assertRaises(ErrorExportacionBC3):
                exportar_revision_acu_bc3_historica(c,pid,salida)
            self.assertFalse(salida.exists())
            with self.assertRaises(ErrorExportacionBC3):
                aplicar_revision_acu_bc3_historica(c,otro,datos,sha256_actual=sha)
            with self.assertRaisesRegex(ErrorExportacionBC3,'ha cambiado'):
                aplicar_revision_acu_bc3_historica(c,otro,datos,sha256_actual='0'*64,confirmar=True)
            falso=datos.replace(b'~C|R##||Obra|',b'~C|R##||Obra ajena|')
            with self.assertRaisesRegex(ErrorExportacionBC3,'reexportación difiere'):
                aplicar_revision_acu_bc3_historica(c,otro,falso,sha256_actual=sha,confirmar=True)
            self.assertEqual(generar_revision_acu_bc3_historica(c,otro),raw)
            self.assertEqual(leer_planilla_historica(c,j),g2)
            r=aplicar_revision_acu_bc3_historica(c,otro,datos,sha256_actual=sha,confirmar=True)
            self.assertEqual((r['acus_modificados'],r['lineas_acu_modificadas'],r['planillas_modificadas'],r['filas_medicion_modificadas']),(1,3,1,1))
            self.assertEqual(generar_revision_acu_bc3_historica(c,otro),datos)
            self.assertEqual(leer_planilla_historica(c,j)['ids'],g2['ids'])
            self.assertEqual([x['id'] for x in self.traza(c,otro)[0][1]['filas']],[x['id'] for x in otros])
            self.assertEqual(leer_fuente_declarada(c,otro),raw)
            sha2=hashlib.sha256(datos).hexdigest()
            with self.assertRaisesRegex(ErrorExportacionBC3,'ha cambiado'):
                aplicar_revision_acu_bc3_historica(c,otro,raw,sha256_actual=sha,confirmar=True)
            aplicar_revision_acu_bc3_historica(c,otro,raw,sha256_actual=sha2,confirmar=True)
            self.assertEqual(generar_revision_acu_bc3_historica(c,otro),raw)
            self.assertEqual(leer_planilla_historica(c,j)['version'],2)
        with redirect_stdout(StringIO()) as out:
            main([db.DB_PATH,'huella-acu',str(pid)])
        self.assertEqual(json.loads(out.getvalue())['sha256'],hashlib.sha256(datos).hexdigest())
        with redirect_stdout(StringIO()):
            main([db.DB_PATH,'exportar-acu',str(pid),str(salida),'--confirmar'])
        self.assertEqual(salida.read_bytes(),datos)
        with redirect_stdout(StringIO()):
            main([db.DB_PATH,'aplicar-acu',str(otro),str(salida),'--sha256-actual',sha,'--confirmar'])
        with closing(db.get_db()) as c:
            self.assertEqual(generar_revision_acu_bc3_historica(c,otro),datos)
            with self.assertRaises(ErrorExportacionBC3):
                exportar_revision_acu_bc3_historica(c,pid,salida,confirmar=True)
        nuevo,_,_=guardar_presupuesto_bc3(str(salida),politica_precios='declarados',mediciones_historicas=True,acu_historicos=True)
        with closing(db.get_db()) as c:
            self.assertEqual(generar_revision_acu_bc3_historica(c,nuevo),datos)
            self.assertEqual(db.calcular_totales(nuevo,conn=c)[1]['cd'],27.74)
            self.assertEqual(c.execute('PRAGMA integrity_check').fetchone()[0],'ok')

    def test_rechazar_ediciones_no_representables(self):
        pid,_,_=self.importar()
        with closing(db.get_db()) as c,c:
            i,a=self.traza(c,pid)[0];fs=a['filas']
            for sql,args,pat in (
                      ('UPDATE acu_items SET cantidad=1.0001 WHERE id=?',(fs[0]['id'],),'3 decimales'),
                      ('UPDATE acu_items SET precio=1.055 WHERE id=?',(fs[0]['id'],),'2 decimales'),
                      ('UPDATE acu_items SET cantidad=25.12 WHERE id=?',(fs[3]['id'],),'3 decimales'),
                      ('UPDATE acu_items SET precio=21 WHERE id=?',(fs[3]['id'],),'tasa porcentual'),
                      ('UPDATE acu_items SET desperdicio=10 WHERE id=?',(fs[0]['id'],),'Cambios fuera'),
                      ('UPDATE partidas SET descripcion=? WHERE id=?',('Otra descripción',i),'Cambios fuera'),
                      ('DELETE FROM acu_items WHERE id=?',(fs[0]['id'],),'Altas, bajas'),
                      ('UPDATE acu_items SET cantidad=2 WHERE id=?',(fs[0]['id'],),'(alcance|parciales)')):
                c.execute('SAVEPOINT prueba')
                try:
                    c.execute(sql,args)
                    with self.assertRaisesRegex(ErrorExportacionBC3,pat):
                        generar_revision_acu_bc3_historica(c,pid)
                finally:
                    c.execute('ROLLBACK TO prueba');c.execute('RELEASE prueba')
            self.assertEqual(generar_revision_acu_bc3_historica(c,pid),ejemplo())

    def test_precio_compartido_consistente_y_dependencia_archivada(self):
        # El recurso F1 se usa en dos análisis. Una sola definición C debe
        # representar todas las ocurrencias; si se edita un precio común
        # hay que revisar todos los ACU que lo consumen.
        original=ejemplo()
        raw=original.replace(b'~C|B|ud|Precio directo|5||0|\r\n',
                             b'~C|B|ud|Precio directo|5||0|\r\n~D|B|F1\\1\\2.5\\|\r\n')
        self.ruta.write_bytes(raw)
        pid,_,_=self.importar()
        with closing(db.get_db()) as c,c:
            regs=self.traza(c,pid)
            self.assertEqual(len(regs),2)
            for i,a in regs:
                f=next(x for x in a['filas'] if x['codigo_bc3']=='F1')
                c.execute('UPDATE acu_items SET precio=3 WHERE id=?',(f['id'],))
                db._recalcular_pu(c,i)
            datos=generar_revision_acu_bc3_historica(c,pid)
            self.assertEqual(_conceptos_bc3(datos)[b'F1'][2],D(3))
            self.assertEqual(db._rn(db.calcular_totales(pid,conn=c)[1]['cd'],2),18.44)
            self.assertEqual(_descomposiciones(datos),_descomposiciones(raw))
        self.ruta.write_bytes(datos)
        nuevo,_,_=self.importar()
        with closing(db.get_db()) as c:
            self.assertEqual(generar_revision_acu_bc3_historica(c,nuevo),datos)
        # Una descomposición que no cuadra no puede sufrir un cambio de
        # precio indirecto por editar otra partida que comparte un recurso.
        raw=raw.replace(b'F1\\1\\2.5\\|',b'F1\\1\\2\\|')
        self.ruta.write_bytes(raw)
        bloqueado,_,info=self.importar()
        self.assertEqual(len(info['bc3_conciliacion_declarada']['archivados']),1)
        with closing(db.get_db()) as c,c:
            i,a=self.traza(c,bloqueado)[0]
            f=next(x for x in a['filas'] if x['codigo_bc3']=='F1')
            c.execute('UPDATE acu_items SET precio=3 WHERE id=?',(f['id'],))
            db._recalcular_pu(c,i)
            with self.assertRaisesRegex(ErrorExportacionBC3,'archivo|archivado'):
                generar_revision_acu_bc3_historica(c,bloqueado)

    @unittest.skipUnless(os.environ.get('BC3_DECLARADO_ORIGINAL'),'Requiere BC3 original contrastado.')
    def test_obra_real_y_precio_compartido(self):
        raw=Path(os.environ['BC3_DECLARADO_ORIGINAL']).read_bytes()
        self.ruta.write_bytes(raw)
        pid,_,_=self.importar();otro,_,_=self.importar()
        with closing(db.get_db()) as c,c:
            self.assertEqual(generar_revision_acu_bc3_historica(c,pid),raw)
            regs=self.traza(c,pid)
            i,a=next((i,a) for i,a in regs if a['codigo']=='01.01')
            f=next(f for f in a['filas'] if f['codigo_bc3']=='_MO01.01')
            # Una tasa usada por más de un análisis necesita un único
            # precio conceptual C: editarla en solo uno debe rechazarse.
            comun=next(x for x in a['filas'] if x['codigo_bc3']=='%CI')
            c.execute('SAVEPOINT desigual')
            try:
                c.execute('UPDATE acu_items SET cantidad=cantidad+1 WHERE id=?',(comun['id'],))
                db._recalcular_pu(c,i)
                with self.assertRaisesRegex(ErrorExportacionBC3,'Precios o tasas distintos'):
                    generar_revision_acu_bc3_historica(c,pid)
            finally:
                c.execute('ROLLBACK TO desigual');c.execute('RELEASE desigual')
            c.execute('UPDATE acu_items SET cantidad=1.01,precio=16.63 WHERE id=?',(f['id'],))
            self.assertEqual(db._recalcular_pu(c,i),38.81)
            j,z=next((i,a) for i,a in regs if a['codigo']=='601.41')
            f2=next(f for f in z['filas'] if f['codigo_bc3']=='%54000002')
            c.execute('UPDATE acu_items SET cantidad=21 WHERE id=?',(f2['id'],))
            self.assertEqual(db._recalcular_pu(c,j),826.33)
            g=leer_planilla_historica(c,i)
            fm=next(x for x in g['actual']['filas'] if x['indicador']==2 and x['dimensiones'][0] is not None)
            dims=list(fm['dimensiones']);dims[0]=str(D(dims[0])+1)
            guardar_ediciones_planilla_historica(c,i,[{'identificador':fm['identificador'],'dimensiones':dims}],version=0)
            datos=generar_revision_acu_bc3_historica(c,pid)
            self.assertEqual(db.calcular_totales(pid,conn=c)[1]['cd'],842978.07)
            self.assertEqual(_descomposiciones(datos)[b'902.15'],_descomposiciones(raw)[b'902.15'])
            self.assertEqual(_conceptos_bc3(datos)[b'902.15'],_conceptos_bc3(raw)[b'902.15'])
            r=aplicar_revision_acu_bc3_historica(c,otro,datos,sha256_actual=hashlib.sha256(raw).hexdigest(),confirmar=True)
            self.assertEqual((r['acus_modificados'],r['lineas_acu_modificadas'],r['planillas_modificadas']),(2,2,1))
            self.assertEqual(generar_revision_acu_bc3_historica(c,otro),datos)
            self.assertEqual(db.calcular_totales(otro,conn=c)[1]['cd'],842978.07)
            self.assertEqual(leer_fuente_declarada(c,otro),raw)
        salida=Path(self.tmp.name)/'revision-real.bc3'
        self.assertEqual(exportar_presupuesto_bc3(pid,salida,revision_acu_historicos=True),salida)
        self.assertEqual(salida.read_bytes(),datos)
        nuevo,_,info=guardar_presupuesto_bc3(str(salida),politica_precios='declarados',mediciones_historicas=True,acu_historicos=True)
        self.assertEqual(len(info['bc3_conciliacion_declarada']['archivados']),1)
        with closing(db.get_db()) as c:
            self.assertEqual(generar_revision_acu_bc3_historica(c,nuevo),datos)
            self.assertEqual(db.calcular_totales(nuevo,conn=c)[1]['cd'],842978.07)
            self.assertEqual(c.execute('SELECT COUNT(*) FROM bc3_acu_historicos WHERE proyecto_id=?',(nuevo,)).fetchone()[0],348)
            self.assertEqual(c.execute('SELECT COUNT(*) FROM metrados_detalle m JOIN planillas_historicas_bc3 n ON n.partida_id=m.partida_id WHERE n.proyecto_id=?',(nuevo,)).fetchone()[0],1255)
            self.assertEqual(c.execute('PRAGMA integrity_check').fetchone()[0],'ok')
