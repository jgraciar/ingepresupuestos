# SPDX-License-Identifier: GPL-3.0-or-later
"""Relaciones entre conceptos en la parte secundaria del contenedor.

Una relación no acredita por sí sola una partida descompuesta ni su
rendimiento: también existen agrupaciones y referencias de catálogo.
"""
from dataclasses import dataclass
from types import MappingProxyType
from core.lector_cyp import FormatoCYPInvalido, _Lector

_MARCA = b"\xff\xff\xff\xff\x00"


@dataclass(frozen=True)
class RelacionesConcepto:
    superiores: tuple[bytes, ...]
    inferiores: tuple[bytes, ...]
    extension: bytes


@dataclass(frozen=True)
class GrafoConceptos:
    conceptos: object
    relaciones: tuple[tuple[bytes, bytes], ...]
    sin_bloque: tuple[bytes, ...]
    con_extension: tuple[bytes, ...]
    no_reciprocas: tuple[tuple[bytes, bytes], ...]


def leer_relaciones(bloque):
    """Dos listas de claves de longitud prefijada; conserva la cola opaca."""
    l = _Lector(bloque)
    grupos = []
    for _ in range(2):
        if bytes(l.leer(5)) != _MARCA:
            raise FormatoCYPInvalido("Cabecera de relaciones no reconocida.")
        cantidad = l.entero()
        if cantidad > (len(l.datos) - l.pos) // 2:
            raise FormatoCYPInvalido("Número de referencias no válido.")
        claves = []
        vistas = set()
        for _ in range(cantidad):
            tam = l.entero(1)
            clave = bytes(l.leer(tam))
            if not clave.startswith(b"IC") or len(clave) <= 2:
                raise FormatoCYPInvalido("Referencia de concepto no válida.")
            if clave in vistas:
                raise FormatoCYPInvalido("Referencia de concepto duplicada.")
            claves.append(clave)
            vistas.add(clave)
        grupos.append(tuple(claves))
    return RelacionesConcepto(*grupos, bytes(l.leer(len(l.datos) - l.pos)))


def reconstruir_grafo(base, *, exigir_reciprocidad=True):
    """Reconstruye el grafo sin modificar registros ni atribuirles importes.

    Las referencias sin destino son errores; las extensiones no interpretadas
    se mantienen intactas. Un registro sin bloque no implica precio cero.
    """
    conceptos = {}
    sin_bloque = []
    con_extension = []
    ascendentes = set()
    descendentes = set()
    for clave, registro in base.registros.items():
        if not clave.startswith(b"IC"):
            continue
        if not registro.secundario:
            sin_bloque.append(clave)
            conceptos[clave] = RelacionesConcepto((), (), b"")
            continue
        r = leer_relaciones(registro.secundario)
        conceptos[clave] = r
        if r.extension:
            con_extension.append(clave)
        for ref in r.superiores + r.inferiores:
            if ref not in base.registros:
                raise FormatoCYPInvalido("Referencia a concepto inexistente.")
            if ref == clave:
                raise FormatoCYPInvalido("Referencia de concepto a sí mismo.")
        ascendentes.update((ref, clave) for ref in r.superiores)
        descendentes.update((clave, ref) for ref in r.inferiores)
    faltantes = ascendentes ^ descendentes
    if exigir_reciprocidad and faltantes:
        raise FormatoCYPInvalido("Relaciones de concepto no recíprocas.")
    return GrafoConceptos(MappingProxyType(conceptos),
        tuple(sorted(ascendentes | descendentes)), tuple(sorted(sin_bloque)),
        tuple(sorted(con_extension)), tuple(sorted(faltantes)))
