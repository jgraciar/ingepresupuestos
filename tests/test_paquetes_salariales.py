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


def catalogo_correccion():
    d=json.loads(catalogo("41-2026-Ensayo-r2"))
    d["publicacion"]="2026-05-01"
    d["filas"][0].update(sustituye="41-2026-Ensayo",base="1050.00")
    return json.dumps(d,ensure_ascii=False).encode("utf-8")


def test_instalar_actualizar_restaurar_sin_perder_versiones(paquete,tmp_path):
    from datetime import date
    from core.almacen_salarial import AlmacenSalarial
    from core.catalogo_salarial_datos import CatalogoVersionado
    clave,archivos,datos=paquete
    base=CatalogoVersionado(())
    a=AlmacenSalarial(tmp_path,clave.public_key())
    assert a.activo() is None and a.catalogo(base)==base
    p1=a.instalar(datos,base)
    assert a.activo()==p1 and len(a.catalogo(base).versiones)==1
    archivos2={**archivos,"correccion.json":catalogo_correccion()}
    datos2=crear_paquete(archivos2,2,"2026-05-02",clave)
    p2=a.instalar(datos2,base)
    assert a.activo()==p2 and len(a.catalogo(base).versiones)==2
    assert a.catalogo(base).anuales(date(2026,6,1))[0][0]=="41-2026-Ensayo-r2"
    assert [p.version for p in a.versiones()]==[1,2]
    assert a.restaurar(1,base)==p1
    assert a.catalogo(base).anuales(date(2026,6,1))[0][0]=="41-2026-Ensayo"
    with pytest.raises(PaqueteSalarialInvalido,match="Versión no superior"):
        a.instalar(datos2,base)
    assert a.restaurar(2,base)==p2
    assert (tmp_path/"versiones"/f"v1-{p1.sha256}.json").read_bytes()==datos
    assert (tmp_path/"versiones"/f"v2-{p2.sha256}.json").read_bytes()==datos2


def test_rechazar_perdida_del_historial_y_cadena_huerfana(paquete,tmp_path):
    from core.almacen_salarial import AlmacenSalarial
    from core.catalogo_salarial_datos import CatalogoVersionado, CatalogoSalarialInvalido
    clave,archivos,datos=paquete
    base=CatalogoVersionado(())
    a=AlmacenSalarial(tmp_path,clave.public_key())
    original=a.instalar(datos,base)
    nuevo=crear_paquete({"otro.json":catalogo("41-2026-Otro")},
                        2,"2026-05-02",clave)
    # El contenido es firmado y estructuralmente válido, pero omite el anterior.
    with pytest.raises(PaqueteSalarialInvalido,match="no conserva"):
        a.instalar(nuevo,base)
    huerfano=json.loads(catalogo_correccion())
    huerfano["filas"][0]["sustituye"]="41-2026-NoExiste"
    invalido=crear_paquete({**archivos,"correccion.json":json.dumps(huerfano).encode()},
                           2,"2026-05-02",clave)
    with pytest.raises(CatalogoSalarialInvalido,match="inexistente"):
        a.instalar(invalido,base)
    assert a.activo()==original and len(a.versiones())==1


def test_manipulacion_almacen_se_rechaza(paquete,tmp_path):
    from core.almacen_salarial import AlmacenSalarial
    from core.catalogo_salarial_datos import CatalogoVersionado
    clave,_,datos=paquete
    a=AlmacenSalarial(tmp_path,clave.public_key())
    base=CatalogoVersionado(())
    p=a.instalar(datos,base)
    ruta=tmp_path/"versiones"/f"v1-{p.sha256}.json"
    ruta.write_bytes(datos+b" ")
    # La firma del manifiesto sigue siendo válida, pero cambia el hash
    # de la envoltura archivada: el nombre deja de coincidir.
    with pytest.raises(PaqueteSalarialInvalido,match="huella"):
        a.catalogo(base)


def test_integracion_con_catalogo_distribuido(tmp_path,monkeypatch):
    from datetime import date
    from cryptography.hazmat.primitives import serialization
    from core import config
    from core.almacen_salarial import abrir_almacen_local
    from core.salarios_territoriales import catalogo_territorial_versionado
    monkeypatch.setattr(config,"USER_DATA_DIR",tmp_path)
    base=catalogo_territorial_versionado(incluir_paquete=False)
    assert len(base.versiones)==363
    raiz=tmp_path/"salarios_paquetes"
    raiz.mkdir()
    clave=Ed25519PrivateKey.generate()
    (raiz/"clave-publica.pem").write_bytes(clave.public_key().public_bytes(
        serialization.Encoding.PEM,serialization.PublicFormat.SubjectPublicKeyInfo))
    a=abrir_almacen_local(raiz)
    # Paquete sintético que corrige solo la referencia de prueba.
    d=json.loads(catalogo())
    d.update(provincia="Alicante",codigo_provincia="03",
             convenio="03000795011982",sector="Construcción y obras públicas",
             publicacion="2026-11-01")
    d["filas"][0].update(id="03-2026-Diario-V-ensayo",categoria="Nivel V / Diario",
                          sustituye="03-2026-Diario-V",anual="30000.00")
    datos=crear_paquete({"ensayo.json":json.dumps(d).encode()},1,"2026-11-02",clave)
    a.instalar(datos,base)
    c=catalogo_territorial_versionado()
    assert len(c.versiones)==364
    ids={r[0] for r in c.anuales(date(2026,12,1))}
    assert "03-2026-Diario-V" not in ids and "03-2026-Diario-V-ensayo" in ids
    assert len(catalogo_territorial_versionado(incluir_paquete=False).versiones)==363
    (raiz/"clave-publica.pem").unlink()
    with pytest.raises(PaqueteSalarialInvalido,match="clave pública"):
        catalogo_territorial_versionado()
