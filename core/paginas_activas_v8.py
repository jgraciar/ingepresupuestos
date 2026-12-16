# SPDX-License-Identifier: GPL-3.0-or-later
"""Resolución del directorio de páginas PP de la variante PT8 de 512 bytes.

Los números físicos de esta variante excluyen ocho páginas reservadas a
partir del índice 3842. Se valida tipo y número lógico de cada página; no se
elige una versión por comparación con datos económicos externos.
"""
from collections import defaultdict
from dataclasses import dataclass
import struct
from core.lector_cyp import FormatoCYPInvalido
from core.lector_tablas_v8 import inspeccionar_tabla

_TIPOS = {b"\x00D", b"\x00V", b"\x00\x80", b"\x00\x81", b"\x00\x82"}
_HUECO = 3842
_RESERVADAS = 8


@dataclass(frozen=True)
class PaginasActivasV8:
    datos: bytes
    generacion: int
    directorios: int
    paginas_activas: int


def seleccionar_paginas_activas(datos, tabla):
    info = inspeccionar_tabla(datos[:26], len(datos), tabla)
    if info.bytes_pagina != 512 or info.paginas < 4:
        raise FormatoCYPInvalido("Variante de directorio no contrastada.")
    paginas = [datos[i:i+512] for i in range(0,len(datos),512)]
    cabeceras = []
    for p in paginas[:2]:
        if p[:4] == b"FC\x00\x00" and p[8:10] == paginas[0][8:10] and p[20:26] == paginas[0][20:26]:
            gen = struct.unpack_from("<I",p,4)[0]
            if 1 <= gen <= 65535:
                cabeceras.append((gen,p))
    if not cabeceras:
        raise FormatoCYPInvalido("Cabecera de transacción ausente.")
    generacion = max(g for g,_ in cabeceras)
    activas = {p for g,p in cabeceras if g == generacion}
    if len(activas) != 1:
        raise FormatoCYPInvalido("Cabeceras de transacción ambiguas.")
    cabecera = next(iter(activas))
    grupos = struct.unpack_from("<H",cabecera,76)[0]
    if not 1 <= grupos <= 520:
        raise FormatoCYPInvalido("Número de directorios no contrastado.")
    directorios = defaultdict(dict)
    for p in paginas:
        if p[:2] == b"PP":
            grupo, gen = struct.unpack_from("<HH",p,2)
            if 1 <= grupo <= grupos and 1 <= gen <= generacion:
                directorios[grupo].setdefault(gen,set()).add(p)
    if set(directorios) != set(range(1,grupos+1)):
        raise FormatoCYPInvalido("Directorios de páginas incompletos.")
    if len(paginas) > _HUECO:
        if len(paginas) < _HUECO+_RESERVADAS or any(
                any(p) for p in paginas[_HUECO:_HUECO+_RESERVADAS]):
            raise FormatoCYPInvalido("Zona reservada no contrastada.")
    seleccion = []
    fisicas = set()
    for grupo in range(1,grupos+1):
        versiones = directorios[grupo]
        ultimo = versiones[max(versiones)]
        if len(ultimo) != 1:
            raise FormatoCYPInvalido("Directorio activo ambiguo.")
        p = next(iter(ultimo))
        for j in range(126):
            pos = 8+4*j
            tipo = p[pos:pos+2]
            if tipo == b"\x00\x00":
                continue
            if tipo not in _TIPOS:
                raise FormatoCYPInvalido("Tipo de página no contrastado.")
            fisica = struct.unpack_from("<H",p,pos+2)[0]
            if fisica >= _HUECO:
                fisica += _RESERVADAS
            logica = (grupo-1)*126+j+1
            if (logica > 65535 or fisica >= len(paginas) or fisica in fisicas
                    or paginas[fisica][:4] != tipo+struct.pack("<H",logica)):
                raise FormatoCYPInvalido("Dirección de página activa incoherente.")
            fisicas.add(fisica)
            seleccion.append(paginas[fisica])
    if not seleccion:
        raise FormatoCYPInvalido("Directorio activo vacío.")
    # La cabecera estructural original permite reutilizar los lectores de
    # tablas. Los identificadores lógicos de las páginas no se renumeran.
    return PaginasActivasV8(paginas[0]+b"".join(seleccion), generacion,
                           grupos,len(seleccion))
