# SPDX-License-Identifier: GPL-3.0-or-later
"""Contraste de presupuesto por jerarquía IC v17 y condiciones v24.

No confunde las estructuras alternativas de precios con el presupuesto.
Evalúa escenarios, no persiste un pie contractual inferido.
"""
from decimal import Decimal as D, ROUND_HALF_UP, localcontext, DecimalException
import re
import math
from core.certificacion_nativa_v6 import exigir, numero, centimos, VarianteNoContrastada
from core.contraste_certificacion_v17 import _cabecera, leer_capitulo_v17
from core.economia_nativa_v24 import leer_economia_v24, contrastar_economia_v24_bc3


def _precio(b):
    c,t = _cabecera(b)
    exigir(t in (0,2,3,7),'Tipo IC de presupuesto no contrastado.')
    # Tres estructuras económicas originales. Solo la primera se interpreta
    # aquí: precio directo de partida o importe de capítulo con costes.
    exigir(len(b)-c.p >= 29,'Precios IC truncados.')
    precios = tuple(numero(b,c.p+5+8*i) for i in range(3))
    return t,precios


def _a_centimos(p):
    red=centimos(p)
    return red if abs(p-red)<=2*D(str(math.ulp(float(p)))) else None


def _decimal(v):
    try:
        x=D(str(v))
    except (ValueError,TypeError,DecimalException) as exc:
        raise VarianteNoContrastada('Valor BC3 no interpretable.') from exc
    exigir(x.is_finite() and abs(x)<=10**15,'Valor BC3 no válido.')
    return x


def contrastar_presupuesto_ic17(registros, *, bc3=None):
    """Recorre el árbol completo de capítulos, incluidas partidas sin medición.

    Entrada: mapa de primarios binarios de una única instantánea. El modelo
    BC3 opcional debe ser homónimo y no se reutiliza en otras revisiones.
    Solo capítulo con factor y rendimiento 1; sin fórmulas alternativas de
    costes ni aplicación automática de GG/BI/impuesto. Un total cero no
    prueba que se haya desactivado un porcentaje configurado.
    """
    with localcontext() as ctx:
        ctx.prec=60
        return _contrastar(registros,bc3)


