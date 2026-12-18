# SPDX-License-Identifier: GPL-3.0-or-later
"""Auditoría de reserva libre exterior en un índice directo v4.

El índice original no se modifica. La vista estricta temporal permite leer
solo los registros que existen físicamente en DAT mediante el lector base.
La reserva exterior se devuelve por separado; no habilita importación.
"""
from dataclasses import dataclass
import struct
from core.certificacion_nativa_v6 import exigir

_MAX = 128*1024*1024

@dataclass(frozen=True)
class VistaIndiceV4:
    indice_temporal: bytes
    reservas_externas: tuple[tuple[int,int], ...]
    registros: int
    importacion_autorizada: bool = False


def auditar_reserva_indice_v4(idx: bytes, dat: bytes):
    exigir(isinstance(idx,bytes) and isinstance(dat,bytes) and
            14 <= len(idx) <= _MAX and len(dat) <= _MAX
            and idx[:6] in (b'\xff\xff\x04\0\x0e\0',b'\xff\xff\x04\0\xff\xff'), 'Índice directo v4 no contrastado.')
    longitud,n = struct.unpack_from('<II',idx,6)
    exigir(longitud==len(dat) and 0<n<=1000000 and n<=(len(idx)-14)//15,
            'Longitud o número de registros incoherente.')
    p = 14; intervalos = []; claves=set()
    def leer(t):
        nonlocal p
        exigir(0<=t<=len(idx)-p,'Índice truncado.')
        b=idx[p:p+t];p+=t
        return b
    def u(t=4):return int.from_bytes(leer(t),'little')
    def bloque(o,s):
        exigir(o<=longitud and s<=longitud-o,'Registro fuera de DAT.')
        if s:intervalos.append((o,o+s))
    for _ in range(n):
        l=u(2)
        exigir(1<=l<=4096,'Longitud de clave inválida.')
        k=leer(l)
        exigir(k not in claves,'Clave de índice duplicada.')
        claves.add(k)
        o,s,s2=u(),u(),u();bloque(o,s)
        if s2:bloque(u(),s2)
    ini_libres=p; libres=u()
    exigir(libres<=1000000 and libres<=(len(idx)-p-4)//8,'Número de huecos inválido.')
    internos=[]; externos=[]
    for _ in range(libres):
        o,s=u(),u()
        exigir(s>0,'Hueco vacío.')
        if o==longitud:
            exigir(not externos and s<=_MAX,'Reserva exterior no contrastada.')
            externos.append((o,s))
        else:
            bloque(o,s);internos.append((o,s))
    exigir(4<=len(idx)-p<=4*1024*1024,'Metadatos de índice no contrastados.')
    final=0
    for o,f in sorted(intervalos):
        exigir(o>=final,'Solapamiento en el índice.')
        final=f
    if not externos:
        return VistaIndiceV4(idx,(),n)
    vista=idx[:ini_libres]+struct.pack('<I',len(internos))+b''.join(
        struct.pack('<II',o,s) for o,s in internos)+idx[p:]
    return VistaIndiceV4(vista,tuple(externos),n)
