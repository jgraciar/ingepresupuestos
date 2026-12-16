# SPDX-License-Identifier: GPL-3.0-or-later
"""Orden original de las relaciones V8 mediante índice de padres y enlaces.

Se verifican el primer y último registro, los enlaces recíprocos y las
ocurrencias. Una cadena incompleta no se sustituye por orden alfabético.
"""
from collections import defaultdict
from dataclasses import dataclass
import struct
from types import MappingProxyType
from core.lector_cyp import FormatoCYPInvalido
from core.indice_parcial_v8 import _codigo
from core.lector_tablas_v8 import inspeccionar_tabla

_FIN = b"\xff"*4


@dataclass(frozen=True)
class OrdenV8:
    ordenes: object
    pendientes: object


def leer_orden_v8(datos):
    info = inspeccionar_tabla(datos[:26],len(datos),"R")
    if info.bytes_pagina != 512 or info.campos_cabecera != (3,28,50):
        raise FormatoCYPInvalido("Variante de índice de padres no contrastada.")
    paginas = defaultdict(list)
    extremos = defaultdict(set)
    for inicio in range(0,len(datos),512):
        p = datos[inicio:inicio+512]
        if p[:2] == b"\x00D":
            paginas[struct.unpack_from("<H",p,2)[0]].append(p)
        elif p[:2] == b"\x00\x80":
            n = struct.unpack_from("<H",p,6)[0]
            if n > 19:
                raise FormatoCYPInvalido("Cantidad de padres no contrastada.")
            for j in range(n):
                e = p[16+j*25:16+(j+1)*25]
                k = _codigo(e[:13])
                extremos[k].add((e[13:17],e[17:21]))

    def registro(ref,padre):
        alto,bajo = struct.unpack("<HH",ref)
        pagina,offset = divmod((alto<<16)+bajo+2,512)
        if offset < 8 or (offset-8)%50 or offset+50>512:
            raise FormatoCYPInvalido("Dirección de relación desalineada.")
        rs = {p[offset:offset+50] for p in paginas.get(pagina,())
              if p[offset:offset+13].rstrip(b" ") == padre}
        if len({r[:-2] for r in rs}) != 1:
            raise FormatoCYPInvalido("Registro de relación ausente o ambiguo.")
        rs = {r for r in rs if struct.unpack_from("<H",r,48)[0] in (0,1)}
        if not rs:
            raise FormatoCYPInvalido("Indicador de relación no contrastado.")
        return min(rs)

    ordenes, pendientes = {}, {}
    for padre, ends in extremos.items():
        try:
            if len(ends) != 1:
                raise FormatoCYPInvalido("Extremos de cadena ambiguos.")
            ref,ultimo = next(iter(ends))
            vistos,identidades = set(),set()
            previo = _FIN
            orden = []
            while ref != _FIN:
                if ref in vistos or len(vistos) >= 100000:
                    raise FormatoCYPInvalido("Cadena cíclica o superior al límite.")
                vistos.add(ref)
                r = registro(ref,padre)
                if r[32:36] != previo:
                    raise FormatoCYPInvalido("Enlace anterior incoherente.")
                hijo = _codigo(r[13:26])
                sufijo = r[26:28]
                if sufijo not in (b"  ",b" 0"):
                    raise FormatoCYPInvalido("Ocurrencia no contrastada.")
                k = (padre,hijo,sufijo)
                if k in identidades:
                    raise FormatoCYPInvalido("Ocurrencia duplicada en la cadena.")
                identidades.add(k)
                orden.append(k)
                previo,ref = ref,r[36:40]
            if previo != ultimo:
                raise FormatoCYPInvalido("Último registro incoherente.")
            ordenes[padre] = tuple(orden)
        except FormatoCYPInvalido as e:
            pendientes[padre] = str(e)
    return OrdenV8(MappingProxyType(ordenes),MappingProxyType(pendientes))
