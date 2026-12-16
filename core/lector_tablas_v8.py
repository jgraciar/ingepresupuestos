# SPDX-License-Identifier: GPL-3.0-or-later
"""Inspección estructural experimental de conjuntos PZ8/PT8 versión 8.0.

No interpreta registros económicos ni autoriza importaciones. No extrae
miembros del archivo ZIP ni publica sus nombres o contenido.
"""
from dataclasses import dataclass
import re
import struct
from pathlib import PurePosixPath
from zipfile import ZipFile, BadZipFile
from core.lector_cyp import FormatoCYPInvalido

_MAX_BYTES = 256 * 1024 * 1024
_MAX_ENTRADAS = 256
_FIRMA = b"FC\x00\x00\x01\x00\x00\x00"


@dataclass(frozen=True)
class TablaV8:
    identificador: str
    bytes_archivo: int
    bytes_pagina: int
    paginas: int
    campos_cabecera: tuple[int, int, int]


def inspeccionar_tabla(cabecera, longitud, identificador):
    if len(cabecera) < 26 or cabecera[:8] != _FIRMA:
        raise FormatoCYPInvalido("Cabecera de tabla no reconocida.")
    pagina = struct.unpack_from("<H", cabecera, 8)[0]
    if pagina not in (512, 1024):
        raise FormatoCYPInvalido("Tamaño de página no contrastado.")
    if longitud < pagina or longitud % pagina or longitud > _MAX_BYTES:
        raise FormatoCYPInvalido("Longitud de tabla incompatible con sus páginas.")
    if not re.fullmatch(r"[A-Z]", identificador):
        raise FormatoCYPInvalido("Identificador de tabla no válido.")
    campos = struct.unpack_from("<HHH", cabecera, 20)
    return TablaV8(identificador, longitud, pagina, longitud // pagina, campos)


def inspeccionar_conjunto(fuente):
    """Recibe ruta o flujo ZIP. Verifica CRC de cabecera y tablas seleccionadas."""
    try:
        with ZipFile(fuente) as z:
            infos = z.infolist()
            if len(infos) > _MAX_ENTRADAS:
                raise FormatoCYPInvalido("Demasiados miembros en el contenedor.")
            archivos = {}
            for i in infos:
                if i.is_dir():
                    continue
                nombre = PurePosixPath(i.filename.replace("\\", "/"))
                if nombre.is_absolute() or ".." in nombre.parts:
                    raise FormatoCYPInvalido("Ruta interna no válida.")
                if nombre.suffix.lower() not in (".pz8", ".pt8"):
                    continue
                clave = str(nombre).casefold()
                if clave in archivos:
                    raise FormatoCYPInvalido("Miembro duplicado.")
                archivos[clave] = i
            cabeceras = [n for n in archivos if n.endswith(".pz8")]
            if len(cabeceras) != 1:
                raise FormatoCYPInvalido("Se requiere una sola cabecera PZ8.")
            nombre = cabeceras[0]
            base = nombre[:-4]
            tablas = [(n, i) for n, i in archivos.items()
                      if n.endswith(".pt8")]
            if not tablas or any(not re.fullmatch(re.escape(base)+r"[a-z]\.pt8", n)
                                 for n, _ in tablas):
                raise FormatoCYPInvalido("Conjunto de tablas ausente o incongruente.")
            elegidos = [archivos[nombre]] + [i for _, i in tablas]
            if sum(i.file_size for i in elegidos) > _MAX_BYTES:
                raise FormatoCYPInvalido("Conjunto superior al límite de lectura.")
            def leer(i, n):
                with z.open(i) as f:
                    inicio = f.read(n)
                    while f.read(1024 * 1024):
                        pass
                return inicio
            if leer(archivos[nombre], 4) != b"8.0 ":
                raise FormatoCYPInvalido("Versión de cabecera no contrastada.")
            resultado = []
            for n, i in sorted(tablas):
                resultado.append(inspeccionar_tabla(leer(i, 26), i.file_size,
                                                   n[-5].upper()))
            return tuple(resultado)
    except (OSError, EOFError, BadZipFile, RuntimeError, NotImplementedError) as e:
        raise FormatoCYPInvalido("Contenedor ZIP no válido o no legible.") from e
