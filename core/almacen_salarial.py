# SPDX-License-Identifier: GPL-3.0-or-later
"""Almacén local de paquetes salariales firmados, sin descargas automáticas.

Cada paquete es acumulativo y conserva byte a byte los documentos de datos
de su predecesor. La activación es atómica; la restauración es explícita.
La raíz y la clave pública de confianza son elegidas por el instalador.
"""
from contextlib import contextmanager
import json
import os
from pathlib import Path
import re
from tempfile import NamedTemporaryFile, TemporaryDirectory

from core.catalogo_salarial_datos import (
    CatalogoVersionado, CatalogoSalarialInvalido, leer_versiones_salariales)
from core.paquetes_salariales import (
    PaqueteSalarialInvalido, leer_paquete, verificar_paquete)


_ARCHIVO = re.compile(r"v([1-9][0-9]{0,9})-([a-f0-9]{64})\.json")


def combinar_paquete(base, paquete):
    """Combina un paquete verificado con un catálogo base sin modificarlo."""
    versiones=list(base.versiones)
    with TemporaryDirectory(prefix="inge-salarios-") as temporal:
        for nombre,contenido in paquete.archivos:
            ruta=Path(temporal)/nombre
            ruta.write_bytes(contenido)
            versiones.extend(leer_versiones_salariales(ruta))
    resultado=CatalogoVersionado(tuple(versiones))
    resultado._cadenas()
    return resultado


def _escribir_atomico(ruta, datos):
    temporal=None
    try:
        with NamedTemporaryFile(dir=ruta.parent,prefix=".escritura-",delete=False) as f:
            temporal=Path(f.name)
            f.write(datos)
            f.flush()
            os.fsync(f.fileno())
        os.replace(temporal,ruta)
    finally:
        if temporal is not None:
            temporal.unlink(missing_ok=True)


class AlmacenSalarial:
    def __init__(self, raiz, clave_publica):
        self.raiz=Path(raiz)
        self.clave_publica=clave_publica

    @property
    def _archivos(self):
        return self.raiz/"versiones"

    @property
    def _puntero(self):
        return self.raiz/"activo"

    @contextmanager
    def _bloqueo(self):
        self._archivos.mkdir(parents=True,exist_ok=True)
        candado=self.raiz/".actualizando"
        try:
            candado.mkdir()
        except FileExistsError as e:
            raise PaqueteSalarialInvalido(
                "Otra actualización está abierta o fue interrumpida; revise el almacén.") from e
        try:
            yield
        finally:
            candado.rmdir()

    def _nombre(self,p):
        return f"v{p.version}-{p.sha256}.json"

    def _leer(self,nombre):
        if not isinstance(nombre,str) or not _ARCHIVO.fullmatch(nombre):
            raise PaqueteSalarialInvalido("Identificador de versión inválido.")
        p=leer_paquete(self._archivos/nombre,self.clave_publica)
        if self._nombre(p)!=nombre:
            raise PaqueteSalarialInvalido("La versión archivada no coincide con su huella.")
        return p

    def versiones(self):
        salida=[]
        if self._archivos.exists():
            for ruta in self._archivos.glob("*.json"):
                salida.append(self._leer(ruta.name))
        salida.sort(key=lambda p:p.version)
        if len({p.version for p in salida})!=len(salida):
            raise PaqueteSalarialInvalido("Versiones archivadas contradictorias.")
        return tuple(salida)

    def activo(self):
        if not self._puntero.exists():
            return None
        with self._puntero.open("rb") as f:
            dato=f.read(256)
        try:
            nombre=dato.decode("ascii").strip()
        except UnicodeError as e:
            raise PaqueteSalarialInvalido("Puntero de versión inválido.") from e
        return self._leer(nombre)

    def _activar(self,p):
        _escribir_atomico(self._puntero,(self._nombre(p)+"\n").encode("ascii"))

    def instalar(self,datos,base):
        """Verifica, valida contra la base y activa una versión superior.

        base debe incluir los catálogos distribuidos y las ampliaciones
        locales, pero no el paquete que está activo. El llamante proporciona
        esa base completa para impedir colisiones o sustituciones huérfanas.
        """
        p=verificar_paquete(datos,self.clave_publica)
        combinar_paquete(base,p)
        with self._bloqueo():
            historial=self.versiones()
            vigente=self.activo()
            if vigente is not None and not any(x.sha256==vigente.sha256 for x in historial):
                raise PaqueteSalarialInvalido("La versión activa no está en el historial.")
            if historial:
                ultimo=historial[-1]
                if p.version<=ultimo.version:
                    raise PaqueteSalarialInvalido(
                        "Versión no superior al historial; utilice restaurar para una anterior.")
                if p.publicado<ultimo.publicado:
                    raise PaqueteSalarialInvalido("Fecha de publicación anterior al último paquete.")
                nuevos=dict(p.archivos)
                if any(nuevos.get(n)!=b for n,b in ultimo.archivos):
                    raise PaqueteSalarialInvalido(
                        "El paquete no conserva íntegros los catálogos anteriores.")
            destino=self._archivos/self._nombre(p)
            if destino.exists():
                raise PaqueteSalarialInvalido("El paquete ya existe.")
            _escribir_atomico(destino,datos)
            # Si se interrumpe tras archivar, la versión previa continúa
            # activa y el paquete nuevo se puede activar mediante restaurar.
            self._activar(p)
        return p

    def restaurar(self,version,base):
        """Activación expresa de una versión archivada y aún verificable."""
        with self._bloqueo():
            candidatos=[p for p in self.versiones() if p.version==version]
            if type(version) is not int or len(candidatos)!=1:
                raise PaqueteSalarialInvalido("No existe la versión solicitada.")
            p=candidatos[0]
            combinar_paquete(base,p)
            self._activar(p)
        return p

    def catalogo(self,base):
        p=self.activo()
        return base if p is None else combinar_paquete(base,p)


def abrir_almacen_local(raiz):
    """La clave se provisiona por separado del paquete, nunca por descarga de este."""
    from cryptography.hazmat.primitives import serialization
    from core.paquetes_salariales import huella_clave
    raiz=Path(raiz)
    ruta=raiz/"clave-publica.pem"
    try:
        with ruta.open("rb") as f:
            datos=f.read(65537)
        if len(datos)>65536:
            raise ValueError("Clave pública demasiado grande.")
        clave=serialization.load_pem_public_key(datos)
        huella_clave(clave)
    except (OSError,ValueError,TypeError) as e:
        raise PaqueteSalarialInvalido(
            "No se dispone de una clave pública Ed25519 de confianza válida.") from e
    return AlmacenSalarial(raiz,clave)
