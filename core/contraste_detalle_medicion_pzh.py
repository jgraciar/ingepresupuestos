# SPDX-License-Identifier: GPL-3.0-or-later
"""Contraste de detalle M y subtotales: solo auditoría de la variante observada.

No sustituye la operación parcial de MedicionPZH. No activa mediciones,
certificaciones ni fórmulas. Ausencia de cantidad y cero siguen siendo distintos.
"""
from collections import Counter, defaultdict
from decimal import Decimal as D, InvalidOperation, ROUND_HALF_UP, localcontext
import hashlib
from core.lector_cyp import FormatoCYPInvalido
from core.mediciones_pzh import auditar_mediciones_pzh, leer_certificaciones_pzh
from core.relaciones_pzh import auditar_relaciones_pzh
from core.auditoria_estructura_pzh import leer_identidades_pzh
from core.auditoria_patrones_presto import auditar_tabla_fases_pzh


def _numero(raw):
    try:
        if not raw or len(raw)>64: raise ValueError
        v=D(raw.decode('ascii'))
        if not v.is_finite() or abs(v)>D('1e15') or abs(v.as_tuple().exponent)>32:
            raise ValueError
        return v
    except (ValueError,InvalidOperation) as e:
        raise FormatoCYPInvalido('Número M no contrastado.') from e


def _mediciones_bc3(bc3):
    if (not isinstance(bc3,bytes) or len(bc3)>256*1024*1024
            or not bc3.lstrip(b'\xef\xbb\xbf \r\n').startswith(b'~V|')):
        raise FormatoCYPInvalido('BC3 de contraste fuera de alcance.')
    grupos={}
    for l in bc3.splitlines():
        if not l.startswith(b'~M|'):continue
        p=l.split(b'|')
        if len(p)<6: raise FormatoCYPInvalido('Registro M incompleto.')
        clave=tuple(k.rstrip(b'#') for k in p[1].split(b'\\'))
        if len(clave)!=2 or not all(clave) or clave in grupos:
            raise FormatoCYPInvalido('Pareja M duplicada o no contrastada.')
        campos=p[4].removesuffix(b'\\').split(b'\\')
        if not campos or len(campos)%6:
            raise FormatoCYPInvalido('Detalle M no contrastado.')
        filas=[]
        for i in range(0,len(campos),6):
            marca,texto,*dim=campos[i:i+6]
            # Únicamente líneas ordinarias y el tipo 1 observado. Nunca
            # ejecutar fórmulas ni equiparar el resto de marcas.
            if marca not in (b'',b'1'):
                raise FormatoCYPInvalido('Tipo de línea M no contrastado.')
            filas.append((marca,texto,tuple(_numero(x) if x else None for x in dim)))
        grupos[clave]=(_numero(p[3]),tuple(filas))
    if not grupos:raise FormatoCYPInvalido('BC3 sin detalle M.')
    return grupos


def _red(v):
    return v.quantize(D('0.01'),rounding=ROUND_HALF_UP)


