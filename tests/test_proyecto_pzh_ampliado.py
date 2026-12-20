# SPDX-License-Identifier: GPL-3.0-or-later
"""Pruebas específicas del PZH ampliado; las muestras no se redistribuyen.

PZH_ORIGINALES=/ruta/a/artefactos python -m unittest discover -s tests -p test_proyecto_pzh_ampliado.py
"""
from dataclasses import replace
from decimal import Decimal as D
import hashlib
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from core import database as db
from core.proyecto_pzh_ampliado import (preparar_proyecto_pzh_ampliado,
    importar_proyecto_pzh_ampliado, _linea_medicion_simple)
from core.mediciones_pzh import MedicionPZH, MedicionPZHAuditada


class MedicionSimple(unittest.TestCase):
    def linea(self, *, comentario=b'Comentario', dims=(None,None,None,None),
              estado=None, marca=0):
        m=MedicionPZH(b'CAP',b'P',0,comentario,*dims,estado=estado)
        return _linea_medicion_simple(MedicionPZHAuditada(m,marca))

    def test_comentario_sin_dimensiones(self):
        l,motivo=self.linea()
        self.assertIsNone(motivo)
        self.assertEqual(l,(0,'Comentario',(None,None,None,None),D(0)))
        self.assertEqual(self.linea(comentario=b'')[1],'linea_vacia')

    def test_precision_visible(self):
        l,motivo=self.linea(dims=(D(4),D('.123'),D('.03'),D(7850)))
        self.assertIsNone(motivo)
        self.assertEqual(l[3],D('115.87'))
        self.assertEqual(l[2][1],D('.123'))
        self.assertEqual(self.linea(dims=(D('.12345678901'),None,None,None))[1],
                         'precision_dimensional')

    def test_marca_y_cero_dimensional(self):
        self.assertEqual(self.linea(marca=1)[1],'marca_o_referencia')
        l,motivo=self.linea(dims=(D(0),None,None,None))
        self.assertIsNone(motivo);self.assertEqual(l[2][0],D(0))
        self.assertEqual(l[3],D(0))


class Rechazos(unittest.TestCase):
    def test_fuente_invalida(self):
        with self.assertRaises(ValueError):
            preparar_proyecto_pzh_ampliado(b'PZH',b'BC3')


