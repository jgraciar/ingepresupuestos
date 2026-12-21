# SPDX-License-Identifier: GPL-3.0-or-later
"""Pruebas de la proyección declarada con originales privados opcionales."""
from collections import Counter
from dataclasses import replace
from decimal import Decimal as D
from pathlib import Path
from tempfile import TemporaryDirectory
import hashlib
import os
import unittest
from unittest.mock import patch

from core import database as db
from core.proyecto_pzh_ampliado import (preparar_proyecto_pzh_ampliado,
    importar_proyecto_pzh_ampliado)
from core.proyecto_pzh_declarado import recuperar_fuentes_pzh_declarado


class Porcentajes(unittest.TestCase):
    def test_prefijo_d_y_encadenamiento(self):
        anterior = db.get_decimales_ppto()
        self.addCleanup(db.set_decimales_ppto, anterior)
        db.set_decimales_ppto(2)
        def fila(i, codigo, parcial, unidad='ud', cantidad=1):
            return dict(id=i, codigo_recurso=codigo, parcial=parcial,
                        unidad=unidad, cantidad=cantidad, tipo='MAT')
        items = [fila(1,'D01',12.34), fila(2,'M01',70),
                 fila(3,'D%01',0,'%prev3:D',5),
                 fila(4,'%CI',0,'%ci_prev3',10),
                 fila(5,'D%02',0,'%prev3:D',5)]
        self.assertEqual(db.porcentajes_encadenados(items,0),91.91)
        self.assertEqual([x['parcial'] for x in items],[12.34,70,.62,8.30,.65])
        self.assertEqual(db.mascara_prev3('%prev3:D'),'D')
        self.assertIsNone(db.mascara_prev3('%prev3:d'))


@unittest.skipUnless(os.environ.get('PZH_DECLARADO_ORIGINAL') and
    os.environ.get('BC3_DECLARADO_ORIGINAL'), 'Requiere los originales contrastados.')
