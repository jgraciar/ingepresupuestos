# SPDX-License-Identifier: GPL-3.0-or-later
"""Contraste de importes certificados a partir de precios y mediciones PZH.

Los precios son los declarados en la tabla de conceptos. Los importes
a origen se redondean por relación capítulo-partida, no por línea de
medición. El importe del periodo se obtiene por diferencia de acumulados.
No se reconstruyen precios históricos ni se interpreta el pie contractual.
"""
from collections import defaultdict
from dataclasses import dataclass
from decimal import Decimal as D, ROUND_HALF_UP, localcontext
import struct
import math
from types import MappingProxyType
from core.lector_cyp import FormatoCYPInvalido
from core.mediciones_pzh import leer_certificaciones_pzh


@dataclass(frozen=True)
class ConceptoEconomicoPZH:
    identificador: int
    codigo: bytes
    unidad: bytes | None
    resumen: bytes | None
    precio: D | None
    campos_previos: tuple[tuple[int, bytes], ...]


def _prefijo_economico_pzh(r,identidad,*,auditoria=False):
    j=13
    precio=None
    campos={}
    while j<len(r):
        t=r[j];j+=1
        if t in campos:
            raise FormatoCYPInvalido("Campo anterior al precio duplicado.")
        inicio=j
        if t==9:
            if j+8>len(r):
                raise FormatoCYPInvalido("Precio truncado.")
            v=struct.unpack_from("<d",r,j)[0]
            if not math.isfinite(v) or abs(v)>1e15:
                raise FormatoCYPInvalido("Precio no finito o fuera de alcance.")
            precio=D(str(v))
            break
        if t in (3,4,5,6,7):
            z=r.find(b"\x00",j)
            if z<0:
                raise FormatoCYPInvalido("Campo textual truncado.")
            campos[t]=r[j:z];j=z+1
            continue
        if t in (1,8):
            j+=2
        elif t in (2,14,15,16,17,18):
            j+=1
        elif auditoria and t in (42,43):
            # Par de campos de ocho bytes observado en conceptos sin
            # campo de precio 9. Se conservan, jamás se usan como precio.
            if t==42 and (j+17>len(r) or r[j+8]!=43):
                raise FormatoCYPInvalido("Par de campos opacos no contrastado.")
            if t==43 and 42 not in campos:
                raise FormatoCYPInvalido("Campo opaco sin su pareja.")
            j+=8
        elif t in (10,12,26,32,33,37,38,52,53,55,66):
            j+=8
        elif t==58:
            if j>=len(r):
                raise FormatoCYPInvalido("Indicador final truncado.")
            campos[t]=r[j:]
            break
        elif t==61 and r[j:]==b"\x02":
            # Patrón terminal observado en conceptos sin precio. Conservar
            # los bytes y la ausencia, nunca sustituir por precio cero.
            campos[t]=r[j:]
            break
        else:
            raise FormatoCYPInvalido("Campo anterior al precio no interpretado.")
        if j>len(r):
            raise FormatoCYPInvalido("Campo de concepto truncado.")
        campos[t]=r[inicio:j]
    return ConceptoEconomicoPZH(identidad.identificador,identidad.codigo,
        campos.get(5),campos.get(6),precio,tuple(campos.items()))


def leer_conceptos_economicos_pzh(datos):
    """Lee por identidad física; los códigos truncados pueden repetirse.

    Los campos adicionales observados se conservan como bytes. Los
    registros sin precio mantienen None. No autoriza relaciones ambiguas.
    """
    return _leer_conceptos_economicos_pzh(datos)


def auditar_conceptos_economicos_pzh(datos):
    """Amplía solo la lectura de campos opacos conocidos, sin importarlos."""
    return _leer_conceptos_economicos_pzh(datos,auditoria=True)


def _leer_conceptos_economicos_pzh(datos,*,auditoria=False):
    from core.auditoria_estructura_pzh import leer_identidades_pzh
    conceptos=[]
    for c in leer_identidades_pzh(datos):
        longitud=struct.unpack_from("<I",datos,c.offset)[0]
        conceptos.append(_prefijo_economico_pzh(datos[c.offset+8:c.offset+8+longitud],c,auditoria=auditoria))
    return tuple(conceptos)


def leer_precios_pzh(datos):
    precios={}
    for i,c in enumerate(leer_conceptos_economicos_pzh(datos)):
        if c.identificador!=i or c.codigo in precios:
            raise FormatoCYPInvalido("Código o identidad de concepto no contrastado.")
        precios[c.codigo]=c.precio
    return MappingProxyType(precios)


def resumir_certificaciones(lineas,precios,*,decimales_parcial=None):
    if decimales_parcial is not None and (type(decimales_parcial) is not int or not 0<=decimales_parcial<=8):
        raise FormatoCYPInvalido("Precisión de medición no contrastada.")
    por_fase=defaultdict(lambda:defaultdict(D))
    for m in lineas:
        por_fase[m.fase]
        q=m.parcial
        if q is None:
            continue
        precio=precios.get(m.hijo)
        if precio is None or not isinstance(precio,D) or not precio.is_finite():
            raise FormatoCYPInvalido("Medición certificada sin precio contrastado.")
        if decimales_parcial is not None:
            q=q.quantize(D(1).scaleb(-decimales_parcial),rounding=ROUND_HALF_UP)
        por_fase[m.fase][m.padre,m.hijo]+=q
    if not por_fase:
        return ()
    cantidades=defaultdict(D)
    resultado=[]
    anterior=D(0)
    with localcontext() as ctx:
        ctx.prec=60
        for fase in range(1,max(por_fase)+1):
            for k,q in por_fase.get(fase,{}).items():
                cantidades[k]+=q
            total=sum((q*precios[h]).quantize(D(".01"),rounding=ROUND_HALF_UP)
                      for (_,h),q in cantidades.items())
            total=D(total).quantize(D(".01"))
            resultado.append((fase,total,anterior,total-anterior))
            anterior=total
    return tuple(resultado)


def auditar_importes_certificados_pzh(datos,*,decimales_parcial=None):
    return resumir_certificaciones(leer_certificaciones_pzh(datos),leer_precios_pzh(datos),
                                   decimales_parcial=decimales_parcial)
