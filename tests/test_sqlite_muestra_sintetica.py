# SPDX-License-Identifier: GPL-3.0-or-later
"""Regression with generated SQLite data; no private source files."""
import sqlite3
import pytest
from core.delphin_sqlite_importer import import_delphin_sqlite, listar_proyectos_delphin

@pytest.fixture
def muestra(tmp_path):
    p = tmp_path / "obra.sqlite"
    with sqlite3.connect(p) as c:
        c.executescript("""
        CREATE TABLE proyecto(id_proyecto TEXT, nombre_proyecto TEXT, fecha_proyecto TEXT, id_ubicacion TEXT);
        CREATE TABLE presupuesto(id_presupuesto TEXT, id_proyecto TEXT, nombre_presupuesto TEXT, costo_directo REAL, total_presupuesto REAL, porcentaje_gasto REAL, porcentaje_utilidad REAL, porcentaje_igv REAL);
        CREATE TABLE tipo_costo(id_tipocosto TEXT, descripcion_tipocosto TEXT);
        CREATE TABLE unidad(id_unidad TEXT, descripcion_unidad TEXT, abreviatura_unidad TEXT);
        CREATE TABLE costo_unitario(id_costounitario TEXT, id_presupuesto TEXT, id_costopadre TEXT, posicion_costo INTEGER, numeracion_costo TEXT, id_unidad TEXT, descripcion_costo TEXT, cantidad_metrado REAL, cantidad REAL, costo_unitario REAL, productividad REAL);
        CREATE TABLE subtotal_costounitario(id_subtotal TEXT, id_tipocosto TEXT, id_costounitario TEXT, id_composicionpadre TEXT);
        CREATE TABLE composicion_costounitario(id_subtotal TEXT, posicion_composicion INTEGER, id_unidad TEXT, codigo_clase TEXT, codigo_subclase TEXT, codigo_listaprecio TEXT, id_listaprecio TEXT, descripcion_composicion TEXT, costo_composicion REAL, cantidad_composicion REAL, personal_base REAL);
        CREATE TABLE metrado(id_costounitario TEXT, descripcion_metrado TEXT, unidades REAL, cantidadxunidad REAL, largo REAL, ancho REAL, alto REAL, parcial_metrado REAL, posicion INTEGER);
        INSERT INTO proyecto VALUES ('P0','Plantilla','2026-01-01',''),('P1','Obra sintética','2026-01-01','');
        INSERT INTO presupuesto VALUES ('B0','P0','Vacío',0,0,0,0,0),('B1','P1','Estructuras',60,60,0,0,0),('B2','P1','Instalaciones',40,40,0,0,0);
        INSERT INTO tipo_costo VALUES ('M','MATERIALES');
        INSERT INTO unidad VALUES ('U','ud','ud');
        INSERT INTO costo_unitario VALUES
        ('T1','B1',NULL,1,'1','','Capítulo 1',0,0,0,1),
        ('L1','B1','T1',1,'1.1','U','Partida 1',3,3,20,1),
        ('T2','B2',NULL,2,'2','','Capítulo 2',0,0,0,1),
        ('L2','B2','T2',1,'2.1','U','Partida 2',2,2,20,1);
        INSERT INTO subtotal_costounitario VALUES ('S1','M','L1',''),('S2','M','L2',NULL),('S3','M','L1','interno');
        INSERT INTO composicion_costounitario VALUES
        ('S1',1,'U','01','001','0001','R1','Material',10,2,0),
        ('S2',1,'U','01','001','0001','R1','Material',10,2,0),
        ('S3',1,'U','01','001','0002','R2','Interno',10,2,0);
        INSERT INTO metrado VALUES ('L1','Medición 1',1,1,3,1,1,3,1),('L2','Medición 2',1,1,2,1,1,2,1);
        """)
    return str(p)

def test_plantilla_y_listado(muestra):
    assert import_delphin_sqlite(muestra)[1] == []
    assert sum(p["cd"] for p in listar_proyectos_delphin(muestra)) == 100

@pytest.mark.parametrize("presupuesto,total,n,subs", [
    (None,100,2,{"Estructuras","Instalaciones"}),
    ("B1",60,1,set()), ("B2",40,1,set())])
def test_importacion_y_conciliacion(muestra,presupuesto,total,n,subs):
    info, partidas, acus, recursos, mediciones = import_delphin_sqlite(muestra,"P1",presupuesto)
    hojas = [p for p in partidas if not p["es_titulo"]]
    assert len(hojas) == len(acus) == n
    assert len(partidas) == 2*n
    assert {p["sub_ref"] for p in partidas if p.get("sub_ref")} == subs
    assert info["sub_presupuesto"] == ({None:"","B1":"Estructuras","B2":"Instalaciones"}[presupuesto])
    assert len(recursos) == 1
    assert sum(p["metrado"]*p["precio_unitario"] for p in hojas) == total
    for p in hojas:
        assert p["nivel"] == 2
        assert sum(i["cantidad"]*i["precio"] for i in acus[p["item"]]["items"]) == p["precio_unitario"]
        assert sum(m["parcial"] for m in mediciones[p["item"]]) == p["metrado"]
