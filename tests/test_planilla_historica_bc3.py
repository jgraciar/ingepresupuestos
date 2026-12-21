# SPDX-License-Identifier: GPL-3.0-or-later
"""Lectura autónoma de planillas Presto 8.8/2002 y edición versionada."""
from contextlib import closing, redirect_stdout
from decimal import Decimal as D
from io import StringIO
import hashlib
import json
import os
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from core import database as db
from core.bc3_importer import guardar_presupuesto_bc3, Bc3Error
from core.bc3_precios_declarados import leer_fuente_declarada
from core.planilla_historica_bc3 import (CABECERA,leer_planilla_historica,
    guardar_ediciones_planilla_historica)
from core.bc3_presupuesto import exportar_presupuesto_bc3
from core.bc3_exporter import ErrorExportacionBC3
from core.bc3_revision_historica import (generar_revision_bc3_historica,
    exportar_revision_bc3_historica, aplicar_revision_bc3_historica)
from core.contraste_factor_pzh import _descomposiciones
from core.reporte_mediciones_nativas import datos_planilla,tabla_html


def ejemplo():
    filas=[('', ' Cabecera ', '', '', '', ''),
           ('', 'Sin unidades', '', '3', '4', ''),
           ('', 'Primer tramo', '2', '3', '', ''),
           ('1','Cierra bloque','1','2','',''),
           ('','Cero explícito','0','9','','')]
    m='\\'.join(x for f in filas for x in f)+'\\'
    regs=[CABECERA.decode('ascii'),r'~K|\2\2\3\2\2\2\2\EUR\|0|',
          '~C|R##||Obra|40||0|',r'~D|R##|CAP\1\1\|',
          '~C|CAP#||Capítulo|40||0|',r'~D|CAP#|A\1\8\|',
          '~C|A|m|Partida|5||0|',r'~M|CAP#\A|1\1\|8|'+m+'|']
    return ('\r\n'.join(regs)+'\r\n').encode('cp1252')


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
        return guardar_presupuesto_bc3(str(self.ruta),politica_precios='declarados',mediciones_historicas=True)

    def test_sintetico_proteccion_edicion_informe_y_cli(self):
        from scripts.planillas_bc3_historicas import main
        with redirect_stdout(StringIO()) as out:
            main([db.DB_PATH,'importar',str(self.ruta),'--confirmar'])
        pid=json.loads(out.getvalue())['proyecto_id']
        with closing(db.get_db()) as c, c:
            i=c.execute('SELECT partida_id FROM planillas_historicas_bc3').fetchone()[0]
            self.assertEqual(db.precisiones_metrado_nativas(c),{i:2})
            g=leer_planilla_historica(c,i)
            fs=g['actual']['filas']
            self.assertEqual([D(f['parcial']) for f in fs],[0,0,6,2,0])
            self.assertEqual(D(fs[3]['subtotal']),8)
            self.assertEqual(fs[1]['dimensiones'],[None,'3','4',None])
            self.assertEqual(fs[4]['dimensiones'][0],'0')
            self.assertEqual(bytes.fromhex(fs[0]['comentario_hex']),b' Cabecera ')
            self.assertEqual(db.calcular_totales(pid,conn=c)[1]['cd'],40)
            with self.assertRaises(sqlite3.IntegrityError):
                c.execute('UPDATE metrados_detalle SET parcial=3 WHERE id=?',(g['ids'][0],))
            with self.assertRaises(sqlite3.IntegrityError):
                c.execute('UPDATE partidas SET metrado=3 WHERE id=?',(i,))
            with self.assertRaises(ErrorExportacionBC3):
                exportar_presupuesto_bc3(pid,Path(self.tmp.name)/'salida.bc3')
            nuevas=guardar_ediciones_planilla_historica(c,i,[{'identificador':4,'dimensiones':['2','2',None,None]}],version=0)
            self.assertEqual(nuevas['ids'],g['ids'])
            self.assertEqual(nuevas['origen'],g['origen'])
            self.assertEqual(D(nuevas['actual']['filas'][3]['subtotal']),10)
            self.assertEqual(db.calcular_totales(pid,conn=c)[1]['cd'],50)
            with self.assertRaises(ValueError):
                guardar_ediciones_planilla_historica(c,i,[{'identificador':4,'comentario':'obsoleto'}],version=0)
            with self.assertRaises(ValueError):
                guardar_ediciones_planilla_historica(c,i,[{'identificador':4,'dimensiones':['1.123',None,None,None]}],version=1)
            self.assertEqual(leer_planilla_historica(c,i),nuevas)
            informe=datos_planilla(c,i)
            self.assertEqual(informe['tipo_planilla'],'BC3 histórico')
            self.assertIn('calculado a partir del BC3',tabla_html(informe))
            self.assertIn('Sin unidades: aporta 0',tabla_html(informe))
            self.assertEqual(leer_fuente_declarada(c,pid),ejemplo())
        with closing(db.get_db()) as c:
            self.assertEqual(leer_planilla_historica(c,i),nuevas)
            self.assertEqual(c.execute('PRAGMA integrity_check').fetchone()[0],'ok')
        with redirect_stdout(StringIO()) as out:
            main([db.DB_PATH,'leer',str(i)])
        self.assertEqual(json.loads(out.getvalue())['version'],1)

    def test_revision_autonoma_cli_y_aplicacion_protegida(self):
        from scripts.planillas_bc3_historicas import main
        original=ejemplo();pid,_,_=self.importar();otro,_,_=self.importar()
        huella=hashlib.sha256(original).hexdigest()
        salida=Path(self.tmp.name)/'revision.bc3'
        with closing(db.get_db()) as c,c:
            self.assertEqual(generar_revision_bc3_historica(c,pid),original)
            i=c.execute('SELECT partida_id FROM planillas_historicas_bc3 WHERE proyecto_id=?',(pid,)).fetchone()[0]
            j=c.execute('SELECT partida_id FROM planillas_historicas_bc3 WHERE proyecto_id=?',(otro,)).fetchone()[0]
            g=leer_planilla_historica(c,j)
            guardar_ediciones_planilla_historica(c,i,[{'identificador':4,'dimensiones':['2','2',None,None]}],version=0)
            datos=generar_revision_bc3_historica(c,pid)
            self.assertNotEqual(datos,original)
            self.assertEqual(db.calcular_totales(pid,conn=c)[1]['cd'],50)
            with self.assertRaises(ErrorExportacionBC3):exportar_revision_bc3_historica(c,pid,salida)
            self.assertFalse(salida.exists())
            with self.assertRaises(ErrorExportacionBC3):
                aplicar_revision_bc3_historica(c,otro,datos,sha256_actual=huella)
            with self.assertRaises(ErrorExportacionBC3):
                aplicar_revision_bc3_historica(c,otro,datos,sha256_actual='0'*64,confirmar=True)
            falso=datos.replace(b'~C|A|m|Partida|5|',b'~C|A|m|Partida|6|')
            with self.assertRaises(ErrorExportacionBC3):
                aplicar_revision_bc3_historica(c,otro,falso,sha256_actual=huella,confirmar=True)
            with patch('core.bc3_revision_historica.generar_revision_bc3_historica',side_effect=ErrorExportacionBC3('Forzar reversión')):
                with self.assertRaises(ErrorExportacionBC3):
                    aplicar_revision_bc3_historica(c,otro,datos,sha256_actual=huella,confirmar=True)
            self.assertEqual(leer_planilla_historica(c,j),g)
            self.assertEqual(generar_revision_bc3_historica(c,otro),original)
            r=aplicar_revision_bc3_historica(c,otro,datos,sha256_actual=huella,confirmar=True)
            self.assertEqual((r['planillas_modificadas'],r['filas_modificadas']),(1,1))
            self.assertEqual(leer_planilla_historica(c,j)['ids'],g['ids'])
            self.assertEqual(generar_revision_bc3_historica(c,otro),datos)
            with self.assertRaises(ErrorExportacionBC3):
                aplicar_revision_bc3_historica(c,otro,original,sha256_actual=huella,confirmar=True)
            r=aplicar_revision_bc3_historica(c,otro,original,sha256_actual=hashlib.sha256(datos).hexdigest(),confirmar=True)
            self.assertEqual(generar_revision_bc3_historica(c,otro),original)
            self.assertEqual(leer_planilla_historica(c,j)['version'],2)
            self.assertEqual(leer_fuente_declarada(c,pid),original)
        with redirect_stdout(StringIO()) as out:
            main([db.DB_PATH,'huella',str(pid)])
        self.assertEqual(json.loads(out.getvalue())['sha256'],hashlib.sha256(datos).hexdigest())
        with redirect_stdout(StringIO()):
            main([db.DB_PATH,'exportar',str(pid),str(salida),'--confirmar'])
        self.assertEqual(salida.read_bytes(),datos)
        with redirect_stdout(StringIO()):
            main([db.DB_PATH,'aplicar',str(otro),str(salida),'--sha256-actual',huella,'--confirmar'])
        with closing(db.get_db()) as c:
            self.assertEqual(generar_revision_bc3_historica(c,otro),datos)
            self.assertEqual(c.execute('PRAGMA integrity_check').fetchone()[0],'ok')
            with self.assertRaises(ErrorExportacionBC3):exportar_revision_bc3_historica(c,pid,salida,confirmar=True)
        self.assertEqual(salida.read_bytes(),datos)

    def test_revision_no_pierde_ediciones_ajenas_a_mediciones(self):
        pid,_,_=self.importar()
        with closing(db.get_db()) as c,c:
            # La huella comprueba cambios de composición aunque no se
            # recalculen el precio unitario ni el importe de la partida.
            i=c.execute('SELECT partida_id FROM planillas_historicas_bc3 WHERE proyecto_id=?',(pid,)).fetchone()[0]
            for sql,params in (
                    ('UPDATE acu_items SET cantidad=cantidad+1 WHERE partida_id=?',(i,)),
                    ('UPDATE partidas SET precio_unitario=precio_unitario+1 WHERE id=?',(i,)),
                    ('UPDATE proyectos SET nombre=? WHERE id=?',('Otra obra',pid)),
                    ('UPDATE partidas SET descripcion=? WHERE id=?',('Otra partida',i)),
                    ('INSERT INTO gastos_generales(proyecto_id,descripcion) VALUES (?,?)',(pid,'Otro'))):
                c.execute('SAVEPOINT prueba')
                try:
                    c.execute(sql,params)
                    with self.assertRaisesRegex(ErrorExportacionBC3,'Cambios fuera'):
                        generar_revision_bc3_historica(c,pid)
                finally:
                    c.execute('ROLLBACK TO prueba');c.execute('RELEASE prueba')
            g=leer_planilla_historica(c,i)
            guardar_ediciones_planilla_historica(c,i,[{'identificador':1,'comentario':'a|b'}],version=g['version'])
            with self.assertRaises(ErrorExportacionBC3):
                generar_revision_bc3_historica(c,pid)
            c.execute('DELETE FROM bc3_huella_revision_historica WHERE proyecto_id=?',(pid,))
            with self.assertRaisesRegex(ErrorExportacionBC3,'reimporte'):
                generar_revision_bc3_historica(c,pid)

    def test_rechazar_variantes_discrepancias_y_rutas_sin_guardar(self):
        original=ejemplo()
        for datos in (original.replace(b'Presto 8.8',b'Presto 8.9'),
                      original.replace(b'|8|',b'|9|'),
                      original.replace(b'CAP#|A\\1\\8\\',b'CAP#|A\\1\\9\\'),
                      original.replace(b'|1\\1\\|8|',b'|1\\2\\|8|'),
                      original.replace(b'1\\Cierra',b'2\\Cierra')):
            with self.subTest():
                self.ruta.write_bytes(datos)
                with self.assertRaises(Bc3Error):self.importar()
                with closing(db.get_db()) as c:
                    self.assertEqual(c.execute('SELECT count(*) FROM proyectos').fetchone()[0],0)

    @unittest.skipUnless(os.environ.get('BC3_DECLARADO_ORIGINAL'),'Requiere BC3 original contrastado.')
    def test_obra_real_autonoma(self):
        raw=Path(os.environ['BC3_DECLARADO_ORIGINAL']).read_bytes()
        self.ruta.write_bytes(raw)
        pid,_,info=self.importar()
        self.assertEqual(len(info['bc3_planillas_historicas']),350)
        self.assertEqual(info['bc3_conciliacion_declarada']['pem_centimos'],84281885)
        with closing(db.get_db()) as c,c:
            self.assertEqual(generar_revision_bc3_historica(c,pid),raw)
            regs=c.execute('SELECT * FROM planillas_historicas_bc3 ORDER BY partida_id').fetchall()
            self.assertEqual(len(regs),350)
            self.assertEqual(sum(len(json.loads(x['actual_json'])['filas']) for x in regs),1255)
            self.assertEqual(sum(f['indicador']==2 for x in regs for f in json.loads(x['actual_json'])['filas']),47)
            self.assertEqual(c.execute('SELECT COUNT(*) FROM metrados_detalle m JOIN planillas_historicas_bc3 n ON n.partida_id=m.partida_id').fetchone()[0],1255)
            i=regs[0]['partida_id']
            g=leer_planilla_historica(c,i);f=next(f for f in g['actual']['filas'] if f['indicador']==2 and f['dimensiones'][0] is not None)
            dims=list(f['dimensiones']);dims[0]=str(D(dims[0])+1)
            g2=guardar_ediciones_planilla_historica(c,i,[{'identificador':f['identificador'],'dimensiones':dims}],version=0)
            self.assertEqual(D(g2['actual']['total']),36)
            self.assertEqual(db.calcular_totales(pid,conn=c)[1]['cd'],842854.83)
            self.assertEqual(leer_fuente_declarada(c,pid),raw)
            editado=generar_revision_bc3_historica(c,pid)
            self.assertEqual(hashlib.sha256(editado).hexdigest(),
                             '575d403d283e5ddc6a6c2c7e719bd1b47bff55d9697e8d4527b76b490e7569ef')
            antiguos,nuevos=_descomposiciones(raw),_descomposiciones(editado)
            # Todos los descompuestos analíticos permanecen en el archivo;
            # únicamente cambia una asociación de capítulo a partida.
            cambios=[k for k in antiguos if antiguos[k]!=nuevos[k]]
            self.assertEqual(len(cambios),1)
            self.assertEqual(c.execute('SELECT count(*) FROM bc3_analisis_archivados WHERE proyecto_id=?',(pid,)).fetchone()[0],41)
            c.execute('SAVEPOINT archivo')
            try:
                c.execute("UPDATE bc3_analisis_archivados SET detalle_json='{}' WHERE proyecto_id=?",(pid,))
                with self.assertRaisesRegex(ErrorExportacionBC3,'Cambios fuera'):
                    generar_revision_bc3_historica(c,pid)
            finally:
                c.execute('ROLLBACK TO archivo');c.execute('RELEASE archivo')
        salida=Path(self.tmp.name)/'revision-real.bc3'
        self.assertEqual(exportar_presupuesto_bc3(pid,salida,revision_mediciones_historicas=True),salida)
        self.assertEqual(salida.read_bytes(),editado)
        otro,_,info2=guardar_presupuesto_bc3(str(salida),politica_precios='declarados',mediciones_historicas=True)
        self.assertEqual(info2['bc3_conciliacion_declarada']['pem_centimos'],84285483)
        with closing(db.get_db()) as c,c:
            self.assertEqual(generar_revision_bc3_historica(c,otro),editado)
            self.assertEqual(c.execute('SELECT count(*) FROM bc3_analisis_archivados WHERE proyecto_id=?',(otro,)).fetchone()[0],41)
            self.assertEqual(c.execute('SELECT COUNT(*) FROM metrados_detalle m JOIN planillas_historicas_bc3 n ON n.partida_id=m.partida_id WHERE n.proyecto_id=?',(otro,)).fetchone()[0],1255)
            self.assertEqual(leer_fuente_declarada(c,otro),editado)
            self.assertEqual(c.execute('PRAGMA integrity_check').fetchone()[0],'ok')
