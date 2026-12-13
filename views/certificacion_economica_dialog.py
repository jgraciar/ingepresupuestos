# SPDX-License-Identifier: GPL-3.0-or-later
"""Simulación explícita; no guarda, aprueba ni emite certificaciones."""
from PySide6.QtWidgets import (QDialog, QVBoxLayout, QFormLayout, QLabel, QLineEdit,
    QCheckBox, QPushButton, QTableWidget, QTableWidgetItem, QAbstractItemView,
    QHeaderView)
from PySide6.QtCore import Qt
from core.certificacion_economica import Condiciones, simular_periodo, CertificacionInvalida
from utils.i18n import tr


class CertificacionEconomicaDialog(QDialog):
    def __init__(self, pid, val_id, usuario, parent=None):
        super().__init__(parent)
        self.pid, self.val_id, self.usuario = pid, val_id, usuario
        self.resultado = None
        self.setWindowTitle(tr("Simulación económica de certificación"))
        self.resize(720, 600)
        v = QVBoxLayout(self)
        aviso = QLabel(tr("Solo simulación. Introduzca los porcentajes y el coeficiente del contrato; no se guardan ni se supone aprobación o pago."))
        aviso.setWordWrap(True)
        v.addWidget(aviso)
        form = QFormLayout()
        self.campos = [QLineEdit() for _ in range(4)]
        for etiqueta, campo in zip(("Gastos generales (%)", "Beneficio industrial (%)",
                                    "Coeficiente de adjudicación", "IVA (%)"), self.campos):
            form.addRow(tr(etiqueta), campo)
        v.addLayout(form)
        self.confirmar = QCheckBox(tr("Confirmo que las unidades se valoran a precios de proyecto sin coeficiente de adjudicación."))
        v.addWidget(self.confirmar)
        btn = QPushButton(tr("Calcular simulación"))
        btn.clicked.connect(self.calcular)
        v.addWidget(btn)
        self.estado = QLabel("")
        self.estado.setTextFormat(Qt.TextFormat.PlainText)
        self.estado.setWordWrap(True)
        v.addWidget(self.estado)
        self.tabla = QTableWidget(0, 4)
        self.tabla.setHorizontalHeaderLabels([tr(x) for x in ("Concepto", "Anterior simulado", "Período", "Origen simulado")])
        self.tabla.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.tabla.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        v.addWidget(self.tabla, 1)
        cerrar = QPushButton(tr("Cerrar"))
        cerrar.clicked.connect(self.reject)
        v.addWidget(cerrar)

    def calcular(self):
        self.tabla.setRowCount(0)
        self.resultado = None
        try:
            condiciones = Condiciones(*(c.text().strip().replace(",", ".") for c in self.campos))
            self.resultado = simular_periodo(self.pid, self.val_id, self.usuario, condiciones,
                                              precios_proyecto_confirmados=self.confirmar.isChecked())
        except CertificacionInvalida as e:
            self.estado.setText(str(e))
            return
        s = self.resultado
        self.estado.setText(f"N.º {s.numero} | {s.desde} – {s.hasta} | {s.estado}\n" + "\n".join(s.avisos))
        campos = (("ejecucion", "Valoración a precios de proyecto"),
                  ("gastos_generales", "Gastos generales"), ("beneficio_industrial", "Beneficio industrial"),
                  ("antes_adjudicacion", "Subtotal"), ("ajuste_adjudicacion", "Ajuste de adjudicación"),
                  ("base_imponible", "Base imponible"), ("iva", "IVA"), ("total", "Total simulado"))
        self.tabla.setRowCount(len(campos))
        for i, (k, etiqueta) in enumerate(campos):
            valores = [tr(etiqueta)] + [f"{getattr(x,k):.2f}" for x in (s.anterior,s.periodo,s.origen)]
            for j, valor in enumerate(valores):
                self.tabla.setItem(i,j,QTableWidgetItem(valor))
