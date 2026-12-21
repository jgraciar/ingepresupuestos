# SPDX-License-Identifier: GPL-3.0-or-later
"""Contraste documental BC3 y reversión integral de una importación inválida."""
from contextlib import closing
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from core import database as db
from core.bc3_importer import Bc3Error, guardar_presupuesto_bc3, import_bc3_presupuesto
from core.bc3_precios_declarados import leer_fuente_declarada

# A: PU declarado 10,125 -> 10,13, frente a ACU de 8.
# B: PU declarado y ACU de 5,00. C: ningún insumo ordinario efectivo;
# porcentaje nominal no genera importe sobre base cero.
DATOS = (
    "~V||FIEBDC-3/2002|Exportador de ensayo||ANSI|\r\n"
    "~K|\\2\\2\\3\\2\\2\\2\\2\\EUR\\|0|\r\n"
    "~C|R##||Obra|46.26||0|\r\n"
    "~D|R##|CAP\\1\\1\\CAP2\\1\\1\\|\r\n"
    "~C|CAP#||Capítulo|35.26||0|\r\n"
    "~D|CAP#|A\\1\\2\\B\\1\\3\\|\r\n"
    "~C|CAP2#||Capítulo 2|11||0|\r\n"
    "~D|CAP2#|C\\1\\1\\|\r\n"
    "~C|A|ud|Partida A|10.125||0|\r\n"
    "~D|A|M1\\1\\1\\|\r\n"
    "~C|M1|ud|Material A|8||3|\r\n"
    "~C|B|ud|Partida B|5||0|\r\n"
    "~D|B|M2\\1\\1\\|\r\n"
    "~C|M2|ud|Material B|5||3|\r\n"
    "~C|C|ud|Partida C|11||0|\r\n"
    "~D|C|M3\\1\\0\\%P\\1\\0.01\\|\r\n"
    "~C|M3|ud|Material C|3||3|\r\n"
    "~C|%P|%|Porcentaje|1||0|\r\n"
)


