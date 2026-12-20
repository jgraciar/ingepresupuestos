# SPDX-License-Identifier: GPL-3.0-or-later
"""Contraste documental de factores, cantidades y auxiliares porcentuales PZH.

El orden de la base porcentual procede del BC3, no del índice físico PZH.
La función no transforma datos nativos, ni autoriza su importación.
"""
from collections import Counter, defaultdict
from dataclasses import dataclass
from decimal import Decimal as D, InvalidOperation, ROUND_HALF_UP, localcontext
import hashlib
from core.lector_cyp import FormatoCYPInvalido
from core.relaciones_pzh import auditar_relaciones_pzh
from core.importes_certificados_pzh import auditar_conceptos_economicos_pzh


@dataclass(frozen=True)
class RelacionFactorContrastada:
    padre: bytes
    hijo: bytes
    factor_nativo: D | None
    factor_bc3: D
    cantidad_nativa: D | None
    cantidad_bc3: D
    base_porcentual: D | None
    estado: str


def _descomposiciones(bc3):
    if (not isinstance(bc3, bytes) or len(bc3)>256*1024*1024
            or not bc3.lstrip(b'\xef\xbb\xbf \r\n').startswith(b'~V|')):
        raise FormatoCYPInvalido('BC3 de contraste fuera de alcance.')
    grupos = {}
    for linea in bc3.splitlines():
        if not linea.startswith(b'~D|'):
            continue
        p = linea.split(b'|')
        if len(p)<4:
            raise FormatoCYPInvalido('Registro D incompleto.')
        padre = p[1].rstrip(b'#')
        if not padre or padre in grupos:
            raise FormatoCYPInvalido('Descomposición BC3 duplicada o vacía.')
        c = p[2].removesuffix(b'\\').split(b'\\')
        if not c or len(c)%3:
            raise FormatoCYPInvalido('Descomposición BC3 no contrastada.')
        filas = []
        try:
            for k,f,q in zip(c[::3],c[1::3],c[2::3]):
                k=k.rstrip(b'#')
                if not k or len(f)>64 or len(q)>64:raise ValueError
                factor,cantidad=D(f.decode('ascii')),D(q.decode('ascii'))
                if any(not v.is_finite() or abs(v)>D('1e15') for v in (factor,cantidad)):raise ValueError
                filas.append((k,factor,cantidad))
        except (ValueError,InvalidOperation) as e:
            raise FormatoCYPInvalido('Factor o cantidad BC3 no contrastados.') from e
        grupos[padre]=tuple(filas)
    if not grupos:raise FormatoCYPInvalido('BC3 sin descomposiciones.')
    return grupos


def _red(v, decimales):
    return v.quantize(D(1).scaleb(-decimales), rounding=ROUND_HALF_UP)


def contrastar_factores_y_cantidades(conceptos, relaciones, bc3, *, decimales_cantidad_bc3=None):
    if decimales_cantidad_bc3 is not None and (type(decimales_cantidad_bc3) is not int or not 0<=decimales_cantidad_bc3<=8):
        raise FormatoCYPInvalido('Precisión de intercambio no contrastada.')
    frecuencias=Counter(c.codigo for c in conceptos)
    cs={c.codigo:c for c in conceptos if frecuencias[c.codigo]==1}
    por_padre=defaultdict(list)
    for r in relaciones:por_padre[r.padre].append(r)
    referencia=_descomposiciones(bc3)
    estados=Counter()
    resultado=[]
    padres_no_conciliados=[]
    with localcontext() as ctx:
        ctx.prec=64
        for padre,rs in sorted(por_padre.items()):
            ref=referencia.get(padre)
            nr={r.hijo:r for r in rs}
            if (padre not in cs or ref is None or len(nr)!=len(rs) or len(ref)!=len(nr)
                    or len({k for k,_,_ in ref})!=len(ref) or set(nr)!={k for k,_,_ in ref}
                    or any(k not in cs for k in nr)):
                estados['grupo_no_conciliado']+=len(rs)
                padres_no_conciliados.append(padre)
                continue
            base=D(0)
            base_valida=True
            for hijo,fext,qext in ref:
                r=nr[hijo];c=cs[hijo]
                f=r.campos.get(13);q=r.cantidad_presupuesto
                factor=f if f is not None else D(1)
                base_pct=None
                if factor!=fext or q is None:
                    estado='discrepancia'
                elif hijo.startswith(b'%') and c.unidad==b'%':
                    # En esta variante el BC3 codifica la tasa (p/100) y
                    # el nativo, la base precedente/100. No asimilar ambas
                    # a una cantidad ordinaria aunque las cifras coincidan.
                    if (base_valida and factor==1 and c.precio is not None
                            and qext==c.precio/100 and _red(q,4)==_red(base/100,4)):
                        estado='porcentaje_base_precedente_conciliada'
                        base_pct=base
                    else:estado='porcentaje_no_conciliado'
                elif q==qext:
                    estado='conciliado'
                elif (decimales_cantidad_bc3 is not None
                      and _red(q,decimales_cantidad_bc3)==qext):
                    estado='cantidad_redondeada_bc3'
                else:estado='discrepancia'
                estados[estado]+=1
                resultado.append(RelacionFactorContrastada(padre,hijo,f,fext,q,qext,base_pct,estado))
                if (estado not in ('conciliado','cantidad_redondeada_bc3','porcentaje_base_precedente_conciliada')
                        or c.precio is None):
                    base_valida=False
                elif base_valida:
                    base+=_red(factor*q*c.precio,2)
    return {'estados':dict(estados),'relaciones':tuple(resultado),
            'grupos_nativos':len(por_padre),'grupos_bc3':len(referencia),
            'padres_no_conciliados':tuple(padres_no_conciliados),
            'padres_solo_bc3':tuple(sorted(set(referencia)-set(por_padre))),
            'importacion_autorizada':False}


def contrastar_factor_pzh(datos,bc3,*,decimales_cantidad_bc3=None):
    resultado=contrastar_factores_y_cantidades(
        auditar_conceptos_economicos_pzh(datos),
        tuple(r.relacion for r in auditar_relaciones_pzh(datos)),bc3,
        decimales_cantidad_bc3=decimales_cantidad_bc3)
    return {'sha256_pzh':hashlib.sha256(datos).hexdigest(),
            'sha256_bc3':hashlib.sha256(bc3).hexdigest(),**resultado}
