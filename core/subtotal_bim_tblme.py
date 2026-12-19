# SPDX-License-Identifier: GPL-3.0-or-later
"""Reconstrucción contrastable de un subtotal BIM con fórmula de cabecera.

La regla de signo para el descuento se infiere de una pareja de tablas
de idéntica geometría. No constituye una especificación general del
formato ni autoriza a convertir automáticamente la tabla de origen.
"""
from decimal import Decimal as D, ROUND_HALF_UP, localcontext
import re
from core.certificacion_nativa_v6 import exigir, VarianteNoContrastada
from core.contenedor_cfb import CFBInvalido
from core.mediciones_men import _formula


_RE_EXPRESION = re.compile(rb'[Bb0-9+*/(). \-]+')
_TOL_UNIDAD = D('0.000000000000001')


def reconstruir_subtotal_bim(tabla, base, *, decimales):
    """Contrasta la geometría con otra tabla ordinaria del mismo estado.

    La expresión de cabecera debe coincidir con todas las filas tipo 5.
    Se aplica a B también en las deducciones de tipo 0, con su signo,
    y se multiplica el subtotal por el único valor D del cierre tipo 2.
    No se recibe el total esperado: la selección de esta regla depende
    de la estructura y de los identificadores BIM, no de la diferencia.
    """
    exigir(type(decimales) is int and 0<=decimales<=6,'Precisión BIM inválida.')
    exigir(tabla.version==base.version==11 and tabla.indicador==base.indicador==1
           and tabla.cabeceras==base.cabeceras and 5<=len(tabla.filas)==len(base.filas)<=100000,
           'Pareja BIM no contrastable.')
    a,z=tabla.filas,base.filas
    h,g=a[0],z[0]
    expr,tab,resto=h.texto.partition(b'\t')
    exigir(h.tipo==3 and g.tipo==1 and h.mascara is None and g.mascara is None
           and h.inicio_seccion and g.inicio_seccion and h.extension==g.extension==2000
           and h.enlace==g.enlace and bool(h.enlace) and h.metadatos==g.metadatos
           and h.comentario==g.comentario and tab and resto==g.texto
           and 0<len(expr)<=256 and _RE_EXPRESION.fullmatch(expr) and b'**' not in expr
           and b'b' in expr.lower(), 'Cabecera de fórmula BIM no contrastada.')
    c,cb=a[-1],z[-1]
    factor=c.dimensiones[3]
    exigir(c.tipo==cb.tipo==2 and c.mascara==8 and cb.mascara is None
           and c.extension==cb.extension==2000 and not c.texto and not cb.texto
           and not c.comentario and not cb.comentario and not c.enlace and not cb.enlace
           and not c.inicio_seccion and not cb.inicio_seccion
           and factor is not None and 0<factor<=10**6,'Multiplicador BIM no contrastado.')
    q=D(1).scaleb(-decimales)
    parciales=[];suma_base=D(0);suma=D(0);positivas=set();descuentos=set();zona_desc=False
    def red(v):
        exigir(v.is_finite() and abs(v)<=D(10)**24,'Resultado BIM fuera de alcance.')
        return v.quantize(q,rounding=ROUND_HALF_UP)
    with localcontext() as ctx:
        ctx.prec=60
        for i,(f,b) in enumerate(zip(a[1:-1],z[1:-1]),1):
            exigir(not f.inicio_seccion and not b.inicio_seccion and f.extension==b.extension==2000,
                   'Sección BIM múltiple o extensión no contrastada.')
            if f.tipo in (9,10):
                exigir(f.tipo==b.tipo and f.registro==b.registro and f.mascara is None,
                       'Separador BIM no coincide.')
                if f.tipo==9:
                    exigir(not zona_desc and positivas and f.metadatos[:3]==b'\0\0\x80',
                           'Separador de deducción BIM no contrastado.')
                    zona_desc=True
                else:
                    exigir(not zona_desc and not positivas,'Etiqueta BIM fuera de cabecera.')
                continue
            exigir(b.tipo==0 and f.enlace==b.enlace and f.enlace
                   and f.comentario==b.comentario and f.identificadores==b.identificadores,
                   'Identidad geométrica BIM no coincide.')
            x,y=f.dimensiones[:2];xb,yb=b.dimensiones[:2]
            signo=D(-1) if zona_desc else D(1)
            exigir(x is not None and xb is not None and abs(x-signo)<=_TOL_UNIDAD
                   and abs(xb-signo)<=_TOL_UNIDAD and y is not None and y==yb and y>=0
                   and f.dimensiones[2:]==b.dimensiones[2:]==(None,None),
                   'Dimensiones BIM no coinciden.')
            if zona_desc:
                ids=f.enlace.split(b';')
                exigir(f.tipo==0 and f.mascara==b.mascara==0x8003 and f.texto==b.texto
                       and len(ids)==2 and ids[0] in positivas and ids[1] and f.enlace not in descuentos,
                       'Deducción BIM no contrastada.')
                descuentos.add(f.enlace)
            else:
                exigir(f.tipo==5 and f.mascara==0x0203 and b.mascara==3
                       and f.texto==expr+b'\t' and not b.texto
                       and b';' not in f.enlace and f.enlace not in positivas,
                       'Línea de fórmula BIM no contrastada.')
                positivas.add(f.enlace)
            try:
                v=_formula(expr.lower(),(D(1),y,None,None))
            except CFBInvalido as exc:
                raise VarianteNoContrastada('Expresión BIM no evaluable.') from exc
            exigir(v>=0,'Resultado BIM no positivo.')
            p=red(signo*v);p0=red(xb*yb)
            suma+=p;suma_base+=p0
            parciales.append({'fila':i,'enlace':f.enlace,'signo':signo,
                              'area':y,'parcial_base':p0,'parcial_formula':p})
        exigir(positivas and zona_desc and descuentos,'Falta geometría o deducción BIM.')
        return {'formula':expr,'parciales':tuple(parciales),'subtotal_base':red(suma_base),
                'subtotal_formula':red(suma),'factor':factor,
                'cantidad_calculada':red(suma*factor),'regla_inferida':True,
                'importacion_autorizada':False}


