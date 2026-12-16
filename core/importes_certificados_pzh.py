# SPDX-License-Identifier: GPL-3.0-or-later
"""Contraste de importes certificados a partir de precios y mediciones PZH.

Los precios son los declarados en la tabla de conceptos. Los importes
a origen se redondean por relación capítulo-partida, no por línea de
medición. El importe del periodo se obtiene por diferencia de acumulados.
No se reconstruyen precios históricos ni se interpreta el pie contractual.
"""
from collections import defaultdict
from decimal import Decimal as D, ROUND_HALF_UP, localcontext
import struct
import math
from types import MappingProxyType
from core.lector_cyp import FormatoCYPInvalido
from core.mediciones_pzh import leer_certificaciones_pzh


def leer_precios_pzh(datos):
    if not isinstance(datos, bytes) or not 570 <= len(datos) <= 256*1024*1024:
        raise FormatoCYPInvalido("Longitud de catálogo no contrastada.")
    if datos[:4]!=bytes(4) or struct.unpack_from("<I",datos,16)[0] not in (2,9,22,23,32,37,45,51):
        raise FormatoCYPInvalido("Cabecera no contrastada.")
    n,inicio,fin,_=struct.unpack_from("<IIII",datos,34)
    siguiente=struct.unpack_from("<I",datos,126)[0]
    if not 570<=inicio<=fin<=siguiente<=len(datos) or siguiente!=fin+17*n or n>1000000:
        raise FormatoCYPInvalido("Directorio de conceptos incoherente.")
    precios={}
    referencias={}
    pos=inicio
    for i in range(n):
        if pos+8>fin:
            raise FormatoCYPInvalido("Registro de concepto truncado.")
        longitud,ident=struct.unpack_from("<II",datos,pos)
        limite=pos+8+longitud
        if not 13<=longitud<=65536 or limite>fin or ident!=i:
            raise FormatoCYPInvalido("Longitud o identidad de concepto incoherente.")
        r=datos[pos+8:limite]
        k=r[:13].rstrip(b" ")
        if not k or any(x<32 or x==127 for x in k) or k in precios:
            raise FormatoCYPInvalido("Código de concepto no contrastado.")
        j=13
        precio=None
        while j<len(r):
            t=r[j]
            j+=1
            if t==9:
                if j+8>len(r):
                    raise FormatoCYPInvalido("Precio truncado.")
                v=struct.unpack_from("<d",r,j)[0]
                if not math.isfinite(v) or abs(v)>1e15:
                    raise FormatoCYPInvalido("Precio no finito o fuera de alcance.")
                precio=D(str(v))
                break
            if t in (4,5,6,7):
                z=r.find(b"\x00",j)
                if z<0:
                    raise FormatoCYPInvalido("Campo textual truncado.")
                j=z+1
            elif t in (1,8):
                j+=2
            elif t in (2,14,15,16,17,18):
                j+=1
            elif t in (10,12,32,33,37,38,52,53,55,66):
                j+=8
            elif t==58:
                if j>=len(r):
                    raise FormatoCYPInvalido("Indicador final truncado.")
                break
            else:
                raise FormatoCYPInvalido("Campo anterior al precio no interpretado.")
            if j>len(r):
                raise FormatoCYPInvalido("Campo de concepto truncado.")
        precios[k]=precio
        referencias[pos]=k
        pos=limite
    if pos!=fin:
        raise FormatoCYPInvalido("Extensión de conceptos no corroborada.")
    vistos=set()
    for i in range(n):
        r=datos[fin+17*i:fin+17*(i+1)]
        ptr=struct.unpack_from("<I",r,13)[0]
        if ptr in vistos or referencias.get(ptr)!=r[:13].rstrip(b" "):
            raise FormatoCYPInvalido("Índice de precios incoherente.")
        vistos.add(ptr)
    return MappingProxyType(precios)


def resumir_certificaciones(lineas,precios,*,decimales_parcial=None):
    if decimales_parcial is not None and (type(decimales_parcial) is not int or not 0<=decimales_parcial<=8):
        raise FormatoCYPInvalido("Precisión de medición no contrastada.")
    por_fase=defaultdict(lambda:defaultdict(D))
    for m in lineas:
        por_fase[m.fase]
        q=m.parcial
        if q is None:
            continue
        precio=precios.get(m.hijo)
        if precio is None or not isinstance(precio,D) or not precio.is_finite():
            raise FormatoCYPInvalido("Medición certificada sin precio contrastado.")
        if decimales_parcial is not None:
            q=q.quantize(D(1).scaleb(-decimales_parcial),rounding=ROUND_HALF_UP)
        por_fase[m.fase][m.padre,m.hijo]+=q
    if not por_fase:
        return ()
    cantidades=defaultdict(D)
    resultado=[]
    anterior=D(0)
    with localcontext() as ctx:
        ctx.prec=60
        for fase in range(1,max(por_fase)+1):
            for k,q in por_fase.get(fase,{}).items():
                cantidades[k]+=q
            total=sum((q*precios[h]).quantize(D(".01"),rounding=ROUND_HALF_UP)
                      for (_,h),q in cantidades.items())
            total=D(total).quantize(D(".01"))
            resultado.append((fase,total,anterior,total-anterior))
            anterior=total
    return tuple(resultado)


def auditar_importes_certificados_pzh(datos,*,decimales_parcial=None):
    return resumir_certificaciones(leer_certificaciones_pzh(datos),leer_precios_pzh(datos),
                                   decimales_parcial=decimales_parcial)
