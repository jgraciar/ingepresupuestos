# SPDX-License-Identifier: GPL-3.0-or-later
"""Actualizador gráfico: ensayos locales, sin acceso a red."""
import json

import pytest
from PySide6.QtWidgets import QApplication
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

from core import config
from core.complementos import gestor
from core.paquetes_salariales import crear_paquete
from core.almacen_salarial import abrir_almacen_local
from views.actualizador_salarial_dialog import ActualizadorSalarialDialog


@pytest.fixture
def entorno(tmp_path,monkeypatch):
    app=QApplication.instance() or QApplication([])
    monkeypatch.setattr(config,"USER_DATA_DIR",tmp_path)
    monkeypatch.setattr(gestor,"puede_gestionar",lambda:True)
    monkeypatch.setattr(gestor,"modo_seguro",lambda:False)
    raiz=tmp_path/"salarios_paquetes"
    raiz.mkdir()
    clave=Ed25519PrivateKey.generate()
    (raiz/"clave-publica.pem").write_bytes(clave.public_key().public_bytes(
        serialization.Encoding.PEM,serialization.PublicFormat.SubjectPublicKeyInfo))
    d={"esquema":1,"provincia":"Provincia de prueba","codigo_provincia":"41",
       "convenio":"41000915011982","sector":"Sector de prueba",
       "publicacion":"2026-03-01","fuente":"https://example.org/tabla",
       "referencia":"Ensayo","notas":"Caso sintético, no oficial.",
       "filas":[{"id":"41-2027-Ensayo","ejercicio":2027,"categoria":"Ensayo","base":"1000.00"}]}
    archivos={"ensayo.json":json.dumps(d).encode()}
    p1=crear_paquete(archivos,1,"2026-03-02",clave)
    d["publicacion"]="2026-04-01"
    d["filas"][0].update(id="41-2027-Ensayo-r2",sustituye="41-2027-Ensayo",
                       efectos_desde="2027-01-01",base="1050.00")
    p2=crear_paquete({**archivos,"correccion.json":json.dumps(d).encode()},
                     2,"2026-04-02",clave)
    yield raiz,p1,p2


def test_previsualizar_confirmar_y_restaurar(entorno,monkeypatch):
    raiz,p1,p2=entorno
    dlg=ActualizadorSalarialDialog()
    monkeypatch.setattr(dlg,"_mensaje",lambda e,*_:pytest.fail(str(e)))
    try:
        almacen=abrir_almacen_local(raiz)
        assert dlg.btn_local.isEnabled() and not dlg.btn_red.isEnabled()
        assert not dlg.btn_instalar.isEnabled() and almacen.activo() is None
        dlg._previsualizar(p1)
        assert dlg.btn_instalar.isEnabled() and almacen.activo() is None
        monkeypatch.setattr(dlg,"_confirmar",lambda _:False)
        dlg._instalar()
        assert almacen.activo() is None
        monkeypatch.setattr(dlg,"_confirmar",lambda _:True)
        dlg._instalar()
        assert almacen.activo().version==1
        dlg._previsualizar(p2)
        dlg._instalar()
        assert almacen.activo().version==2
        dlg._previsualizar(p1)
        assert not dlg.btn_instalar.isEnabled()
        dlg.versiones.setCurrentIndex(dlg.versiones.findData(1))
        dlg._restaurar()
        assert almacen.activo().version==1
        assert [p.version for p in almacen.versiones()]==[1,2]
    finally:
        dlg.close()


def test_requiere_administrador_y_clave(entorno,monkeypatch):
    raiz,p1,_=entorno
    monkeypatch.setattr(gestor,"puede_gestionar",lambda:False)
    dlg=ActualizadorSalarialDialog()
    try:
        assert not dlg.btn_local.isEnabled() and not dlg.btn_instalar.isEnabled()
        dlg._instalar()
        assert abrir_almacen_local(raiz).activo() is None
    finally:
        dlg.close()
    monkeypatch.setattr(gestor,"puede_gestionar",lambda:True)
    (raiz/"clave-publica.pem").unlink()
    dlg=ActualizadorSalarialDialog()
    try:
        assert not dlg.btn_local.isEnabled() and not dlg.btn_red.isEnabled()
    finally:
        dlg.close()