def _contrastar(registros,bc3):
    raiz=b'IC\x01'
    exigir(raiz in registros and b'DG_DATOSBDARQ' in registros,
           'Raíz o cabecera económica ausente.')
    econ=leer_economia_v24(registros[b'DG_DATOSBDARQ'])
    exigir(econ.etiqueta_impuesto in (b'',b'TVA',b'IVA'),
           'Impuesto de catálogo fuera de alcance.')
    # El porcentaje se normaliza a seis decimales, evitando residuo IEEE.
    def pct(x):return x.quantize(D('.000001'),rounding=ROUND_HALF_UP)
    ci=pct(econ.porcentajes_costes[0])
    if bc3 is not None:
        exigir(isinstance(bc3,dict) and isinstance(bc3.get('raiz'),str)
               and bool(bc3['raiz']) and isinstance(bc3.get('conceptos'),dict)
               and isinstance(bc3.get('descomp'),dict) and isinstance(bc3.get('capitulos'),set),
               'Modelo de presupuesto BC3 incompleto.')
    visitados=set(); refs=set(); filas=[]; caps=[]; diferencias_bc3=[]
    def codigo(k):
        try:return bc3['raiz'] if k==raiz else k[2:].decode('cp1252')
        except UnicodeError as exc:
            raise VarianteNoContrastada('Código IC no representable en BC3.') from exc
    def contraste(k,precio):
        if bc3 is None:return
        p=codigo(k)
        f=bc3['conceptos'].get(p)
        if f is None or f.get('precio') is None:
            diferencias_bc3.append((p,'precio_ausente',precio,None))
        elif abs(_decimal(f['precio'])-precio)>2*D(str(math.ulp(float(precio)))):
            diferencias_bc3.append((p,'precio',precio,_decimal(f['precio'])))
    def recorrer(k,pila):
        exigir(k in registros and k not in visitados and k not in pila and len(pila)<64,
               'Capítulo ausente, repetido o cíclico.')
        visitados.add(k)
        t,ps=_precio(registros[k])
        exigir(t==(7 if k==raiz else 3),'Tipo de capítulo inesperado.')
        declarado=_a_centimos(ps[0])
        exigir(declarado is not None,'Precisión monetaria de capítulo no contrastada.')
        cap=leer_capitulo_v17(registros[k],variantes_presupuesto=True)
        directo=D(0); candidato=D(0)
        if bc3 is not None:
            p=codigo(k)
            br=bc3['descomp'].get(p,())
            if [codigo(r.hijo) for r in cap.relaciones] != [r[0] for r in br]:
                diferencias_bc3.append((p,'relaciones',tuple(codigo(r.hijo) for r in cap.relaciones),
                                        tuple(r[0] for r in br)))
            else:
                for nr,b in zip(cap.relaciones,br):
                    if any((n-_decimal(x)).quantize(D('.000001'),rounding=ROUND_HALF_UP)
                           for n,x in ((nr.factor,b[1]),(nr.cantidad,b[2]))):
                        diferencias_bc3.append((p,'factor_cantidad',codigo(nr.hijo),(b[1],b[2])))
            contraste(k,declarado)
        for r in cap.relaciones:
            exigir(r.hijo in registros,'Hijo de capítulo ausente.')
            th,ph=_precio(registros[r.hijo])
            if th in (3,7):
                exigir(r.factor==1 and r.cantidad==1 and r.medicion is None,
                       'Relación de subcapítulo no contrastada.')
                a,b=recorrer(r.hijo,pila|{k})
            else:
                exigir(th in (0,2),'Partida de tipo no contrastado.')
                if r.medicion is not None:
                    exigir(r.medicion in registros and r.medicion not in refs,
                           'Medición ausente o duplicada.')
                    refs.add(r.medicion)
                q=r.factor*r.cantidad
                directo_unitario=_a_centimos(ph[0])
                if directo_unitario is None:
                    # En una partida sin cantidad el importe es cero cualquiera
                    # que sea la precisión unitaria; no se infiere su precio con costes.
                    exigir(q==0,'Precisión de precio unitario no contrastada con cantidad no nula.')
                    directo_unitario=ph[0]
                    pu=None
                    a=b=D('0.00')
                else:
                    pu=centimos(directo_unitario*(1+ci/100))
                    a,b=centimos(q*directo_unitario),centimos(q*pu)
                filas.append({'padre':k,'partida':r.hijo,'referencia':r.medicion,
                              'factor':r.factor,'rendimiento':r.cantidad,
                              'cantidad':q,'precios_originales':ph,
                              'precio_directo':directo_unitario,'precio_con_coste_candidato':pu,
                              'importe_directo':a,'importe_con_coste_candidato':b})
                contraste(r.hijo,directo_unitario)
            directo+=a;candidato+=b
        caps.append({'codigo':k,'precios_originales':ps,'declarado':declarado,
                     'directo':directo,'con_coste_candidato':candidato,
                     'diferencia_directo':declarado-directo,
                     'diferencia_con_coste_candidato':declarado-candidato})
        return directo,candidato
    directo,candidato=recorrer(raiz,set())
    exigir(filas,'No existe ninguna partida presupuestaria contrastada.')
    # Comprueba que no se han omitido referencias ni capítulos.
    caps_existentes=set()
    for k,b in registros.items():
        if k.startswith(b'IC') and b[:4]==b'\x11\0\0\0':
            c,t=_cabecera(b)
            if t in (3,7):caps_existentes.add(k)
    refs_existentes={k for k in registros if re.fullmatch(rb'MED(?:IC_[0-9]{8}|CER[ 0-9]{8})',k)}
    exigir(caps_existentes==visitados and refs_existentes==refs,
           'Capítulos o mediciones quedan fuera de la jerarquía.')
    if bc3 is not None and {codigo(k) for k in visitados}!=bc3['capitulos']:
        diferencias_bc3.append((bc3['raiz'],'conjunto_capitulos',
                                tuple(sorted(codigo(k) for k in visitados)),
                                tuple(sorted(bc3['capitulos']))))
    cd=all(not c['diferencia_directo'] for c in caps)
    cc=all(not c['diferencia_con_coste_candidato'] for c in caps)
    estado=('indeterminado_ambos' if cd and cc else 'coincide_con_coste_candidato' if cc
            else 'coincide_directo' if cd else 'diferencia')
    # Escenario de oferta, según fórmula aditiva sobre la misma base,
    # no declaración de que se haya aplicado ni fórmula de una certificación.
    base=caps[-1]['declarado']
    gg=centimos(base*pct(econ.gastos_generales)/100)
    bi=centimos(base*pct(econ.beneficio_industrial)/100)
    suma=base+gg+bi
    iva=centimos(suma*pct(econ.impuesto)/100)
    resultado={'estado':estado,'total_directo':directo,'total_con_coste_candidato':candidato,
               'total_declarado':base,'configuracion':econ,'coste_candidato':ci,
               'filas':tuple(filas),'capitulos':tuple(caps),
               'escenario_oferta_sin_verificar_aplicacion':{'base':base,'gg':gg,'bi':bi,
                          'sin_impuesto':suma,'impuesto':iva,'con_impuesto':suma+iva},
               'importacion_autorizada':False}
    if bc3 is not None:
        resultado['contraste_bc3']={'diferencias_estructura_y_precios':tuple(diferencias_bc3),
                                    'configuracion':contrastar_economia_v24_bc3(econ,bc3)}
    return resultado
