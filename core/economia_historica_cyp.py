# SPDX-License-Identifier: GPL-3.0-or-later
"""Lectura de registros económicos históricos de bases DBD/IDX/DAT.

Las variantes 7 y 10 se distinguen por su registro, no por el nombre del
archivo. Se conservan los dos valores de las relaciones y sus indicadores
sin asumir todavía cómo se aplican los porcentajes ni los costes históricos.
"""
from collections import Counter
from dataclasses import dataclass
from decimal import Decimal, ROUND_HALF_UP, localcontext
from types import MappingProxyType
from core.lector_cyp import _Lector, FormatoCYPInvalido
from core.economia_cyp import _campo, _numero


@dataclass(frozen=True)
class LineaHistorica:
    clave: bytes
    valor: Decimal
    factor: Decimal
    indicadores: bytes


@dataclass(frozen=True)
class ConceptoHistorico:
    clave: bytes
    variante: int
    unidad: bytes
    resumen: bytes
    descripcion: bytes
    tipo: int
    precio: Decimal
    indicadores: bytes
    identificadores: bytes
    metadatos: bytes
    cabecera_relaciones: bytes
    relaciones: tuple[LineaHistorica, ...]


def leer_concepto_historico(registro):
    l=_Lector(registro.principal)
    variante=l.entero()
    if not registro.clave.startswith(b"IC") or variante not in (7,10):
        raise FormatoCYPInvalido("Variante histórica no contrastada.")
    n=l.entero()
    if n>4096:
        raise FormatoCYPInvalido("Demasiados identificadores.")
    ids=bytes(l.leer(n*4))
    unidad=_campo(l,64)
    flags=bytes(l.leer(3))
    tipo=flags[1]
    if flags[0]!=0 or flags[2] not in (0,16) or tipo not in (0,2,3,7,16,32,48,64):
        raise FormatoCYPInvalido("Tipo histórico no contrastado.")
    resumen,descripcion=_campo(l),_campo(l)
    meta=bytes(l.leer(8))
    precio=_numero(l,1e15)
    relaciones=[]
    if tipo in (2,3,7) and len(l.datos)-l.pos!=23:
        cabecera=bytes(l.leer(19 if variante==10 else 15))
        cantidad=l.entero()
        if cantidad>100000 or cantidad>(len(l.datos)-l.pos-4)//30:
            raise FormatoCYPInvalido("Número de relaciones históricas incoherente.")
        if not cantidad:
            raise FormatoCYPInvalido("Descomposición histórica vacía.")
        for _ in range(cantidad):
            codigo=_campo(l,255)
            if not codigo:
                raise FormatoCYPInvalido("Referencia histórica vacía.")
            anterior=bytes(l.leer(3))
            valor=_numero(l,1e15)
            factor=_numero(l,1e15)
            posterior=bytes(l.leer(8))
            relaciones.append(LineaHistorica(b"IC"+codigo,valor,factor,anterior+posterior))
        if bytes(l.leer(4))!=bytes(4):
            raise FormatoCYPInvalido("Terminador histórico no contrastado.")
    else:
        cabecera=bytes(l.leer(23))
        if cabecera!=bytes(23) or tipo in (2,7):
            raise FormatoCYPInvalido("Campos de concepto simple no contrastados.")
    l.fin()
    return ConceptoHistorico(registro.clave,variante,unidad,resumen,descripcion,
                             tipo,precio,flags,ids,meta,cabecera,tuple(relaciones))


def catalogar_historico(base):
    conceptos,pendientes={},{}
    for k,r in base.registros.items():
        if not k.startswith(b"IC"):
            continue
        try:
            conceptos[k]=leer_concepto_historico(r)
        except FormatoCYPInvalido as e:
            pendientes[k]=str(e)
    return MappingProxyType(conceptos),MappingProxyType(pendientes)


def auditar_historico(base):
    conceptos,pendientes=catalogar_historico(base)
    tipos=Counter(c.tipo for c in conceptos.values())
    faltantes=sum(r.clave not in conceptos for c in conceptos.values() for r in c.relaciones)
    return {"version_indice":base.version_indice,"registros":len(base.registros),
            "conceptos_recuperados":len(conceptos),"conceptos_pendientes":len(pendientes),
            "tipos":dict(tipos),"descompuestos":tipos[2],
            "lineas_descomposicion":sum(len(c.relaciones) for c in conceptos.values() if c.tipo==2),
            "lineas_jerarquia":sum(len(c.relaciones) for c in conceptos.values() if c.tipo in (3,7)),
            "referencias_pendientes":faltantes,
            "metadatos_indice_bytes":len(base.metadatos_indice),
            "conciliacion":dict(Counter(f.estado for f in conciliar_historico(conceptos))),
            "autorizacion_importacion":False}


@dataclass(frozen=True)
class ConciliacionHistorica:
    clave: bytes
    declarado: Decimal
    calculado: Decimal | None
    diferencia: Decimal | None
    estado: str


def conciliar_historico(conceptos, *, decimales=2):
    """Contrasta las dos reglas observadas sin sustituir el precio declarado.

    Los porcentajes de tipo 64 contienen el rendimiento y la base de
    aplicación en la propia relación. No se usa el precio del concepto
    porcentual como base. No se autoriza una base con referencias ausentes
    ni se infiere el significado de factores ordinarios distintos de uno.
    """
    if type(decimales) is not int or not 0<=decimales<=6:
        raise FormatoCYPInvalido("Precisión monetaria no válida.")
    q=Decimal(1).scaleb(-decimales)
    filas=[]
    with localcontext() as ctx:
        ctx.prec=60
        for clave,c in conceptos.items():
            if c.tipo!=2:
                continue
            parciales=[]
            motivo=None
            for r in c.relaciones:
                h=conceptos.get(r.clave)
                if h is None:
                    motivo="referencia ausente"
                    break
                if b"%" in r.clave:
                    # Algunos recursos con '%' en el código tienen un tipo
                    # distinto; no se les atribuye semántica automáticamente.
                    if h.tipo!=64 or h.unidad!=b"%":
                        motivo="porcentaje no contrastado"
                        break
                    # La base se almacena como double: por ejemplo, 21.10
                    # puede aparecer como 21.099999999999998. Se admite
                    # su normalización solo dentro del error binario.
                    base=r.factor.quantize(q,rounding=ROUND_HALF_UP)
                    if abs(base-r.factor)>max(Decimal("1e-8"),abs(r.factor)*Decimal("1e-12")):
                        motivo="base porcentual de precisión no contrastada"
                        break
                    importe=r.valor*base
                elif r.factor==1 and h.tipo not in (3,7,64):
                    importe=r.valor*h.precio
                else:
                    motivo="factor o tipo no contrastado"
                    break
                parciales.append(importe)
            if motivo:
                filas.append(ConciliacionHistorica(clave,c.precio,None,None,motivo))
                continue
            total=sum(parciales,Decimal(0)).quantize(q,rounding=ROUND_HALF_UP)
            parcial=sum((p.quantize(q,rounding=ROUND_HALF_UP) for p in parciales),Decimal(0))
            if parcial==c.precio:
                estado="conciliado por parciales"
            elif total==c.precio:
                estado="conciliado por total"
            else:
                estado="diferencia"
            filas.append(ConciliacionHistorica(clave,c.precio,parcial,parcial-c.precio,estado))
    return tuple(filas)
