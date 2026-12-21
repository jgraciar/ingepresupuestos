# SPDX-License-Identifier: GPL-3.0-or-later
"""Auditoría de identidad y estructura de obras nativas antes de convertir.

Los códigos de concepto de algunas revisiones históricas se truncan.
El identificador físico permite contar registros, no atribuir unívocamente
relaciones con códigos colisionados. No se inventan sufijos ni precios.
"""
from collections import Counter, defaultdict, deque
from dataclasses import dataclass
import struct
from core.lector_cyp import FormatoCYPInvalido
from core.mediciones_pzh import validar_cabecera_pzh
from core.relaciones_pzh import leer_relaciones_pzh


@dataclass(frozen=True)
class IdentidadConcepto:
    identificador: int
    codigo: bytes
    offset: int


def leer_identidades_pzh(datos):
    validar_cabecera_pzh(datos)
    n, inicio, fin, _ = struct.unpack_from("<4I", datos, 34)
    siguiente = struct.unpack_from("<I", datos, 126)[0]
    if not (n <= 1_000_000 and 570 <= inicio <= fin <= siguiente <= len(datos)
            and fin + 17*n <= siguiente):
        raise FormatoCYPInvalido("Directorio de conceptos incoherente.")
    registros = {}
    ids = set()
    p = inicio
    while p < fin:
        if p+8 > fin or len(registros) >= n:
            raise FormatoCYPInvalido("Cabecera de concepto truncada.")
        l, i = struct.unpack_from("<2I", datos, p)
        hasta = p+8+l
        if not 13 <= l <= 65536 or hasta > fin or i >= n or i in ids:
            raise FormatoCYPInvalido("Identidad de concepto incoherente.")
        k = datos[p+8:p+21].rstrip(b" ")
        if not k or any(x < 32 or x == 127 for x in k):
            raise FormatoCYPInvalido("Código de concepto no válido.")
        registros[p] = IdentidadConcepto(i,k,p)
        ids.add(i)
        p = hasta
    if len(registros) != n or p != fin:
        raise FormatoCYPInvalido("Número de conceptos no corroborado.")
    vistos = set()
    for i in range(n):
        e = datos[fin+17*i:fin+17*(i+1)]
        ptr = struct.unpack_from("<I", e, 13)[0]
        if ptr in vistos or ptr not in registros or registros[ptr].codigo != e[:13].rstrip(b" "):
            raise FormatoCYPInvalido("Índice de conceptos incoherente.")
        vistos.add(ptr)
    # Algunas revisiones añaden un índice disperso tras el índice completo.
    # Sus punteros son identificadores de registro, no offsets físicos.
    # Se admite exclusivamente el patrón corroborado en originales: una
    # entrada cada floor(n/256) identificadores, con código e ID exactos.
    # El índice principal sigue sujeto a una biyección completa.
    final_principal = fin + 17*n
    if siguiente != final_principal:
        paso = n//256
        if not paso or siguiente-final_principal != 17*((n-1)//paso):
            raise FormatoCYPInvalido("Longitud de índice auxiliar incoherente.")
        por_id = {c.identificador:c.codigo for c in registros.values()}
        for p, ident in zip(range(final_principal,siguiente,17),range(paso,n,paso)):
            e = datos[p:p+17]
            if (struct.unpack_from("<I",e,13)[0] != ident
                    or e[:13].rstrip(b" ") != por_id[ident]):
                raise FormatoCYPInvalido("Índice auxiliar de conceptos incoherente.")
    return tuple(registros.values())


def auditar_jerarquia(conceptos, relaciones):
    frecuencias = Counter(c.codigo for c in conceptos)
    duplicados = {k:v for k,v in sorted(frecuencias.items()) if v>1}
    pares = Counter((r.padre,r.hijo) for r in relaciones)
    desconocidos = sorted({k for par in pares for k in par if k not in frecuencias})
    ambiguas = sum(n for (a,b),n in pares.items() if a in duplicados or b in duplicados)
    vertices = {k for par in pares for k in par if k in frecuencias}
    hijos = defaultdict(set)
    indeg = {k:0 for k in vertices}
    for a,b in pares:
        if a in vertices and b in vertices and b not in hijos[a]:
            hijos[a].add(b)
            indeg[b]+=1
    raices = sorted(k for k,v in indeg.items() if v==0)
    cola = deque(raices)
    procesados = 0
    while cola:
        k = cola.popleft()
        procesados += 1
        for b in hijos[k]:
            indeg[b]-=1
            if indeg[b]==0:
                cola.append(b)
    resto = sorted(k for k,v in indeg.items() if v)
    return {
        "registros_conceptos":len(conceptos), "codigos_distintos":len(frecuencias),
        "codigos_colisionados":duplicados, "exceso_registros":len(conceptos)-len(frecuencias),
        "relaciones":len(relaciones), "relaciones_repetidas":sum(n-1 for n in pares.values()),
        "relaciones_ambiguas":ambiguas, "codigos_ausentes":tuple(desconocidos),
        "raices":tuple(raices), "conceptos_sin_relaciones":tuple(sorted(frecuencias.keys()-vertices)),
        "nodos_no_ordenables":tuple(resto),
        "identidad_y_grafo_sin_ambiguedad":not(duplicados or desconocidos or resto or any(n>1 for n in pares.values())) and bool(vertices) and len(raices)==1,
        "importacion_autorizada":False,
    }


def auditar_estructura_pzh(datos):
    return auditar_jerarquia(leer_identidades_pzh(datos),leer_relaciones_pzh(datos))