def contrastar_detalle_medicion(conceptos, relaciones, mediciones, fases, bc3):
    """Comprueba parejas únicas, orden, dimensiones, comentarios y marcas.

    Ensaya separadamente una hipótesis de subtotal por bloques y la
    contribución cero cuando faltan unidades. La hipótesis se acredita por
    el total BC3 y los subtotales guardados, no altera las dimensiones.
    """
    ids=Counter(c.codigo for c in conceptos)
    rs=defaultdict(list); ms=defaultdict(list); fs=defaultdict(list)
    for r in relaciones:rs[r.padre,r.hijo].append(r)
    for a in mediciones:
        m=a.medicion;ms[m.padre,m.hijo].append(a)
    for f in fases:fs[f.padre,f.hijo,f.fase].append(f)
    referencia=_mediciones_bc3(bc3)
    c=Counter(); estados=[]
    with localcontext() as ctx:
        ctx.prec=100
        for k,ls in sorted(ms.items()):
            if (k not in referencia or len(rs[k])!=1 or any(ids[x]!=1 for x in k)):
                c['grupo_sin_contraste_univoco']+=1
                continue
            q,ref=referencia[k]; r=rs[k][0]
            vals=[]
            for a in ls:
                m=a.medicion
                dims=(m.unidades,m.longitud,m.anchura,m.altura)
                if (a.marca!=0 or a.referencia is not None or m.fase!=1
                        or m.estado not in (None,1) or m.indicador not in (None,2)
                        or m.texto_auxiliar is not None
                        or (m.valor_auxiliar is not None and m.indicador!=2)
                        or any(v is not None and (not v.is_finite() or abs(v)>D('1e15'))
                               for v in (*dims,m.valor_auxiliar))):
                    break
                vals.append((b'1' if m.indicador==2 else b'',m.comentario,dims))
            if len(vals)!=len(ls) or tuple(vals)!=ref:
                c['detalle_no_conciliado']+=1
                continue
            c['detalle_exacto']+=1;c['lineas_exactas']+=len(ls)
            total=D(0); bruto=D(0); subtotal=D(0); falta_unidades=0
            sin_dim=0; aux_ok=True
            for a in ls:
                m=a.medicion
                parcial=m.parcial
                if parcial is None:
                    sin_dim+=1
                else:
                    bruto+=_red(parcial)
                    if m.unidades is None:falta_unidades+=1
                p=_red(parcial) if m.unidades is not None and parcial is not None else D(0)
                total+=p;subtotal+=p
                if m.indicador==2:
                    c['marca_subtotal_corroborada_bc3']+=1
                    if m.valor_auxiliar is None:c['subtotal_ausente']+=1
                    elif _red(m.valor_auxiliar)==subtotal:c['subtotal_conciliado']+=1
                    else:
                        c['subtotal_discrepante']+=1;aux_ok=False
                    subtotal=D(0)
            c['filas_sin_unidades_con_dimensiones']+=falta_unidades
            if bruto==q:c['total_producto_neutro_conciliado']+=1
            if total==q and aux_ok:
                c['total_hipotesis_conciliado']+=1
                if falta_unidades:c['hipotesis_unidades_ausentes_necesaria']+=1
            else:c['total_hipotesis_no_conciliado']+=1
            cantidad=r.cantidad_presupuesto
            if cantidad==q:c['cantidad_relacion_conciliada']+=1
            elif cantidad is None and q==0 and sin_dim==len(ls):
                c['cantidad_ausente_frente_a_cero_sin_dimensiones']+=1
            else:c['cantidad_relacion_no_conciliada']+=1
            ff=fs[k+(1,)]
            if len(ff)==1:
                campos=dict(ff[0].campos)
                if campos.get(1)==1 and campos.get(2) is not None and campos.get(7)==q and _red(campos[2])==q:
                    c['fase_presupuesto_corroborada']+=1
                elif campos=={1:1} and cantidad is None and q==0 and sin_dim==len(ls):
                    c['fase_sin_cantidad_corroborada']+=1
                else:c['fase_presupuesto_no_conciliada']+=1
            else:c['fase_no_univoca']+=1
            estados.append((k,cantidad,q,bruto,total,aux_ok))
    c['grupos_solo_bc3']=len(referencia.keys()-ms.keys())
    return {'grupos_pzh':len(ms),'grupos_bc3':len(referencia),'conteos':dict(c),
            'grupos':tuple(estados),'importacion_autorizada':False}


def contrastar_detalle_medicion_pzh(datos,bc3):
    fases=auditar_tabla_fases_pzh(datos)
    r=contrastar_detalle_medicion(leer_identidades_pzh(datos),
        tuple(a.relacion for a in auditar_relaciones_pzh(datos)),
        auditar_mediciones_pzh(datos),fases,bc3)
    return {'sha256_pzh':hashlib.sha256(datos).hexdigest(),
            'sha256_bc3':hashlib.sha256(bc3).hexdigest(),**r,
            'fases':dict(Counter(f.fase for f in fases)),
            'lineas_certificadas':len(leer_certificaciones_pzh(datos))}
