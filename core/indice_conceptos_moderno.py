# SPDX-License-Identifier: GPL-3.0-or-later
"""Índice de conceptos de contenedores nativos, familias de cabecera 10 y 12.

Los desplazamientos son relativos al comienzo de la tabla. Los anexos
entre registros se conservan como rangos opacos; no se interpretan ni se
confunde su longitud con la del siguiente registro. No es un importador.
"""
from dataclasses import dataclass
import struct


@dataclass(frozen=True)
class ConceptoIndexado:
    identificador: int
    codigo: bytes
    posicion: int
    fin_registro: int
    fin_anexo: int
    referencia: int


@dataclass(frozen=True)
class IndiceConceptos:
    familia: int
    revision: int
    conceptos: tuple[ConceptoIndexado, ...]
    importacion_autorizada: bool = False


def leer_indice_conceptos(datos):
    if not isinstance(datos, bytes) or not 61 <= len(datos) <= 512*1024*1024:
        raise ValueError("Tamaño de contenedor no contrastado.")
    familia,revision,directorio = struct.unpack_from("<HHI",datos)
    if familia not in (10,12) or not 22 <= directorio <= len(datos)-39:
        raise ValueError("Cabecera de contenedor no contrastada.")
    tabla,indices,inicio,fin,n,a,b = struct.unpack_from("<HBQQIQQ",datos,directorio)
    ancho_a,ancho_b,cab,pref = (26,9,12,b"\x01") if familia==10 else (8,8,16,b"\x01\x01")
    if not (tabla==1 and indices==2 and 0<n<=1_000_000
            and directorio+39<=inicio<=len(datos)
            and 0<a<b<fin<=len(datos)-inicio
            and b-a==n*ancho_a and fin-b==n*ancho_b):
        raise ValueError("Directorio de conceptos incoherente.")
    claves = {}
    for i in range(n):
        p=inicio+a+i*ancho_a
        o=struct.unpack_from("<Q",datos,p+ancho_a-8)[0]
        if o>=a or o in claves:
            raise ValueError("Primer índice incoherente.")
        claves[o]=datos[p:p+ancho_a-8].rstrip(b" ")
    otros=set()
    for i in range(n):
        p=inicio+b+i*ancho_b
        o=struct.unpack_from("<Q",datos,p+ancho_b-8)[0]
        if o not in claves or o in otros:
            raise ValueError("Segundo índice incoherente.")
        otros.add(o)
    orden=sorted(claves)
    if orden[0]!=0:
        raise ValueError("Inicio de registros incoherente.")
    resultado=[]
    codigos=set()
    for i,o in enumerate(orden):
        p=inicio+o
        limite=inicio+(orden[i+1] if i+1<n else a)
        if p+cab+len(pref)+2>limite:
            raise ValueError("Cabecera de concepto truncada.")
        longitud=struct.unpack_from("<I",datos,p)[0]
        ident,ref=struct.unpack_from("<II",datos,p+cab-8)
        q=p+cab+longitud
        if not (ident==i and ref<n and p+cab+len(pref)+2<=q<=limite
                and datos[p+cab:p+cab+len(pref)]==pref):
            raise ValueError("Registro de concepto incoherente.")
        k=p+cab+len(pref)
        z=datos.find(b"\x00",k,min(q,k+1025))
        codigo=datos[k:z] if z>k else b""
        if (not codigo or any(x<32 or x==127 for x in codigo) or codigo in codigos
                or (familia==10 and claves[o]!=codigo)):
            raise ValueError("Código de concepto incoherente.")
        codigos.add(codigo)
        resultado.append(ConceptoIndexado(ident,codigo,p,q,limite,ref))
    return IndiceConceptos(familia,revision,tuple(resultado))
