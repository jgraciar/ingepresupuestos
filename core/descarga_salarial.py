# SPDX-License-Identifier: GPL-3.0-or-later
"""Descarga explícita de un paquete desde el origen configurado localmente.

No hay origen predeterminado hasta que exista un canal oficial. No se
envían datos del presupuesto, credenciales ni identificadores de usuario.
La respuesta no se activa: se verifica primero con la clave local.
"""
from pathlib import Path
import time
from urllib.parse import urlsplit
from urllib.request import build_opener, HTTPRedirectHandler, Request

from core.paquetes_salariales import verificar_paquete, PaqueteSalarialInvalido

_MAX = 16 * 1024 * 1024


def _origen(url):
    try:
        u=urlsplit(url)
        if (not isinstance(url,str) or len(url)>2048 or any(ord(c)<33 for c in url)
                or u.scheme!="https" or not u.hostname or u.username or u.password
                or u.port not in (None,443) or u.fragment):
            raise ValueError()
        return u.hostname
    except (ValueError,TypeError,AttributeError) as e:
        raise PaqueteSalarialInvalido("Origen HTTPS inválido.") from e


def origen_configurado(raiz):
    ruta=Path(raiz)/"origen.txt"
    if not ruta.exists():
        return None
    with ruta.open("rb") as f:
        raw=f.read(4097)
    if len(raw)>4096:
        raise PaqueteSalarialInvalido("Configuración de origen demasiado grande.")
    url=raw.decode("utf-8").strip()
    _origen(url)
    return url


class _MismoOrigen(HTTPRedirectHandler):
    def __init__(self,host):
        self.host=host

    def redirect_request(self,req,fp,code,msg,headers,newurl):
        if _origen(newurl)!=self.host:
            raise PaqueteSalarialInvalido("Redirección a otro origen no autorizada.")
        return super().redirect_request(req,fp,code,msg,headers,newurl)


def descargar_paquete(url, clave_publica):
    """Descarga acotada y verifica el paquete antes de devolver sus bytes."""
    host=_origen(url)
    req=Request(url,headers={"Accept":"application/json, application/octet-stream",
                             "Accept-Encoding":"identity","User-Agent":"IngePresupuestos/actualizador-salarial"})
    limite=time.monotonic()+60
    partes=[]
    total=0
    with build_opener(_MismoOrigen(host)).open(req,timeout=15) as respuesta:
        longitud=respuesta.headers.get("Content-Length")
        if longitud is not None and (not longitud.isdecimal() or int(longitud)>_MAX):
            raise PaqueteSalarialInvalido("Tamaño de descarga no permitido.")
        while True:
            if time.monotonic()>limite:
                raise PaqueteSalarialInvalido("Tiempo de descarga agotado.")
            bloque=respuesta.read(min(65536,_MAX-total+1))
            if not bloque:
                break
            total+=len(bloque)
            if total>_MAX:
                raise PaqueteSalarialInvalido("Tamaño de descarga no permitido.")
            partes.append(bloque)
    datos=b"".join(partes)
    return datos,verificar_paquete(datos,clave_publica)
