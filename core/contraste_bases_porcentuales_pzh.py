# SPDX-License-Identifier: GPL-3.0-or-later
"""Auditoría de bases porcentuales PZH por máscara y precisión documental.

Variante observada: clase 9 y un signo %, cuyo prefijo selecciona las
líneas anteriores del BC3, incluidas otras líneas porcentuales. La tasa
BC3 es el precio del concepto dividido por 100; la cantidad PZH es la
base dividida por 100. No modifica ni autoriza la importación editable.
"""
from collections import Counter, defaultdict
from dataclasses import dataclass
from decimal import Decimal as D, localcontext
import hashlib
import math

from core.contraste_factor_pzh import _descomposiciones, _red
from core.contraste_precios_pzh import _conceptos_bc3
from core.importes_certificados_pzh import auditar_conceptos_economicos_pzh
from core.relaciones_pzh import auditar_relaciones_pzh
from core.lector_cyp import FormatoCYPInvalido


@dataclass(frozen=True)
class ParcialContrastadoPZH:
    padre: bytes
    hijo: bytes
    cantidad_nativa: D | None
    cantidad_bc3: D
    precio_nativo: D | None
    precio_bc3: D | None
    mascara: bytes | None
    base: D | None
    cantidad_hipotesis: D | None
    parcial_hipotesis: D | None
    estado: str
    condiciones: tuple[str, ...] = ()


@dataclass(frozen=True)
class DescomposicionContrastadaPZH:
    padre: bytes
    precio_nativo: D | None
    precio_bc3: D | None
    total_hipotesis: D | None
    estado: str
    condiciones: tuple[str, ...] = ()


def _igual_ieee(a, b):
    # La base calculada es exacta a céntimos. Solo se permite el ruido
    # de representación del double nativo, no un redondeo a 4 decimales.
    if a==b:return True
    tol=min(D('0.000001'),D(str(8*max(math.ulp(float(a)),math.ulp(float(b))))))
    return abs(a-b)<=tol


def _precio(c, externo):
    p=c.precio
    if externo is None:return None, ()
    if p is None:
        if externo==0:return D(0), ('precio_nativo_ausente_bc3_cero',)
        return None, ()
    if _red(p,2)!=_red(externo,2):return None, ()
    return _red(p,2), ()


