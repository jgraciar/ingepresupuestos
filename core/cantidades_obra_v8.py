# SPDX-License-Identifier: GPL-3.0-or-later
"""Cantidades de obra V8 contrastadas con un BC3 y el total nativo.

Se conserva la identidad literal de los códigos, incluidos espacios
iniciales y diferencias de mayúsculas. El campo 14 es la cantidad de
presupuesto; el campo 15 es la segunda cantidad acumulada observada.
Los campos 16-18 no se interpretan como fases de certificación.
"""
from dataclasses import dataclass
from decimal import Decimal as D, ROUND_HALF_UP, localcontext
import math
import struct
from types import MappingProxyType
from core.lector_cyp import FormatoCYPInvalido


@dataclass(frozen=True)
class CantidadesObraV8:
    indicador: int | None
    presupuesto: D | None
    acumulado: D | None
    campos_adicionales: object


def interpretar_cantidades_obra(datos):
    if not isinstance(datos, bytes):
        raise FormatoCYPInvalido("Registro de obra no válido.")
    campos={}
    pos=0
    while pos<len(datos):
        tag=datos[pos]
        pos+=1
        if tag in campos:
            raise FormatoCYPInvalido("Campo de relación repetido.")
        if tag==1:
            if pos+2>len(datos):
                raise FormatoCYPInvalido("Indicador de relación truncado.")
            campos[tag]=struct.unpack_from("<H",datos,pos)[0]
            pos+=2
        elif 14<=tag<=18:
            if pos+8>len(datos):
                raise FormatoCYPInvalido("Cantidad de relación truncada.")
            n=struct.unpack_from("<d",datos,pos)[0]
            if not math.isfinite(n) or abs(n)>1e15:
                raise FormatoCYPInvalido("Cantidad de relación fuera de alcance.")
            campos[tag]=D(str(n))
            pos+=8
        else:
            raise FormatoCYPInvalido("Campo de relación de obra no interpretado.")
    return CantidadesObraV8(campos.get(1),campos.get(14),campos.get(15),
                            MappingProxyType({k:v for k,v in campos.items() if k>=16}))


def conciliar_cantidades_obra(relaciones, precios, *, acumulado=False):
    """Suma relaciones de partidas finales seleccionadas por el llamante.

    No suma capítulos y descompuestos dos veces. Una cantidad ausente
    equivale a cero para esta suma, pero se conserva como None en el modelo.
    Exige precio explícito para toda cantidad no nula.
    """
    total=D(0)
    with localcontext() as ctx:
        ctx.prec=60
        for clave,r in relaciones.items():
            q=r.acumulado if acumulado else r.presupuesto
            if not q:
                continue
            p=precios.get(clave[1])
            if not isinstance(p,D) or not p.is_finite() or abs(p)>D("1e15"):
                raise FormatoCYPInvalido("Cantidad de obra sin precio contrastado.")
            total+=(q*p).quantize(D(".01"),rounding=ROUND_HALF_UP)
    return total
