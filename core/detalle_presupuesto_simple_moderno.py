# SPDX-License-Identifier: GPL-3.0-or-later
"""Proyección estricta de mediciones simples y descripciones editables.
No genera líneas inexistentes ni certificaciones. Conserva IDs nativos.
"""
from dataclasses import dataclass
from decimal import Decimal as D, ROUND_HALF_UP, localcontext
from math import prod
from core.formulas_mediciones_modernas import leer_formulas_mediciones
from core.orden_mediciones_modernas import ordenar_mediciones
from core.textos_modernos import leer_textos_modernos
from core.rtf_texto_moderno import extraer_texto_rtf


@dataclass(frozen=True)
class LineaSimple:
    identificador: int
    comentario: str | None
    dimensiones: tuple[D | None, ...]
    parcial: D


def _r2(v):
    return v.quantize(D('.01'), rounding=ROUND_HALF_UP)


def proyectar_mediciones(presupuesto, registros):
    filas={(f.padre,f.codigo):f for f in presupuesto.filas if not f.titulo}
    por_id={s.registro.medicion.identificador:s for s in registros}
    if len(por_id)!=len(registros):raise ValueError('Medición duplicada.')
    resultado={}
    for g in ordenar_mediciones([s.registro.medicion for s in registros]):
        k=(g.padre,g.hijo)
        if k not in filas or g.criterio=='ambiguo':
            raise ValueError('Medición sin partida u orden ambiguo.')
        lineas=[];subtotales=[]
        with localcontext() as ctx:
            ctx.prec=64
            for m in g.registros:
                s=por_id[m.identificador];r=s.registro
                if (not m.referencia_completa or s.expresion is not None
                        or s.fin_interpretado!=m.fin_registro
                        or r.indicadores not in (((0,1),),((0,3),))
                        or any(i!=0 for i,v in (*r.subtotales,*r.acumulados))):
                    raise ValueError('Medición no representable como línea simple.')
                dims=m.dimensiones
                if len(dims)!=4 or any(v is not None and v!=_r2(v) for v in dims):
                    raise ValueError('Precisión de medición no representable.')
                parcial=_r2(prod(v if v is not None else D(1) for v in dims)) if any(v is not None for v in dims) else D(0)
                if r.parcial is not None and r.parcial!=parcial:
                    raise ValueError('Parcial declarado diferente.')
                texto=m.comentario.decode('cp1252') if isinstance(m.comentario,bytes) else m.comentario
                lineas.append(LineaSimple(m.identificador,texto,dims,parcial))
                subtotales.extend(v for i,v in r.subtotales)
            total=sum((x.parcial for x in lineas),D(0))
            if not subtotales or total!=_r2(sum(subtotales,D(0))) or total!=filas[k].cantidad_proyectada:
                raise ValueError('Medición no conciliada con subtotal y presupuesto.')
        resultado[k]=tuple(lineas)
    return resultado


def leer_detalle_simple(datos,presupuesto):
    mediciones=proyectar_mediciones(presupuesto,leer_formulas_mediciones(datos))
    textos={k:extraer_texto_rtf(v) for k,v in leer_textos_modernos(datos).items()}
    return mediciones,textos
