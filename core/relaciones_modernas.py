# SPDX-License-Identifier: GPL-3.0-or-later
"""Relaciones indexadas de familias 10 y 12; sin asignación económica.

Los valores de etiqueta 5 no se convierten en rendimientos. Se conserva
el tramo no interpretado, además del intervalo íntegro del registro.
"""
from dataclasses import dataclass
from decimal import Decimal
import math
import struct
from core.indice_conceptos_moderno import leer_indice_conceptos


@dataclass(frozen=True)
class RelacionModerna:
    identificador: int
    indices_cabecera: tuple[int, ...]
    padre: bytes
    hijo: bytes
    valores_5: tuple[tuple[int, Decimal], ...]
    posicion: int
    fin_registro: int
    fin_interpretado: int
    referencia_completa: bool = True
    campos_adicionales: tuple[tuple[int, bytes], ...] = ()


def leer_relaciones_modernas(datos, *, revision=False):
    """El modo revisión conserva referencias ausentes e índices 2–4.

    No les asigna semántica económica ni permite importar el presupuesto.
    El modo estricto conserva su alcance y límites anteriores.
    """
    conceptos = leer_indice_conceptos(datos)
    familia = conceptos.familia
    codigos = {c.codigo for c in conceptos.conceptos}
    d = struct.unpack_from('<I', datos, 4)[0]
    tablas = []
    for _ in range(3):
        if d+23 > len(datos):
            raise ValueError('Directorio truncado.')
        tipo,k,s,e,n = struct.unpack_from('<HBQQI',datos,d)
        if k not in (2,3) or d+23+8*k > len(datos):
            raise ValueError('Índices no contrastados.')
        ix = struct.unpack_from('<'+'Q'*k,datos,d+23)
        d += 23+8*k
        tablas.append((tipo,k,s,e,n,ix))
    tipo,k,s,e,n,ix=tablas[-1]
    anchos=(26,26,44) if familia==10 else (8,8,8)
    h=16 if familia==10 else 20
    if not (tipo==(5 if familia==10 else 4) and k==3 and 0<n<=1_000_000
            and d<=s<=len(datos) and 0<ix[0]<ix[1]<ix[2]<e<=len(datos)-s
            and all(b-a==n*w for a,b,w in zip(ix,ix[1:]+(e,),anchos))):
        raise ValueError('Directorio de relaciones incoherente.')
    indices=[]
    for a,w in zip(ix,anchos):
        l=[struct.unpack_from('<Q',datos,s+a+j*w+w-8)[0] for j in range(n)]
        if len(set(l))!=n or any(o>=ix[0] for o in l):
            raise ValueError('Índice de relaciones incoherente.')
        indices.append(l)
    offsets=sorted(indices[0])
    if offsets[0]!=0 or any(set(l)!=set(offsets) for l in indices[1:]):
        raise ValueError('Índices recíprocos incoherentes.')
    resultados=[]
    por_offset={}
    ids=[set() for _ in range(3)]
    for i,o in enumerate(offsets):
        p=s+o
        limite=s+(offsets[i+1] if i+1<n else ix[0])
        if p+h>limite:
            raise ValueError('Cabecera de relación truncada.')
        longitud,*campos=struct.unpack_from('<'+'I'*(h//4),datos,p)
        fin=p+h+longitud
        if fin!=limite or campos[-3]!=i:
            raise ValueError('Longitud o identidad de relación incoherente.')
        for vistos,v in zip(ids,campos[-3:]):
            if v>=n or v in vistos:
                raise ValueError('Identificador de relación repetido.')
            vistos.add(v)
        q=p+h
        claves=[]
        for t in (1,2):
            pref=bytes((t,)) if familia==10 else bytes((t,1))
            if datos[q:q+len(pref)]!=pref:
                raise ValueError('Campo de código no contrastado.')
            q+=len(pref)
            z=datos.find(b'\0',q,min(fin,q+1025))
            if z<=q or any(x<32 or x==127 for x in datos[q:z]):
                raise ValueError('Código de relación inválido.')
            if not revision and datos[q:z] not in codigos:
                raise ValueError('Concepto de relación ausente.')
            claves.append(datos[q:z]);q=z+1
        valores={}; adicionales={}
        # Solo prefijo conocido. El resto queda opaco, incluso cuando
        # contiene campos que pueden explicar los porcentajes o fases.
        while q<fin:
            t=datos[q]
            ancho={3:4,5:9,8:2,18 if familia==10 else 12:2}.get(t)
            if revision and t in (4, 19 if familia==10 else 13):
                ancho=2 if t==4 else 8
            if ancho is None:
                break
            if q+1+ancho>fin:
                raise ValueError('Campo de relación truncado.')
            if t==5:
                k=datos[q+1]
                v=struct.unpack_from('<d',datos,q+2)[0]
                if k not in ((0,1,2,3,4) if revision else (0,1)) or k in valores or not math.isfinite(v) or abs(v)>10**15:
                    raise ValueError('Valor de relación incoherente.')
                valores[k]=Decimal(str(v))
            elif revision:
                if t in adicionales:
                    raise ValueError('Campo de relación repetido.')
                adicionales[t]=datos[q+1:q+1+ancho]
            q+=1+ancho
        r=RelacionModerna(i,tuple(campos),*claves,tuple(sorted(valores.items())),p,fin,q,
                         all(k in codigos for k in claves),tuple(adicionales.items()))
        resultados.append(r);por_offset[o]=r
    if familia==10:
        for idx,(a,w,l) in enumerate(zip(ix,anchos,indices)):
            for j,o in enumerate(l):
                r=por_offset[o];p=s+a+j*w
                claves=(r.padre.ljust(18,b' '),r.hijo.ljust(18,b' '))
                esperado=claves[idx] if idx<2 else b''.join(claves)
                if datos[p:p+w-8]!=esperado:
                    raise ValueError('Clave de índice incoherente.')
    return tuple(resultados)
