#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Detectar novedades de REGCON. No modifica catálogos ni presupuestos.

Consulta la primera página pública por código. No es una API oficial.
La salida distingue altas, bajas de la ventana visible y errores; no
interpreta la vigencia legal ni descarga anexos. Contrastarla con los BOP.
"""
import argparse
from collections import Counter
from datetime import datetime, timezone
from html.parser import HTMLParser
import json
from pathlib import Path
import re
import sys
import time
from urllib.error import URLError
from urllib.parse import urlsplit
from urllib.request import Request, build_opener, HTTPRedirectHandler

_HOST = "expinterweb.mites.gob.es"
_URL = "https://" + _HOST + "/regcon/pub/consultaCodigoMapas?convenioMapa="
_MAX = 4 * 1024 * 1024
_CODIGOS = (
    "99005585011900", "03000795011982", "46000035011982", "12000525011973",
    "30000345011981", "04000145011982", "11000735011981", "14000365011981",
    "18000115011982", "21000205011982", "23000375011982", "29000095011982",
    "41000915011982",
)
_CAMPOS = ("codigo","denominacion","tramite","autoridad","publicacion",
           "vigencia_desde","vigencia_hasta")


def _codigo(codigo):
    if not isinstance(codigo,str) or not re.fullmatch(r"[0-9]{14}",codigo):
        raise ValueError("Código REGCON inválido.")
    return codigo


class _Tabla(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.filas=[]
        self.fila=None
        self.celda=None

    def handle_starttag(self, tag, attrs):
        if tag=="tr":
            self.fila=[]
            self.celda=None
        elif tag in ("td","th") and self.fila is not None:
            self.celda=[]
        elif tag=="br" and self.celda is not None:
            self.celda.append(" ")

    def handle_data(self, data):
        if self.celda is not None:
            self.celda.append(data)

    def handle_endtag(self, tag):
        if tag in ("td","th") and self.fila is not None and self.celda is not None:
            self.fila.append(" ".join("".join(self.celda).split()))
            self.celda=None
        elif tag=="tr" and self.fila is not None:
            self.filas.append(self.fila)
            self.fila=None
            self.celda=None


def _fecha(s, opcional=False):
    if opcional and not s:
        return None
    return datetime.strptime(s,"%d/%m/%Y").date().isoformat()


def leer_tramites(html, codigo):
    """Extrae únicamente filas del código esperado; una respuesta vacía es error."""
    _codigo(codigo)
    p=_Tabla()
    p.feed(html)
    filas=[]
    for c in p.filas:
        if not c or c[0]!=codigo:
            continue
        if len(c)<7 or not c[1] or not c[2] or not c[3]:
            raise ValueError("Formato REGCON no reconocido.")
        fila=dict(zip(_CAMPOS,c[:7]))
        fila["publicacion"]=_fecha(c[4])
        fila["vigencia_desde"]=_fecha(c[5],True)
        fila["vigencia_hasta"]=_fecha(c[6],True)
        filas.append(fila)
    if not filas:
        raise ValueError("No se encontraron trámites; revisar el acceso o formato.")
    return filas


class _SoloRegistro(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        u=urlsplit(newurl)
        if (u.scheme!="https" or u.hostname!=_HOST
                or u.username or u.password or u.port not in (None,443)):
            raise ValueError("Redirección externa rechazada.")
        return super().redirect_request(req,fp,code,msg,headers,newurl)


def consultar(codigo):
    url=_URL+_codigo(codigo)
    req=Request(url,headers={"User-Agent":"IngePresupuestos/consulta-regcon (consulta de convenios)",
                             "Accept":"text/html","Accept-Language":"es"})
    with build_opener(_SoloRegistro()).open(req,timeout=25) as respuesta:
        if respuesta.headers.get_content_type()!="text/html":
            raise ValueError("La respuesta no es HTML.")
        datos=respuesta.read(_MAX+1)
        if len(datos)>_MAX:
            raise ValueError("Respuesta REGCON demasiado grande.")
        html=datos.decode(respuesta.headers.get_content_charset() or "utf-8")
    return leer_tramites(html,codigo)


def _identidad(fila):
    return tuple(fila[k] for k in _CAMPOS)


def comparar(antes, ahora):
    """Conserva multiplicidades; una baja visible no equivale a derogación."""
    a=Counter(map(_identidad,antes))
    b=Counter(map(_identidad,ahora))
    def reconstruir(c):
        return [dict(zip(_CAMPOS,k)) for k,n in c.items() for _ in range(n)]
    return {"nuevas":reconstruir(b-a),"ya_no_visibles":reconstruir(a-b),
            "sin_ancla_comun":bool(a) and not bool(a&b)}


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--codigo",action="append",help="Repetible; por defecto, convenios del catálogo actual.")
    parser.add_argument("--anterior",type=Path,help="Captura previa, conservada por separado.")
    parser.add_argument("--salida",type=Path,required=True,help="Nueva captura JSON; no se sobrescribe.")
    args=parser.parse_args()
    codigos=tuple(dict.fromkeys(args.codigo or _CODIGOS))
    for c in codigos:
        _codigo(c)
    anterior={}
    if args.anterior:
        anterior=json.loads(args.anterior.read_text(encoding="utf-8"))["consultas"]
    if args.salida.exists():
        parser.error("La salida ya existe; use una ruta nueva.")
    consultas={}
    for i,c in enumerate(codigos):
        if i:
            time.sleep(1)
        try:
            filas=consultar(c)
            previo=anterior.get(c,{})
            consultas[c]={"fuente":_URL+c,"filas":filas,
                         "estado":"consultado","ventana":"primera página",
                         "comparacion":comparar(previo["filas"],filas)
                            if previo.get("estado")=="consultado" else None}
        except (URLError,OSError,ValueError,UnicodeError,LookupError) as e:
            consultas[c]={"fuente":_URL+c,"estado":"error","error":str(e)}
    informe={"esquema":1,"consulta_utc":datetime.now(timezone.utc).isoformat(),
             "aviso":"Solo detección registral. Contrastar boletines, anexos y posibles correcciones no registradas.",
             "consultas":consultas}
    with args.salida.open("x",encoding="utf-8") as f:
        json.dump(informe,f,ensure_ascii=False,indent=2)
        f.write("\n")
    return 1 if any(x["estado"]=="error" for x in consultas.values()) else 0


if __name__=="__main__":
    sys.exit(main())
