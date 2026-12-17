# SPDX-License-Identifier: GPL-3.0-or-later
"""Proyección económica de presupuestos simples de familia 12/revisión 0.

No aplica a obras con análisis de precios. No crea proyectos ni certificaciones.
La raíz es explícita: las ramas de planificación no forman parte del PEM.
"""
from collections import defaultdict
from dataclasses import dataclass
from decimal import Decimal as D, ROUND_HALF_UP, localcontext
from core.indice_conceptos_moderno import leer_indice_conceptos
from core.campos_conceptos_modernos import leer_campos_conceptos
from core.relaciones_modernas import leer_relaciones_modernas


@dataclass(frozen=True)
class FilaSimple:
    ruta: tuple[int, ...]
    codigo: bytes
    padre: bytes
    titulo: bool
    cantidad_nativa: D | None
    precio_nativo: D | None
    cantidad_proyectada: D
    precio_proyectado: D
    importe: D
    orden: str


@dataclass(frozen=True)
class PresupuestoSimple:
    raiz: bytes
    declarado: D
    calculado: D
    filas: tuple[FilaSimple, ...]
    conceptos_fuera_de_raiz: tuple[bytes, ...]
    importacion_autorizada: bool = False


def _r2(v):
    return v.quantize(D('0.0000000001'), rounding=ROUND_HALF_UP).quantize(D('.01'), rounding=ROUND_HALF_UP)


def proyectar(conceptos, relaciones, datos, *, raiz):
    mapa = {c.codigo: c for c in conceptos}
    if len(mapa) != len(conceptos) or raiz not in mapa or mapa[raiz].clase is not None or mapa[raiz].precio_0 is None:
        raise ValueError('Raíz económica no contrastada.')
    grupos = defaultdict(list)
    for r in relaciones:
        grupos[r.padre].append(r)
    vistos = {raiz}
    filas = []
    def recorrer(padre, ruta):
        if len(ruta) >= 6 or not grupos[padre]:
            raise ValueError('Capítulo vacío o profundidad no contrastada.')
        rs = sorted(grupos[padre], key=lambda r: r.posicion)
        ords = [dict(r.campos_adicionales).get(3) for r in rs]
        if all(o is None for o in ords):
            orden = 'fisico_sin_ordinal'
        elif all(isinstance(o, bytes) and len(o)==4 and int.from_bytes(o,'little')>0 for o in ords) and len(set(ords))==len(ords):
            orden = 'ordinal'; rs.sort(key=lambda r: int.from_bytes(dict(r.campos_adicionales)[3],'little'))
        else:
            raise ValueError('Orden de relaciones ambiguo.')
        total = D(0)
        for i,r in enumerate(rs,1):
            if not r.referencia_completa or r.hijo not in mapa or r.hijo in vistos:
                raise ValueError('Referencia ausente, repetida o cíclica.')
            vistos.add(r.hijo); c=mapa[r.hijo]; sub=ruta+(i,)
            valores=dict(r.valores_5); q=valores.get(0); p=c.precio_0
            if set(valores)-{0}: raise ValueError('Índice económico adicional.')
            if c.clase==4:
                # Solo el patrón constatado de esta variante se proyecta como 1.
                if q is None and datos[r.fin_interpretado:r.fin_registro]!=bytes.fromhex('1304140400'):
                    raise ValueError('Cantidad de capítulo ausente no contrastada.')
                if q not in (None,D(1)) or p is None: raise ValueError('Capítulo no representable.')
                pos=len(filas); filas.append(None)
                importe=recorrer(r.hijo,sub)
                if importe!=_r2(p): raise ValueError('Diferencia económica de capítulo.')
                filas[pos]=FilaSimple(sub,r.hijo,padre,True,q,p,D(1),_r2(p),importe,orden)
            elif c.clase==5 and not grupos.get(r.hijo):
                # Ausencia se conserva en los campos nativos: cero es solo una
                # hipótesis de proyección que se contrasta con todos los totales.
                cq=_r2(q) if q is not None else D(0)
                cp=_r2(p) if p is not None else D(0)
                if (q is not None and abs(q-cq)>D('0.0000000001')) or (p is not None and abs(p-cp)>D('0.0000000001')):
                    raise ValueError('Precisión de partida no representable.')
                importe=_r2(cq*cp)
                filas.append(FilaSimple(sub,r.hijo,padre,False,q,p,cq,cp,importe,orden))
            else:
                raise ValueError('Concepto o descomposición fuera del alcance simple.')
            total+=importe
        return total
    with localcontext() as ctx:
        ctx.prec=64
        total=recorrer(raiz,())
        declarado=_r2(mapa[raiz].precio_0)
        if total!=declarado: raise ValueError('Diferencia económica de raíz.')
    return PresupuestoSimple(raiz,declarado,total,tuple(filas),tuple(sorted(mapa.keys()-vistos)))


def proyectar_presupuesto_simple(datos, *, raiz):
    ind=leer_indice_conceptos(datos)
    if (ind.familia,ind.revision)!=(12,0): raise ValueError('Variante de presupuesto simple no contrastada.')
    return proyectar(leer_campos_conceptos(datos),leer_relaciones_modernas(datos,revision=True),datos,raiz=raiz)
