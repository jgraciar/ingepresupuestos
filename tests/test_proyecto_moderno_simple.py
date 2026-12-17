# SPDX-License-Identifier: GPL-3.0-or-later
import hashlib
import unittest
from contextlib import closing
from dataclasses import replace
from decimal import Decimal as D
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace as N
from unittest.mock import patch
from core import database as db
from core import proyecto_moderno_simple as imp
from core.proyeccion_presupuesto_simple_moderno import FilaSimple, PresupuestoSimple
from core.detalle_presupuesto_simple_moderno import LineaSimple
from core.pie_nativo_moderno import PieNativo, calcular_pie_nativo, configurar_pie_nativo


class ProyectoModernoTest(unittest.TestCase):
    def setUp(self):
        tmp=TemporaryDirectory();self.addCleanup(tmp.cleanup)
        for k,v in (('DB_PATH',Path(tmp.name)/'test.sqlite'),('al_guardar',None),
                    ('_DECIMALES_PPTO',2),('_DECIMALES_METRADO',2)):
            p=patch.object(db,k,v);p.start();self.addCleanup(p.stop)
        db.init_db();db.set_decimales_ppto(2);db.set_decimales_metrado(2)
        original=b'fuente sintetica'
        self.v=imp.VistaPreviaModerna(original,hashlib.sha256(original).hexdigest(),
            b'R',10,D('10'),2,2,2,1,1,'presupuesto_textos_mediciones_pie_ordinario_sin_certificaciones',
            PieNativo(D(10),D(6),D(21),D(21)))
        p=PresupuestoSimple(b'R',D(10),D(10),(
            FilaSimple((1,),b'C',b'R',True,None,D(10),D(1),D(10),D(10),'ordinal'),
            FilaSimple((1,1),b'A',b'C',False,D(2),D(5),D(2),D(5),D(10),'ordinal'),
            FilaSimple((2,),b'D',b'R',True,None,D(0),D(1),D(0),D(0),'ordinal'),
            FilaSimple((2,1),b'A',b'D',False,None,D(5),D(0),D(5),D(0),'ordinal')),
            (b'PLAN',))
        ms={(b'C',b'A'):(LineaSimple(1,'Tramo',(D(2),None,None,None),D(2)),),
            (b'D',b'A'):(LineaSimple(2,None,(None,None,None,None),D(0)),)}
        cs={k:N(resumen=k,unidad=b'm') for k in (b'R',b'A',b'C',b'D')}
        mock=patch.object(imp,'_modelo',return_value=(self.v,p,ms,{b'A':'Texto'},cs))
        mock.start();self.addCleanup(mock.stop)

    def test_importa_reabre_y_conserva_ausencia(self):
        with closing(db.get_db()) as c,c:
            r=imp.importar_proyecto_moderno(c,self.v,confirmar=True,moneda='Euros')
            pid=r['proyecto_id']
        with closing(db.get_db()) as c:
            original,m=imp.recuperar_fuente_moderno(c,pid)
            self.assertEqual(original,self.v.original)
            aa=[x for x in m['partidas'] if x['codigo']=='41']
            self.assertEqual(len(aa),2)
            self.assertEqual([x['cantidad_nativa'] for x in aa],['2',None])
            self.assertEqual(m['conceptos_residuales'],['504c414e'])
            self.assertFalse(m['certificaciones_activas_importadas'])
            tot=db.calcular_totales(pid,conn=c)[1]
            self.assertEqual(tot['cd'],10)
            self.assertEqual(tot['total'],14.04)
            self.assertTrue(m['pie_nativo_importado'])
            self.assertEqual(m['pie_origen']['iva_ejecucion'],'21')
            self.assertEqual(c.execute('SELECT count(*) FROM pie_rubros WHERE proyecto_id=?',(pid,)).fetchone()[0],4)
            self.assertEqual(c.execute('SELECT count(*) FROM metrados_detalle WHERE partida_id IN (SELECT id FROM partidas WHERE proyecto_id=?)',(pid,)).fetchone()[0],2)

    def test_confirmacion_y_rollback(self):
        with closing(db.get_db()) as c,c:
            n=c.execute('SELECT count(*) FROM proyectos').fetchone()[0]
            with self.assertRaisesRegex(ValueError,'Confirme'):
                imp.importar_proyecto_moderno(c,self.v,moneda='Euros')
            with self.assertRaisesRegex(ValueError,'alterada'):
                imp.importar_proyecto_moderno(c,replace(self.v,pem=D(9)),confirmar=True,moneda='Euros')
            with patch.object(db,'calcular_totales',return_value=([],{'cd':0,'total':0})):
                with self.assertRaisesRegex(ValueError,'importes'):
                    imp.importar_proyecto_moderno(c,self.v,confirmar=True,moneda='Euros')
            self.assertEqual(c.execute('SELECT count(*) FROM proyectos').fetchone()[0],n)
            self.assertIsNone(c.execute("SELECT name FROM sqlite_master WHERE name='proyectos_nativos_modernos'").fetchone())

    def test_pie_incompatible_y_no_sobrescritura(self):
        for pie in (PieNativo(None,D(6),D(21),D(21)),PieNativo(D(10),D(6),D(21),D(10))):
            with self.assertRaises(ValueError):calcular_pie_nativo(D(10),pie)
        with closing(db.get_db()) as c,c:
            r=imp.importar_proyecto_moderno(c,self.v,confirmar=True,moneda='Euros')
            with self.assertRaisesRegex(ValueError,'ya tiene'):
                configurar_pie_nativo(c,r['proyecto_id'],D(10),self.v.pie,confirmar=True)
            self.assertEqual(db.calcular_totales(r['proyecto_id'],conn=c)[1]['total'],14.04)

    def test_precision_no_se_modifica(self):
        with closing(db.get_db()) as c,patch.object(db,'_DECIMALES_METRADO',3):
            with self.assertRaisesRegex(ValueError,'precisión'):
                imp.importar_proyecto_moderno(c,self.v,confirmar=True,moneda='Euros')
            self.assertEqual(db.get_decimales_metrado(),3)

if __name__=='__main__':unittest.main()
