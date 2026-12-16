# SPDX-License-Identifier: GPL-3.0-or-later
"""Lectura estructural, de solo lectura, de contenedores CYP v2 y v3.

No interpreta importes ni modifica la base de datos de una obra. Los registros
se conservan como bytes hasta disponer de una interpretación contrastada.
"""
from dataclasses import dataclass
import gzip
import io
import struct
import zlib
from pathlib import PureWindowsPath
from types import MappingProxyType

MAX_DESCOMPRIMIDO = 256 * 1024 * 1024
MAX_REGISTROS = 2_000_000


class FormatoCYPInvalido(ValueError):
    """Contenedor o índice no compatible, incompleto o incoherente."""


class _Lector:
    def __init__(self, datos):
        self.datos = memoryview(datos)
        self.pos = 0

    def leer(self, n):
        if n < 0 or n > len(self.datos) - self.pos:
            raise FormatoCYPInvalido("Registro truncado.")
        inicio = self.pos
        self.pos += n
        return self.datos[inicio:self.pos]

    def entero(self, n=4):
        return int.from_bytes(self.leer(n), "little")

    def cadena16(self, n):
        if n % 2 or n > 65536:
            raise FormatoCYPInvalido("Longitud UTF-16 no válida.")
        try:
            return bytes(self.leer(n)).decode("utf-16-le")
        except UnicodeError as e:
            raise FormatoCYPInvalido("Cadena UTF-16 no válida.") from e

    def fin(self):
        if self.pos != len(self.datos):
            raise FormatoCYPInvalido("Datos finales no interpretados.")


@dataclass(frozen=True)
class RegistroCYP:
    clave: bytes
    principal: memoryview
    secundario: memoryview


@dataclass(frozen=True)
class BaseCYP:
    version: int
    descriptor: bytes
    registros: object
    bytes_datos: int
    bloques_libres: int
    bytes_libres: int


def _descomprimir(fuente, limite):
    if type(limite) is not int or not 1 <= limite <= MAX_DESCOMPRIMIDO:
        raise FormatoCYPInvalido("Límite de descompresión no válido.")
    if isinstance(fuente, (bytes, bytearray)):
        fuente = io.BytesIO(fuente)
    try:
        with gzip.GzipFile(fileobj=fuente, mode="rb") as f:
            datos = f.read(limite + 1)
    except (OSError, EOFError, ValueError, struct.error, zlib.error) as e:
        raise FormatoCYPInvalido("Contenedor comprimido no válido.") from e
    if len(datos) > limite:
        raise FormatoCYPInvalido("Contenedor superior al límite de descompresión.")
    return datos


def _contenedor(datos):
    l = _Lector(datos)
    version = l.entero()
    if version not in (2, 3) or l.entero() != 1:
        raise FormatoCYPInvalido("Versión de contenedor no reconocida.")
    l.cadena16(l.entero())  # Metadato de origen; no se publica.
    l.entero()  # Campo reservado de semántica pendiente.
    cantidad = l.entero()
    if not 3 <= cantidad <= 256:
        raise FormatoCYPInvalido("Número de componentes no válido.")
    partes = {}
    tallos = set()
    for _ in range(cantidad):
        tam = l.entero(8 if version == 3 else 4)
        nombre = PureWindowsPath(l.cadena16(l.entero()))
        tipo = nombre.suffix.lower()
        bloque = l.leer(tam)
        if tipo in (".dbd", ".idx", ".dat"):
            if tipo in partes:
                raise FormatoCYPInvalido("Componente duplicado.")
            tallos.add(nombre.stem.casefold())
            partes[tipo] = bloque
        # Los nombres internos nunca se usan para escribir archivos.
    l.fin()
    if set(partes) != {".dbd", ".idx", ".dat"} or len(tallos) != 1:
        raise FormatoCYPInvalido("Componentes de base incompletos o incongruentes.")
    return version, partes


def _indexar(idx, datos):
    l = _Lector(idx)
    if bytes(l.leer(6)) != b"\xff\xff\x04\x00\xff\xff":
        raise FormatoCYPInvalido("Cabecera de índice no reconocida.")
    if l.entero() != len(datos):
        raise FormatoCYPInvalido("Longitud del fichero de datos incongruente.")
    n = l.entero()
    if not 1 <= n <= MAX_REGISTROS or n > (len(idx) - 14) // 15:
        raise FormatoCYPInvalido("Número de registros no válido.")
    registros = {}
    intervalos = []

    def bloque(offset, longitud):
        if offset > len(datos) or longitud > len(datos) - offset:
            raise FormatoCYPInvalido("Bloque fuera del fichero de datos.")
        if longitud:
            intervalos.append((offset, offset + longitud))
        return datos[offset:offset+longitud]

    for _ in range(n):
        longitud = l.entero(2)
        if not 1 <= longitud <= 4096:
            raise FormatoCYPInvalido("Longitud de clave no válida.")
        clave = bytes(l.leer(longitud))
        if clave in registros:
            raise FormatoCYPInvalido("Clave de índice duplicada.")
        offset, tam, tam2 = l.entero(), l.entero(), l.entero()
        principal = bloque(offset, tam)
        secundario = bloque(l.entero(), tam2) if tam2 else datos[0:0]
        registros[clave] = RegistroCYP(clave, principal, secundario)
    libres = l.entero()
    if libres > MAX_REGISTROS or libres > (len(idx) - l.pos - 4) // 8:
        raise FormatoCYPInvalido("Número de bloques libres no válido.")
    bytes_libres = 0
    for _ in range(libres):
        offset, tam = l.entero(), l.entero()
        if not tam:
            raise FormatoCYPInvalido("Bloque libre vacío.")
        bloque(offset, tam)
        bytes_libres += tam
    if l.entero() != 0:
        raise FormatoCYPInvalido("Terminador de índice no reconocido.")
    l.fin()
    final = 0
    for inicio, fin in sorted(intervalos):
        if inicio != final:
            raise FormatoCYPInvalido("Hueco o solapamiento no explicado en el índice.")
        final = fin
    if final != len(datos):
        raise FormatoCYPInvalido("El índice no cubre el fichero de datos.")
    return MappingProxyType(registros), libres, bytes_libres


def leer_cyp(fuente, *, limite=MAX_DESCOMPRIMIDO):
    """Recibe bytes comprimidos o un flujo binario; no extrae rutas al disco."""
    version, partes = _contenedor(_descomprimir(fuente, limite))
    datos = partes[".dat"]
    registros, libres, bytes_libres = _indexar(partes[".idx"], datos)
    return BaseCYP(version, bytes(partes[".dbd"]), registros, len(datos),
                   libres, bytes_libres)
