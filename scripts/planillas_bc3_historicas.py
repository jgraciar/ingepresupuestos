# SPDX-License-Identifier: GPL-3.0-or-later
"""Importar y editar mediciones de la variante histórica BC3 contrastada."""
import argparse
from contextlib import closing
import hashlib
import json
from pathlib import Path
import sqlite3

from core import database as db
from core.bc3_importer import Bc3Error, guardar_presupuesto_bc3
from core.planilla_historica_bc3 import leer_planilla_historica, guardar_ediciones_planilla_historica
from core.bc3_revision_historica import (generar_revision_bc3_historica,
    exportar_revision_bc3_historica,aplicar_revision_bc3_historica)


def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('bd',type=Path,help='Base existente e inicializada')
    sub=p.add_subparsers(dest='accion',required=True)
    i=sub.add_parser('importar')
    i.add_argument('bc3',type=Path);i.add_argument('--confirmar',action='store_true')
    i.add_argument('--acu-historicos',action='store_true',help='Activar ACU con redondeo histórico contrastado')
    l=sub.add_parser('leer');l.add_argument('partida',type=int)
    e=sub.add_parser('editar');e.add_argument('partida',type=int)
    e.add_argument('ediciones',type=Path,help='Archivo JSON con lista de cambios')
    e.add_argument('--version',type=int,required=True)
    e.add_argument('--confirmar',action='store_true')
    h=sub.add_parser('huella');h.add_argument('proyecto',type=int)
    o=sub.add_parser('exportar');o.add_argument('proyecto',type=int)
    o.add_argument('salida',type=Path);o.add_argument('--confirmar',action='store_true')
    oa=sub.add_parser('exportar-acu');oa.add_argument('proyecto',type=int)
    oa.add_argument('salida',type=Path);oa.add_argument('--confirmar',action='store_true')
    ha=sub.add_parser('huella-acu');ha.add_argument('proyecto',type=int)
    r=sub.add_parser('aplicar');r.add_argument('proyecto',type=int)
    r.add_argument('revision',type=Path);r.add_argument('--sha256-actual',required=True)
    r.add_argument('--confirmar',action='store_true')
    ra=sub.add_parser('aplicar-acu');ra.add_argument('proyecto',type=int)
    ra.add_argument('revision',type=Path);ra.add_argument('--sha256-actual',required=True)
    ra.add_argument('--confirmar',action='store_true')
    a=p.parse_args(argv)
    if not a.bd.is_file():p.error('Base de datos inexistente.')
    if a.accion not in ('leer','huella','huella-acu') and not a.confirmar:p.error('La escritura requiere confirmación.')
    old=db.DB_PATH
    try:
        db.DB_PATH=str(a.bd.resolve())
        if a.accion=='importar':
            pid,res,info=guardar_presupuesto_bc3(str(a.bc3),politica_precios='declarados',mediciones_historicas=True,acu_historicos=a.acu_historicos)
            result={'proyecto_id':pid,'resumen':res,'pem_centimos':info['bc3_conciliacion_declarada']['pem_centimos'],
                    'planillas':len(info['bc3_planillas_historicas'])}
        else:
            with closing(db.get_db()) as c, c:
                if a.accion=='leer':
                    c.execute('BEGIN')
                    result=leer_planilla_historica(c,a.partida)
                elif a.accion=='editar':
                    result=guardar_ediciones_planilla_historica(c,a.partida,
                            json.loads(a.ediciones.read_text(encoding='utf-8')),version=a.version)
                elif a.accion=='huella':
                    datos=generar_revision_bc3_historica(c,a.proyecto)
                    result={'sha256':hashlib.sha256(datos).hexdigest(),'bytes':len(datos)}
                elif a.accion=='exportar':
                    result=exportar_revision_bc3_historica(c,a.proyecto,a.salida,confirmar=True)
                elif a.accion=='exportar-acu':
                    from core.bc3_revision_acu_historica import exportar_revision_acu_bc3_historica
                    result=exportar_revision_acu_bc3_historica(c,a.proyecto,a.salida,confirmar=True)
                elif a.accion=='huella-acu':
                    from core.bc3_revision_acu_historica import generar_revision_acu_bc3_historica
                    datos=generar_revision_acu_bc3_historica(c,a.proyecto)
                    result={'sha256':hashlib.sha256(datos).hexdigest(),'bytes':len(datos)}
                elif a.accion=='aplicar-acu':
                    from core.bc3_revision_acu_historica import aplicar_revision_acu_bc3_historica
                    result=aplicar_revision_acu_bc3_historica(c,a.proyecto,a.revision.read_bytes(),
                             sha256_actual=a.sha256_actual,confirmar=True)
                else:
                    result=aplicar_revision_bc3_historica(c,a.proyecto,a.revision.read_bytes(),
                             sha256_actual=a.sha256_actual,confirmar=True)
        print(json.dumps(result,ensure_ascii=False,indent=2))
    except (Bc3Error,ValueError,OSError,sqlite3.Error) as exc:
        p.exit(1,f'Operación no realizada: {exc}\n')
    finally:
        db.DB_PATH=old


if __name__=='__main__':main()
