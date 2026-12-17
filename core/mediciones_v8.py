# SPDX-License-Identifier: GPL-3.0-or-later
"""Recuperación de tablas M y U de obras V8.

Se contrastan ambos índices y todos los enlaces. Los códigos de clase y
fase se conservan literalmente; no se identifica una fase de certificación
por el nombre del archivo. Los totales U se mantienen separados de los
productos de dimensiones M.
"""
from collections import defaultdict
from dataclasses import dataclass
from decimal import Decimal, ROUND_HALF_UP, localcontext
import math
import struct
from types import MappingProxyType
from core.lector_cyp import FormatoCYPInvalido
from core.paginas_activas_v8 import seleccionar_paginas_activas

_FIN=b"\xff"*4


@dataclass(frozen=True)
class RegistroMU:
    padre: bytes
    hijo: bytes
    clase: int | None
    fase: int
    referencia: bytes
    indicador: int
    campos: object
    bruto: bytes


def _error(m):
    raise FormatoCYPInvalido(m)


def _u16(b,o):
    return struct.unpack_from("<H",b,o)[0]


def _campos(b,tabla):
    pos=0
    campos={}
    while pos<len(b):
        tag=b[pos]
        pos+=1
        if tag in campos:
            _error("Campo M/U repetido.")
        if tabla=="M" and tag in (1,2):
            ancho=1
        elif tabla=="U" and tag==1:
            ancho=2
        elif tabla=="M" and tag in (3,4):
            fin=b.find(b"\0",pos)
            if fin<0:
                _error("Texto M truncado.")
            campos[tag]=b[pos:fin]
            pos=fin+1
            continue
        elif (tabla=="M" and 12<=tag<=16) or (tabla=="U" and tag in (2,3,7,8)):
            ancho=8
        else:
            _error("Campo M/U no contrastado.")
        if pos+ancho>len(b):
            _error("Campo M/U truncado.")
        if ancho==8:
            n=struct.unpack_from("<d",b,pos)[0]
            if not math.isfinite(n) or abs(n)>1e15:
                _error("Cantidad M/U no válida.")
            campos[tag]=Decimal(str(n))
        else:
            campos[tag]=int.from_bytes(b[pos:pos+ancho],"little")
        pos+=ancho
    return MappingProxyType(campos)


