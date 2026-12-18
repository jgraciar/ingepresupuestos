# SPDX-License-Identifier: GPL-3.0-or-later
"""Lectura acotada del prefijo de condiciones económicas DG_DATOSBDARQ v24.

No se atribuye una semántica uniforme a los tres primeros porcentajes ni se
infiere una retención según la longitud de nombres u otros campos variables.
"""
from dataclasses import dataclass
from decimal import Decimal as D
from core.certificacion_nativa_v6 import exigir, numero


@dataclass(frozen=True)
class EconomiaV24:
    desplazamiento: int
    porcentajes_costes: tuple[D,D,D]
    gastos_generales: D
    beneficio_industrial: D
    impuesto: D
    etiqueta_impuesto: bytes
    retencion: D | None
    registro: bytes


# Solo prefijos de tamaños/estructuras contrastados en los artefactos.
_PREFIJO_43=bytes.fromhex(
    '18 00 00 00 02 02 02 00 01 00 03 00 01 00 02 00 01 00 02 00 01 00 09 00 00 00'
    ' 03 00 01 00 02 00 01 00 02 00 01 00 02 00 01 00 02')
_PREFIJO_34=bytes.fromhex(
    '18 00 00 00 02 01 03 00 01 03 00 01 02 00 01 02 00 01 09 00 00 03 00 01 02 00'
    ' 01 02 00 01 02 00 01 02')


def leer_economia_v24(b:bytes):
    exigir(len(b) in (232,245,248,396,537,566,729),'Longitud v24 no contrastada.')
    if len(b)==232:
        exigir(b[:34]==_PREFIJO_34,'Prefijo compacto v24 no contrastado.')
        off=34
    else:
        p=bytearray(b[:43])
        exigir(p[6] in (2,3) and p[14] in (2,3),'Precisión v24 no contrastada.')
        p[6]=p[14]=2
        exigir(bytes(p)==_PREFIJO_43,'Prefijo extendido v24 no contrastado.')
        off=43
    vals=tuple(numero(b,off+8*i) for i in range(6))
    exigir(all(0<=x<=100 for x in vals),'Porcentaje v24 inválido.')
    n=int.from_bytes(b[off+48:off+50],'little')
    etiqueta=b[off+50:off+50+n]
    exigir(n in (0,3) and etiqueta in (b'',b'IVA',b'TVA') and
            b[off+50+n:off+52+n]==b'\x01\x03','Etiqueta de impuesto v24 no contrastada.')
    ret=None
    # Esta estructura tiene corroboración externa del 5 % en certificaciones.
    # Otras variantes contienen datos variables antes de la retención.
    if len(b)==248 and etiqueta==b'TVA':
        ret=numero(b,147)
        exigir(0<=ret<=100,'Retención v24 fuera de alcance.')
    return EconomiaV24(off,vals[:3],vals[3],vals[4],vals[5],etiqueta,ret,b)
