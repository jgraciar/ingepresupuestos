# SPDX-License-Identifier: GPL-3.0-or-later
"""Lectura estructural de GENCAB de 1104 bytes, variante MEN250897.

Los seis valores se conservan en su orden original. La interpretación
económica y de las posiciones de precisión debe corroborarse con exportaciones
de la misma obra antes de utilizarlos en una importación.
"""
from dataclasses import dataclass
from decimal import Decimal
import math
import struct
from core.contenedor_cfb import CFBInvalido
from core.compresion_men import descomprimir_men


@dataclass(frozen=True)
class CabeceraMEN:
    indicador: int
    precisiones: tuple[int, ...]
    coeficientes: tuple[Decimal, ...]
    registro: bytes
    original: bytes
    importacion_autorizada: bool = False


def leer_cabecera_men(datos: bytes):
    if not isinstance(datos, bytes) or len(datos) < 15:
        raise CFBInvalido('Cabecera GENCAB truncada.')
    indicador, longitud = struct.unpack_from('<2I', datos)
    if longitud != 1104:
        raise CFBInvalido('Tamaño GENCAB no contrastado.')
    b = descomprimir_men(datos[8:], longitud)
    if b[:12] != b'MEN250897\0\0\0':
        raise CFBInvalido('Versión GENCAB no contrastada.')
    precisiones = struct.unpack_from('<8I', b, 960)
    if any(n > 12 for n in precisiones):
        raise CFBInvalido('Precisión GENCAB fuera de alcance.')
    valores = struct.unpack_from('<6d', b, 1008)
    if any(not math.isfinite(x) or abs(x) > 10**9 for x in valores):
        raise CFBInvalido('Coeficiente GENCAB fuera de alcance.')
    return CabeceraMEN(indicador, precisiones, tuple(Decimal(str(x)) for x in valores),
                       b, datos)
