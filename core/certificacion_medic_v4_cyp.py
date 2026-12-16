# SPDX-License-Identifier: GPL-3.0-or-later
"""Lectura conservadora de MEDIC v4: acumulados y referencias originales."""
from dataclasses import dataclass
from decimal import Decimal as D, ROUND_HALF_UP, localcontext
import re
from core.lector_cyp import _Lector, FormatoCYPInvalido
from core.certificacion_historica_cyp import _numero
from core.certificacion_medic_cyp import leer_resumen_certificaciones_v5

@dataclass(frozen=True)
class PuestoV4:
    cantidad: D
    auxiliar: D
    tabla: bytes | None

@dataclass(frozen=True)
class MedicionV4:
    clave: bytes
    puestos: tuple
    precio: D | None
    importe: D | None
    indicadores: bytes

def leer_medic_v4(r):
    l=_Lector(r.principal)
    if not re.fullmatch(rb"MEDIC_[0-9]{8}",r.clave) or len(r.secundario) or bytes(l.leer(4))!=b"\xff\xff\x04\x00":
        raise FormatoCYPInvalido("Variante MEDIC v4 no contrastada.")
    n=l.entero()
    if not 1<=n<=1000:
        raise FormatoCYPInvalido("Número de puestos incoherente.")
    puestos=[]
    for i in range(n):
        if l.entero(1)!=1:
            raise FormatoCYPInvalido("Indicador de puesto no contrastado.")
        q,aux=_numero(l),_numero(l)
        flag=l.entero(1)
        ref=None
        if flag==1:
            if l.entero(2)!=14:
                raise FormatoCYPInvalido("Longitud de referencia incoherente.")
            ref=bytes(l.leer(14))
            if not re.fullmatch(rb"TBLME_[0-9]{8}",ref):
                raise FormatoCYPInvalido("Referencia de tabla incoherente.")
        elif flag!=0:
            raise FormatoCYPInvalido("Indicador de referencia no contrastado.")
        if l.entero(2)!=0:
            raise FormatoCYPInvalido("Extensión de puesto no contrastada.")
        puestos.append(PuestoV4(q,aux,ref))
    cola=bytes(l.leer(len(l.datos)-l.pos))
    precio=importe=None
    if n<=2 and cola==bytes(14):
        pass
    elif (4<=n<=258 and len(cola)==23+5*(n-4) and cola[8]==1
          and cola[9]==n-3 and cola[10:14]==bytes(4) and cola[-4:]==bytes(4)):
        precio=_numero(_Lector(cola))
        with localcontext() as ctx:
            ctx.prec=60
            importe=(puestos[-1].cantidad*precio).quantize(D(".01"),rounding=ROUND_HALF_UP)
    else:
        raise FormatoCYPInvalido("Cola MEDIC v4 no contrastada.")
    return MedicionV4(r.clave,tuple(puestos),precio,importe,cola)

def auditar_medic_v4(base):
    registros=[]
    referencias=set()
    for k,r in base.registros.items():
        if not k.startswith(b"MEDIC_"):
            continue
        m=leer_medic_v4(r)
        for p in m.puestos:
            if p.tabla is not None:
                t=base.registros.get(p.tabla)
                if t is None or bytes(t.principal[:4])!=b"\xff\xff\x05\x00":
                    raise FormatoCYPInvalido("Tabla de medición ausente o no contrastada.")
                referencias.add(p.tabla)
        registros.append(m)
    certificados=[m for m in registros if m.importe is not None]
    importe=sum((m.importe for m in certificados),D(0))
    resumen=leer_resumen_certificaciones_v5(base.registros[b"DG_DATCERTIF"])
    return {"registros_medicion":len(registros),"partidas_certificadas":len(certificados),
            "tablas_referenciadas":len(referencias),"acumulado":importe,
            "historial_declarado":tuple((n,v) for n,v,_ in resumen),
            "diferencia_resumen":importe-resumen[-1][1] if resumen else None,
            "huecos_no_indexados":base.huecos_no_indexados,
            "importacion_autorizada":False}
