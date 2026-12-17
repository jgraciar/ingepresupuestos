# SPDX-License-Identifier: GPL-3.0-or-later
"""Auditoría de porcentajes sin base explícita, familia 10/revisión 2.
La regla se contrasta con un BC3 independiente; no modifica la fuente.
"""
from collections import defaultdict
from dataclasses import dataclass
from decimal import Decimal as D, ROUND_HALF_UP, localcontext
import re
from core.campos_conceptos_modernos import leer_campos_conceptos
from core.relaciones_modernas import leer_relaciones_modernas
from core.indice_conceptos_moderno import leer_indice_conceptos

@dataclass(frozen=True)
class BaseInferida:
    hijo: bytes
    base: D
    tasa: D
    parcial: D

@dataclass(frozen=True)
class GrupoAuditado:
    codigo: bytes
    declarado: D
    calculado: D
    bases_inferidas: tuple[BaseInferida, ...]
    ausencias_ordinarias: int

def rnd(v,n):
    return v.quantize(D(1).scaleb(-n),rounding=ROUND_HALF_UP)

def auditar_grupos(conceptos, relaciones):
    m={c.codigo:c for c in conceptos}
    if len(m)!=len(conceptos):raise ValueError('Conceptos duplicados.')
    g=defaultdict(list)
    for r in relaciones:g[r.padre].append(r)
    resultados=[];excluidos=[]
    with localcontext() as ctx:
        ctx.prec=64
        for k,ls in sorted(g.items()):
            if k not in m or m[k].clase not in (5,6,7,8):continue
            if m[k].precio_0 is None or any(not r.referencia_completa or r.hijo not in m for r in ls):
                excluidos.append(k);continue
            prev=[];bases=[];ausencias=0
            for r in sorted(ls,key=lambda x:x.posicion):
                h=m[r.hijo];q=dict(r.valores_5).get(0);p=h.precio_0
                if h.clase==9 and q is None and p is not None and b'%' in r.hijo:
                    mask=r.hijo.split(b'%',1)[0]
                    base=sum((v for codigo,v in prev if codigo.startswith(mask)),D(0))
                    imp=rnd(base*rnd(p,2)/100,2)
                    bases.append(BaseInferida(r.hijo,base,p,imp))
                else:
                    ausencias+=q is None or p is None
                    imp=rnd(rnd(rnd(q or D(0),10),3)*rnd(rnd(p or D(0),10),2),2)
                prev.append((r.hijo,imp))
            resultados.append(GrupoAuditado(k,rnd(m[k].precio_0,2),
                sum((v for _,v in prev),D(0)),tuple(bases),ausencias))
    return tuple(resultados),tuple(excluidos)

def auditar_f10(datos):
    i=leer_indice_conceptos(datos)
    if (i.familia,i.revision)!=(10,2):raise ValueError('Variante no contrastada.')
    return auditar_grupos(leer_campos_conceptos(datos),leer_relaciones_modernas(datos,revision=True))
