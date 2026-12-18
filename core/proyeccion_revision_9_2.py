# SPDX-License-Identifier: GPL-3.0-or-later
"""Proyección económica de jerarquías 12/9 y 10/2.

Preserva las cantidades y precios ausentes, los valores adicionales y la
identidad de cada ocurrencia. No reconstruye ACU ni certificaciones activas.
La igualdad económica no autoriza la importación general.
"""
from collections import defaultdict
from decimal import Decimal as D, localcontext
from core.indice_conceptos_moderno import leer_indice_conceptos
from core.campos_conceptos_modernos import leer_campos_conceptos
from core.relaciones_modernas import leer_relaciones_modernas
from core.proyeccion_presupuesto_simple_moderno import FilaSimple, PresupuestoSimple
from core.proyeccion_derribo_moderno import red
from dataclasses import dataclass

@dataclass(frozen=True)
class RelacionProyectada:
    ruta: tuple[int,...]
    padre: bytes
    hijo: bytes
    clase: int
    valores: tuple
    ordinal: int | None
    posicion: int

@dataclass(frozen=True)
class JerarquiaModerna:
    presupuesto: PresupuestoSimple
    relaciones: tuple[RelacionProyectada,...]
    con_descompuesto: tuple[bytes,...]
    familia: int
    revision: int
    importacion_autorizada: bool = False


def ordenar_grupo(ls):
    ords={}
    for r in ls:
        o=dict(r.campos_adicionales).get(3)
        if o is not None:
            if not isinstance(o,bytes) or len(o)!=4 or int.from_bytes(o,'little')==0:
                raise ValueError('Ordinal inválido.')
            ords[r.posicion]=int.from_bytes(o,'little')
    if len(set(ords.values()))!=len(ords) or len({r.posicion for r in ls})!=len(ls):
        raise ValueError('Orden ambiguo.')
    return sorted(ls,key=lambda r:(r.posicion not in ords,ords.get(r.posicion,0),r.posicion)),ords


def proyectar_jerarquia(conceptos,relaciones,*,raiz,familia,revision,ampliar_f10=False,capitulo_cero=False):
    # La modalidad ampliada es exclusivamente para contrastar la lectura.
    # No modifica el alcance de los importadores existentes.
    if ampliar_f10 and (familia,revision) not in ((10,0),(10,2)):
        raise ValueError('Variante histórica ampliada no contrastada.')
    if (familia,revision) not in ((12,9),(10,2)) and not ampliar_f10:
        raise ValueError('Variante no contrastada.')
    cs={c.codigo:c for c in conceptos}
    if len(cs)!=len(conceptos) or raiz not in cs or cs[raiz].clase is not None or cs[raiz].precio_0 is None:
        raise ValueError('Raíz económica no contrastada.')
    grupos=defaultdict(list)
    for r in relaciones:grupos[r.padre].append(r)
    filas=[];trazas=[];capitulos={raiz};descompuestos=set();usados={raiz}
    def recorrer(k,ruta):
        ls=grupos[k]
        if len(ruta)>=6 or not ls or len({r.hijo for r in ls})!=len(ls):
            raise ValueError('Grupo vacío, profundo o repetido.')
        ls,ords=ordenar_grupo(ls)
        total=D(0)
        for i,r in enumerate(ls,1):
            if not r.referencia_completa or r.hijo not in cs:
                raise ValueError('Referencia incompleta.')
            c=cs[r.hijo];h=r.hijo;sub=ruta+(i,);usados.add(h)
            valores=dict(r.valores_5);q=valores.get(0);p=c.precio_0
            es=c.clase==4
            if len(valores)!=len(r.valores_5):
                raise ValueError('Índice económico duplicado.')
            if familia==12:
                if set(valores)-({0,1,2,3,4} if es else {0}) or (es and any(v!=1 for v in valores.values())):
                    raise ValueError('Índice económico no contrastado.')
            elif ampliar_f10 and es:
                if set(valores)-{0,1,2,3,4} or any(v!=1 and not (capitulo_cero and i==0 and v==0 and p==0) for i,v in valores.items()):
                    raise ValueError('Índice económico de capítulo no contrastado.')
            elif set(valores)-({0} if es else {0,1}):
                raise ValueError('Índice económico no contrastado.')
            if es:
                if h in capitulos or (q not in (D(1),None) and not (capitulo_cero and q==0 and p==0)) or (q is None and familia!=10):
                    raise ValueError('Capítulo no contrastado.')
                capitulos.add(h)
                cq=D(1)
            else:
                if c.clase!=5 and not (familia==12 and c.clase==8) and not (
                        ampliar_f10 and revision==0 and c.clase==6 and not grupos[h]):
                    raise ValueError('Clase de partida no contrastada.')
                cq=red(q,3) if q is not None else D(0)
                if grupos[h]:descompuestos.add(h)
            cp=red(p,2) if p is not None else D(0)
            pos=len(filas);filas.append(None)
            trazas.append(RelacionProyectada(sub,k,h,c.clase,r.valores_5,ords.get(r.posicion),r.posicion))
            if es:
                importe=recorrer(h,sub)
                if importe!=cp:raise ValueError('Capítulo no conciliado.')
            else:importe=red(cq*cp,2)
            filas[pos]=FilaSimple(sub,h,k,es,q,p,cq,cp,importe,'ordinal_y_fisico')
            total+=importe
        return total
    with localcontext() as ctx:
        ctx.prec=64
        total=recorrer(raiz,())
        declarado=red(cs[raiz].precio_0,2)
        if total!=declarado:raise ValueError('Raíz no conciliada.')
    # Separar también los recursos de la obra de los conceptos ajenos.
    pendientes=list(usados)
    while pendientes:
        k=pendientes.pop()
        for r in grupos[k]:
            if r.hijo in cs and r.hijo not in usados:
                usados.add(r.hijo);pendientes.append(r.hijo)
    p=PresupuestoSimple(raiz,declarado,total,tuple(filas),tuple(sorted(cs.keys()-usados)))
    return JerarquiaModerna(p,tuple(trazas),tuple(sorted(descompuestos)),familia,revision)


def proyectar_revision_9_2(datos,*,raiz):
    i=leer_indice_conceptos(datos)
    return proyectar_jerarquia(leer_campos_conceptos(datos),
        leer_relaciones_modernas(datos,revision=True),raiz=raiz,familia=i.familia,revision=i.revision)


def proyectar_lectura_f10(datos,*,raiz):
    """Auditoría económica de 10/0 y 10/2, conservando las ausencias.

    Los índices adicionales de precio y relación no se proyectan como
    certificaciones. Una conciliación exacta no habilita la edición ni la
    importación general. Los precios sin valor mantienen su ausencia en
    FilaSimple, aunque su aportación al presupuesto conciliado sea cero.
    """
    i=leer_indice_conceptos(datos)
    return proyectar_jerarquia(leer_campos_conceptos(datos),
        leer_relaciones_modernas(datos,revision=True),raiz=raiz,
        familia=i.familia,revision=i.revision,ampliar_f10=True)
