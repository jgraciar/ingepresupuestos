# SPDX-License-Identifier: GPL-3.0-or-later
"""Contraste reproducible de descomposiciones PZH con un BC3 acompañante."""
import argparse
from dataclasses import asdict
from decimal import Decimal
import json
from pathlib import Path
from core.contraste_factor_pzh import contrastar_factor_pzh

LIMITE=256*1024*1024


def _serializar(v):
    if isinstance(v,Decimal):return str(v)
    if isinstance(v,bytes):return v.hex()
    raise TypeError(type(v).__name__)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('pzh',type=Path)
    p.add_argument('bc3',type=Path)
    p.add_argument('--decimales-cantidad-bc3',type=int,choices=range(9))
    p.add_argument('--detalle',action='store_true')
    a=p.parse_args()
    for ruta in (a.pzh,a.bc3):
        if ruta.stat().st_size>LIMITE:p.error('Archivo superior al límite.')
    r=contrastar_factor_pzh(a.pzh.read_bytes(),a.bc3.read_bytes(),
                             decimales_cantidad_bc3=a.decimales_cantidad_bc3)
    filas=r.pop('relaciones')
    r['factores_explicitos']=sum(x.factor_nativo is not None for x in filas)
    r['relaciones_detalle']=[asdict(x) for x in filas if a.detalle or x.estado!='conciliado']
    print(json.dumps(r,ensure_ascii=False,indent=2,default=_serializar))


if __name__=='__main__':main()
