# SPDX-License-Identifier: GPL-3.0-or-later
"""Conciliación de presupuestos de obra: precios de venta con indirectos.

La lectura de DG_DATOSBDARQ v15/v19 se limita a campos contrastados.
Los costes directos de los conceptos y los precios certificados se
conservan separadamente. No se aplica el porcentaje dos veces.
"""
from dataclasses import dataclass
from decimal import Decimal as D, ROUND_HALF_UP, localcontext
import struct
from types import MappingProxyType
from core.lector_cyp import FormatoCYPInvalido
from core.conceptos_obra_cyp import reconstruir_obra

@dataclass(frozen=True)
class CondicionesObra:
    version: int
    indirectos: D
    gastos_generales: D
    beneficio_industrial: D
    impuesto: D
    decimales_medicion: int

def leer_condiciones_obra(base):
    r=base.registros.get(b"DG_DATOSBDARQ")
    if r is None or len(r.secundario):
        raise FormatoCYPInvalido("Configuración económica no contrastada.")
    b=r.principal
    if len(b)<70:
        raise FormatoCYPInvalido("Configuración económica truncada.")
    v=struct.unpack_from("<I",b)[0]
    if v==15:
        off,dm=33,20
        prefijo=(4,7,10,13,16,22,25,28,31,32)
    elif v==19:
        off,dm=34,21
        prefijo=(4,5,8,11,14,17,23,26,29,32,33)
    else:
        raise FormatoCYPInvalido("Versión de configuración económica no contrastada.")
    if any(b[i]!=1 for i in prefijo) or not 0<=b[dm]<=6:
        raise FormatoCYPInvalido("Configuración de precisión no contrastada.")
    vs=tuple(D(str(x)) for x in struct.unpack_from("<dddd",b,off))
    if any(not x.is_finite() or not 0<=x<=1000 for x in vs):
        raise FormatoCYPInvalido("Porcentaje económico fuera de alcance.")
    return CondicionesObra(v,*vs,int(b[dm]))

def conciliar_obra(base):
    """Recorre capítulos y partidas finales con redondeo por precio y parcial.

    No modifica los precios de origen para forzar coincidencias. Las
    diferencias de cada capítulo se exponen por separado.
    """
    modelo=reconstruir_obra(base)
    condiciones=leer_condiciones_obra(base)
    cs=modelo["conceptos"]
    raiz=modelo["raiz"]
    filas=[]
    capitulos=[]
    def r2(x):
        return x.quantize(D(".01"),rounding=ROUND_HALF_UP)
    def recorrer(k,ruta,pila):
        if k in pila or len(ruta)>64:
            raise FormatoCYPInvalido("Jerarquía de obra cíclica o demasiado profunda.")
        c=cs[k]
        if c.tipo not in (3,7):
            raise FormatoCYPInvalido("Se esperaba un capítulo.")
        total=D(0)
        for i,r in enumerate(c.relaciones,1):
            h=cs[r.hijo]
            camino=ruta+(i,)
            if h.tipo in (3,7):
                if r.cantidad!=1 or r.factor!=1:
                    raise FormatoCYPInvalido("Capítulo con multiplicador no contrastado.")
                total+=recorrer(r.hijo,camino,pila|{k})
                continue
            cantidad_original=r.cantidad*r.factor
            cantidad=cantidad_original.quantize(D(1).scaleb(-condiciones.decimales_medicion),rounding=ROUND_HALF_UP)
            pu=r2(h.precio*(1+condiciones.indirectos/100))
            importe=r2(cantidad*pu)
            filas.append({"ruta":camino,"padre":k,"concepto":r.hijo,
                         "medicion":r.medicion,"cantidad":cantidad,
                         "cantidad_original":cantidad_original,
                         "precio_directo":h.precio,"precio_venta":pu,
                         "importe":importe})
            total+=importe
        capitulos.append({"ruta":ruta,"concepto":k,"declarado":c.precio,
                          "calculado":total,"diferencia":total-c.precio})
        return total
    with localcontext() as ctx:
        ctx.prec=60
        total=recorrer(raiz,(),frozenset())
    return {"condiciones":condiciones,"raiz":raiz,"partidas":tuple(filas),
            "capitulos":tuple(capitulos),"declarado":cs[raiz].precio,
            "calculado":total,"diferencia":total-cs[raiz].precio,
            "importacion_autorizada":False}
