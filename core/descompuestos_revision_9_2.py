# SPDX-License-Identifier: GPL-3.0-or-later
"""Modelo auditable de los descompuestos activos 12/9 y 10/2.

No aplanar auxiliares ni convertir ausencias en ceros nativos. Los ceros de
contraste se emplean exclusivamente en la proyección económica, no en origen.
La coincidencia de una base con el subtotal no acredita su regla de edición.
"""
from collections import defaultdict
from dataclasses import dataclass
from decimal import Decimal as D, localcontext
from core.proyeccion_revision_9_2 import ordenar_grupo
from core.proyeccion_derribo_moderno import red
from core.indice_conceptos_moderno import leer_indice_conceptos
from core.campos_conceptos_modernos import leer_campos_conceptos
from core.relaciones_modernas import leer_relaciones_modernas


@dataclass(frozen=True)
class LineaACU:
    codigo: bytes
    clase: int
    unidad: bytes | None
    cantidad_nativa: D | None
    precio_nativo: D | None
    valores_nativos: tuple
    porcentaje: bool
    base_observada: D | None
    base_anterior: D | None
    parcial: D
    auxiliar: bool
    requiere_revision: bool
    diferencia_redondeo: bool
    posicion: int


@dataclass(frozen=True)
class GrupoACU:
    codigo: bytes
    declarado: D | None
    calculado: D
    lineas: tuple[LineaACU,...]
    @property
    def estado(self):
        if self.declarado is not None and red(self.declarado,2)!=self.calculado:
            return 'discrepancia'
        if self.declarado is None or any(x.requiere_revision for x in self.lineas):
            return 'incompleto'
        return 'conciliado'


def proyectar_acus(conceptos,relaciones,*,raiz,familia,revision,ampliar_f10=False):
    if ampliar_f10 and (familia,revision) not in ((10,0),(10,2)):
        raise ValueError('Variante histórica ampliada no contrastada.')
    if (familia,revision) not in ((12,9),(10,2)) and not ampliar_f10:
        raise ValueError('Variante no contrastada.')
    cs={c.codigo:c for c in conceptos}
    if len(cs)!=len(conceptos) or raiz not in cs or cs[raiz].clase is not None:
        raise ValueError('Raíz o conceptos inválidos.')
    rs=defaultdict(list)
    for r in relaciones:rs[r.padre].append(r)
    activos={raiz};pendientes=[raiz]
    while pendientes:
        for r in rs[pendientes.pop()]:
            if r.hijo not in cs or not r.referencia_completa:
                raise ValueError('Referencia activa incompleta.')
            if r.hijo not in activos:
                activos.add(r.hijo);pendientes.append(r.hijo)
    salida=[]
    with localcontext() as ctx:
        ctx.prec=64
        for k in sorted(activos):
            if not rs[k] or cs[k].clase not in (5,6,7,8):continue
            ls,_=ordenar_grupo(rs[k])
            prev=[];lineas=[]
            for r in ls:
                h=r.hijo;c=cs[h];v=dict(r.valores_5);q=v.get(0);p=c.precio_0
                if len(v)!=len(r.valores_5):raise ValueError('Índice económico duplicado.')
                pct=b'%' in h and (c.clase==9 or c.unidad==b'%')
                base=anterior=None;diferencia=False
                revisar=q is None or p is None
                if pct:
                    mascara=h.split(b'%',1)[0]
                    anterior=sum((x.parcial for x in prev if x.codigo.startswith(mascara)),D(0))
                    if q is not None:
                        base=red(q*100,2)
                        parcial=red(red(q,3)*red(p or D(0),2),2)
                        diferencia=parcial!=red(base*red(p or D(0),2)/100,2)
                        revisar|=base!=anterior
                    elif familia==10 and p is not None:
                        # Regla de máscara ya contrastada en esta familia.
                        parcial=red(anterior*red(p,2)/100,2)
                    else:
                        parcial=D(0)
                else:
                    parcial=red(red(q or D(0),3)*red(p or D(0),2),2)
                linea=LineaACU(h,c.clase,c.unidad,q,p,r.valores_5,pct,base,anterior,
                    parcial,bool(rs[h]),revisar,diferencia,r.posicion)
                lineas.append(linea);prev.append(linea)
            salida.append(GrupoACU(k,cs[k].precio_0,sum((x.parcial for x in lineas),D(0)),tuple(lineas)))
    return tuple(salida)


def leer_acus_revision_9_2(datos,*,raiz):
    i=leer_indice_conceptos(datos)
    return proyectar_acus(leer_campos_conceptos(datos),leer_relaciones_modernas(datos,revision=True),
                          raiz=raiz,familia=i.familia,revision=i.revision)


def contrastar_bc3(grupos,precios,relaciones):
    """Verificar cada código, orden, precio a dos decimales y cantidad/tasa.

    Las cantidades porcentuales del exportado son tasas, no bases nativas.
    Una ausencia solo se contrasta contra el cero exportado o, en porcentaje
    sin base, contra la tasa exportada; nunca se modifica el modelo.
    """
    for g in grupos:
        ls=relaciones[g.codigo]
        if [h for h,q in ls]!=[x.codigo for x in g.lineas]:
            raise ValueError('Orden BC3 diferente: '+repr(g.codigo))
        if red(precios[g.codigo],2)!=red(g.declarado or D(0),2):
            raise ValueError('Precio de grupo BC3 diferente: '+repr(g.codigo))
        for x,(h,q) in zip(g.lineas,ls):
            p=red(x.precio_nativo or D(0),2)
            if red(precios[h],2)!=p:raise ValueError('Precio BC3 diferente: '+repr((g.codigo,h)))
            if x.porcentaje:
                tasas=(p/100,) if x.cantidad_nativa is not None else (D(0),p/100)
                if q not in tasas:raise ValueError('Tasa BC3 diferente: '+repr((g.codigo,h)))
            elif q!=red(x.cantidad_nativa or D(0),3):
                raise ValueError('Cantidad BC3 diferente: '+repr((g.codigo,h)))


def leer_acus_f10_ampliado(datos,*,raiz):
    """Auditoría de descompuestos: conserva discrepancias; no los convierte."""
    i=leer_indice_conceptos(datos)
    return proyectar_acus(leer_campos_conceptos(datos),leer_relaciones_modernas(datos,revision=True),
        raiz=raiz,familia=i.familia,revision=i.revision,ampliar_f10=True)
