# SPDX-License-Identifier: GPL-3.0-or-later
"""Casos sintéticos: no son referencias retributivas publicadas."""
from datetime import date
import json
from decimal import Decimal
import pytest
from core.catalogo_salarial_datos import (
    cargar_catalogo_versionado, leer_versiones_salariales, CatalogoSalarialInvalido)


def crear(tmp_path, nombre, clave, *, publicacion="2026-01-15",
          efectos="2026-01-01", sustituye=None, base="1000.00", categoria="Nivel V"):
    fila={"id":clave,"ejercicio":2026,"categoria":categoria,
          "base":base,"anual":"15000.00"}
    if efectos is not None:
        fila["efectos_desde"]=efectos
    if sustituye is not None:
        fila["sustituye"]=sustituye
    d={"esquema":1,"provincia":"Provincia de prueba","codigo_provincia":"41",
       "convenio":"41000915011982","sector":"Sector de prueba",
       "publicacion":publicacion,"fuente":"https://example.org/tabla",
       "referencia":"Caso sintético","notas":"No es una tabla oficial.","filas":[fila]}
    p=tmp_path/nombre
    p.write_text(json.dumps(d),encoding="utf-8")
    return p


def test_correccion_retroactiva_conserva_historial(tmp_path):
    a="41-2026-A"
    b="41-2026-B"
    crear(tmp_path,"z-original.json",a)
    crear(tmp_path,"a-correccion.json",b,publicacion="2026-07-01",sustituye=a,base="1030.00")
    c=cargar_catalogo_versionado((),tmp_path)
    assert len(c.versiones)==2
    assert [r[0] for r in c.anuales(date(2026,6,30))]==[a]
    assert [r[0] for r in c.anuales(date(2026,7,1))]==[b]
    assert c.por_fecha(date(2026,2,1),date(2026,6,30))[0].fila[5]==Decimal("1000")
    assert c.por_fecha(date(2026,2,1),date(2026,7,1))[0].fila[5]==Decimal("1030")


def test_revision_parcial_no_se_anualiza(tmp_path):
    a="41-2026-A"
    b="41-2026-B"
    crear(tmp_path,"original.json",a)
    crear(tmp_path,"correccion.json",b,publicacion="2026-07-01",
          efectos="2026-07-01",sustituye=a)
    c=cargar_catalogo_versionado((),tmp_path)
    assert c.anuales(date(2026,6,30))[0][0]==a
    assert c.anuales(date(2026,7,1))==()
    assert c.por_fecha(date(2026,6,30),date(2026,8,1))[0].fila[0]==a
    assert c.por_fecha(date(2026,7,1),date(2026,8,1))[0].fila[0]==b


def test_fecha_heredada_no_se_inventa(tmp_path):
    crear(tmp_path,"original.json","41-2026-A",efectos=None)
    c=cargar_catalogo_versionado((),tmp_path)
    assert len(c.anuales(date(2026,3,1)))==1
    assert c.por_fecha(date(2026,3,1),date(2026,3,1))==()


@pytest.mark.parametrize("caso",["huerfana","ambito","anterior","paralela","bifurcacion"])
def test_rechazar_cadenas_ambiguas(tmp_path,caso):
    a="41-2026-A"
    crear(tmp_path,"a.json",a)
    kwargs={"publicacion":"2026-07-01","sustituye":a}
    if caso=="huerfana":
        kwargs["sustituye"]="41-2026-X"
    elif caso=="ambito":
        kwargs["categoria"]="Nivel VI"
    elif caso=="anterior":
        kwargs["publicacion"]="2026-01-01"
    elif caso=="paralela":
        kwargs["sustituye"]=None
    crear(tmp_path,"b.json","41-2026-B",**kwargs)
    if caso=="bifurcacion":
        crear(tmp_path,"c.json","41-2026-C",publicacion="2026-08-01",sustituye=a)
    with pytest.raises(CatalogoSalarialInvalido):
        cargar_catalogo_versionado((),tmp_path)


@pytest.mark.parametrize("efectos",[None,"2027-01-01","2026-02-31"])
def test_sustitucion_exige_fecha_valida(tmp_path,efectos):
    p=crear(tmp_path,"b.json","41-2026-B",sustituye="41-2026-A",efectos=efectos)
    with pytest.raises(CatalogoSalarialInvalido):
        leer_versiones_salariales(p)
