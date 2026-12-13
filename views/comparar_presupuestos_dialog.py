# SPDX-License-Identifier: GPL-3.0-or-later
"""Vista de solo lectura para comparar presupuestos existentes."""
from PySide6.QtWidgets import (QDialog, QVBoxLayout, QHBoxLayout, QLabel,
    QComboBox, QPushButton, QTableWidget, QTableWidgetItem, QAbstractItemView,
    QHeaderView, QCheckBox)
from PySide6.QtCore import Qt
from core.comparar_presupuestos import proyectos_visibles, comparar_proyectos, ComparacionInvalida
from utils.i18n import tr


class CompararPresupuestosDialog(QDialog):
    def __init__(self, pid, usuario, parent=None):
        super().__init__(parent)
        self.pid, self.usuario = pid, usuario
        self.resultado = None
        self.setWindowTitle(tr("Comparar presupuestos"))
        self.resize(1100, 650)
        v = QVBoxLayout(self)
        barra = QHBoxLayout()
        barra.addWidget(QLabel(tr("Comparar con:")))
        self.selector = QComboBox()
        for p in proyectos_visibles(usuario, pid):
            self.selector.addItem(f"{p['nombre']} — {p['moneda']} (#{p['id']})", p["id"])
        barra.addWidget(self.selector, 1)
        self.btn = QPushButton(tr("Comparar"))
        self.btn.setEnabled(self.selector.count() > 0)
        self.btn.clicked.connect(self.comparar)
        barra.addWidget(self.btn)
        self.filtro = QCheckBox(tr("Solo diferencias"))
        self.filtro.setChecked(True)
        self.filtro.toggled.connect(self.refrescar)
        barra.addWidget(self.filtro)
        v.addLayout(barra)
        self.resumen = QLabel(tr("Seleccione otro proyecto. Se leen los importes vigentes; no se modifican los presupuestos."))
        self.resumen.setTextFormat(Qt.TextFormat.PlainText)
        self.resumen.setWordWrap(True)
        v.addWidget(self.resumen)
        self.tabla = QTableWidget(0, 14)
        self.tabla.setHorizontalHeaderLabels([tr(x) for x in (
            "Subpresupuesto", "Código", "Ud.", "Estado", "Descripción base", "Descripción nueva",
            "Medición base", "Medición nueva", "PU base", "PU nuevo",
            "Importe base", "Importe nuevo", "Diferencia", "Efecto medición / precio")])
        self.tabla.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.tabla.setAlternatingRowColors(True)
        self.tabla.horizontalHeader().setSectionResizeMode(QHeaderView.Interactive)
        v.addWidget(self.tabla, 1)
        cerrar = QPushButton(tr("Cerrar"))
        cerrar.clicked.connect(self.reject)
        v.addWidget(cerrar)

    def comparar(self):
        self.resultado = None
        self.tabla.setRowCount(0)
        try:
            self.resultado = comparar_proyectos(self.pid, self.selector.currentData(), self.usuario)
        except ComparacionInvalida as e:
            self.resumen.setText(str(e))
            return
        self.refrescar()

    def refrescar(self, *_):
        c = self.resultado
        if c is None:
            return
        def fmt(x):
            return "" if x is None else format(x, f".{c.decimales}f")
        self.resumen.setText(
            f"{c.nombre_base} → {c.nombre_nuevo} ({c.moneda})\n"
            f"Suma de partidas: {fmt(c.pem_base)} → {fmt(c.pem_nuevo)} | Diferencia: {fmt(c.diferencia)}\n"
            f"Total con pie: {fmt(c.total_base)} → {fmt(c.total_nuevo)} | Diferencia: {fmt(c.diferencia_total)}")
        filas = [f for f in c.filas if not self.filtro.isChecked() or f.estado != "Sin cambios"]
        self.tabla.setRowCount(len(filas))
        for r, f in enumerate(filas):
            p, a, b = f.nueva or f.base, f.base, f.nueva
            valores = [p.sub if not p.principal else tr("Principal"), p.codigo, p.unidad, tr(f.estado),
                a.descripcion if a else "", b.descripcion if b else "",
                str(a.medicion) if a else "", str(b.medicion) if b else "",
                str(a.precio) if a else "", str(b.precio) if b else "",
                fmt(a.importe) if a else "", fmt(b.importe) if b else "", fmt(f.importe),
                (f"{fmt(f.efecto_medicion)} / {fmt(f.efecto_precio)}" if f.efecto_medicion is not None else "")]
            for j, valor in enumerate(valores):
                item = QTableWidgetItem(valor)
                item.setToolTip(valor)
                self.tabla.setItem(r, j, item)
