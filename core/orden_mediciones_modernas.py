# SPDX-License-Identifier: GPL-3.0-or-later
"""Orden de líneas observado; no resuelve ambigüedades ni altera originales."""
from collections import defaultdict
from dataclasses import dataclass
from core.mediciones_modernas import MedicionModerna, leer_mediciones_modernas


@dataclass(frozen=True)
class GrupoMedicionesOrdenado:
    padre: bytes
    hijo: bytes
    registros: tuple[MedicionModerna, ...]
    criterio: str
    reordenado: bool


def ordenar_mediciones(registros):
    grupos = defaultdict(list)
    identificadores = set()
    for r in registros:
        if r.identificador in identificadores:
            raise ValueError('Identificador de medición repetido.')
        identificadores.add(r.identificador)
        grupos[r.padre, r.hijo].append(r)
    resultado = []
    for (padre, hijo), filas in sorted(grupos.items()):
        fisico = tuple(sorted(filas, key=lambda x: x.posicion))
        ordinales = [r.ordinal for r in fisico]
        if all(o is None for o in ordinales):
            criterio, orden = 'fisico_sin_ordinal', fisico
        elif all(type(o) is int and o > 0 for o in ordinales) and len(set(ordinales)) == len(fisico):
            orden = tuple(sorted(fisico, key=lambda x: x.ordinal))
            criterio = ('ordinal_consecutivo' if sorted(ordinales) == list(range(1, len(fisico)+1))
                        else 'ordinal_con_huecos')
        else:
            criterio, orden = 'ambiguo', fisico
        resultado.append(GrupoMedicionesOrdenado(padre, hijo, orden, criterio, orden != fisico))
    return tuple(resultado)


def leer_orden_mediciones(datos):
    return ordenar_mediciones(leer_mediciones_modernas(datos))
