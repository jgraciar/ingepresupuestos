# SPDX-License-Identifier: GPL-3.0-or-later
"""Pruebas del complemento Informes de España."""
import importlib.util
import json
from pathlib import Path
from types import SimpleNamespace

import pytest

from core.complementos import esquema
from ingepresupuestos import api

CARPETA = Path(__file__).resolve().parents[1] / "complementos" / "informes-espana"


@pytest.fixture
def modulo():
    spec = importlib.util.spec_from_file_location("informes_espana", CARPETA / "complemento.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def presupuesto():
    return SimpleNamespace(
        nombre="Obra de prueba", moneda=api.Moneda("Euro", "€", ".", ","),
        decimales=2, decimales_metrado=3,
        insumos=(
            api.InsumoTotal(1, "M1", "Material A", "MAT", "m", 2.0, 3.0, 6.0),
            api.InsumoTotal(2, "M2", "Material B", "MAT", "ud", 1.0, 2.0, 2.0),
            api.InsumoTotal(3, "O1", "Oficial", "MO", "h", 20.0, 2.0, 40.0),
            api.InsumoTotal(4, "E1", "Equipo", "EQ", "h", 10.0, 3.0, 30.0),
            api.InsumoTotal(5, "S1", "Servicio", "SC", "ud", 5.0, 1.0, 5.0),
        ))


def test_manifiesto_valido():
    m = json.loads((CARPETA / "complemento.json").read_text(encoding="utf-8"))
    esquema.validar(m)


def test_cuatro_cuadros_sin_mezclar_naturalezas(modulo):
    app = api.Aplicacion("informes-espana")
    modulo.registrar(app)
    assert len(app._registros) == 4
    p = presupuesto()
    esperados = [(["M1", "M2"], 8.0), (["O1"], 40.0),
                 (["E1"], 30.0), (["S1"], 5.0)]
    for registro, (codigos, total) in zip(app._registros, esperados):
        doc = registro.funcion(p)
        assert registro.extra["formatos"] == ("pdf", "xlsx")
        assert doc.titulo == registro.titulo
        tabla = doc.bloques[1]
        assert [f[0] for f in tabla.filas[:-1]] == codigos
        assert tabla.filas[-1].celdas[-1] == total
        assert tabla.filas[-1].estilo == "subtotal"


def test_cuadro_vacio(modulo):
    p = presupuesto()
    p.insumos = ()
    doc = modulo.cuadro(p, "MAT", "Cuadro de materiales")
    assert len(doc.bloques) == 1
    assert isinstance(doc.bloques[0], api.Parrafo)


def test_importe_procede_del_calculo_original(modulo):
    p = presupuesto()
    p.insumos = (api.InsumoTotal(1, "M1", "A", "MAT", "m", 1.234, 2.345, 2.90),)
    doc = modulo.cuadro(p, "MAT", "Cuadro de materiales")
    assert doc.bloques[1].filas[0][-1] == 2.90
