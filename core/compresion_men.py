# SPDX-License-Identifier: GPL-3.0-or-later
"""Descompresión de la variante binaria DCL en bloques MEN.

Implementación Python propia a partir de la descripción pública del
formato (zlib/contrib/blast, Mark Adler). Las tablas son parámetros del
formato, no se usa el ejecutable productor ni una dependencia comercial.

Fuente de notas y longitudes de códigos fijos:
https://github.com/madler/zlib/tree/develop/contrib/blast
"""
from core.contenedor_cfb import CFBInvalido

FIRMA = bytes.fromhex('15cd5b07')
MAX_BLOQUE = 32 * 1024 * 1024

# Longitudes canónicas del alfabeto de tamaño (símbolos 0..15) y
# distancia (0..63). El orden de códigos transmitido es complementado.
_LONGITUDES_TAM = (2,) + (3,)*3 + (4,)*3 + (5,)*4 + (6,)*3 + (7,)*2
_LONGITUDES_DIST = (2,) + (4,)*2 + (5,)*4 + (6,)*15 + (7,)*26 + (8,)*16
# Valores absolutos de tamaño y número de bits adicionales por símbolo.
_BASE_TAM = (3,2,4,5,6,7,8,9,10,12,16,24,40,72,136,264)
_EXTRA_TAM = (0,)*8 + tuple(range(1,9))


def _tabla(longitudes):
    """Genera a partir de las longitudes un diccionario de prefijos."""
    orden = sorted(enumerate(longitudes), key=lambda x:(x[1],x[0]))
    codigo, anterior = 0, 0
    tabla = {}
    for simbolo, ancho in orden:
        codigo <<= ancho-anterior
        if codigo >= 1 << ancho:
            raise RuntimeError('Tabla de prefijos inconsistente.')
        tabla[(ancho, codigo ^ ((1<<ancho)-1))] = simbolo
        codigo += 1
        anterior = ancho
    return tabla


_TABLA_TAM = _tabla(_LONGITUDES_TAM)
_TABLA_DIST = _tabla(_LONGITUDES_DIST)


class _Bits:
    def __init__(self, b):
        self.b = b
        self.pos = 0

    def leer(self, n):
        if self.pos+n > len(self.b)*8:
            raise CFBInvalido('Flujo DCL truncado.')
        val = 0
        for i in range(n):
            pos = self.pos+i
            val |= ((self.b[pos//8] >> (pos%8))&1) << i
        self.pos += n
        return val

    def prefijo(self, tabla, maximo):
        codigo = 0
        for longitud in range(1,maximo+1):
            codigo = (codigo<<1) | self.leer(1)
            clave = longitud,codigo
            if clave in tabla:
                return tabla[clave]
        raise CFBInvalido('Código DCL inválido.')


def descomprimir_men(contenido: bytes, esperado: int):
    """Exige fin de flujo, longitud de salida, referencias y límites válidos.

    Se admite la modalidad de literal binario y diccionarios de tamaño
    codificado 4..6. La modalidad Huffman de literales no está contrastada.
    """
    if (not isinstance(contenido,bytes) or not isinstance(esperado,int)
            or not 0 <= esperado <= MAX_BLOQUE or len(contenido) > MAX_BLOQUE
            or len(contenido)<7 or contenido[:4]!=FIRMA
            or contenido[4]!=0 or contenido[5] not in (4,5,6)):
        raise CFBInvalido('Cabecera o longitud DCL no contrastada.')
    bits = _Bits(contenido[6:])
    dictbits = contenido[5]
    salida = bytearray()
    while True:
        if bits.leer(1) == 0:
            if len(salida)>=esperado:
                raise CFBInvalido('Salida DCL superior a la declarada.')
            salida.append(bits.leer(8))
            continue
        s = bits.prefijo(_TABLA_TAM,7)
        n = _BASE_TAM[s]+bits.leer(_EXTRA_TAM[s])
        if n == 519:
            break
        ancho = 2 if n == 2 else dictbits
        d = (bits.prefijo(_TABLA_DIST,8)<<ancho)+bits.leer(ancho)+1
        if d > len(salida) or len(salida)+n > esperado:
            raise CFBInvalido('Referencia o longitud DCL inválida.')
        for _ in range(n):
            salida.append(salida[-d])
    if len(salida) != esperado:
        raise CFBInvalido('Longitud DCL incompatible con la declarada.')
    # Algunos escritores completan el último byte con bits cero. No se
    # aceptan bytes adicionales ni datos tras el final del flujo.
    if len(bits.b)*8-bits.pos >= 8 or bits.leer(len(bits.b)*8-bits.pos):
        raise CFBInvalido('Datos después del fin DCL.')
    return bytes(salida)
