# SPDX-License-Identifier: GPL-3.0-or-later
"""Lectura conservadora de descripciones extensas de la tabla B versión 8.

La variante contrastada emplea claves de 14 bytes en índices de 26 y
registros fijos de 48. Los bloques LZHUF se descomprimen conservando sus bytes originales.
"""
from collections import Counter, defaultdict
from dataclasses import dataclass
import struct
from types import MappingProxyType

from core.lector_cyp import FormatoCYPInvalido
from core.lector_tablas_v8 import inspeccionar_tabla
from core.indice_parcial_v8 import _codigo
from core.economia_v8 import _reconstruir_fragmentos
from core.lzhuf_v8 import descomprimir_lzhuf


@dataclass(frozen=True)
class TextosV8:
    textos: object
    pendientes: object
    incidencias: object


def leer_textos_v8(datos):
    info = inspeccionar_tabla(datos[:26], len(datos), "B")
    if info.bytes_pagina != 512 or info.campos_cabecera != (1, 34, 48):
        raise FormatoCYPInvalido("Variante de textos no contrastada.")
    fijas, variables = defaultdict(list), defaultdict(list)
    for inicio in range(0, len(datos), 512):
        p = datos[inicio:inicio+512]
        if p[:2] == b"\x00D":
            fijas[struct.unpack_from("<H", p, 2)[0]].append(p)
        elif p[:2] == b"\x00V":
            variables[struct.unpack_from("<H", p, 2)[0]].append(p)
    referencias, pendientes = defaultdict(set), defaultdict(set)
    incidencias = Counter()
    for inicio in range(0, len(datos), 512):
        p = datos[inicio:inicio+512]
        if p[:2] != b"\x00\x80":
            continue
        n = struct.unpack_from("<H", p, 6)[0]
        if n > 19:
            incidencias["cantidad de entradas incoherente"] += 1
            continue
        for j in range(n):
            pos = 16+26*j
            e = p[pos:pos+26]
            if e[0] != 3:
                incidencias["otra clase de texto"] += 1
                continue
            try:
                k = _codigo(e[1:14])
            except FormatoCYPInvalido:
                incidencias["clave de texto no contrastada"] += 1
                continue
            alto, bajo = struct.unpack_from("<HH", e, 14)
            pg, off = divmod((alto << 16)+bajo+2, 512)
            if off < 8 or (off-8)%48 or off+48>512:
                pendientes[k].add("dirección de registro desalineada")
                continue
            registros = {x[off:off+48] for x in fijas.get(pg, ())
                         if x[off:off+14] == e[:14]}
            if len(registros) != 1:
                pendientes[k].add("registro ausente o ambiguo")
                continue
            r = next(iter(registros))
            if struct.unpack_from("<H", r, 46)[0] not in (0, 1):
                pendientes[k].add("indicador no contrastado")
                continue
            longitud = struct.unpack_from("<I", r, 18)[0]
            referencias[k].add((r[34:38], longitud))
    textos = {}
    for k, refs in referencias.items():
        if k in pendientes:
            continue
        if len(refs) != 1:
            pendientes[k].add("referencias de texto ambiguas")
            continue
        ref, longitud = next(iter(refs))
        try:
            if ref[0] != 0:
                raise FormatoCYPInvalido("Referencia de texto no contrastada.")
            bloque = _reconstruir_fragmentos(variables,
                                            struct.unpack_from("<H", ref, 1)[0], ref[3],
                                            corroborar_fragmentos=True)
            if len(bloque) != longitud:
                if len(bloque) >= 4 and int.from_bytes(bloque[:4], "little") == longitud:
                    bloque = descomprimir_lzhuf(bloque[4:], longitud)
                else:
                    raise FormatoCYPInvalido("Longitud de texto incoherente.")
            # Se conservan bytes exactos. La conversión de codificación
            # corresponde al consumidor, no a este lector estructural.
            textos[k] = bloque
        except FormatoCYPInvalido as e:
            pendientes[k].add(str(e))
    return TextosV8(MappingProxyType(textos),
                    MappingProxyType({k: tuple(sorted(v)) for k,v in pendientes.items()}),
                    MappingProxyType(dict(incidencias)))
