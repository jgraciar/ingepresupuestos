# SPDX-License-Identifier: GPL-3.0-or-later
"""Lectura parcial de índices de conceptos (C) y relaciones (R) en PT8.

Solo interpreta la variante de página contrastada (campo de control cero).
Las demás páginas quedan contabilizadas, sin deducir precios ni coeficientes.
"""
from dataclasses import dataclass
import re
import struct
from core.lector_cyp import FormatoCYPInvalido
from core.lector_tablas_v8 import inspeccionar_tabla

_CODIGO = re.compile(rb"[A-Za-z0-9_.%+-]{1,15}")


@dataclass(frozen=True)
class IndiceParcialV8:
    tabla: str
    claves: tuple
    paginas_leidas: int
    paginas_pendientes: int
    duplicados: int


def _codigo(b):
    clave = b.rstrip(b" ")
    if not _CODIGO.fullmatch(clave):
        raise FormatoCYPInvalido("Clave de índice no contrastada.")
    return clave


def leer_indice_parcial(datos, tabla):
    """Recibe una tabla completa de 512 bytes/página; no modifica el origen."""
    if tabla not in ("C", "R"):
        raise FormatoCYPInvalido("Tabla sin esquema contrastado.")
    info = inspeccionar_tabla(datos[:26], len(datos), tabla)
    esquema = (1, 13, 19) if tabla == "C" else (3, 28, 50)
    # C y R tienen cabeceras distintas: se verifica la variante observada.
    if info.bytes_pagina != 512 or info.campos_cabecera != esquema:
        raise FormatoCYPInvalido("Variante de índice no contrastada.")
    marca, ancho, maximo = (b"\x00\x80", 21, 12) if tabla == "C" else (b"\x00\x82", 36, 7)
    claves = set()
    leidas = pendientes = duplicados = 0
    for inicio in range(0, len(datos), 512):
        p = datos[inicio:inicio+512]
        if p[:2] != marca:
            continue
        control, n = struct.unpack_from("<HH", p, 4)
        if control != 0:
            pendientes += 1
            continue
        if not 1 <= n <= maximo:
            raise FormatoCYPInvalido("Cantidad de claves no contrastada.")
        for j in range(n):
            pos = 16 + j*ancho
            padre = _codigo(p[pos:pos+13])
            clave = padre if tabla == "C" else (padre, _codigo(p[pos+13:pos+28]))
            if clave in claves:
                duplicados += 1
            claves.add(clave)
        leidas += 1
    return IndiceParcialV8(tabla, tuple(sorted(claves)), leidas, pendientes, duplicados)
