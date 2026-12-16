# SPDX-License-Identifier: GPL-3.0-or-later
"""Mediciones y certificación de la variante histórica de obra 2005.

Los campos se leen exclusivamente de los registros indexados. Los cuatro
puestos de MEDCER se conservan; únicamente se interpreta el cuarto como
cantidad certificada cuando está presente el indicador de precio de la
certificación. No se asignan fases ficticias a los demás puestos.
"""
from dataclasses import dataclass
from decimal import Decimal as D, ROUND_HALF_UP, localcontext
import struct
import math
from types import MappingProxyType
from core.lector_cyp import _Lector, FormatoCYPInvalido


@dataclass(frozen=True)
class CantidadHistorica:
    posicion: int
    cantidad: D
    auxiliar: D
    tabla: bytes | None


@dataclass(frozen=True)
class MedicionCertificada:
    clave: bytes
    cantidades: tuple[CantidadHistorica,...]
    precio_certificado: D | None
    cantidad_certificada: D | None
    importe: D | None
    indicadores: bytes


def _numero(l):
    n=struct.unpack("<d",l.leer(8))[0]
    if not math.isfinite(n) or abs(n)>1e15:
        raise FormatoCYPInvalido("Número de medición fuera de alcance.")
    return D(str(n))


def leer_medcer(registro):
    l=_Lector(registro.principal)
    if not registro.clave.startswith(b"MEDCER") or bytes(l.leer(4))!=b"\xff\xff\x02\x00":
        raise FormatoCYPInvalido("Variante de medición histórica no contrastada.")
    if len(registro.secundario):
        raise FormatoCYPInvalido("Datos secundarios de medición no interpretados.")
    n=l.entero()
    if not 1<=n<=4:
        raise FormatoCYPInvalido("Número de puestos de medición no contrastado.")
    cantidades=[]
    for j in range(n):
        if l.entero(1)!=0:
            raise FormatoCYPInvalido("Indicador de cantidad no contrastado.")
        q,aux=_numero(l),_numero(l)
        flag=l.entero(1)
        if flag==1:
            m=l.entero(2)
            if m!=14:
                raise FormatoCYPInvalido("Longitud de referencia no contrastada.")
            ref=bytes(l.leer(m))
            if not ref.startswith(b"TBLMED"):
                raise FormatoCYPInvalido("Referencia de tabla no válida.")
        elif flag==0:
            ref=None
        else:
            raise FormatoCYPInvalido("Indicador de tabla no contrastado.")
        cantidades.append(CantidadHistorica(j,q,aux,ref))
    cola=bytes(l.leer(len(l.datos)-l.pos))
    precio=cantidad=importe=None
    if cola==bytes(9) and n<4:
        pass
    elif (len(cola)==18 and n==4 and cola[8:]==b"\x01\x01"+bytes(6)+b"\x01\x00"):
        precio=_numero(_Lector(cola))
        cantidad=cantidades[3].cantidad
        with localcontext() as ctx:
            ctx.prec=60
            importe=(cantidad*precio).quantize(D(".01"),rounding=ROUND_HALF_UP)
    else:
        raise FormatoCYPInvalido("Campos de certificación no contrastados.")
    return MedicionCertificada(registro.clave,tuple(cantidades),precio,cantidad,importe,cola)


def auditar_certificacion(base):
    """Suma los importes certificados, sin inferir su capítulo ni número de fase."""
    registros={}
    for k,r in base.registros.items():
        if not k.startswith(b"MEDCER"):
            continue
        m=leer_medcer(r)
        for q in m.cantidades:
            if q.tabla is not None and q.tabla not in base.registros:
                raise FormatoCYPInvalido("Tabla de medición referenciada ausente.")
        registros[k]=m
    certificadas=[m for m in registros.values() if m.importe is not None]
    total=sum((m.importe for m in certificadas),D(0))
    return {"registros_medcer":len(registros),"partidas_certificadas":len(certificadas),
            "deducciones":sum(m.cantidad_certificada<0 for m in certificadas),
            "importe_certificado":total,"registros":MappingProxyType(registros),
            "importacion_autorizada":False}
