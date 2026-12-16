# SPDX-License-Identifier: GPL-3.0-or-later
"""Interpretación económica de relaciones V8 y conciliación de parciales.

No altera los precios originales. Para porcentajes de tipo 9 con unidad %,
el valor de relación es el importe correspondiente al uno por ciento de
la base seleccionada, no el rendimiento. La tasa se almacena en el concepto.
"""
from dataclasses import dataclass
from decimal import Decimal, ROUND_HALF_UP, localcontext
from core.lector_cyp import FormatoCYPInvalido


@dataclass(frozen=True)
class ParcialV8:
    rendimiento: Decimal
    base_porcentaje: Decimal | None
    tasa_porcentaje: Decimal | None
    importe_sin_redondear: Decimal
    importe_redondeado: Decimal


@dataclass(frozen=True)
class ConciliacionV8:
    precio_original: Decimal
    suma_parciales: Decimal
    suma_sin_redondear: Decimal
    diferencia: Decimal
    coincide: bool


def _decimal(x):
    if not isinstance(x, Decimal) or not x.is_finite() or abs(x) > Decimal("1e15"):
        raise FormatoCYPInvalido("Valor económico fuera de alcance.")
    return x


def calcular_parcial(relacion, hijo, *, decimales=2):
    if type(decimales) is not int or not 0 <= decimales <= 8:
        raise FormatoCYPInvalido("Precisión monetaria no contrastada.")
    if relacion.hijo != hijo.codigo or relacion.bytes_adicionales:
        raise FormatoCYPInvalido("Relación o concepto incompatible.")
    valor = _decimal(relacion.valor_explicito)
    precio = _decimal(hijo.precio)
    q = Decimal(1).scaleb(-decimales)
    with localcontext() as ctx:
        ctx.prec = 60
        if relacion.clase == "porcentaje_pendiente":
            if hijo.tipo != 9 or hijo.unidad != "%" or b"%" not in hijo.codigo:
                raise FormatoCYPInvalido("Tipo porcentual no corroborado.")
            # Se preserva la base implícita de la relación. No se presupone
            # que el porcentaje se aplique a todos los recursos del padre.
            tasa = precio
            base = valor * 100
            rendimiento = tasa / 100
            importe = valor * tasa
        elif relacion.clase == "rendimiento":
            if hijo.tipo == 9 or hijo.unidad == "%" or b"%" in hijo.codigo:
                raise FormatoCYPInvalido("Porcentaje sin clasificación inequívoca.")
            tasa = base = None
            rendimiento = valor
            importe = precio * rendimiento
        else:
            raise FormatoCYPInvalido("Relación sin semántica económica confirmada.")
        return ParcialV8(rendimiento, base, tasa, importe,
                         importe.quantize(q, rounding=ROUND_HALF_UP))


def conciliar_precio(padre, relaciones, conceptos, *, decimales=2):
    """Compara con suma de parciales redondeados, sin reemplazar el precio."""
    if type(decimales) is not int or not 0 <= decimales <= 8:
        raise FormatoCYPInvalido("Precisión monetaria no contrastada.")
    original = _decimal(padre.precio)
    if not relaciones:
        raise FormatoCYPInvalido("Descomposición ausente.")
    vistos = set()
    with localcontext() as ctx:
        ctx.prec = 60
        total = bruto = Decimal(0)
        for r in relaciones:
            clave = (r.hijo, r.ocurrencia)
            if r.padre != padre.codigo or clave in vistos or r.hijo == padre.codigo:
                raise FormatoCYPInvalido("Relación duplicada, circular o ajena.")
            vistos.add(clave)
            if r.hijo not in conceptos:
                raise FormatoCYPInvalido("Concepto dependiente ausente.")
            p = calcular_parcial(r, conceptos[r.hijo], decimales=decimales)
            total += p.importe_redondeado
            bruto += p.importe_sin_redondear
        q = Decimal(1).scaleb(-decimales)
        diferencia = total - original.quantize(q, rounding=ROUND_HALF_UP)
        return ConciliacionV8(original, total, bruto, diferencia, diferencia == 0)
