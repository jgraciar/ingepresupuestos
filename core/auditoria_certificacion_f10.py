# SPDX-License-Identifier: GPL-3.0-or-later
"""Contraste de importes por fase de la variante histórica 10/2.

El precio actual de concepto se usa solo para comprobar una hipótesis; no
se sustituye un precio histórico desconocido. No genera certificaciones.
"""
from collections import defaultdict
from dataclasses import dataclass
from decimal import Decimal as D, ROUND_HALF_UP, localcontext
from core.certificacion_moderna_f10 import leer_fechas_f10, leer_relaciones_fase_f10
from core.campos_conceptos_modernos import leer_campos_conceptos
from core.acumulados_mediciones_modernas import leer_acumulados_modernos


def _r2(v):
    return v.quantize(D('0.01'), rounding=ROUND_HALF_UP) if v is not None else None


@dataclass(frozen=True)
class PartidaFaseAuditada:
    padre: bytes
    hijo: bytes
    cantidad: D
    precio_actual_1: D | None
    importe_hipotesis: D | None
    mediciones_secundarias: tuple[D | None, ...]


@dataclass(frozen=True)
class FaseAuditada:
    numero: int
    fecha: bytes
    importe_calendario: D | None
    importe_raiz: D | None
    partidas: tuple[PartidaFaseAuditada, ...]
    total_partidas_hipotesis: D | None
    relaciones_de_otros_padres: tuple[tuple[bytes, bytes, D | None], ...]
    incidencias: tuple[str, ...]


@dataclass(frozen=True)
class AuditoriaCertificaciones:
    fases: tuple[FaseAuditada, ...]
    total_raiz: D | None
    acumulado_concepto_raiz: D | None
    importacion_autorizada: bool = False


def auditar_fases(fechas, relaciones, conceptos, mediciones, *, raiz=(b'###', b'$$$$RAIZ$$$$')):
    cs = {c.codigo: c for c in conceptos}
    if len(cs) != len(conceptos): raise ValueError('Conceptos duplicados.')
    if raiz[1] not in cs: raise ValueError('Concepto raíz ausente.')
    calendario = {}
    for f in fechas:
        if f.clase != 5: continue
        if f.numero is None or f.numero in calendario: raise ValueError('Fase de calendario ambigua.')
        calendario[f.numero] = f
    grupos = defaultdict(list); claves = set()
    for r in relaciones:
        if r.clase != 2: continue
        k = (r.fase, r.padre, r.hijo)
        if k in claves or r.fase not in calendario: raise ValueError('Relación de fase no conciliada con calendario.')
        claves.add(k); grupos[r.fase].append(r)
    ms = defaultdict(list)
    for m in mediciones:
        i = dict(m.indicadores)
        if i.get(0) == 3 and i.get(1) is not None:
            ms[i[1], m.medicion.padre, m.medicion.hijo].append(dict(m.acumulados).get(1))
    fases = []
    with localcontext() as ctx:
        ctx.prec = 64
        for n, f in sorted(calendario.items()):
            cal = _r2(dict(f.campos).get((8, 1)))
            rs = grupos[n]; incidencias = []; partidas = []; otros = []
            por_padre = defaultdict(list)
            for r in rs: por_padre[r.padre].append(r)
            rr = [r for r in rs if (r.padre, r.hijo) == raiz]
            ir = _r2(dict(rr[0].campos).get((7, 1))) if rr else None
            if cal != ir: incidencias.append('calendario_raiz_discrepantes')
            if rs and ir is None: incidencias.append('raiz_sin_importe')
            # Solo se recorre el árbol bajo la raíz observada, no todas las
            # relaciones de fase (pueden existir otros padres del capítulo).
            visitadas = set(); pila = [raiz[1]] if rr else []; nodos = set(pila)
            while pila:
                padre = pila.pop()
                for r in por_padre[padre]:
                    k = (r.padre, r.hijo)
                    if k == raiz: continue
                    visitadas.add(k); v = dict(r.campos)
                    q = v.get((6, 1))
                    if q is not None:
                        c = cs.get(r.hijo); p = c.precio_1 if c is not None else None
                        if p is None: incidencias.append('precio_actual_ausente')
                        mm = tuple(ms.get((n,*k), ()))
                        if len(mm) != 1 or mm[0] != q: incidencias.append('medicion_secundaria_no_conciliada')
                        partidas.append(PartidaFaseAuditada(*k,q,p,_r2(q*p) if p is not None else None,mm))
                    else:
                        if r.hijo in nodos:
                            incidencias.append('jerarquia_ambigua'); continue
                        nodos.add(r.hijo); pila.append(r.hijo)
            for r in rs:
                k = (r.padre,r.hijo)
                if k != raiz and k not in visitadas:
                    otros.append((*k,_r2(dict(r.campos).get((7,1)))))
            total = sum((p.importe_hipotesis for p in partidas),D(0)) if partidas and all(p.importe_hipotesis is not None for p in partidas) else None
            if total != ir: incidencias.append('partidas_raiz_no_conciliadas')
            fases.append(FaseAuditada(n,f.fecha,cal,ir,tuple(partidas),total,tuple(otros),tuple(incidencias)))
        importes = [f.importe_raiz for f in fases if f.importe_raiz is not None]
        total = sum(importes,D(0)) if importes else None
        return AuditoriaCertificaciones(tuple(fases),total,_r2(cs[raiz[1]].precio_1))


def auditar_certificaciones_f10(datos):
    return auditar_fases(leer_fechas_f10(datos),leer_relaciones_fase_f10(datos),
                        leer_campos_conceptos(datos),leer_acumulados_modernos(datos))
