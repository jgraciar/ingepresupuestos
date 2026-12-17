# SPDX-License-Identifier: GPL-3.0-or-later
"""Descripciones extensas RTF de los anexos de concepto, familias 10/12.

Reutiliza el lector LZHUF existente. Conserva los bytes RTF y sus códigos
de concepto. No interpreta ni ejecuta destinos RTF, objetos o campos.
"""
import struct
from types import MappingProxyType
from core.indice_conceptos_moderno import leer_indice_conceptos
from core.lector_cyp import FormatoCYPInvalido
from core.lzhuf_v8 import descomprimir_lzhuf

_MAX_TOTAL = 128 * 1024 * 1024


def _leer_anexo(bloque):
    if len(bloque) <= 4:
        raise FormatoCYPInvalido("Anexo de texto truncado.")
    longitud = struct.unpack_from("<I", bloque)[0]
    texto = descomprimir_lzhuf(bloque[4:], longitud)
    if not texto.startswith(b"{\\rtf"):
        raise FormatoCYPInvalido("Clase de anexo no contrastada.")
    return texto


def leer_textos_modernos(datos):
    """Devuelve los RTF completos; no confunde ausencia con texto vacío.

    Una variante no interpretada o un bloque dañado interrumpe la lectura.
    El original sigue siendo necesario para conservar la codificación y
    todos los campos no interpretados.
    """
    indice = leer_indice_conceptos(datos)
    textos = {}
    total = 0
    for c in indice.conceptos:
        if c.fin_registro == c.fin_anexo:
            continue
        bloque = datos[c.fin_registro:c.fin_anexo]
        if len(bloque) <= 4:
            raise FormatoCYPInvalido("Anexo de texto truncado.")
        longitud = struct.unpack_from("<I", bloque)[0]
        total += longitud
        if total > _MAX_TOTAL:
            raise FormatoCYPInvalido("Tamaño acumulado de textos superior al límite.")
        textos[c.codigo] = _leer_anexo(bloque)
    return MappingProxyType(textos)
