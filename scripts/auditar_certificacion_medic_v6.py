# SPDX-License-Identifier: GPL-3.0-or-later
"""Audita originales locales sin redistribuirlos. Uso: PYTHONPATH=. python
scripts/auditar_certificacion_medic_v6.py /ruta/originals > evidencia.json
"""
import argparse
from pathlib import Path
from hashlib import sha256
from zipfile import ZipFile
from collections import Counter
import json
from core.lector_cyp import leer_base_directa,leer_cyp,leer_base_desde_dbd,FormatoCYPInvalido,MAX_DESCOMPRIMIDO
from core.certificacion_medic_v6_cyp import auditar_medic_v6

def procesar(base, origen):
    med=[r for k,r in base.registros.items() if k.startswith(b'MEDIC_')]
    if not med:return None
    if not all(bytes(r.principal[:4])==b'\xff\xff\x06\x00' for r in med):
        return {**origen,'estado':'otra_version','versiones':dict(Counter(bytes(r.principal[:4]).hex() for r in med))}
    try:
        a=auditar_medic_v6(base)
    except FormatoCYPInvalido as e:
        return {**origen,'estado':'rechazada','motivo':str(e)}
    res={**origen,'estado':'conciliada','mediciones':len(a['mediciones']),
         'tablas':a['tablas'],'periodos':a['periodos']}
    if a['periodos']:
        res['partidas']=[]
        for k,m in sorted(a['mediciones'].items()):
            padres=a['referencias'][k]
            res['partidas'].append({'registro':k.decode(),'capitulo':padres[0][2:].decode('cp1252'),
                                    'partida':padres[1][2:].decode('cp1252'),'precio':m.precio,
                                    'periodos':[{'ordinal':j['ordinal'],'cantidad':m.cantidad(j['ordinal']),
                                                 'acumulado':m.importe(j['ordinal']),
                                                 'importe_periodo':m.importe(j['ordinal'])-m.importe(j['ordinal']-1)}
                                                for j in a['periodos']]})
    return res

def inventario(raiz):
    resultados=[];no_leidas=[]
    for p in sorted(raiz.rglob('*')):
        ext=p.suffix.lower()
        if ext not in ('.dbz','.dbd','.cyp') or not p.is_file():continue
        o={'archivo':str(p.relative_to(raiz))}
        if ext=='.dbz':
            dbd=p.with_suffix('.dbd')
            if not dbd.exists():
                no_leidas.append({**o,'motivo':'descriptor homónimo ausente'});continue
            with ZipFile(p) as z:
                if len(z.infolist())>256 or sum(i.file_size for i in z.infolist())>MAX_DESCOMPRIMIDO:
                    no_leidas.append({**o,'motivo':'DBZ fuera de alcance'});continue
                for i in sorted(n for n in z.namelist() if len(n)>4 and n[-4:-2]=='.i' and n[-2:].isdigit()):
                    d=i[:-3]+'d'+i[-2:];org={**o,'copia':int(i[-2:])}
                    try:b=leer_base_directa(dbd.read_bytes(),z.read(i),z.read(d),auditar_huecos=True)
                    except (FormatoCYPInvalido,KeyError,OSError) as e:
                        no_leidas.append({**org,'motivo':str(e)});continue
                    a=procesar(b,org)
                    if a:resultados.append({**a,'sha256':sha256(p.read_bytes()).hexdigest()})
        else:
            try:b=leer_cyp(p.read_bytes()) if ext=='.cyp' else leer_base_desde_dbd(p)
            except (FormatoCYPInvalido,OSError) as e:
                no_leidas.append({**o,'motivo':str(e)});continue
            a=procesar(b,o)
            if a:resultados.append({**a,'sha256':sha256(p.read_bytes()).hexdigest()})
    return {'resultados':resultados,'contenedores_no_leidos':no_leidas}

if __name__=='__main__':
    ap=argparse.ArgumentParser();ap.add_argument('raiz',type=Path);args=ap.parse_args()
    print(json.dumps(inventario(args.raiz),ensure_ascii=False,indent=2,default=str))
