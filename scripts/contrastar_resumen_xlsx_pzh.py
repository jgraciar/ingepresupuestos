# SPDX-License-Identifier: GPL-3.0-or-later
"""Contrasta capítulos/partidas inmediatos de una raíz PZH con Excel Presto.

Use una hoja de la disposición Código/Nat/.../CanPres/PrPres/ImpPres.
Lee valores cacheados, no ejecuta macros ni recalcula fórmulas.
"""
import argparse
from collections import Counter, defaultdict
from decimal import Decimal as D, ROUND_HALF_UP, InvalidOperation, localcontext
import hashlib
import json
from pathlib import Path
from core.relaciones_pzh import auditar_relaciones_pzh
from core.importes_certificados_pzh import auditar_conceptos_economicos_pzh
from core.lector_cyp import FormatoCYPInvalido


def _numero(v):
    if isinstance(v,bool) or v is None:
        raise FormatoCYPInvalido('Valor numerico Excel ausente o inválido.')
    try:r=D(str(v))
    except InvalidOperation as e:raise FormatoCYPInvalido('Valor Excel no numérico.') from e
    if not r.is_finite() or abs(r)>D('1e15'):
        raise FormatoCYPInvalido('Valor Excel fuera de alcance.')
    return r


def _red(v):return v.quantize(D('.01'),rounding=ROUND_HALF_UP)


def contrastar_resumen(conceptos,relaciones,filas,raiz):
    cs_f=Counter(c.codigo for c in conceptos)
    cs={c.codigo:c for c in conceptos if cs_f[c.codigo]==1}
    rs=[r for r in relaciones if r.padre==raiz]
    if raiz not in cs or not rs or len({r.hijo for r in rs})!=len(rs):
        raise FormatoCYPInvalido('Raíz o estructura PZH no unívoca.')
    if cs[raiz].precio is None:
        raise FormatoCYPInvalido('Importe PZH de raíz ausente.')
    ref=defaultdict(list);totales_raiz=[];cabecera=False
    for fila in filas:
        if len(fila)!=13:
            raise FormatoCYPInvalido('Disposición Excel no contrastada.')
        if fila[0]=='Código' and fila[1]=='Nat' and tuple(fila[-3:])==('CanPres','PrPres','ImpPres'):
            cabecera=True
            continue
        if not cabecera:continue
        if isinstance(fila[0],str) and fila[1] in ('Capítol','Partida','Capítulo'):
            try:k=fila[0].strip().encode('cp1252')
            except UnicodeError:continue
            ref[k].append(fila)
        elif isinstance(fila[9],str) and fila[9].strip()==raiz.decode('cp1252'):
            totales_raiz.append(_red(_numero(fila[-1])))
    if not cabecera or len(totales_raiz)!=1:
        raise FormatoCYPInvalido('Cabecera o total Excel de raíz no unívocos.')
    resultado=[];no_conciliados=[]
    with localcontext() as ctx:
        ctx.prec=64
        for r in rs:
            k=r.hijo;c=cs.get(k);fs=ref[k]
            if c is None or c.precio is None or r.cantidad_presupuesto is None or len(fs)!=1:
                no_conciliados.append(k.hex())
                continue
            n=_red(r.campos.get(13,D(1))*r.cantidad_presupuesto*_red(c.precio))
            x=_red(_numero(fs[0][-1]))
            resultado.append({'codigo':k.decode('cp1252'),'pzh':str(n),'xlsx':str(x),'diferencia':str(n-x)})
        sn=sum((D(x['pzh']) for x in resultado),D(0));sx=sum((D(x['xlsx']) for x in resultado),D(0))
    return {'raiz':raiz.decode('cp1252'),'hijos':len(rs),'hijos_contrastados':len(resultado),
            'hijos_no_conciliados':no_conciliados,'suma_pzh':str(sn),'suma_xlsx':str(sx),
            'total_pzh_declarado':str(_red(cs[raiz].precio)),'total_xlsx_cacheado':str(totales_raiz[0]),
            'diferencia':str(sn-sx),'totales_internos_conciliados':not no_conciliados and sn==_red(cs[raiz].precio) and sx==totales_raiz[0],
            'formatos_coinciden':not no_conciliados and sn==sx==_red(cs[raiz].precio)==totales_raiz[0],
            'filas':resultado,'importacion_autorizada':False}


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('pzh',type=Path);p.add_argument('xlsx',type=Path)
    p.add_argument('--raiz',required=True);p.add_argument('--hoja',required=True)
    a=p.parse_args()
    from openpyxl import load_workbook
    if any(x.stat().st_size>256*1024*1024 for x in (a.pzh,a.xlsx)):p.error('Archivo superior al límite.')
    b=a.pzh.read_bytes()
    w=load_workbook(a.xlsx,read_only=True,data_only=True,keep_links=False)
    try:
        s=w[a.hoja]
        if s.max_column!=13 or s.max_row>1_000_000:p.error('Dimensiones Excel fuera de alcance.')
        r=contrastar_resumen(auditar_conceptos_economicos_pzh(b),
            tuple(x.relacion for x in auditar_relaciones_pzh(b)),s.values,a.raiz.encode('cp1252'))
    finally:w.close()
    r['sha256_pzh']=hashlib.sha256(b).hexdigest();r['sha256_xlsx']=hashlib.sha256(a.xlsx.read_bytes()).hexdigest()
    print(json.dumps(r,ensure_ascii=False,indent=2))


if __name__=='__main__':main()
