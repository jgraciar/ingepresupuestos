# SPDX-License-Identifier: GPL-3.0-or-later
"""Contraste documental, archivo inmutable y transporte de evidencias IC."""
import sqlite3
from pathlib import Path
from io import BytesIO
from decimal import Decimal as D
import unittest
from reportlab.pdfgen import canvas
from core import database as db
from core.conciliacion_economica_ic import (leer_pdf_decompte,archivar_decompte,
    consultar_economia_ic,verificar_evidencias_economicas)
from core.certificacion_nativa_v6 import VarianteNoContrastada
from core.exporter import exportar_proyecto_db, exportar_valorizacion
from core.ingepresupuestos_db_importer import importar_proyecto_db_directo
import test_valorizaciones_nativas_ic as fixtures


def pdf_sintetico(*,importe='1,01',fecha='28 Février 2026',liquido='0,74',codigo='P1'):
    b=BytesIO();c=canvas.Canvas(b,pagesize=(842,595))
    c.setFont('Helvetica',10)
    c.drawString(20,560,'Liste de décomptes chiffrés Nº 2')
    c.drawString(410,560,'MOIS DE FÉVRIER 2026')
    c.drawString(20,530,"Coef. écart prix de l'offre: 1")
    c.drawString(20,500,'1 '+codigo+' description') # hoja de una partida con ítem 1
    # El lector comprobado usa ítems jerárquicos con tres componentes.
    # Se escribe la forma completa, no la fila de cabecera.
    c.drawString(20,470,'1.1.1 '+codigo+' m unité')
    for x,y in ((300,'1,000'),(400,'1,01'),(510,importe)):c.drawString(x,445,y)
    c.showPage();c.setFont('Helvetica',10)
    c.drawString(20,560,'Résumé Liste de décomptes chiffrés Nº 2')
    c.drawString(410,560,'MOIS DE FÉVRIER 2026')
    datos=[
        ('Total des coûts directs imputables au chantier','1,01'),
        ('16% Frais généraux','0,16'),('6% Bénéfice industriel','0,06'),
        ('Somme ....','1,23'),("Pourcentage d'écart du prix de l'offre (1)",'1,23'),
        ('Total ....','1,23'),('TVA 21 %','0,26'),
        ('Retenue de garantie 5 % s/ Total des coûts directs imputables au','0,05'),
        ("Total liquide à l'origine",'1,44'),('Total liquide dans décompte précédent','0,70'),
        ('Total liquide mois actuel',liquido)]
    for i,(k,v) in enumerate(datos):
        c.drawString(20,530-i*24,k);c.drawRightString(700,530-i*24,v)
    c.drawString(20,180,'Le montant des ouvrages exécutés pendant la période: EUROS')
    c.drawString(20,150,', le '+fecha);c.save();return b.getvalue()


