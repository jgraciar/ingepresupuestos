# SPDX-License-Identifier: GPL-3.0-or-later
"""Contraste local de la variante 12/11 con su BC3; no importa ni modifica."""
import argparse
from collections import Counter, defaultdict
from decimal import Decimal as D, ROUND_HALF_UP, localcontext
import hashlib
import json
from pathlib import Path
from core.alcance_economico_moderno import auditar_alcance_moderno
from core.bc3_importer import leer_bc3
from core.campos_conceptos_modernos import leer_campos_conceptos
from core.contraste_cantidades_modernas import cantidad_contraste
from core.formulas_mediciones_modernas import auditar_formulas_mediciones_12_11, reglas_parcial
from core.relaciones_modernas import leer_relaciones_modernas


def rnd(v, n=2):
    return v.quantize(D(1).scaleb(-n), rounding=ROUND_HALF_UP)


def numero(v):
    return None if v is None or v=='' else rnd(D(str(v)))


def texto(v):
    return v.decode('cp1252') if isinstance(v, bytes) else v or ''


def pareja(m):
    return texto(m.padre), texto(m.hijo)


def suma_parciales(registros):
    valores=[s.registro.parcial for s in registros if s.registro.parcial is not None]
    return rnd(sum(valores,D(0))) if valores else None


def contrastar_mediciones(registros, relaciones, referencia):
    grupos = defaultdict(list)
    for s in registros:
        grupos[pareja(s.registro.medicion)].append(s)
    rel = defaultdict(list)
    for r in relaciones:
        rel[pareja(r)].append(r)
    ref = {(m['padre'],m['hijo']):m for m in referencia}
    if len(ref)!=len(referencia):
        raise ValueError('Grupos BC3 repetidos: no se pueden colapsar.')
    comun=grupos.keys() & ref.keys()
    cantidades=Counter()
    filas=Counter()
    incidencias=[]
    for k in sorted(comun):
        a,b=grupos[k],ref[k]
        # Hipótesis observada, no regla de importación.
        seleccion=[s for s in a if dict(s.campos).get(27)==b'\1' and s.registro.indicadores]
        q=suma_parciales(seleccion)
        objetivo=rnd(D(str(b['total'])))
        normales=[l for l in b['lineas'] if l[0]=='']
        subtotales=sum(l[0]=='1' for l in b['lineas'])
        cantidades['suma_parciales_seleccionados']+=q==objetivo
        cantidades['suma_parciales_todos']+=suma_parciales(a)==objetivo
        filas['nativas_seleccionadas']+=len(seleccion)
        filas['bc3_ordinarias_comunes']+=len(normales)
        filas['grupos_igual_numero_lineas']+=len(seleccion)==len(normales)
        filas['grupos_igual_numero_subtotales']+=sum(bool(s.registro.subtotales) for s in seleccion)==subtotales
        for con_texto in (False,True):
            n=Counter((texto(t.registro.medicion.comentario),*map(numero,t.registro.medicion.dimensiones))
                      if con_texto else tuple(map(numero,t.registro.medicion.dimensiones)) for t in seleccion)
            e=Counter((l[1],*map(numero,l[2:])) if con_texto else tuple(map(numero,l[2:])) for l in normales)
            filas['dimensiones_y_comentario' if con_texto else 'dimensiones']+=sum((n&e).values())
        if q!=objetivo or len(seleccion)!=len(normales) or sum(bool(t.registro.subtotales) for t in seleccion)!=subtotales:
            incidencias.append({'pareja':k,'suma_seleccion':str(q) if q is not None else None,'total_bc3':str(objetivo),
                                'lineas_seleccionadas':len(seleccion),'lineas_bc3':len(normales)})
    for k,b in ref.items():
        valores=[dict(r.valores_5).get(0) for r in rel[k]]
        if len(valores)==1 and valores[0] is not None and rnd(valores[0])==rnd(D(str(b['total']))):
            cantidades['relacion_comun' if k in comun else 'relacion_sin_lineas_nativas']+=1
    return {'grupos_nativos':len(grupos),'grupos_bc3':len(ref),'comunes':len(comun),
            'solo_nativos':len(grupos.keys()-ref.keys()),
            'solo_bc3_sin_lineas':sum(not ref[k]['lineas'] for k in ref.keys()-grupos.keys()),
            'solo_bc3_con_lineas':sum(bool(ref[k]['lineas']) for k in ref.keys()-grupos.keys()),
            'cantidades':dict(cantidades),'filas':dict(filas),'incidencias':incidencias}


