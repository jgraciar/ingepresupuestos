# SPDX-License-Identifier: GPL-3.0-or-later
import struct
import unittest
from decimal import Decimal as D
from types import SimpleNamespace as N
from core.acumulado_ejecucion_f10 import conciliar_acumulado_f10
from core.proyeccion_revision_9_2 import proyectar_jerarquia
from core.proyecto_bc3_conciliado import preparar_proyecto_bc3_conciliado,importar_proyecto_bc3_conciliado
from core.textos_pzh import leer_textos_pzh,contrastar_textos_pzh


class AcumuladoHistoricoTest(unittest.TestCase):
    def prueba(self):
        def c(k,cl,p,a):return N(codigo=k,clase=cl,precio_0=D(p),precio_1=D(a) if a is not None else None)
        def r(p,h,i,v):return N(padre=p,hijo=h,posicion=i,referencia_completa=True,
                                 valores_5=tuple((a,D(b)) for a,b in v),campos_adicionales=())
        cs=[c(b'R',None,40,12),c(b'C',4,40,12),c(b'A',5,4,99)]
        rs=[r(b'R',b'C',1,[(0,1)]),r(b'C',b'A',2,[(0,10),(1,3)])]
        j=proyectar_jerarquia(cs,rs,raiz=b'R',familia=10,revision=0,ampliar_f10=True)
        return cs,j

    def test_acumulado_separado_del_precio_indice_uno(self):
        cs,j=self.prueba();a=conciliar_acumulado_f10(j,cs)
        self.assertEqual(a.calculado,D(12));self.assertEqual(a.partidas[0].precio_indice_1,D(99))
        self.assertEqual(a.partidas[0].precio_presupuestado,D(4));self.assertFalse(a.saldo_activado)

    def test_rechazar_incoherencia(self):
        for i in (0,1):
            cs,j=self.prueba();cs[i].precio_1=D(13)
            with self.assertRaises(ValueError):conciliar_acumulado_f10(j,cs)


class TextosPZHTest(unittest.TestCase):
    def muestra(self):
        rtf=b'{\\rtf1 Texto}'
        s=570;l=17+len(rtf);e=s+l
        b=bytearray(e+17);struct.pack_into('<4I',b,210,1,s,e,0)
        struct.pack_into('<IIBII',b,s,l,0,2,len(rtf),len(rtf))
        b[s+17:e]=rtf;b[e:e+13]=b'A'.ljust(13,b' ');struct.pack_into('<I',b,e+13,s)
        return bytes(b)

    def test_textos_indice_y_contraste(self):
        b=self.muestra();t=leer_textos_pzh(b)
        self.assertEqual(t[0].codigo_nativo,b'A')
        ts,traza=contrastar_textos_pzh(b,b'~T|A|Texto|',{b'A'})
        self.assertEqual(ts[0].texto,'Texto');self.assertEqual(traza[0]['identificador'],0)
        with self.assertRaises(ValueError):contrastar_textos_pzh(b,b'~T|A|Distinto|',{b'A'})
        for off in (570,574,578,len(b)-1):
            x=bytearray(b);x[off]^=1
            with self.assertRaises(ValueError):leer_textos_pzh(bytes(x))


