# SPDX-License-Identifier: GPL-3.0-or-later
"""Pruebas reales de ida y vuelta PZH / BC3 histórico, sin redistribuir muestras."""
from decimal import Decimal as D
from pathlib import Path
from tempfile import TemporaryDirectory
import hashlib
import os
import unittest

from core import database as db
from core.bc3_exporter import ErrorExportacionBC3
from core.bc3_revision_pzh import (generar_revision_pzh_bc3,exportar_revision_pzh_bc3,
    aplicar_revision_pzh_bc3,_validar_medicion)
from core.proyecto_pzh_ampliado import preparar_proyecto_pzh_ampliado,importar_proyecto_pzh_ampliado
from core.proyecto_pzh_declarado import recuperar_fuentes_pzh_declarado
from core.planilla_nativa_pzh import leer_planilla_pzh,guardar_ediciones_planilla_pzh
from core.contraste_detalle_medicion_pzh import _mediciones_bc3
from core.contraste_precios_pzh import _conceptos_bc3
from core.contraste_factor_pzh import _descomposiciones


class Validacion(unittest.TestCase):
    def test_subtotal_y_ausencia(self):
        filas=((b'1',b' Bloque ',(D(2),D(3),None,None)),
               (b'',b'',(None,D(4),D(6),None)),
               (b'1',b'',(None,None,None,None)))
        self.assertEqual(_validar_medicion(D(6),filas),(D(6),filas))
        with self.assertRaises(ErrorExportacionBC3):_validar_medicion(D(30),filas)
        with self.assertRaises(ErrorExportacionBC3):
            _validar_medicion(D('0.12'),((b'',b'',(D('.123'),None,None,None)),))
        with self.assertRaises(ErrorExportacionBC3):
            _validar_medicion(D(1),((b'',b'con|separador',(D(1),None,None,None)),))


@unittest.skipUnless(os.environ.get('PZH_DECLARADO_ORIGINAL') and
    os.environ.get('BC3_DECLARADO_ORIGINAL'),'Requiere originales contrastados.')
