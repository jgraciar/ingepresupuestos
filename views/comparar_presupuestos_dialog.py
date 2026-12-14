# SPDX-License-Identifier: GPL-3.0-or-later
"""Vista de solo lectura para comparar presupuestos existentes."""
from PySide6.QtWidgets import (QDialog, QVBoxLayout, QHBoxLayout, QLabel,
    QComboBox, QPushButton, QTableWidget, QTableWidgetItem, QAbstractItemView,
    QHeaderView, QCheckBox, QMessageBox, QDialogButtonBox)
from PySide6.QtCore import Qt
from core.comparar_presupuestos import proyectos_visibles, comparar_proyectos, ComparacionInvalida
from utils.i18n import tr


class CompararPresupuestosDialog(QDialog):
    def __init__(self, pid, usuario, parent=None):
        super().__init__(parent)
        self.pid, self.usuario = pid, usuario
        self.resultado = None
        self.correspondencias = []
        self.proyecto_comparado = None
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
        acciones = QHBoxLayout()
        self.vincular = QPushButton(tr("Vincular partidas…"))
        self.vincular.setEnabled(False)
        self.vincular.clicked.connect(self.vincular_partidas)
        acciones.addWidget(self.vincular)
        self.desvincular = QPushButton(tr("Eliminar vínculo…"))
        self.desvincular.setEnabled(False)
        self.desvincular.clicked.connect(self.desvincular_partidas)
        acciones.addWidget(self.desvincular)
        acciones.addStretch()
        v.addLayout(acciones)
        self.selector.currentIndexChanged.connect(self.cambiar_proyecto)
        self.resumen = QLabel(tr("Seleccione otro proyecto. Se leen los importes vigentes; no se modifican los presupuestos."))
        self.resumen.setTextFormat(Qt.TextFormat.PlainText)
        self.resumen.setWordWrap(True)
        v.addWidget(self.resumen)
        self.tabla = QTableWidget(0, 16)
        self.tabla.setHorizontalHeaderLabels([tr(x) for x in (
            "Subpresupuesto", "Código", "Ud.", "Estado", "Descripción base", "Descripción nueva",
            "Medición base", "Medición nueva", "PU base", "PU nuevo",
            "Importe base", "Importe nuevo", "Diferencia", "Efecto medición / precio",
            "Subpresupuesto base", "Código base")])
        self.tabla.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.tabla.setAlternatingRowColors(True)
        self.tabla.horizontalHeader().setSectionResizeMode(QHeaderView.Interactive)
        v.addWidget(self.tabla, 1)
        cerrar = QPushButton(tr("Cerrar"))
        cerrar.clicked.connect(self.reject)
        v.addWidget(cerrar)

    def cambiar_proyecto(self, *_):
        self.correspondencias = []
        self.proyecto_comparado = None
        self.resultado = None
        self.tabla.setRowCount(0)
        self.vincular.setEnabled(False)
        self.desvincular.setEnabled(False)
        self.resumen.setText(tr("Seleccione Comparar para cargar el presupuesto."))

    def comparar(self):
        pid = self.selector.currentData()
        if self.proyecto_comparado != pid:
            self.correspondencias = []
        self.resultado = None
        self.tabla.setRowCount(0)
        self.vincular.setEnabled(False)
        self.desvincular.setEnabled(False)
        try:
            self.resultado = comparar_proyectos(self.pid, pid, self.usuario, self.correspondencias)
        except ComparacionInvalida as e:
            # Una modificación externa puede invalidar un vínculo. No se
            # recalcula silenciosamente con otro emparejamiento.
            self.resumen.setText(str(e))
            self.desvincular.setEnabled(bool(self.correspondencias))
            return
        self.proyecto_comparado = pid
        self.refrescar()

    @staticmethod
    def _rotulo(p):
        return f"{p.sub if not p.principal else tr('Principal')} / {p.codigo} / {p.unidad} — {p.descripcion}"

    def _aplicar_correspondencias(self, propuestas):
        try:
            resultado = comparar_proyectos(self.pid, self.selector.currentData(), self.usuario, propuestas)
        except ComparacionInvalida as e:
            QMessageBox.warning(self, tr("Comparación"), str(e))
            return
        self.correspondencias = propuestas
        self.resultado = resultado
        self.proyecto_comparado = self.selector.currentData()
        self.refrescar()

    def vincular_partidas(self):
        if self.resultado is None:
            return
        bajas = [f.base for f in self.resultado.filas if f.estado == "Baja"]
        altas = [f.nueva for f in self.resultado.filas if f.estado == "Alta"]
        compatibles = {p.clave: [q for q in altas if q.clave[-1] and q.clave[-1] == p.clave[-1]]
                       for p in bajas}
        bajas = [p for p in bajas if compatibles[p.clave]]
        if not bajas:
            return
        dlg = QDialog(self)
        dlg.setWindowTitle(tr("Correspondencia manual de partidas"))
        dlg.resize(800, 200)
        lay = QVBoxLayout(dlg)
        lay.addWidget(QLabel(tr("Partida del presupuesto base")))
        base = QComboBox()
        for p in bajas:
            base.addItem(self._rotulo(p), p.clave)
        lay.addWidget(base)
        lay.addWidget(QLabel(tr("Partida equivalente de la oferta")))
        nueva = QComboBox()
        lay.addWidget(nueva)
        def actualizar(*_):
            nueva.clear()
            for q in compatibles[base.currentData()]:
                nueva.addItem(self._rotulo(q), q.clave)
        base.currentIndexChanged.connect(actualizar)
        actualizar()
        confirmar = QCheckBox(tr("He comprobado que ambas partidas tienen el mismo alcance y unidad de medida."))
        lay.addWidget(confirmar)
        botones = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        botones.button(QDialogButtonBox.Ok).setEnabled(False)
        confirmar.toggled.connect(botones.button(QDialogButtonBox.Ok).setEnabled)
        botones.accepted.connect(dlg.accept)
        botones.rejected.connect(dlg.reject)
        lay.addWidget(botones)
        if dlg.exec() == QDialog.Accepted and confirmar.isChecked():
            self._aplicar_correspondencias([*self.correspondencias, (base.currentData(), nueva.currentData())])

    def desvincular_partidas(self):
        if not self.correspondencias:
            return
        dlg = QDialog(self)
        dlg.setWindowTitle(tr("Eliminar correspondencia manual"))
        lay = QVBoxLayout(dlg)
        selector = QComboBox()
        filas = self.resultado.filas if self.resultado else ()
        nombres = {(f.base.clave, f.nueva.clave): self._rotulo(f.base) + " → " + self._rotulo(f.nueva)
                   for f in filas if f.manual}
        for i, par in enumerate(self.correspondencias):
            selector.addItem(nombres.get(par, f"{par[0][1]} / {par[0][2]} → {par[1][1]} / {par[1][2]}"), i)
        lay.addWidget(selector)
        botones = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        botones.accepted.connect(dlg.accept)
        botones.rejected.connect(dlg.reject)
        lay.addWidget(botones)
        if dlg.exec() == QDialog.Accepted:
            self._aplicar_correspondencias([par for i, par in enumerate(self.correspondencias)
                                           if i != selector.currentData()])

    def refrescar(self, *_):
        c = self.resultado
        if c is None:
            return
        def fmt(x):
            return "" if x is None else format(x, f".{c.decimales}f")
        self.resumen.setText(
            f"{c.nombre_base} → {c.nombre_nuevo} ({c.moneda})\n"
            f"Suma de partidas: {fmt(c.pem_base)} → {fmt(c.pem_nuevo)} | Diferencia: {fmt(c.diferencia)}\n"
            f"Total con pie: {fmt(c.total_base)} → {fmt(c.total_nuevo)} | Diferencia: {fmt(c.diferencia_total)}\n"
            f"{tr('Correspondencias manuales')}: {len(self.correspondencias)}")
        unidades_baja = {f.base.clave[-1] for f in c.filas if f.estado == "Baja" and f.base.clave[-1]}
        unidades_alta = {f.nueva.clave[-1] for f in c.filas if f.estado == "Alta"}
        self.vincular.setEnabled(bool(unidades_baja & unidades_alta))
        self.desvincular.setEnabled(bool(self.correspondencias))
        filas = [f for f in c.filas if not self.filtro.isChecked() or f.estado != "Sin cambios"]
        self.tabla.setRowCount(len(filas))
        for r, f in enumerate(filas):
            p, a, b = f.nueva or f.base, f.base, f.nueva
            valores = [p.sub if not p.principal else tr("Principal"), p.codigo, p.unidad, tr(f.estado),
                a.descripcion if a else "", b.descripcion if b else "",
                str(a.medicion) if a else "", str(b.medicion) if b else "",
                str(a.precio) if a else "", str(b.precio) if b else "",
                fmt(a.importe) if a else "", fmt(b.importe) if b else "", fmt(f.importe),
                (f"{fmt(f.efecto_medicion)} / {fmt(f.efecto_precio)}" if f.efecto_medicion is not None else ""),
                (a.sub if not a.principal else tr("Principal")) if a else "", a.codigo if a else ""]
            for j, valor in enumerate(valores):
                item = QTableWidgetItem(valor)
                item.setToolTip(valor)
                self.tabla.setItem(r, j, item)
