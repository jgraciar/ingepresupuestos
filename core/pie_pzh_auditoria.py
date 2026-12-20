# SPDX-License-Identifier: GPL-3.0-or-later
"""Lectura acotada del bloque de configuración PZH 8.0.

No convierte el pie en un proyecto editable. Los campos 95–97 se
contrastaron con el resumen de Urroz; el 98 queda sin semántica confirmada.
Una etiqueta ausente no equivale a porcentaje cero.
"""
from dataclasses import dataclass
from decimal import Decimal
import math
import struct
from core.auditoria_estructura_pzh import leer_identidades_pzh
from core.mediciones_pzh import validar_cabecera_pzh
from core.lector_cyp import FormatoCYPInvalido


@dataclass(frozen=True)
class PiePZHAuditado:
    raiz: bytes
    gg: Decimal | None
    bi: Decimal | None
    iva_ejecucion: Decimal | None
    campo_98: Decimal | None
    offsets: tuple[tuple[int, int], ...]
    importacion_autorizada: bool = False


_ANCLAS = (b'\x51La empresa constructora\0', b"\x51L'empresa constructora\0")
_CONFIG = 2498


def auditar_pie_pzh(datos):
    """Valida el bloque delimitado por la tabla de conceptos y su raíz.

    Abre solo la disposición 8.0 contrastada (seis originales). Se exige
    una etiqueta de configuración observada antes de la secuencia de
    porcentajes, su orden y la etiqueta siguiente. No se busca en textos
    de conceptos ni se asume el contenido de campos opcionales.
    """
    validar_cabecera_pzh(datos)
    fin = struct.unpack_from('<I', datos, 38)[0]
    if not _CONFIG + 4 < fin <= min(len(datos), _CONFIG + 4 + 65536):
        raise FormatoCYPInvalido('Bloque de configuración PZH fuera del alcance.')
    longitud = struct.unpack_from('<I', datos, _CONFIG)[0]
    if _CONFIG + 4 + longitud != fin:
        raise FormatoCYPInvalido('Longitud de configuración PZH incoherente.')
    inicio = _CONFIG + 4
    r = datos[inicio:fin]
    if not r.startswith(b'\x018.0\0\x02') or len(r) < 9 or r[7] != 3:
        raise FormatoCYPInvalido('Configuración PZH 8.0 no contrastada.')
    z = r.find(b'\0', 8)
    if z < 9:
        raise FormatoCYPInvalido('Raíz de configuración ausente.')
    raiz = r[8:z]
    if sum(c.codigo == raiz for c in leer_identidades_pzh(datos)) != 1:
        raise FormatoCYPInvalido('Raíz de configuración no unívoca.')
    posiciones = [(i, len(a)) for a in _ANCLAS for i in range(z+1, len(r)) if r.startswith(a, i)]
    if len(posiciones) != 1:
        raise FormatoCYPInvalido('Etiqueta de configuración no unívoca.')
    p = sum(posiciones[0])
    valores = {}
    offsets = []
    anterior = 94
    while p < len(r) and 95 <= r[p] <= 98:
        t = r[p]
        if t <= anterior or p + 9 > len(r):
            raise FormatoCYPInvalido('Campo económico PZH repetido, desordenado o truncado.')
        x = struct.unpack_from('<d', r, p+1)[0]
        if not math.isfinite(x) or not 0 <= x <= 100:
            raise FormatoCYPInvalido('Porcentaje de configuración fuera de rango.')
        valores[t] = Decimal(str(x))
        offsets.append((t, inicio+p))
        anterior = t
        p += 9
    if p >= len(r) or r[p] not in (0x68, 0x69, 0x73):
        raise FormatoCYPInvalido('Final de parámetros económicos PZH no contrastado.')
    return PiePZHAuditado(raiz, *(valores.get(t) for t in range(95, 99)), tuple(offsets))
