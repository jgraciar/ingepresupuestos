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
from core.paginas_activas_v8 import seleccionar_paginas_activas
from core.orden_v8 import leer_orden_v8
from core.palabras_v8 import leer_palabras_v8, auxiliar_con_datos


@dataclass(frozen=True)
class CatalogoV8:
    tablas: tuple
    economia: object
    relaciones: object
    textos: object
    conciliaciones: object
    padres_pendientes: object
    incidencias: object
    orden: object = None
    directorios: object = None
    palabras: object = None


def auditar_catalogo(economia, relaciones, textos, tablas=(), *, orden=None, directorios=None, palabras=None):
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
    if orden is not None:
        for padre,motivo in orden.pendientes.items():
            padres_pendientes[padre].add(motivo)
        por_padre = defaultdict(set)
        for k in relaciones.relaciones:
            por_padre[k[0]].add(k)
        for padre in por_padre.keys() | orden.ordenes.keys():
            secuencia = orden.ordenes.get(padre,())
            if set(secuencia) != por_padre.get(padre,set()):
                padres_pendientes[padre].add("Orden y relaciones no coinciden.")
            elif padre in grupos:
                grupos[padre] = [relaciones.relaciones[k] for k in secuencia
                                 if relaciones.relaciones[k].clase not in
                                 ("jerarquia","jerarquia_con_valor")]
        incidencias["ordenes recuperados"] = len(orden.ordenes)
        incidencias["ordenes pendientes"] = len(orden.pendientes)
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
    incidencias["conceptos recuperados en revisión"] = len(getattr(economia,"conceptos_en_revision",{}))
    incidencias["relaciones recuperadas"] = len(relaciones.relaciones)
    incidencias["relaciones pendientes"] = len(relaciones.pendientes)
    incidencias["textos recuperados"] = len(textos.textos)
    incidencias["textos pendientes"] = len(textos.pendientes)
    incidencias["textos sin concepto recuperado"] = len(textos.textos.keys()-conceptos.keys())
    incidencias["descomposiciones conciliadas"] = sum(x.coincide for x in conciliaciones.values())
    incidencias["descomposiciones con diferencias"] = sum(not x.coincide for x in conciliaciones.values())
    incidencias["padres pendientes"] = len(padres_pendientes)
    incidencias["asociaciones de palabras"] = len(palabras or {})
    return CatalogoV8(tuple(tablas), economia, relaciones, textos,
                      MappingProxyType(conciliaciones),
                      MappingProxyType({k: tuple(sorted(v)) for k,v in padres_pendientes.items()}),
                      MappingProxyType(dict(incidencias)), orden, directorios, palabras)


def leer_catalogo_v8(ruta, *, exigir_directorio=True):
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
                    if n.suffix.lower() == ".pt8":
                        k = n.stem[-1:].upper()
                        if k in miembros:
                            raise FormatoCYPInvalido("Tabla duplicada.")
                        miembros[k] = i
                if not {"B","C","R"} <= set(miembros):
                    raise FormatoCYPInvalido("Tablas económicas incompletas.")
                metadatos = {t.identificador:t for t in tablas}
                for k,i in miembros.items():
                    if k not in "BCRH" and auxiliar_con_datos(z.read(i),metadatos[k].bytes_pagina):
                        raise FormatoCYPInvalido("Tabla auxiliar con datos aún no interpretados: "+k)
                datos = {k:z.read(i) for k,i in miembros.items() if k in "BCRH"}
                directorios = {}
                if exigir_directorio:
                    for k in datos:
                        activo = seleccionar_paginas_activas(datos[k],k)
                        datos[k] = activo.datos
                        directorios[k] = (activo.generacion, activo.directorios,
                                          activo.paginas_activas)
                economia = leer_economia_v8(datos["C"], exigir_indice=True)
                relaciones = leer_relaciones_v8(datos["R"], conservar_ocurrencias=True)
                textos = leer_textos_v8(datos["B"])
                orden = leer_orden_v8(datos["R"])
                palabras = leer_palabras_v8(datos["H"]) if "H" in datos else None
        return auditar_catalogo(economia, relaciones, textos, tablas,
                               orden=orden, directorios=MappingProxyType(directorios),
                               palabras=palabras)
    except (OSError, EOFError, BadZipFile, RuntimeError, NotImplementedError) as e:
        raise FormatoCYPInvalido("Conjunto no legible.") from e
