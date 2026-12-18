# SPDX-License-Identifier: GPL-3.0-or-later
"""Lectura estructural CFB v3 (solo lectura, sin extraer ni ejecutar objetos).

Implementación propia de la estructura pública MS-CFB: FAT, mini FAT,
directorio y caminos de streams. El contenedor no identifica por sí mismo
un presupuesto ni autoriza su importación.
"""
from dataclasses import dataclass
import struct

FIRMA_CFB = bytes.fromhex('d0cf11e0a1b11ae1')
_LIBRE, _FIN, _FAT, _DIFAT = 0xffffffff, 0xfffffffe, 0xfffffffd, 0xfffffffc
_MAX_BYTES = 128 * 1024 * 1024


@dataclass(frozen=True)
class EntradaCFB:
    nombre: str
    tipo: int
    izquierda: int
    derecha: int
    hijo: int
    inicio: int
    longitud: int


class CFBInvalido(ValueError):
    pass


def _exigir(condicion, mensaje):
    if not condicion:
        raise CFBInvalido(mensaje)


def leer_cfb(datos: bytes) -> dict[tuple[str, ...], bytes]:
    """Devuelve streams por ruta de directorio (no por nombre plano).

    Variante contrastada: sector 512, minisector 64, versión mayor 3.
    Rechaza referencias inválidas, cadenas cíclicas, solapamientos, directorios
    no alcanzables y tamaños inconsistentes. No materializa rutas en disco.
    """
    _exigir(isinstance(datos, bytes) and 512 <= len(datos) <= _MAX_BYTES
            and len(datos) % 512 == 0 and datos[:8] == FIRMA_CFB,
            'Firma o tamaño CFB no contrastado.')
    mayor, orden, sector, mini = struct.unpack_from('<4H', datos, 26)
    _exigir((mayor, orden, sector, mini) == (3, 0xfffe, 9, 6),
            'Versión o tamaño de sector CFB no contrastado.')
    nd, nf, sd, _, corte, sm, nm, sx, nx = struct.unpack_from('<9I', datos, 40)
    n = len(datos)//512-1
    _exigir(nd == 0 and corte == 4096 and 0 < nf <= n and nm <= n and nx <= n,
            'Directorio de cabecera CFB incoherente.')

    def bloque(s):
        _exigir(0 <= s < n, 'Sector físico fuera de límites.')
        return datos[(s+1)*512:(s+2)*512]

    difat = list(struct.unpack_from('<109I', datos, 76))
    usados = set()
    for _ in range(nx):
        _exigir(sx not in usados, 'Cadena DIFAT cíclica.')
        r = struct.unpack('<128I', bloque(sx))
        usados.add(sx)
        difat.extend(r[:-1]); sx = r[-1]
    _exigir(sx == _FIN or (nx == 0 and sx == _LIBRE), 'Final DIFAT incoherente.')
    fs = [x for x in difat if x != _LIBRE]
    _exigir(len(fs) == nf and len(set(fs)) == nf and not (set(fs) & usados),
            'Lista de sectores FAT incoherente.')
    fat = [x for s in fs for x in struct.unpack('<128I', bloque(s))]
    _exigir(len(fat) >= n and all(fat[s] == _FAT for s in fs)
            and all(fat[s] == _DIFAT for s in usados), 'Marcadores FAT incoherentes.')
    usados.update(fs)

    def cadena(inicio, tabla, limite, ocupados, num=None):
        lista = []
        s = inicio
        while s != _FIN:
            _exigir(0 <= s < limite and s < len(tabla) and s not in ocupados,
                    'Cadena CFB cíclica, solapada o fuera de límites.')
            ocupados.add(s); lista.append(s); s = tabla[s]
            _exigir(num is None or len(lista) <= num, 'Cadena CFB demasiado larga.')
        _exigir(num is None or len(lista) == num, 'Longitud de cadena CFB incoherente.')
        return lista

    def regular(inicio, longitud):
        if longitud == 0:
            _exigir(inicio in (_FIN, _LIBRE, 0), 'Stream vacío incoherente.')
            return b''
        _exigir(longitud <= len(datos), 'Longitud de stream fuera de límites.')
        ls = cadena(inicio, fat, n, usados, (longitud+511)//512)
        return b''.join(bloque(s) for s in ls)[:longitud]

    directorio = b''.join(bloque(s) for s in cadena(sd, fat, n, usados))
    _exigir(bool(directorio), 'Directorio CFB vacío.')
    entradas = []
    for off in range(0, len(directorio), 128):
        r = directorio[off:off+128]; largo, tipo = struct.unpack_from('<HB', r, 64)
        if tipo == 0:
            entradas.append(None); continue
        _exigir(tipo in (1, 2, 5) and 2 <= largo <= 64 and largo % 2 == 0
                and r[largo-2:largo] == b'\x00\x00', 'Entrada de directorio CFB inválida.')
        try:
            nombre = r[:largo-2].decode('utf-16le')
        except UnicodeDecodeError as exc:
            raise CFBInvalido('Nombre de entrada CFB inválido.') from exc
        _exigir(bool(nombre) and '\x00' not in nombre, 'Nombre de entrada CFB vacío o truncado.')
        izq, der, hijo = struct.unpack_from('<3I', r, 68)
        inicio, longitud = struct.unpack_from('<IQ', r, 116)
        _exigir(longitud <= len(datos), 'Longitud declarada CFB fuera de límites.')
        entradas.append(EntradaCFB(nombre, tipo, izq, der, hijo, inicio, longitud))
    raiz = entradas[0]
    _exigir(raiz is not None and raiz.tipo == 5 and raiz.izquierda == raiz.derecha == _LIBRE,
            'Raíz de directorio CFB inválida.')
    _exigir(sum(e is not None and e.tipo == 5 for e in entradas) == 1,
            'Más de una raíz CFB.')
    mini_stream = regular(raiz.inicio, raiz.longitud)
    if nm:
        minifat = [x for s in cadena(sm, fat, n, usados, nm)
                   for x in struct.unpack('<128I', bloque(s))]
    else:
        _exigir(sm in (_FIN, _LIBRE), 'Mini FAT ausente incoherente.')
        minifat = []
    mini_usados = set()

    def stream(e):
        if e.longitud == 0 or e.longitud >= corte:
            return regular(e.inicio, e.longitud)
        ls = cadena(e.inicio, minifat, len(mini_stream)//64, mini_usados,
                    (e.longitud+63)//64)
        return b''.join(mini_stream[64*s:64*(s+1)] for s in ls)[:e.longitud]

    resultado = {}
    vistos = {0}; nombres = set(); pila = [(raiz.hijo, ())]
    while pila:
        id_, padre = pila.pop()
        if id_ == _LIBRE:
            continue
        _exigir(0 < id_ < len(entradas) and id_ not in vistos and entradas[id_] is not None,
                'Árbol de directorio CFB cíclico o referencia inválida.')
        _exigir(len(padre) <= 128, 'Directorio CFB demasiado profundo.')
        e = entradas[id_]; vistos.add(id_)
        ruta = padre+(e.nombre,); clave = tuple(s.casefold() for s in ruta)
        _exigir(clave not in nombres, 'Nombre repetido en directorio CFB.')
        nombres.add(clave)
        pila.extend(((e.izquierda, padre), (e.derecha, padre)))
        if e.tipo == 1:
            pila.append((e.hijo, ruta))
        else:
            _exigir(e.tipo == 2 and e.hijo == _LIBRE, 'Tipo de entrada CFB no válido.')
            resultado[ruta] = stream(e)
    _exigir(len(vistos) == sum(e is not None for e in entradas),
            'Entradas CFB no alcanzables.')
    return resultado
