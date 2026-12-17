# SPDX-License-Identifier: GPL-3.0-or-later
"""Lectura de variables económicas nominales; no sustituye ausencias."""
from dataclasses import dataclass
from decimal import Decimal as D
import math
import re
import struct
from core.indice_conceptos_moderno import leer_indice_conceptos

_NAMES={b'PorGastosGenerales': 'gg',b'PorBenIndustrial':'bi',
        b'PorIVAEjecuci\xf3n':'iva_ejecucion',b'PorIVA':'iva_general'}

@dataclass(frozen=True)
class PieNativo:
    gg: D | None
    bi: D | None
    iva_ejecucion: D | None
    iva_general: D | None


def _tablas(b):
    p=struct.unpack_from('<I',b,4)[0];fin=struct.unpack_from('<Q',b,p+3)[0];ts={}
    while p<fin:
        if p+23>fin:raise ValueError('Directorio truncado.')
        t,k,s,e,n=struct.unpack_from('<HBQQI',b,p)
        if not (1<=k<=8 and p+23+8*k<=fin<=s<=s+e<=len(b)) or t in ts:raise ValueError('Directorio incoherente.')
        ix=struct.unpack_from('<'+'Q'*k,b,p+23);p+=23+8*k;ts[t]=(k,s,e,n,ix)
    return ts


def _registros(b,tabla,familia):
    k,s,e,n,ix=tabla; h=8 if familia==10 else 16; w=72 if familia==10 else 8
    if not (k==(1 if familia==10 else 2) and 0<n<=1000000 and 0<ix[0]<e and all(y-x==n*w for x,y in zip(ix,ix[1:]+(e,)))):raise ValueError('Índice de variables incoherente.')
    indices=[set(struct.unpack_from('<Q',b,s+x+j*w+w-8)[0] for j in range(n)) for x in ix]
    offsets=sorted(indices[0])
    if len(offsets)!=n or offsets[0]!=0 or offsets[-1]>=ix[0] or any(x!=indices[0] for x in indices):raise ValueError('Punteros incoherentes.')
    for i,(a,z) in enumerate(zip(offsets,offsets[1:]+[ix[0]])):
        if z-a<=h:raise ValueError('Registro truncado.')
        l=struct.unpack_from('<I',b,s+a)[0]
        if l+h!=z-a or struct.unpack_from('<I',b,s+a+(4 if familia==10 else 8))[0]!=i or b[s+z-1]!=0:raise ValueError('Registro incoherente.')
        yield b[s+a+h:s+z]


def _texto(r,p,pref):
    if not r.startswith(pref,p):raise ValueError('Campo de texto no reconocido.')
    p+=len(pref);z=r.find(b'\0',p)
    if z<0:raise ValueError('Texto truncado.')
    return r[p:z],z+1


def leer_pie_nativo(datos):
    i=leer_indice_conceptos(datos);fam=i.familia
    if (fam,i.revision) not in ((10,2),(12,0),(12,9),(12,10),(12,11)):raise ValueError('Variante no contrastada.')
    ts=_tablas(datos); encontrados={}
    def guardar(nombre,v):
        if nombre in encontrados:raise ValueError('Variable económica duplicada.')
        if v is not None and (not v.is_finite() or not 0<=v<=100):raise ValueError('Porcentaje fuera de rango.')
        encontrados[nombre]=v
    if fam==10:
        for r in _registros(datos,ts[31],fam):
            nombre,p=_texto(r,0,b'\x01')
            if nombre not in _NAMES:continue
            v=None
            if r[p]==2:
                s,p=_texto(r,p,b'\x02')
                if not re.fullmatch(rb'[0-9]+(?:[.,][0-9]+)?',s):raise ValueError('Porcentaje textual inválido.')
                v=D(s.decode('ascii').replace(',','.'))
            _,p=_texto(r,p,b'\x03')
            if r[p:]!=b'\x04\x05\x05\x08\x06\x01\x00':raise ValueError('Tipo de variable no contrastado.')
            guardar(_NAMES[nombre],v)
    else:
        defs={}
        for r in _registros(datos,ts[24],fam):
            clave,p=_texto(r,0,b'\x01\x01')
            if not r.startswith(b'\x02\x01',p):continue
            nombre,p=_texto(r,p,b'\x02\x01')
            if nombre not in _NAMES:continue
            _,p=_texto(r,p,b'\x03\x01')
            if r[p:]!=b'\x04\x05\x05\x01\x17\x0a\x00\x00' or clave in defs or nombre in defs.values():raise ValueError('Definición económica ambigua.')
            defs[clave]=nombre
        for r in _registros(datos,ts[30],fam):
            clave,p=_texto(r,0,b'\x01\x01')
            if clave not in defs:continue
            if r[p:p+5]!=b'\x02\x01\x05\x05\x08' or len(r)!=p+15 or r[p+5]!=0:raise ValueError('Valor económico no contrastado.')
            x=struct.unpack_from('<d',r,p+6)[0]
            if not math.isfinite(x):raise ValueError('Porcentaje inválido.')
            guardar(_NAMES[defs[clave]],D(str(x)))
    return PieNativo(*(encontrados.get(k) for k in ('gg','bi','iva_ejecucion','iva_general')))
