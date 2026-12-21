# SPDX-License-Identifier: GPL-3.0-or-later
"""PYTHONPATH=. python scripts/auditar_bases_porcentuales_pzh.py NATIVE BC3

Compara una pareja sin escribir en las fuentes ni activar importaciones.
Por defecto devuelve solo huellas y recuentos; --detalle incluye las filas.
"""
import argparse
from collections import Counter
from dataclasses import asdict, is_dataclass
from decimal import Decimal
import json
from pathlib import Path
from core.contraste_bases_porcentuales_pzh import contrastar_bases_porcentuales_pzh


def convertir(v):
    if is_dataclass(v):return asdict(v)
    if isinstance(v,Decimal):return str(v)
    if isinstance(v,bytes):return v.hex()
    raise TypeError(type(v).__name__)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('pzh',type=Path)
    parser.add_argument('bc3',type=Path)
    parser.add_argument('--decimales-cantidad',type=int,default=3,choices=range(9))
    parser.add_argument('--detalle',action='store_true')
    args=parser.parse_args()
    res=contrastar_bases_porcentuales_pzh(args.pzh.read_bytes(),args.bc3.read_bytes(),
                                        decimales_cantidad=args.decimales_cantidad)
    porcentajes=Counter(x.estado for x in res['relaciones'] if x.mascara is not None)
    res['estados_porcentajes']=dict(porcentajes)
    res['porcentajes_con_condiciones']=sum(x.mascara is not None and bool(x.condiciones)
                                         for x in res['relaciones'])
    if not args.detalle:
        del res['relaciones'];del res['grupos']
        for k in ('grupos_no_univocos','grupos_solo_bc3'):res[k]=len(res[k])
    print(json.dumps(res,default=convertir,ensure_ascii=False,indent=2))


if __name__=='__main__':main()
