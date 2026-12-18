# SPDX-License-Identifier: GPL-3.0-or-later
"""Contraste documental de identidades truncadas en una obra PZH.

El BC3 acompañante debe corresponder a la misma revisión. Se comparan
código, unidad y resumen byte a byte; no se usan coincidencias aproximadas.
Recuperar un código de concepto no equivale a resolver sus relaciones.
"""
from collections import Counter, defaultdict
from dataclasses import dataclass
import hashlib
from core.auditoria_estructura_pzh import leer_identidades_pzh
from core.lector_cyp import FormatoCYPInvalido
import struct


@dataclass(frozen=True)
class ContrasteIdentidad:
    identificador: int
    codigo_nativo: bytes
    candidatos: tuple[bytes, ...]
    codigo_contrastado: bytes | None


@dataclass(frozen=True)
class ContrastePZH:
    sha256_pzh: str
    sha256_bc3: str
    identidades: tuple[ContrasteIdentidad, ...]
    importacion_autorizada: bool = False


def _textos(datos, identidad):
    longitud = struct.unpack_from("<I", datos, identidad.offset)[0]
    r = datos[identidad.offset+8:identidad.offset+8+longitud]
    q = 13
    valores = {}
    while q < len(r):
        t = r[q]
        q += 1
        if t in (3,4,5,6,7):
            z = r.find(b"\x00", q)
            if z < 0:
                raise FormatoCYPInvalido("Texto de concepto truncado.")
            if t in valores:
                raise FormatoCYPInvalido("Texto de concepto duplicado.")
            valores[t] = r[q:z]
            q = z+1
        elif t in (1,8):
            q += 2
        elif t in (2,14,15,16,17,18):
            q += 1
        elif t in (9,10,12,26,32,33,37,38,52,53,55,66):
            q += 8
        elif t == 58:
            break
        else:
            break
        if q > len(r):
            raise FormatoCYPInvalido("Campo de concepto truncado.")
        if 5 in valores and 6 in valores:
            return valores[5], valores[6]
    return None


def contrastar_identidades_pzh(datos, bc3):
    """Contrasta únicamente los grupos de códigos colisionados.

    Alcance: BC3 con registros de concepto en una línea, código único sin
    alias y textos en la misma codificación que el nativo. Cualquier otra
    representación queda sin resolver, no se transforma ni se adivina.
    """
    conceptos = leer_identidades_pzh(datos)
    if not isinstance(bc3, bytes) or len(bc3) > 256*1024*1024:
        raise FormatoCYPInvalido("BC3 de contraste fuera de alcance.")
    if not bc3.lstrip(b"\xef\xbb\xbf \r\n").startswith(b"~V|"):
        raise FormatoCYPInvalido("Cabecera BC3 de contraste no válida.")
    freq = Counter(c.codigo for c in conceptos)
    indices = defaultdict(set)
    codigos = Counter()
    for linea in bc3.splitlines():
        if not linea.startswith(b"~C|"):
            continue
        p = linea.split(b"|")
        if len(p) < 5 or not p[1] or b"\\" in p[1]:
            continue
        codigo, unidad, resumen = p[1:4]
        codigos[codigo] += 1
        if len(codigo) > 13 and freq[codigo[:13]] > 1:
            indices[codigo[:13],unidad,resumen].add(codigo)
    preliminares = []
    for c in conceptos:
        if freq[c.codigo] <= 1:
            continue
        campos = _textos(datos,c)
        candidatos = tuple(sorted(indices.get((c.codigo,*campos), ()))) if campos else ()
        preliminares.append((c,candidatos))
    usos = Counter(k for _,cs in preliminares for k in cs)
    resultado = []
    for c,cs in preliminares:
        k = cs[0] if len(cs)==1 and usos[cs[0]]==1 and codigos[cs[0]]==1 else None
        resultado.append(ContrasteIdentidad(c.identificador,c.codigo,cs,k))
    return ContrastePZH(hashlib.sha256(datos).hexdigest(),
                        hashlib.sha256(bc3).hexdigest(),tuple(resultado))