class PreciosDeclaradosBC3(unittest.TestCase):
    def setUp(self):
        self.tmp=TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.ruta=Path(self.tmp.name)/'original.bc3'
        self.ruta.write_bytes(DATOS.encode('cp1252'))
        self.addCleanup(setattr,db,'DB_PATH',db.DB_PATH)
        self.addCleanup(setattr,db,'al_guardar',db.al_guardar)
        self.addCleanup(db.set_decimales_ppto,db.get_decimales_ppto())
        self.addCleanup(db.set_decimales_metrado,db.get_decimales_metrado())
        for tipo in ('MO','EQ','MAT','SC'):
            self.addCleanup(db.set_decimales_cant_acu,db.get_decimales_cant_acu(tipo),tipo)
        db.DB_PATH=Path(self.tmp.name)/'obra.sqlite'
        db.al_guardar=None
        db.init_db()
        db.set_decimales_ppto(2);db.set_decimales_metrado(2)
        db.set_decimales_cant_acu(4)

    def cargar(self):
        return guardar_presupuesto_bc3(str(self.ruta),politica_precios='declarados')

    def test_politica_explicita_y_archivo_sin_insumos(self):
        info,part,acus,rec,_=import_bc3_presupuesto(str(self.ruta),politica_precios='declarados')
        self.assertEqual(len(info['bc3_conciliacion_declarada']['archivados']),2)
        self.assertEqual(len(acus),1)
        self.assertEqual({i['descripcion'] for i in rec},{'Material B'})
        pid,_,info=self.cargar()
        with closing(db.get_db()) as c:
            filas,tot=db.calcular_totales(pid,conn=c)
            self.assertAlmostEqual(tot['cd'],46.26)
            self.assertEqual(leer_fuente_declarada(c,pid),self.ruta.read_bytes())
            precios={p['partida']['descripcion']:p['partida']['precio_unitario'] for p in filas}
            self.assertEqual(precios['Partida A'],10.13)
            self.assertEqual(precios['Partida C'],11)
            arch=c.execute('SELECT partida_id,detalle_json FROM bc3_analisis_archivados '
                           'WHERE proyecto_id=?',(pid,)).fetchall()
            self.assertEqual(len(arch),2)
            detalle={json.loads(r['detalle_json'])['codigo']:json.loads(r['detalle_json']) for r in arch}
            self.assertEqual(detalle['A']['precio_original'],'10.125')
            self.assertEqual(detalle['A']['precio_calculado'],'8.0')
            self.assertTrue(detalle['A']['descomposicion'])
            self.assertEqual(detalle['C']['precio_calculado'],'0.0')
            for r in arch:
                self.assertEqual(c.execute('SELECT count(*) FROM acu_items WHERE partida_id=?',
                                           (r['partida_id'],)).fetchone()[0],0)
            # Un ACU conciliado sigue activo y puede recalcularse.
            pb=next(p['partida']['id'] for p in filas if p['partida']['descripcion']=='Partida B')
            c.execute('UPDATE acu_items SET precio=6 WHERE partida_id=?',(pb,))
            self.assertEqual(db._recalcular_pu(c,pb),6)
            self.assertAlmostEqual(db.calcular_totales(pid,conn=c)[1]['cd'],49.26)
            self.assertEqual(leer_fuente_declarada(c,pid),self.ruta.read_bytes())

    def test_modo_historico_no_cambia(self):
        pid,_,info=guardar_presupuesto_bc3(str(self.ruta))
        with closing(db.get_db()) as c:
            self.assertAlmostEqual(db.calcular_totales(pid,conn=c)[1]['cd'],31)
            self.assertNotIn('bc3_conciliacion_declarada',info)
            self.assertIsNone(c.execute("SELECT 1 FROM sqlite_master WHERE name='bc3_analisis_archivados'").fetchone())

    def assert_rechaza(self,datos,mensaje):
        self.ruta.write_bytes(datos.encode('cp1252'))
        with self.assertRaisesRegex(Bc3Error,mensaje):
            self.cargar()
        with closing(db.get_db()) as c:
            self.assertEqual(c.execute('SELECT count(*) FROM proyectos').fetchone()[0],0)

    def test_raiz_no_conciliada(self):
        self.assert_rechaza(DATOS.replace('|46.26||','|46.27||'),'raíz')

    def test_capitulos_compensados_no_conciliados(self):
        # La suma de los dos capítulos declarados continúa siendo 46,26.
        self.assert_rechaza(DATOS.replace('|35.26||','|35.25||').replace('|11||','|11.01||',1),'capítulo')

    def test_precio_ausente(self):
        self.assert_rechaza(DATOS.replace('|10.125||','|||'),'precio declarado')

    def test_factor_invalido(self):
        self.assert_rechaza(DATOS.replace('CAP\\1\\1\\','CAP\\ilegal\\1\\'),'factores o rendimientos')

    def test_precision_incompatible_sin_cambiar_preferencias(self):
        db.set_decimales_metrado(3)
        with self.assertRaisesRegex(Bc3Error,'decimales de medición'):
            self.cargar()
        self.assertEqual(db.get_decimales_metrado(),3)

    def test_reversion_si_falla_validacion_persistida(self):
        tablas=('proyectos','partidas','recursos','acu_items','biblioteca_cu','biblioteca_acu_items')
        def contar(c):
            return [c.execute(f'SELECT count(*) FROM {t}').fetchone()[0] for t in tablas]
        with closing(db.get_db()) as c:
            antes=contar(c)
        def alterar(c,pid,info,acus):
            c.execute('UPDATE partidas SET precio_unitario=99 WHERE proyecto_id=? AND es_titulo=0',(pid,))
        with patch('core.bc3_importer._guardar_auxiliares_bc3',side_effect=alterar):
            with self.assertRaisesRegex(Bc3Error,'persistido'):
                self.cargar()
        with closing(db.get_db()) as c:
            self.assertEqual(contar(c),antes)
            self.assertIsNone(c.execute("SELECT 1 FROM sqlite_master WHERE name='bc3_analisis_archivados'").fetchone())

    def test_reversion_si_falla_archivo_de_procedencia(self):
        with patch('core.bc3_precios_declarados.leer_fuente_declarada',return_value=b'otra'):
            with self.assertRaisesRegex(Bc3Error,'Fuente BC3 persistida'):
                self.cargar()
        with closing(db.get_db()) as c:
            self.assertEqual(c.execute('SELECT count(*) FROM proyectos').fetchone()[0],0)
            self.assertEqual(c.execute('SELECT count(*) FROM partidas').fetchone()[0],0)
            for tabla in ('bc3_fuentes_precios_declarados','bc3_analisis_archivados'):
                self.assertIsNone(c.execute("SELECT 1 FROM sqlite_master WHERE name=?",(tabla,)).fetchone())

    def test_rechaza_fuente_alterada(self):
        pid,_,_=self.cargar()
        with closing(db.get_db()) as c:
            c.execute('UPDATE bc3_fuentes_precios_declarados SET fuente=? WHERE proyecto_id=?',
                      (b'alterada',pid))
            with self.assertRaisesRegex(Bc3Error,'alterada'):
                leer_fuente_declarada(c,pid)

    def test_partidas_renumeradas(self):
        titulo='~C|R##||Obra|100||0|\r\n~C|P|ud|Partida|1||0|\r\n'
        cuerpo='~D|R##|'+('P\\1\\1\\'*100)+'|\r\n'
        self.ruta.write_bytes((DATOS.split('~C|R##')[0]+titulo+cuerpo).encode('cp1252'))
        pid,_,_=self.cargar()
        with closing(db.get_db()) as c:
            filas,tot=db.calcular_totales(pid,conn=c)
            self.assertEqual(len(filas),100)
            self.assertEqual(tot['cd'],100)
            self.assertTrue(all('P' in p['partida']['especificaciones'] for p in filas))

if __name__=='__main__':
    unittest.main()
