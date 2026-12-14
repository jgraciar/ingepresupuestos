# SPDX-License-Identifier: GPL-3.0-or-later
"""Comparación financiera explícita de desembolsos del contratante.

No presume fechas, anticipos, financiación ni condiciones de adjudicación.
Los escenarios son independientes del archivo económico y no lo modifican.
"""
from dataclasses import dataclass
from datetime import date
from decimal import Decimal, localcontext, ROUND_HALF_UP, DecimalException
from core.comparar_presupuestos import ComparacionInvalida

D=Decimal

@dataclass(frozen=True)
class Pago:
    fecha: date
    importe: Decimal
    concepto: str
    adicional: bool=False

@dataclass(frozen=True)
class Escenario:
    oferta_id: int
    pagos: tuple[Pago, ...]

@dataclass(frozen=True)
class ResultadoFinanciero:
    oferta_id: int
    total_oferta: Decimal
    adicionales: Decimal
    total_nominal: Decimal
    valor_actual: Decimal
    diferencia_temporal: Decimal
    primer_pago: date
    ultimo_pago: date
    desembolso_maximo_diario: Decimal
    pagos: tuple[tuple[Pago, int, Decimal], ...]

def _fecha(x):
    if type(x) is not date:
        raise ComparacionInvalida("Fecha financiera no válida.")
    return x

def _decimal(x, nombre):
    if not isinstance(x,D) or not x.is_finite():
        raise ComparacionInvalida(f"{nombre}: se requiere un decimal finito.")
    return x

def analizar_finanzas(archivo, escenarios, fecha_base, tasa_anual):
    """Tasa efectiva anual expresada en tanto por uno; ACT/365 fijo.

    Perspectiva del contratante: los pagos son positivos. El valor actual
    del coste menor no implica una mejor oferta si difieren las prestaciones.
    Los costes adicionales deben identificarse y quedan fuera de la
    conciliación del precio contractual capturado.
    """
    from core.estadistica_ofertas import estructura_comparable
    estructura_comparable(archivo)
    inicio=_fecha(fecha_base)
    tasa=_decimal(tasa_anual,"Tasa efectiva anual")
    if not D("-0.99")<=tasa<=D("10"):
        raise ComparacionInvalida("Tasa fuera del intervalo admitido (-99 % a 1000 %).")
    por_id={o.proyecto_id:o for o in archivo.ofertas}
    precision=archivo.ofertas[0].comparacion.decimales
    if type(precision) is not int or not 0<=precision<=6:
        raise ComparacionInvalida("Precisión monetaria no válida.")
    quantum=D(1).scaleb(-precision)
    def red(x):
        return x.quantize(quantum,rounding=ROUND_HALF_UP)
    resultados=[]
    vistos=set()
    with localcontext() as ctx:
        ctx.prec=50
        for escenario in escenarios:
            if not isinstance(escenario,Escenario):
                raise ComparacionInvalida("Escenario financiero no válido.")
            pid=escenario.oferta_id
            if type(pid) is not int or pid not in por_id or pid in vistos:
                raise ComparacionInvalida("Oferta inexistente o escenario duplicado.")
            vistos.add(pid)
            oferta=por_id[pid]
            contractual=_decimal(oferta.comparacion.total_nuevo,"Total capturado")
            if contractual<0 or contractual!=red(contractual) or contractual>D("1e15"):
                raise ComparacionInvalida("Total capturado fuera del alcance financiero.")
            if not 1<=len(escenario.pagos)<=10000:
                raise ComparacionInvalida("Se requieren entre 1 y 10000 pagos por oferta.")
            for p in escenario.pagos:
                if not isinstance(p,Pago):
                    raise ComparacionInvalida("Pago no válido.")
                dias=(_fecha(p.fecha)-inicio).days
                if not 0<=dias<=36525:
                    raise ComparacionInvalida("Pago anterior a la fecha base o plazo superior a 100 años.")
                importe=_decimal(p.importe,"Importe")
                if importe<0 or importe>D("1e15") or importe!=red(importe):
                    raise ComparacionInvalida("Importe negativo o precisión monetaria incompatible.")
                if not isinstance(p.concepto,str) or not p.concepto.strip() or len(p.concepto)>250:
                    raise ComparacionInvalida("Identificar el concepto de cada pago.")
                if type(p.adicional) is not bool:
                    raise ComparacionInvalida("Clasificación de pago no válida.")
            pagos=tuple(sorted(escenario.pagos,key=lambda p:p.fecha))
            nominal=sum((p.importe for p in pagos if not p.adicional),D(0))
            extras=sum((p.importe for p in pagos if p.adicional),D(0))
            if nominal!=contractual:
                raise ComparacionInvalida(f"Oferta {pid}: el calendario contractual no concilia con el total capturado.")
            diario={}
            detalle=[]
            total_va=D(0)
            for p in pagos:
                dias=(p.fecha-inicio).days
                try:
                    va=p.importe/(D(1)+tasa)**(D(dias)/D(365))
                    total_va+=va
                    diario[p.fecha]=diario.get(p.fecha,D(0))+p.importe
                    detalle.append((p,dias,red(va)))
                except DecimalException as e:
                    raise ComparacionInvalida("Resultado financiero fuera de rango.") from e
            total=nominal+extras
            va=red(total_va)
            resultados.append(ResultadoFinanciero(pid,contractual,extras,total,va,
                red(total-va),pagos[0].fecha,pagos[-1].fecha,max(diario.values()),tuple(detalle)))
    if vistos!=set(por_id):
        raise ComparacionInvalida("Falta un calendario de pagos de alguna oferta.")
    orden={o.proyecto_id:i for i,o in enumerate(archivo.ofertas)}
    return tuple(sorted(resultados,key=lambda r:orden[r.oferta_id]))
