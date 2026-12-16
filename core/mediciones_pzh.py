# SPDX-License-Identifier: GPL-3.0-or-later
"""Mediciones PZH: variante contrastada mediante una obra y su BC3.

El lector no necesita el BC3 ni busca cadenas por similitud. Usa la
entrada de directorio en el desplazamiento 386, los registros delimitados
por longitud y los dos índices de 32 y 33 bytes. Las extensiones no
interpretadas se rechazan. No atribuye significado a certificaciones.
"""
from dataclasses import dataclass
from decimal import Decimal
import math
import re
import struct
from core.lector_cyp import FormatoCYPInvalido

_MAX_BYTES = 256 * 1024 * 1024
_MAX_LINEAS = 1_000_000
_CODIGO = re.compile(rb"[A-Za-z0-9_.%+&-]{1,15}")


@dataclass(frozen=True)
class MedicionPZH:
    padre: bytes
    hijo: bytes
    identificador: int
    comentario: bytes
    unidades: Decimal | None
    longitud: Decimal | None
    anchura: Decimal | None
    altura: Decimal | None


def _error(mensaje):
    raise FormatoCYPInvalido(mensaje)


def _clave(k):
    padre, hijo = k[:13].rstrip(b" "), k[13:28].rstrip(b" ")
    if not _CODIGO.fullmatch(padre) or not _CODIGO.fullmatch(hijo):
        _error("Código de medición no contrastado.")
    return padre, hijo


def leer_mediciones_pzh(datos):
    if not isinstance(datos, bytes) or not 474 <= len(datos) <= _MAX_BYTES:
        _error("Longitud PZH no contrastada.")
    if datos[:4] != bytes(4) or struct.unpack_from("<I", datos, 16)[0] != 37:
        _error("Variante de directorio PZH no contrastada.")
    n, inicio, fin, segundo = struct.unpack_from("<IIII", datos, 386)
    if n > _MAX_LINEAS or not 474 <= inicio <= fin <= segundo <= len(datos):
        _error("Límites de la tabla de mediciones incoherentes.")
    if segundo != fin + 32*n or segundo+33*n > len(datos):
        _error("Longitudes de los índices incoherentes.")
    # El directorio siguiente confirma el final del segundo índice.
    siguiente = struct.unpack_from("<I", datos, 478)[0]
    if segundo+33*n != siguiente:
        _error("Final de la tabla de mediciones no corroborado.")
    registros = {}
    identificadores = set()
    off = inicio
    while off < fin:
        if len(registros) >= n or off+12 > fin:
            _error("Cantidad de registros incoherente.")
        longitud, ident, copia = struct.unpack_from("<III", datos, off)
        limite = off+12+longitud
        if not 30 <= longitud <= 65536 or limite > fin:
            _error("Longitud de medición incoherente.")
        if ident != copia or ident in identificadores or ident >= n:
            _error("Identificador de medición no corroborado.")
        identificadores.add(ident)
        r = datos[off+12:limite]
        if r[0] != 0 or r[29] != 1:
            _error("Variante de registro de medición no contrastada.")
        padre,hijo = _clave(r[1:29])
        valores = {}
        pos = 30
        while pos < len(r):
            tag = r[pos]
            pos += 1
            if tag in valores:
                _error("Campo de medición duplicado.")
            if tag == 4:
                z = r.find(b"\x00", pos)
                if z < 0:
                    _error("Comentario de medición truncado.")
                valores[tag] = r[pos:z]
                pos = z+1
            elif 12 <= tag <= 15:
                if pos+8 > len(r):
                    _error("Dimensión truncada.")
                v = struct.unpack_from("<d", r, pos)[0]
                if not math.isfinite(v):
                    _error("Dimensión no finita.")
                valores[tag] = Decimal(str(v))
                pos += 8
            else:
                _error("Campo de medición no interpretado.")
        registros[off] = MedicionPZH(padre,hijo,ident,valores.get(4,b""),
                                     *(valores.get(t) for t in range(12,16)))
        off = limite
    if len(registros) != n or off != fin:
        _error("Número de mediciones no corroborado.")
    ordenes = []
    for base,ancho in ((fin,32),(segundo,33)):
        vistos = set()
        orden = []
        for i in range(n):
            e = datos[base+i*ancho:base+(i+1)*ancho]
            if ancho == 33 and e[28] != 1:
                _error("Clase de medición no contrastada.")
            ptr = struct.unpack_from("<I", e, ancho-4)[0]
            m = registros.get(ptr)
            if m is None or ptr in vistos or _clave(e[:28]) != (m.padre,m.hijo):
                _error("Referencia de medición incoherente.")
            vistos.add(ptr)
            orden.append(ptr)
        ordenes.append(orden)
    if ordenes[0] != ordenes[1]:
        _error("Orden de mediciones no corroborado por ambos índices.")
    return tuple(registros[ptr] for ptr in ordenes[0])
