# SPDX-License-Identifier: GPL-3.0-or-later
"""Paquetes de actualización salarial autenticados mediante Ed25519.

Los paquetes contienen exclusivamente catálogos JSON declarativos. La
clave pública de confianza se entrega por un canal independiente; nunca
se confía en claves incluidas en el propio paquete. No hay red ni ejecución
de contenido. La firma acredita al emisor, no la legalidad de los importes.
"""
import base64
import binascii
from dataclasses import dataclass
from datetime import date
import hashlib
import json
from pathlib import Path
import re
from tempfile import TemporaryDirectory

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import (
    Ed25519PrivateKey, Ed25519PublicKey)

from core.catalogo_salarial_datos import (
    leer_versiones_salariales, CatalogoSalarialInvalido)


class PaqueteSalarialInvalido(ValueError):
    pass


_MAX_PAQUETE = 16 * 1024 * 1024
_MAX_ARCHIVO = 4 * 1024 * 1024
_MAX_TOTAL = 10 * 1024 * 1024
_MAX_ARCHIVOS = 200
_DOMINIO = b"IngePresupuestos/catalogo-salarial/v1\x00"
_NOMBRE = re.compile(r"[a-z0-9][a-z0-9_-]{0,100}\.json")
_HEX = re.compile(r"[a-f0-9]{64}")


def _error(msg):
    raise PaqueteSalarialInvalido(msg)


def _hash(datos):
    return hashlib.sha256(datos).hexdigest()


def _canon(obj):
    return json.dumps(obj, sort_keys=True, ensure_ascii=False,
                      separators=(",", ":"), allow_nan=False).encode("utf-8")


def _sin_duplicados(pares):
    d={}
    for k,v in pares:
        if k in d:
            _error("Clave repetida en paquete: "+k)
        d[k]=v
    return d


def _b64(datos):
    return base64.b64encode(datos).decode("ascii")


