# SPDX-License-Identifier: GPL-3.0-or-later
"""Estimación contractual: importes declarados sin IVA, no inferidos del PEM."""
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP

CONCEPTOS = (
    ("base", "Importe inicial sin IVA"),
    ("opciones", "Opciones eventuales"),
    ("prorrogas", "Prórrogas previstas"),
    ("modificaciones", "Modificaciones previstas al alza"),
    ("primas", "Primas y pagos a candidatos o licitadores"),
    ("suministros", "Suministros y servicios necesarios puestos a disposición"),
)

def calcular(importes, decimales=2):
    """Desglose de cantidades adicionales no incluidas en la base.
    No certifica la suficiencia jurídica de las cantidades declaradas.
    """
    if type(decimales) is not int or not 0 <= decimales <= 6:
        raise ValueError("Precisión monetaria no válida")
    claves = {k for k, _ in CONCEPTOS}
    if set(importes) != claves:
        raise ValueError("Declare todos los conceptos, incluso los de importe cero")
    unidad = Decimal(1).scaleb(-decimales)
    filas = []
    for clave, titulo in CONCEPTOS:
        try:
            if isinstance(importes[clave], bool):
                raise ValueError("Importe no válido")
            valor = Decimal(str(importes[clave]))
            if not valor.is_finite() or valor < 0:
                raise ValueError("Importe no válido")
            valor = valor.quantize(unidad, rounding=ROUND_HALF_UP)
        except (InvalidOperation, TypeError, ValueError) as exc:
            raise ValueError("Importe no válido: " + titulo) from exc
        filas.append((clave, titulo, valor))
    return filas, sum((v for _, _, v in filas), Decimal(0))