def contrastar_subtotales_bim(puestos, tablas, errores, *, decimales):
    """Amplía solo las pendientes con una base ordinaria conciliada única.

    La coincidencia del total valida la reconstrucción en esa muestra,
    no demuestra una nueva regla binaria general. Nunca altera una
    cantidad nativa ni sustituye un cálculo estricto que ya concilia.
    """
    bases={f['tabla']:f for f in puestos if f['estado']=='conciliada'}
    # Preindexación por cabecera de grupo BIM, extensión y número de filas.
    candidatos={}
    for k,f in bases.items():
        t=tablas.get(k)
        if k in errores or t is None or t.version!=11 or not t.filas:
            continue
        h=t.filas[0]
        if h.tipo==1 and h.extension==2000 and h.enlace:
            candidatos.setdefault((h.enlace,len(t.filas)),[]).append(k)
    with localcontext() as ctx:
        ctx.prec=60
        q=D(1).scaleb(-decimales)
        for f in puestos:
            if f['estado']!='pendiente' or f['tabla'] in errores:
                continue
            t=tablas.get(f['tabla'])
            if t is None or t.version!=11 or not t.filas or t.filas[-1].mascara!=8:
                continue
            h=t.filas[0]
            posibles=candidatos.get((h.enlace,len(t.filas)),())
            # Evita amplificaciones de tiempo y asociaciones ambiguas.
            if len(posibles)>1000:
                continue
            soluciones=[]
            for k in posibles:
                try:
                    c=reconstruir_subtotal_bim(t,tablas[k],decimales=decimales)
                    exigir(c['subtotal_base']==bases[k]['cantidad_nativa'].quantize(q,rounding=ROUND_HALF_UP),
                           'Subtotal base no conciliado.')
                    soluciones.append((k,c))
                except VarianteNoContrastada:
                    continue
            if len(soluciones)!=1:
                continue
            k,c=soluciones[0]
            v=c['cantidad_calculada']
            dif=v-f['cantidad_nativa'].quantize(q,rounding=ROUND_HALF_UP)
            f.update(estado='conciliada_formula_inferida' if not dif else 'diferencia_formula_inferida',
                     tabla_contraste=k,cantidad_calculada=v,diferencia=dif,
                     reconstruccion=c)
            f['motivo']='Regla de cabecera y signo inferida, pendiente de corroboración independiente.'
