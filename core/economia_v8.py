# SPDX-License-Identifier: GPL-3.0-or-later
"""Lectura parcial de campos económicos de la tabla C de la versión 8.

Solo admite registros locales de la variante contrastada. Las continuaciones,
los indicadores desconocidos y los precios ausentes quedan pendientes.
No convierte el catálogo ni atribuye un precio cero a un campo ausente.
"""
from collections import Counter, defaultdict
from dataclasses import dataclass
from decimal import Decimal
import math
import struct
from types import MappingProxyType

from core.lector_cyp import FormatoCYPInvalido
from core.lector_tablas_v8 import inspeccionar_tabla
from core.indice_parcial_v8 import _codigo


@dataclass(frozen=True)
class ConceptoV8:
    codigo: bytes
    unidad: str
    resumen: str
    precio: Decimal


@dataclass(frozen=True)
class LecturaEconomicaV8:
    conceptos: object
    pendientes: object
    indicadores_pendientes: object
    paginas_datos_pendientes: int


def _registro_local(p, slot):
    n = struct.unpack_from("<H", p, 10)[0]
    if not 0 <= slot < n <= 240:
        raise FormatoCYPInvalido("Índice de registro fuera de rango.")
    a = struct.unpack_from("<H", p, 510-slot*2)[0]
    b = struct.unpack_from("<H", p, 508-slot*2)[0]
    if not 12 <= a < b <= 512-2*(n+1) or b-a < 6:
        raise FormatoCYPInvalido("Límites de registro incoherentes.")
    if p[a:a+4] != b"\xff"*4:
        raise FormatoCYPInvalido("Registro con continuación no interpretada.")
    return p[a+4:b-2]


def _campos(codigo, r):
    if r[:1] != b"\x01" or r[3:4] != b"\x02" or r[5:6] != b"\x04":
        raise FormatoCYPInvalido("Prefijo económico desconocido.")

    def cadena(pos):
        try:
            fin = r.index(0, pos)
            return r[pos:fin].decode("cp1252"), fin+1
        except (ValueError, UnicodeError) as e:
            raise FormatoCYPInvalido("Cadena incompleta o no válida.") from e

    _, pos = cadena(6)
    unidad = resumen = ""
    if r[pos:pos+1] == b"\x05":
        unidad, pos = cadena(pos+1)
    if r[pos:pos+1] == b"\x06":
        resumen, pos = cadena(pos+1)
    if r[pos:pos+1] != b"\x08":
        raise FormatoCYPInvalido("Campo auxiliar no contrastado.")
    pos += 3
    if r[pos:pos+1] != b"\x09":
        raise FormatoCYPInvalido("Precio explícito no localizado.")
    if pos+9 > len(r):
        raise FormatoCYPInvalido("Precio truncado.")
    precio = struct.unpack_from("<d", r, pos+1)[0]
    if not math.isfinite(precio):
        raise FormatoCYPInvalido("Precio no finito.")
    return ConceptoV8(codigo, unidad, resumen, Decimal(str(precio)))


def leer_economia_v8(datos):
    info = inspeccionar_tabla(datos[:26], len(datos), "C")
    if info.bytes_pagina != 512 or info.campos_cabecera != (1, 13, 19):
        raise FormatoCYPInvalido("Variante económica no contrastada.")
    paginas = defaultdict(list)
    referencias = defaultdict(set)
    indicadores = Counter()
    pendientes = {}
    paginas_pendientes = 0
    for inicio in range(0, len(datos), 512):
        p = datos[inicio:inicio+512]
        if p[:2] == b"\x00V":
            paginas[struct.unpack_from("<H", p, 2)[0]].append(p)
        elif p[:2] == b"\x00D":
            control, variante = struct.unpack_from("<HH", p, 4)
            n = control & 0x0fff
            if control & 0xf000 != 0x8000 or variante != 1 or not 1 <= n <= 26:
                paginas_pendientes += 1
                continue
            for j in range(n):
                pos = 8+j*19
                codigo = _codigo(p[pos:pos+13])
                indicador = struct.unpack_from("<H", p, pos+17)[0]
                if indicador != 1:
                    indicadores[indicador] += 1
                    continue
                if p[pos+13] != 0:
                    pendientes[codigo] = "Variante de referencia desconocida."
                    continue
                pagina = struct.unpack_from("<H", p, pos+14)[0]
                slot = p[pos+16]
                referencias[codigo].add((pagina, slot))
    conceptos = {}
    for codigo, refs in referencias.items():
        if codigo in pendientes:
            continue
        if len(refs) != 1:
            pendientes[codigo] = "Referencias ambiguas."
            continue
        pagina, slot = next(iter(refs))
        if len(paginas[pagina]) != 1:
            pendientes[codigo] = "Página ausente o duplicada."
            continue
        try:
            conceptos[codigo] = _campos(codigo, _registro_local(paginas[pagina][0], slot))
        except FormatoCYPInvalido as e:
            pendientes[codigo] = str(e)
    return LecturaEconomicaV8(MappingProxyType(conceptos), MappingProxyType(pendientes),
                             MappingProxyType(dict(indicadores)), paginas_pendientes)
