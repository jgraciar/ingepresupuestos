# SPDX-License-Identifier: GPL-3.0-or-later
"""Lectura indexada de textos RTF y resolución de identidad con contraste."""
from dataclasses import dataclass
import hashlib
import struct
from collections import defaultdict
from core.mediciones_pzh import validar_cabecera_pzh
from core.rtf_texto_moderno import extraer_texto_rtf
from core.textos_revision_9_2 import normalizar,Texto92


@dataclass(frozen=True)
class TextoPZH:
    identificador: int
    codigo_nativo: bytes
    rtf: bytes


def leer_textos_pzh(datos):
    validar_cabecera_pzh(datos)
    n,s,e,z=struct.unpack_from('<4I',datos,210)
    if not (0<n<=1000000 and 570<=s<e<=len(datos) and z==0 and e+n*17==len(datos)):
        raise ValueError('Directorio de textos no contrastado.')
    ix={}
    for i in range(n):
        pos=e+i*17
        k=datos[pos:pos+13].rstrip(b' ')
        ptr=struct.unpack_from('<I',datos,pos+13)[0]
        if not k or ptr in ix or not s<=ptr<e:raise ValueError('Índice de textos incoherente.')
        ix[ptr]=k
    salida=[];p=s
    for i in range(n):
        if p not in ix or p+17>e:raise ValueError('Registro de texto truncado.')
        l,ident,t,a,b=struct.unpack_from('<IIBII',datos,p)
        if not (17<l<=16*1024*1024 and p+l<=e and ident==i and t==2 and a==b==l-17):
            raise ValueError('Cabecera de texto no contrastada.')
        rtf=datos[p+17:p+l]
        if not rtf.startswith(b'{\\rtf'):raise ValueError('Texto no RTF.')
        salida.append(TextoPZH(i,ix[p],rtf));p+=l
    if p!=e:raise ValueError('Final de textos no corroborado.')
    return tuple(salida)


def contrastar_textos_pzh(datos,bc3,codigos):
    ref=defaultdict(list);vistos=set()
    for l in bc3.split(b'~'):
        f=l.strip().split(b'|')
        if f[0]!=b'T':continue
        if len(f)<3:raise ValueError('Texto de contraste truncado.')
        k=f[1].rstrip(b'#')
        if k in vistos:raise ValueError('Texto de contraste duplicado.')
        vistos.add(k)
        if k in codigos:ref[k[:13],normalizar(f[2].decode('cp1252'))].append(k)
    salida=[];traza=[];usados=set()
    for t in leer_textos_pzh(datos):
        texto=extraer_texto_rtf(t.rtf)
        ks=ref[t.codigo_nativo,normalizar(texto)]
        if len(ks)!=1 or ks[0] in usados:raise ValueError('Identidad de texto no conciliada.')
        k=ks[0];usados.add(k)
        h=hashlib.sha256(t.rtf).hexdigest()
        salida.append(Texto92(k,texto,h,'coincide'))
        traza.append({'identificador':t.identificador,'codigo_nativo':t.codigo_nativo.hex(),'codigo':k.hex(),'sha256_rtf':h})
    if usados!=vistos.intersection(codigos):raise ValueError('Textos de contraste sin correspondencia.')
    return tuple(salida),tuple(traza)
