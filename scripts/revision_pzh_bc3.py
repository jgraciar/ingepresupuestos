# SPDX-License-Identifier: GPL-3.0-or-later
"""Lectura, exportación y reimportación de revisiones de mediciones PZH/BC3.

PYTHONPATH=. python scripts/revision_pzh_bc3.py PROYECTO.db PROYECTO_ID
--exportar REVISION.bc3 --confirmar crea un archivo nuevo sin sobreescribir.
--aplicar REVISION.bc3 --sha256-actual HUELLA --confirmar modifica la BD.
La huella de la lectura permite impedir sobreescrituras de cambios posteriores.
No admite modificaciones de ACU ni de precios/jerarquía.
"""
import argparse
import hashlib
import json
from pathlib import Path
import sqlite3

from core import database as db
from core.bc3_revision_pzh import (generar_revision_pzh_bc3,
    exportar_revision_pzh_bc3,aplicar_revision_pzh_bc3)


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('bd',type=Path)
    parser.add_argument('proyecto',type=int)
    modo=parser.add_mutually_exclusive_group()
    modo.add_argument('--exportar',type=Path)
    modo.add_argument('--aplicar',type=Path)
    parser.add_argument('--sha256-actual')
    parser.add_argument('--confirmar',action='store_true')
    args=parser.parse_args(argv)
    if (args.exportar or args.aplicar) and not args.confirmar:
        parser.error('La escritura requiere confirmación.')
    if args.aplicar and not args.sha256_actual:
        parser.error('La reimportación requiere la huella de revisión actual.')
    if not args.bd.is_file():parser.error('Base de datos inexistente.')
    old=db.DB_PATH
    try:
        db.DB_PATH=str(args.bd.resolve())
        c=db.get_db()
        try:
            if args.aplicar:
                r=aplicar_revision_pzh_bc3(c,args.proyecto,args.aplicar.read_bytes(),
                    sha256_actual=args.sha256_actual,confirmar=True)
                c.commit()
            elif args.exportar:
                r=exportar_revision_pzh_bc3(c,args.proyecto,args.exportar,confirmar=True)
            else:
                c.execute('BEGIN')
                datos=generar_revision_pzh_bc3(c,args.proyecto)
                r={'sha256':hashlib.sha256(datos).hexdigest(),'bytes':len(datos)}
            print(json.dumps(r,ensure_ascii=False,indent=2))
        finally:c.close()
    except (ValueError,OSError,sqlite3.Error) as e:
        parser.exit(1,f'Operación no realizada: {e}\n')
    finally:db.DB_PATH=old


if __name__=='__main__':main()
