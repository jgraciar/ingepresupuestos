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


def leer_resumen_certificaciones_v5(registro):
    """Recupera acumulados de la cabecera de certificaciones, sin inferir fechas.

    La posición ordinal identifica el orden de los acumulados almacenados.
    Los campos fiscales y contractuales se preservan sin reinterpretarlos.
    """
    l=_Lector(registro.principal)
    if registro.clave!=b"DG_DATCERTIF" or len(registro.secundario):
        raise FormatoCYPInvalido("Resumen de certificaciones no contrastado.")
    cab=bytes(l.leer(8))
    if cab[:4]!=b"\xff\xff\x05\x00" or cab[4:6] not in (b"\x01\x00",b"\x0c\x00") or cab[6:]!=b"\x00\x01":
        raise FormatoCYPInvalido("Variante de resumen no contrastada.")
    l.leer(24)
    n=l.entero()
    if n>10000 or n>(len(l.datos)-l.pos-20)//46:
        raise FormatoCYPInvalido("Número de acumulados incoherente.")
    res=[]
    for j in range(n):
        bruto=bytes(l.leer(46))
        if bruto[0]!=3:
            raise FormatoCYPInvalido("Indicador de resumen no contrastado.")
        importe=_numero(_Lector(bruto[9:17]))
        if importe!=importe.quantize(D(".01"),rounding=ROUND_HALF_UP):
            raise FormatoCYPInvalido("Precisión del acumulado no contrastada.")
        res.append((j+1,importe,bruto))
    # Se conserva el resto como registro de presupuesto de referencia,
    # corroborando la longitud textual final en la variante observada.
    cola=bytes(l.leer(len(l.datos)-l.pos))
    if len(cola)<20 or int.from_bytes(cola[18:20],"little")!=len(cola)-20:
        raise FormatoCYPInvalido("Pie de resumen no contrastado.")
    return tuple(res)


def leer_resumen_certificaciones(registro):
    """Normaliza v4/v5: ordinal, acumulado e impuesto propio de cada registro.

    No atribuye al ordinal un número oficial de certificación ni convierte
    campos de fecha o liquidación que aún no se han contrastado.
    """
    cab=bytes(registro.principal[:4])
    if cab==b"\xff\xff\x05\x00":
        filas=leer_resumen_certificaciones_v5(registro)
    elif cab==b"\xff\xff\x04\x00":
        l=_Lector(registro.principal)
        if (registro.clave!=b"DG_DATCERTIF" or len(registro.secundario)
                or bytes(l.leer(8))!=b"\xff\xff\x04\x00\x01\x00\x00\x01"):
            raise FormatoCYPInvalido("Variante de resumen histórico no contrastada.")
        l.leer(20)
        n=l.entero()
        if n>10000 or n>(len(l.datos)-l.pos-20)//32:
            raise FormatoCYPInvalido("Número de acumulados históricos incoherente.")
        filas=[]
        for j in range(n):
            bruto=bytes(l.leer(32))
            if bruto[0]!=1:
                raise FormatoCYPInvalido("Indicador de resumen histórico no contrastado.")
            importe=_numero(_Lector(bruto[9:17]))
            if importe!=importe.quantize(D(".01"),rounding=ROUND_HALF_UP):
                raise FormatoCYPInvalido("Precisión del acumulado histórico no contrastada.")
            filas.append((j+1,importe,bruto))
        cola=bytes(l.leer(len(l.datos)-l.pos))
        if len(cola)<20 or int.from_bytes(cola[18:20],"little")!=len(cola)-20:
            raise FormatoCYPInvalido("Pie de resumen histórico no contrastado.")
    else:
        raise FormatoCYPInvalido("Versión de resumen de certificación no contrastada.")
    salida=[]
    for n,importe,bruto in filas:
        impuesto=_numero(_Lector(bruto[1:9]))
        if not 0<=impuesto<=100:
            raise FormatoCYPInvalido("Impuesto histórico fuera de alcance.")
        salida.append({"ordinal":n,"acumulado":importe,"impuesto_pct":impuesto,
                       "registro":bruto})
    return tuple(salida)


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
    acumulado=sum((m.importe_acumulado for m in certificadas),D(0))
    resumen=leer_resumen_certificaciones_v5(base.registros[b"DG_DATCERTIF"]) if b"DG_DATCERTIF" in base.registros else ()
    return {"registros_medicion":len(registros),"tablas_referenciadas":len(referencias),
            "partidas_certificadas":len(certificadas),
            "acumulado":acumulado,
            "historial_declarado":tuple((n,importe) for n,importe,_ in resumen),
            "diferencia_resumen":acumulado-resumen[-1][1] if resumen else None,
            "huecos_no_indexados":base.huecos_no_indexados,
            "registros":MappingProxyType(registros),"importacion_autorizada":False}


def auditar_medic(base):
    """Selecciona la variante por registro, incluso en copias mixtas v3/v4."""
    from core.certificacion_medic_v4_cyp import leer_medic_v4
    registros={}
    versiones={}
    referencias=set()
    importes=[]
    for k,r in base.registros.items():
        if not k.startswith(b"MEDIC_"):
            continue
        cab=bytes(r.principal[:4])
        if cab==b"\xff\xff\x03\x00":
            m=leer_medic_v3(r)
            puestos,importe=m.cantidades,m.importe_acumulado
            version=3
        elif cab==b"\xff\xff\x04\x00":
            m=leer_medic_v4(r)
            puestos,importe=m.puestos,m.importe
            version=4
        else:
            raise FormatoCYPInvalido("Variante MEDIC no contrastada.")
        for p in puestos:
            if p.tabla is not None:
                t=base.registros.get(p.tabla)
                if t is None or bytes(t.principal[:4])!=b"\xff\xff\x05\x00":
                    raise FormatoCYPInvalido("Tabla de medición ausente o no contrastada.")
                referencias.add(p.tabla)
        registros[k]=m
        versiones[version]=versiones.get(version,0)+1
        if importe is not None:
            importes.append(importe)
    if not registros:
        raise FormatoCYPInvalido("Copia sin registros MEDIC contrastados.")
    acumulado=sum(importes,D(0))
    resumen=leer_resumen_certificaciones_v5(base.registros[b"DG_DATCERTIF"]) if b"DG_DATCERTIF" in base.registros else ()
    return {"registros_medicion":len(registros),"versiones":versiones,
            "tablas_referenciadas":len(referencias),"partidas_certificadas":len(importes),
            "acumulado":acumulado,"historial_declarado":tuple((n,v) for n,v,_ in resumen),
            "diferencia_resumen":acumulado-resumen[-1][1] if resumen else None,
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
                    r=auditar_medic(base)
                    salida.append({"copia":n,"estado":"auditada","registros":len(base.registros),
                        **{k:v for k,v in r.items() if k!="registros"}})
                except FormatoCYPInvalido as e:
                    salida.append({"copia":n,"estado":"rechazada","motivo":str(e)})
            return tuple(salida)
    except (OSError,BadZipFile,RuntimeError) as e:
        raise FormatoCYPInvalido("Contenedor de copias no válido.") from e
