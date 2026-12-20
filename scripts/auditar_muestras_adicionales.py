# SPDX-License-Identifier: GPL-3.0-or-later
"""Auditoría de originales adicionales (sin escritura sobre ellos)."""
import argparse
from collections import Counter
import csv
from dataclasses import asdict
from decimal import Decimal as D, ROUND_HALF_UP
import gzip
import hashlib
import io
import json
from pathlib import Path
import struct
from zipfile import ZipFile
from core.auditoria_menfis_ole import auditar_menfis
from core.auditoria_patrones_presto import auditar_conceptos
from core.campos_conceptos_modernos import leer_campos_conceptos
from core.relaciones_modernas import leer_relaciones_modernas
from core.inventario_fases_f12 import inventariar_fases_f12
from core.lector_cyp import leer_cyp,auditar_cyp_v1,leer_base_desde_dbd,leer_base_directa
from core.auditoria_reserva_cyp import auditar_cyp_reserva_final,auditar_indice_reserva_final
from core.resumen_certificaciones_cyp_v6 import auditar_copias_resumen_v6,leer_resumen_certificaciones_v6


def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def auditar_presto(p):
    d=p.read_bytes();b=p.with_suffix('.bc3')
    r=auditar_conceptos(d,b.read_bytes() if b.is_file() else None)
    cs={c.codigo:c for c in leer_campos_conceptos(d)}
    rs=leer_relaciones_modernas(d,revision=True);f=inventariar_fases_f12(d)
    raices=[]
    for c in cs.values():
        if c.clase is not None or c.precio_0 is None:
            continue
        hijos=[x for x in rs if x.padre==c.codigo]
        if not hijos or any(x.hijo not in cs or cs[x.hijo].precio_0 is None or 0 not in dict(x.valores_5) for x in hijos):
            continue
        suma=sum((dict(x.valores_5)[0]*cs[x.hijo].precio_0).quantize(D('.01'),rounding=ROUND_HALF_UP) for x in hijos)
        raices.append({'codigo':c.codigo.hex(),'capitulos':len(hijos),'declarado':str(c.precio_0),
                       'suma':str(suma),'coincide':suma==c.precio_0})
    return {**r,'relaciones':len(rs),'relaciones_con_referencia_completa':sum(x.referencia_completa for x in rs),
            'fechas_tabla_fases':dict(Counter(x.clase for x in f.fechas)),
            'relaciones_fase_clase':dict(Counter(x.clase for x in f.relaciones)),
            'raices':raices}


def auditar_base(p):
    r={'sha256':sha(p),'importacion_autorizada':False}
    directa=p.suffix.lower()=='.dbd'
    if directa:
        r['componentes_sha256']={ext:sha(p.with_suffix(ext)) if p.with_suffix(ext).is_file() else None
                                 for ext in ('.idx','.dat')}
    try:
        if directa:
            b=leer_base_desde_dbd(p)
        else:
            d=p.read_bytes()
            with gzip.GzipFile(fileobj=io.BytesIO(d)) as gz:
                v=struct.unpack('<I',gz.read(4))[0]
            b=auditar_cyp_v1(d) if v==1 else leer_cyp(d)
        return {**r,'estado':'indice_leido','registros':len(b.registros),'version':b.version,
                'version_indice':b.version_indice}
    except ValueError as e:
        r['error_estricto']=str(e)
        try:
            if directa:
                a=auditar_indice_reserva_final(p.with_suffix('.idx').read_bytes(),
                    p.with_suffix('.dat').read_bytes(),directo=True)
            else:
                a=auditar_cyp_reserva_final(p.read_bytes())
            return {**r,'estado':'reserva_final_contrastada',**asdict(a)}
        except (ValueError,OSError) as exc:
            return {**r,'estado':'pendiente','error_auditoria':str(exc)}


def auditar_dbz(p):
    r={'sha256':sha(p),'importacion_autorizada':False,'copias':[]}
    with ZipFile(p) as z:
        if len(z.infolist())>256 or sum(x.file_size for x in z.infolist())>256*1024*1024:
            return {**r,'estado':'fuera_de_alcance'}
        names=z.namelist()
        for i in sorted(n for n in names if len(n)>=4 and n[-4:-2].lower()=='.i' and n[-2:].isdigit()):
            d=next((x for x in names if x.lower()==(i[:-3]+'d'+i[-2:]).lower()),None)
            if d is None:continue
            f={'copia':i[-2:]}
            try:
                b=leer_base_directa(p.with_suffix('.dbd').read_bytes(),z.read(i),z.read(d),auditar_huecos=True)
                reg=b.registros.get(b'DG_DATCERTIF')
                f.update(registros=len(b.registros),estado='leida',resumen_presente=reg is not None)
                if reg:
                    f['cabecera_resumen']=bytes(reg.principal[:4]).hex()
                    f['certificaciones']=[{'ordinal':c.ordinal,'fecha':c.fecha.isoformat(),
                       'iva_pct':str(c.iva_pct),'importe_periodo':str(c.importe_periodo),
                       'acumulado':str(c.acumulado)} for c in leer_resumen_certificaciones_v6(reg)]
            except (ValueError,OSError) as e:
                f['estado']='pendiente';f['motivo']=str(e)
                try:
                    a=auditar_indice_reserva_final(z.read(i),z.read(d),directo=True)
                    f['estado']='reserva_final_contrastada';f['reserva']=asdict(a)
                except (ValueError,OSError):pass
            r['copias'].append(f)
    return r


def comparar_csv(fr,archivo):
    with ZipFile(archivo) as z:
        raw=z.read('certificaciones.csv').decode('utf-8-sig')
    rows=list(csv.reader(io.StringIO(raw),delimiter=';'))[1:]
    def num(x):return D(x.replace('.','').replace(',','.'))
    esperado=[(int(a),'-'.join(reversed(c.split('/'))),num(d),num(e),num(f))
              for a,b,c,d,e,f in rows]
    cotejo=[]
    for p,r in fr.items():
        for copia in r['copias']:
            cs=copia.get('certificaciones',())
            if not cs:continue
            actual=[(x['ordinal'],x['fecha'],D(x['iva_pct']),D(x['importe_periodo']),D(x['acumulado'])) for x in cs]
            cotejo.append({'original':p,'copia':copia['copia'],'registros':len(actual),
                           'coincide_csv':actual==esperado[:len(actual)]})
    return cotejo


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('carpetas',nargs='+')
    parser.add_argument('--artefacto-csv')
    args=parser.parse_args()
    res={'menfis':{},'cype':{},'dbz':{},'presto':{}}
    for carpeta in args.carpetas:
        for p in sorted(Path(carpeta).rglob('*')):
            if not p.is_file():continue
            ext=p.suffix.lower()
            if ext=='.men':res['menfis'][str(p)]=auditar_menfis(p.read_bytes())
            elif ext in ('.dbd','.cyp'):res['cype'][str(p)]=auditar_base(p)
            elif ext=='.dbz':res['dbz'][str(p)]=auditar_dbz(p)
            elif ext=='.presto':res['presto'][str(p)]=auditar_presto(p)
    if args.artefacto_csv:res['contraste_csv']=comparar_csv(res['dbz'],args.artefacto_csv)
    print(json.dumps(res,ensure_ascii=False,indent=2,sort_keys=True))


if __name__=='__main__':main()
