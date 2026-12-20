# SPDX-License-Identifier: GPL-3.0-or-later
"""Pruebas específicas del PZH ampliado; las muestras no se redistribuyen.

PZH_ORIGINALES=/ruta/a/artefactos python -m unittest discover -s tests -p test_proyecto_pzh_ampliado.py
"""
from dataclasses import replace
from decimal import Decimal as D, ROUND_HALF_UP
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


class PoliticaMetrado(unittest.TestCase):
    def test_modos_independientes(self):
        from core.partidas_ops import guardar_planilla, fijar_metrado
        anterior=db.DB_PATH;dec=db.get_decimales_metrado()
        try:
            with TemporaryDirectory() as tmp:
                db.DB_PATH=str(Path(tmp)/'prueba.db')
                db.set_decimales_metrado(2);db.init_db();conn=db.get_db()
                proyecto=conn.execute("INSERT INTO proyectos(nombre) VALUES('prueba')").lastrowid
                a=conn.execute("INSERT INTO partidas(proyecto_id,item,descripcion) VALUES(?,?,?)",(proyecto,'1','A')).lastrowid
                b=conn.execute("INSERT INTO partidas(proyecto_id,item,descripcion,metrado_redondeo) VALUES(?,?,?,'final')",(proyecto,'2','B')).lastrowid
                filas=[{'n_elementos':.004},{'n_elementos':.004}]
                self.assertEqual(guardar_planilla(conn,a,filas),0)
                self.assertEqual(guardar_planilla(conn,b,filas),.01)
                self.assertEqual([x[0] for x in conn.execute('SELECT parcial FROM metrados_detalle WHERE partida_id=? ORDER BY orden',(b,))],[.004,.004])
                fijar_metrado(conn,b,2)
                self.assertEqual(conn.execute('SELECT metrado_redondeo FROM partidas WHERE id=?',(b,)).fetchone()[0],'fila')
                conn.close()
        finally:
            db.DB_PATH=anterior;db.set_decimales_metrado(dec)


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
        self.assertEqual(len(v.mediciones_archivadas),25)
        self.assertEqual(len(v.mediciones),179)
        self.assertEqual(sum(m=='suma_no_equivalente' for _,m in v.mediciones_archivadas),25)
        self.assertEqual(v.marcas_medicion_incluidas,(526,))
        self.assertEqual(len(v.acus_archivados),92)
        self.verificar(v,'380181.82',39,220,8,524,742)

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
            self.assertEqual(n,524)
            self.assertEqual(D(str(db.calcular_totales(pid,conn=conn)[1]['cd'])).quantize(D('.01')),v.pem)
        conn.close()

    def test_redondeo_final_experimental(self):
        from core.partidas_ops import guardar_planilla, modo_redondeo_metrado
        p=next(self.ruta.rglob('3165_amid_modificats_03.pzh'))
        b=next(self.ruta.rglob('3165_amid_modificats_03.bc3'))
        v=preparar_proyecto_pzh_ampliado(p.read_bytes(),b.read_bytes(),
                                       habilitar_redondeo_final=True)
        self.assertEqual(len(v.redondeo_final),3)
        self.assertEqual(len(v.mediciones),182)
        self.assertEqual(sum(len(ls) for _,ls in v.mediciones),549)
        self.assertEqual(v.mediciones_archivadas,())
        self.assertEqual(v.marcas_medicion_incluidas,(526,))
        conn=db.get_db()
        with self.assertRaises(ValueError):
            importar_proyecto_pzh_ampliado(conn,v,confirmar=True,aceptar_parciales=True)
        r=importar_proyecto_pzh_ampliado(conn,v,confirmar=True,aceptar_parciales=True,
                                       aceptar_redondeo_final=True)
        pid=r['proyecto_id'];conn.commit();conn.close();conn=db.get_db()
        self.assertEqual(D(str(db.calcular_totales(pid,conn=conn)[1]['cd'])).quantize(D('.01')),v.pem)
        mapa=json.loads(conn.execute('SELECT mapa_json FROM proyectos_nativos_modernos WHERE proyecto_id=?',(pid,)).fetchone()[0])
        self.assertEqual(mapa['marcas_medicion_incluidas'],[526])
        self.assertEqual(len(mapa['mediciones_redondeo_final']),3)
        self.assertEqual(next(x for x in mapa['mediciones_pzh'] if x['medicion']['identificador']==526)['marca'],1)
        finales=conn.execute("SELECT id,metrado FROM partidas WHERE proyecto_id=? AND metrado_redondeo='final'",(pid,)).fetchall()
        self.assertEqual(sorted(D(str(f[1])) for f in finales),[D('17.98'),D('96.67'),D('209.96')])
        self.assertEqual(conn.execute("SELECT COUNT(*) FROM partidas WHERE proyecto_id=? AND metrado_redondeo='fila'",(pid,)).fetchone()[0],256)
        for partida,cantidad in finales:
            self.assertEqual(modo_redondeo_metrado(conn,partida),'final')
            antes=[dict(row) for row in conn.execute(
                'SELECT descripcion,n_estructuras,n_elementos,area,largo,ancho,alto,parcial FROM metrados_detalle WHERE partida_id=? ORDER BY orden',(partida,))]
            conn.execute('SAVEPOINT prueba_final')
            try:
                self.assertEqual(guardar_planilla(conn,partida,antes),cantidad)
                despues=[dict(row) for row in conn.execute(
                    'SELECT descripcion,n_estructuras,n_elementos,area,largo,ancho,alto,parcial FROM metrados_detalle WHERE partida_id=? ORDER BY orden',(partida,))]
                self.assertEqual(antes,despues)
                # Duplicar una dimensión de una línea numérica: su
                # contribución bruta se duplica, no el parcial redondeado.
                editadas=[dict(f) for f in antes]
                linea=next(f for f in editadas if f['parcial']>0)
                campo=next(k for k in ('n_estructuras','n_elementos','area','largo','ancho','alto') if linea[k] is not None)
                linea[campo]*=2
                esperado=(sum(D(str(f['parcial'])) for f in antes)+D(str(linea['parcial']))).quantize(D('.01'),rounding=ROUND_HALF_UP)
                self.assertEqual(D(str(guardar_planilla(conn,partida,editadas))),esperado)
            finally:
                conn.execute('ROLLBACK TO prueba_final');conn.execute('RELEASE prueba_final')
        self.assertEqual(D(str(db.calcular_totales(pid,conn=conn)[1]['cd'])).quantize(D('.01')),v.pem)
        conn.close()

    def test_marca_1_contraste_en_tres_obras(self):
        from collections import defaultdict
        from core.mediciones_pzh import auditar_mediciones_pzh
        from core.relaciones_pzh import auditar_relaciones_pzh
        nombres=('3165_amid_modificats_03','706 VIVIENDA 1','S y ScubiertAbajita (sin precios)')
        grupos=distinguibles=0
        for nombre in nombres:
            p=next(self.ruta.rglob(nombre+'.pzh'));datos=p.read_bytes()
            rs={(a.relacion.padre,a.relacion.hijo):a.relacion for a in auditar_relaciones_pzh(datos)}
            por_parte=defaultdict(list)
            for a in auditar_mediciones_pzh(datos):
                m=a.medicion;por_parte[m.padre,m.hijo].append(a)
            for k,ls in por_parte.items():
                if not any(a.marca==1 for a in ls):continue
                q=rs[k].cantidad_presupuesto
                def sumar(xs):
                    return sum((a.medicion.parcial or D(0)).quantize(D('.01'),rounding=ROUND_HALF_UP) for a in xs)
                self.assertEqual(sumar(ls),q)
                grupos+=1
                distinguibles+=sumar([a for a in ls if a.marca==0])!=q
        self.assertEqual((grupos,distinguibles),(14,10))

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
