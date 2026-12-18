# SPDX-License-Identifier: GPL-3.0-or-later
"""Lectura estructural, de solo lectura, de contenedores CYP v2 y v3, y auditoría de v1.

No interpreta importes ni modifica la base de datos de una obra. Los registros
se conservan como bytes hasta disponer de una interpretación contrastada.
"""
from dataclasses import dataclass
import gzip
import io
import struct
import zlib
from pathlib import Path, PureWindowsPath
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

    def cadena8(self, n):
        """Cadena histórica de un byte; no se usa como ruta de extracción."""
        if not 1 <= n <= 65536:
            raise FormatoCYPInvalido("Longitud de cadena histórica no válida.")
        bruto = bytes(self.leer(n))
        if b"\0" in bruto:
            raise FormatoCYPInvalido("Cadena histórica con NUL.")
        try:
            return bruto.decode("cp1252")
        except UnicodeError as e:
            raise FormatoCYPInvalido("Cadena histórica no válida.") from e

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
    version_indice: int = 4
    metadatos_indice: bytes = b""
    huecos_no_indexados: tuple = ()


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


def _contenedor(datos, *, auditar_v1=False):
    l = _Lector(datos)
    version = l.entero()
    if version not in ((1,) if auditar_v1 else (2, 3)) or l.entero() != 1:
        raise FormatoCYPInvalido("Versión de contenedor no reconocida.")
    cadena = l.cadena8 if version == 1 else l.cadena16
    cadena(l.entero())  # Metadato de origen; no se publica.
    l.entero()  # Campo reservado de semántica pendiente.
    cantidad = l.entero()
    if not 3 <= cantidad <= 256:
        raise FormatoCYPInvalido("Número de componentes no válido.")
    partes = {}
    tallos = set()
    for _ in range(cantidad):
        tam = l.entero(8 if version == 3 else 4)
        nombre = PureWindowsPath(cadena(l.entero()))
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


def _indexar(idx, datos, *, directo=False, auditar_huecos=False, historico_v1=False):
    l = _Lector(idx)
    cabecera = bytes(l.leer(6))
    versiones = {b"\xff\xff\x04\x00\xff\xff": 4}
    if directo:
        versiones.update({b"\xff\xff\x03\x00\x0e\x00": 3,
                          b"\xff\xff\x04\x00\x0e\x00": 4})
    if cabecera not in versiones:
        raise FormatoCYPInvalido("Cabecera de índice no reconocida.")
    version = versiones[cabecera]
    if l.entero() != len(datos):
        raise FormatoCYPInvalido("Longitud del fichero de datos incongruente.")
    n = l.entero()
    if not 1 <= n <= MAX_REGISTROS or n > (len(idx) - 14) // 15:
        raise FormatoCYPInvalido("Número de registros no válido.")
    libres_inicial = l.entero() if version == 3 else None
    registros = {}
    intervalos = []

    def bloque(offset, longitud):
        if offset > len(datos) or longitud > len(datos) - offset:
            raise FormatoCYPInvalido("Bloque fuera del fichero de datos.")
        if longitud:
            intervalos.append((offset, offset + longitud))
        return datos[offset:offset+longitud]

    for _ in range(n):
        if version == 3:
            clave = bytes(l.leer(14)).rstrip(b" ")
            if not clave:
                raise FormatoCYPInvalido("Clave fija vacía.")
        else:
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
    libres = l.entero() if libres_inicial is None else libres_inicial
    if libres > MAX_REGISTROS or libres > (len(idx) - l.pos - 4) // 8:
        raise FormatoCYPInvalido("Número de bloques libres no válido.")
    bytes_libres = 0
    for _ in range(libres):
        offset, tam = l.entero(), l.entero()
        if not tam:
            raise FormatoCYPInvalido("Bloque libre vacío.")
        bloque(offset, tam)
        bytes_libres += tam
    metadatos = b""
    if directo:
        # El índice directo contiene una sección adicional de configuración.
        # Se conserva opaca; no participa en las referencias a DAT.
        if len(idx) - l.pos > 4 * 1024 * 1024:
            raise FormatoCYPInvalido("Metadatos de índice superiores al límite.")
        metadatos = bytes(l.leer(len(idx) - l.pos))
        if len(metadatos)<4:
            raise FormatoCYPInvalido("Metadatos de índice truncados.")
    elif historico_v1:
        # El índice v4 de la primera generación comprimida tiene un
        # bloque opcional precedido por 1, nombre de longitud u16 y 22
        # bytes aún opacos. No confundirlos con bloques DAT ni publicarlos.
        p = l.pos
        marca = l.entero()
        if marca == 1:
            l.cadena8(l.entero(2))
            l.leer(22)
            metadatos = bytes(idx[p:l.pos])
        elif marca != 0:
            raise FormatoCYPInvalido("Terminador histórico no reconocido.")
    elif l.entero() != 0:
        raise FormatoCYPInvalido("Terminador de índice no reconocido.")
    l.fin()
    final = 0
    huecos = []
    for inicio, fin in sorted(intervalos):
        if inicio < final:
            raise FormatoCYPInvalido("Solapamiento no explicado en el índice.")
        if inicio > final:
            if not (directo and auditar_huecos):
                raise FormatoCYPInvalido("Hueco no explicado en el índice.")
            huecos.append((final,inicio))
        final = fin
    if final != len(datos):
        if not (directo and auditar_huecos):
            raise FormatoCYPInvalido("El índice no cubre el fichero de datos.")
        huecos.append((final,len(datos)))
    return MappingProxyType(registros), libres, bytes_libres, version, metadatos, tuple(huecos)


