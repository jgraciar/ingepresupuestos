# SPDX-License-Identifier: GPL-3.0-or-later
"""Tesorería del contratista: flujos fechados, financiación explícita y rentabilidad."""
from dataclasses import dataclass, replace
from datetime import date, timedelta
from decimal import Decimal as D, localcontext, ROUND_HALF_UP, DecimalException
from collections import defaultdict
from core.comparar_presupuestos import ComparacionInvalida

CLASES=("Cobro contractual","Otro cobro","Pago operativo","Disposición de financiación",
        "Amortización de principal","Coste financiero")
ENTRADAS=(CLASES[0],CLASES[1],CLASES[3])
OPERATIVOS=CLASES[:3]

@dataclass(frozen=True)
class Flujo:
    fecha: date
    clase: str
    importe: D
    concepto: str

@dataclass(frozen=True)
class Periodo:
    mes: str
    cobros: D
    pagos: D
    disposiciones: D
    amortizaciones: D
    costes_financieros: D
    saldo_operativo: D
    saldo_final: D
    saldo_minimo: D

def _fecha(x):
    if type(x) is not date:
        raise ComparacionInvalida("Fecha de tesorería no válida.")
    return x

def _importe(x,q):
    if not isinstance(x,D) or not x.is_finite() or not D(0)<=x<=D("1e15") or x!=x.quantize(q):
        raise ComparacionInvalida("Importe no válido o precisión monetaria incompatible.")
    return x

def _va(pares, inicio, tasa):
    return sum((v/(1+tasa)**(D((f-inicio).days)/365) for f,v in pares),D(0))

def _tir(pares,inicio):
    # Una sola alternancia de signo en los flujos netos fechados evita
    # presentar una raíz arbitraria cuando existen posibles TIR múltiples.
    signos=[v>0 for _,v in pares if v]
    if sum(a!=b for a,b in zip(signos,signos[1:]))!=1:
        return None,"Sin una única alternancia de signo"
    a,b=D("-.99"),D("100")
    fa,fb=_va(pares,inicio,a),_va(pares,inicio,b)
    if not fa:
        return a,"Calculada"
    if not fb:
        return b,"Calculada"
    if (fa>0)==(fb>0):
        return None,"Raíz fuera del intervalo -99 % a 10000 %"
    for _ in range(100):
        m=(a+b)/2
        fm=_va(pares,inicio,m)
        if not fm:
            a=b=m
            break
        if (fm>0)==(fa>0):
            a,fa=m,fm
        else:
            b=m
    return ((a+b)/2).quantize(D(".00000001"),rounding=ROUND_HALF_UP),"Calculada"

def analizar_tesoreria(flujos, fecha_base, saldo_inicial, tasa_anual, decimales=2):
    """Saldos al cierre de cada día; no se presume el orden intradiario.

    VAN y TIR de flujos operativos antes de financiación, sin incluir saldo
    inicial ni disposiciones, amortizaciones o costes financieros. El saldo
    operativo excluye estos tres últimos; el saldo de tesorería sí los incluye.
    No se calculan intereses de una línea de crédito sin sus condiciones.
    """
    inicio=_fecha(fecha_base)
    if type(decimales) is not int or not 0<=decimales<=6:
        raise ComparacionInvalida("Precisión monetaria no válida.")
    q=D(1).scaleb(-decimales)
    saldo=_importe(saldo_inicial,q)
    if not isinstance(tasa_anual,D) or not tasa_anual.is_finite() or not D("-.99")<=tasa_anual<=D("10"):
        raise ComparacionInvalida("Tasa de descuento no válida.")
    flujos=tuple(flujos)
    if not 1<=len(flujos)<=10000:
        raise ComparacionInvalida("Se requieren entre 1 y 10000 movimientos.")
    dias=defaultdict(lambda:[D(0)]*6)
    for f in flujos:
        if not isinstance(f,Flujo) or f.clase not in CLASES:
            raise ComparacionInvalida("Movimiento o clase no válida.")
        if not 0<=(_fecha(f.fecha)-inicio).days<=10958:
            raise ComparacionInvalida("Movimiento anterior al inicio o plazo superior a 30 años.")
        _importe(f.importe,q)
        if not isinstance(f.concepto,str) or not f.concepto.strip() or len(f.concepto)>250:
            raise ComparacionInvalida("Identificar cada movimiento.")
        dias[f.fecha][CLASES.index(f.clase)]+=f.importe
    operativo=saldo
    real=saldo
    minimo_op=saldo
    minimo_real=saldo
    fecha_min_op=inicio
    fecha_min_real=inicio
    maximo_deuda=D(0)
    deuda_neta=D(0)
    tot=[D(0)]*6
    pares=[]
    detalle=[]
    periodos=[]
    mes=date(inicio.year,inicio.month,1)
    fin=max(dias)
    with localcontext() as ctx:
        ctx.prec=100
        while mes<=fin:
            siguiente=date(mes.year+(mes.month==12),mes.month%12+1,1)
            valores=[D(0)]*6
            minimo_mes=real
            for f in sorted(k for k in dias if mes<=k<siguiente):
                v=dias[f]
                neto=v[0]+v[1]-v[2]
                operativo+=neto
                real+=neto+v[3]-v[4]-v[5]
                deuda_neta+=v[3]-v[4]
                maximo_deuda=max(maximo_deuda,deuda_neta)
                pares.append((f,neto))
                if operativo<minimo_op:
                    minimo_op,fecha_min_op=operativo,f
                if real<minimo_real:
                    minimo_real,fecha_min_real=real,f
                minimo_mes=min(minimo_mes,real)
                valores=[a+b for a,b in zip(valores,v)]
                detalle.append((f,*v,operativo,real))
            tot=[a+b for a,b in zip(tot,valores)]
            periodos.append(Periodo(mes.strftime("%Y-%m"),valores[0]+valores[1],
                valores[2],valores[3],valores[4],valores[5],operativo,real,minimo_mes))
            mes=siguiente
        try:
            van=_va(pares,inicio,tasa_anual).quantize(q,rounding=ROUND_HALF_UP)
            tir,estado_tir=_tir(pares,inicio)
        except DecimalException as e:
            raise ComparacionInvalida("Cálculo financiero fuera de rango.") from e
    return dict(periodos=tuple(periodos),detalle=tuple(detalle),flujos=tuple(sorted(flujos,key=lambda f:f.fecha)),
        saldo_inicial=saldo,saldo_final=real,saldo_operativo=operativo,
        cobros_contractuales=tot[0],otros_cobros=tot[1],pagos_operativos=tot[2],
        disposiciones=tot[3],amortizaciones=tot[4],costes_financieros=tot[5],
        financiacion_necesaria=max(D(0),-minimo_op),fecha_necesidad=fecha_min_op,
        deficit_residual=max(D(0),-minimo_real),fecha_deficit=fecha_min_real,
        maximo_disposicion_neta=maximo_deuda,disposicion_neta_final=deuda_neta,
        van_operativo=van,tir_operativa=tir,estado_tir=estado_tir)

def simular_retraso_cobros(flujos,dias):
    """Desplaza solo cobros contractuales; no altera el calendario original."""
    if type(dias) is not int or not 0<=dias<=3650:
        raise ComparacionInvalida("Retraso no válido.")
    return tuple(replace(f,fecha=f.fecha+timedelta(days=dias)) if f.clase==CLASES[0] else f
                 for f in flujos)
