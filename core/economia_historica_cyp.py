# SPDX-License-Identifier: GPL-3.0-or-later
"""Lectura de registros económicos históricos de bases DBD/IDX/DAT.

Las variantes 7 y 10 se distinguen por su registro, no por el nombre del
archivo. Se conservan los dos valores de las relaciones y sus indicadores
sin asumir todavía cómo se aplican los porcentajes ni los costes históricos.
"""
from collections import Counter
from dataclasses import dataclass
from decimal import Decimal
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
            "autorizacion_importacion":False}
