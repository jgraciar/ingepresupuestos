# SPDX-License-Identifier: GPL-3.0-or-later
"""Conceptos de obra IC v12/v13 y asociación explícita de mediciones."""
from dataclasses import dataclass
from types import MappingProxyType
from core.lector_cyp import _Lector, FormatoCYPInvalido
from core.certificacion_historica_cyp import _numero


@dataclass(frozen=True)
class RelacionObra:
    hijo: bytes
    medicion: bytes | None
    cantidad: object
    factor: object
    metadatos: bytes


@dataclass(frozen=True)
class ConceptoObra:
    clave: bytes
    version: int
    tipo: int
    unidad: bytes
    resumen: bytes
    descripcion: bytes
    precio: object
    relaciones: tuple
    identificadores: bytes
    metadatos: bytes
    secundario: bytes


def leer_concepto_obra(r):
    l=_Lector(r.principal)
    v=l.entero()
    if not r.clave.startswith(b"IC") or v not in (12,13):
        raise FormatoCYPInvalido("Variante de concepto de obra no contrastada.")
    def texto():
        return bytes(l.leer(l.entero(2)))
    n=l.entero()
    if n>100000:
        raise FormatoCYPInvalido("Identificadores de concepto fuera de alcance.")
    ids=bytes(l.leer(4*n))
    unidad=texto()
    flags=bytes(l.leer(3))
    tipo=flags[1]
    if tipo not in (0,2,3,7,16,32,48,64):
        raise FormatoCYPInvalido("Tipo de concepto no contrastado.")
    resumen,descripcion=texto(),texto()
    meta=bytes(l.leer(8))
    precio=_numero(l)
    cab=bytes(l.leer(13))
    original=texto()
    complemento=bytes(l.leer(4))
    n=l.entero()
    if n>100000 or n>(len(l.datos)-l.pos)//29 or (n and tipo not in (2,3,7)):
        raise FormatoCYPInvalido("Número de relaciones de obra incoherente.")
    relaciones=[]
    for _ in range(n):
        hijo=b"IC"+texto()
        if len(hijo)==2:
            raise FormatoCYPInvalido("Relación sin código.")
        fl=bytes(l.leer(2))
        flag=l.entero(1)
        if flag==1:
            ref=texto()
            if len(ref)!=14 or not ref.startswith(b"MEDCER" if v==12 else b"MEDIC_"):
                raise FormatoCYPInvalido("Referencia de medición incoherente.")
        elif flag==0:
            ref=None
        else:
            raise FormatoCYPInvalido("Indicador de medición no contrastado.")
        q,f=_numero(l),_numero(l)
        ancho=(8 if v==12 else 10) if tipo==2 else (20 if v==12 else 22)
        resto=bytes(l.leer(ancho))
        relaciones.append(RelacionObra(hijo,ref,q,f,fl+resto))
    cola=bytes(l.leer(15 if v==12 else 17))
    l.fin()
    return ConceptoObra(r.clave,v,tipo,unidad,resumen,descripcion,precio,tuple(relaciones),
                         ids,flags+meta+cab+original+complemento+cola,bytes(r.secundario))


def reconstruir_obra(base):
    conceptos={k:leer_concepto_obra(r) for k,r in base.registros.items() if k.startswith(b"IC")}
    raices=[k for k,c in conceptos.items() if c.tipo==7]
    if len(raices)!=1:
        raise FormatoCYPInvalido("Raíz de obra no inequívoca.")
    referencias={}
    for k,c in conceptos.items():
        for i,r in enumerate(c.relaciones):
            if r.hijo not in conceptos:
                raise FormatoCYPInvalido("Concepto hijo ausente.")
            if r.medicion is not None:
                if r.medicion in referencias or r.medicion not in base.registros:
                    raise FormatoCYPInvalido("Referencia de medición ausente o ambigua.")
                referencias[r.medicion]=(k,r.hijo,i)
    esperadas={k for k in base.registros if k.startswith((b"MEDCER",b"MEDIC_"))}
    if set(referencias)!=esperadas:
        raise FormatoCYPInvalido("Mediciones sin asociación inequívoca.")
    # No se interpreta el puesto presupuestario a partir de una coincidencia
    # de cantidades: algunas bases distinguen presupuesto y venta.
    return {"raiz":raices[0],"conceptos":MappingProxyType(conceptos),
            "referencias_medicion":MappingProxyType(referencias),
            "importacion_autorizada":False}