class OriginalDeclarado(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.p = Path(os.environ['PZH_DECLARADO_ORIGINAL']).read_bytes()
        cls.b = Path(os.environ['BC3_DECLARADO_ORIGINAL']).read_bytes()

    def setUp(self):
        self.tmp=TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        old=db.DB_PATH
        self.addCleanup(setattr,db,'DB_PATH',old)
        self.addCleanup(db.set_decimales_ppto,db.get_decimales_ppto())
        self.addCleanup(db.set_decimales_metrado,db.get_decimales_metrado())
        for t in ('MO','EQ','MAT','SC'):
            self.addCleanup(db.set_decimales_cant_acu,db.get_decimales_cant_acu(t),t)
        db.DB_PATH=str(Path(self.tmp.name)/'prueba.db')
        db.set_decimales_ppto(2);db.set_decimales_metrado(2);db.set_decimales_cant_acu(4)
        db.init_db()
        self.conn=db.get_db()
        self.addCleanup(lambda:self.conn.close())
        self.v=preparar_proyecto_pzh_ampliado(self.p,self.b,politica_precios='declarados')

    def importar(self, **kw):
        opts=dict(confirmar=True,aceptar_precios_declarados=True,aceptar_parciales=True)
        opts.update(kw)
        return importar_proyecto_pzh_ampliado(self.conn,self.v,**opts)

    def test_creacion_exclusiva_bd(self):
        from scripts.importar_pzh_declarado import crear_bd, main
        from contextlib import redirect_stderr, redirect_stdout
        from io import StringIO
        destino=Path(self.tmp.name)/'salida.db'
        args=[os.environ['PZH_DECLARADO_ORIGINAL'],os.environ['BC3_DECLARADO_ORIGINAL'],
              '--salida',str(destino)]
        with redirect_stderr(StringIO()),self.assertRaises(SystemExit):
            main(args)
        self.assertFalse(destino.exists())
        with redirect_stdout(StringIO()):
            main(args+['--confirmar','--aceptar-parciales'])
        self.assertTrue(destino.exists())
        original=destino.read_bytes()
        with self.assertRaises(FileExistsError):crear_bd(self.v,destino)
        self.assertEqual(destino.read_bytes(),original)
        import sqlite3
        with sqlite3.connect(destino) as conn:
            self.assertEqual(recuperar_fuentes_pzh_declarado(conn,1)[:2],(self.p,self.b))

    def test_planillas_pzh_nativas_completas(self):
        import sqlite3
        from core.planilla_nativa_pzh import leer_planilla_pzh,guardar_ediciones_planilla_pzh
        from core.partidas_ops import guardar_planilla,fijar_metrado
        from core.reporte_mediciones_nativas import datos_planilla,tabla_html
        from core.traslado_mediciones_nativas import copiar_mediciones_nativas
        v=preparar_proyecto_pzh_ampliado(self.p,self.b,politica_precios='declarados',
                                        habilitar_acu_documentados=True,habilitar_planillas_pzh=True)
        self.assertEqual(v.pem,self.v.pem)
        self.assertEqual(v.filas,self.v.filas)
        self.assertEqual(v.mediciones,self.v.mediciones)
        self.assertEqual(len(v.planillas_pzh),22)
        self.assertEqual(sum(len(ls) for _,ls in v.planillas_pzh),407)
        self.assertEqual(v.mediciones_archivadas,())
        opts=dict(confirmar=True,aceptar_parciales=True,aceptar_precios_declarados=True,
                  aceptar_acu_documentados=True)
        with self.assertRaises(ValueError):
            importar_proyecto_pzh_ampliado(self.conn,v,**opts)
        self.assertEqual(self.conn.execute('SELECT COUNT(*) FROM proyectos').fetchone()[0],0)
        r=importar_proyecto_pzh_ampliado(self.conn,v,aceptar_planillas_pzh=True,**opts)
        self.assertEqual(r['mediciones_editables'],1255)
        self.assertEqual(r['mediciones_edicion_nativa'],407)
        pid=r['proyecto_id'];self.conn.commit();self.conn.close();self.conn=db.get_db()
        c=self.conn;p,b,m=recuperar_fuentes_pzh_declarado(c,pid)
        self.assertEqual((p,b),(self.p,self.b))
        self.assertEqual(len(m['planillas_pzh_nativas']),22)
        self.assertEqual(len(db.precisiones_metrado_nativas(c)),22)
        self.assertEqual(set(db.precisiones_metrado_nativas(c).values()),{2})
        filas,tot=db.calcular_totales(pid,conn=c)
        self.assertEqual(D(str(tot['cd'])),v.pem)
        self.assertEqual({row['partida']['id']:D(str(row['total'])).quantize(D('.01')) for row in filas},
             {row['id']:f.importe for row,f in zip(m['partidas'],v.filas)})
        # Guardar las 22 planillas sin cambios, conservando todos los IDs.
        n=marcas=ausencias=sin_unidades=vacias=espacios=0
        elegido=None
        for partida in m['planillas_pzh_nativas']:
            i=int(partida);g=leer_planilla_pzh(c,i)
            edits=[{'identificador':f['identificador'],'dimensiones':f['dimensiones'],
                    'comentario':bytes.fromhex(f['comentario_hex']).decode('cp1252')}
                   for f in g['actual']['filas']]
            h=guardar_ediciones_planilla_pzh(c,i,edits,version=0)
            self.assertEqual(g['actual'],h['actual'])
            self.assertEqual(g['ids'],h['ids'])
            self.assertEqual(g['origen'],h['origen'])
            self.assertEqual(h['version'],1)
            n+=len(edits)
            for o,a in zip(g['origen']['filas'],g['actual']['filas']):
                marcas+=o['indicador']==2
                ausencias+=o['indicador']==2 and o['subtotal_origen'] is None
                if a['dimensiones'][0] is None and any(x is not None for x in a['dimensiones'][1:]):
                    sin_unidades+=1;self.assertEqual(D(a['parcial']),0)
                if not o['comentario_hex'] and not any(x is not None for x in o['dimensiones']):
                    vacias+=1
                txt=bytes.fromhex(o['comentario_hex']).decode('cp1252')
                espacios+=txt!=txt.strip()
                if elegido is None and a['indicador']==2 and a['dimensiones'][0] is not None and D(a['dimensiones'][0])>0:
                    elegido=(i,g,a)
            informe=datos_planilla(c,i)
            self.assertEqual(D(informe['total']),D(g['actual']['total']))
            self.assertEqual(len(informe['filas']),len(edits))
            if any(f['indicador']==2 for f in g['actual']['filas']):
                self.assertIn('Subtotal de bloque (informativo)',tabla_html(informe))
        self.assertEqual((n,marcas,ausencias,sin_unidades,vacias,espacios),(407,47,2,1,3,1))
        self.assertEqual(D(str(db.calcular_totales(pid,conn=c)[1]['cd'])),v.pem)
        from core.bc3_presupuesto import _modelo_presupuesto,ErrorExportacionBC3
        with self.assertRaisesRegex(ErrorExportacionBC3,'planillas PZH con subtotales'):
            _modelo_presupuesto(c,pid,permitir_mediciones_equivalentes=True)
        self.assertIsNotNone(elegido)
        i,g,f=elegido
        # Verificar representación XLSX nativa en memoria (sin Qt).
        from core.reporte_mediciones_nativas import hoja_nativa
        try:
            from openpyxl import Workbook,load_workbook
        except ImportError:
            pass # La representación HTML ya se ha comprobado arriba.
        else:
            from io import BytesIO
            w=Workbook()
            inf=datos_planilla(c,i)
            pr=c.execute('SELECT * FROM partidas WHERE id=?',(i,)).fetchone()
            hoja_nativa(w,{'nombre':'Prueba'},[(pr,inf)])
            buf=BytesIO();w.save(buf);buf.seek(0)
            ws=load_workbook(buf)['Metrados nativos']
            self.assertTrue(any(isinstance(cell.value,str) and 'Subtotal de bloque (informativo)' in cell.value
                                for row in ws for cell in row))
            self.assertTrue(any(cell.value=='Unidades' for row in ws for cell in row))
        # Un subtotal marcado se recalcula, pero no se suma dos veces.
        dims=list(f['dimensiones']);dims[0]=str(D(dims[0])+1)
        with self.assertRaises(ValueError):
            guardar_ediciones_planilla_pzh(c,i,[{'identificador':f['identificador'],'dimensiones':dims}],version=0)
        h=guardar_ediciones_planilla_pzh(c,i,[{'identificador':f['identificador'],'dimensiones':dims}],version=1)
        actual=next(x for x in h['actual']['filas'] if x['identificador']==f['identificador'])
        diferencia=D(actual['parcial'])-D(f['parcial'])
        self.assertGreater(diferencia,0)
        self.assertEqual(D(actual['subtotal'])-D(f['subtotal']),diferencia)
        self.assertEqual(D(h['actual']['total'])-D(g['actual']['total']),diferencia)
        self.assertEqual(h['ids'],g['ids'])
        self.assertEqual(h['origen'],g['origen'])
        # Bloquear guardado ordinario sin perder filas o cambiar metrado.
        with self.assertRaises(sqlite3.IntegrityError):guardar_planilla(c,i,[])
        with self.assertRaises(sqlite3.IntegrityError):fijar_metrado(c,i,0)
        with self.assertRaises(sqlite3.IntegrityError):
            c.execute("UPDATE metrados_detalle SET descripcion='X' WHERE partida_id=?",(i,))
        self.assertEqual(leer_planilla_pzh(c,i)['actual'],h['actual'])
        # Fallo provocado a mitad de una edición: transacción y estado íntegros.
        with patch.object(db,'guardar_filas_metrado',side_effect=RuntimeError('prueba')):
            with self.assertRaises(RuntimeError):
                guardar_ediciones_planilla_pzh(c,i,[{'identificador':f['identificador'],'comentario':'R'}],version=2)
        self.assertEqual(leer_planilla_pzh(c,i)['actual'],h['actual'])
        self.assertEqual(leer_planilla_pzh(c,i)['version'],2)
        with self.assertRaisesRegex(ValueError,'Traslado selectivo PZH'):
            copiar_mediciones_nativas(c,c,pid,{})
        self.assertEqual(c.execute('PRAGMA integrity_check').fetchone()[0],'ok')
        self.assertEqual(recuperar_fuentes_pzh_declarado(c,pid)[:2],(self.p,self.b))
        # La precisión del metrado nativo no cambia al modificar la preferencia global.
        db.set_decimales_metrado(0)
        self.assertEqual(db.precisiones_metrado_nativas(c)[i],2)
        self.assertEqual(leer_planilla_pzh(c,i)['actual'],h['actual'])
        db.set_decimales_metrado(2)
        c.commit();c.close();self.conn=db.get_db()
        self.assertEqual(leer_planilla_pzh(self.conn,i)['actual'],h['actual'])

    def test_ampliacion_documental_importacion_y_edicion(self):
        v=preparar_proyecto_pzh_ampliado(self.p,self.b,politica_precios='declarados',
                                        habilitar_acu_documentados=True)
        self.assertEqual(v.pem,self.v.pem)
        self.assertEqual(v.filas,self.v.filas)
        self.assertEqual(v.mediciones,self.v.mediciones)
        self.assertEqual(len(v.acus),346)
        self.assertEqual(Counter(m for _,m in v.acus_archivados),
            {'recurso_no_representable':2,'precio_padre_distinto_de_suma':1})
        causas=Counter(m for _,ls in v.acus for x in ls for m in x.proyeccion)
        self.assertEqual(causas,{'tipo0_hoja_material_convencion_bc3':114,
            'cantidad_porcentual_ausente_base_cero':64,
            'precio_nativo_ausente_bc3_cero':16,
            'cantidad_nativa_ausente_bc3_cero':4,'unidad_porcentual_ordinaria_bc3':1})
        with self.assertRaises(ValueError):
            importar_proyecto_pzh_ampliado(self.conn,v,confirmar=True,
                aceptar_parciales=True,aceptar_precios_declarados=True)
        self.assertEqual(self.conn.execute('SELECT COUNT(*) FROM proyectos').fetchone()[0],0)
        r=importar_proyecto_pzh_ampliado(self.conn,v,confirmar=True,
                aceptar_parciales=True,aceptar_precios_declarados=True,aceptar_acu_documentados=True)
        self.assertEqual(r['acu_relaciones_proyectadas'],186)
        pid=r['proyecto_id'];self.conn.commit();self.conn.close();self.conn=db.get_db()
        c=self.conn;p,b,m=recuperar_fuentes_pzh_declarado(c,pid)
        self.assertEqual((p,b),(self.p,self.b))
        self.assertTrue(m['habilitar_acu_documentados'])
        filas,tot=db.calcular_totales(pid,conn=c)
        self.assertEqual(D(str(tot['cd'])),v.pem)
        self.assertEqual({row['partida']['id']:D(str(row['total'])).quantize(D('.01')) for row in filas},
             {row['id']:f.importe for row,f in zip(m['partidas'],v.filas)})
        self.assertEqual(c.execute("SELECT COUNT(*) FROM recursos WHERE descripcion LIKE '%[BC3 tipo 0 sin clasificar]'").fetchone()[0],62)
        # Comprobar todas las filas, incluido el caso de unidad % ordinaria.
        origen={}
        for k,ls in v.acus:
            origen[k.hex()]={x.relacion:x for x in ls}
        esperado=0
        elegido=None
        for row in m['partidas']:
            i=row['id'];ls=m['acus_editables'].get(str(i),[])
            items,_=db.get_acu_items(c,i)
            por_id={x['id']:x for x in items}
            for linea in ls:
                x=origen[row['codigo']][linea['relacion']]
                real=por_id[linea['id']]
                self.assertEqual(D(str(real['parcial'])),x.parcial)
                self.assertEqual(real['unidad'],x.unidad)
                self.assertEqual(real['tipo'],x.tipo)
                self.assertEqual(linea.get('proyeccion',[]),list(x.proyeccion))
                esperado+=bool(x.proyeccion)
                if (x.cantidad==0 and 'cantidad_nativa_ausente_bc3_cero' in x.proyeccion
                    and not x.unidad.startswith('%') and x.codigo.startswith(b'D')):
                    for y in items:
                        if y['id']>real['id'] and y['unidad']=='%prev3:D':
                            elegido=(i,real,y);break
        self.assertEqual(esperado,186)
        self.assertIsNotNone(elegido)
        i,rec,pct=elegido
        c.execute('UPDATE acu_items SET cantidad=1 WHERE id=?',(rec['id'],))
        db._recalcular_pu(c,i)
        nuevos,_=db.get_acu_items(c,i)
        actual=next(x for x in nuevos if x['id']==pct['id'])
        base=sum(x['parcial'] for x in nuevos if x['id']<pct['id'] and x['codigo_recurso'].startswith('D'))
        self.assertGreater(actual['parcial'],pct['parcial'])
        self.assertEqual(actual['parcial'],db._rn(db._rn(base/100,3)*actual['cantidad'],2))
        self.assertEqual(recuperar_fuentes_pzh_declarado(c,pid)[:2],(self.p,self.b))
        self.assertEqual(c.execute('PRAGMA integrity_check').fetchone()[0],'ok')

    def test_naturaleza_no_conciliada_y_cli_documental(self):
        v=preparar_proyecto_pzh_ampliado(self.p,self.b,politica_precios='declarados',
                                        habilitar_acu_documentados=True)
        k,x=next((k,x) for k,ls in v.acus for x in ls
             if 'tipo0_hoja_material_convencion_bc3' in x.proyeccion)
        # Alterar exclusivamente el tipo de la referencia para que deje de
        # acreditar la convención documental de la hoja sin clasificar.
        ls=self.b.splitlines(keepends=True)
        for i,l in enumerate(ls):
            p=l.split(b'|')
            if p[0]==b'~C' and p[1]==x.codigo:
                self.assertEqual(p[6],b'0');p[6]=b'3';ls[i]=b'|'.join(p);break
        else:self.fail('No se encontró el concepto de contraste.')
        v_mal=preparar_proyecto_pzh_ampliado(self.p,b''.join(ls),politica_precios='declarados',
                                            habilitar_acu_documentados=True)
        self.assertIn(k,dict(v_mal.acus_archivados))
        from scripts.importar_pzh_declarado import main
        from contextlib import redirect_stderr, redirect_stdout
        from io import StringIO
        destino=Path(self.tmp.name)/'documental.db'
        args=[os.environ['PZH_DECLARADO_ORIGINAL'],os.environ['BC3_DECLARADO_ORIGINAL'],
            '--salida',str(destino),'--confirmar','--aceptar-parciales','--acu-documentados']
        with redirect_stderr(StringIO()),self.assertRaises(SystemExit):
            main(args)
        self.assertFalse(destino.exists())
        with redirect_stdout(StringIO()):
            main(args+['--aceptar-acu-documentados'])
        import sqlite3
        with sqlite3.connect(destino) as conn:
            self.assertTrue(recuperar_fuentes_pzh_declarado(conn,1)[2]['habilitar_acu_documentados'])

    def test_cli_planillas_pzh(self):
        from scripts.importar_pzh_declarado import main as importar
        from scripts.editar_planilla_pzh import main as editar
        from contextlib import redirect_stderr, redirect_stdout
        from io import StringIO
        import sqlite3,json
        destino=Path(self.tmp.name)/'planillas.db'
        args=[os.environ['PZH_DECLARADO_ORIGINAL'],os.environ['BC3_DECLARADO_ORIGINAL'],
            '--salida',str(destino),'--confirmar','--aceptar-parciales','--planillas-pzh']
        with redirect_stderr(StringIO()),self.assertRaises(SystemExit):importar(args)
        self.assertFalse(destino.exists())
        with redirect_stdout(StringIO()):importar(args+['--aceptar-planillas-pzh'])
        with sqlite3.connect(destino) as c:
            i=c.execute('SELECT partida_id FROM planillas_nativas_pzh ORDER BY partida_id LIMIT 1').fetchone()[0]
        out=StringIO()
        with redirect_stdout(out):editar([str(destino),str(i)])
        g=json.loads(out.getvalue());f=g['actual']['filas'][0]
        edits=Path(self.tmp.name)/'ediciones.json'
        edits.write_text(json.dumps([{'identificador':f['identificador'],'comentario':' Prueba '}]))
        args=[str(destino),str(i),'--ediciones',str(edits),'--version','0']
        with redirect_stderr(StringIO()), self.assertRaises(SystemExit):editar(args)
        out=StringIO()
        with redirect_stdout(out):editar(args+['--confirmar'])
        h=json.loads(out.getvalue())
        self.assertEqual(h['version'],1)
        self.assertEqual(bytes.fromhex(h['actual']['filas'][0]['comentario_hex']),b' Prueba ')
        self.assertEqual(h['actual']['total'],g['actual']['total'])
        self.assertEqual(h['ids'],g['ids'])
        self.assertEqual(h['origen'],g['origen'])

    def test_confirmaciones_y_rollback(self):
        with self.assertRaises(ValueError):
            preparar_proyecto_pzh_ampliado(self.p,self.b)
        with self.assertRaises(ValueError):
            preparar_proyecto_pzh_ampliado(self.p,self.b,politica_precios='declarados',
                                           habilitar_redondeo_final=True)
        for k in ('confirmar','aceptar_precios_declarados','aceptar_parciales'):
            with self.assertRaises(ValueError):self.importar(**{k:False})
        with self.assertRaises(ValueError):
            importar_proyecto_pzh_ampliado(self.conn,replace(self.v,pem=D(1)),
                confirmar=True,aceptar_parciales=True,aceptar_precios_declarados=True)
        db.set_decimales_ppto(3)
        with self.assertRaises(ValueError):self.importar()
        db.set_decimales_ppto(2)
        with patch.object(db,'guardar_filas_metrado',side_effect=RuntimeError('prueba')):
            with self.assertRaises(RuntimeError):self.importar()
        for tabla in ('proyectos','recursos','partidas','acu_items','metrados_detalle'):
            self.assertEqual(self.conn.execute(f'SELECT COUNT(*) FROM {tabla}').fetchone()[0],0)

    def test_presupuesto_integridad_edicion_y_recuperacion(self):
        v=self.v
        self.assertEqual(v.pem,D('842818.85'))
        self.assertEqual(len(v.filas),384)
        self.assertEqual(len(v.acus),233)
        self.assertEqual(len(v.acus_archivados),116)
        self.assertEqual(sum(len(ls) for _,ls in v.mediciones),848)
        self.assertEqual(len(v.mediciones_archivadas),407)
        self.assertEqual(Counter(x.unidad for _,ls in v.acus for x in ls
                         if x.unidad.startswith('%')),
                         {'%prev3':185,'%ci_prev3':147,'%prev3:D':58})
        result=self.importar()
        pid=result['proyecto_id']
        self.conn.commit();self.conn.close();self.conn=db.get_db()
        c=self.conn
        p,b,m=recuperar_fuentes_pzh_declarado(c,pid)
        self.assertEqual((p,b),(self.p,self.b))
        self.assertEqual(m['sha256_bc3_contraste'],hashlib.sha256(b).hexdigest())
        self.assertEqual(len(m['relaciones_pzh']),1975)
        self.assertEqual(len(m['mediciones_pzh']),1255)
        self.assertEqual(len(m['fases_pzh']),504)
        self.assertFalse(m['certificaciones_activas_importadas'])
        self.assertFalse(m['pie_nativo_importado'])
        filas,tot=db.calcular_totales(pid,conn=c)
        self.assertEqual(D(str(tot['cd'])),v.pem)
        self.assertEqual({row['partida']['id']:D(str(row['total'])).quantize(D('.01')) for row in filas},
             {row['id']:f.importe for row,f in zip(m['partidas'],v.filas)})
        # Guardar de nuevo cada planilla activa, sin editar ninguna dimensión.
        from core.partidas_ops import guardar_planilla
        n=0
        for partida in m['mediciones_editables']:
            i=int(partida)
            antes=[dict(row) for row in c.execute(
                'SELECT descripcion,n_estructuras,n_elementos,area,largo,ancho,alto,parcial FROM metrados_detalle WHERE partida_id=? ORDER BY orden',(i,))]
            cantidad=c.execute('SELECT metrado FROM partidas WHERE id=?',(i,)).fetchone()[0]
            self.assertEqual(guardar_planilla(c,i,antes),cantidad)
            despues=[dict(row) for row in c.execute(
                'SELECT descripcion,n_estructuras,n_elementos,area,largo,ancho,alto,parcial FROM metrados_detalle WHERE partida_id=? ORDER BY orden',(i,))]
            self.assertEqual(despues,antes);n+=len(despues)
        self.assertEqual(n,848)
        self.assertEqual(D(str(db.calcular_totales(pid,conn=c)[1]['cd'])),v.pem)
        # Una edición real de un recurso D anterior debe cambiar su porcentaje.
        elegido=None
        for partida in m['acus_editables']:
            items,_=db.get_acu_items(c,int(partida))
            for pct in items:
                if pct['unidad']!='%prev3:D':continue
                candidatos=[x for x in items if x['id']<pct['id']
                      and x['codigo_recurso'].startswith('D') and not x['unidad'].startswith('%')
                      and x['cantidad']>0 and pct['cantidad']>0]
                if candidatos:
                    elegido=(int(partida),pct,candidatos[0]);break
            if elegido:break
        self.assertIsNotNone(elegido)
        i,pct,rec=elegido
        c.execute('UPDATE acu_items SET precio=precio+100 WHERE id=?',(rec['id'],))
        pu=db._recalcular_pu(c,i)
        nuevos,_=db.get_acu_items(c,i)
        actual=next(x for x in nuevos if x['id']==pct['id'])
        base=sum(x['parcial'] for x in nuevos if x['id']<pct['id'] and x['codigo_recurso'].startswith('D'))
        self.assertEqual(actual['parcial'],db._rn(db._rn(base/100,3)*actual['cantidad'],2))
        self.assertNotEqual(actual['parcial'],pct['parcial'])
        self.assertEqual(pu,db._rn(sum(x['parcial'] for x in nuevos),2))
        self.assertEqual(recuperar_fuentes_pzh_declarado(c,pid)[:2],(self.p,self.b))
        self.assertEqual(c.execute('PRAGMA integrity_check').fetchone()[0],'ok')
        c.execute("UPDATE proyectos_nativos_contrastes SET bc3=x'00' WHERE proyecto_id=?",(pid,))
        with self.assertRaises(ValueError):recuperar_fuentes_pzh_declarado(c,pid)
