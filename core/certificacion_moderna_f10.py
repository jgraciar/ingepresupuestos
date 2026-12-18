# SPDX-License-Identifier: GPL-3.0-or-later
"""Calendario y relaciones por fase en familia 10, revisión 2.
Los indicadores no documentados conservan su valor. No crea certificaciones.
"""
from dataclasses import dataclass
from datetime import date
from decimal import Decimal
import math
import struct
from core.indice_conceptos_moderno import leer_indice_conceptos

@dataclass(frozen=True)
class FechaNativa:
    fecha: bytes
    numero: int | None
    clase: int
    descripcion: bytes | None
    campos: tuple

@dataclass(frozen=True)
class RelacionFase:
    padre: bytes
    hijo: bytes
    fase: int
    clase: int
    campos: tuple


def _tablas(datos, *, ampliar_f10=False):
    ind=leer_indice_conceptos(datos)
    if (ind.familia,ind.revision) not in (((10,0),(10,2)) if ampliar_f10 else ((10,2),)):
        raise ValueError('Variante de fases no contrastada.')
    d=struct.unpack_from('<I',datos,4)[0];fin=struct.unpack_from('<Q',datos,d+3)[0]
    tablas={}
    while d<fin:
        if d+23>fin:raise ValueError('Directorio truncado.')
        t,k,s,e,n=struct.unpack_from('<HBQQI',datos,d)
        if not (1<=k<=8 and d+23+8*k<=fin<=s<=len(datos) and s+e<=len(datos)) or t in tablas:
            raise ValueError('Directorio incoherente.')
        ix=struct.unpack_from('<'+'Q'*k,datos,d+23);d+=23+8*k
        tablas[t]=(k,s,e,n,ix)
    return tablas


def _registros(datos,tabla,anchos):
    k,s,e,n,ix=tabla
    if not (k==len(anchos) and 0<n<=1000000 and 0<=s<=s+e<=len(datos) and 0<ix[0]<e and all(b-a==n*w for a,b,w in zip(ix,ix[1:]+(e,),anchos))):
        raise ValueError('Índice de fases incoherente.')
    indices=[]
    for a,w in zip(ix,anchos):
        m={}
        for j in range(n):
            p=s+a+j*w;o=struct.unpack_from('<Q',datos,p+w-8)[0]
            if o in m or o>=ix[0]:raise ValueError('Puntero repetido o inválido.')
            m[o]=datos[p:p+w-8]
        indices.append(m)
    offsets=sorted(indices[0]);ids=[set() for _ in range(3)]
    if offsets[0]!=0 or any(set(x)!=set(offsets) for x in indices):raise ValueError('Índices recíprocos incoherentes.')
    for i,(a,b) in enumerate(zip(offsets,offsets[1:]+[ix[0]])):
        r=datos[s+a:s+b]
        if len(r)<17:raise ValueError('Registro truncado.')
        l,*vs=struct.unpack_from('<4I',r)
        if l+16!=len(r) or vs[0]!=i or r[-1]!=0:raise ValueError('Cabecera incoherente.')
        for vistos,v in zip(ids,vs):
            if v>=n or v in vistos:raise ValueError('Identificador incoherente.')
            vistos.add(v)
        yield r[16:],tuple(x[a] for x in indices)


def _campos(b,p,anchos,textos=(),indexados=(),numeros=()):
    v={};ultimo=0
    while p<len(b):
        t=b[p];p+=1
        if t==0:
            if p!=len(b):raise ValueError('Terminador anticipado.')
            return v
        if t<ultimo:raise ValueError('Orden de campos incoherente.')
        ultimo=t;k=0
        if t in textos:
            z=b.find(b'\0',p)
            if z<0:raise ValueError('Texto truncado.')
            x=b[p:z];p=z+1
        else:
            w=anchos.get(t)
            if w is None or p+w>=len(b):raise ValueError('Campo de fase no contrastado.')
            x=b[p:p+w];p+=w
            if t in indexados:k=x[0];x=x[1:]
            if t in numeros:
                n=struct.unpack('<d',x)[0]
                if not math.isfinite(n) or abs(n)>10**15:raise ValueError('Valor no válido.')
                x=Decimal(str(n))
        if (t,k) in v:raise ValueError('Campo duplicado.')
        v[t,k]=x
    raise ValueError('Falta terminador.')


def leer_fechas_f10(datos, *, ampliar_f10=False):
    tabla=_tablas(datos,ampliar_f10=ampliar_f10).get(3)
    if tabla is None:return ()
    resultado=[]
    for b,keys in _registros(datos,tabla,(16,10,9)):
        anchos={1:8,2:2,3:1,4:4,5:1,8:9,36:1,41:9}
        # Un campo indexado adicional se conserva como bytes sin atribuirle
        # significado de importe certificado o de calendario.
        if ampliar_f10:anchos[12]=9
        v=_campos(b,0,anchos,(6,),(8,12,41) if ampliar_f10 else (8,41),(8,41))
        f=v.get((1,0),b' '*8);c=v.get((3,0));num=v.get((2,0),b'\0\0')
        if c is None or keys!=(f,num,c):raise ValueError('Clave de fecha incoherente.')
        f=f.rstrip(b' ');n=int.from_bytes(num,'little') or None
        if f:
            if len(f) not in (4,6,8) or not f.isdigit():raise ValueError('Fecha no contrastada.')
            date(int(f[:4]),int(f[4:6] or b'1'),int(f[6:8] or b'1'))
        resultado.append(FechaNativa(f,n,c[0],v.get((6,0)),tuple(v.items())))
    return tuple(resultado)


def leer_relaciones_fase_f10(datos, *, ampliar_f10=False):
    tabla=_tablas(datos,ampliar_f10=ampliar_f10).get(8)
    if tabla is None:return ()
    resultado=[];vistos=set()
    for b,keys in _registros(datos,tabla,(47,44,11)):
        v=_campos(b,0,{3:2,4:1,5:2,6:9,7:9,8:9,14:8,17:8,26:8,41:8},(1,2),(6,7,8),(6,7,8,14,17,26,41))
        a,h,f,c=(v.get((t,0)) for t in (1,2,3,4))
        if not a or not h or f is None or c is None or len(a)>18 or len(h)>18:raise ValueError('Clave de relación ausente.')
        ab=a.ljust(18,b' ')+h.ljust(18,b' ')
        if keys!=(ab+f+c,ab,f+c):raise ValueError('Clave de relación incoherente.')
        k=(a,h,int.from_bytes(f,'little'),c[0])
        if k in vistos:raise ValueError('Relación de fase repetida.')
        vistos.add(k);resultado.append(RelacionFase(*k,tuple(v.items())))
    return tuple(resultado)
