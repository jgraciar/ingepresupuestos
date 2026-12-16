# SPDX-License-Identifier: GPL-3.0-or-later
"""Cruce de índices y registros fijos PT8 por dirección lógica y clave.

No acepta un registro exclusivamente por su indicador interno. La dirección
y la clave deben coincidir entre las dos estructuras observadas.
"""
from collections import Counter, defaultdict
from dataclasses import dataclass
import struct
from types import MappingProxyType
from core.lector_cyp import FormatoCYPInvalido
from core.lector_tablas_v8 import inspeccionar_tabla
from core.indice_parcial_v8 import _codigo


@dataclass(frozen=True)
class ReferenciasV8:
    registros: object
    pendientes: object
    incidencias: object
    registros_en_revision: object


def cruzar_referencias(datos, tabla, *, conservar_ocurrencias=False):
    """La clave completa R conserva los dos bytes de ocurrencia observados."""
    if tabla not in ("C", "R"):
        raise FormatoCYPInvalido("Tabla sin esquema contrastado.")
    info = inspeccionar_tabla(datos[:26], len(datos), tabla)
    esquema = (1, 13, 19) if tabla == "C" else (3, 28, 50)
    if info.bytes_pagina != 512 or info.campos_cabecera != esquema:
        raise FormatoCYPInvalido("Variante de índice no contrastada.")
    marca, ancho, fijo = (b"\x00\x80", 21, 19) if tabla == "C" else (b"\x00\x82", 36, 50)

    def clave(r):
        primero = _codigo(r[:13])
        if tabla == "C":
            return primero
        par = (primero, _codigo(r[13:26]))
        if conservar_ocurrencias:
            sufijo = r[26:28]
            if sufijo not in (b"  ", b" 0"):
                raise FormatoCYPInvalido("Identificador de ocurrencia no contrastado.")
            return par + (sufijo,)
        return par

    paginas = defaultdict(list)
    for inicio in range(0, len(datos), 512):
        p = datos[inicio:inicio+512]
        if p[:2] == b"\x00D":
            paginas[struct.unpack_from("<H", p, 2)[0]].append(p)
    registros, pendientes, revision = defaultdict(set), defaultdict(set), defaultdict(set)
    incidencias = Counter()
    for inicio in range(0, len(datos), 512):
        p = datos[inicio:inicio+512]
        if p[:2] != marca:
            continue
        n = struct.unpack_from("<H", p, 6)[0]
        if n > (512-16)//ancho:
            incidencias["cantidad de entradas incoherente"] += 1
            continue
        for j in range(n):
            pos = 16+j*ancho
            e = p[pos:pos+ancho]
            try:
                k = clave(e)
            except FormatoCYPInvalido:
                incidencias["clave de índice no contrastada"] += 1
                continue
            alto, bajo = struct.unpack_from("<HH", e, ancho-8)
            pagina, offset = divmod((alto << 16)+bajo+2, 512)
            candidatos = paginas.get(pagina, ())
            if not candidatos:
                motivo = "página de datos ausente"
            elif offset < 8 or (offset-8)%fijo or offset+fijo>512:
                motivo = "dirección de registro desalineada"
            else:
                coincidencias = set()
                for candidato in candidatos:
                    r = candidato[offset:offset+fijo]
                    try:
                        coincide = clave(r) == k
                    except FormatoCYPInvalido:
                        coincide = False
                    if coincide:
                        coincidencias.add(r)
                if not coincidencias:
                    motivo = "clave de datos no coincide"
                elif len({r[:-2] for r in coincidencias}) != 1:
                    motivo = "versiones del registro ambiguas"
                else:
                    validos = {r for r in coincidencias
                               if struct.unpack_from("<H", r, fijo-2)[0] in (0, 1)}
                    if not validos:
                        motivo = "indicador interno no contrastado"
                        # Se preserva el registro inequívoco para revisión, sin
                        # autorizar su incorporación al conjunto ordinario.
                        if len(coincidencias) == 1:
                            revision[k].update(coincidencias)
                    else:
                        r = min(validos)
                        if len(coincidencias) > 1:
                            incidencias["contenido idéntico con indicadores distintos"] += 1
                        registros[k].add(r)
                        if len(candidatos) > 1:
                            incidencias["página repetida corroborada por clave y dirección"] += 1
                        continue
            pendientes[k].add(motivo)
            incidencias[motivo] += 1
    salida = {}
    for k, valores in registros.items():
        if len({r[:-2] for r in valores}) != 1:
            pendientes[k].add("registros de datos ambiguos")
            incidencias["registros de datos ambiguos"] += 1
        elif k not in pendientes:
            salida[k] = min(valores)
    return ReferenciasV8(MappingProxyType(salida),
                         MappingProxyType({k: tuple(sorted(v)) for k,v in pendientes.items()}),
                         MappingProxyType(dict(incidencias)),
                         MappingProxyType({k:next(iter(v)) for k,v in revision.items()
                                           if len(v)==1 and k not in registros}))
