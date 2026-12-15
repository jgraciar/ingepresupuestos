# SPDX-License-Identifier: GPL-3.0-or-later
"""Pruebas de descarga sin red ni credenciales de producción."""
import io
import json

import pytest
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

from core import descarga_salarial as D
from core.paquetes_salariales import crear_paquete, PaqueteSalarialInvalido


@pytest.mark.parametrize("url",["http://example.org/a","https://u:p@example.org/a",
    "https://example.org:444/a","https://example.org/a#x","https://example.org/a\nb",
    "file:///tmp/paquete.json",""])
def test_origen_rechazado(url):
    with pytest.raises(PaqueteSalarialInvalido):
        D._origen(url)


def test_configuracion_explicita(tmp_path):
    assert D.origen_configurado(tmp_path) is None
    p=tmp_path/"origen.txt"
    p.write_text("https://example.org/actualizaciones/ultimo.json\n",encoding="utf-8")
    assert D.origen_configurado(tmp_path)=="https://example.org/actualizaciones/ultimo.json"
    with pytest.raises(PaqueteSalarialInvalido):
        D._MismoOrigen("example.org").redirect_request(None,None,302,"",{},"https://otro.example.org/a")


def test_descarga_verificada_y_limites(monkeypatch):
    clave=Ed25519PrivateKey.generate()
    d={"esquema":1,"provincia":"Provincia de prueba","codigo_provincia":"41",
       "convenio":"41000915011982","sector":"Sector de prueba",
       "publicacion":"2026-03-01","fuente":"https://example.org/tabla",
       "referencia":"Ensayo","notas":"Caso sintético, no oficial.",
       "filas":[{"id":"41-2026-Ensayo","ejercicio":2026,"categoria":"Ensayo","base":"1000.00"}]}
    paquete=crear_paquete({"ensayo.json":json.dumps(d).encode()},1,"2026-03-02",clave)
    class Respuesta(io.BytesIO):
        def __init__(self,datos,longitud):
            super().__init__(datos)
            self.headers={} if longitud is None else {"Content-Length":str(longitud)}
    class Abridor:
        def __init__(self,datos,longitud):
            self.datos=datos
            self.longitud=longitud
        def open(self,req,timeout):
            assert req.full_url=="https://example.org/ultimo.json"
            assert timeout==15
            return Respuesta(self.datos,self.longitud)
    def simular(datos,longitud=None):
        monkeypatch.setattr(D,"build_opener",lambda *a:Abridor(datos,longitud))
    simular(paquete,len(paquete))
    datos,p=D.descargar_paquete("https://example.org/ultimo.json",clave.public_key())
    assert datos==paquete and p.version==1
    with pytest.raises(PaqueteSalarialInvalido):
        D.descargar_paquete("https://example.org/ultimo.json",Ed25519PrivateKey.generate().public_key())
    simular(paquete,16*1024*1024+1)
    with pytest.raises(PaqueteSalarialInvalido,match="Tamaño"):
        D.descargar_paquete("https://example.org/ultimo.json",clave.public_key())
    monkeypatch.setattr(D,"_MAX",32)
    simular(b"x"*33)
    with pytest.raises(PaqueteSalarialInvalido,match="Tamaño"):
        D.descargar_paquete("https://example.org/ultimo.json",clave.public_key())
