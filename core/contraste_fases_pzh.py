# SPDX-License-Identifier: GPL-3.0-or-later
"""Contraste de mediciones y certificaciones PZH con la tabla por fases.

La presencia de líneas, incluso sin dimensiones, se contrasta separadamente
de sus cantidades. Las sumas a origen no se vuelven a sumar por periodo.
No crea certificaciones activas ni acredita su expedición administrativa.
"""
from collections import Counter, defaultdict
from decimal import Decimal as D, ROUND_HALF_UP, localcontext
import hashlib
import math
from core.auditoria_patrones_presto import leer_tabla_fases_pzh
from core.auditoria_pzh_ampliada import auditar_obra_pzh_ampliada


def _red(v, n=2):
    return v.quantize(D(1).scaleb(-n),rounding=ROUND_HALF_UP)


def _igual(a,b):
    if a is None or b is None:
        return a is b
    if a==b:
        return True
    # Tolerancia limitada a la representación IEEE-754, nunca al céntimo.
    tol=min(D('0.000001'),D(str(8*max(math.ulp(float(a)),math.ulp(float(b))))))
    return abs(a-b)<=tol


def _clave(x):
    return x.padre,x.hijo,x.fase


def _sumar(xs):
    return sum(xs,D(0)) if xs else None


def _registrar(c,nombre,valor):
    c[nombre+('_coincide' if valor else '_difiere')]+=1


def contrastar_fases_y_mediciones(fases,mediciones,certificaciones,grupos,relaciones):
    """Contrasta las hipótesis de campos 1,2,3,7,8 conservando las ausencias.

    Campo 1: bits 1 (mediciones presupuesto), 2 (líneas certificación).
    Campo 2: cantidad de medición antes del redondeo de relación.
    Campo 3: cantidad certificada del periodo, si hay líneas numéricas.
    Campo 7/8: acumulados correspondientes; no son movimientos del periodo.

    Las precisiones 2 y 3 se ensayan por separado, no se elige una para
    importar automáticamente. Las referencias requieren el resultado del
    auditor de grupos de mediciones y no se recalculan por aproximación.
    """
    with localcontext() as ctx:
        ctx.prec=100
        return _contrastar(fases,mediciones,certificaciones,grupos,relaciones)


