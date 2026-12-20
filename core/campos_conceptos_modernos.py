# SPDX-License-Identifier: GPL-3.0-or-later
"""Lectura parcial de campos de concepto, familias 10 y 12.

La codificación de ocho bits se conserva como bytes. Los textos UTF-16LE
se decodifican sin sustitución. Los campos posteriores al prefijo y los
anexos quedan opacos. No se autoriza convertir el catálogo u obra.
"""
from dataclasses import dataclass
from decimal import Decimal
import math
import struct
from core.indice_conceptos_moderno import leer_indice_conceptos


@dataclass(frozen=True)
class CamposConcepto:
    identificador: int
    codigo: bytes
    clase: int | None
    unidad: bytes | str | None
    resumen: bytes | str | None
    moneda: bytes | str | None
    precio_0: Decimal | None
    precio_1: Decimal | None
    fin_prefijo: int
    fin_registro: int
    fin_anexo: int
    # Índices adicionales leídos sin asignarles un significado económico.
    precios_adicionales: tuple[tuple[int, Decimal], ...] = ()
    campo_3: bytes | None = None
    campo_9: bytes | None = None


def _prefijo(datos, c, familia, *, incluir_opacos=False):
    p = c.posicion + (12 if familia == 10 else 16)
    fin = c.fin_registro
    limite_tag = 10 if familia == 10 else 9
    precio_tag = 10 if familia == 10 else 7
    textos = (1, 4, 5, 6, 7, 8) if familia == 10 else (1, 4, 5, 6, 8)
    v = {}
    ultimo = 0

    def tomar(n):
        nonlocal p
        if p+n > fin:
            raise ValueError('Campo de concepto truncado.')
        b = datos[p:p+n]
        p += n
        return b

    def cadena():
        nonlocal p
        subtipo = tomar(1)[0] if familia == 12 else 1
        if subtipo == 1:
            z = datos.find(b'\0', p, fin)
            if z < 0:
                raise ValueError('Texto sin terminador.')
            texto = datos[p:z]
            p = z+1
            return texto
        if subtipo == 0:
            z = p
            while z+2 <= fin and datos[z:z+2] != b'\0\0':
                z += 2
            if z+2 > fin:
                raise ValueError('Texto UTF-16 sin terminador.')
            texto = datos[p:z].decode('utf-16le', errors='strict')
            p = z+2
            return texto
        raise ValueError('Codificación de texto no contrastada.')

    while p < fin:
        t = datos[p]
        if t == 0 or t > limite_tag:
            break
        p += 1
        if t < ultimo:
            raise ValueError('Orden de campos de concepto incoherente.')
        ultimo = t
        clave = t
        if t == precio_tag:
            i = tomar(1)[0]
            if i not in ((0, 1, 3) if familia == 10 else (0, 1)):
                raise ValueError('Índice de precio no contrastado.')
            clave = (t,i)
            n = struct.unpack('<d', tomar(8))[0]
            if not math.isfinite(n) or abs(n) > 10**15:
                raise ValueError('Precio no válido.')
            valor = Decimal(str(n))
        elif t in textos:
            valor = cadena()
        elif t == 2:
            valor = tomar(1)[0]
        elif t == 3:
            valor = tomar(4)
        elif t == 9:
            valor = tomar(8)
        else:
            raise ValueError('Campo de prefijo no contrastado.')
        if clave in v:
            raise ValueError('Campo de concepto duplicado.')
        v[clave] = valor
    if v.get(1) != c.codigo:
        raise ValueError('Código e índice incoherentes.')
    u, s = (6,7) if familia == 10 else (5,6)
    return CamposConcepto(c.identificador,c.codigo,v.get(2),v.get(u),v.get(s),
                          v.get(8),v.get((precio_tag,0)),v.get((precio_tag,1)),
                          p,fin,c.fin_anexo,
                          tuple((i,v[(precio_tag,i)]) for i in (3,) if (precio_tag,i) in v),
                          v.get(3) if incluir_opacos else None,
                          v.get(9) if incluir_opacos else None)


def leer_campos_conceptos(datos, *, incluir_opacos=False):
    indice = leer_indice_conceptos(datos)
    return tuple(_prefijo(datos,c,indice.familia,incluir_opacos=incluir_opacos) for c in indice.conceptos)

