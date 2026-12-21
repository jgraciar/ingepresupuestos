# SPDX-License-Identifier: GPL-3.0-or-later
"""Vista previa o creación de una base SQLite NUEVA con PZH y BC3 de contraste.

PYTHONPATH=. python scripts/importar_pzh_declarado.py ORIGEN.pzh CONTRASTE.bc3
Añadir --salida NUEVA.db --confirmar --aceptar-parciales para importar.
No modifica las fuentes ni una base existente. Requiere precisión 2/2/4.
"""
import argparse
from collections import Counter
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory

from core import database as db
from core.proyecto_pzh_ampliado import (preparar_proyecto_pzh_ampliado,
    importar_proyecto_pzh_ampliado, _red)
from core.proyecto_pzh_declarado import recuperar_fuentes_pzh_declarado
from decimal import Decimal as D


def resumen(v):
    return {'politica_precios':v.politica_precios,'pem':str(v.pem),
        'capitulos':sum(f.titulo for f in v.filas),
        'partidas':sum(not f.titulo for f in v.filas),
        'acus_editables':len(v.acus),
        'ampliacion_documental_acu':v.habilitar_acu_documentados,
        'proyecciones_acu':dict(Counter(m for _,ls in v.acus for x in ls for m in x.proyeccion)),
        'aviso_clasificacion':('Tipo 0 BC3 en materiales como categoría provisional, identificada en la descripción.'
                               if v.habilitar_acu_documentados else None),
        'acus_archivados':dict(Counter(m for _,m in v.acus_archivados)),
        'mediciones_editables':sum(len(ls) for _,ls in v.mediciones),
        'mediciones_archivadas':dict(Counter(m for _,m in v.mediciones_archivadas)),
        'pie_aplicado':False,'certificaciones_activas':False,
        'precision_requerida':{'presupuesto':2,'medicion':2,'cantidad_acu':4}}


def crear_bd(v, salida, *, aceptar_acu_documentados=False):
    """Publicar exclusivamente una BD nueva, tras cerrar y reabrir el temporal."""
    salida = Path(salida)
    if os.path.lexists(salida):
        raise FileExistsError('La salida ya existe; no se sobrescribirá.')
    anterior=db.DB_PATH
    try:
        with TemporaryDirectory(dir=salida.parent) as tmp:
            temporal=Path(tmp)/'proyecto.db'
            db.DB_PATH=str(temporal)
            db.init_db()
            c=db.get_db()
            try:
                r=importar_proyecto_pzh_ampliado(c,v,confirmar=True,
                    aceptar_precios_declarados=True,aceptar_parciales=True,
                    aceptar_acu_documentados=aceptar_acu_documentados)
                c.commit()
            finally:
                c.close()
            c=db.get_db()
            try:
                if (recuperar_fuentes_pzh_declarado(c,r['proyecto_id'])[:2]!=(v.original,v.bc3)
                    or _red(D(str(db.calcular_totales(r['proyecto_id'],conn=c)[1]['cd'])))!=v.pem
                    or c.execute('PRAGMA integrity_check').fetchone()[0]!='ok'):
                    raise ValueError('Validación de la base reabierta fallida.')
            finally:
                c.close()
            # Mismo sistema de archivos. Enlace exclusivo: no sobrescribir
            # ni siquiera si otra operación crea la salida simultáneamente.
            os.link(temporal,salida)
            return r
    finally:
        db.DB_PATH=anterior


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('pzh',type=Path)
    parser.add_argument('bc3',type=Path)
    parser.add_argument('--salida',type=Path)
    parser.add_argument('--confirmar',action='store_true',
                        help='Aceptar precios declarados y ausencias documentadas.')
    parser.add_argument('--aceptar-parciales',action='store_true',
                        help='Aceptar archivos y grupos no editables, pie sin aplicar y ausencia de certificaciones activas.')
    parser.add_argument('--acu-documentados',action='store_true',
                        help='Incluir conceptos BC3 tipo 0 y ceros contrastados en los ACU.')
    parser.add_argument('--aceptar-acu-documentados',action='store_true',
                        help='Aceptar la clasificación provisional de tipo 0 en materiales y los ceros documentados.')
    args=parser.parse_args(argv)
    if args.salida is not None and not (args.confirmar and args.aceptar_parciales):
        parser.error('La escritura requiere ambas confirmaciones.')
    if args.salida is not None and args.acu_documentados and not args.aceptar_acu_documentados:
        parser.error('La ampliación documental de ACU exige su confirmación específica.')
    try:
        v=preparar_proyecto_pzh_ampliado(args.pzh.read_bytes(),args.bc3.read_bytes(),
                                        politica_precios='declarados',
                                        habilitar_acu_documentados=args.acu_documentados)
        r=resumen(v)
        if args.salida is not None:
            r['importacion']=crear_bd(v,args.salida,aceptar_acu_documentados=args.aceptar_acu_documentados)
        print(json.dumps(r,ensure_ascii=False,indent=2))
    except (ValueError,OSError) as exc:
        parser.exit(1,f'Importación no realizada: {exc}\n')


if __name__=='__main__':main()
