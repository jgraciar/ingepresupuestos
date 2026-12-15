# SPDX-License-Identifier: GPL-3.0-or-later
"""Pruebas con claves efímeras y datos sintéticos, sin claves de producción."""
import base64
import hashlib
import json

import pytest
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

from core.paquetes_salariales import (
    crear_paquete, verificar_paquete, leer_paquete, huella_clave,
    PaqueteSalarialInvalido)


def catalogo(clave="41-2026-Ensayo"):
    datos={"esquema":1,"provincia":"Provincia de prueba",
           "codigo_provincia":"41","convenio":"41000915011982",
           "sector":"Sector de prueba","publicacion":"2026-03-01",
           "fuente":"https://example.org/tabla","referencia":"Prueba sintética",
           "notas":"No es una tabla oficial.",
           "filas":[{"id":clave,"ejercicio":2026,"categoria":"Nivel de prueba",
                     "base":"1000.00","efectos_desde":"2026-01-01"}]}
    return json.dumps(datos,ensure_ascii=False).encode("utf-8")


@pytest.fixture
def paquete():
    clave=Ed25519PrivateKey.generate()
    archivos={"prueba.json":catalogo()}
    datos=crear_paquete(archivos,1,"2026-03-02",clave)
    return clave,archivos,datos


def test_verificacion_y_lectura(paquete,tmp_path):
    clave,archivos,datos=paquete
    ver=verificar_paquete(datos,clave.public_key())
    assert ver.version==1 and ver.publicado=="2026-03-02"
    assert ver.referencias==1 and dict(ver.archivos)==archivos
    assert ver.clave_id==huella_clave(clave.public_key())
    assert ver.sha256==hashlib.sha256(datos).hexdigest()
    assert crear_paquete(archivos,1,"2026-03-02",clave)==datos
    p=tmp_path/"paquete.json"
    p.write_bytes(datos)
    assert leer_paquete(p,clave.public_key())==ver


def test_clave_no_confiable(paquete):
    _,_,datos=paquete
    otra=Ed25519PrivateKey.generate()
    with pytest.raises(PaqueteSalarialInvalido,match="clave de confianza"):
        verificar_paquete(datos,otra.public_key())


@pytest.mark.parametrize("campo",["version","fecha","firma","contenido","inventario","extra","ruta"])
def test_manipulacion(paquete,campo):
    clave,archivos,datos=paquete
    obj=json.loads(datos)
    if campo=="version":
        obj["manifiesto"]["version"]=2
    elif campo=="fecha":
        obj["manifiesto"]["publicado"]="2026-03-03"
    elif campo=="firma":
        obj["firma"]=base64.b64encode(bytes(64)).decode()
    elif campo=="contenido":
        mod=archivos["prueba.json"].replace(b"1000.00",b"2000.00")
        obj["contenido"]["prueba.json"]=base64.b64encode(mod).decode()
    elif campo=="inventario":
        obj["contenido"].clear()
    elif campo=="extra":
        obj["clave_publica"]="No se admite una clave adjunta."
    elif campo=="ruta":
        obj["manifiesto"]["archivos"]["../prueba.json"]=obj["manifiesto"]["archivos"].pop("prueba.json")
        obj["contenido"]["../prueba.json"]=obj["contenido"].pop("prueba.json")
    with pytest.raises(PaqueteSalarialInvalido):
        verificar_paquete(json.dumps(obj).encode(),clave.public_key())


@pytest.mark.parametrize("archivos",[
    {"../escape.json":b"{}"}, {"mal.json":b"{}"}, {"a.json":b"[]"},
    {"a.json":catalogo(),"b.json":catalogo()},
    {"A.JSON":catalogo()}, {"a.json":b""}, {},
])
def test_rechazar_paquetes_invalidos_al_crear(archivos):
    with pytest.raises(PaqueteSalarialInvalido):
        crear_paquete(archivos,1,"2026-03-02",Ed25519PrivateKey.generate())


@pytest.mark.parametrize("version",[0,-1,True,"1",2**31])
def test_version_invalida(version):
    with pytest.raises(PaqueteSalarialInvalido):
        crear_paquete({"a.json":catalogo()},version,"2026-03-02",Ed25519PrivateKey.generate())


def test_json_duplicado_y_tamano(paquete):
    clave,_,_=paquete
    with pytest.raises(PaqueteSalarialInvalido,match="Clave repetida"):
        verificar_paquete(b'{"manifiesto":{},"manifiesto":{}}',clave.public_key())
    with pytest.raises(PaqueteSalarialInvalido,match="Tamaño"):
        verificar_paquete(b"x"*(16*1024*1024+1),clave.public_key())
