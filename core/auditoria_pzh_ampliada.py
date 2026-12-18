# SPDX-License-Identifier: GPL-3.0-or-later
"""Contraste interno de cantidades y capítulos PZH, solo de auditoría.

La ampliación no cambia los modelos persistidos ni autoriza la importación.
Las sumas son hipótesis comprobables con la precisión indicada; no sustituyen
datos ausentes, relaciones ambiguas ni precios históricos.
"""
from collections import Counter, defaultdict
from dataclasses import dataclass
from decimal import Decimal as D, ROUND_HALF_UP, localcontext
from core.auditoria_estructura_pzh import leer_identidades_pzh, auditar_jerarquia
from core.mediciones_pzh import auditar_mediciones_pzh, leer_certificaciones_pzh
from core.relaciones_pzh import auditar_relaciones_pzh
from core.importes_certificados_pzh import auditar_conceptos_economicos_pzh
from core.lector_cyp import FormatoCYPInvalido


@dataclass(frozen=True)
class GrupoMedicionPZH:
    padre: bytes
    hijo: bytes
    lineas: int
    con_dimensiones: int
    marcadas: int
    suma_bruta: D | None
    suma_parciales_redondeados: D | None
    suma_sin_marca: D | None
    cantidad_nativa: D | None
    estado: str


@dataclass(frozen=True)
class CapituloPZH:
    codigo: bytes
    precio_declarado: D | None
    suma_parciales_conocidos: D | None
    relaciones: int
    incompletas: int
    estado: str


def _cuanto(decimales):
    if type(decimales) is not int or not 0 <= decimales <= 8:
        raise FormatoCYPInvalido('Precisión de medición no contrastada.')
    return D(1).scaleb(-decimales)


def _red(v, cuanto):
    return v.quantize(cuanto, rounding=ROUND_HALF_UP)


def _sumar(valores):
    return sum(valores, D(0)) if valores else None


def contrastar_grupos_medicion(mediciones, relaciones, identidades, *, decimales):
    """Compara multiconjuntos por pareja, sin resolver códigos colisionados.

    Una línea sin dimensiones conserva la ausencia; no se le asigna 1 ni 0.
    Se muestran el producto bruto, la suma redondeada por línea y la suma
    sin las líneas de marca 1 como evidencia diferenciada.
    """
    cuanto = _cuanto(decimales)
    ids = Counter(c.codigo for c in identidades)
    por_relacion = defaultdict(list)
    for r in relaciones:
        por_relacion[r.padre, r.hijo].append(r)
    grupos = defaultdict(list)
    for r in mediciones:
        grupos[r.medicion.padre, r.medicion.hijo].append(r)
    resultados = []
    with localcontext() as ctx:
        # Hasta cuatro dimensiones con magnitud máxima 10**15.
        ctx.prec = 100
        for (padre, hijo), filas in sorted(grupos.items()):
            vs = []
            sin_marca = []
            for fila in filas:
                m = fila.medicion
                dims = (m.unidades, m.longitud, m.anchura, m.altura)
                if any(v is not None and (not v.is_finite() or abs(v) > D('1e15')) for v in dims):
                    raise FormatoCYPInvalido('Dimensión fuera del alcance de auditoría.')
                parcial = m.parcial
                if parcial is None:
                    continue
                vs.append(parcial)
                if fila.marca == 0:
                    sin_marca.append(_red(parcial, cuanto))
            q = None
            total = _sumar([_red(v, cuanto) for v in vs])
            rs = por_relacion[padre, hijo]
            if ids[padre] != 1 or ids[hijo] != 1:
                estado = 'identidad_no_univoca'
            elif len(rs) != 1:
                estado = 'relacion_no_univoca'
            else:
                q = rs[0].cantidad_presupuesto
                if q is None:
                    estado = 'cantidad_ausente'
                elif total is None:
                    estado = 'sin_dimensiones'
                elif total == _red(q, cuanto):
                    estado = 'conciliado_a_precision'
                else:
                    estado = 'discrepancia'
            resultados.append(GrupoMedicionPZH(
                padre, hijo, len(filas), len(vs), sum(f.marca == 1 for f in filas),
                _sumar(vs), total, _sumar(sin_marca), q, estado))
    return tuple(resultados)


def contrastar_capitulos(conceptos, relaciones):
    """Contrasta clase 4 con precio redondeado y parcial a dos decimales.

    Un subtotal parcial con una relación ausente/ambigua nunca es un cierre.
    No se suma la certificación ni se introduce un precio cero ficticio.
    """
    ids = Counter(c.codigo for c in conceptos)
    cs = {c.codigo: c for c in conceptos if ids[c.codigo] == 1}
    por_padre = defaultdict(list)
    for r in relaciones:
        por_padre[r.padre].append(r)
    cuanto = D('.01')
    resultados = []
    with localcontext() as ctx:
        ctx.prec = 64
        for codigo, rs in sorted(por_padre.items()):
            c = cs.get(codigo)
            if c is None or dict(c.campos_previos).get(2) != b'\x04':
                continue
            parciales = []
            frecuencia_hijos = Counter(r.hijo for r in rs)
            for r in rs:
                hijo = cs.get(r.hijo)
                q = r.cantidad_presupuesto
                if frecuencia_hijos[r.hijo] != 1 or hijo is None or q is None or hijo.precio is None:
                    continue
                parciales.append(_red(q * _red(hijo.precio, cuanto), cuanto))
            total = _sumar(parciales)
            precio = c.precio
            inciertas = len(rs) - len(parciales)
            if inciertas:
                estado = 'incompleto'
            elif precio is None:
                estado = 'precio_ausente'
            elif total == _red(precio, cuanto):
                estado = 'conciliado_a_centimos'
            else:
                estado = 'discrepancia'
            resultados.append(CapituloPZH(codigo, precio, total, len(rs), inciertas, estado))
    return tuple(resultados)


def auditar_obra_pzh_ampliada(datos, *, decimales=2):
    identidades = leer_identidades_pzh(datos)
    relaciones = auditar_relaciones_pzh(datos)
    relaciones_base = tuple(r.relacion for r in relaciones)
    mediciones = auditar_mediciones_pzh(datos)
    conceptos = auditar_conceptos_economicos_pzh(datos)
    return {
        'jerarquia': auditar_jerarquia(identidades, relaciones_base),
        'grupos_medicion': contrastar_grupos_medicion(
            mediciones, relaciones_base, identidades, decimales=decimales),
        'capitulos': contrastar_capitulos(conceptos, relaciones_base),
        'lineas_certificadas': leer_certificaciones_pzh(datos),
        'mediciones': mediciones,
        'relaciones': relaciones,
        'conceptos': conceptos,
        'decimales_parcial': decimales,
        'importacion_autorizada': False,
    }