def leer_cyp(fuente, *, limite=MAX_DESCOMPRIMIDO):
    """Recibe bytes comprimidos o un flujo binario; no extrae rutas al disco."""
    version, partes = _contenedor(_descomprimir(fuente, limite))
    datos = partes[".dat"]
    registros, libres, bytes_libres, vi, meta, _ = _indexar(partes[".idx"], datos)
    return BaseCYP(version, bytes(partes[".dbd"]), registros, len(datos),
                   libres, bytes_libres, vi, meta)


def auditar_cyp_v1(fuente, *, limite=MAX_DESCOMPRIMIDO):
    """Auditoría explícita de v1: valida componentes y cobertura del índice.

    Conserva el descriptor y metadatos opacos; no habilita importación
    económica ni interpreta los registros de concepto o certificación.
    """
    version, partes = _contenedor(_descomprimir(fuente, limite), auditar_v1=True)
    datos = partes[".dat"]
    registros, libres, bytes_libres, vi, meta, _ = _indexar(
        partes[".idx"], datos, historico_v1=True)
    return BaseCYP(version, bytes(partes[".dbd"]), registros, len(datos),
                   libres, bytes_libres, vi, meta)


def leer_base_directa(dbd, idx, dat, *, auditar_huecos=False):
    """Recibe los tres componentes de una base sin comprimir.

    version=0 indica que no existe un contenedor comprimido. La versión
    del índice se informa por separado. Los metadatos auxiliares aún no
    interpretados se conservan; su presencia no autoriza una importación.
    auditar_huecos permite inspeccionar únicamente registros indexados de
    una base con huecos no declarados, sin relajar límites ni solapamientos.
    Una base con huecos no es apta para importación automática.
    """
    if any(not isinstance(x, bytes) for x in (dbd, idx, dat)):
        raise FormatoCYPInvalido("Los componentes deben ser bytes.")
    if not dbd or len(dbd) > 1024*1024 or len(idx)+len(dat)+len(dbd)>MAX_DESCOMPRIMIDO:
        raise FormatoCYPInvalido("Tamaño de base directa no válido.")
    registros, libres, bytes_libres, vi, meta, huecos = _indexar(
        memoryview(idx), memoryview(dat), directo=True, auditar_huecos=auditar_huecos)
    return BaseCYP(0,dbd,registros,len(dat),libres,bytes_libres,vi,meta,huecos)


def leer_componentes_desde_dbd(ruta):
    """Recupera los tres componentes de la misma base sin modificarla."""
    ruta=Path(ruta)
    if ruta.suffix.lower()!=".dbd":
        raise FormatoCYPInvalido("Seleccione el descriptor DBD.")
    partes={}
    for p in ruta.parent.iterdir():
        ext=p.suffix.lower()
        if p.stem.casefold()!=ruta.stem.casefold() or ext not in (".dbd",".idx",".dat"):
            continue
        if ext in partes or not p.is_file() or p.is_symlink():
            raise FormatoCYPInvalido("Componente no regular o ambiguo.")
        partes[ext]=p
    if set(partes)!={".dbd",".idx",".dat"}:
        raise FormatoCYPInvalido("Base directa incompleta.")
    limites={".dbd":1024*1024,".idx":MAX_DESCOMPRIMIDO,".dat":MAX_DESCOMPRIMIDO}
    tamaños={k:p.stat().st_size for k,p in partes.items()}
    if sum(tamaños.values())>MAX_DESCOMPRIMIDO or any(tamaños[k]>limites[k] for k in partes):
        raise FormatoCYPInvalido("Base directa superior al límite.")
    contenido={}
    for k,p in partes.items():
        with p.open("rb") as f:
            contenido[k]=f.read(tamaños[k]+1)
        if len(contenido[k])!=tamaños[k]:
            raise FormatoCYPInvalido("Componente modificado durante la lectura.")
    return contenido[".dbd"],contenido[".idx"],contenido[".dat"]


def leer_base_desde_dbd(ruta):
    return leer_base_directa(*leer_componentes_desde_dbd(ruta))
