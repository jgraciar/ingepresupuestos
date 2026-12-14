# SPDX-License-Identifier: GPL-3.0-or-later
"""Adaptación de una instantánea documental de certificaciones a tesorería.

El horizonte de previsión empieza después de la fecha de corte. El saldo
inicial debe incluir los movimientos efectivos hasta el corte, que se
devuelven como evidencia separada y nunca se agregan automáticamente.
"""
from datetime import date
from decimal import Decimal as D, InvalidOperation
from core.comparar_presupuestos import ComparacionInvalida
from core.tesoreria_obra import Flujo

def _fecha(x):
    try:
        if type(x) is date:
            return x
        if not isinstance(x,str):
            raise ValueError()
        f=date.fromisoformat(x)
        if f.isoformat()!=x:
            raise ValueError()
        return f
    except (ValueError,TypeError):
        raise ComparacionInvalida("Fecha documental o prevista no válida.") from None

def _dinero(x):
    try:
        if not isinstance(x,(D,str)):
            raise ValueError()
        v=D(x)
        if not v.is_finite() or abs(v)>D("1e15") or v!=v.quantize(D(".01")):
            raise ValueError()
        return v
    except (InvalidOperation,ValueError):
        raise ComparacionInvalida("Importe documental no válido.") from None

def preparar_cobros(datos,corte,fechas_previstas=None,*,usar_vencimientos=False):
    """Proyección de saldos aprobados, con fechas expresas y trazabilidad.

    Los vencimientos confirmados futuros pueden adoptarse expresamente como
    hipótesis de cobro. No se asigna fecha automática a una factura
    vencida, una rectificación, una certificación sin factura o un reembolso.
    Los importes sin fecha quedan pendientes, no se pierden ni se simulan
    como cobros cero. Las certificaciones no aprobadas se muestran aparte.
    """
    corte=_fecha(corte)
    if not isinstance(datos,dict) or datos.get("version")!=1 or datos.get("moneda")!="EUR":
        raise ComparacionInvalida("Instantánea documental no compatible.")
    if datos.get("corte") and corte<_fecha(datos["corte"]):
        raise ComparacionInvalida("El corte precede al último documento de la instantánea vigente.")
    if type(usar_vencimientos) is not bool:
        raise ComparacionInvalida("Opción de vencimiento no válida.")
    fechas=dict(fechas_previstas or {})
    cuentas={}
    efectivos=[]
    previstos=[]
    pendientes=[]
    sin_aprobar=[]
    netos={}
    referencias=set()
    for c in datos["cuentas"]:
        n=c["certificacion"]
        if not ((type(n) is int and n>=1) or n in ("Final","Liquidación")) or n in cuentas:
            raise ComparacionInvalida("Certificación duplicada o no válida.")
        cuentas[n]=c
        netos[n]=D(0)
    for x in datos["efectivos"]:
        n=x["certificacion"]
        f=_fecha(x["fecha"])
        v=_dinero(x["importe"])
        ref=x["referencia"]
        if (n not in cuentas or v<=0 or f>corte or not isinstance(ref,str) or not ref.strip()
                or ref.casefold() in referencias or x["clase"] not in ("pago","reembolso")):
            raise ComparacionInvalida("Movimiento efectivo no conciliado o duplicado.")
        referencias.add(ref.casefold())
        cobro=x["clase"]=="pago"
        netos[n]+=v if cobro else -v
        efectivos.append(Flujo(f,"Cobro contractual" if cobro else "Pago operativo",v,
                         f"Certificación {n}: {ref}" if cobro and type(n) is int else (f"{n}: {ref}" if cobro else f"Reembolso {n}: {ref}")))
    otros=[]
    for x in datos.get("otros_efectivos",()):
        f=_fecha(x["fecha"])
        v=_dinero(x["importe"])
        ref=x["referencia"]
        if (x["clase"]!="Devolución de garantía en efectivo" or v<=0 or f>corte
                or not isinstance(ref,str) or not ref.strip() or ref.casefold() in referencias):
            raise ComparacionInvalida("Devolución efectiva no conciliada o duplicada.")
        referencias.add(ref.casefold())
        # Recuperación de efectivo inmovilizado, no ingreso operativo de obra.
        otros.append(dict(fecha=f,importe=v,referencia=ref,clase=x["clase"]))
    for n,c in cuentas.items():
        bruto=_dinero(c["base"])+_dinero(c["iva"])
        liquido=_dinero(c["liquido"])
        if bruto-_dinero(c["deducciones"])+_dinero(c["devoluciones"])!=liquido or netos[n]!=_dinero(c["cobrado_neto"]):
            raise ComparacionInvalida("No concilian el líquido y los cobros netos.")
        if c["estado"]=="Sin aprobar":
            if c["saldo"] is not None or netos[n] or n in fechas:
                raise ComparacionInvalida("No se puede proyectar como aprobada una certificación provisional.")
            sin_aprobar.append((n,liquido))
            continue
        if c["estado"] not in ("Facturada","Aprobada sin factura","Liquidación aprobada"):
            raise ComparacionInvalida("Estado documental no válido.")
        saldo=_dinero(c["saldo"])
        if saldo!=liquido-netos[n]:
            raise ComparacionInvalida("El saldo pendiente no concilia.")
        if not saldo:
            if n in fechas:
                raise ComparacionInvalida("No se puede programar una certificación saldada.")
            continue
        f=_fecha(fechas.pop(n)) if n in fechas else None
        origen="Fecha prevista expresamente"
        if f is None and usar_vencimientos and saldo>0 and c["estado"]=="Facturada" and not c["rectificada"] and c["vencimiento"]:
            v=_fecha(c["vencimiento"])
            if v>corte:
                f=v
                origen="Hipótesis: vencimiento confirmado"
        if f is None:
            pendientes.append((n,saldo,c["estado"]))
            continue
        if f<=corte or f<_fecha(c["fecha_fuentes"]):
            raise ComparacionInvalida("La previsión debe ser posterior al corte y a sus fuentes.")
        cobro=saldo>0
        previstos.append(Flujo(f,"Cobro contractual" if cobro else "Pago operativo",abs(saldo),
            ("Cobro previsto" if cobro else "Reembolso previsto")+(f" certificación {n}" if type(n) is int else f" {n}")+f" · {origen}"))
    if fechas:
        raise ComparacionInvalida("Fecha prevista para una certificación inexistente.")
    conciliacion=tuple(datos.get("pendientes_conciliacion",()))
    return dict(corte=corte,efectivos=tuple(efectivos),previstos=tuple(sorted(previstos,key=lambda f:f.fecha)),
        otros_efectivos=tuple(otros),pendientes_conciliacion=conciliacion,
        pendientes_sin_fecha=tuple(pendientes),sin_aprobar=tuple(sin_aprobar),completa=not pendientes and not conciliacion,
        alcance="Certificaciones ordinarias, final y adicional de liquidación aprobados. Garantía en efectivo acreditada separada de flujos operativos; no incluye devoluciones sin conciliar.")
