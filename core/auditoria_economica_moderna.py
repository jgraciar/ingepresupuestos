# SPDX-License-Identifier: GPL-3.0-or-later
"""Contraste de una hipótesis de redondeo de descompuestos modernos.

No cambia datos originales, no rellena cantidades de una obra ni autoriza
la importación. La equivalencia de un total no prueba la de sus componentes.
"""
from collections import defaultdict
from dataclasses import dataclass
from decimal import Decimal, ROUND_HALF_UP, localcontext
from core.campos_conceptos_modernos import leer_campos_conceptos
from core.relaciones_modernas import leer_relaciones_modernas

D = Decimal


@dataclass(frozen=True)
class DescompuestoAuditado:
    codigo: bytes
    declarado: Decimal
    calculado: Decimal
    bases_porcentuales: int
    bases_coincidentes: int
    cantidades_ausentes: int
    precios_ausentes: int

    @property
    def diferencia(self):
        return self.calculado - self.declarado


@dataclass(frozen=True)
class AuditoriaEconomica:
    descompuestos: tuple[DescompuestoAuditado, ...]
    grupos_sin_precio: tuple[bytes, ...]
    importacion_autorizada: bool = False


def _redondear(v, dec):
    return v.quantize(D(1).scaleb(-dec), rounding=ROUND_HALF_UP)


def auditar_descompuestos(conceptos, relaciones):
    """Hipótesis observada: clase 4 capítulo, clase 9 porcentaje.

    Calcula primero componentes ordinarios y después porcentajes, en
    orden físico dentro de cada grupo. Usa 3 decimales en cantidad y 2
    en precio y parcial. Normaliza el ruido binario de cantidades y
    precios a 10 decimales antes de aplicar el redondeo. En este contraste exclusivamente, los campos
    ausentes se evalúan como cero y se cuentan por separado.
    """
    mapa = {c.codigo: c for c in conceptos}
    if len(mapa) != len(conceptos):
        raise ValueError('Conceptos duplicados.')
    grupos = defaultdict(list)
    for r in relaciones:
        if r.padre not in mapa or r.hijo not in mapa:
            raise ValueError('Referencia económica ausente.')
        grupos[r.padre].append(r)
    resultados = []
    sin_precio = []
    with localcontext() as ctx:
        ctx.prec = 64
        for k, filas in sorted(grupos.items()):
            c = mapa[k]
            if c.clase == 4:
                continue
            if c.precio_0 is None:
                sin_precio.append(k)
                continue
            total = D(0)
            n = ok = cq = cp = 0
            for r in sorted(filas, key=lambda x: (mapa[x.hijo].clase == 9, x.posicion)):
                hijo = mapa[r.hijo]
                q = dict(r.valores_5).get(0)
                p = hijo.precio_0
                cq += q is None
                cp += p is None
                if hijo.clase == 9:
                    n += 1
                    ok += q is not None and abs(q*100-total) <= D('0.000001')
                total += _redondear(_redondear(_redondear(q if q is not None else D(0),10),3)
                                    * _redondear(_redondear(p if p is not None else D(0),10),2),2)
            resultados.append(DescompuestoAuditado(k,_redondear(_redondear(c.precio_0,10),2),
                              total,n,ok,cq,cp))
    return AuditoriaEconomica(tuple(resultados),tuple(sin_precio))


def auditar_economia_moderna(datos):
    return auditar_descompuestos(leer_campos_conceptos(datos),leer_relaciones_modernas(datos))
