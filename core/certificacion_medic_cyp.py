# SPDX-License-Identifier: GPL-3.0-or-later
"""Auditoría de certificaciones MEDIC_ v3 en bases históricas posteriores.

El último puesto de medición de los registros con precio certificado
corresponde al acumulado contrastado en cada copia de estado. Los puestos
intermedios se conservan sin atribuirles números de certificación. Los
importes históricos no se reconstruyen aplicando precios de otras copias.
"""
from dataclasses import dataclass
from decimal import Decimal as D, ROUND_HALF_UP, localcontext
from pathlib import PureWindowsPath
import re
from types import MappingProxyType
from zipfile import ZipFile, BadZipFile
from core.lector_cyp import _Lector, FormatoCYPInvalido, leer_base_directa, MAX_DESCOMPRIMIDO
from core.certificacion_historica_cyp import CantidadHistorica, _numero

_CLAVE = re.compile(rb"MEDIC_[0-9]{8}")
_TABLA = re.compile(rb"TBLME_[0-9]{8}")


@dataclass(frozen=True)
class MedicionV3:
    clave: bytes
    cantidades: tuple
    precio: D | None
    importe_acumulado: D | None
    indicadores: bytes


def leer_medic_v3(registro):
    l=_Lector(registro.principal)
    if not _CLAVE.fullmatch(registro.clave) or bytes(l.leer(4))!=b"\xff\xff\x03\x00":
        raise FormatoCYPInvalido("Variante MEDIC no contrastada.")
    if len(registro.secundario):
        raise FormatoCYPInvalido("Registro MEDIC secundario no interpretado.")
    n=l.entero()
    if not 1<=n<=5:
        raise FormatoCYPInvalido("Número de puestos MEDIC no contrastado.")
    cantidades=[]
    for i in range(n):
        if l.entero(1)!=0:
            raise FormatoCYPInvalido("Indicador de cantidad MEDIC no contrastado.")
        q,aux=_numero(l),_numero(l)
        flag=l.entero(1)
        if flag==1:
            ref=bytes(l.leer(l.entero(2)))
            if not _TABLA.fullmatch(ref):
                raise FormatoCYPInvalido("Referencia TBLME incoherente.")
        elif flag==0:
            ref=None
        else:
            raise FormatoCYPInvalido("Indicador de referencia MEDIC no contrastado.")
        cantidades.append(CantidadHistorica(i,q,aux,ref))
    cola=bytes(l.leer(len(l.datos)-l.pos))
    precio=importe=None
    if n in (1,2) and cola==bytes(10):
        pass
    elif (n==4 and len(cola)==19 and cola[8:10]==b"\x01\x01"
          and cola[10:14]==bytes(4) and cola[14:] in (
              b"\0\0\1\0\0",b"\1\0\1\0\0",b"\0\0\2\0\0")) or (
          n==5 and len(cola)==24 and cola[8:]==
          b"\x01\x02"+bytes(6)+b"\x01\0\0\x01\0\x01\0\0"):
        precio=_numero(_Lector(cola))
        with localcontext() as ctx:
            ctx.prec=60
            importe=(cantidades[-1].cantidad*precio).quantize(D(".01"),rounding=ROUND_HALF_UP)
    else:
        raise FormatoCYPInvalido("Campos de certificación MEDIC no contrastados.")
    return MedicionV3(registro.clave,tuple(cantidades),precio,importe,cola)


def auditar_medic_v3(base):
    registros={}
    referencias=set()
    for k,r in base.registros.items():
        if not k.startswith(b"MEDIC_"):
            continue
        m=leer_medic_v3(r)
        for q in m.cantidades:
            if q.tabla is None:
                continue
            t=base.registros.get(q.tabla)
            if (t is None or bytes(t.principal[:4])!=b"\xff\xff\x05\x00"
                    or q.tabla in referencias):
                raise FormatoCYPInvalido("Tabla TBLME ausente, repetida o no contrastada.")
            referencias.add(q.tabla)
        registros[k]=m
    certificadas=[m for m in registros.values() if m.importe_acumulado is not None]
    return {"registros_medicion":len(registros),"tablas_referenciadas":len(referencias),
            "partidas_certificadas":len(certificadas),
            "acumulado":sum((m.importe_acumulado for m in certificadas),D(0)),
            "huecos_no_indexados":base.huecos_no_indexados,
            "registros":MappingProxyType(registros),"importacion_autorizada":False}


def auditar_copias_dbz(fuente, descriptor):
    """Audita pares Dnn/Inn sin extraer archivos ni escoger una copia a ciegas."""
    try:
        with ZipFile(fuente) as z:
            infos=z.infolist()
            if len(infos)>256 or sum(i.file_size for i in infos)>MAX_DESCOMPRIMIDO:
                raise FormatoCYPInvalido("Copia superior al límite.")
            pares={}
            tallos=set()
            for i in infos:
                p=PureWindowsPath(i.filename)
                m=re.fullmatch(r"\.([di])([0-9]{2})",p.suffix.lower())
                if m is None:
                    continue
                tallos.add(p.stem.casefold())
                par=pares.setdefault(int(m[2]),{})
                if m[1] in par:
                    raise FormatoCYPInvalido("Componente de copia duplicado.")
                par[m[1]]=i
            if len(tallos)!=1 or not pares:
                raise FormatoCYPInvalido("Copias ambiguas o ausentes.")
            salida=[]
            for n,par in sorted(pares.items()):
                if set(par)!={"d","i"}:
                    raise FormatoCYPInvalido("Copia incompleta.")
                try:
                    base=leer_base_directa(descriptor,z.read(par["i"]),z.read(par["d"]),
                                           auditar_huecos=True)
                    r=auditar_medic_v3(base)
                    salida.append({"copia":n,"estado":"auditada","registros":len(base.registros),
                        **{k:v for k,v in r.items() if k!="registros"}})
                except FormatoCYPInvalido as e:
                    salida.append({"copia":n,"estado":"rechazada","motivo":str(e)})
            return tuple(salida)
    except (OSError,BadZipFile,RuntimeError) as e:
        raise FormatoCYPInvalido("Contenedor de copias no válido.") from e
