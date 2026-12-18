# SPDX-License-Identifier: GPL-3.0-or-later
"""Lectura indexada de textos RTF y resolución de identidad con contraste."""
from dataclasses import dataclass
import hashlib
import struct
from collections import defaultdict
from core.mediciones_pzh import validar_cabecera_pzh
from core.lzhuf_v8 import descomprimir_lzhuf
from core.rtf_texto_moderno import extraer_texto_rtf
from core.textos_revision_9_2 import normalizar,Texto92


@dataclass(frozen=True)
class TextoPZH:
    identificador: int
    codigo_nativo: bytes
    rtf: bytes


@dataclass(frozen=True)
class RegistroTextoPZH:
    identificador: int
    codigo_nativo: bytes
    tipo: int
    contenido: bytes
    comprimido: bool


def leer_registros_textos_pzh(datos, *, ampliar=False):
    """Auditoría de textos con tipo y bytes exactos, sin importarlos.

    ampliar=True permite texto plano, compresión LZHUF y una tabla
    siguiente corroborada por su directorio. No resuelve colisiones
    de códigos ni atribuye a los textos una identidad económica.
    """
    validar_cabecera_pzh(datos)
    n,s,e,z=struct.unpack_from('<4I',datos,210)
    final=e+n*17
    siguiente=struct.unpack_from('<I',datos,302)[0]
    if not (0<n<=1000000 and 570<=s<e<=final<=len(datos) and z==0
            and (final==len(datos) or (ampliar and final==siguiente))):
        raise ValueError('Directorio de textos no contrastado.')
    ix={}
    for i in range(n):
        pos=e+i*17
        k=datos[pos:pos+13].rstrip(b' ')
        ptr=struct.unpack_from('<I',datos,pos+13)[0]
        if (not k or ptr in ix or not s<=ptr<e
                or any(x<32 or x==127 for x in k)):
            raise ValueError('Índice de textos incoherente.')
        ix[ptr]=k
    salida=[];p=s; total=0
    for i in range(n):
        if p not in ix or p+17>e:raise ValueError('Registro de texto truncado.')
        l,ident,t,a,b=struct.unpack_from('<IIBII',datos,p)
        if not (17<l<=16*1024*1024 and p+l<=e and ident==i
                and t in ((1,2) if ampliar else (2,)) and b==l-17 and a>0
                and (ampliar or a==b)):
            raise ValueError('Cabecera de texto no contrastada.')
        total+=a
        if total>256*1024*1024:
            raise ValueError('Textos recuperados superiores al límite.')
        texto=datos[p+17:p+l]
        comprimido=a!=b
        if comprimido:
            if len(texto)<5 or int.from_bytes(texto[:4],'little')!=a:
                raise ValueError('Longitud de texto comprimido incoherente.')
            texto=descomprimir_lzhuf(texto[4:],a)
        if t==2 and not texto.startswith(b'{\\rtf'):
            raise ValueError('Texto no RTF.')
        salida.append(RegistroTextoPZH(i,ix[p],t,texto,comprimido));p+=l
    if p!=e:raise ValueError('Final de textos no corroborado.')
    return tuple(salida)


def leer_textos_pzh(datos):
    # La ruta de contraste e importación histórica mantiene su alcance:
    # solo RTF sin comprimir e índice al final del archivo.
    return tuple(TextoPZH(r.identificador,r.codigo_nativo,r.contenido)
                 for r in leer_registros_textos_pzh(datos))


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
