# SPDX-License-Identifier: GPL-3.0-or-later
"""PYTHONPATH=. python scripts/auditar_patrones_presto.py --muestra NATIVE BC3 ...

BC3 puede ser '-' cuando no existe documento de contraste.
"""
import argparse
import json
from pathlib import Path
from core.auditoria_patrones_presto import auditar_conceptos, auditar_fases_pzh, auditar_roles_clase5_pzh


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--muestra',nargs=2,action='append',required=True,
                        metavar=('NATIVO','BC3'))
    args=parser.parse_args()
    res={}
    for n,b in args.muestra:
        p=Path(n); datos=p.read_bytes()
        fila={'conceptos':auditar_conceptos(datos,Path(b).read_bytes() if b!='-' else None)}
        if datos[:4]==bytes(4):
            fila['tabla_fases']=auditar_fases_pzh(datos)
            fila['roles_clase5']=auditar_roles_clase5_pzh(datos)
        res[n]=fila
    print(json.dumps(res,ensure_ascii=False,indent=2,sort_keys=True))


if __name__=='__main__':
    main()