def contrastar_bases_porcentuales(conceptos, relaciones, bc3, *, decimales_cantidad=3):
    """Contrasta sin rellenar ausencias ni escoger precisiones por fila.

    El resultado identifica qué bases dependen de ausencias frente a cero
    del BC3. La coincidencia condicional no es una cantidad nativa leída.
    Un grupo ambiguo, una tasa incorrecta o una línea previa no corroborada
    bloquean las bases a las que afecta. El orden es el del intercambio.
    """
    if type(decimales_cantidad) is not int or not 0<=decimales_cantidad<=8:
        raise FormatoCYPInvalido('Precisión de cantidad no contrastada.')
    ids=Counter(c.codigo for c in conceptos)
    cs={c.codigo:c for c in conceptos if ids[c.codigo]==1}
    por_padre=defaultdict(list)
    for r in relaciones:por_padre[r.padre].append(r)
    ref_d=_descomposiciones(bc3)
    ref_c=_conceptos_bc3(bc3)
    parciales=[]; grupos=[]; estados=Counter(); estados_grupo=Counter()
    pendientes=[]; orden_distinto=0
    def identidad(k):
        return k in cs and k in ref_c and ref_c[k][:2]==(cs[k].unidad or b'',cs[k].resumen or b'')
    with localcontext() as ctx:
        ctx.prec=64
        for padre,rs in sorted(por_padre.items()):
            ref=ref_d.get(padre)
            nr={r.hijo:r for r in rs}
            if (not identidad(padre) or ref is None or len(nr)!=len(rs)
                    or len(ref)!=len(nr) or len({k for k,_,_ in ref})!=len(ref)
                    or set(nr)!={k for k,_,_ in ref} or not all(identidad(k) for k in nr)):
                estados['grupo_no_univoco']+=len(rs)
                estados_grupo['grupo_no_univoco']+=1
                pendientes.append(padre)
                continue
            if [r.hijo for r in sorted(rs,key=lambda r:r.orden)]!=[k for k,_,_ in ref]:
                orden_distinto+=1
            prev=[]
            for hijo,fext,qext in ref:
                r=nr[hijo]; c=cs[hijo]
                qn=r.cantidad_presupuesto; pn=c.precio; pb=ref_c[hijo][2]
                f=r.campos.get(13,D(1))
                p,cond_precio=_precio(c,pb)
                cond=set(cond_precio)
                mascara=None; base=None; cantidad=None; parcial=None
                # Clase 9 sola no implica porcentaje: también hay ajustes
                # monetarios ordinarios. Exigir un único signo y la tasa.
                porcentaje=b'%' in hijo
                if porcentaje:mascara=hijo.split(b'%',1)[0]
                if f!=1 or fext!=1:
                    estado='factor_no_contrastado'
                elif p is None:
                    estado='precio_no_conciliado'
                elif porcentaje:
                    if (hijo.count(b'%')!=1 or dict(c.campos_previos).get(2)!=b'\x09'
                            or pn is None or pb is None or qext!=pn/100 or qext!=pb/100):
                        estado='tasa_o_naturaleza_no_conciliada'
                    else:
                        filas=[x for x in prev if x.hijo.startswith(mascara)]
                        if any(x.parcial_hipotesis is None for x in filas):
                            estado='base_incompleta'
                        else:
                            base=sum((x.parcial_hipotesis for x in filas),D(0))
                            for x in filas:cond.update(x.condiciones)
                            esperado=base/100
                            if qn is None and base==0:
                                estado='porcentaje_base_cero_cantidad_ausente'
                                cond.add('cantidad_porcentual_ausente_base_cero')
                                cantidad=esperado
                            elif qn is not None and _igual_ieee(qn,esperado):
                                estado='porcentaje_base_conciliada'
                                # Se usa el cociente exacto para evitar que
                                # el ruido binario altere un redondeo en empate.
                                cantidad=esperado
                            else:estado='porcentaje_base_no_conciliada'
                elif qn is None:
                    if qext==0:
                        estado='cantidad_ausente_bc3_cero'
                        cond.add('cantidad_nativa_ausente_bc3_cero')
                        cantidad=D(0)
                    else:estado='cantidad_no_conciliada'
                elif (qn==qext or _red(qn,decimales_cantidad)==qext) and _red(qext,decimales_cantidad)==qext:
                    estado='cantidad_conciliada' if qn==qext else 'cantidad_redondeada_conciliada'
                    cantidad=qext
                else:estado='cantidad_no_conciliada'
                if cantidad is not None:
                    parcial=_red(_red(cantidad,decimales_cantidad)*p,2)
                x=ParcialContrastadoPZH(padre,hijo,qn,qext,pn,pb,mascara,base,
                                       cantidad,parcial,estado,tuple(sorted(cond)))
                prev.append(x);parciales.append(x);estados[estado]+=1
            c=cs[padre];pb=ref_c[padre][2];p,cond_padre=_precio(c,pb)
            condiciones=set(cond_padre)
            for x in prev:condiciones.update(x.condiciones)
            if any(x.parcial_hipotesis is None for x in prev):
                total=None;estado='descomposicion_incompleta'
            else:
                total=sum((x.parcial_hipotesis for x in prev),D(0))
                if p is None:estado='precio_padre_no_conciliado'
                elif total!=p:estado='precio_padre_distinto_de_suma'
                elif condiciones:estado='conciliada_condicionada'
                else:estado='conciliada'
            grupos.append(DescomposicionContrastadaPZH(padre,c.precio,pb,total,estado,
                                                      tuple(sorted(condiciones))))
            estados_grupo[estado]+=1
    return {'decimales_cantidad':decimales_cantidad,
            'estados_relaciones':dict(estados),'estados_grupos':dict(estados_grupo),
            'relaciones':tuple(parciales),'grupos':tuple(grupos),
            'grupos_nativos':len(por_padre),'grupos_bc3':len(ref_d),
            'grupos_no_univocos':tuple(pendientes),
            'grupos_solo_bc3':tuple(sorted(set(ref_d)-set(por_padre))),
            'grupos_orden_distinto':orden_distinto,'importacion_autorizada':False}


def contrastar_bases_porcentuales_pzh(datos,bc3,*,decimales_cantidad=3):
    r=contrastar_bases_porcentuales(
        auditar_conceptos_economicos_pzh(datos),
        tuple(a.relacion for a in auditar_relaciones_pzh(datos)),
        bc3,decimales_cantidad=decimales_cantidad)
    return {'sha256_pzh':hashlib.sha256(datos).hexdigest(),
            'sha256_bc3':hashlib.sha256(bc3).hexdigest(),**r}
