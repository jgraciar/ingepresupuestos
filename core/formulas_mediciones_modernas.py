# SPDX-License-Identifier: GPL-3.0-or-later
"""Sufijos de medición contrastados y auditoría de factores explícitos.
No ejecuta expresiones; solo admite factores decimales literales.
"""
from dataclasses import dataclass
from decimal import Decimal, ROUND_HALF_UP, localcontext
from math import prod
import re
import struct
from core.acumulados_mediciones_modernas import leer_acumulados_modernos, _leer_campos
from core.mediciones_modernas import leer_mediciones_modernas

D = Decimal
_NUM = re.compile(rb'[+-]?(?:[0-9]+(?:\.[0-9]+)?|\.[0-9]+)')


@dataclass(frozen=True)
class SufijoMedicion:
    registro: object
    campos: tuple[tuple[int, bytes], ...]
    expresion: bytes | None
    factor: Decimal | None
    fin_interpretado: int


def _leer_sufijo(datos, r, *, variante_12_11=False):
    p, fin = r.fin_interpretado, r.medicion.fin_registro
    if not 0 <= p <= fin <= len(datos):
        raise ValueError('Límites de sufijo incoherentes.')
    campos = {}; ultimo = 0; terminado = False
    anchos = {27:1,28:1,29:1,44:8,48:1,67:1} if variante_12_11 else {27:10,48:1,67:1}
    while p < fin:
        t = datos[p]; p += 1
        if t == 0:
            if p != fin: raise ValueError('Terminador anticipado.')
            terminado = True
            break
        if t <= ultimo: raise ValueError('Orden de sufijo incoherente.')
        ultimo = t
        if t in anchos:
            n = anchos[t]
            if p+n >= fin: raise ValueError('Campo de sufijo truncado.')
            campos[t] = datos[p:p+n]; p += n
        elif t in (49, 57, 69):
            if p >= fin or datos[p] != 1: raise ValueError('Codificación de sufijo no contrastada.')
            z = datos.find(b'\0', p+1, fin)
            if z < 0: raise ValueError('Texto de sufijo truncado.')
            campos[t] = datos[p+1:z]; p = z+1
        else:
            p -= 1; break
    if variante_12_11 and (not terminado or p != fin or not {44,49}<=campos.keys()):
        raise ValueError('Sufijo 12/11 no contrastado.')
    expresion = campos.get(57); factor = None
    if expresion is not None and campos.get(67) == b'\x01' and len(expresion) <= 64 and _NUM.fullmatch(expresion):
        v = D(expresion.decode('ascii'))
        if abs(v) <= D(10)**12: factor = v
    return SufijoMedicion(r, tuple(campos.items()), expresion, factor, p)


def leer_formulas_mediciones(datos):
    return tuple(_leer_sufijo(datos, r) for r in leer_acumulados_modernos(datos))


def auditar_formulas_mediciones_12_11(datos):
    """Lectura estructural exclusiva de la cabecera observada 12/11.

    Conserva el indicador ausente y los campos de sufijo sin atribuirles
    semántica. No modifica la admisión del importador ni las revisiones
    anteriores. Cualquier estructura distinta debe contrastarse aparte.
    """
    if len(datos)<4 or struct.unpack_from('<HH',datos)!=(12,11):
        raise ValueError('Se requiere una cabecera 12/11.')
    return tuple(_leer_sufijo(datos,_leer_campos(datos,m,12,auditoria_12_11=True),
                              variante_12_11=True)
                 for m in leer_mediciones_modernas(datos))


def reglas_parcial(s):
    """Reglas compatibles con el parcial nativo, no selección de precisión.

    La ausencia de parcial, una expresión no resuelta o un sufijo opaco
    no produce una cantidad inventada. Devuelve (precisión de dimensión,
    precisión del parcial); None como primera posición significa sin redondeo.
    """
    r = s.registro
    if r.parcial is None or s.fin_interpretado != r.medicion.fin_registro or (s.expresion is not None and s.factor is None):
        return ()
    dims = r.medicion.dimensiones
    if all(v is None for v in dims): return ()
    def rnd(v,n): return v.quantize(D(1).scaleb(-n),rounding=ROUND_HALF_UP)
    with localcontext() as ctx:
        ctx.prec = 100
        reglas=[]
        for nd in (None,2,3):
            q = prod(D(1) if v is None else v if nd is None else rnd(v,nd) for v in dims)
            if s.factor is not None: q *= s.factor
            for np in (2,3):
                if rnd(q,np) == r.parcial: reglas.append((nd,np))
        return tuple(reglas)
