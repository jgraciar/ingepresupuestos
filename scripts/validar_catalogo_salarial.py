#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Validación estructural de paquetes salariales antes de incorporarlos.

No descarga publicaciones, no instala archivos y no certifica que los
importes correspondan a una fuente oficial. El usuario debe cotejarlos.
"""
import argparse
from pathlib import Path
import sys

sys.path.insert(0,str(Path(__file__).resolve().parent.parent))

from core.catalogo_salarial_datos import leer_catalogo_salarial, CatalogoSalarialInvalido


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("catalogo",type=Path)
    args=parser.parse_args()
    try:
        filas=leer_catalogo_salarial(args.catalogo)
        print(f"Estructura válida: {len(filas)} referencias.")
        print("Contraste documental y aplicabilidad del convenio: pendientes de revisión.")
    except CatalogoSalarialInvalido as e:
        print(f"Catálogo rechazado: {e}",file=sys.stderr)
        return 1
    return 0


if __name__=="__main__":
    sys.exit(main())
