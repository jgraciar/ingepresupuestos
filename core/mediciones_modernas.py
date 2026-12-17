# SPDX-License-Identifier: GPL-3.0-or-later
"""Registros de mediciones de familias 10/12, con trazabilidad de campos.
No asigna fases ni importa obras; los sufijos no interpretados se conservan.
"""
from dataclasses import dataclass
from decimal import Decimal
import math
import struct
from core.indice_conceptos_moderno import leer_indice_conceptos


@dataclass(frozen=True)
class MedicionModerna:
    identificador: int
    indices_cabecera: tuple[int,...]
    padre: bytes
    hijo: bytes
    comentario: bytes | str | None
    dimensiones: tuple[Decimal | None,...]
    posicion: int
    fin_interpretado: int
    fin_registro: int
    referencia_completa: bool
    ordinal: int | None = None


def leer_mediciones_modernas(datos):
    ind=leer_indice_conceptos(datos)
    familia=ind.familia
    codigos={c.codigo for c in ind.conceptos}
    d=struct.unpack_from('<I',datos,4)[0]
    encontrado=None
    fin_directorio=struct.unpack_from('<Q',datos,d+3)[0]
    for _ in range(100):
        if d==fin_directorio:break
        if d+23>fin_directorio:raise ValueError('Directorio truncado.')
        t,k,s,e,n=struct.unpack_from('<HBQQI',datos,d)
        if not (1<=k<=8 and d+23+8*k<=fin_directorio<=s<=len(datos) and s+e<=len(datos)):raise ValueError('Entrada de directorio incoherente.')
        ix=struct.unpack_from('<'+'Q'*k,datos,d+23)
        if t==(6 if familia==10 else 5):
            if encontrado is not None:raise ValueError('Tabla de mediciones duplicada.')
            encontrado=(k,s,e,n,ix)
        d+=23+8*k
    if d!=fin_directorio:raise ValueError('Directorio no contrastado.')
    if encontrado is None:return ()
    k,s,e,n,ix=encontrado
    anchos=(44,) if familia==10 else (8,8)
    h=8 if familia==10 else 16
    if not (k==len(anchos) and 0<n<=1000000 and 0<ix[0]<e and all(b-a==n*w for a,b,w in zip(ix,ix[1:]+(e,),anchos))):
        raise ValueError('Directorio de mediciones incoherente.')
    indices=[]
    for a,w in zip(ix,anchos):
        l=[struct.unpack_from('<Q',datos,s+a+j*w+w-8)[0] for j in range(n)]
        if len(set(l))!=n or any(x>=ix[0] for x in l):raise ValueError('Índice de mediciones incoherente.')
        indices.append(l)
    offsets=sorted(indices[0]);conjunto=set(offsets)
    if offsets[0]!=0 or any(set(l)!=conjunto for l in indices[1:]):raise ValueError('Índices recíprocos incoherentes.')
    claves={};resultados=[];ids=[set() for _ in range(h//4-1)]
    for i,o in enumerate(offsets):
        p=s+o;fin=s+(offsets[i+1] if i+1<n else ix[0]);q=p+h
        if q>=fin:raise ValueError('Registro truncado.')
        l,*vs=struct.unpack_from('<'+'I'*(h//4),datos,p)
        if q+l!=fin or vs[-1 if familia==10 else 1]!=i or datos[fin-1]!=0:raise ValueError('Cabecera de medición incoherente.')
        for visto,v in zip(ids,vs):
            if v in visto:raise ValueError('Identificador de medición repetido.')
            visto.add(v)
        def tomar(n):
            nonlocal q
            if q+n>fin:raise ValueError('Campo de medición truncado.')
            b=datos[q:q+n];q+=n;return b
        def texto():
            nonlocal q
            tipo=tomar(1)[0] if familia==12 else 1
            if tipo==1:
                z=datos.find(b'\0',q,fin)
                if z<0:raise ValueError('Texto sin terminador.')
                b=datos[q:z];q=z+1;return b
            if tipo==0:
                z=q
                while z+2<=fin and datos[z:z+2]!=b'\0\0':z+=2
                if z+2>fin:raise ValueError('Texto Unicode truncado.')
                b=datos[q:z].decode('utf-16le');q=z+2;return b
            raise ValueError('Codificación de medición no contrastada.')
        ks=[]
        for tag in (1,2):
            if tomar(1)[0]!=tag:raise ValueError('Clave de medición incoherente.')
            key=texto()
            if not isinstance(key,bytes) or not key or any(x<32 or x==127 for x in key):raise ValueError('Código no contrastado.')
            ks.append(key)
        claves[o]=tuple(ks);v={};ultimo=2
        inicio_dim=15 if familia==10 else 16
        textos=(7,12) if familia==10 else (5,6,9,13)
        indicadores=(4,5) if familia==10 else (4,7)
        while q<fin:
            tag=datos[q]
            if tag==0:
                if q!=fin-1:raise ValueError('Terminador anticipado.')
                q+=1;break
            if tag>=20:break
            q+=1
            if tag<=ultimo:raise ValueError('Orden de campos de medición incoherente.')
            ultimo=tag
            if tag in textos:v[tag]=texto()
            elif tag in indicadores:v[tag]=tomar(1)[0]
            elif tag==3:v[tag]=int.from_bytes(tomar(4),"little")
            elif inicio_dim<=tag<inicio_dim+4:
                x=struct.unpack('<d',tomar(8))[0]
                if not math.isfinite(x) or abs(x)>10**15:raise ValueError('Dimensión no válida.')
                v[tag]=Decimal(str(x))
            else:
                q-=1;break
        resultados.append(MedicionModerna(i,tuple(vs),*ks,v.get(7 if familia==10 else 9),tuple(v.get(t) for t in range(inicio_dim,inicio_dim+4)),p,q,fin,all(x in codigos for x in ks),v.get(3)))
    if familia==10:
        for j,o in enumerate(indices[0]):
            if datos[s+ix[0]+44*j:s+ix[0]+44*j+36]!=b''.join(x.ljust(18,b' ') for x in claves[o]):raise ValueError('Clave de índice incoherente.')
    elif ids[2]!=set(range(n)):
        raise ValueError('Identificadores secundarios incoherentes.')
    return tuple(resultados)
