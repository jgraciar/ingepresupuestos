# SPDX-License-Identifier: GPL-3.0-or-later
"""Lectura parcial de campos económicos de la tabla C de la versión 8.

Reconstruye registros locales y cadenas de fragmentos contrastadas.
Los indicadores desconocidos y los precios ausentes quedan pendientes.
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
from core.referencias_v8 import cruzar_referencias


@dataclass(frozen=True)
class ConceptoV8:
    codigo: bytes
    unidad: str
    resumen: str
    precio: Decimal | None
    divisa: str = ""
    indicador: int | None = None
    tipo: int | None = None
    campos_adicionales: bytes = b""


@dataclass(frozen=True)
class LecturaEconomicaV8:
    conceptos: object
    pendientes: object
    indicadores_pendientes: object
    paginas_datos_pendientes: int
    conceptos_sin_precio: object
    conceptos_en_revision: object


def _fragmento_local(p, slot):
    n = struct.unpack_from("<H", p, 10)[0]
    if not 0 <= slot < n <= 240:
        raise FormatoCYPInvalido("Índice de registro fuera de rango.")
    a = struct.unpack_from("<H", p, 510-slot*2)[0]
    b = struct.unpack_from("<H", p, 508-slot*2)[0]
    if not 12 <= a < b <= 512-2*(n+1) or b-a < 4:
        raise FormatoCYPInvalido("Límites de registro incoherentes.")
    return p[a:a+4], p[a+4:b]


def _reconstruir_fragmentos(paginas, pagina, slot, *, corroborar_fragmentos=False):
    vistos = set()
    bloques = []
    while True:
        ref = (pagina, slot)
        if ref in vistos or len(vistos) >= 256:
            raise FormatoCYPInvalido("Cadena cíclica o superior al límite.")
        vistos.add(ref)
        candidatos = paginas.get(pagina, ())
        if len(candidatos) != 1:
            if not corroborar_fragmentos:
                raise FormatoCYPInvalido("Página ausente o duplicada.")
            fragmentos = set()
            for candidato in candidatos:
                try:
                    fragmentos.add(_fragmento_local(candidato, slot))
                except FormatoCYPInvalido:
                    continue
            if len(fragmentos) != 1:
                raise FormatoCYPInvalido("Fragmento ausente o ambiguo.")
            siguiente, bloque = next(iter(fragmentos))
        else:
            siguiente, bloque = _fragmento_local(candidatos[0], slot)
        bloques.append(bloque)
        if siguiente == b"\xff"*4:
            return b"".join(bloques)
        if siguiente[0] != 0:
            raise FormatoCYPInvalido("Variante de continuación desconocida.")
        pagina = struct.unpack_from("<H", siguiente, 1)[0]
        slot = siguiente[3]


def _registro_encadenado(paginas, pagina, slot, *, corroborar_fragmentos=False):
    datos = _reconstruir_fragmentos(paginas, pagina, slot,
                                     corroborar_fragmentos=corroborar_fragmentos)
    if not datos.endswith(b"\x3a\x01"):
        raise FormatoCYPInvalido("Terminador de registro no contrastado.")
    return datos[:-2]


def _campos(codigo, r):
    pos = 0

    def cadena(pos):
        try:
            fin = r.index(0, pos)
            return r[pos:fin].decode("cp1252"), fin+1
        except (ValueError, UnicodeError) as e:
            raise FormatoCYPInvalido("Cadena incompleta o no válida.") from e

    # Campos opcionales observados en el mismo catálogo.
    indicador = tipo = None
    if r[pos:pos+1] == b"\x01":
        if pos+3 > len(r):
            raise FormatoCYPInvalido("Indicador truncado.")
        indicador = struct.unpack_from("<H", r, pos+1)[0]
        pos += 3
    if r[pos:pos+1] == b"\x02":
        if pos+2 > len(r):
            raise FormatoCYPInvalido("Tipo truncado.")
        tipo = r[pos+1]
        pos += 2
    if r[pos:pos+1] == b"\x04":
        _, pos = cadena(pos+1)
    unidad = resumen = divisa = ""
    if r[pos:pos+1] == b"\x05":
        unidad, pos = cadena(pos+1)
    if r[pos:pos+1] == b"\x06":
        resumen, pos = cadena(pos+1)
    if r[pos:pos+1] == b"\x07":
        divisa, pos = cadena(pos+1)
    if r[pos:pos+1] == b"\x08":
        if pos+3 > len(r):
            raise FormatoCYPInvalido("Campo auxiliar truncado.")
        pos += 3
    if r[pos:pos+1] != b"\x09":
        resto = r[pos:]
        # En las variantes contrastadas, la ausencia de precio es un dato,
        # no un precio cero. Las extensiones observadas se preservan.
        if tipo in (4, 5, 6, 8, 9) and resto in (
                b"", b"\x0e\x03\x0f\x03\x10\x03\x11\x03\x12\x03"):
            return ConceptoV8(codigo, unidad, resumen, None, divisa,
                              indicador, tipo, resto)
        raise FormatoCYPInvalido("Precio explícito no localizado.")
    if pos+9 > len(r):
        raise FormatoCYPInvalido("Precio truncado.")
    precio = struct.unpack_from("<d", r, pos+1)[0]
    if not math.isfinite(precio):
        raise FormatoCYPInvalido("Precio no finito.")
    return ConceptoV8(codigo, unidad, resumen, Decimal(str(precio)), divisa,
                      indicador, tipo, r[pos+9:])


def leer_economia_v8(datos, *, exigir_indice=False):
    """En modo estricto solo acepta referencias corroboradas por el índice."""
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
        elif p[:2] == b"\x00D" and not exigir_indice:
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
    revision = {}
    if exigir_indice:
        cruce = cruzar_referencias(datos, "C")
        referencias = defaultdict(set)
        revision = cruce.registros_en_revision
        pendientes = {k: "; ".join(v) for k,v in cruce.pendientes.items()}
        for codigo, registro in cruce.registros.items():
            ref = registro[13:17]
            if ref[0] != 0:
                pendientes[codigo] = "Variante de referencia desconocida."
            else:
                referencias[codigo].add((struct.unpack_from("<H", ref, 1)[0], ref[3]))
    conceptos = {}
    sin_precio = {}
    for codigo, refs in referencias.items():
        if codigo in pendientes:
            continue
        if len(refs) != 1:
            pendientes[codigo] = "Referencias ambiguas."
            continue
        pagina, slot = next(iter(refs))
        try:
            concepto = _campos(codigo, _registro_encadenado(
                paginas, pagina, slot, corroborar_fragmentos=exigir_indice))
            if concepto.precio is None:
                sin_precio[codigo] = concepto
            else:
                conceptos[codigo] = concepto
        except FormatoCYPInvalido as e:
            pendientes[codigo] = str(e)
    recuperados_revision = {}
    for codigo, registro in revision.items():
        ref = registro[13:17]
        try:
            if ref[0] != 0:
                raise FormatoCYPInvalido("Variante de referencia desconocida.")
            pagina = struct.unpack_from("<H",ref,1)[0]
            recuperados_revision[codigo] = _campos(codigo, _registro_encadenado(
                paginas,pagina,ref[3],corroborar_fragmentos=True))
        except FormatoCYPInvalido as e:
            pendientes[codigo] = pendientes.get(codigo,"") + "; " + str(e)
    return LecturaEconomicaV8(MappingProxyType(conceptos), MappingProxyType(pendientes),
                             MappingProxyType(dict(indicadores)), paginas_pendientes,
                             MappingProxyType(sin_precio), MappingProxyType(recuperados_revision))
