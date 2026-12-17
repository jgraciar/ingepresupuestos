# SPDX-License-Identifier: GPL-3.0-or-later
"""Inventario estructural de fechas y relaciones de fase de familia 12.
No interpreta sufijos opacos ni convierte el calendario en certificaciones.
"""
from dataclasses import dataclass
from datetime import date
import struct
from core.indice_conceptos_moderno import leer_indice_conceptos

@dataclass(frozen=True)
class Fecha12:
    fecha: bytes
    numero: int | None
    clase: int
    sufijo: bytes

@dataclass(frozen=True)
class Fase12:
    padre: bytes
    hijo: bytes
    numero: int
    clase: int
    sufijo: bytes

@dataclass(frozen=True)
class Inventario12:
    fechas: tuple[Fecha12, ...]
    relaciones: tuple[Fase12, ...]
    importacion_autorizada: bool = False

    @property
    def relaciones_clase_2(self):
        return tuple(r for r in self.relaciones if r.clase == 2)


def _registros(datos, tabla, k_esperado, cabecera):
    k,s,e,n,ix=tabla
    if not (k==k_esperado and 0<n<=1000000 and 0<=s<s+e<=len(datos)
            and 0<ix[0]<e and all(b-a==n*8 for a,b in zip(ix,ix[1:]+(e,)))):
        raise ValueError('Índice de fases incoherente.')
    indices=[tuple(struct.unpack_from('<Q',datos,s+a+8*j)[0] for j in range(n)) for a in ix]
    offsets=sorted(set(indices[0]))
    if len(offsets)!=n or offsets[0]!=0 or offsets[-1]>=ix[0] or any(set(l)!=set(offsets) for l in indices):
        raise ValueError('Punteros de fases incoherentes.')
    ids=[set() for _ in range(cabecera//4-1)]
    for i,(a,b) in enumerate(zip(offsets,offsets[1:]+[ix[0]])):
        if b-a<=cabecera:raise ValueError('Registro truncado.')
        l,*vs=struct.unpack_from('<'+'I'*(cabecera//4),datos,s+a)
        if l+cabecera!=b-a or vs[1]!=i or datos[s+b-1]!=0 or any(v in vistos for vistos,v in zip(ids,vs)):
            raise ValueError('Registro de fase incoherente.')
        for vistos,v in zip(ids,vs):vistos.add(v)
        yield datos[s+a+cabecera:s+b]
    if any(v!=set(range(n)) for v in ids[1:]):raise ValueError('Identificadores de fase incoherentes.')


def _fecha(b):
    p=0; f=b''; numero=None
    if b[p]==1:
        if len(b)<10:raise ValueError('Fecha truncada.')
        f=b[1:9].rstrip(b' ');p=9
        if len(f) not in (4,6,8) or not f.isdigit():raise ValueError('Fecha inválida.')
        date(int(f[:4]),int(f[4:6] or b'1'),int(f[6:8] or b'1'))
    if p<len(b) and b[p]==2:
        if p+3>=len(b):raise ValueError('Número truncado.')
        numero=int.from_bytes(b[p+1:p+3],'little');p+=3
    if p+2>=len(b) or b[p]!=3:raise ValueError('Clase de fecha ausente.')
    return Fecha12(f,numero,b[p+1],b[p+2:])


def _fase(b):
    p=0; claves=[]
    for t in (1,2):
        if b[p:p+2]!=bytes((t,1)):raise ValueError('Clave de fase no contrastada.')
        z=b.find(b'\0',p+2)
        if z<=p+2:raise ValueError('Clave de fase ausente.')
        claves.append(b[p+2:z]);p=z+1
    if p+5>=len(b) or b[p]!=3 or b[p+3]!=4:raise ValueError('Número o clase de fase ausentes.')
    return Fase12(*claves,int.from_bytes(b[p+1:p+3],'little'),b[p+4],b[p+5:])


def inventariar_fases_f12(datos):
    ind=leer_indice_conceptos(datos)
    if (ind.familia,ind.revision) not in ((12,0),(12,9),(12,10),(12,11)):
        raise ValueError('Variante de fases no contrastada.')
    d=struct.unpack_from('<I',datos,4)[0];fin=struct.unpack_from('<Q',datos,d+3)[0];tablas={}
    while d<fin:
        if d+23>fin:raise ValueError('Directorio truncado.')
        t,k,s,e,n=struct.unpack_from('<HBQQI',datos,d)
        if not (1<=k<=8 and d+23+8*k<=fin<=s<=s+e<=len(datos)) or t in tablas:
            raise ValueError('Directorio incoherente.')
        ix=struct.unpack_from('<'+'Q'*k,datos,d+23);d+=23+8*k
        tablas[t]=(k,s,e,n,ix)
    fs=tuple(_fecha(b) for b in _registros(datos,tablas[2],3,20)) if 2 in tablas else ()
    rs=tuple(_fase(b) for b in _registros(datos,tablas[7],2,16)) if 7 in tablas else ()
    if len({(r.padre,r.hijo,r.numero,r.clase) for r in rs})!=len(rs):raise ValueError('Relaciones de fase repetidas.')
    return Inventario12(fs,rs)
