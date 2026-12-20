# SPDX-License-Identifier: GPL-3.0-or-later
"""PYTHONPATH=. python scripts/contrastar_fases_pzh.py ORIGINAL [ORIGINAL ...]"""
import argparse
import json
from pathlib import Path
from core.contraste_fases_pzh import auditar_fases_y_mediciones_pzh


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('originales',nargs='+')
    args=parser.parse_args()
    res={n:auditar_fases_y_mediciones_pzh(Path(n).read_bytes()) for n in args.originales}
    print(json.dumps(res,ensure_ascii=False,indent=2,sort_keys=True))


if __name__=='__main__':
    main()