def leer_tabla_mu(datos,tabla):
    if tabla not in ("M","U"):
        _error("Tabla M/U desconocida.")
    activo=seleccionar_paginas_activas(datos,tabla)
    ancho=52 if tabla=="M" else 43
    paginas={}
    for pos in range(512,len(activo.datos),512):
        p=activo.datos[pos:pos+512]
        k=_u16(p,2)
        if k in paginas:
            _error("Página activa duplicada.")
        paginas[k]=p

    def registro(ref):
        a,b=struct.unpack("<HH",ref)
        pg,off=divmod((a<<16)+b+2,512)
        p=paginas.get(pg,b"")
        if p[:2]!=b"\0D" or off<8 or (off-8)%ancho or off+ancho>512:
            _error("Dirección de registro M/U incoherente.")
        return p[off:off+ancho]

    def variable(ref):
        fragmentos=[]
        vistos=set()
        while ref!=_FIN:
            if ref in vistos or len(vistos)>=256 or ref[0]!=0:
                _error("Cadena M/U no válida.")
            vistos.add(ref)
            p=paginas.get(_u16(ref,1),b"")
            if p[:2]!=b"\0V":
                _error("Página variable M/U ausente.")
            slot=ref[3]
            n=_u16(p,10)
            if not 0<=slot<n<=240:
                _error("Posición variable M/U no válida.")
            a=_u16(p,510-2*slot)
            # Las obras editadas contienen slots liberados (FFFF).
            b=next((_u16(p,510-2*j) for j in range(slot+1,n+1)
                    if _u16(p,510-2*j)!=65535),65535)
            if not 12<=a<b<=512-2*(n+1) or b-a<4:
                _error("Límites de fragmento M/U incoherentes.")
            ref=p[a:a+4]
            fragmentos.append(p[a+4:b])
        return b"".join(fragmentos)

    indices=[]
    for tipo in (0x80,0x81):
        longitud=(29+(tipo==0x81) if tabla=="M" else 29-(tipo==0x81))
        directa=tabla=="U" and tipo==0x80
        paso=longitud+(8 if directa else 12)
        orden=[]
        vistos=set()
        claves=set()
        for p in paginas.values():
            if p[:2]!=bytes((0,tipo)):
                continue
            n=_u16(p,6)
            if n>(512-16)//paso:
                _error("Número de entradas M/U incoherente.")
            for j in range(n):
                e=p[16+j*paso:16+(j+1)*paso]
                clave=e[:longitud]
                if clave in claves:
                    _error("Clave de índice M/U repetida.")
                claves.add(clave)
                ref=e[longitud:longitud+4]
                ultimo=ref if directa else e[longitud+4:longitud+8]
                previo=_FIN
                while ref!=_FIN:
                    if ref in vistos:
                        _error("Referencia M/U repetida o cíclica.")
                    vistos.add(ref)
                    r=registro(ref)
                    if r[:longitud]!=clave:
                        _error("Clave M/U no corroborada.")
                    orden.append(ref)
                    if directa:
                        break
                    off=(34 if tipo==0x80 else 42) if tabla=="M" else 33
                    if r[off:off+4]!=previo:
                        _error("Enlace anterior M/U incoherente.")
                    previo,ref=ref,r[off+4:off+8]
                if not directa and previo!=ultimo:
                    _error("Extremo de cadena M/U incoherente.")
        indices.append(orden)
    if set(indices[0])!=set(indices[1]):
        _error("Los índices M/U no cubren los mismos registros.")
    # El segundo índice M conserva el orden por clase, pareja y fase.
    salida=[]
    for ref in indices[1]:
        r=registro(ref)
        inicio=1 if tabla=="M" else 0
        padre=r[inicio:inicio+13].rstrip(b" ")
        hijo=r[inicio+13:inicio+28].rstrip(b" ")
        if not padre or not hijo or any(x<32 or x==127 for x in padre+hijo):
            _error("Código de medición M/U no válido.")
        fase=r[inicio+28]
        bruto=variable(r[inicio+29:inicio+33])
        campos=_campos(bruto,tabla)
        salida.append(RegistroMU(padre,hijo,r[0] if tabla=="M" else None,
                                 fase,ref,_u16(r,ancho-2),campos,bruto))
    return tuple(salida)


def auditar_parciales_mu(mediciones, cantidades, *, decimales=2):
    """Contrasta la regla de parciales observada en la clase 2 de la obra.

    El primer factor ausente equivale a unidades no consignadas (cero);
    las demás dimensiones ausentes se omiten del producto. No se corrigen
    las cantidades declaradas ni se deducen fases de certificación.
    """
    if type(decimales) is not int or not 0 <= decimales <= 6:
        _error("Precisión de medición no válida.")
    q=Decimal(1).scaleb(-decimales)
    totales=defaultdict(Decimal)
    declarados={}
    with localcontext() as ctx:
        ctx.prec=60
        for m in mediciones:
            if m.clase!=2 or not any(t in m.campos for t in (12,13,14,15)):
                continue
            k=(m.padre,m.hijo,m.fase)
            parcial=m.campos.get(12,Decimal(0))
            for t in (13,14,15):
                parcial*=m.campos.get(t,Decimal(1))
            totales[k]+=parcial.quantize(q,rounding=ROUND_HALF_UP)
        for u in cantidades:
            k=(u.padre,u.hijo,u.fase)
            if k in declarados:
                _error("Cantidad U duplicada.")
            declarados[k]=u.campos.get(3,Decimal(0)).quantize(q,rounding=ROUND_HALF_UP)
    diferencias=tuple((k,totales[k],declarados[k]) for k in sorted(totales.keys()&declarados.keys())
                      if totales[k]!=declarados[k])
    comparables=len(totales.keys()&declarados.keys())
    return {"comparables":comparables,"coincidentes":comparables-len(diferencias),
            "diferencias":diferencias,
            "sin_cantidad":tuple(sorted(totales.keys()-declarados.keys())),
            "sin_medicion":tuple(sorted(declarados.keys()-totales.keys())),
            "importacion_autorizada":False}