@unittest.skipUnless(os.environ.get('PZH_ORIGINALES'),'Requiere originales de los artefactos.')
class Originales(unittest.TestCase):
    def setUp(self):
        self.directorio=TemporaryDirectory()
        self.addCleanup(self.directorio.cleanup)
        self.ruta=Path(os.environ['PZH_ORIGINALES'])
        self.prefs=(db.get_decimales_ppto(),db.get_decimales_metrado(),
                    {t:db.get_decimales_cant_acu(t) for t in ('MO','EQ','MAT','SC')})
        self.old_path=db.DB_PATH
        self.addCleanup(self.restaurar)
        db.DB_PATH=str(Path(self.directorio.name)/'prueba.db')
        db.set_decimales_ppto(2);db.set_decimales_metrado(2);db.set_decimales_cant_acu(4)
        db.init_db()

    def restaurar(self):
        db.DB_PATH=self.old_path
        db.set_decimales_ppto(self.prefs[0]);db.set_decimales_metrado(self.prefs[1])
        for t,n in self.prefs[2].items():db.set_decimales_cant_acu(n,t)

    def cargar(self,nombre):
        p=next(self.ruta.rglob(nombre+'.pzh')); b=next(self.ruta.rglob(nombre+'.bc3'))
        return preparar_proyecto_pzh_ampliado(p.read_bytes(),b.read_bytes())

    def verificar(self,v,pem,capitulos,partidas,acus,mediciones,relaciones,pie=None):
        self.assertEqual(v.pem,D(pem))
        self.assertEqual(len(v.acus),acus)
        self.assertEqual(sum(len(ls) for _,ls in v.mediciones),mediciones)
        with db.get_db() as conn:
            r=importar_proyecto_pzh_ampliado(conn,v,confirmar=True,
                aceptar_parciales=True,pie_documental=pie)
        conn.close()
        with db.get_db() as conn:
            pid=r['proyecto_id'];filas,tot=db.calcular_totales(pid,conn=conn)
            self.assertEqual(D(str(tot['cd'])).quantize(D('.01')),D(pem))
            self.assertEqual(r['capitulos'],capitulos); self.assertEqual(r['partidas'],partidas)
            self.assertEqual(r['mediciones_editables'],mediciones)
            if pie:self.assertEqual(D(str(tot['total'])).quantize(D('.01')),pie[-1])
            else:self.assertEqual(D(str(tot['total'])).quantize(D('.01')),D(pem))
            a=conn.execute('SELECT original,sha256,mapa_json FROM proyectos_nativos_modernos WHERE proyecto_id=?',(pid,)).fetchone()
            b=conn.execute('SELECT bc3,sha256 FROM proyectos_nativos_contrastes WHERE proyecto_id=?',(pid,)).fetchone()
            self.assertEqual(a[0],v.original);self.assertEqual(a[1],hashlib.sha256(v.original).hexdigest())
            self.assertEqual(b[0],v.bc3);self.assertEqual(b[1],hashlib.sha256(v.bc3).hexdigest())
            m=json.loads(a[2]);self.assertEqual(len(m['relaciones_pzh']),relaciones)
            self.assertFalse(m['certificaciones_activas_importadas'])
            self.assertEqual(len(m['mediciones_pzh']),mediciones+len(v.mediciones_archivadas))
            self.assertEqual(m['pie_nativo_importado'],pie is not None)
        conn.close()

    def test_urroz_pie_pdf(self):
        v=self.cargar('TravesiaUrroz')
        self.verificar(v,'327447.00',9,70,45,100,467,
            tuple(map(D,('29470.23','19646.82','79078.45','455642.50'))))

    def test_les_preses_original_no_xlsx(self):
        v=self.cargar('3165_amid_modificats_03')
        self.assertEqual(len(v.mediciones_archivadas),26)
        self.assertEqual(len(v.mediciones),178)
        self.assertEqual(sum(m=='suma_no_equivalente' for _,m in v.mediciones_archivadas),25)
        self.assertEqual(sum(m=='marca_o_referencia' for _,m in v.mediciones_archivadas),1)
        self.assertEqual(len(v.acus_archivados),92)
        self.verificar(v,'380181.82',39,220,8,523,742)

    def test_reguardar_planillas_les_preses(self):
        from core.partidas_ops import guardar_planilla
        v=self.cargar('3165_amid_modificats_03')
        with db.get_db() as conn:
            r=importar_proyecto_pzh_ampliado(conn,v,confirmar=True,aceptar_parciales=True)
            pid=r['proyecto_id'];rows=conn.execute(
                'SELECT mapa_json FROM proyectos_nativos_modernos WHERE proyecto_id=?',(pid,)).fetchone()
            mapa=json.loads(rows[0]); n=0
            for k,ls in mapa['mediciones_editables'].items():
                partida=int(k)
                antes=[dict(row) for row in conn.execute(
                    'SELECT descripcion,n_estructuras,n_elementos,area,largo,ancho,alto,parcial FROM metrados_detalle WHERE partida_id=? ORDER BY orden',(partida,))]
                cantidad=conn.execute('SELECT metrado FROM partidas WHERE id=?',(partida,)).fetchone()[0]
                conn.execute('SAVEPOINT prueba_edicion')
                try:
                    self.assertEqual(guardar_planilla(conn,partida,antes),cantidad)
                    despues=[dict(row) for row in conn.execute(
                        'SELECT descripcion,n_estructuras,n_elementos,area,largo,ancho,alto,parcial FROM metrados_detalle WHERE partida_id=? ORDER BY orden',(partida,))]
                    self.assertEqual(antes,despues);n+=len(despues)
                finally:
                    conn.execute('ROLLBACK TO prueba_edicion')
                    conn.execute('RELEASE prueba_edicion')
            self.assertEqual(n,523)
            self.assertEqual(D(str(db.calcular_totales(pid,conn=conn)[1]['cd'])).quantize(D('.01')),v.pem)
        conn.close()

    def test_confirmaciones_y_rollback(self):
        v=self.cargar('TravesiaUrroz')
        conn=db.get_db()
        for vv,kw in ((v,{}),(v,{'confirmar':True}),
                     (replace(v,pem=D(1)),{'confirmar':True,'aceptar_parciales':True}),
                     (v,{'confirmar':True,'aceptar_parciales':True,'pie_documental':(D(0),)*4})):
            with self.assertRaises(ValueError):importar_proyecto_pzh_ampliado(conn,vv,**kw)
        db.set_decimales_metrado(3)
        with self.assertRaises(ValueError):
            importar_proyecto_pzh_ampliado(conn,v,confirmar=True,aceptar_parciales=True)
        db.set_decimales_metrado(2)
        with patch.object(db,'_recalcular_pu',return_value=-999):
            with self.assertRaises(ValueError):
                importar_proyecto_pzh_ampliado(conn,v,confirmar=True,aceptar_parciales=True)
        self.assertEqual(conn.execute('SELECT COUNT(*) FROM proyectos').fetchone()[0],0)
        self.assertEqual(conn.execute('SELECT COUNT(*) FROM partidas').fetchone()[0],0)
        self.assertEqual(conn.execute('SELECT COUNT(*) FROM acu_items').fetchone()[0],0)
        conn.close()

    def test_medicion_bc3_alterada_archiva_grupo(self):
        v=self.cargar('TravesiaUrroz')
        # Modificar el detalle sin tocar cantidades, precios o grupos D.
        line=next(l for l in v.bc3.splitlines() if l.startswith(b'~M|') and b'01.01' in l)
        f=line.split(b'|')
        dims=f[4].split(b'\\')
        self.assertGreaterEqual(len(dims),6)
        dims[1]=b'COMENTARIO_DISTINTO'
        f[4]=b'\\'.join(dims)
        nuevo=preparar_proyecto_pzh_ampliado(v.original,v.bc3.replace(line,b'|'.join(f),1))
        self.assertEqual(nuevo.pem,v.pem)
        self.assertLess(sum(len(ls) for _,ls in nuevo.mediciones),100)
        self.assertTrue(any(m=='medicion_bc3_no_equivalente' for _,m in nuevo.mediciones_archivadas))

    def test_contraste_identidad_alterado(self):
        v=self.cargar('TravesiaUrroz')
        # Cambiar una unidad manteniendo el código y todos los precios.
        line=next(l for l in v.bc3.splitlines() if l.startswith(b'~C|01.01|'))
        fields=line.split(b'|');fields[2]=b'UNIDAD_NO_EQUIVALENTE'
        with self.assertRaises(ValueError):
            preparar_proyecto_pzh_ampliado(v.original,v.bc3.replace(line,b'|'.join(fields),1))


if __name__=='__main__':unittest.main()
