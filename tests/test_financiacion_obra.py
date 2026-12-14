# SPDX-License-Identifier: GPL-3.0-or-later
from datetime import date,timedelta
from decimal import Decimal as D
import pytest
from core.comparar_presupuestos import ComparacionInvalida
from core.tesoreria_obra import Flujo
from core.financiacion_obra import LineaCredito,simular_linea_credito

I=date(2026,1,1)

def f(dias,clase,importe):
    return Flujo(I+timedelta(days=dias),clase,D(importe),clase)

def test_linea_interes_simple_y_amortizacion():
    flujos=(f(0,"Pago operativo",100),f(10,"Cobro contractual",120))
    linea=LineaCredito(D(100),D(".365"),D(0),I+timedelta(days=10))
    r=simular_linea_credito(flujos,I,D(0),D(0),linea)
    assert r["costes_financieros"]==D("1.00")
    assert r["deuda_final"]==0 and r["maximo_utilizado"]==100
    assert r["resultado"]["saldo_final"]==19
    assert r["resultado"]["deficit_residual"]==0
    assert r["original"]["financiacion_necesaria"]==100
    assert r["original"]["saldo_final"]==20
    assert r["resultado"]["van_operativo"]==r["original"]["van_operativo"]
    assert flujos==(f(0,"Pago operativo",100),f(10,"Cobro contractual",120))

def test_linea_limite_y_liquidacion_mensual():
    flujos=(f(0,"Pago operativo",100),)
    linea=LineaCredito(D(60),D(".365"),D(2),date(2026,2,2))
    r=simular_linea_credito(flujos,I,D(0),D(0),linea)
    assert r["maximo_utilizado"]==60 and r["deuda_final"]==60
    assert r["limite_disponible"]==0
    # 30 días hasta 31 enero, 2 hasta 2 febrero; 0,06 EUR/día.
    assert r["costes_financieros"]==D("3.92")
    assert r["resultado"]["saldo_final"]==D("-43.92")
    assert r["resultado"]["deficit_residual"]==D("43.92")
    assert [c.intereses_pagados for c in r["cierres"] if c.intereses_pagados]==[D("1.80"),D(".12")]

def test_linea_horizonte_y_rechazos():
    flujos=(f(0,"Pago operativo",10),f(1,"Cobro contractual",20))
    l=LineaCredito(D(20),D(0),D(0),date(2026,3,1))
    r=simular_linea_credito(flujos,I,D(0),D(0),l)
    assert r["resultado"]["periodos"][-1].mes=="2026-03"
    assert r["deuda_final"]==0 and r["resultado"]["saldo_final"]==10
    for linea in (LineaCredito(D(-1),D(0),D(0),I),LineaCredito(D(20),D("NaN"),D(0),I),
                  LineaCredito(D(20),D(0),D(".001"),I),LineaCredito(D(20),D(0),D(0),I)):
        with pytest.raises(ComparacionInvalida):
            simular_linea_credito(flujos,I,D(0),D(0),linea)
    with pytest.raises(ComparacionInvalida):
        simular_linea_credito(flujos+(f(1,"Disposición de financiación",5),),I,D(0),D(0),l)

def test_linea_reutiliza_capacidad_y_cierra_intereses():
    flujos=(f(0,"Pago operativo",100),f(1,"Cobro contractual",100),
            f(2,"Pago operativo",100),f(3,"Cobro contractual",110))
    l=LineaCredito(D(100),D(".365"),D(0),I+timedelta(days=3))
    r=simular_linea_credito(flujos,I,D(0),D(0),l)
    assert r["resultado"]["disposiciones"]==200
    assert r["resultado"]["amortizaciones"]==200
    assert r["maximo_utilizado"]==100
    assert r["costes_financieros"]==D(".20")
    assert r["resultado"]["saldo_final"]==D("9.80")
