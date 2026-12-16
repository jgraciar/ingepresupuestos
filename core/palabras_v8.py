# SPDX-License-Identifier: GPL-3.0-or-later
"""Lectura de palabras clave V8 mediante dos índices recíprocos."""
from collections import defaultdict
import struct
from types import MappingProxyType
from core.lector_cyp import FormatoCYPInvalido
from core.indice_parcial_v8 import _codigo
from core.lector_tablas_v8 import inspeccionar_tabla

_FIN=b"\xff"*4


def leer_palabras_v8(datos):
    info=inspeccionar_tabla(datos[:26],len(datos),"H")
    if info.bytes_pagina!=512 or info.campos_cabecera!=(2,29,47):
        raise FormatoCYPInvalido("Variante de palabras clave no contrastada.")
    paginas=defaultdict(list)
    indices={0:[],1:[]}
    for i in range(0,len(datos),512):
        p=datos[i:i+512]
        if p[:2]==b"\x00D":
            paginas[struct.unpack_from("<H",p,2)[0]].append(p)
        elif p[:2] in (b"\x00\x80",b"\x00\x81"):
            indices[p[1]-0x80].append(p)
    resultados=[]
    for modo in (0,1):
        ancho=13 if modo==0 else 16
        inicio=0 if modo==0 else 13
        enlace=29 if modo==0 else 37
        pares={}
        claves=set()
        for p in indices[modo]:
            n=struct.unpack_from("<H",p,6)[0]
            if n>(512-16)//(ancho+12):
                raise FormatoCYPInvalido("Índice de palabras incoherente.")
            for j in range(n):
                e=p[16+j*(ancho+12):16+(j+1)*(ancho+12)]
                clave=e[:ancho].rstrip(b" ")
                if not clave or clave in claves:
                    raise FormatoCYPInvalido("Clave de palabras duplicada o vacía.")
                claves.add(clave)
                ref,ultimo=e[ancho:ancho+4],e[ancho+4:ancho+8]
                previo=_FIN
                vistos=set()
                while ref!=_FIN:
                    if ref in vistos or len(vistos)>=100000:
                        raise FormatoCYPInvalido("Cadena de palabras cíclica.")
                    vistos.add(ref)
                    a,b=struct.unpack("<HH",ref)
                    pg,off=divmod((a<<16)+b+2,512)
                    if off<8 or (off-8)%47 or off+47>512 or len(paginas[pg])!=1:
                        raise FormatoCYPInvalido("Dirección de palabra incoherente.")
                    r=paginas[pg][0][off:off+47]
                    if r[inicio:inicio+ancho].rstrip(b" ")!=clave or r[enlace:enlace+4]!=previo:
                        raise FormatoCYPInvalido("Enlace de palabra incoherente.")
                    k=_codigo(r[:13])
                    palabra=r[13:29].rstrip(b" ")
                    indicador=struct.unpack_from("<H",r,45)[0]
                    if not palabra or indicador not in (0,1) or (k,palabra) in pares:
                        raise FormatoCYPInvalido("Asociación de palabra no contrastada.")
                    pares[k,palabra]=indicador
                    previo,ref=ref,r[enlace+4:enlace+8]
                if previo!=ultimo:
                    raise FormatoCYPInvalido("Última asociación de palabra incoherente.")
        resultados.append(pares)
    if resultados[0]!=resultados[1]:
        raise FormatoCYPInvalido("Los dos índices de palabras no coinciden.")
    return MappingProxyType(resultados[0])


def auxiliar_con_datos(datos,tamano):
    """Detección conservadora de índices no vacíos en tablas no interpretadas.

    No atribuye significado a registros auxiliares ni autoriza su pérdida.
    """
    for i in range(0,len(datos),tamano):
        p=datos[i:i+tamano]
        if len(p)>=8 and p[0]==0 and 0x80<=p[1]<=0x86:
            if struct.unpack_from("<H",p,6)[0]:
                return True
    return False
