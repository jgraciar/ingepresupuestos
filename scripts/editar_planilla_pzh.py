# SPDX-License-Identifier: GPL-3.0-or-later
"""Lectura y edición especializada de una planilla PZH existente.

PYTHONPATH=. python scripts/editar_planilla_pzh.py PROYECTO.db PARTIDA_ID
Añadir --ediciones EDICIONES.json --version N --confirmar para modificar.
JSON: lista de objetos con identificador nativo y comentario y/o dimensiones.
La dimensión ausente se representa con null. No cambia marcas de subtotal.
"""
import argparse
import json
from pathlib import Path
import sqlite3

from core.planilla_nativa_pzh import leer_planilla_pzh, guardar_ediciones_planilla_pzh


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('bd',type=Path)
    parser.add_argument('partida',type=int)
    parser.add_argument('--ediciones',type=Path)
    parser.add_argument('--version',type=int)
    parser.add_argument('--confirmar',action='store_true')
    args=parser.parse_args(argv)
    if args.ediciones is not None and (not args.confirmar or args.version is None):
        parser.error('La edición requiere confirmación y versión de lectura.')
    try:
        # mode=rw no crea la BD si el nombre es erróneo; lectura por defecto.
        modo='rw' if args.ediciones is not None else 'ro'
        c=sqlite3.connect(args.bd.resolve().as_uri()+'?mode='+modo,uri=True)
        c.execute('PRAGMA foreign_keys=ON')
        try:
            if args.ediciones is None:
                g=leer_planilla_pzh(c,args.partida)
            else:
                edits=json.loads(args.ediciones.read_text(encoding='utf-8'))
                # El método comprueba versión, preserva IDs y usa savepoint.
                g=guardar_ediciones_planilla_pzh(c,args.partida,edits,version=args.version)
                c.commit()
            print(json.dumps(g,ensure_ascii=False,indent=2))
        finally:
            c.close()
    except (ValueError,OSError,sqlite3.Error) as exc:
        parser.exit(1,f'Operación no realizada: {exc}\n')


if __name__=='__main__':main()
