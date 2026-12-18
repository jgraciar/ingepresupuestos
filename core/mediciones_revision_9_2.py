# SPDX-License-Identifier: GPL-3.0-or-later
"""Mediciones presupuestarias 12/9 y 10/2 con conciliación por ocurrencia.

La certificación, las referencias ajenas y los grupos incompatibles se
archivan; nunca se añaden a las cantidades de presupuesto.
"""
from collections import defaultdict
from dataclasses import dataclass
from decimal import Decimal as D, localcontext
from math import prod
from core.proyeccion_derribo_moderno import red
from core.formulas_mediciones_modernas import leer_formulas_mediciones


@dataclass(frozen=True)
class Linea92:
    identificador: int
    comentario: str | None
    dimensiones: tuple
    factor: D | None
    parcial: D
    ordinal: int | None
    indicadores: tuple


@dataclass(frozen=True)
class Mediciones92:
    grupos: tuple
    archivados: tuple


def proyectar_mediciones_92(j, registros, *, ampliar_f10=False):
    if ampliar_f10 and (j.familia,j.revision) not in ((10,0),(10,2)):
        raise ValueError('Variante histórica ampliada no contrastada.')
    if (j.familia,j.revision) not in ((12,9),(10,2)) and not ampliar_f10:
        raise ValueError('Variante de mediciones no contrastada.')
    p=j.presupuesto
    fs={(f.padre,f.codigo):f for f in p.filas if not f.titulo}
    if len(fs)!=sum(not f.titulo for f in p.filas):
        raise ValueError('Identidad de partida ambigua.')
    grupos=defaultdict(list);arch=[];salida=[];ids=set();fases=set()
    permitidos=(((0,1),),((0,11),)) if j.familia==12 else (((0,1),),)
    for s in registros:
        r=s.registro;m=r.medicion;k=(m.padre,m.hijo)
        if m.identificador in ids:raise ValueError('Medición duplicada.')
        ids.add(m.identificador)
        if k not in fs:arch.append((m.identificador,'fuera_presupuesto'))
        elif r.indicadores not in permitidos:
            arch.append((m.identificador,'fase_no_presupuestaria'))
            if j.familia==10 and r.indicadores[0]==(0,3) and len(r.indicadores)==2 and r.indicadores[1][0]==1:
                fases.add(k)
        else:grupos[k].append(s)
    for k,ls in sorted(grupos.items()):
        ords=[s.registro.medicion.ordinal for s in ls if s.registro.medicion.ordinal is not None]
        if any(o<=0 for o in ords) or len(set(ords))!=len(ords):
            arch.extend((s.registro.medicion.identificador,'orden_ambiguo') for s in ls);continue
        ls=sorted(ls,key=lambda s:(s.registro.medicion.ordinal is None,s.registro.medicion.ordinal or 0,s.registro.medicion.posicion))
        # Algunas revisiones antiguas no almacenan parciales ni acumulados.
        # Admitir solo grupos completos, con cantidad declarada y sin otros
        # campos económicos; nunca completar un acumulado parcialmente ausente.
        sin_acumulados=(ampliar_f10 and fs[k].cantidad_nativa is not None
            and all(not s.registro.acumulados and s.registro.parcial is None
                    and not s.registro.subtotales and s.expresion is None for s in ls))
        lineas=[];total=D(0);subs=[];motivo=None
        with localcontext() as ctx:
            ctx.prec=64
            for s in ls:
                r=s.registro;m=r.medicion
                if (not m.referencia_completa or s.fin_interpretado!=m.fin_registro or
                        any(i!=0 for i,v in r.subtotales) or
                        any(i!=0 and not (i==1 and k in fases) for i,v in r.acumulados) or
                        (s.expresion is not None and (s.factor is None or s.factor!=red(s.factor,2)))):
                    motivo='campo_no_representable';break
                dims=tuple(None if v is None else red(v,2) for v in m.dimensiones)
                if len(dims)!=4 or (s.factor is not None and not any(v is not None for v in dims)):
                    motivo='dimension_no_representable';break
                parcial=red(prod(v if v is not None else D(1) for v in dims)*(s.factor if s.factor is not None else D(1)),2) if any(v is not None for v in dims) else D(0)
                if (r.parcial is not None and red(r.parcial,2)!=parcial) or (j.familia==12 and r.parcial is None and any(v is not None for v in dims)):
                    motivo='parcial_no_conciliado';break
                total+=parcial
                acum=dict(r.acumulados).get(0)
                if (acum is not None and red(acum,2)!=total) or (parcial!=0 and acum is None and not sin_acumulados):
                    motivo='acumulado_no_conciliado';break
                subs.extend(red(v,2) for i,v in r.subtotales)
                comentario=m.comentario.decode('cp1252') if isinstance(m.comentario,bytes) else m.comentario
                lineas.append(Linea92(m.identificador,comentario,dims,s.factor,parcial,m.ordinal,r.indicadores))
            if motivo is None and ((subs and sum(subs,D(0))!=total) or (j.familia==12 and not subs)):
                motivo='subtotal_no_conciliado'
            if motivo is None and total!=fs[k].cantidad_proyectada:
                motivo='cantidad_no_conciliada'
        if motivo:arch.extend((s.registro.medicion.identificador,motivo) for s in ls)
        else:salida.append((k,tuple(lineas)))
    if sum(len(ls) for k,ls in salida)+len(arch)!=len(registros):
        raise ValueError('Inventario de mediciones incompleto.')
    return Mediciones92(tuple(salida),tuple(sorted(arch)))


def leer_mediciones_92(datos,j):
    return proyectar_mediciones_92(j,leer_formulas_mediciones(datos))


def leer_mediciones_f10_ampliado(datos,j):
    """Contraste de mediciones sin activar importación ni inventar acumulados."""
    return proyectar_mediciones_92(j,leer_formulas_mediciones(datos),ampliar_f10=True)
