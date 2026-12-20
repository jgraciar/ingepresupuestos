# SPDX-License-Identifier: GPL-3.0-or-later
"""Descodificación acotada de flujos DCL con literales sin codificar.

Implementación propia de lectura de bits y tablas canónicas. Las longitudes
de código y bases son constantes del formato documentadas públicamente;
véase docs/contraste-compresion-ole-41000-20261220.md.
"""

_LIMITE = 256 * 1024 * 1024
_LONGITUDES = (2,) + (3,) * 3 + (4,) * 3 + (5,) * 4 + (6,) * 3 + (7,) * 2
_DISTANCIAS = (2,) + (4,) * 2 + (5,) * 4 + (6,) * 15 + (7,) * 26 + (8,) * 16


def _tabla(anchos):
    """Genera los códigos canónicos por longitud y símbolo."""
    tabla = {}
    codigo = previo = 0
    for ancho, simbolo in sorted((ancho, s) for s, ancho in enumerate(anchos)):
        codigo <<= ancho - previo
        tabla[ancho, codigo] = simbolo
        codigo += 1
        previo = ancho
    return tabla, previo


_TABLA_LONGITUDES = _tabla(_LONGITUDES)
_TABLA_DISTANCIAS = _tabla(_DISTANCIAS)


class _Bits:
    def __init__(self, datos):
        self.datos = datos
        self.pos = 0
        self.reserva = 0
        self.disponibles = 0

    def leer(self, n):
        while self.disponibles < n:
            if self.pos >= len(self.datos):
                raise ValueError('Flujo DCL truncado.')
            self.reserva |= self.datos[self.pos] << self.disponibles
            self.disponibles += 8
            self.pos += 1
        v = self.reserva & ((1 << n) - 1)
        self.reserva >>= n
        self.disponibles -= n
        return v

    def simbolo(self, tabla):
        mapa, maximo = tabla
        clave = 0
        for n in range(1, maximo + 1):
            clave = (clave << 1) | (1 - self.leer(1))
            s = mapa.get((n, clave))
            if s is not None:
                return s
        raise ValueError('Código DCL desconocido.')


def _longitud(simbolo, bits):
    if simbolo < 8:
        # Los dos códigos más cortos no se ordenan numéricamente.
        return (3, 2, 4, 5, 6, 7, 8, 9)[simbolo]
    extra = simbolo - 7
    return 8 + (1 << extra) + bits.leer(extra)


def descomprimir_dcl(datos, longitud):
    """Recupera exactamente el tamaño declarado, con cierre obligatorio.

    Solo se admite el modo de literales binarios probado en las mediciones.
    Se verifican el alcance de las referencias, el límite de salida y la
    ausencia de bytes posteriores al cierre; los bits de relleno deben ser
    cero en la variante usada por estos contenedores.
    """
    if (not isinstance(datos, bytes) or not isinstance(longitud, int)
            or not 1 <= longitud <= _LIMITE or not 3 <= len(datos) <= _LIMITE
            or datos[0] != 0 or datos[1] not in (4, 5, 6)):
        raise ValueError('Cabecera o longitud DCL no contrastada.')
    bits = _Bits(memoryview(datos)[2:])
    salida = bytearray()
    while True:
        if bits.leer(1) == 0:
            if len(salida) >= longitud:
                raise ValueError('Flujo DCL supera la longitud original.')
            salida.append(bits.leer(8))
            continue
        n = _longitud(bits.simbolo(_TABLA_LONGITUDES), bits)
        if n == 519:
            break
        ancho = 2 if n == 2 else datos[1]
        anterior = ((bits.simbolo(_TABLA_DISTANCIAS) << ancho) | bits.leer(ancho)) + 1
        if anterior > len(salida) or n > longitud - len(salida):
            raise ValueError('Referencia o longitud DCL incoherente.')
        # Se permiten solapamientos: la secuencia recién emitida puede
        # contribuir a la misma referencia.
        for _ in range(n):
            salida.append(salida[-anterior])
    if len(salida) != longitud or bits.pos != len(bits.datos) or bits.reserva:
        raise ValueError('Cierre o longitud final DCL incoherente.')
    return bytes(salida)
