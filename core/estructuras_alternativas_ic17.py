# SPDX-License-Identifier: GPL-3.0-or-later
"""Auditoría de magnitudes alternativas de capítulos modernos IC v17.

Contrasta las dos estructuras sin asignarles nombre contractual. Se
distingue la suma de importes de los hijos almacenados de la suma
reconstruida de las partidas. No rellena cantidades o precios perdidos.
"""
from decimal import Decimal as D, localcontext, ROUND_HALF_UP
from core.certificacion_nativa_v6 import exigir, numero, centimos
from core.contraste_certificacion_v17 import leer_capitulo_v17
from core.contraste_presupuesto_ic17 import _precio


def _estado(declarado, directo, coste):
    return ('coinciden_ambos' if declarado==directo==coste else
            'coincide_directo' if declarado==directo else
            'coincide_con_coste_candidato' if declarado==coste else 'diferencia')


def contrastar_estructuras_alternativas_ic17(registros, *, presupuesto):
    """Calcula candidatos con cada cantidad y precio de su estructura.

    El cuarto double de relación (desplazamiento 30) se contrasta como
    candidato de cantidad tercera, no se declara su semántica universal.
    Los capítulos son acumuladores de subtotales (sin multiplicar otra
    vez por rendimientos de capítulo). Conserva también sumas locales.
    """
    with localcontext() as ctx:
        ctx.prec=60
        return _contrastar(registros,presupuesto)


def _contrastar(registros,presupuesto):
    raiz=b'IC\x01'
    exigir(presupuesto.get('filas') and presupuesto.get('capitulos') and
           not presupuesto.get('version_mixta'),'Se requiere presupuesto moderno leído.')
    caps_esperados={x['codigo'] for x in presupuesto['capitulos']}
    eco=presupuesto['configuracion']
    tasas=tuple(x.quantize(D('.000001'),rounding=ROUND_HALF_UP) for x in eco.porcentajes_costes[1:])
    precios={};capitulos={};filas=[];activos=set()
    def leer_precio(k):
        exigir(k in registros,'Hijo de alternativa IC ausente.')
        if k not in precios:precios[k]=_precio(registros[k])
        return precios[k]
    def recorrer(k,prof):
        exigir(k in caps_esperados and k not in activos and k not in capitulos and prof<64,
               'Capítulo alternativo IC ausente, repetido o cíclico.')
        activos.add(k)
        cap=leer_capitulo_v17(registros[k],variantes_presupuesto=True)
        tipo,ps=leer_precio(k)
        exigir(tipo==(7 if k==raiz else 3),'Tipo de capítulo inesperado.')
        suma=[[D(0)]*4 for _ in tasas]
        for r in cap.relaciones:
            t,ph=leer_precio(r.hijo)
            if t in (3,7):
                s=recorrer(r.hijo,prof+1)
                for i in range(2):
                    s[i]=s[i][:2]+[ph[i+1]]*2
            else:
                q=(r.factor*r.cantidad_alternativa,r.factor*numero(r.metadatos,30))
                p=ph[1:];s=[];detalle=[]
                for i in range(2):
                    pu=centimos(p[i]*(1+tasas[i]/100))
                    a,b=centimos(q[i]*p[i]),centimos(q[i]*pu)
                    s.append([a,b,a,b])
                    detalle.append({'cantidad':q[i],'precio_almacenado':p[i],
                                    'precio_con_coste_candidato':pu,'importe_directo':a,
                                    'importe_con_coste_candidato':b})
                filas.append({'padre':k,'partida':r.hijo,'referencia':r.medicion,
                              'factor':r.factor,'cantidad_principal':r.cantidad,
                              'cantidad_alternativa_almacenada':r.cantidad_alternativa,
                              'cuarto_valor_almacenado':numero(r.metadatos,30),
                              'estructuras':tuple(detalle)})
            for i in range(2):suma[i]=[x+y for x,y in zip(suma[i],s[i])]
        activos.remove(k)
        info=[]
        for i in range(2):
            p=ps[i+1];a,b,c,d=suma[i]
            er=_estado(p,a,b);el=_estado(p,c,d)
            categoria=('conciliado_recursivo' if er!='diferencia' else
                       'conciliado_solo_local' if el!='diferencia' else
                       'importe_en_capitulo_vacio' if not cap.relaciones and p else
                       'diferencia_local')
            info.append({'declarado':p,'recursivo_directo':a,'recursivo_con_coste_candidato':b,
                         'local_directo':c,'local_con_coste_candidato':d,
                         'estado_recursivo':er,'estado_local':el,'categoria':categoria,
                         'diferencias':(p-a,p-b,p-c,p-d)})
        capitulos[k]=tuple(info)
        return suma
    recorrer(raiz,0)
    exigir(set(capitulos)==caps_esperados,'Capítulos alternativos IC fuera del árbol.')
    esperado={(f['padre'],f['partida'],f['referencia']) for f in presupuesto['filas']}
    exigir(esperado=={(f['padre'],f['partida'],f['referencia']) for f in filas},
           'Partidas alternativas fuera de la jerarquía.')
    estados=[]
    for i in range(2):
        ss=[cap[i] for cap in capitulos.values()]
        cd=all(not x['diferencias'][0] for x in ss)
        cc=all(not x['diferencias'][1] for x in ss)
        # Requiere un mismo candidato en todo el árbol, no uno por capítulo.
        estados.append('indeterminado_ambos' if cd and cc else
                       'coincide_directo' if cd else
                       'coincide_con_coste_candidato' if cc else 'diferencia')
    return {'estado':'leido','estados_recursivos':tuple(estados),'tasas_candidatas':tasas,
            'capitulos':capitulos,'filas':tuple(filas),'totales':capitulos[raiz],
            'importacion_autorizada':False}
