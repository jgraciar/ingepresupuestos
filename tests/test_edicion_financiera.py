# SPDX-License-Identifier: GPL-3.0-or-later
import os
from datetime import date
from decimal import Decimal as D
from types import SimpleNamespace
import pytest
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
from PySide6.QtWidgets import QApplication
from views.escenarios_financieros_dialog import EditorFinancieroDialog
from core.tesoreria_obra import Flujo, CLASES
from core.financiacion_obra import LineaCredito

@pytest.mark.parametrize("duplicar", [False, True])
@pytest.mark.parametrize("credito", [False, True])
def test_recuperar_entradas_tesoreria(duplicar, credito):
    app = QApplication.instance() or QApplication([])
    inicio = date(2026, 1, 1)
    entradas = dict(flujos=(Flujo(inicio, CLASES[2], D("12.345"), "Pago"),),
                    fecha_base=inicio, saldo_inicial=D("50.123"),
                    tasa_anual=D("0.045"), decimales=3,
                    linea=LineaCredito(D("100"), D(".06"), D("1"), date(2026, 2, 1)) if credito else None)
    v = SimpleNamespace(clase="tesoreria", proyecto_id=1, nombre="Original", entradas=entradas)
    dlg = EditorFinancieroDialog(1, SimpleNamespace(es_invitado=False), "tesoreria")
    try:
        dlg.cargar_version(v, duplicar)
        assert dlg.entradas() == entradas
        assert dlg.nombre.text() == ("" if duplicar else "Original")
        dlg.mov.item(0, 2).setText("20.123")
        assert dlg.entradas()["flujos"][0].importe == D("20.123")
        assert entradas["flujos"][0].importe == D("12.345")
    finally:
        dlg.close()


@pytest.mark.parametrize("decimales", [2, 3, 4, 6])
def test_precision_activa_nuevo_escenario(monkeypatch, decimales):
    app = QApplication.instance() or QApplication([])
    monkeypatch.setattr("views.escenarios_financieros_dialog.get_decimales_ppto", lambda: decimales)
    dlg = EditorFinancieroDialog(1, SimpleNamespace(es_invitado=False), "tesoreria")
    try:
        dlg.mov.item(0, 2).setText("12.345678")
        assert dlg.entradas()["decimales"] == decimales
    finally:
        dlg.close()
