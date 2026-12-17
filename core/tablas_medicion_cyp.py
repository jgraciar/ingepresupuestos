# SPDX-License-Identifier: GPL-3.0-or-later
"""Lectura de tablas TBLMED v2 y TBLME v5, con orden y grupos originales."""
from dataclasses import dataclass
from decimal import Decimal as D, ROUND_HALF_UP, localcontext
import struct
import math
from core.lector_cyp import _Lector, FormatoCYPInvalido


@dataclass(frozen=True)
class LineaTabla:
    clase: int
    dimensiones: tuple = ()
    comentario: bytes = b""
    formula: bytes = b""
    etiquetas: bytes = b""
    metadatos: bytes = b""

    def parcial(self, decimales):
        if self.clase!=0 or all(v is None for v in self.dimensiones):
            return None
        # En las muestras se ha contrastado el producto de dimensiones.
        # Una fórmula se conserva, pero no se presume que sea equivalente.
        if self.formula:
            raise FormatoCYPInvalido("Fórmula de medición no interpretada.")
        return math.prod(v if v is not None else D(1) for v in self.dimensiones).quantize(
            D(1).scaleb(-decimales),rounding=ROUND_HALF_UP)


@dataclass(frozen=True)
class TablaMedicion:
    clave: bytes
    version: int
    grupos: int
    lineas: tuple

    def total(self, decimales):
        if type(decimales) is not int or not 0<=decimales<=6:
            raise FormatoCYPInvalido("Precisión de medición incoherente.")
        with localcontext() as ctx:
            ctx.prec=60
            return sum((q for r in self.lineas if (q:=r.parcial(decimales)) is not None),D(0))


def leer_tabla_medicion(r):
    l=_Lector(r.principal)
    cab=bytes(l.leer(4))
    if (cab==b"\xff\xff\x02\x00" and r.clave.startswith(b"TBLMED")):
        v=2
    elif (cab==b"\xff\xff\x05\x00" and r.clave.startswith(b"TBLME_")):
        v=5
    else:
        raise FormatoCYPInvalido("Variante de tabla no interpretada.")
    if len(r.secundario):
        raise FormatoCYPInvalido("Tabla con datos secundarios no interpretados.")
    grupos=l.entero()
    if not 1<=grupos<=100000 or l.entero(2)!=0:
        raise FormatoCYPInvalido("Cabecera de tabla no contrastada.")
    n=l.entero()
    if not 1<=n<=1000000 or n>len(l.datos)-l.pos:
        raise FormatoCYPInvalido("Cantidad de líneas incoherente.")
    def texto():
        return bytes(l.leer(l.entero(2)))
    lineas=[]
    cabeceras=cierres=0
    abierto=False
    for _ in range(n):
        clase=l.entero(1)
        if clase==1:
            if abierto or l.entero(2)!=0:
                raise FormatoCYPInvalido("Cabecera de grupo incoherente.")
            abierto=True
            cabeceras+=1
            modo=l.entero(1)
            if modo==1:
                etiquetas=texto()
                extra=bytes(l.leer(5)) if v==5 else b""
            elif modo==0:
                extra=bytes(l.leer(2))
                etiquetas=texto() if v==5 else b""
                if v==5:
                    extra+=bytes(l.leer(3))
            else:
                raise FormatoCYPInvalido("Modo de cabecera no interpretado.")
            lineas.append(LineaTabla(1,etiquetas=etiquetas,metadatos=bytes([modo])+extra))
        elif clase==2:
            if not abierto:
                raise FormatoCYPInvalido("Cierre de grupo sin cabecera.")
            abierto=False
            cierres+=1
            extra=bytes(l.leer(10 if v==5 else 5))
            lineas.append(LineaTabla(2,metadatos=extra))
        elif clase==0:
            m,mask=l.entero(1),l.entero(2)
            if mask>15 or mask.bit_count()!=m:
                raise FormatoCYPInvalido("Máscara dimensional incoherente.")
            dimensiones=[]
            for j in range(4):
                if mask & (1<<j):
                    x=struct.unpack("<d",l.leer(8))[0]
                    if not math.isfinite(x) or abs(x)>1e12:
                        raise FormatoCYPInvalido("Dimensión fuera de alcance.")
                    dimensiones.append(D(str(x)))
                else:
                    dimensiones.append(None)
            ids=bytes(l.leer(4*m))
            if ids!=b"\xff"*(4*m):
                raise FormatoCYPInvalido("Referencias dimensionales no interpretadas.")
            comentario=texto()
            formula=texto() if v==5 else b""
            extra=bytes(l.leer(3)) if v==5 else b""
            if v==5 and extra not in (b"\0\0\xff",b"\1\0\xff"):
                raise FormatoCYPInvalido("Metadatos de línea no contrastados.")
            lineas.append(LineaTabla(0,tuple(dimensiones),comentario,formula,metadatos=extra))
        else:
            raise FormatoCYPInvalido("Clase de línea no interpretada.")
    l.fin()
    if not (cabeceras==cierres==grupos or grupos==1 and
            ((cabeceras==1 and cierres==0) or (cabeceras==cierres==0))):
        raise FormatoCYPInvalido("Número de grupos no corroborado.")
    return TablaMedicion(r.clave,v,grupos,tuple(lineas))


def auditar_tablas_medicion(base, *, decimales):
    """Contrasta las tablas con cada puesto referenciado; nunca sustituye su total."""
    from core.certificacion_historica_cyp import leer_medcer
    from core.certificacion_medic_cyp import leer_medic_v3
    from core.certificacion_medic_v4_cyp import leer_medic_v4
    if type(decimales) is not int or not 0<=decimales<=6:
        raise FormatoCYPInvalido("Precisión de medición incoherente.")
    tablas={k:leer_tabla_medicion(r) for k,r in base.registros.items()
            if k.startswith((b"TBLMED",b"TBLME_"))}
    referencias=[]
    for k,r in base.registros.items():
        if k.startswith(b"MEDCER"):
            puestos=leer_medcer(r).cantidades
        elif k.startswith(b"MEDIC_"):
            cab=bytes(r.principal[:4])
            if cab==b"\xff\xff\x03\x00":
                puestos=leer_medic_v3(r).cantidades
            elif cab==b"\xff\xff\x04\x00":
                puestos=leer_medic_v4(r).puestos
            else:
                raise FormatoCYPInvalido("Medición de variante desconocida.")
        else:
            continue
        referencias.extend((k,p.tabla,p.cantidad) for p in puestos if p.tabla is not None)
    coincidencias=0
    diferencias=[]
    pendientes=[]
    for k,t,q in referencias:
        if t not in tablas:
            raise FormatoCYPInvalido("Tabla referenciada ausente.")
        try:
            total=tablas[t].total(decimales)
        except FormatoCYPInvalido as e:
            pendientes.append((k,t,str(e)))
            continue
        if total==q:
            coincidencias+=1
        else:
            diferencias.append((k,t,q,total))
    return {"tablas":len(tablas),"lineas":sum(r.clase==0 for t in tablas.values() for r in t.lineas),
            "referencias":len(referencias),"coincidencias":coincidencias,
            "diferencias":tuple(diferencias),"pendientes":tuple(pendientes),
            "tablas_sin_referencia":tuple(sorted(tablas.keys()-{t for _,t,_ in referencias})),
            "importacion_autorizada":False}
