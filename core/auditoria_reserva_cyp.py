# SPDX-License-Identifier: GPL-3.0-or-later
"""Auditoría de reserva de espacio libre al final del DAT de CYPE.

El índice original conserva una entrada que empieza exactamente en EOF y
declara capacidad adicional. No se lee esa capacidad del DAT. Solo se
permite el contraste estructural si el resto cubre completamente el DAT;
el lector estricto y el índice original no se modifican.
"""
from dataclasses import dataclass
import struct
from core.lector_cyp import (_Lector,_indexar,_contenedor,_descomprimir,
    MAX_DESCOMPRIMIDO,MAX_REGISTROS,FormatoCYPInvalido)


@dataclass(frozen=True)
class ReservaFinalCYP:
    offset: int
    capacidad: int
    registros_activos: int
    bloques_libres_reales: int
    bytes_libres_reales: int
    importacion_autorizada: bool=False


def auditar_indice_reserva_final(idx,dat,*,directo=False):
    l=_Lector(idx)
    if bytes(l.leer(6)) not in (b'\xff\xff\x04\x00\xff\xff',b'\xff\xff\x04\x00\x0e\x00'):
        raise FormatoCYPInvalido('Variante de índice de reserva no contrastada.')
    if l.entero()!=len(dat):
        raise FormatoCYPInvalido('Longitud DAT incoherente.')
    n=l.entero()
    if not 1<=n<=MAX_REGISTROS or n>(len(idx)-14)//15:
        raise FormatoCYPInvalido('Número de registros incoherente.')
    for _ in range(n):
        largo=l.entero(2)
        if not 1<=largo<=4096:raise FormatoCYPInvalido('Clave de índice incoherente.')
        l.leer(largo);l.entero();l.entero()
        if l.entero():l.entero()
    pos=l.pos;nf=l.entero()
    if not 1<=nf<=MAX_REGISTROS or nf>(len(idx)-l.pos-4)//8:
        raise FormatoCYPInvalido('Lista de espacio libre incoherente.')
    reserva=[]
    for _ in range(nf):
        p=l.pos;offset,tam=l.entero(),l.entero()
        if offset==len(dat) and tam>0:
            reserva.append((p,tam))
        elif not tam or offset>len(dat) or tam>len(dat)-offset:
            raise FormatoCYPInvalido('Bloque libre fuera de DAT no corroborado.')
    if len(reserva)!=1:
        raise FormatoCYPInvalido('Reserva final ausente o ambigua.')
    p,tam=reserva[0]
    # Copia de trabajo en memoria, eliminando solo la entrada de reserva.
    # El validador original comprueba todos los registros vivos, los demás
    # libres, metadatos, cobertura exacta y ausencia de solapamientos.
    auditado=(bytes(idx[:pos])+struct.pack('<I',nf-1)+
              bytes(idx[pos+4:p])+bytes(idx[p+8:]))
    r=_indexar(auditado,memoryview(dat),directo=directo,auditar_huecos=False)
    return ReservaFinalCYP(len(dat),tam,len(r[0]),r[1],r[2])


def auditar_cyp_reserva_final(fuente):
    v,partes=_contenedor(_descomprimir(fuente,MAX_DESCOMPRIMIDO))
    return auditar_indice_reserva_final(partes['.idx'],partes['.dat'])