class TestConciliacionEconomicaIC(unittest.TestCase):
    def setUp(self):
        self.f=fixtures.TestValorizacionesNativasIC()
        self.f.setUp();self.addCleanup(self.f.doCleanups)
        self.c,self.pid,self.owner=self.f.c,self.f.pid,self.f.owner
        # Identidad original jerárquica de la plantilla PDF.
        self.c.execute("UPDATE partidas SET item='01.01.01' WHERE id=?",(self.f.part,))
        self.c.execute("UPDATE nativa_ic_partidas_origen SET item_original='01.01.01' WHERE partida_id=?",(self.f.part,))
        self.ids=self.f.incorporar();self.c.commit()
        self.pdf=pdf_sintetico()

    def archivar(self,pdf=None,val_id=None,owner=None):
        return archivar_decompte(self.c,self.pid,val_id or self.ids[1],
            pdf if pdf is not None else self.pdf,nombre='contraste.pdf',
            propietario_id=self.owner if owner is None else owner)

    def test_parser_y_contraste_liquido_no_es_pago(self):
        p=leer_pdf_decompte(self.pdf)
        self.assertEqual(p['liquido_periodo'],D('.74'))
        r=self.archivar()
        self.assertEqual(r['partidas_conciliadas'],1)
        self.assertEqual(r['directo'],D('1.01'))
        self.assertEqual(r['liquido_origen'],D('1.44'))
        self.assertEqual(r['anterior_hipotetico'],D('.72'))
        self.assertEqual(r['diferencia_anterior_hipotetico'],D('-.02'))
        self.assertFalse(r['pago_acreditado']);self.assertFalse(r['aprobacion_acreditada'])
        obs=consultar_economia_ic(self.c,self.pid,self.ids[1])
        self.assertEqual(obs['importe_periodo'],D('.50'))
        self.assertEqual(obs['impuesto_original_pct'],D('21'))
        self.assertEqual(len(obs['evidencias']),1)

    def test_pdf_incorrecto_permisos_y_rectificacion(self):
        for datos in (dict(importe='1,02'),dict(fecha='27 Février 2026'),
                      dict(liquido='0,72'),dict(codigo='OTRO')):
            with self.assertRaises(VarianteNoContrastada):self.archivar(pdf_sintetico(**datos))
        with self.assertRaises(VarianteNoContrastada):self.archivar(owner=999)
        with self.assertRaises(VarianteNoContrastada):self.archivar(val_id=self.ids[0])
        self.assertEqual(self.c.execute('SELECT COUNT(*) FROM nativa_ic_evidencias_economicas').fetchone()[0],0)
        self.archivar();self.archivar()
        self.assertEqual(self.c.execute('SELECT COUNT(*) FROM nativa_ic_evidencias_economicas').fetchone()[0],1)
        with self.assertRaises(sqlite3.IntegrityError):
            self.c.execute('UPDATE nativa_ic_evidencias_economicas SET pdf=X\'01\'')
        self.c.rollback()
        with self.assertRaises(sqlite3.IntegrityError):
            self.c.execute('DELETE FROM nativa_ic_evidencias_economicas')
        self.c.rollback()

    def test_portabilidad_y_manipulacion(self):
        r=self.archivar();self.c.commit()
        td=Path(self.f.f.f.temporal.name)
        paquete=td/'obra.db';exportar_proyecto_db(self.pid,str(paquete))
        db.DB_PATH=td/'destino.sqlite';db.init_db();dst=db.get_db();self.addCleanup(dst.close)
        owner=dst.execute("INSERT INTO usuarios(nombre,email,password_hash) VALUES ('Destino','d@prueba.invalid','sin-autenticacion')").lastrowid
        dst.commit()
        nuevo=importar_proyecto_db_directo(str(paquete),self.pid,propietario_id=owner)
        z=verificar_evidencias_economicas(dst,nuevo)
        self.assertEqual(list(z.values())[0][0],r)
        self.assertEqual(dst.execute('SELECT pdf FROM nativa_ic_evidencias_economicas').fetchone()[0],self.pdf)
        with sqlite3.connect(paquete) as c:
            c.execute("UPDATE nativa_ic_evidencias_economicas SET huella_pdf=?",('0'*64,))
        with self.assertRaises(VarianteNoContrastada):
            importar_proyecto_db_directo(str(paquete),self.pid,propietario_id=owner)
        self.assertEqual(dst.execute('SELECT COUNT(*) FROM proyectos').fetchone()[0],1)
        with sqlite3.connect(paquete) as c:
            c.execute('DELETE FROM nativa_ic_evidencias_economicas')
        with self.assertRaisesRegex(VarianteNoContrastada,'Manifiesto de evidencias'):
            importar_proyecto_db_directo(str(paquete),self.pid,propietario_id=owner)
        self.assertEqual(dst.execute('SELECT COUNT(*) FROM proyectos').fetchone()[0],1)

    def test_informes_con_evidencia(self):
        r=self.archivar();self.c.commit()
        from openpyxl import load_workbook
        from core import pdf_reports,valorizacion as v
        wb=load_workbook(exportar_valorizacion(self.ids[1]),data_only=True)
        try:
            w=wb['Contraste económico IC'];valores={a.value:b.value for a,b in w.iter_rows(max_col=2)}
            self.assertEqual(valores['Impuesto declarado en el período (%)'],21)
            self.assertEqual(valores['Líquido del período documentado'],.74)
            self.assertEqual(valores['Diferencia anterior documentado – hipotético'],-.02)
            self.assertEqual(valores['SHA-256'],r['huella_pdf'])
        finally:wb.close()
        filas,res=v.get_valorizacion_detalle(self.ids[1],conn=self.c)
        proy=dict(self.c.execute('SELECT * FROM proyectos WHERE id=?',(self.pid,)).fetchone())
        html=pdf_reports._html_valorizacion(v.get_valorizacion(self.ids[1]),proy,filas,res)
        self.assertIn('Contraste económico documental IC',html)
        self.assertIn('0.74',html)
        self.assertIn(r['huella_pdf'],html)