def contrastar_jerarquia(datos, conceptos, relaciones, alcance):
    c={x.codigo:x for x in conceptos}
    g=defaultdict(list)
    for r in relaciones:g[r.padre].append(r)
    estados=Counter()
    incidencias=[]
    calculado_raiz=None
    for k in alcance.activos:
        p=c[k]
        if k!=alcance.raiz and p.clase!=4:
            continue
        total=D(0)
        completo=p.precio_0 is not None
        for r in g[k]:
            if not r.referencia_completa or r.hijo not in c:
                completo=False
                continue
            h=c[r.hijo]
            q=cantidad_contraste(12,p,h,r,datos[r.fin_interpretado:r.fin_registro])
            if q is None or h.precio_0 is None:
                completo=False
                continue
            total+=rnd(q*rnd(rnd(h.precio_0,10)))
        estado='incompleto' if not completo else 'conciliado' if total==rnd(rnd(p.precio_0,10)) else 'discrepancia'
        estados[estado]+=1
        if estado!='conciliado':
            incidencias.append({'codigo':texto(k),'estado':estado})
        if k==alcance.raiz and completo:calculado_raiz=str(total)
    return {'grupos':dict(estados),'raiz_calculada':calculado_raiz,
            'raiz_declarada':str(c[alcance.raiz].precio_0),'incidencias':incidencias,
            'acu':dict(Counter(x.estado for x in alcance.grupos_activos)),
            'acu_no_conciliados':[{'codigo':texto(x.codigo),'declarado':str(x.declarado),'calculado':str(x.calculado)}
                                  for x in alcance.grupos_activos if x.estado!='conciliado_en_auditoria'],
            'acu_excluidos':len(alcance.excluidos_activos)}


def resumir(datos, bc):
    if (bc['decimales_medicion'],bc['decimales_linea_medicion'])!=(2,2):
        raise ValueError('Precisión BC3 distinta de la muestra contrastada.')
    registros=auditar_formulas_mediciones_12_11(datos)
    relaciones=leer_relaciones_modernas(datos,revision=True)
    conceptos=leer_campos_conceptos(datos)
    alcance=auditar_alcance_moderno(datos,raiz=bc['raiz'].encode('cp1252'))
    with localcontext() as ctx:
        ctx.prec=64
        return {'sha256':hashlib.sha256(datos).hexdigest(),
                'registros_medicion':len(registros),
                'indicadores':dict(Counter(str(dict(s.registro.indicadores).get(0)) for s in registros)),
                'etiquetas_sufijo':dict(Counter(t for s in registros for t,v in s.campos)),
                'parciales':sum(s.registro.parcial is not None for s in registros),
                'parciales_compatibles_con_dimensiones':sum(bool(reglas_parcial(s)) for s in registros),
                'formulas_literales':sum(s.factor is not None for s in registros),
                'mediciones':contrastar_mediciones(registros,relaciones,bc['mediciones']),
                'jerarquia':contrastar_jerarquia(datos,conceptos,relaciones,alcance),
                'raiz_bc3':str(bc['conceptos'][bc['raiz']]['precio']),
                'importacion_autorizada':False}


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('nativo',type=Path)
    p.add_argument('bc3',type=Path)
    args=p.parse_args()
    try:
        if args.nativo.stat().st_size>512*1024*1024:raise ValueError('Archivo demasiado grande.')
        resultado=resumir(args.nativo.read_bytes(),leer_bc3(str(args.bc3)))
        resultado['bc3_sha256']=hashlib.sha256(args.bc3.read_bytes()).hexdigest()
    except (ValueError,OSError,ArithmeticError) as e:
        p.exit(2,f'No se pudo auditar: {e}\n')
    print(json.dumps(resultado,ensure_ascii=False,indent=2))


if __name__=='__main__':main()
