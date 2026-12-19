# SPDX-License-Identifier: GPL-3.0-or-later
"""Proyección de certificaciones a partidas identificadas por el original.

Conserva valores acumulados e incrementos sin tratar cantidades ausentes
como declaraciones de cero ni aplicar el pie económico. No escribe en BD.
"""
from decimal import Decimal as D, localcontext
import re
from core.certificacion_nativa_v6 import exigir, centimos
from core.certificacion_historica_mixta import auditar_certificaciones_mixtas
from core.lectura_dbz import auditar_certificaciones_dbz
from core.vinculos_medicion_ic17 import auditar_vinculos_medicion_ic17


def _identidades(registros, esperadas):
    a=auditar_vinculos_medicion_ic17(registros)
    exigir(not a['ambiguas'] and not a['sin_asociar'] and not a['mediciones_ausentes']
           and not a['errores'] and set(a['vinculadas'])==set(esperadas),
           'Identidades de certificación nativa incompletas o ambiguas.')
    return {k:(v.padre,v.hijo) for k,v in a['vinculadas'].items()}


def _linea(k, ident, cantidad, precio, importe, previo):
    """El valor previo ausente se usa solo como neutro de la diferencia."""
    qa, pa, ia = previo if previo is not None else (None,None,None)
    with localcontext() as ctx:
        ctx.prec=60
        incq=None if cantidad is None else cantidad-(qa if qa is not None else D(0))
        inci=(importe if importe is not None else D(0))-(ia if ia is not None else D(0))
        inc_cantidad=centimos(incq*precio) if incq is not None and precio is not None else None
        return {'medicion':k,'padre':ident[0],'hijo':ident[1],
                'cantidad_acumulada':cantidad,'cantidad_anterior':qa,'precio':precio,
                'precio_anterior':pa,'importe_acumulado':importe,'importe_anterior':ia,
                'incremento_cantidad':incq,'incremento_importe':inci,
                'importe_incremento_a_precio_actual':inc_cantidad,
                'diferencia_incremento_precio_actual':None if inc_cantidad is None else inci-inc_cantidad}


def _periodo(ordinal, fecha, impuesto, declarado, prev_declarado, lineas):
    with localcontext() as ctx:
        ctx.prec=60
        acum=sum((l['importe_acumulado'] for l in lineas
                  if l['importe_acumulado'] is not None),D(0))
        inc=sum((l['incremento_importe'] for l in lineas),D(0))
        di=declarado-prev_declarado
        return {'ordinal':ordinal,'fecha':fecha,'impuesto_periodo':impuesto,
                'acumulado_nativo':declarado,'acumulado_calculado':acum,
                'incremento_nativo':di,'incremento_calculado':inc,
                'diferencia_acumulado':acum-declarado,'diferencia_incremento':inc-di,
                'partidas':tuple(lineas)}


def _salida(periodos, modo):
    return {'modo':modo,'periodos':tuple(periodos),
            'conciliada':all(p['diferencia_acumulado']==p['diferencia_incremento']==0 for p in periodos),
            'importacion_autorizada':False}


def proyectar_certificaciones_historicas(registros):
    """Resumen v5 con MEDCER v3/v4/v6, precio único por partida.

    Se incluyen únicamente las líneas que poseen un puesto explícito
    para el periodo. Antes de su primera certificación, la partida
    no tiene una cantidad original que pueda ser importada como cero.
    """
    exigir(not any(re.fullmatch(rb'MEDIC_[0-9]{8}',k) for k in registros),
           'Familias de certificación simultáneas no contrastadas.')
    prim={k:bytes(v[0]) for k,v in registros.items()
          if k.startswith((b'MEDCER',b'TBLME')) or k==b'DG_DATCERTIF'}
    a=auditar_certificaciones_mixtas(prim)
    meds=a['mediciones']
    ids=_identidades(registros,meds)
    prev={};anter= D(0);salida=[]
    por_periodo=[[] for _ in a['periodos']]
    for k,m in meds.items():
        for i,q in m.periodos:
            por_periodo[i].append((k,q,m.precio))
    with localcontext() as ctx:
        ctx.prec=60
        for i,p in enumerate(a['periodos']):
            lineas=[]
            for k,q,precio in sorted(por_periodo[i]):
                importe=centimos(q*precio)
                lineas.append(_linea(k,ids[k],q,precio,importe,prev.get(k)))
                prev[k]=(q,precio,importe)
            f=_periodo(i+1,p.fecha,p.impuesto,p.acumulado,anter,lineas)
            exigir(f['acumulado_calculado']==a['recalculados'][i],
                   'Proyección histórica no reproduce el auditor de certificaciones.')
            salida.append(f);anter=p.acumulado
    return _salida(salida,'historica_v5')


def proyectar_certificaciones_revisiones(lectura):
    """Serie DBZ v6 contrastada con una revisión inicial y otra por periodo.

    Verifica además que cada identificador de medición siga vinculado
    al mismo padre e hijo. No atribuye el precio final a periodos previos.
    """
    serie=auditar_certificaciones_dbz(lectura)
    anterior={};identidades=None;prev_decl=D(0);salida=[]
    from core.certificacion_nativa_v6 import leer_resumen_v6
    for rev,a in zip(lectura.revisiones,serie):
        ids=_identidades(rev.registros,(p['clave'] for p in a['partidas']))
        exigir(identidades is None or ids==identidades,
               'Asignación por partida modificada entre revisiones DBZ.')
        identidades=ids
        actual={}
        lineas=[]
        for p in sorted(a['partidas'],key=lambda x:x['clave']):
            k=p['clave']
            q,precio,importe=p['cantidad_acumulada'],p['precio'],p['importe_acumulado']
            exigir(k not in anterior or anterior[k][2] is None or importe is not None,
                   'Partida certificada desaparece en una revisión posterior.')
            actual[k]=(q,precio,importe)
            l=_linea(k,ids[k],q,precio,importe,anterior.get(k))
            exigir(l['incremento_importe']==p['incremento'],'Incremento por partida incoherente.')
            if importe is not None:
                lineas.append(l)
        if rev.indice:
            p=leer_resumen_v6(bytes(rev.registros[b'DG_DATCERTIF'][0]))[-1]
            f=_periodo(rev.indice,p.fecha,p.impuesto,p.acumulado,prev_decl,lineas)
            exigir(f['acumulado_calculado']==a['importe_calculado']
                   and f['incremento_calculado']==a['incremento_calculado'],
                   'Proyección DBZ no reproduce el auditor de certificaciones.')
            salida.append(f);prev_decl=p.acumulado
        anterior=actual
    return _salida(salida,'revisiones_dbz_v6')