class RevisionReal(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.p=Path(os.environ['PZH_DECLARADO_ORIGINAL']).read_bytes()
        cls.b=Path(os.environ['BC3_DECLARADO_ORIGINAL']).read_bytes()

    def setUp(self):
        self.tmp=TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
        old=db.DB_PATH;self.addCleanup(setattr,db,'DB_PATH',old)
        self.addCleanup(db.set_decimales_ppto,db.get_decimales_ppto())
        self.addCleanup(db.set_decimales_metrado,db.get_decimales_metrado())
        for t in ('MO','EQ','MAT','SC'):
            self.addCleanup(db.set_decimales_cant_acu,db.get_decimales_cant_acu(t),t)
        db.DB_PATH=str(Path(self.tmp.name)/'p.db')
        db.set_decimales_ppto(2);db.set_decimales_metrado(2);db.set_decimales_cant_acu(4)
        db.init_db();self.conn=db.get_db();self.addCleanup(lambda:self.conn.close())
        self.v=preparar_proyecto_pzh_ampliado(self.p,self.b,politica_precios='declarados',
                           habilitar_acu_documentados=True,habilitar_planillas_pzh=True)

    def nuevo(self):
        return importar_proyecto_pzh_ampliado(self.conn,self.v,confirmar=True,
            aceptar_parciales=True,aceptar_precios_declarados=True,aceptar_acu_documentados=True,
            aceptar_planillas_pzh=True)['proyecto_id']

    def test_revision_exacta_edicion_y_reimportacion(self):
        c=self.conn;pid=self.nuevo()
        fuente_hash=hashlib.sha256(self.b).hexdigest()
        self.assertEqual(generar_revision_pzh_bc3(c,pid),self.b)
        _,_,m=recuperar_fuentes_pzh_declarado(c,pid)
        i=min(map(int,m['planillas_pzh_nativas']))
        g=leer_planilla_pzh(c,i)
        f=next(x for x in g['actual']['filas'] if x['indicador']==2 and x['dimensiones'][0] is not None)
        dims=list(f['dimensiones']);dims[0]=str(D(dims[0])+1)
        h=guardar_ediciones_planilla_pzh(c,i,[{'identificador':f['identificador'],'dimensiones':dims}],version=0)
        j=next(int(k) for k in m['mediciones_editables'])
        c.execute('UPDATE metrados_detalle SET descripcion=? WHERE id=(SELECT id FROM metrados_detalle WHERE partida_id=? ORDER BY orden,id LIMIT 1)',
                  ('Revision ordinaria',j))
        editado=generar_revision_pzh_bc3(c,pid)
        self.assertNotEqual(editado,self.b)
        self.assertEqual(D(str(db.calcular_totales(pid,conn=c)[1]['cd'])),D('842854.83'))
        med=_mediciones_bc3(editado)
        self.assertEqual(len(med),350)
        self.assertEqual(sum(len(ls) for _,ls in med.values()),1255)
        self.assertEqual(sum(mark==b'1' for _,ls in med.values() for mark,_,_ in ls),47)
        self.assertEqual(_conceptos_bc3(editado)[self.v.raiz][2],D('842854.83'))
        d1,d2=_descomposiciones(self.b),_descomposiciones(editado)
        for k in d1:
            if k not in {f.codigo for f in self.v.filas if f.titulo}|{self.v.raiz}:
                self.assertEqual(d1[k],d2[k])
        # Leer también por el importador BC3 general. El modo declarado
        # preserva el PEM, aunque no activa todas las marcas especiales.
        from core.bc3_importer import leer_bc3,import_bc3_presupuesto
        ruta=Path(self.tmp.name)/'revision.bc3'
        c.commit()
        from core.bc3_presupuesto import exportar_presupuesto_bc3
        self.assertEqual(exportar_presupuesto_bc3(pid,ruta,revision_mediciones_pzh=True),ruta)
        self.assertEqual(ruta.read_bytes(),editado)
        a=leer_bc3(str(ruta))
        info,partidas,acus,rec,met=import_bc3_presupuesto(str(ruta),a,politica_precios='declarados')
        self.assertEqual(info['bc3_conciliacion_declarada']['pem_centimos'],84285483)
        self.assertEqual(len(partidas),384)
        # Importación autónoma de la revisión: no necesita abrir el PZH ni
        # enlazar sus datos nativos. Marcas, ausencias y valores sobreviven.
        from core.bc3_importer import guardar_presupuesto_bc3
        from core.planilla_historica_bc3 import leer_planilla_historica
        pid3,_,info3=guardar_presupuesto_bc3(str(ruta),politica_precios='declarados',
                                              mediciones_historicas=True)
        self.assertEqual(info3['bc3_conciliacion_declarada']['pem_centimos'],84285483)
        regs=c.execute('SELECT partida_id,actual_json FROM planillas_historicas_bc3 WHERE proyecto_id=? ORDER BY partida_id',(pid3,)).fetchall()
        import json
        self.assertEqual(len(regs),350)
        self.assertEqual(sum(len(json.loads(x['actual_json'])['filas']) for x in regs),1255)
        self.assertEqual(sum(f['indicador']==2 for x in regs for f in json.loads(x['actual_json'])['filas']),47)
        self.assertEqual(D(leer_planilla_historica(c,regs[0]['partida_id'])['actual']['total']),D(36))
        # Reimportar al PZH completo: conserva incluso los IDs nativos.
        pid2=self.nuevo()
        _,_,m2=recuperar_fuentes_pzh_declarado(c,pid2)
        i2=min(map(int,m2['planillas_pzh_nativas']))
        antes=leer_planilla_pzh(c,i2)
        with self.assertRaises(ErrorExportacionBC3):
            aplicar_revision_pzh_bc3(c,pid2,editado,sha256_actual=fuente_hash)
        with self.assertRaises(ErrorExportacionBC3):
            aplicar_revision_pzh_bc3(c,pid2,editado,sha256_actual='0'*64,confirmar=True)
        alterado=editado.replace(b'~V|SOFT S.A.',b'~V|ORIGEN AJENO',1)
        with self.assertRaises(ErrorExportacionBC3):
            aplicar_revision_pzh_bc3(c,pid2,alterado,sha256_actual=fuente_hash,confirmar=True)
        self.assertEqual(generar_revision_pzh_bc3(c,pid2),self.b)
        r=aplicar_revision_pzh_bc3(c,pid2,editado,sha256_actual=fuente_hash,confirmar=True)
        self.assertEqual((r['planillas_modificadas'],r['filas_modificadas']),(2,2))
        despues=leer_planilla_pzh(c,i2)
        # La representación textual del decimal cambia de 6.0 a 6.00
        # en el BC3 histórico, pero no su valor, ausencia ni marca.
        def semantica(a):
            return {'total':D(a['total']),'filas':[
                {**f,'dimensiones':[None if x is None else D(x) for x in f['dimensiones']]}
                for f in a['filas']]}
        self.assertEqual(semantica(despues['actual']),semantica(h['actual']))
        self.assertEqual(despues['ids'],antes['ids'])
        self.assertEqual(despues['origen'],antes['origen'])
        self.assertEqual(generar_revision_pzh_bc3(c,pid2),editado)
        self.assertEqual(D(str(db.calcular_totales(pid2,conn=c)[1]['cd'])),D('842854.83'))
        self.assertEqual(recuperar_fuentes_pzh_declarado(c,pid2)[:2],(self.p,self.b))
        c.commit();c.close();self.conn=db.get_db()
        self.assertEqual(generar_revision_pzh_bc3(self.conn,pid2),editado)
        self.assertEqual(self.conn.execute('PRAGMA integrity_check').fetchone()[0],'ok')

    def test_rechazar_ediciones_no_representables_y_no_sobrescribir(self):
        c=self.conn;pid=self.nuevo()
        salida=Path(self.tmp.name)/'original.bc3'
        with self.assertRaises(ErrorExportacionBC3):
            exportar_revision_pzh_bc3(c,pid,salida)
        self.assertFalse(salida.exists())
        exportar_revision_pzh_bc3(c,pid,salida,confirmar=True)
        self.assertEqual(salida.read_bytes(),self.b)
        with self.assertRaises(ErrorExportacionBC3):
            exportar_revision_pzh_bc3(c,pid,salida,confirmar=True)
        self.assertEqual(salida.read_bytes(),self.b)
        aid=c.execute('SELECT a.id FROM acu_items a JOIN partidas p ON p.id=a.partida_id WHERE p.proyecto_id=? ORDER BY a.id LIMIT 1',(pid,)).fetchone()[0]
        c.execute('SAVEPOINT alteracion')
        try:
            c.execute('UPDATE acu_items SET cantidad=cantidad+1 WHERE id=?',(aid,))
            with self.assertRaises(ErrorExportacionBC3):generar_revision_pzh_bc3(c,pid)
        finally:
            c.execute('ROLLBACK TO alteracion');c.execute('RELEASE alteracion')
        i=c.execute('SELECT n.partida_id FROM planillas_nativas_pzh n JOIN partidas p ON p.id=n.partida_id WHERE p.proyecto_id=? ORDER BY n.partida_id LIMIT 1',(pid,)).fetchone()[0]
        g=leer_planilla_pzh(c,i);f=g['actual']['filas'][0]
        guardar_ediciones_planilla_pzh(c,i,[{'identificador':f['identificador'],'comentario':'a|b'}],version=0)
        with self.assertRaises(ErrorExportacionBC3):generar_revision_pzh_bc3(c,pid)
        self.assertEqual(salida.read_bytes(),self.b)
