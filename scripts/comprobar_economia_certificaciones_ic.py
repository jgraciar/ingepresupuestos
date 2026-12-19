# SPDX-License-Identifier: GPL-3.0-or-later
"""Contraste dirigido del ejercicio Logements 11 et 12, DBZ + PDF n.º 2."""
import argparse
from decimal import Decimal as D
from pathlib import Path
import tempfile
from core import database as db
from core.persistencia_nativa_ic import archivar_revisiones_nativas
from core.materializacion_nativa_ic import materializar_presupuesto_archivado
from core.precision_proyecto import PrecisionProyecto
from core.valorizaciones_nativas_ic import incorporar_certificaciones_nativas
from core.conciliacion_economica_ic import archivar_decompte,consultar_economia_ic
from core.exporter import exportar_proyecto_db,exportar_valorizacion
from core.ingepresupuestos_db_importer import importar_proyecto_db_directo


def comprobar(dbz,pdf):
    inicial=db.DB_PATH
    try:
        with tempfile.TemporaryDirectory() as directorio:
            tmp=Path(directorio)
            db.DB_PATH=tmp/'origen.sqlite';db.init_db();c=db.get_db()
            try:
                owner=c.execute("INSERT INTO usuarios(nombre,email,password_hash) VALUES ('Prueba','p@prueba.invalid','sin-autenticacion')").lastrowid
                i=archivar_revisiones_nativas(c,dbz.read_bytes(),origen=dbz.name,decimales=3)[-1]
                pid=materializar_presupuesto_archivado(c,i,propietario_id=owner,precision=PrecisionProyecto(metrado=3,pu=3))['proyecto_id']
                c.execute("UPDATE proyectos SET estado='ejecutado' WHERE id=?",(pid,))
                ids=incorporar_certificaciones_nativas(c,pid,propietario_id=owner);c.commit()
                r=archivar_decompte(c,pid,ids[1],pdf.read_bytes(),nombre=pdf.name,propietario_id=owner);c.commit()
                e=consultar_economia_ic(c,pid,ids[1])
                assert e['configuracion']['gg_pct']==16 and e['configuracion']['bi_pct']==6
                assert e['impuesto_original_pct']==20 and e['configuracion']['retencion_pct']==5
                assert r['partidas_conciliadas']==13 and r['pu_documental_distinto']==13
                assert r['directo']==D('18509.97') and r['gastos_generales']==D('2961.60')
                assert r['beneficio_industrial']==D('1110.60') and r['base_imponible']==D('22582.17')
                assert r['iva']==D('4516.43') and r['retencion']==D('925.50')
                assert r['liquido_origen']==D('26173.10') and r['liquido_anterior']==D('3724.10')
                assert r['liquido_periodo']==D('22449.00') and r['diferencia_anterior_hipotetico']==D('-29.20')
                paquete=tmp/'obra.db';exportar_proyecto_db(pid,str(paquete))
            finally:c.close()
            db.DB_PATH=tmp/'destino.sqlite';db.init_db();c=db.get_db()
            try:
                u=c.execute("INSERT INTO usuarios(nombre,email,password_hash) VALUES ('Destino','d@prueba.invalid','sin-autenticacion')").lastrowid;c.commit()
                nuevo=importar_proyecto_db_directo(str(paquete),pid,propietario_id=u)
                vid=c.execute('SELECT id FROM valorizaciones WHERE proyecto_id=? AND numero=2',(nuevo,)).fetchone()[0]
                z=consultar_economia_ic(c,nuevo,vid)
                assert e==z and c.execute('SELECT pdf FROM nativa_ic_evidencias_economicas').fetchone()[0]==pdf.read_bytes()
                from openpyxl import load_workbook
                wb=load_workbook(exportar_valorizacion(vid),data_only=True)
                try:
                    datos={a.value:b.value for a,b in wb['Contraste económico IC'].iter_rows(max_col=2)}
                    assert datos['Líquido del período documentado']==22449 and datos['Diferencia anterior documentado – hipotético']==-29.2
                finally:wb.close()
                assert not c.execute('PRAGMA foreign_key_check').fetchall()
                print('Contraste real (13 partidas), archivo, transporte y Excel conciliados:',r)
            finally:c.close()
    finally:db.DB_PATH=inicial


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--dbz',type=Path,required=True)
    p.add_argument('--pdf',type=Path,required=True)
    a=p.parse_args();comprobar(a.dbz,a.pdf)
