# SPDX-License-Identifier: GPL-3.0-or-later
"""Sensibilidad financiera sin alterar los escenarios de origen."""
from dataclasses import dataclass, replace
from decimal import Decimal as D, ROUND_HALF_UP, localcontext
from core.comparar_presupuestos import ComparacionInvalida
from core.finanzas_ofertas import analizar_finanzas
from core.tesoreria_obra import analizar_tesoreria, simular_retraso_cobros, CLASES
from core.financiacion_obra import simular_linea_credito


@dataclass(frozen=True)
class HipotesisTesoreria:
    nombre: str
    retraso_cobros: int = 0
    variacion_costes: D = D(0)
    variacion_tin: D = D(0)
    variacion_descuento: D = D(0)


def _variacion(v, minimo, maximo):
    if not isinstance(v, D) or not v.is_finite() or not minimo <= v <= maximo:
        raise ComparacionInvalida("Variación financiera fuera del intervalo admitido.")
    return v


def sensibilidad_tesoreria(flujos, fecha_base, saldo_inicial, tasa_anual,
                          hipotesis, decimales=2, linea=None):
    """Variaciones relativas de costes y absolutas de tasas (tanto por uno).

    Los retrasos afectan únicamente a los cobros contractuales. No se amplía
    automáticamente el vencimiento del crédito. Las filas son independientes.
    """
    flujos = tuple(flujos)
    hipotesis = tuple(hipotesis)
    if len(hipotesis) > 12:
        raise ComparacionInvalida("Se admiten hasta doce hipótesis por cálculo.")
    def calcular(fs, tasa, credito):
        if credito is None:
            return analizar_tesoreria(fs, fecha_base, saldo_inicial, tasa, decimales)
        return simular_linea_credito(fs, fecha_base, saldo_inicial, tasa, credito, decimales)
    def resumen(r):
        x = r.get("resultado", r)
        return dict(saldo_final=x["saldo_final"], necesidad=x["financiacion_necesaria"],
                    deficit=x["deficit_residual"], van=x["van_operativo"],
                    tir=x["tir_operativa"], costes_financieros=x["costes_financieros"],
                    deuda_final=r.get("deuda_final", x["disposicion_neta_final"]))
    base = resumen(calcular(flujos, tasa_anual, linea))
    filas = [dict(nombre="Base", **base, diferencia_van=D(0), diferencia_necesidad=D(0))]
    nombres = {"base"}
    q = D(1).scaleb(-decimales)
    for h in hipotesis:
        if not isinstance(h, HipotesisTesoreria) or not isinstance(h.nombre, str):
            raise ComparacionInvalida("Hipótesis de tesorería no válida.")
        nombre = h.nombre.strip()
        if not 1 <= len(nombre) <= 160 or nombre.casefold() in nombres:
            raise ComparacionInvalida("Nombre de hipótesis vacío, excesivo o duplicado.")
        nombres.add(nombre.casefold())
        coste = _variacion(h.variacion_costes, D(-1), D(10))
        tin = _variacion(h.variacion_tin, D(-10), D(10))
        descuento = _variacion(h.variacion_descuento, D(-10), D(10))
        if linea is None and tin:
            raise ComparacionInvalida("No hay línea de crédito cuya tasa pueda modificarse.")
        try:
            fs = simular_retraso_cobros(flujos, h.retraso_cobros)
        except OverflowError as e:
            raise ComparacionInvalida("El retraso excede el calendario admitido.") from e
        with localcontext() as ctx:
            ctx.prec = 50
            fs = tuple(replace(f, importe=(f.importe * (1 + coste)).quantize(q, rounding=ROUND_HALF_UP))
                       if f.clase == CLASES[2] else f for f in fs)
        credito = replace(linea, tin_anual=linea.tin_anual + tin) if linea is not None else None
        r = resumen(calcular(fs, tasa_anual + descuento, credito))
        filas.append(dict(nombre=nombre, **r, diferencia_van=r["van"]-base["van"],
                          diferencia_necesidad=r["necesidad"]-base["necesidad"]))
    return tuple(filas)


def sensibilidad_ofertas(archivo, escenarios, fecha_base, tasas):
    """Coste actualizado para cada tasa común; conserva los empates."""
    tasas = tuple(tasas)
    escenarios = tuple(escenarios)
    if not 1 <= len(tasas) <= 12:
        raise ComparacionInvalida("Indique entre una y doce tasas de descuento.")
    vistas = set()
    filas = []
    for tasa in tasas:
        _variacion(tasa, D("-.99"), D(10))
        if tasa in vistas:
            raise ComparacionInvalida("Tasa de descuento duplicada.")
        vistas.add(tasa)
        resultados = analizar_finanzas(archivo, escenarios, fecha_base, tasa)
        mejor = min(r.valor_actual for r in resultados)
        filas.extend(dict(tasa=tasa, oferta_id=r.oferta_id, nominal=r.total_nominal,
                          valor_actual=r.valor_actual, diferencia_minimo=r.valor_actual-mejor,
                          menor_coste=r.valor_actual == mejor) for r in resultados)
    return tuple(filas)
