# SPDX-License-Identifier: GPL-3.0-or-later
"""Contraste de proyecciones nativas equivalentes en archivos BC3 reales."""
from decimal import Decimal as D, ROUND_HALF_UP
from pathlib import Path
from tempfile import TemporaryDirectory
import os
import unittest
from unittest.mock import patch

from core import database as db
from core.bc3_exporter import Concepto, Componente, Medicion, ErrorExportacionBC3, guardar_bc3
from core.bc3_presupuesto import exportar_presupuesto_bc3
from core.bc3_importer import leer_bc3, filas_medicion, import_bc3_presupuesto, guardar_presupuesto_bc3, Bc3Error
from core.bc3_mediciones_nativas import lineas_equivalentes, PREFIJO
from core.planilla_nativa_ole import activar_planilla_ole, leer_planilla_ole
from core.revision_mediciones_ole import crear_revision_ole, preparar_revision_ole, _sha
from test_revision_mediciones_ole import grupo
from test_planilla_nativa_ole import conectar, esquema, partida


class Equivalencias(unittest.TestCase):
    def setUp(self):
        self.tmp=TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.ruta=Path(self.tmp.name)/'equivalente.bc3'
        self.dbpath=Path(self.tmp.name)/'obra.db'
        self.c=conectar(self.dbpath)
        self.addCleanup(self.c.close)
        esquema(self.c)
        old=db.get_decimales_metrado()
        self.addCleanup(db.set_decimales_metrado,old)
        db.set_decimales_metrado(2)
        old=db.get_decimales_ppto()
        self.addCleanup(db.set_decimales_ppto,old)
        db.set_decimales_ppto(2)

    def cargar(self):
        formula=grupo(2,15,[(69,(D(2),D(3),D(1),D(0)),b'a*b'),
                            (0,(D(4),D(3),D(1),D(0)),b'Texto #|~\\ % ;[]='),
                            (80,(D(0),)*4,b'')])
        cero=grupo(3,3,[(0,(D('1.125'),D(0),None,None),b'Cero neutro'),
                        (0,(D('1.5'),D('2'),None,None),b'Factores')])
        fuente=b'origen sintetico'
        with patch('core.revision_mediciones_ole.preparar_revision_ole',
             return_value={'sha256':_sha(fuente),'precision':3,'grupos':[formula,cero]}):
            i=crear_revision_ole(self.c,fuente,confirmar=True)
        ps=[]
        for o in (formula,cero):
            pid=partida(self.c,o)
            activar_planilla_ole(self.c,i,o['relacion'],pid,version=0,confirmar=True)
            ps.append(pid)
        self.c.commit()
        return ps

    def comparar_lineas(self, grupos):
        # Presupuesto estructurado de contraste; conceptos neutrales para
        # aislar la representación de mediciones de C/T y ACU originales.
        cs=[];ds={'OBRA':[]};ms=[];esperados={}
        subtotal=D(0)
        dm=max(g['precision'] for g in grupos)
        for i,g in enumerate(grupos,1):
            codigo=f'P{i}'
            total=D(g['actual']['total'])
            cs.append(Concepto(codigo,'m','Partida '+str(i),D(100)))
            ds['OBRA'].append(Componente(codigo,cantidad=total))
            ms.append(Medicion('OBRA',codigo,(i,),total,lineas_equivalentes(g)))
            subtotal+=(total*100).quantize(D('.01'),rounding=ROUND_HALF_UP)
            esperados[codigo]=g
        cs.insert(0,Concepto('OBRA##','','Obra de contraste',subtotal))
        guardar_bc3(self.ruta,cs,ds,ms,dm=dm,dsp=dm,permitir_formulas_legacy=False)
        b=leer_bc3(str(self.ruta))
        self.assertEqual(len(b['mediciones']),len(grupos))
        self.assertEqual(D(str(b['conceptos']['OBRA']['precio'])),subtotal)
        self.assertEqual((b['decimales_medicion'],b['decimales_linea_medicion']),(dm,dm))
        n=0
        for m in b['mediciones']:
            g=esperados[m['hijo']]
            fuente=g['actual']['filas']
            self.assertEqual(D(str(m['total'])),D(g['actual']['total']))
            self.assertEqual(len(m['lineas']),len(fuente))
            salida=filas_medicion(m['lineas'],decimales=dm)
            for ln,f,leida in zip(m['lineas'],fuente,salida):
                self.assertEqual(ln[0],'')
                self.assertTrue(ln[1].startswith(PREFIJO))
                self.assertEqual(D(str(leida['parcial'])),D(f['parcial_redondeado']))
                self.assertEqual(leida['descripcion'],ln[1])
            self.assertEqual(sum((D(str(f['parcial'])) for f in salida),D(0)),D(g['actual']['total']))
            n+=len(fuente)
        self.c.execute('CREATE TABLE IF NOT EXISTS recursos(codigo TEXT,tipo TEXT,descripcion TEXT,unidad TEXT)')
        self.c.commit()
        with patch.object(db,'get_db',lambda: conectar(self.dbpath)):
            info,partidas,_,_,mets=import_bc3_presupuesto(str(self.ruta))
        self.assertTrue(info['bc3_mediciones_nativas_equivalentes'])
        self.assertEqual(len(mets),len(grupos))
        self.assertEqual(sum((D(str(p['metrado']))*D(str(p['precio_unitario']))
                             ).quantize(D('.01'),rounding=ROUND_HALF_UP)
                             for p in partidas if not p['es_titulo']),subtotal)
        self.assertEqual(sum(len(fs) for fs in mets.values()),n)
        return n

    def test_formula_cero_factores_y_escapes(self):
        p,q=self.cargar()
        gs=[leer_planilla_ole(self.c,p),leer_planilla_ole(self.c,q)]
        self.assertEqual(self.comparar_lineas(gs),5)
        l=lineas_equivalentes(gs[0])
        self.assertEqual(l[0][1:5],(D('6'),None,None,None))
        self.assertIn('expresión=[a*b]',l[1][0])
        self.assertIn('%23%7C%7E%5C %25 %3B%5B%5D%3D',l[1][0])
        self.assertIn('marca=P',l[2][0])
        self.assertEqual(l[2][1],D(0))
        l2=lineas_equivalentes(gs[1])
        self.assertEqual(l2[0][1:5],(D('1.125'),None,None,None))
        self.assertEqual(l2[1][1:5],(D('1.5'),D(2),None,None))
        self.c.execute('CREATE TABLE IF NOT EXISTS recursos(codigo TEXT,tipo TEXT,descripcion TEXT,unidad TEXT)')
        self.c.commit()
        with patch.object(db,'get_db',lambda: conectar(self.dbpath)):
            info,ps,_,_,mets=import_bc3_presupuesto(str(self.ruta))
            self.assertTrue(info['bc3_mediciones_nativas_equivalentes'])
            self.assertEqual(len(mets),2)
            self.assertEqual([D(str(p['metrado'])) for p in ps if not p['es_titulo']],[D(18),D('4.125')])
            with self.assertRaisesRegex(Bc3Error,'al menos 3 decimales'):
                guardar_presupuesto_bc3(str(self.ruta))

    def test_medicion_adulterada_y_rechazo_redondeo_mixto(self):
        p,q=self.cargar()
        gs=[leer_planilla_ole(self.c,p),leer_planilla_ole(self.c,q)]
        self.comparar_lineas(gs)
        b=leer_bc3(str(self.ruta))
        ln=b['mediciones'][0]['lineas'][0]
        anterior='\\'.join(ln)+'\\'
        alterada=ln.copy()
        alterada[2]='7.000'
        nueva='\\'.join(alterada)+'\\'
        datos=self.ruta.read_bytes()
        self.assertIn(anterior.encode('cp1252'),datos)
        self.ruta.write_bytes(datos.replace(anterior.encode('cp1252'),nueva.encode('cp1252'),1))
        with patch.object(db,'get_db',lambda: conectar(self.dbpath)):
            with self.assertRaisesRegex(Bc3Error,'no concilian'):
                import_bc3_presupuesto(str(self.ruta))
        anterior=self.ruta.read_bytes()
        conceptos=(Concepto('OBRA##','','Obra',D('1.13')),Concepto('P','m','Partida',D(1)))
        descomp={'OBRA':[Componente('P',cantidad=D('1.13'))]}
        mediciones=[Medicion('OBRA','P',(1,),D('1.13'),(('Redondeo',D('1.125'),None,None,None,D('1.13')),))]
        with self.assertRaisesRegex(ErrorExportacionBC3,'Redondeos mixtos'):
            guardar_bc3(self.ruta,conceptos,descomp,mediciones,dm=3,dsp=3,permitir_formulas_legacy=False)
        self.assertEqual(self.ruta.read_bytes(),anterior)

    def test_api_sqlite_mixta_autorizacion_y_coste(self):
        p,q=self.cargar()
        self.c.executescript('''
          ALTER TABLE proyectos ADD COLUMN nombre TEXT DEFAULT 'Obra mixta';
          ALTER TABLE proyectos ADD COLUMN moneda TEXT DEFAULT 'Euros';
          ALTER TABLE partidas ADD COLUMN especificaciones TEXT DEFAULT '';
          ALTER TABLE partidas ADD COLUMN rendimiento REAL DEFAULT 1;
          ALTER TABLE sub_presupuestos ADD COLUMN proyecto_id INTEGER;
          ALTER TABLE sub_presupuestos ADD COLUMN nombre TEXT;
          ALTER TABLE acero_detalle ADD COLUMN orden INTEGER;
          ALTER TABLE acero_detalle ADD COLUMN id INTEGER;
          ALTER TABLE pie_rubros ADD COLUMN orden INTEGER;
          CREATE TABLE recursos(id INTEGER PRIMARY KEY, codigo TEXT, descripcion TEXT, tipo TEXT,
                                unidad TEXT, precio REAL, indice_inei TEXT);
          CREATE TABLE acu_items(id INTEGER PRIMARY KEY, partida_id INTEGER, recurso_id INTEGER,
                                 sub_partida_id INTEGER, cuadrilla REAL, cantidad REAL,
                                 precio REAL, desperdicio REAL, orden INTEGER);
          INSERT INTO partidas(proyecto_id,item,descripcion,unidad,metrado,precio_unitario)
              VALUES(1,'99','Medición convencional','m',1.125,100);
        ''')
        self.c.commit()
        # The real total function uses local precision for native groups and
        # global precision for the ordinary item. No ACUs or taxes here.
        def abrir():
            c=conectar(self.dbpath)
            c.create_function('mo_rank',1,db._orden_mo)
            return c
        self.ruta.write_bytes(b'archivo anterior')
        with patch.object(db,'get_db',abrir),patch.object(db,'DB_PATH',self.dbpath), \
             patch.object(db,'totales_de_cd',side_effect=lambda c,pid,cd,proyecto=None:{'cd':cd}):
            with self.assertRaisesRegex(ErrorExportacionBC3,'autorización'):
                exportar_presupuesto_bc3(1,self.ruta)
            self.assertEqual(self.ruta.read_bytes(),b'archivo anterior')
            exportar_presupuesto_bc3(1,self.ruta,permitir_mediciones_equivalentes=True)
        b=leer_bc3(str(self.ruta))
        self.assertEqual([D(str(m['total'])) for m in b['mediciones']],[D(18),D('4.125'),D('1.13')])
        self.assertEqual(D(str(b['conceptos']['OBRA']['precio'])),D('2325.50'))
        self.assertEqual(b['decimales_medicion'],3)
        self.assertEqual(db.get_decimales_metrado(),2)
        self.assertEqual(leer_planilla_ole(self.c,q)['actual']['total'],'4.125')

    @unittest.skipUnless(os.environ.get('OLE_ORIGINALES'),'Requiere originales del artefacto.')
    def test_336_planillas_originales(self):
        from core.auditoria_mediciones_menfis import auditar_mediciones_menfis
        from core.auditoria_menfis_ole import CFB
        grupos=[];archivos=0
        for p in sorted(Path(os.environ['OLE_ORIGINALES']).glob('*.men')):
            datos=p.read_bytes()
            if not datos.startswith(CFB) or auditar_mediciones_menfis(datos) is None:
                continue
            m=preparar_revision_ole(datos);i=crear_revision_ole(self.c,datos,confirmar=True)
            archivos+=1
            for o in m['grupos']:
                pid=partida(self.c,o)
                grupos.append(activar_planilla_ole(self.c,i,o['relacion'],pid,version=0,confirmar=True))
        self.assertEqual((archivos,len(grupos),self.comparar_lineas(grupos)),(10,336,3730))
