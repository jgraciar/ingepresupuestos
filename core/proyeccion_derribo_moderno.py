# SPDX-License-Identifier: GPL-3.0-or-later
"""Proyección estricta de familia 12/revisión 11 con ACU simples encadenados.
Conserva cantidades y precios nativos; no autoriza la importación general.
"""
from collections import defaultdict
from dataclasses import dataclass
from decimal import Decimal as D, ROUND_HALF_UP, localcontext
from core.campos_conceptos_modernos import leer_campos_conceptos
from core.indice_conceptos_moderno import leer_indice_conceptos
from core.relaciones_modernas import leer_relaciones_modernas
from core.proyeccion_presupuesto_simple_moderno import FilaSimple, PresupuestoSimple


def red(v,n):
    return v.quantize(D('0.0000000001'),rounding=ROUND_HALF_UP).quantize(D(1).scaleb(-n),rounding=ROUND_HALF_UP)


@dataclass(frozen=True)
class Componente:
    codigo: bytes
    cantidad_nativa: D
    precio_nativo: D
    porcentaje: bool
    cantidad: D
    parcial: D


def proyectar(conceptos, relaciones, *, raiz):
    cs={c.codigo:c for c in conceptos}
    if len(cs)!=len(conceptos) or raiz not in cs or cs[raiz].clase is not None or cs[raiz].precio_0 is None:
        raise ValueError('Raíz no contrastada.')
    rs=defaultdict(list)
    for r in relaciones:rs[r.padre].append(r)
    filas=[]; acus={}; visitados={raiz}; usados={raiz}
    def grupo(k):
        ls=sorted(rs[k],key=lambda r:r.posicion)
        ords=[dict(r.campos_adicionales).get(3) for r in ls]
        if any(o is not None for o in ords):
            if any(not isinstance(o,bytes) or len(o)!=4 or int.from_bytes(o,'little')==0 for o in ords) or len(set(ords))!=len(ords):
                raise ValueError('Orden ambiguo.')
            ls.sort(key=lambda r:int.from_bytes(dict(r.campos_adicionales)[3],'little'))
        if not ls or len({r.hijo for r in ls})!=len(ls) or any(not r.referencia_completa or r.hijo not in cs for r in ls):
            raise ValueError('Grupo vacío, repetido o incompleto.')
        return ls
    def par(r,permitir_base=False):
        c=cs[r.hijo]; v=dict(r.valores_5); q=v.get(0); p=c.precio_0
        if q is None or p is None or set(v)-({0,1} if permitir_base else {0}) or (1 in v and v[1]!=q):
            raise ValueError('Datos económicos ausentes o adicionales.')
        return c,q,p
    def acu(k):
        total=D(0);items=[]
        for r in grupo(k):
            c,q,p=par(r,True); usados.add(r.hijo)
            if rs[r.hijo] or c.clase not in (5,6,7,8,9):raise ValueError('Auxiliar no representable.')
            pct=c.unidad in (b'%', '%')
            if pct:
                if red(q*100,2)!=total or abs(q*100-total)>D('0.000000001'):
                    raise ValueError('Base porcentual no conciliada.')
                cant=red(p,3); parcial=red(total*cant/100,2)
            else:
                if c.clase==9 or set(dict(r.valores_5))!={0} or abs(q-red(q,3))>D('0.000000001') or abs(p-red(p,2))>D('0.000000001'):
                    raise ValueError('Componente no representable.')
                cant=red(q,3); parcial=red(cant*red(p,2),2)
            total+=parcial;items.append(Componente(r.hijo,q,p,pct,cant,parcial))
        if total!=red(cs[k].precio_0,2):raise ValueError('ACU no conciliado.')
        acus[k]=tuple(items)
    def recorrer(k,ruta):
        if len(ruta)>=6:raise ValueError('Profundidad no contrastada.')
        total=D(0)
        for i,r in enumerate(grupo(k),1):
            c,q,p=par(r); h=r.hijo; sub=ruta+(i,)
            if h in visitados:raise ValueError('Jerarquía repetida o cíclica.')
            visitados.add(h);usados.add(h)
            if abs(q-red(q,3))>D('0.000000001') or abs(p-red(p,2))>D('0.000000001'):
                raise ValueError('Precisión no representable.')
            es=c.clase==4; pos=len(filas);filas.append(None)
            if es:
                if q!=1:raise ValueError('Cantidad de capítulo distinta de uno.')
                importe=recorrer(h,sub)
                if importe!=red(p,2):raise ValueError('Capítulo no conciliado.')
            elif c.clase==5:
                if rs[h]:acu(h)
                importe=red(red(q,3)*red(p,2),2)
            else:raise ValueError('Clase no representable.')
            filas[pos]=FilaSimple(sub,h,k,es,q,p,red(q,3),red(p,2),importe,'ordinal_o_fisico')
            total+=importe
        return total
    with localcontext() as ctx:
        ctx.prec=64; total=recorrer(raiz,())
        if total!=red(cs[raiz].precio_0,2):raise ValueError('Raíz no conciliada.')
    return PresupuestoSimple(raiz,total,total,tuple(filas),tuple(sorted(cs.keys()-usados))),acus


def proyectar_derribo(datos, *, raiz):
    i=leer_indice_conceptos(datos)
    if (i.familia,i.revision)!=(12,11):raise ValueError('Variante no contrastada.')
    return proyectar(leer_campos_conceptos(datos),leer_relaciones_modernas(datos,revision=True),raiz=raiz)
