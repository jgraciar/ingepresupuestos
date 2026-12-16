# SPDX-License-Identifier: GPL-3.0-or-later
"""Decodificación LZHUF de textos con longitud explícita.

Ventana LZSS de 4096 bytes, coincidencias de 3 a 60 bytes, árbol Huffman
adaptativo de 314 símbolos y posiciones con prefijos canónicos. Implementación
de lectura acotada; no admite datos sobrantes ni relleno distinto de cero.
"""
from core.lector_cyp import FormatoCYPInvalido

_N = 4096
_F = 60
_SIMBOLOS = 314
_T = 2 * _SIMBOLOS - 1
_RAIZ = _T - 1
_MAX_TEXTO = 4 * 1024 * 1024


def descomprimir_lzhuf(datos, longitud):
    if type(longitud) is not int or not 1 <= longitud <= _MAX_TEXTO:
        raise FormatoCYPInvalido("Longitud LZHUF fuera de límite.")
    bits = 0
    freq = [0] * (_T + 1)
    hijos = [0] * _T
    padres = [0] * (_T + _SIMBOLOS)

    def bit():
        nonlocal bits
        if bits >= len(datos) * 8:
            raise FormatoCYPInvalido("Flujo LZHUF truncado.")
        b = (datos[bits // 8] >> (7 - bits % 8)) & 1
        bits += 1
        return b

    for i in range(_SIMBOLOS):
        freq[i] = 1
        hijos[i] = i + _T
        padres[i + _T] = i
    i = 0
    for j in range(_SIMBOLOS, _T):
        freq[j] = freq[i] + freq[i + 1]
        hijos[j] = i
        padres[i] = padres[i + 1] = j
        i += 2
    freq[_T] = 65535
    padres[_RAIZ] = 0

    def reconstruir():
        j = 0
        for i in range(_T):
            if hijos[i] >= _T:
                freq[j] = (freq[i] + 1) // 2
                hijos[j] = hijos[i]
                j += 1
        i = 0
        for j in range(_SIMBOLOS, _T):
            f = freq[i] + freq[i + 1]
            k = j - 1
            while f < freq[k]:
                k -= 1
            k += 1
            freq[k + 1:j + 1] = freq[k:j]
            hijos[k + 1:j + 1] = hijos[k:j]
            freq[k] = f
            hijos[k] = i
            i += 2
        for i in range(_T):
            k = hijos[i]
            padres[k] = i
            if k < _T:
                padres[k + 1] = i

    def actualizar(simbolo):
        if freq[_RAIZ] == 0x8000:
            reconstruir()
        c = padres[simbolo + _T]
        while True:
            freq[c] += 1
            k = freq[c]
            l = c + 1
            if k > freq[l]:
                while k > freq[l + 1]:
                    l += 1
                freq[c], freq[l] = freq[l], k
                i, j = hijos[c], hijos[l]
                padres[i] = l
                padres[j] = c
                if i < _T:
                    padres[i + 1] = l
                if j < _T:
                    padres[j + 1] = c
                hijos[l], hijos[c] = i, j
                c = l
            c = padres[c]
            if c == 0:
                break

    longitudes = [3] + [4]*3 + [5]*8 + [6]*12 + [7]*24 + [8]*16
    codigos = {}
    codigo = anterior = 0
    for i, n in enumerate(longitudes):
        codigo <<= n - anterior
        codigos[n, codigo] = i
        codigo += 1
        anterior = n

    def posicion():
        c = 0
        for n in range(1, 9):
            c = c*2 + bit()
            if (n, c) in codigos:
                superior = codigos[n, c] << 6
                inferior = 0
                for _ in range(6):
                    inferior = inferior*2 + bit()
                return superior + inferior
        raise FormatoCYPInvalido("Posición LZHUF inválida.")

    ventana = bytearray(b" " * (_N - _F) + bytes(_F))
    cursor = _N - _F
    salida = bytearray()
    while len(salida) < longitud:
        c = hijos[_RAIZ]
        while c < _T:
            c = hijos[c + bit()]
        c -= _T
        actualizar(c)
        if c < 256:
            salida.append(c)
            ventana[cursor] = c
            cursor = (cursor + 1) & (_N - 1)
        else:
            inicio = (cursor - posicion() - 1) & (_N - 1)
            cantidad = c - 253
            if len(salida) + cantidad > longitud:
                raise FormatoCYPInvalido("Coincidencia LZHUF supera longitud declarada.")
            for k in range(cantidad):
                x = ventana[(inicio + k) & (_N - 1)]
                salida.append(x)
                ventana[cursor] = x
                cursor = (cursor + 1) & (_N - 1)
    restantes = len(datos)*8 - bits
    if restantes > 7 or (restantes and datos[-1] & ((1 << restantes)-1)):
        raise FormatoCYPInvalido("Datos finales LZHUF no válidos.")
    return bytes(salida)
