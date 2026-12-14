# SPDX-License-Identifier: GPL-3.0-or-later
"""Lectura económica conservadora y conciliación de descompuestos CYP.

Conserva el importe almacenado y el recalculado por separado. No autoriza
importaciones ni presupone que un precio cero significa un recurso gratuito.
"""
from dataclasses import dataclass
from decimal import Decimal as D, localcontext, ROUND_HALF_UP, ROUND_DOWN
from math import isfinite
from struct import unpack
from types import MappingProxyType
from core.lector_cyp import _Lector, FormatoCYPInvalido


@dataclass(frozen=True)
class ComponenteCYP:
    clave: bytes
    coeficiente: D
    indicadores: bytes


@dataclass(frozen=True)
class ConceptoEconomicoCYP:
    clave: bytes
    unidad: bytes
    resumen: bytes
    descripcion: bytes
    tipo: int
    precio: D
    alias: bytes
    componentes: tuple[ComponenteCYP, ...]
    resto: memoryview


@dataclass(frozen=True)
class ConciliacionCYP:
    clave: bytes
    almacenado: D
    calculado: D | None
    diferencia: D | None
    estado: str
    faltantes: tuple[bytes, ...]


def _campo(l, maximo=65535):
    n = l.entero(2)
    if n > maximo:
        raise FormatoCYPInvalido("Longitud de campo económico fuera de rango.")
    return bytes(l.leer(n))


def _numero(l, maximo):
    valor = unpack("<d", l.leer(8))[0]
    if not isfinite(valor) or abs(valor) > maximo:
        raise FormatoCYPInvalido("Número económico no finito o fuera de rango.")
    return D(str(valor))


def leer_economia(registro):
    """Devuelve None para agrupaciones reconocidas, no para datos corruptos."""
    l = _Lector(registro.principal)
    if not registro.clave.startswith(b"IC") or l.entero() != 17:
        raise FormatoCYPInvalido("Cabecera económica no reconocida.")
    n = l.entero()
    if n > 4096:
        raise FormatoCYPInvalido("Demasiados identificadores.")
    l.leer(4*n)
    unidad = _campo(l, 64)
    indicadores = bytes(l.leer(7))
    if indicadores[0] != 0 or indicadores[5:] != b"\x01\x00":
        raise FormatoCYPInvalido("Indicadores de concepto no admitidos.")
    tipo = indicadores[1]
    if tipo in (3, 7) or (tipo == 0 and not unidad):
        return None
    if tipo not in (0, 2, 16, 32, 48):
        raise FormatoCYPInvalido("Tipo económico no reconocido.")
    resumen = _campo(l)
    descripcion = _campo(l)
    if bytes(l.leer(5)) != bytes(5):
        raise FormatoCYPInvalido("Variante de cabecera económica no admitida.")
    precio = _numero(l, 1e15)
    if precio < 0:
        raise FormatoCYPInvalido("Precio negativo no admitido en esta variante.")
    if bytes(l.leer(17)) != bytes(17):
        raise FormatoCYPInvalido("Campos económicos adicionales no interpretados.")
    l.leer(4)
    alias = _campo(l)
    l.leer(4)
    cantidad = l.entero()
    if cantidad > 10000 or cantidad > (len(l.datos)-l.pos)//43:
        raise FormatoCYPInvalido("Número de componentes no válido.")
    if (tipo == 2) != bool(cantidad):
        raise FormatoCYPInvalido("Tipo económico y descomposición incongruentes.")
    componentes = []
    for _ in range(cantidad):
        if l.entero(1) != 1:
            raise FormatoCYPInvalido("Marcador de componente no reconocido.")
        codigo = _campo(l, 255)
        if not codigo:
            raise FormatoCYPInvalido("Código de componente vacío.")
        flags = bytes(l.leer(4))
        coef = _numero(l, 1e10)
        if bytes(l.leer(27)) != bytes(27):
            raise FormatoCYPInvalido("Componente con extensiones no interpretadas.")
        componentes.append(ComponenteCYP(b"IC"+codigo, coef, flags))
    return ConceptoEconomicoCYP(registro.clave, unidad, resumen, descripcion,
        tipo, precio, alias, tuple(componentes), l.leer(len(l.datos)-l.pos))


def catalogar_economia(base):
    conceptos, pendientes, agrupaciones = {}, {}, []
    for clave, registro in base.registros.items():
        if not clave.startswith(b"IC"):
            continue
        try:
            concepto = leer_economia(registro)
            if concepto is None:
                agrupaciones.append(clave)
            else:
                conceptos[clave] = concepto
        except FormatoCYPInvalido as e:
            pendientes[clave] = str(e)
    return MappingProxyType(conceptos), MappingProxyType(pendientes), tuple(agrupaciones)


def conciliar_economia(conceptos, decimales=2):
    if type(decimales) is not int or not 0 <= decimales <= 6:
        raise FormatoCYPInvalido("Precisión monetaria no válida.")
    q = D(1).scaleb(-decimales)
    filas = []
    with localcontext() as ctx:
        ctx.prec = 60
        for clave, c in conceptos.items():
            if not c.componentes:
                continue
            faltantes = tuple(sorted({x.clave for x in c.componentes if x.clave not in conceptos}))
            if faltantes:
                filas.append(ConciliacionCYP(clave,c.precio,None,None,"referencias pendientes",faltantes))
                continue
            parciales = [conceptos[x.clave].precio*x.coeficiente for x in c.componentes]
            calculado = sum(parciales, D(0))
            diferencia = calculado-c.precio
            # Tolerancia explícita al error de representación binaria; no es
            # un redondeo contable ni una aceptación de precios discrepantes.
            if abs(diferencia) <= max(D("1e-8"), abs(c.precio)*D("1e-12")):
                estado = "conciliado"
            elif calculado.quantize(q, rounding=ROUND_HALF_UP) == c.precio:
                estado = "redondeo total compatible"
            elif sum((v.quantize(q, rounding=ROUND_HALF_UP) for v in parciales),D(0)) == c.precio:
                estado = "redondeo parcial compatible"
            elif calculado.quantize(q, rounding=ROUND_DOWN) == c.precio:
                estado = "truncamiento total compatible"
            elif sum((v.quantize(q, rounding=ROUND_DOWN) for v in parciales),D(0)) == c.precio:
                estado = "truncamiento parcial compatible"
            else:
                estado = "diferencia"
            filas.append(ConciliacionCYP(clave,c.precio,calculado,diferencia,estado,()))
    return tuple(filas)
