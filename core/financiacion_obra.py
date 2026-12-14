# SPDX-License-Identifier: GPL-3.0-or-later
"""Simulación explícita de una línea de crédito renovable para una obra."""
from dataclasses import dataclass
from datetime import date,timedelta
from decimal import Decimal as D, localcontext, ROUND_HALF_UP
from collections import defaultdict
from core.comparar_presupuestos import ComparacionInvalida
from core.tesoreria_obra import Flujo,CLASES,OPERATIVOS,analizar_tesoreria,_fecha,_importe

@dataclass(frozen=True)
class LineaCredito:
    limite: D
    tin_anual: D
    comision_apertura: D
    fecha_fin: date

@dataclass(frozen=True)
class CierreCredito:
    fecha: date
    deuda: D
    saldo: D
    intereses_pagados: D
    disposiciones: D
    amortizaciones: D

def simular_linea_credito(flujos, fecha_base, saldo_inicial, tasa_descuento, linea, decimales=2):
    """Línea renovable con disposiciones y amortizaciones automáticas al cierre.

    TIN simple ACT/365, sobre principal al cierre del día anterior.
    Liquidación mensual y al fin del horizonte. Comisión fija inicial.
    Se dispone hasta el límite; el excedente de caja amortiza principal.
    El saldo negativo residual no se oculta. Sin deuda inicial, sin reserva
    mínima y sin vencimiento anticipado ni capitalización automática.
    El principal pendiente al fin del horizonte no se considera pagado.
    """
    if not isinstance(linea,LineaCredito):
        raise ComparacionInvalida("Condiciones de crédito no válidas.")
    inicio=_fecha(fecha_base)
    fin=_fecha(linea.fecha_fin)
    if not 0<= (fin-inicio).days<=10958 or fin.year==9999:
        raise ComparacionInvalida("Horizonte de financiación no válido.")
    if type(decimales) is not int or not 0<=decimales<=6:
        raise ComparacionInvalida("Precisión monetaria no válida.")
    q=D(1).scaleb(-decimales)
    limite=_importe(linea.limite,q)
    comision=_importe(linea.comision_apertura,q)
    tasa=linea.tin_anual
    if not isinstance(tasa,D) or not tasa.is_finite() or not D(0)<=tasa<=D(10):
        raise ComparacionInvalida("TIN anual fuera del intervalo 0 % a 1000 %.")
    flujos=tuple(flujos)
    # Validar los datos originales con el mismo criterio de tesorería.
    original=analizar_tesoreria(flujos,inicio,saldo_inicial,tasa_descuento,decimales)
    if any(f.clase not in OPERATIVOS or f.fecha>fin for f in flujos):
        raise ComparacionInvalida("Usar exclusivamente flujos operativos dentro del horizonte; no duplicar financiación.")
    netos=defaultdict(lambda:D(0))
    for f in flujos:
        netos[f.fecha]+=f.importe if f.clase in CLASES[:2] else -f.importe
    saldo=saldo_inicial
    deuda=D(0)
    interes=D(0)
    costes=D(0)
    max_deuda=D(0)
    generado=[]
    cierres=[]
    f=inicio
    def red(v):
        return v.quantize(q,rounding=ROUND_HALF_UP)
    with localcontext() as ctx:
        ctx.prec=50
        while f<=fin:
            # La deuda del día anterior devenga un día hasta esta fecha.
            interes+=deuda*tasa/365
            saldo+=netos[f]
            disposicion=amortizacion=liquidado=D(0)
            if f==inicio and comision:
                generado.append(Flujo(f,CLASES[5],comision,"Comisión de apertura"))
                saldo-=comision
                costes+=comision
            cierre=f==fin or (f+timedelta(days=1)).month!=f.month
            if cierre:
                liquidado=red(interes)
                interes=D(0)
                if liquidado:
                    generado.append(Flujo(f,CLASES[5],liquidado,"Liquidación de intereses"))
                    saldo-=liquidado
                    costes+=liquidado
            if saldo<0:
                disposicion=min(-saldo,limite-deuda)
                if disposicion:
                    generado.append(Flujo(f,CLASES[3],disposicion,"Disposición automática de crédito"))
                    deuda+=disposicion
                    saldo+=disposicion
            elif saldo>0 and deuda:
                amortizacion=min(saldo,deuda)
                generado.append(Flujo(f,CLASES[4],amortizacion,"Amortización automática de crédito"))
                deuda-=amortizacion
                saldo-=amortizacion
            max_deuda=max(max_deuda,deuda)
            if cierre or disposicion or amortizacion:
                cierres.append(CierreCredito(f,deuda,saldo,liquidado,disposicion,amortizacion))
            f+=timedelta(days=1)
    # Añadir un hito de importe cero si el último movimiento es anterior
    # al cierre para que la previsión mensual cubra todo el horizonte.
    ampliados=flujos+tuple(generado)
    if max(f.fecha for f in ampliados)<fin:
        ampliados+=(Flujo(fin,CLASES[2],D(0),"Cierre del horizonte"),)
    resultado=analizar_tesoreria(ampliados,inicio,saldo_inicial,tasa_descuento,decimales)
    if resultado["saldo_final"]!=saldo or resultado["disposicion_neta_final"]!=deuda:
        raise ComparacionInvalida("No concilian los saldos de financiación.")
    return dict(original=original,resultado=resultado,flujos_generados=tuple(generado),
                flujos_completos=ampliados,cierres=tuple(cierres),linea=linea,
                deuda_final=deuda,maximo_utilizado=max_deuda,
                limite_disponible=limite-deuda,costes_financieros=costes)