def _decodificar(texto, limite):
    if not isinstance(texto,str) or len(texto)>4*((limite+2)//3):
        _error("Campo codificado demasiado grande o inválido.")
    try:
        datos=base64.b64decode(texto,validate=True)
    except (ValueError,binascii.Error) as e:
        raise PaqueteSalarialInvalido("Codificación Base64 inválida.") from e
    if len(datos)>limite or _b64(datos)!=texto:
        _error("Codificación Base64 no canónica o demasiado grande.")
    return datos


def huella_clave(clave):
    if not isinstance(clave,Ed25519PublicKey):
        _error("Se requiere una clave pública Ed25519 de confianza.")
    return _hash(clave.public_bytes(serialization.Encoding.Raw,
                                   serialization.PublicFormat.Raw))


def _version(version):
    if type(version) is not int or not 1<=version<=2**31-1:
        _error("Versión de catálogo no válida.")
    return version


def _fecha(fecha):
    try:
        if not isinstance(fecha,str) or date.fromisoformat(fecha).isoformat()!=fecha:
            _error("Fecha de publicación del paquete inválida.")
    except ValueError as e:
        raise PaqueteSalarialInvalido("Fecha de publicación del paquete inválida.") from e
    return fecha


def _validar_archivos(archivos):
    if not isinstance(archivos,dict) or not 1<=len(archivos)<=_MAX_ARCHIVOS:
        _error("Número de catálogos no válido.")
    total=0
    for nombre,contenido in archivos.items():
        if not isinstance(nombre,str) or not _NOMBRE.fullmatch(nombre):
            _error("Nombre de catálogo no permitido.")
        if not isinstance(contenido,bytes) or not 1<=len(contenido)<=_MAX_ARCHIVO:
            _error("Tamaño de catálogo no permitido.")
        total+=len(contenido)
    if total>_MAX_TOTAL:
        _error("Contenido total demasiado grande.")
    # No extraer rutas del paquete. Los nombres ya están restringidos a
    # archivos planos ASCII. Validación con el lector declarativo existente.
    ids=set()
    with TemporaryDirectory(prefix="inge-salarios-") as temporal:
        for nombre,contenido in sorted(archivos.items()):
            ruta=Path(temporal)/nombre
            ruta.write_bytes(contenido)
            try:
                for v in leer_versiones_salariales(ruta):
                    clave=v.fila[0].casefold()
                    if clave in ids:
                        _error("Referencia duplicada en paquete: "+v.fila[0])
                    ids.add(clave)
            except CatalogoSalarialInvalido as e:
                raise PaqueteSalarialInvalido(f"{nombre}: {e}") from e
    return len(ids)


@dataclass(frozen=True)
class PaqueteVerificado:
    version: int
    publicado: str
    clave_id: str
    archivos: tuple
    referencias: int
    sha256: str


def crear_paquete(archivos, version, publicado, clave_privada):
    """Genera bytes de un paquete acumulativo, sin publicar ni instalar."""
    if not isinstance(clave_privada,Ed25519PrivateKey):
        _error("Se requiere una clave privada Ed25519.")
    _version(version)
    _fecha(publicado)
    _validar_archivos(archivos)
    manifiesto={"esquema":1,"version":version,"publicado":publicado,
                "clave_id":huella_clave(clave_privada.public_key()),
                "archivos":{n:{"bytes":len(b),"sha256":_hash(b)}
                            for n,b in sorted(archivos.items())}}
    firma=clave_privada.sign(_DOMINIO+_canon(manifiesto))
    datos=_canon({"manifiesto":manifiesto,"firma":_b64(firma),
                 "contenido":{n:_b64(b) for n,b in sorted(archivos.items())}})+b"\n"
    if len(datos)>_MAX_PAQUETE:
        _error("Paquete demasiado grande.")
    return datos


def verificar_paquete(datos, clave_publica):
    """Comprueba firma, inventario completo, hashes, tamaños y esquema JSON."""
    clave_id=huella_clave(clave_publica)
    if not isinstance(datos,bytes) or not 1<=len(datos)<=_MAX_PAQUETE:
        _error("Tamaño de paquete no permitido.")
    try:
        obj=json.loads(datos.decode("utf-8"),object_pairs_hook=_sin_duplicados)
    except (UnicodeError,json.JSONDecodeError,RecursionError) as e:
        raise PaqueteSalarialInvalido("Paquete JSON inválido.") from e
    if not isinstance(obj,dict) or set(obj)!={"manifiesto","firma","contenido"}:
        _error("Formato de paquete no reconocido.")
    m=obj["manifiesto"]
    if (not isinstance(m,dict)
            or set(m)!={"esquema","version","publicado","clave_id","archivos"}
            or type(m["esquema"]) is not int or m["esquema"]!=1):
        _error("Manifiesto no reconocido.")
    version=_version(m["version"])
    publicado=_fecha(m["publicado"])
    if m["clave_id"]!=clave_id:
        _error("El paquete no pertenece a la clave de confianza.")
    inventario=m["archivos"]
    contenido=obj["contenido"]
    if (not isinstance(inventario,dict) or not isinstance(contenido,dict)
            or not 1<=len(inventario)<=_MAX_ARCHIVOS
            or set(inventario)!=set(contenido)):
        _error("Inventario de archivos incompleto o no válido.")
    total=0
    for nombre,meta in inventario.items():
        if not _NOMBRE.fullmatch(nombre):
            _error("Nombre de catálogo no permitido.")
        if (not isinstance(meta,dict) or set(meta)!={"bytes","sha256"}
                or type(meta["bytes"]) is not int or not 1<=meta["bytes"]<=_MAX_ARCHIVO
                or not isinstance(meta["sha256"],str) or not _HEX.fullmatch(meta["sha256"])):
            _error("Metadatos de archivo inválidos.")
        total+=meta["bytes"]
    if total>_MAX_TOTAL:
        _error("Contenido total demasiado grande.")
    firma=_decodificar(obj["firma"],64)
    if len(firma)!=64:
        _error("Longitud de firma incorrecta.")
    try:
        clave_publica.verify(firma,_DOMINIO+_canon(m))
    except InvalidSignature as e:
        raise PaqueteSalarialInvalido("Firma digital no válida.") from e
    archivos={}
    for nombre,meta in inventario.items():
        b=_decodificar(contenido[nombre],meta["bytes"])
        if len(b)!=meta["bytes"] or _hash(b)!=meta["sha256"]:
            _error("Integridad de archivo incorrecta: "+nombre)
        archivos[nombre]=b
    n=_validar_archivos(archivos)
    return PaqueteVerificado(version,publicado,clave_id,
                             tuple(sorted(archivos.items())),n,_hash(datos))


def leer_paquete(ruta, clave_publica):
    with Path(ruta).open("rb") as f:
        return verificar_paquete(f.read(_MAX_PAQUETE+1),clave_publica)