class IntercambioConciliadoTest(unittest.TestCase):
    def muestra(self):
        return (b'~V|Origen|FIEBDC-3/2007|\r\n'
            b'~C|R##||Raiz|20||0|\r\n'
            b'~C|C#||Capitulo|20||0|\r\n'
            b'~C|Z#||Capitulo cero|0||0|\r\n'
            b'~C|A|ud|Partida|10||0|\r\n'
            b'~C|B|ud|Partida cero|0||0|\r\n'
            b'~C|M|ud|Material|5||3|\r\n'
            b'~D|R##|C#\\1\\1\\Z#\\1\\0\\|\r\n'
            b'~D|C#|A\\1\\2\\|\r\n'
            b'~D|Z#|B\\1\\1\\|\r\n'
            b'~D|A|M\\1\\1\\|\r\n'
            b'~T|A|Texto|\r\n')

    def test_preservar_precio_y_archivar_descompuesto(self):
        from core import database as db
        from pathlib import Path
        from tempfile import TemporaryDirectory
        from contextlib import closing
        from unittest.mock import patch
        b=self.muestra();v=preparar_proyecto_bc3_conciliado(b,raiz=b'R')
        self.assertEqual((v.pem,v.capitulos,v.partidas),(D(20),2,2))
        self.assertEqual(v.acu_editables,());self.assertEqual(v.acu_archivados[0][0],b'A')
        with TemporaryDirectory() as tmp,patch.object(db,'DB_PATH',Path(tmp)/'test.sqlite'),patch.object(db,'_DECIMALES_PPTO',2),patch.object(db,'_DECIMALES_METRADO',2),patch.dict(db._DECIMALES_CANT_ACU,{t:3 for t in ('MO','EQ','MAT','SC')}):
            db.init_db();db.set_decimales_ppto(2);db.set_decimales_metrado(2);db.set_decimales_cant_acu(3)
            with closing(db.get_db()) as c,c:
                r=importar_proyecto_bc3_conciliado(c,v,moneda='Euros',confirmar=True,aceptar_acu_parciales=True)
                self.assertEqual(db.calcular_totales(r['proyecto_id'],conn=c)[1]['cd'],20)
                from core.proyecto_moderno_simple import recuperar_fuente_moderno
                orig,m=recuperar_fuente_moderno(c,r['proyecto_id'])
                self.assertEqual(orig,b);self.assertEqual(m['conciliacion_acus_archivados'][0]['diferencia_provisional'],'5.00')

    def test_capitulo_cero_no_oculta_importes(self):
        b=self.muestra().replace(b'Partida cero|0',b'Partida cero|2')
        with self.assertRaises(ValueError):preparar_proyecto_bc3_conciliado(b,raiz=b'R')


class InterfazHistoricaTest(unittest.TestCase):
    def test_revision_y_confirmacion_bc3(self):
        try:
            from PySide6.QtWidgets import QApplication
            from PySide6.QtTest import QTest
            from PySide6.QtCore import QCoreApplication,QEvent
        except ImportError:
            self.skipTest('Dependencia gráfica no instalada.')
        from pathlib import Path
        from tempfile import TemporaryDirectory
        from unittest.mock import patch
        from contextlib import closing
        from time import monotonic
        from core import database as db
        from views.importar_historico_dialog import DialogoImportarHistorico
        # Mantener QApplication viva mientras pytest limpia referencias Qt.
        global _app_historica
        _app_historica=QApplication.instance() or QApplication([])
        app=_app_historica
        def esperar(d):
            limite=monotonic()+15
            while d._trabajo is not None and monotonic()<limite:
                QTest.qWait(25)
            self.assertIsNone(d._trabajo)
        with TemporaryDirectory() as tmp,patch.object(db,'DB_PATH',Path(tmp)/'ui.sqlite'),patch.object(db,'al_guardar',None),patch.object(db,'_DECIMALES_PPTO',2),patch.object(db,'_DECIMALES_METRADO',2),patch.dict(db._DECIMALES_CANT_ACU,{t:3 for t in ('MO','EQ','MAT','SC')}):
            db.init_db();db.set_decimales_ppto(2);db.set_decimales_metrado(2);db.set_decimales_cant_acu(3)
            archivo=Path(tmp)/'obra.bc3';archivo.write_bytes(IntercambioConciliadoTest().muestra())
            d=DialogoImportarHistorico()
            try:
                d.modo.setCurrentIndex(d.modo.findData('BC3'));d.ruta.setText(str(archivo))
                self.assertTrue(d.revisar.isEnabled());self.assertFalse(d.importar.isEnabled())
                d.revisar.click();esperar(d)
                self.assertIsNotNone(d.vista,d.estado.text());self.assertEqual(d.vista.pem,D(20))
                self.assertFalse(d.importar.isEnabled())
                d.riesgo.setChecked(True);self.assertTrue(d.importar.isEnabled())
                d.importar.click();esperar(d)
                self.assertIsNotNone(d.resultado,d.estado.text())
                with closing(db.get_db()) as c:
                    self.assertEqual(db.calcular_totales(d.resultado['proyecto_id'],conn=c)[1]['cd'],20)
            finally:
                if d._trabajo is not None:d._trabajo.wait()
                d.close()
                d.deleteLater()
                QCoreApplication.sendPostedEvents(None,QEvent.Type.DeferredDelete)
                app.processEvents()


if __name__=='__main__':unittest.main()
