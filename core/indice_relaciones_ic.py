# SPDX-License-Identifier: GPL-3.0-or-later
"""Índice redundante de padres e hijos de conceptos IC.

Solo se interpreta el prefijo contado de las referencias. Los bytes
posteriores no se recorren como vínculos activos ni como magnitudes.
"""
from collections import defaultdict
from dataclasses import dataclass
from core.certificacion_nativa_v6 import exigir, VarianteNoContrastada
from core.contraste_certificacion_v17 import _Cursor, leer_capitulo_v17
from core.presupuesto_historico_mixto import leer_capitulo_historico


@dataclass(frozen=True)
class IndiceRelacionesIC:
    padres: tuple[bytes,...]
    hijos: tuple[bytes,...]
    cola_no_interpretada: bytes
    registro: bytes


def leer_indice_relaciones_ic(b):
    exigir(isinstance(b,bytes),'Índice de relaciones IC inválido.')
    c=_Cursor(b)
    def lista():
        exigir(c.leer(5)==b'\xff'*4+b'\0',
               'Marcador de referencias IC no contrastado.')
        n=c.entero()
        exigir(n<=100000 and n<=(len(b)-c.p)//4,'Número de referencias IC inválido.')
        rr=[]
        for _ in range(n):
            k=c.leer(c.entero(1))
            exigir(len(k)>2 and k.startswith(b'IC') and b'\0' not in k,
                   'Referencia de concepto IC inválida.')
            rr.append(k)
        exigir(len(rr)==len(set(rr)),'Referencia de concepto IC duplicada en una lista.')
        return tuple(rr)
    padres=lista();hijos=lista()
    return IndiceRelacionesIC(padres,hijos,b[c.p:],b)


def contrastar_indice_relaciones_ic(registros, hijos):
    """Compara pertenencia, no orden, con el grafo de primarios ya leído."""
    exigir(set(hijos)=={k for k in registros if k.startswith(b'IC')},
           'Inventario de conceptos y grafo IC distintos.')
    padres=defaultdict(set)
    for k,referencias in hijos.items():
        for h in referencias:
            exigir(h in hijos,'Hijo de primario IC no existe.')
            padres[h].add(k)
    indices={};aislados=[];ausentes=[];ilegibles={};diferencias={}
    relaciones=sum(len(set(h)) for h in hijos.values())
    for k,hs in hijos.items():
        b=bytes(registros[k][1]);ps=padres[k];hs=set(hs)
        if not b:
            if ps or hs:ausentes.append(k)
            else:aislados.append(k)
            continue
        try:i=leer_indice_relaciones_ic(b)
        except VarianteNoContrastada as exc:
            ilegibles[k]={'motivo':str(exc),'registro':b};continue
        indices[k]=i
        dp=ps-set(i.padres);ep=set(i.padres)-ps
        dh=hs-set(i.hijos);eh=set(i.hijos)-hs
        if dp or ep or dh or eh:
            diferencias[k]={'padres_ausentes':tuple(sorted(dp)),
                            'padres_sobrantes':tuple(sorted(ep)),
                            'hijos_ausentes':tuple(sorted(dh)),
                            'hijos_sobrantes':tuple(sorted(eh))}
    estado=('diferencia' if ausentes or diferencias else
            'pendiente' if ilegibles else 'conciliado')
    return {'estado':estado,'conceptos':len(hijos),'relaciones':relaciones,
            'indices':indices,'indices_leidos':len(indices),
            'indices_con_cola':sum(bool(i.cola_no_interpretada) for i in indices.values()),
            'aislados_sin_indice':tuple(sorted(aislados)),
            'ausentes_con_relaciones':tuple(sorted(ausentes)),
            'ilegibles':ilegibles,'diferencias':diferencias,'importacion_autorizada':False}


def auditar_indice_relaciones_ic(registros, *, presupuesto, descompuestos, catalogo):
    """Obtiene el grafo de un solo estado, sin unir catálogos con obras."""
    if catalogo.get('conceptos'):
        hijos={k:tuple(x.hijo for x in c.relaciones) for k,c in catalogo['conceptos'].items()}
    elif descompuestos.get('conceptos'):
        hijos={}
        historico=bool(presupuesto.get('version_mixta'))
        for k,c in descompuestos['conceptos'].items():
            if c.tipo in (3,7):
                raw=bytes(registros[k][0])
                cap=(leer_capitulo_historico(raw) if historico else
                     leer_capitulo_v17(raw,variantes_presupuesto=True))
                hijos[k]=tuple(x.hijo for x in cap.relaciones)
            else:hijos[k]=tuple(x.hijo for x in c.relaciones)+c.complementos
    else:
        return {'estado':'sin_grafo_contrastado','importacion_autorizada':False}
    return contrastar_indice_relaciones_ic(registros,hijos)