def _contrastar(fases,mediciones,certificaciones,grupos,relaciones):
    pres=defaultdict(list); cert=defaultdict(list)
    for x in mediciones:
        pres[_clave(x.medicion)].append(x)
    for x in certificaciones:
        cert[_clave(x)].append(x)
    pares=defaultdict(list)
    for x in fases:
        pares[x.padre,x.hijo].append(x)
    por_grupo={(g.padre,g.hijo):g for g in grupos}
    rs=defaultdict(list)
    for r in relaciones:
        rs[r.padre,r.hijo].append(r)
    c=Counter(); prec=Counter(); discrepancias=[]; eventos=[]
    claves_fase=set()
    for k,xs in sorted(pares.items()):
        acumulado_p=None; acumulado_c=None
        for x in sorted(xs,key=lambda y:y.fase):
            clave=_clave(x)
            if clave in claves_fase:
                raise ValueError('Fase duplicada en el contraste.')
            claves_fase.add(clave)
            v=dict(x.campos)
            ps=pres.get(clave,()); cs=cert.get(clave,())
            mascara=(1 if ps else 0)|(2 if cs else 0)
            _registrar(c,'mascara_lineas',v.get(1)==(mascara or None))
            if ps:
                c['grupos_presupuesto']+=1
                parciales=[m.medicion.parcial for m in ps if m.medicion.parcial is not None]
                referencias=any(m.referencia is not None for m in ps)
                if referencias:
                    g=por_grupo.get(k)
                    if g is not None and g.estado=='conciliado_a_precision' and x.fase==1:
                        candidatos={'referencia_a_2':g.suma_parciales_redondeados}
                    else:
                        candidatos={}
                else:
                    candidatos={'por_linea_2':_sumar([_red(q,2) for q in parciales]),
                                'por_linea_3':_sumar([_red(q,3) for q in parciales])}
                pruebas=tuple(t for t,total in candidatos.items() if _igual(v.get(2),total))
                if pruebas:
                    c['campo2_medicion_coincide']+=1
                    prec['+'.join(pruebas)]+=1
                else:
                    c['campo2_medicion_no_conciliado']+=1
                    discrepancias.append({'padre':k[0].hex(),'hijo':k[1].hex(),'fase':x.fase,
                        'codigo_padre':k[0].decode('cp1252',errors='backslashreplace'),
                        'codigo_hijo':k[1].decode('cp1252',errors='backslashreplace'),
                        'campo2':str(v[2]) if 2 in v else None,
                        'campo7':str(v[7]) if 7 in v else None,
                        'mediciones':{t:str(q) if q is not None else None for t,q in candidatos.items()}})
            elif 2 in v:
                c['campo2_sin_lineas']+=1
            # El presupuesto observado está redondeado a 2 decimales en
            # campo 7, hipótesis independiente del cálculo de cada parcial.
            if 2 in v:
                acumulado_p=(acumulado_p or D(0))+v[2]
            _registrar(c,'campo7_acumulado_campo2',
                       _igual(v.get(7),_red(acumulado_p) if acumulado_p is not None else None))
            numeros=[m.parcial for m in cs if m.parcial is not None]
            cantidad=_sumar(numeros)
            if cs:
                c['grupos_certificacion']+=1
                c['lineas_certificacion']+=len(cs)
                c['lineas_certificacion_numericas']+=len(numeros)
                if cantidad is None:
                    c['grupos_certificacion_sin_cantidad']+=1
                else:
                    c['grupos_certificacion_numericos']+=1
                    eventos.append({'padre':k[0].decode('cp1252',errors='backslashreplace'),
                                    'hijo':k[1].decode('cp1252',errors='backslashreplace'),
                                    'fase':x.fase,'cantidad_lineas':str(cantidad),
                                    'campo3':str(v[3]) if 3 in v else None,
                                    'presupuesto':str(v[7]) if 7 in v else None})
            _registrar(c,'campo3_cantidad_periodo',_igual(v.get(3),cantidad))
            if cantidad is not None:
                acumulado_c=(acumulado_c or D(0))+cantidad
            _registrar(c,'campo8_acumulado_desde_lineas',_igual(v.get(8),acumulado_c))
            if 8 in v:
                c['campo8_presente']+=1
            if len(rs[k])!=1:
                c['relacion_ausente_o_ambigua']+=1
        if len(rs[k])==1:
            r=rs[k][0]
            _registrar(c,'relacion_marca_16_cert_numerica',
                       bool((r.campos.get(1) or 0)&16)==(acumulado_c is not None))
            _registrar(c,'relacion_cantidad15_cert_acumulada',_igual(r.campos.get(15),acumulado_c))
    c['mediciones_sin_fase']=len(pres.keys()-claves_fase)
    c['certificaciones_sin_fase']=len(cert.keys()-claves_fase)
    return {'registros_fase':len(fases),'conteos':dict(c),'precision_campo2':dict(prec),
            'discrepancias_campo2':discrepancias,'eventos_certificacion':eventos,
            'importacion_autorizada':False}


def contrastar_mediciones_iguales(fases, mediciones):
    """Detecta cantidades de fase diferentes con exactamente las mismas líneas.

    No se reordenan líneas ni se normalizan comentarios. Se excluyen
    referencias porque su identidad de origen necesita contraste aparte.
    """
    cantidades={_clave(x):dict(x.campos)[2] for x in fases if 2 in dict(x.campos)}
    grupos=defaultdict(list)
    for x in mediciones:
        grupos[_clave(x.medicion)].append(x)
    firmas=defaultdict(list)
    for k, xs in grupos.items():
        if k not in cantidades or any(x.referencia is not None for x in xs):
            continue
        firma=tuple((m.comentario,m.unidades,m.longitud,m.anchura,m.altura,x.marca,
                     m.indicador,m.estado,m.valor_auxiliar,m.texto_auxiliar)
                    for x in xs for m in (x.medicion,))
        firmas[firma].append((k,cantidades[k]))
    return [
        [{'padre':k[0].decode('cp1252',errors='backslashreplace'),
          'hijo':k[1].decode('cp1252',errors='backslashreplace'),
          'fase':k[2],'campo2':str(q)} for k,q in sorted(xs)]
        for xs in firmas.values()
        if len(xs)>1 and any(not _igual(q,xs[0][1]) for _,q in xs)
    ]


def auditar_fases_y_mediciones_pzh(datos):
    ver=auditar_obra_pzh_ampliada(datos,decimales=2)
    fases=leer_tabla_fases_pzh(datos)
    res=contrastar_fases_y_mediciones(
        fases,ver['mediciones'],ver['lineas_certificadas'],
        ver['grupos_medicion'],tuple(x.relacion for x in ver['relaciones']))
    res['mediciones_iguales_campo2_distinto']=contrastar_mediciones_iguales(fases,ver['mediciones'])
    return {'sha256':hashlib.sha256(datos).hexdigest(),**res}
