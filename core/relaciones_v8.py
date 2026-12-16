# SPDX-License-Identifier: GPL-3.0-or-later
"""Relaciones de la tabla R, sin confundir cantidades y porcentajes.

Los campos explícitos se preservan. Los porcentajes y variantes desconocidas
no se convierten en rendimientos ni se usan para recalcular presupuestos.
"""
from collections import defaultdict
from dataclasses import dataclass, replace
from decimal import Decimal
import math
import struct
from types import MappingProxyType
from core.lector_cyp import FormatoCYPInvalido
from core.referencias_v8 import cruzar_referencias
from core.economia_v8 import _reconstruir_fragmentos


@dataclass(frozen=True)
class RelacionV8:
    padre: bytes
    hijo: bytes
    clase: str
    valor_explicito: Decimal | None
    bytes_adicionales: bytes
    ocurrencia: bytes = b"  "


@dataclass(frozen=True)
class LecturaRelacionesV8:
    relaciones: object
    pendientes: object


def interpretar_relacion(clave, datos):
    padre, hijo = clave
    if not datos and b"%" in hijo:
        return RelacionV8(padre, hijo, "porcentaje_sin_base", None, b"")
    if datos == b"\x01\x04\x00":
        return RelacionV8(padre, hijo, "jerarquia", None, b"")
    pos = 0
    clase = "porcentaje_pendiente" if b"%" in hijo else "rendimiento"
    if datos[:3] == b"\x01\x02\x00":
        clase = "jerarquia_con_valor"
        pos = 3
    if datos[pos:pos+1] != b"\x0e" or len(datos) < pos+9:
        raise FormatoCYPInvalido("Variante de relación no interpretada.")
    valor = struct.unpack_from("<d", datos, pos+1)[0]
    if not math.isfinite(valor):
        raise FormatoCYPInvalido("Valor de relación no finito.")
    resto = datos[pos+9:]
    if clase == "rendimiento" and resto:
        clase = "rendimiento_con_campos_pendientes"
    return RelacionV8(padre, hijo, clase, Decimal(str(valor)), resto)


def leer_relaciones_v8(datos, *, conservar_ocurrencias=False):
    """El modo completo distingue líneas con el mismo par padre-hijo."""
    cruce = cruzar_referencias(datos, "R",
                               conservar_ocurrencias=conservar_ocurrencias)
    paginas = defaultdict(list)
    for inicio in range(0, len(datos), 512):
        p = datos[inicio:inicio+512]
        if p[:2] == b"\x00V":
            paginas[struct.unpack_from("<H", p, 2)[0]].append(p)
    pendientes = {k: "; ".join(v) for k,v in cruce.pendientes.items()}
    relaciones = {}
    for clave, registro in cruce.registros.items():
        ref = registro[28:32]
        try:
            if ref[0] != 0:
                raise FormatoCYPInvalido("Referencia de relación no contrastada.")
            pagina = struct.unpack_from("<H", ref, 1)[0]
            datos_relacion = _reconstruir_fragmentos(paginas, pagina, ref[3],
                                                       corroborar_fragmentos=True)
            relacion = interpretar_relacion(clave[:2], datos_relacion)
            if conservar_ocurrencias:
                relacion = replace(relacion, ocurrencia=clave[2])
            relaciones[clave] = relacion
        except FormatoCYPInvalido as e:
            pendientes[clave] = str(e)
    return LecturaRelacionesV8(MappingProxyType(relaciones),
                               MappingProxyType(pendientes))
