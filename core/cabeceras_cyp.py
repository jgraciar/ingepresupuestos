# SPDX-License-Identifier: GPL-3.0-or-later
"""Lectura conservadora de cabeceras de conceptos.

No convierte los registros a partidas económicas. Las clases, importes,
rendimientos y campos restantes se conservan sin atribuirles significado.
"""
from dataclasses import dataclass
from types import MappingProxyType
from core.lector_cyp import _Lector, FormatoCYPInvalido


@dataclass(frozen=True)
class CabeceraConcepto:
    codigo: bytes
    unidad: str
    resumen: str
    identificadores: tuple[int, ...]
    indicadores: bytes
    variante: int
    resto: memoryview


def _texto(l, longitud, *, permitir_vacio=False):
    if not longitud and not permitir_vacio:
        raise FormatoCYPInvalido("Texto de concepto vacío.")
    try:
        s = bytes(l.leer(longitud)).decode("cp1252")
    except UnicodeError as e:
        raise FormatoCYPInvalido("Codificación de concepto no admitida.") from e
    if any(ord(c) < 32 and c not in "\r\n\t" for c in s):
        raise FormatoCYPInvalido("Caracteres de control en concepto.")
    return s


def leer_cabecera(registro):
    l = _Lector(registro.principal)
    if not registro.clave.startswith(b"IC") or l.entero() != 17:
        raise FormatoCYPInvalido("Cabecera de concepto no reconocida.")
    n = l.entero()
    if n > 4096 or n > (len(l.datos) - l.pos) // 4:
        raise FormatoCYPInvalido("Número de identificadores fuera de rango.")
    identificadores = tuple(l.entero() for _ in range(n))
    longitud = l.entero(2)
    if longitud > 64:
        raise FormatoCYPInvalido("Unidad de concepto no reconocida.")
    unidad = _texto(l, longitud, permitir_vacio=True)
    indicadores = bytes(l.leer(7))
    if indicadores[0] != 0 or indicadores[5:] != b"\x01\x00":
        raise FormatoCYPInvalido("Indicadores de concepto no reconocidos.")
    longitud = l.entero(2)
    variante = 0
    if longitud == 0:
        longitud = l.entero(2)
        variante = 2
    resumen = _texto(l, longitud)
    return CabeceraConcepto(registro.clave[2:], unidad, resumen, identificadores,
                           indicadores, variante, l.leer(len(l.datos)-l.pos))


def catalogar_cabeceras(base):
    """Devuelve cabeceras interpretadas y diagnóstico de las no admitidas.

    Una cabecera no reconocida jamás se omite silenciosamente ni se convierte
    en una partida con importe cero. La base conserva todos los bytes.
    """
    conceptos, pendientes = {}, {}
    for clave, registro in base.registros.items():
        if not clave.startswith(b"IC"):
            continue
        try:
            conceptos[clave] = leer_cabecera(registro)
        except FormatoCYPInvalido as e:
            pendientes[clave] = str(e)
    return MappingProxyType(conceptos), MappingProxyType(pendientes)
