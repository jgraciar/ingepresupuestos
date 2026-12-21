# SPDX-License-Identifier: GPL-3.0-or-later
"""Contraste de ACU histórico autónomo: códigos, parciales y edición."""
from collections import Counter
from contextlib import closing, redirect_stdout
from decimal import Decimal as D
from io import StringIO
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from core import database as db
from core.bc3_importer import guardar_presupuesto_bc3, Bc3Error
from core.bc3_precios_declarados import leer_fuente_declarada
from core.bc3_revision_historica import generar_revision_bc3_historica
from core.bc3_exporter import ErrorExportacionBC3


def ejemplo():
    regs=[
        r'~V|SOFT S.A.|FIEBDC-3/2002|Presto 8.8||ANSI|',
        r'~K|\2\2\3\2\2\2\2\EUR\|0|',
        '~C|R##||Obra|13.54||0|',r'~D|R##|CAP\1\1\|',
        '~C|CAP#||Capítulo|13.54||0|',r'~D|CAP#|A\1\2\B\1\1\|',
        '~C|A|ud|Partida A|4.27||0|',r'~D|A|D1\1\1\F1\1\1\D%X\1\0.45\%Z\1\0.2\|',
        '~C|B|ud|Precio directo|5||0|',
        '~C|D1|ud|Material D|1.05||3|','~C|F1|ud|Material F|2||3|',
        '~C|D%X|%|Porcentaje D|45||0|','~C|%Z|UD|Porcentaje global|20||0|',
        r'~M|CAP#\A|1\1\|2|\Medición\2\\\\|',
        r'~M|CAP#\B|1\2\|1|\Medición\1\\\\|']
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

    def importar(self,acu=True):
        return guardar_presupuesto_bc3(str(self.ruta),politica_precios='declarados',
                                       mediciones_historicas=True,acu_historicos=acu)

    def test_sintetico_mascara_redondeo_colision_edicion_y_precio_directo(self):
        from scripts.planillas_bc3_historicas import main
        with redirect_stdout(StringIO()) as out:
            main([db.DB_PATH,'importar',str(self.ruta),'--acu-historicos','--confirmar'])
        pid=json.loads(out.getvalue())['proyecto_id']
        otro,_,info=self.importar()
        self.assertEqual(len(info['bc3_conciliacion_declarada']['archivados']),0)
        self.assertEqual(len(info['bc3_conciliacion_declarada']['directos']),1)
        with closing(db.get_db()) as c,c:
            self.assertEqual(db.calcular_totales(pid,conn=c)[1]['cd'],13.54)
            self.assertEqual(db.calcular_totales(otro,conn=c)[1]['cd'],13.54)
            self.assertEqual(generar_revision_bc3_historica(c,pid),ejemplo())
            self.assertEqual(generar_revision_bc3_historica(c,otro),ejemplo())
            for p in (pid,otro):
                i,raw=c.execute('SELECT partida_id,detalle_json FROM bc3_acu_historicos WHERE proyecto_id=?',(p,)).fetchone()
                traza=json.loads(raw)['filas']
                self.assertEqual([x['codigo_bc3'] for x in traza],['D1','F1','D%X','%Z'])
                self.assertEqual([D(x['parcial_esperado']) for x in traza],[D('1.05'),D('2.00'),D('.50'),D('.72')])
                self.assertEqual(traza[2]['coeficiente_esperado'],'0.011')
                self.assertEqual(traza[3]['unidad_origen'],'UD')
                self.assertIn('unidad_ud_porcentual_contrastada',traza[3]['proyeccion'])
                reales,_=db.get_acu_items(c,i)
                self.assertEqual({x['id']:D(str(x['parcial'])) for x in reales},
                                 {x['id']:D(x['parcial_esperado']) for x in traza})
                self.assertTrue(traza[0]['codigo_destino'].startswith('D1'))
                if p==otro:self.assertNotEqual(traza[0]['codigo_destino'],'D1')
            # La edición ordinaria del motor recalcula ambas bases, conservando el orden.
            c.execute('UPDATE acu_items SET cantidad=2 WHERE id=?',(traza[0]['id'],))
            self.assertEqual(db._recalcular_pu(c,i),6.07)
            parciales={r['id']:D(str(r['parcial'])) for r in db.get_acu_items(c,i)[0]}
            self.assertEqual(parciales[traza[2]['id']],D('.95'))
            self.assertEqual(parciales[traza[3]['id']],D('1.02'))
            self.assertEqual(db.calcular_totales(otro,conn=c)[1]['cd'],17.14)
            self.assertEqual(db.calcular_totales(pid,conn=c)[1]['cd'],13.54)
            self.assertEqual(leer_fuente_declarada(c,otro),ejemplo())
            with self.assertRaisesRegex(ErrorExportacionBC3,'Cambios fuera'):
                generar_revision_bc3_historica(c,otro)
        with closing(db.get_db()) as c:
            self.assertEqual(db.calcular_totales(otro,conn=c)[1]['cd'],17.14)
            self.assertEqual(c.execute('PRAGMA integrity_check').fetchone()[0],'ok')

    def test_ambiguo_no_se_activa_y_precision_explicita(self):
        # Base 20 y tasa 20: tanto el porcentaje como el producto
        # ordinario dan 4; no hay evidencia suficiente con unidad UD.
        raw=ejemplo().replace(b'|13.54||0|',b'|53||0|').replace(b'|4.27||0|',b'|24||0|')
        raw=raw.replace(b'D1\\1\\1\\F1\\1\\1\\D%X\\1\\0.45\\%Z\\1\\0.2\\',b'F1\\1\\10\\%Z\\1\\0.2\\')
        self.ruta.write_bytes(raw)
        pid,_,info=self.importar()
        arch=next(iter(info['bc3_conciliacion_declarada']['archivados'].values()))
        self.assertEqual(arch['motivos'],['unidad_ud_porcentual_ambigua'])
        with closing(db.get_db()) as c:
            self.assertEqual(db.calcular_totales(pid,conn=c)[1]['cd'],53)
            self.assertEqual(c.execute('SELECT COUNT(*) FROM acu_items').fetchone()[0],0)
        db.set_decimales_cant_acu(3)
        with self.assertRaisesRegex(Bc3Error,'precisión'):
            self.importar()
        with self.assertRaisesRegex(Bc3Error,'requieren mediciones'):
            guardar_presupuesto_bc3(str(self.ruta),politica_precios='declarados',acu_historicos=True)
        with closing(db.get_db()) as c:
            self.assertEqual(c.execute('SELECT COUNT(*) FROM proyectos').fetchone()[0],1)

    @unittest.skipUnless(os.environ.get('BC3_DECLARADO_ORIGINAL'),'Requiere BC3 original contrastado.')
    def test_obra_real_recuperacion_y_persistencia(self):
        raw=Path(os.environ['BC3_DECLARADO_ORIGINAL']).read_bytes()
        self.ruta.write_bytes(raw)
        viejo,_,a=self.importar(False);pid,_,b=self.importar()
        anteriores=set(a['bc3_conciliacion_declarada']['archivados'])
        posteriores=set(b['bc3_conciliacion_declarada']['archivados'])
        self.assertEqual((len(anteriores),len(posteriores),len(anteriores-posteriores)),(41,1,40))
        self.assertFalse(posteriores- anteriores)
        self.assertEqual(len(b['bc3_conciliacion_declarada']['directos']),1)
        arch=next(iter(b['bc3_conciliacion_declarada']['archivados'].values()))
        self.assertEqual((arch['precio_declarado'],arch['precio_calculado']),('277.00','133.01'))
        with closing(db.get_db()) as c:
            regs=c.execute('SELECT partida_id,detalle_json FROM bc3_acu_historicos WHERE proyecto_id=?',(pid,)).fetchall()
            self.assertEqual(len(regs),348)
            filas=[x for r in regs for x in json.loads(r['detalle_json'])['filas']]
            self.assertEqual(len(filas),1587)
            self.assertEqual(sum(f['unidad'].startswith('%') for f in filas),590)
            self.assertEqual(sum('unidad_ud_porcentual_contrastada' in f['proyeccion'] for f in filas),10)
            self.assertEqual(sum('tipo0_hoja_material_convencion_bc3' in f['proyeccion'] for f in filas),117)
            self.assertEqual(len(db.partidas_pu_inconsistente(c,pid)),0)
            self.assertEqual(db.calcular_totales(pid,conn=c)[1]['cd'],842818.85)
            self.assertEqual(generar_revision_bc3_historica(c,pid),raw)
            self.assertEqual(generar_revision_bc3_historica(c,viejo),raw)
            self.assertEqual(leer_fuente_declarada(c,pid),raw)
            self.assertEqual(c.execute('PRAGMA integrity_check').fetchone()[0],'ok')
            from core.planilla_historica_bc3 import leer_planilla_historica,guardar_ediciones_planilla_historica
            i=c.execute('SELECT partida_id FROM planillas_historicas_bc3 WHERE proyecto_id=? ORDER BY partida_id',(pid,)).fetchone()[0]
            g=leer_planilla_historica(c,i)
            f=next(x for x in g['actual']['filas'] if x['indicador']==2 and x['dimensiones'][0] is not None)
            dims=list(f['dimensiones']);dims[0]=str(D(dims[0])+1)
            guardar_ediciones_planilla_historica(c,i,[{'identificador':f['identificador'],'dimensiones':dims}],version=0)
            revisado=generar_revision_bc3_historica(c,pid)
            self.assertEqual(db.calcular_totales(pid,conn=c)[1]['cd'],842854.83)
            c.commit()
        self.ruta.write_bytes(revisado)
        nuevo,_,_=self.importar()
        with closing(db.get_db()) as c:
            self.assertEqual(generar_revision_bc3_historica(c,nuevo),revisado)
            self.assertEqual(db.calcular_totales(nuevo,conn=c)[1]['cd'],842854.83)
            self.assertEqual(c.execute('SELECT COUNT(*) FROM bc3_acu_historicos WHERE proyecto_id=?',(nuevo,)).fetchone()[0],348)
            self.assertEqual(c.execute('SELECT COUNT(*) FROM bc3_analisis_archivados WHERE proyecto_id=?',(nuevo,)).fetchone()[0],1)
