# SPDX-License-Identifier: GPL-3.0-or-later
"""Carga de catálogo V8 y auditoría integral sin modificar el original.

La auditoría devuelve todos los resultados parciales y distingue las
discrepancias de los registros ausentes. No autoriza una importación completa.
"""
from collections import Counter, defaultdict
from dataclasses import dataclass
from pathlib import PurePosixPath
from types import MappingProxyType
from zipfile import ZipFile, BadZipFile
from core.lector_cyp import FormatoCYPInvalido
from core.lector_tablas_v8 import inspeccionar_conjunto
from core.economia_v8 import leer_economia_v8
from core.relaciones_v8 import leer_relaciones_v8
from core.textos_v8 import leer_textos_v8
from core.conciliacion_v8 import conciliar_precio


@dataclass(frozen=True)
class CatalogoV8:
    tablas: tuple
    economia: object
    relaciones: object
    textos: object
    conciliaciones: object
    padres_pendientes: object
    incidencias: object


def auditar_catalogo(economia, relaciones, textos, tablas=()):
    conceptos = {**economia.conceptos, **economia.conceptos_sin_precio}
    grupos = defaultdict(list)
    padres_pendientes = defaultdict(set)
    incidencias = Counter()
    for clave, motivo in relaciones.pendientes.items():
        padres_pendientes[clave[0]].add(motivo)
    for r in relaciones.relaciones.values():
        if r.padre not in conceptos or r.hijo not in conceptos:
            padres_pendientes[r.padre].add("Concepto de la relación no recuperado.")
            incidencias["relaciones con concepto ausente"] += 1
        if r.clase not in ("jerarquia", "jerarquia_con_valor"):
            grupos[r.padre].append(r)
    conciliaciones = {}
    for clave, grupo in grupos.items():
        if clave in padres_pendientes:
            continue
        if clave not in economia.conceptos:
            padres_pendientes[clave].add("Precio original ausente.")
            continue
        try:
            conciliaciones[clave] = conciliar_precio(
                economia.conceptos[clave], grupo, conceptos)
        except FormatoCYPInvalido as e:
            padres_pendientes[clave].add(str(e))
    incidencias["conceptos con precio"] = len(economia.conceptos)
    incidencias["conceptos sin precio explícito"] = len(economia.conceptos_sin_precio)
    incidencias["conceptos pendientes"] = len(economia.pendientes)
    incidencias["relaciones recuperadas"] = len(relaciones.relaciones)
    incidencias["relaciones pendientes"] = len(relaciones.pendientes)
    incidencias["textos recuperados"] = len(textos.textos)
    incidencias["textos pendientes"] = len(textos.pendientes)
    incidencias["textos sin concepto recuperado"] = len(textos.textos.keys()-conceptos.keys())
    incidencias["descomposiciones conciliadas"] = sum(x.coincide for x in conciliaciones.values())
    incidencias["descomposiciones con diferencias"] = sum(not x.coincide for x in conciliaciones.values())
    incidencias["padres pendientes"] = len(padres_pendientes)
    return CatalogoV8(tuple(tablas), economia, relaciones, textos,
                      MappingProxyType(conciliaciones),
                      MappingProxyType({k: tuple(sorted(v)) for k,v in padres_pendientes.items()}),
                      MappingProxyType(dict(incidencias)))


def leer_catalogo_v8(ruta):
    """Lee un ZIP completo validado y exige las tablas económicas B/C/R."""
    try:
        with open(ruta, "rb") as f:
            tablas = inspeccionar_conjunto(f)
            if not {"B","C","R"} <= {t.identificador for t in tablas}:
                raise FormatoCYPInvalido("Faltan tablas de conceptos, relaciones o textos.")
            f.seek(0)
            with ZipFile(f) as z:
                miembros = {}
                for i in z.infolist():
                    n = PurePosixPath(i.filename.replace("\\","/"))
                    if n.suffix.lower() == ".pt8" and n.stem[-1:].upper() in "BCR":
                        k = n.stem[-1:].upper()
                        if k in miembros:
                            raise FormatoCYPInvalido("Tabla duplicada.")
                        miembros[k] = i
                if set(miembros) != {"B","C","R"}:
                    raise FormatoCYPInvalido("Tablas económicas incompletas.")
                economia = leer_economia_v8(z.read(miembros["C"]), exigir_indice=True)
                relaciones = leer_relaciones_v8(z.read(miembros["R"]),
                                               conservar_ocurrencias=True)
                textos = leer_textos_v8(z.read(miembros["B"]))
        return auditar_catalogo(economia, relaciones, textos, tablas)
    except (OSError, EOFError, BadZipFile, RuntimeError, NotImplementedError) as e:
        raise FormatoCYPInvalido("Conjunto no legible.") from e
