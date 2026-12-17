# SPDX-License-Identifier: GPL-3.0-or-later
"""Proyección de cantidades para contraste del catálogo, no importación.

Reglas observadas en familias 10/12 del mismo catálogo. No asigna
significado general a los indicadores de capítulo ni modifica originales.
"""
from decimal import Decimal as D, ROUND_HALF_UP

_COLAS_CERO = {10: b'\x06\x00\x01\x12\x01\x00\x00',
               12: b'\x06\x00\x01\x0c\x01\x00\x45\x01\x31\x00\x00'}


def _r3(v):
    return v.quantize(D('0.0000000001'), rounding=ROUND_HALF_UP).quantize(
        D('0.001'), rounding=ROUND_HALF_UP)


def cantidad_contraste(familia, padre, hijo, relacion, cola):
    """Devuelve cantidad equivalente observada, o None si no contrastada."""
    if familia not in _COLAS_CERO:
        raise ValueError('Familia no contrastada.')
    q = dict(relacion.valores_5).get(0)
    if hijo.clase == 9:
        if q is None or hijo.precio_0 is None:
            return None
        return D(0) if _r3(q) == 0 else _r3(hijo.precio_0 / 100)
    if padre.clase == hijo.clase == 4:
        if q == 1 and cola == _COLAS_CERO[familia]:
            return D(0)
        if q is None:
            return D(1) if cola == b'\0' else None
    return _r3(q) if q is not None else None
