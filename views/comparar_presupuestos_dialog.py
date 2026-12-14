# SPDX-License-Identifier: GPL-3.0-or-later
"""Vista de solo lectura para comparar presupuestos existentes."""
from PySide6.QtWidgets import (QDialog, QVBoxLayout, QHBoxLayout, QLabel,
    QComboBox, QPushButton, QTableWidget, QTableWidgetItem, QAbstractItemView,
    QHeaderView, QCheckBox, QMessageBox, QDialogButtonBox, QListWidget, QListWidgetItem, QTabWidget, QLineEdit, QTreeWidget, QTreeWidgetItem, QInputDialog, QFileDialog)
from PySide6.QtCore import Qt
from decimal import Decimal, InvalidOperation
from core.comparar_presupuestos import (proyectos_visibles, comparar_proyectos,
    comparar_ofertas, ComparacionInvalida, AjusteAlcance, homogeneizar_oferta, homogeneizar_ofertas, comparar_capitulos, _ruta_capitulo, comparar_recursos_proyectos, comparar_descompuestos_proyectos,
    guardar_comparacion_archivada, listar_comparaciones_archivadas, recuperar_comparacion_archivada,
    capturar_comparacion_vigente)
from utils.i18n import tr


class CompararPresupuestosDialog(QDialog):
    def __init__(self, pid, usuario, parent=None):
        super().__init__(parent)
        self.pid, self.usuario = pid, usuario
        self.ajustes_alcance = {}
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
        self.multiple = QPushButton(tr("Comparar varias ofertas…"))
        self.multiple.setEnabled(self.selector.count() >= 2)
        self.multiple.clicked.connect(self.comparar_varias)
        acciones.addWidget(self.multiple)
        self.homogeneizar = QPushButton(tr("Homogeneizar alcance…"))
        self.homogeneizar.setEnabled(False)
        self.homogeneizar.clicked.connect(self.homogeneizar_alcance)
        acciones.addWidget(self.homogeneizar)
        self.capitulos = QPushButton(tr("Comparar capítulos…"))
        self.capitulos.setEnabled(False)
        self.capitulos.clicked.connect(self.comparar_capitulos_dialogo)
        acciones.addWidget(self.capitulos)
        self.recursos = QPushButton(tr("Comparar recursos…"))
        self.recursos.setEnabled(False)
        self.recursos.clicked.connect(self.comparar_recursos_dialogo)
        acciones.addWidget(self.recursos)
        self.descompuestos = QPushButton(tr("Comparar descompuestos…"))
        self.descompuestos.setEnabled(False)
        self.descompuestos.clicked.connect(self.comparar_descompuestos_dialogo)
        acciones.addWidget(self.descompuestos)
        acciones.addStretch()
        v.addLayout(acciones)
        agregar_barra_archivo(self,v)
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

    def comparar_descompuestos_dialogo(self):
        if self.resultado is not None:
            pid = self.selector.currentData()
            abrir_comparacion_descompuestos(self,self.pid,[pid],self.usuario,{pid:tuple(self.correspondencias)})

    def comparar_recursos_dialogo(self):
        if self.resultado is not None:
            abrir_comparacion_recursos(self, self.pid, [self.selector.currentData()], self.usuario)

    def comparar_capitulos_dialogo(self):
        if self.resultado is not None:
            CompararCapitulosDialog((self.resultado,), self).exec()

    def guardar_version(self):
        if self.resultado is not None:
            guardar_version_dialogo(self,[self.selector.currentData()],(self.resultado,))

    def exportar_version(self):
        if self.resultado is not None:
            exportar_vigente_dialogo(self,[self.selector.currentData()],(self.resultado,))

    def homogeneizar_alcance(self):
        if self.resultado is not None:
            pid = self.selector.currentData()
            dlg = HomogeneizarOfertasDialog((self.resultado,),self,
                ajustes=(self.ajustes_alcance.get(pid,()),))
            dlg.exec()
            self.ajustes_alcance[pid] = tuple(dlg.ajustes[0].values())

    def comparar_varias(self):
        mapas = {self.proyecto_comparado: tuple(self.correspondencias)} if self.correspondencias else {}
        dlg = CompararOfertasDialog(self.pid, self.usuario, mapas, self)
        dlg.exec()

    def cambiar_proyecto(self, *_):
        self.ajustes_alcance = {}
        self.correspondencias = []
        self.proyecto_comparado = None
        self.resultado = None
        self.tabla.setRowCount(0)
        self.vincular.setEnabled(False)
        self.desvincular.setEnabled(False)
        self.homogeneizar.setEnabled(False)
        self.capitulos.setEnabled(False)
        self.recursos.setEnabled(False)
        self.descompuestos.setEnabled(False)
        self.archivar.setEnabled(False)
        self.exportar.setEnabled(False)
        self.resumen.setText(tr("Seleccione Comparar para cargar el presupuesto."))

    def comparar(self):
        self.ajustes_alcance = {}
        pid = self.selector.currentData()
        if self.proyecto_comparado != pid:
            self.correspondencias = []
        self.resultado = None
        self.tabla.setRowCount(0)
        self.vincular.setEnabled(False)
        self.desvincular.setEnabled(False)
        self.homogeneizar.setEnabled(False)
        self.capitulos.setEnabled(False)
        self.recursos.setEnabled(False)
        self.descompuestos.setEnabled(False)
        self.archivar.setEnabled(False)
        self.exportar.setEnabled(False)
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
        self.ajustes_alcance = {}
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
        self.homogeneizar.setEnabled(True)
        self.capitulos.setEnabled(True)
        self.recursos.setEnabled(True)
        self.descompuestos.setEnabled(True)
        self.archivar.setEnabled(not self.usuario.es_invitado)
        self.exportar.setEnabled(True)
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


class CompararOfertasDialog(QDialog):
    """Matriz de ofertas existentes, sin escribir presupuestos."""
    def __init__(self, pid, usuario, correspondencias=None, parent=None):
        super().__init__(parent)
        self.pid, self.usuario = pid, usuario
        self.ajustes_alcance = {}
        self.correspondencias = dict(correspondencias or {})
        self.resultado = None
        self.setWindowTitle(tr("Comparación simultánea de ofertas"))
        self.resize(1250, 720)
        v = QVBoxLayout(self)
        v.addWidget(QLabel(tr("Seleccione entre dos y veinte ofertas. Las cantidades no ofertadas se distinguen de los precios cero.")))
        self.selector = QListWidget()
        self.selector.setMaximumHeight(155)
        for p in proyectos_visibles(usuario, pid):
            item = QListWidgetItem(f"{p['nombre']} — {p['moneda']} (#{p['id']})")
            item.setData(Qt.ItemDataRole.UserRole, p["id"])
            item.setFlags(item.flags() | Qt.ItemFlag.ItemIsUserCheckable)
            item.setCheckState(Qt.CheckState.Unchecked)
            self.selector.addItem(item)
        v.addWidget(self.selector)
        barra = QHBoxLayout()
        self.btn = QPushButton(tr("Comparar ofertas"))
        self.btn.clicked.connect(self.comparar)
        barra.addWidget(self.btn)
        self.homogeneizar = QPushButton(tr("Homogeneizar alcance…"))
        self.homogeneizar.setEnabled(False)
        self.homogeneizar.clicked.connect(self.homogeneizar_alcance)
        barra.addWidget(self.homogeneizar)
        self.capitulos = QPushButton(tr("Comparar capítulos…"))
        self.capitulos.setEnabled(False)
        self.capitulos.clicked.connect(self.comparar_capitulos_dialogo)
        barra.addWidget(self.capitulos)
        self.recursos = QPushButton(tr("Comparar recursos…"))
        self.recursos.setEnabled(False)
        self.recursos.clicked.connect(self.comparar_recursos_dialogo)
        barra.addWidget(self.recursos)
        self.descompuestos = QPushButton(tr("Comparar descompuestos…"))
        self.descompuestos.setEnabled(False)
        self.descompuestos.clicked.connect(self.comparar_descompuestos_dialogo)
        barra.addWidget(self.descompuestos)
        self.filtro = QCheckBox(tr("Solo diferencias"))
        self.filtro.toggled.connect(self.refrescar)
        barra.addWidget(self.filtro)
        barra.addStretch()
        v.addLayout(barra)
        agregar_barra_archivo(self,v)
        self.resumen = QLabel()
        self.resumen.setTextFormat(Qt.TextFormat.PlainText)
        self.resumen.setWordWrap(True)
        v.addWidget(self.resumen)
        tabs = QTabWidget()
        self.totales = QTableWidget()
        self.tabla = QTableWidget()
        for tabla in (self.totales, self.tabla):
            tabla.setEditTriggers(QAbstractItemView.NoEditTriggers)
            tabla.setAlternatingRowColors(True)
            tabla.horizontalHeader().setSectionResizeMode(QHeaderView.Interactive)
        tabs.addTab(self.totales, tr("Resumen económico"))
        tabs.addTab(self.tabla, tr("Matriz de partidas"))
        v.addWidget(tabs, 1)
        cerrar = QPushButton(tr("Cerrar"))
        cerrar.clicked.connect(self.reject)
        v.addWidget(cerrar)
        self.selector.itemChanged.connect(self._cambio)
        self._cambio()

    def comparar_descompuestos_dialogo(self):
        if self.resultado is not None:
            ids = self.seleccionadas()
            abrir_comparacion_descompuestos(self,self.pid,ids,self.usuario,
                {k:v for k,v in self.correspondencias.items() if k in ids})

    def comparar_recursos_dialogo(self):
        if self.resultado is not None:
            abrir_comparacion_recursos(self, self.pid, self.seleccionadas(), self.usuario)

    def comparar_capitulos_dialogo(self):
        if self.resultado is not None:
            CompararCapitulosDialog(tuple(o.comparacion for o in self.resultado.ofertas), self).exec()

    def guardar_version(self):
        if self.resultado is not None:
            guardar_version_dialogo(self,[o.proyecto_id for o in self.resultado.ofertas],
                tuple(o.comparacion for o in self.resultado.ofertas))

    def exportar_version(self):
        if self.resultado is not None:
            exportar_vigente_dialogo(self,[o.proyecto_id for o in self.resultado.ofertas],
                tuple(o.comparacion for o in self.resultado.ofertas))

    def homogeneizar_alcance(self):
        if self.resultado is not None:
            ofertas = self.resultado.ofertas
            dlg = HomogeneizarOfertasDialog(tuple(o.comparacion for o in ofertas),self,
                ajustes=tuple(self.ajustes_alcance.get(o.proyecto_id,()) for o in ofertas))
            dlg.exec()
            self.ajustes_alcance = {o.proyecto_id:tuple(a.values()) for o,a in zip(ofertas,dlg.ajustes)}

    def seleccionadas(self):
        return [self.selector.item(i).data(Qt.ItemDataRole.UserRole)
                for i in range(self.selector.count())
                if self.selector.item(i).checkState() == Qt.CheckState.Checked]

    def _cambio(self, *_):
        self.ajustes_alcance = {}
        self.resultado = None
        self.totales.setRowCount(0)
        self.tabla.setRowCount(0)
        self.homogeneizar.setEnabled(False)
        self.capitulos.setEnabled(False)
        self.recursos.setEnabled(False)
        self.descompuestos.setEnabled(False)
        self.archivar.setEnabled(False)
        self.exportar.setEnabled(False)
        n = len(self.seleccionadas())
        self.btn.setEnabled(2 <= n <= 20)
        self.resumen.setText(f"{tr('Ofertas seleccionadas')}: {n}. {tr('Compare para actualizar la matriz.')}")

    def comparar(self):
        self.ajustes_alcance = {}
        self.resultado = None
        self.totales.setRowCount(0)
        self.tabla.setRowCount(0)
        self.homogeneizar.setEnabled(False)
        self.capitulos.setEnabled(False)
        self.recursos.setEnabled(False)
        self.descompuestos.setEnabled(False)
        self.archivar.setEnabled(False)
        self.exportar.setEnabled(False)
        ids = self.seleccionadas()
        try:
            self.resultado = comparar_ofertas(self.pid, ids, self.usuario,
                {k: v for k, v in self.correspondencias.items() if k in ids})
        except ComparacionInvalida as e:
            self.resumen.setText(str(e))
            return
        self.homogeneizar.setEnabled(True)
        self.capitulos.setEnabled(True)
        self.recursos.setEnabled(True)
        self.descompuestos.setEnabled(True)
        self.archivar.setEnabled(not self.usuario.es_invitado)
        self.exportar.setEnabled(True)
        self.refrescar()

    @staticmethod
    def _celda(tabla, fila, columna, texto, detalle=None):
        item = QTableWidgetItem(texto)
        item.setToolTip(texto if detalle is None else detalle)
        tabla.setItem(fila, columna, item)

    def refrescar(self, *_):
        c = self.resultado
        if c is None:
            return
        def fmt(x):
            return "" if x is None else format(x, f".{c.decimales}f")
        self.resumen.setText(
            f"{c.nombre_base} ({c.moneda}) — {tr('Ofertas')}: {len(c.ofertas)}. "
            + tr("Importes sin homogeneizar; no equivalen a una adjudicación ni acreditan alcance idéntico."))
        cab = ["Proyecto", "Coste directo", "Diferencia CD", "Total con pie", "Diferencia total",
               "Bajas", "Altas", "Revisar descripción", "Vínculos manuales"]
        self.totales.setColumnCount(len(cab))
        self.totales.setHorizontalHeaderLabels([tr(x) for x in cab])
        self.totales.setRowCount(len(c.ofertas)+1)
        datos = [[c.nombre_base, fmt(c.pem_base), "", fmt(c.total_base), "", "", "", "", ""]]
        for o in c.ofertas:
            p = o.comparacion
            datos.append([f"{p.nombre_nuevo} (#{o.proyecto_id})",fmt(p.pem_nuevo),fmt(p.diferencia),
                fmt(p.total_nuevo),fmt(p.diferencia_total),
                *[str(sum(f.estado == estado for f in p.filas)) for estado in
                  ("Baja","Alta","Revisar descripción","Correspondencia manual")]])
        for i, fila in enumerate(datos):
            for j, valor in enumerate(fila):
                self._celda(self.totales,i,j,valor)
        cab = [tr(x) for x in ("Subpresupuesto","Código","Ud.","Descripción de referencia",
                                "Medición base","PU base","Importe base")]
        for o in c.ofertas:
            nombre = f"{o.comparacion.nombre_nuevo} (#{o.proyecto_id})"
            cab.extend(nombre+" / "+tr(x) for x in ("Código","Descripción","Medición","PU","Importe","Diferencia","Estado"))
        self.tabla.setColumnCount(len(cab))
        self.tabla.setHorizontalHeaderLabels(cab)
        filas = [r for r in c.filas if not self.filtro.isChecked() or
                 any(f is not None and f.estado != "Sin cambios" for f in r.diferencias)]
        self.tabla.setRowCount(len(filas))
        for i, r in enumerate(filas):
            p = r.referencia
            base = [p.sub if not p.principal else tr("Principal"),p.codigo,p.unidad,p.descripcion,
                    str(p.medicion) if r.es_base else "",str(p.precio) if r.es_base else "",
                    fmt(p.importe) if r.es_base else ""]
            for j, valor in enumerate(base):
                self._celda(self.tabla,i,j,valor)
            for k, f in enumerate(r.diferencias):
                q = f.nueva if f else None
                valores = [q.codigo if q else "",q.descripcion if q else "",
                    str(q.medicion) if q else "",str(q.precio) if q else "",fmt(q.importe) if q else "",
                    fmt(f.importe) if f else "",tr(f.estado) if f else tr("No incluida")]
                for j, valor in enumerate(valores):
                    self._celda(self.tabla,i,7+k*7+j,valor)


class HomogeneizarOfertasDialog(QDialog):
    """Simulación sobre instantáneas de la comparación; ajustes de sesión."""
    def __init__(self, comparaciones, parent=None, *, ajustes=None, historicos=None):
        super().__init__(parent)
        self.comparaciones = tuple(comparaciones)
        self.historicos = historicos
        self.ajustes = [{a.clave:a for a in xs} for xs in ajustes] if ajustes is not None else [{} for _ in self.comparaciones]
        self.resultados = ()
        self.setWindowTitle(tr("Homogeneización del alcance"))
        self.resize(1250, 720)
        v = QVBoxLayout(self)
        nota = QLabel(tr("Coste directo a mediciones del presupuesto base. Las estimaciones no son precios de oferta. "
                        "Si quedan partidas pendientes, no se presenta un total completo. Los adicionales se excluyen y se muestran por separado."))
        nota.setWordWrap(True)
        v.addWidget(nota)
        self.resumen = QTableWidget()
        self.tabla = QTableWidget()
        for tabla in (self.resumen, self.tabla):
            tabla.setEditTriggers(QAbstractItemView.NoEditTriggers)
            tabla.setAlternatingRowColors(True)
            tabla.horizontalHeader().setSectionResizeMode(QHeaderView.Interactive)
        v.addWidget(self.resumen, 1)
        barra = QHBoxLayout()
        barra.addWidget(QLabel(tr("Detalle de oferta")))
        self.selector = QComboBox()
        for i, c in enumerate(self.comparaciones):
            self.selector.addItem(f"{i+1}. {c.nombre_nuevo}", i)
        barra.addWidget(self.selector, 1)
        self.editar = QPushButton(tr("Documentar ajuste…"))
        self.editar.clicked.connect(self.editar_ajuste)
        barra.addWidget(self.editar)
        self.quitar = QPushButton(tr("Quitar ajuste…"))
        self.quitar.clicked.connect(self.quitar_ajuste)
        barra.addWidget(self.quitar)
        v.addLayout(barra)
        v.addWidget(self.tabla, 2)
        cerrar = QPushButton(tr("Cerrar"))
        cerrar.clicked.connect(self.reject)
        v.addWidget(cerrar)
        self.selector.currentIndexChanged.connect(self.refrescar_detalle)
        self.recalcular()

    def recalcular(self):
        self.resultados = tuple(self.historicos) if self.historicos is not None else tuple(homogeneizar_oferta(c, tuple(a.values()))
                                for c, a in zip(self.comparaciones, self.ajustes))
        cab = ("Oferta","CD original","Adicionales excluidos","Original pendiente",
               "Ajuste medición","Omisiones estimadas","Subtotal valorado","CD homogeneizado",
               "Base pendiente","Pendientes","Estimaciones")
        self.resumen.setColumnCount(len(cab))
        self.resumen.setHorizontalHeaderLabels([tr(x) for x in cab])
        self.resumen.setRowCount(len(self.resultados))
        for i, r in enumerate(self.resultados):
            fmt = lambda x: "—" if x is None else format(x, f".{r.comparacion.decimales}f")
            valores = [r.comparacion.nombre_nuevo, fmt(r.comparacion.pem_nuevo),
                fmt(r.adicionales), fmt(r.importe_pendiente_original), fmt(r.ajustes_medicion),
                fmt(r.ajustes_omisiones), fmt(r.subtotal_valorado), fmt(r.coste_homogeneizado),
                fmt(r.base_pendiente), str(r.pendientes), str(r.estimaciones)]
            for j, valor in enumerate(valores):
                CompararOfertasDialog._celda(self.resumen,i,j,valor)
        self.refrescar_detalle()

    def refrescar_detalle(self, *_):
        i = self.selector.currentData()
        if i is None or not self.resultados:
            return
        r = self.resultados[i]
        cab = ("Código base","Descripción base","Ud.","Medición común","Código oferta",
               "Descripción oferta","PU aplicado","Importe común","Estado","Justificación")
        self.tabla.setColumnCount(len(cab))
        self.tabla.setHorizontalHeaderLabels([tr(x) for x in cab])
        self.tabla.setRowCount(len(r.filas))
        for j, f in enumerate(r.filas):
            valores = [f.base.codigo,f.base.descripcion,f.base.unidad,str(f.base.medicion),
                f.oferta.codigo if f.oferta else "",f.oferta.descripcion if f.oferta else "",
                "" if f.precio_aplicado is None else str(f.precio_aplicado),
                "" if f.importe is None else format(f.importe,f".{r.comparacion.decimales}f"),
                tr(f.estado),f.referencia]
            for k, valor in enumerate(valores):
                CompararOfertasDialog._celda(self.tabla,j,k,valor)
        self.editar.setEnabled(self.historicos is None and any(f.base and f.base.clave[-1] and f.estado in ("Baja","Revisar descripción")
                                   for f in r.comparacion.filas))
        self.quitar.setEnabled(self.historicos is None and bool(self.ajustes[i]))

    def aplicar_ajuste(self, i, ajuste):
        nuevos = dict(self.ajustes[i])
        nuevos[ajuste.clave] = ajuste
        homogeneizar_oferta(self.comparaciones[i], tuple(nuevos.values()))
        self.ajustes[i] = nuevos
        self.recalcular()

    def editar_ajuste(self):
        i = self.selector.currentData()
        if i is None:
            return
        filas = [f for f in self.comparaciones[i].filas
                 if f.base and f.base.clave[-1] and f.estado in ("Baja","Revisar descripción")]
        if not filas:
            return
        dlg = QDialog(self)
        dlg.setWindowTitle(tr("Documentar alcance"))
        lay = QVBoxLayout(dlg)
        sel = QComboBox()
        for j,f in enumerate(filas):
            sel.addItem(CompararPresupuestosDialog._rotulo(f.base)+" — "+tr(f.estado),j)
        lay.addWidget(sel)
        nota = QLabel()
        nota.setWordWrap(True)
        lay.addWidget(nota)
        lay.addWidget(QLabel(tr("Precio unitario estimado (solo omisiones)")))
        precio = QLineEdit()
        lay.addWidget(precio)
        lay.addWidget(QLabel(tr("Referencia documental o justificación técnica")))
        ref = QLineEdit()
        lay.addWidget(ref)
        def actualizar(*_):
            f = filas[sel.currentData()]
            previo = self.ajustes[i].get(f.base.clave)
            precio.setEnabled(f.estado=="Baja")
            precio.setText(str(previo.precio) if previo and previo.precio is not None else "")
            ref.setText(previo.referencia if previo else "")
            nota.setText(tr("Introduzca una estimación documentada, no un precio ofertado.") if f.nueva is None
                         else tr("Confirme la equivalencia técnica de la partida: ")+f.nueva.descripcion)
        sel.currentIndexChanged.connect(actualizar)
        actualizar()
        botones = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        botones.accepted.connect(dlg.accept)
        botones.rejected.connect(dlg.reject)
        lay.addWidget(botones)
        if dlg.exec() != QDialog.Accepted:
            return
        f = filas[sel.currentData()]
        try:
            p = Decimal(precio.text().strip().replace(",", ".")) if f.estado=="Baja" else None
            self.aplicar_ajuste(i,AjusteAlcance(f.base.clave,
                "estimar_omision" if f.estado=="Baja" else "confirmar_equivalencia",ref.text(),p))
        except (InvalidOperation, ComparacionInvalida, OverflowError) as e:
            QMessageBox.warning(self,tr("Ajuste de alcance"),str(e) or tr("Precio no válido."))

    def quitar_ajuste(self):
        i = self.selector.currentData()
        if i is None or not self.ajustes[i]:
            return
        dlg = QDialog(self)
        dlg.setWindowTitle(tr("Quitar ajuste de alcance"))
        lay = QVBoxLayout(dlg)
        selector = QComboBox()
        claves = list(self.ajustes[i])
        for j,k in enumerate(claves):
            selector.addItem(f"{k[1]} / {k[2]} — {self.ajustes[i][k].referencia}",j)
        lay.addWidget(selector)
        botones = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        botones.accepted.connect(dlg.accept)
        botones.rejected.connect(dlg.reject)
        lay.addWidget(botones)
        if dlg.exec()==QDialog.Accepted:
            del self.ajustes[i][claves[selector.currentData()]]
            self.recalcular()


class CompararCapitulosDialog(QDialog):
    """Árbol de capítulos reales y detalle de cada desviación."""
    def __init__(self, comparaciones, parent=None, *, historicos=None):
        super().__init__(parent)
        self.comparaciones = tuple(comparaciones)
        self.historicos = historicos
        self.resultados = ()
        self.nodos = {}
        self.setWindowTitle(tr("Comparación por capítulos y subcapítulos"))
        self.resize(1250, 750)
        v = QVBoxLayout(self)
        barra = QHBoxLayout()
        barra.addWidget(QLabel(tr("Agrupación")))
        self.modo = QComboBox()
        self.modo.addItem(tr("Capítulos de referencia"), "referencia")
        self.modo.addItem(tr("Estructura original de cada presupuesto"), "original")
        barra.addWidget(self.modo, 1)
        barra.addWidget(QLabel(tr("Detalle de oferta")))
        self.selector = QComboBox()
        for i, c in enumerate(self.comparaciones):
            self.selector.addItem(f"{i+1}. {c.nombre_nuevo}", i)
        barra.addWidget(self.selector, 1)
        v.addLayout(barra)
        nota = QLabel(tr("Los capítulos se obtienen de los títulos reales. Los padres incluyen sus descendientes; "
                        "no sume simultáneamente padres e hijos. La agrupación de referencia imputa partidas vinculadas "
                        "al capítulo base; la original conserva su ubicación efectiva."))
        nota.setWordWrap(True)
        v.addWidget(nota)
        self.resumen = QLabel()
        self.resumen.setWordWrap(True)
        self.resumen.setTextFormat(Qt.TextFormat.PlainText)
        v.addWidget(self.resumen)
        self.arbol = QTreeWidget()
        self.arbol.setAlternatingRowColors(True)
        self.arbol.header().setSectionResizeMode(QHeaderView.Interactive)
        v.addWidget(self.arbol, 2)
        self.tabla = QTableWidget()
        self.tabla.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.tabla.setAlternatingRowColors(True)
        self.tabla.horizontalHeader().setSectionResizeMode(QHeaderView.Interactive)
        v.addWidget(self.tabla, 2)
        cerrar = QPushButton(tr("Cerrar"))
        cerrar.clicked.connect(self.reject)
        v.addWidget(cerrar)
        self.modo.currentIndexChanged.connect(self.recalcular)
        self.selector.currentIndexChanged.connect(self.detalle)
        self.arbol.currentItemChanged.connect(self.detalle)
        self.recalcular()

    def recalcular(self, *_):
        modo = self.modo.currentData()
        self.resultados = self.historicos[modo] if self.historicos is not None else tuple(comparar_capitulos(c, modo) for c in self.comparaciones)
        self.nodos = {}
        self.arbol.clear()
        cab = [tr("Subpresupuesto / capítulo"), tr("Base")]
        for i,c in enumerate(self.comparaciones):
            nombre = f"{i+1}. {c.nombre_nuevo}"
            cab.extend(nombre+" / "+tr(x) for x in ("Importe","Diferencia","%","Medición","Precio","Otras"))
        self.arbol.setColumnCount(len(cab))
        self.arbol.setHeaderLabels(cab)
        mapas = [{r.clave:r for r in filas} for filas in self.resultados]
        claves = sorted(set().union(*(m.keys() for m in mapas)))
        for clave in claves:
            encontrados = [m.get(clave) for m in mapas]
            nombres = list(dict.fromkeys(r.nombre for r in encontrados if r is not None))
            fmt = lambda x, d: format(x, f".{d}f")
            r0 = next(r for r in encontrados if r is not None)
            valores = [" / ".join(nombres),fmt(r0.base,self.comparaciones[0].decimales)]
            for r,c in zip(encontrados,self.comparaciones):
                if r is None:
                    valores.extend(["—"]*6)
                else:
                    valores.extend([fmt(r.oferta,c.decimales),fmt(r.diferencia,c.decimales),
                        "—" if r.porcentaje is None else fmt(r.porcentaje,2)+" %",
                        fmt(r.efecto_medicion,c.decimales),fmt(r.efecto_precio,c.decimales),
                        fmt(r.otras_diferencias,c.decimales)])
            nodo = QTreeWidgetItem(valores)
            nodo.setData(0, Qt.ItemDataRole.UserRole, len(self.nodos))
            nodo.setToolTip(0, valores[0])
            self.nodos[clave] = nodo
            padre = self.nodos.get(clave[:-1]) if len(clave)>2 else None
            if padre is None:
                self.arbol.addTopLevelItem(nodo)
            else:
                padre.addChild(nodo)
        self.arbol.expandToDepth(1)
        self.resumen.setText(" | ".join(
            f"{c.nombre_nuevo}: {c.pem_base:.{c.decimales}f} → {c.pem_nuevo:.{c.decimales}f} ({c.moneda})"
            for c in self.comparaciones))
        if self.arbol.topLevelItemCount():
            self.arbol.setCurrentItem(self.arbol.topLevelItem(0))
        self.detalle()

    def detalle(self, *_):
        self.tabla.setRowCount(0)
        i = self.selector.currentData()
        nodo = self.arbol.currentItem()
        if nodo is None or i is None or not self.resultados:
            return
        clave = next((k for k,n in self.nodos.items() if n is nodo), None)
        r = next((r for r in self.resultados[i] if r.clave==clave), None)
        if r is None:
            return
        modo = self.modo.currentData()
        c = self.comparaciones[i]
        cab = ("Código base","Código oferta","Descripción base","Descripción oferta","Importe base",
               "Importe oferta","Diferencia imputada","Estado")
        self.tabla.setColumnCount(len(cab))
        self.tabla.setHorizontalHeaderLabels([tr(x) for x in cab])
        self.tabla.setRowCount(len(r.detalle))
        cero = Decimal(0)
        fmt = lambda x: format(x,f".{c.decimales}f")
        for j,f in enumerate(r.detalle):
            a,b = f.base,f.nueva
            ia = a is not None and (modo=="referencia" or clave in dict(_ruta_capitulo(a)))
            ib = b is not None and (modo=="referencia" or clave in dict(_ruta_capitulo(b)))
            x,y = a.importe if ia else cero,b.importe if ib else cero
            estado = f.estado
            if a and b and ia!=ib:
                estado = "Traslado entre capítulos"
            valores = [a.codigo if a else "",b.codigo if b else "",a.descripcion if a else "",
                b.descripcion if b else "",fmt(x) if ia else "—",fmt(y) if ib else "—",fmt(y-x),tr(estado)]
            for k,valor in enumerate(valores):
                CompararOfertasDialog._celda(self.tabla,j,k,valor)


def abrir_comparacion_recursos(parent,pid,ofertas,usuario):
    try:
        datos = comparar_recursos_proyectos(pid,ofertas,usuario)
    except ComparacionInvalida as e:
        QMessageBox.warning(parent,tr("Comparación de recursos"),str(e))
        return
    CompararRecursosDialog(datos,parent).exec()


class CompararRecursosDialog(QDialog):
    TIPOS = {"MO":"Mano de obra","MAT":"Materiales","EQ":"Maquinaria y equipos",
             "SC":"Subcontratas","SIN_DESGLOSE":"Sin desglose"}

    def __init__(self,resultados,parent=None):
        super().__init__(parent)
        self.resultados = tuple(resultados)
        self.setWindowTitle(tr("Comparación de recursos del presupuesto"))
        self.resize(1250,730)
        v = QVBoxLayout(self)
        nota = QLabel(tr("Lectura actual de los presupuestos. Costes atribuidos según el reparto del coste directo del núcleo; "
            "no son precios de compra. Las cantidades de porcentajes y los costes sin desglose no se comparan como consumos físicos."))
        nota.setWordWrap(True)
        v.addWidget(nota)
        self.resumen = QTableWidget()
        self.tabla = QTableWidget()
        for tabla in (self.resumen,self.tabla):
            tabla.setEditTriggers(QAbstractItemView.NoEditTriggers)
            tabla.setAlternatingRowColors(True)
            tabla.horizontalHeader().setSectionResizeMode(QHeaderView.Interactive)
        v.addWidget(self.resumen,1)
        barra = QHBoxLayout()
        self.selector = QComboBox()
        for i,r in enumerate(self.resultados):
            self.selector.addItem(f"{r.nombre_oferta} (#{r.proyecto_id})",i)
        barra.addWidget(self.selector,1)
        self.tipo = QComboBox()
        self.tipo.addItem(tr("Todos los recursos"),"")
        tipos = sorted({(f.oferta or f.base).tipo for r in self.resultados for f in r.filas})
        for tipo in tipos:
            self.tipo.addItem(tr(self.TIPOS.get(tipo,tipo)),tipo)
        barra.addWidget(self.tipo)
        self.filtro = QCheckBox(tr("Solo diferencias"))
        barra.addWidget(self.filtro)
        v.addLayout(barra)
        v.addWidget(self.tabla,2)
        cerrar = QPushButton(tr("Cerrar"))
        cerrar.clicked.connect(self.reject)
        v.addWidget(cerrar)
        self.selector.currentIndexChanged.connect(self.detalle)
        self.tipo.currentIndexChanged.connect(self.detalle)
        self.filtro.toggled.connect(self.detalle)
        self.cargar_resumen(tipos)
        self.detalle()

    @staticmethod
    def _fmt(x,dec):
        return "—" if x is None else format(x,f".{dec}f")

    def cargar_resumen(self,tipos):
        cab = [tr("Naturaleza")]
        for r in self.resultados:
            nombre = f"{r.nombre_oferta} (#{r.proyecto_id})"
            cab.extend(nombre+" / "+tr(x) for x in ("Base","Oferta","Diferencia"))
        self.resumen.setColumnCount(len(cab))
        self.resumen.setHorizontalHeaderLabels(cab)
        self.resumen.setRowCount(len(tipos)+1)
        for i,tipo in enumerate([*tipos,None]):
            CompararOfertasDialog._celda(self.resumen,i,0,tr(self.TIPOS.get(tipo,tipo) if tipo else "Coste directo total"))
            for j,r in enumerate(self.resultados):
                filas = [f for f in r.filas if tipo is None or (f.oferta or f.base).tipo==tipo]
                a = sum((f.base.importe for f in filas if f.base),Decimal(0))
                b = sum((f.oferta.importe for f in filas if f.oferta),Decimal(0))
                for k,x in enumerate((a,b,b-a)):
                    CompararOfertasDialog._celda(self.resumen,i,1+j*3+k,self._fmt(x,r.decimales))

    def detalle(self,*_):
        i = self.selector.currentData()
        if i is None:
            return
        r = self.resultados[i]
        tipo = self.tipo.currentData()
        filas = [f for f in r.filas if (not tipo or (f.oferta or f.base).tipo==tipo)
                 and (not self.filtro.isChecked() or f.estado!="Sin cambios")]
        cab = ("Tipo","Código","Descripción","Ud.","Cantidad base","Cantidad oferta",
               "Coste atribuido/u base","Coste atribuido/u oferta","Importe base","Importe oferta",
               "Diferencia","Efecto cantidad","Efecto coste unitario","Estado")
        self.tabla.setColumnCount(len(cab))
        self.tabla.setHorizontalHeaderLabels([tr(x) for x in cab])
        self.tabla.setRowCount(len(filas))
        fmt = lambda x: self._fmt(x,r.decimales)
        for j,f in enumerate(filas):
            a,b = f.base,f.oferta
            p = b or a
            valores = [tr(self.TIPOS.get(p.tipo,p.tipo)),p.codigo,p.descripcion,p.unidad,
                fmt(a.cantidad if a else None),fmt(b.cantidad if b else None),
                self._fmt(a.coste_unitario_atribuido if a else None,6),
                self._fmt(b.coste_unitario_atribuido if b else None,6),
                fmt(a.importe if a else None),fmt(b.importe if b else None),fmt(f.diferencia),
                fmt(f.efecto_cantidad),fmt(f.efecto_coste_unitario),tr(f.estado)]
            for k,valor in enumerate(valores):
                CompararOfertasDialog._celda(self.tabla,j,k,valor)


def abrir_comparacion_descompuestos(parent,pid,ofertas,usuario,correspondencias):
    try:
        datos = comparar_descompuestos_proyectos(pid,ofertas,usuario,correspondencias)
    except ComparacionInvalida as e:
        QMessageBox.warning(parent,tr("Comparación de descompuestos"),str(e))
        return
    CompararDescompuestosDialog(datos,parent).exec()


class CompararDescompuestosDialog(QDialog):
    def __init__(self,resultados,parent=None):
        super().__init__(parent)
        self.resultados = tuple(resultados)
        self.setWindowTitle(tr("Comparación de precios descompuestos"))
        self.resize(1350,780)
        v = QVBoxLayout(self)
        nota = QLabel(tr("Análisis por unidad de obra, con precios vigentes. Las subpartidas se muestran como líneas "
            "del análisis directo, sin duplicar sus recursos. Los porcentajes y las líneas repetidas no se descomponen "
            "en efectos de consumo/precio. El residuo PU − análisis se mantiene separado."))
        nota.setWordWrap(True)
        v.addWidget(nota)
        barra = QHBoxLayout()
        self.selector = QComboBox()
        for i,r in enumerate(self.resultados):
            self.selector.addItem(f"{r.nombre_oferta} (#{r.proyecto_id})",i)
        barra.addWidget(self.selector,1)
        self.filtro = QCheckBox(tr("Solo diferencias"))
        barra.addWidget(self.filtro)
        v.addLayout(barra)
        self.resumen = QTableWidget()
        self.tabla = QTableWidget()
        self.detalle_bruto = QTableWidget()
        for t in (self.resumen,self.tabla,self.detalle_bruto):
            t.setEditTriggers(QAbstractItemView.NoEditTriggers)
            t.setAlternatingRowColors(True)
            t.horizontalHeader().setSectionResizeMode(QHeaderView.Interactive)
        self.resumen.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.resumen.setSelectionMode(QAbstractItemView.SingleSelection)
        v.addWidget(self.resumen,2)
        tabs = QTabWidget()
        tabs.addTab(self.tabla,tr("Diferencias por recurso"))
        tabs.addTab(self.detalle_bruto,tr("Líneas originales del análisis"))
        v.addWidget(tabs,3)
        cerrar = QPushButton(tr("Cerrar"))
        cerrar.clicked.connect(self.reject)
        v.addWidget(cerrar)
        self.selector.currentIndexChanged.connect(self.refrescar)
        self.filtro.toggled.connect(self.refrescar)
        self.resumen.currentCellChanged.connect(self.detalle)
        self.visibles = ()
        self.refrescar()

    @staticmethod
    def _fmt(x,dec):
        return "—" if x is None else format(x,f".{dec}f")

    def refrescar(self,*_):
        i = self.selector.currentData()
        if i is None:
            return
        r = self.resultados[i]
        self.visibles = tuple(f for f in r.filas if not self.filtro.isChecked() or
            f.estado_partida!="Sin cambios" or f.diferencia_pu!=0 or
            (f.base and f.oferta and (f.base.rendimiento!=f.oferta.rendimiento or
             f.base.lineas!=f.oferta.lineas)))
        cab = ("Subpresupuesto base","Código base","Código oferta","Descripción base","Descripción oferta","Ud.",
            "Rendimiento base","Rendimiento oferta","PU base","PU oferta","Análisis base","Análisis oferta",
            "Residuo base","Residuo oferta","Diferencia PU","Diferencia análisis","Diferencia residuo","Estado")
        self.resumen.setColumnCount(len(cab))
        self.resumen.setHorizontalHeaderLabels([tr(x) for x in cab])
        self.resumen.setRowCount(len(self.visibles))
        fmt = lambda x:self._fmt(x,r.decimales)
        for j,f in enumerate(self.visibles):
            a,b = f.base,f.oferta
            p,q = (a.partida if a else None),(b.partida if b else None)
            valores = [p.sub if p else "",p.codigo if p else "",q.codigo if q else "",
                p.descripcion if p else "",q.descripcion if q else "",(q or p).unidad,
                str(a.rendimiento) if a else "—",str(b.rendimiento) if b else "—",
                fmt(p.precio if p else None),fmt(q.precio if q else None),
                fmt(a.suma_analisis if a else None),fmt(b.suma_analisis if b else None),
                fmt(a.diferencia_pu if a else None),fmt(b.diferencia_pu if b else None),
                fmt(f.diferencia_pu),fmt(f.diferencia_analisis),fmt(f.diferencia_residuo),tr(f.estado_partida)]
            for k,valor in enumerate(valores):
                CompararOfertasDialog._celda(self.resumen,j,k,valor)
        if self.visibles:
            self.resumen.setCurrentCell(0,0)
        self.detalle()

    def detalle(self,*_):
        self.tabla.setRowCount(0)
        self.detalle_bruto.setRowCount(0)
        i,j = self.selector.currentData(),self.resumen.currentRow()
        if i is None or not 0<=j<len(self.visibles):
            return
        r = self.resultados[i]
        f = self.visibles[j]
        fmt = lambda x:self._fmt(x,r.decimales)
        cab = ("Código","Descripción","Tipo","Ud.","Líneas base","Líneas oferta","Parcial base",
               "Parcial oferta","Diferencia","Efecto consumo","Efecto precio","Estado")
        self.tabla.setColumnCount(len(cab))
        self.tabla.setHorizontalHeaderLabels([tr(x) for x in cab])
        self.tabla.setRowCount(len(f.lineas))
        for k,d in enumerate(f.lineas):
            p = (d.oferta or d.base)[0]
            valores = [p.codigo,p.descripcion,p.tipo,p.unidad,str(len(d.base)),str(len(d.oferta)),
                fmt(sum((x.parcial for x in d.base),Decimal(0))) if d.base else "—",
                fmt(sum((x.parcial for x in d.oferta),Decimal(0))) if d.oferta else "—",
                fmt(d.diferencia),fmt(d.efecto_consumo),fmt(d.efecto_precio),tr(d.estado)]
            for h,valor in enumerate(valores):
                CompararOfertasDialog._celda(self.tabla,k,h,valor)
        cab = ("Presupuesto","Código","Descripción","Tipo","Ud.","Cuadrilla","Cantidad neta",
               "Desperdicio (%)","Cantidad efectiva","Precio / base %","Parcial","Subpartida")
        self.detalle_bruto.setColumnCount(len(cab))
        self.detalle_bruto.setHorizontalHeaderLabels([tr(x) for x in cab])
        lineas = [(lado,x) for lado,a in (("Base",f.base),("Oferta",f.oferta)) if a for x in a.lineas]
        self.detalle_bruto.setRowCount(len(lineas))
        for k,(lado,x) in enumerate(lineas):
            valores = [tr(lado),x.codigo,x.descripcion,x.tipo,x.unidad,str(x.cuadrilla),
                str(x.cantidad_neta),str(x.desperdicio),str(x.cantidad_efectiva),str(x.precio),
                fmt(x.parcial),tr("Sí" if x.subpartida else "No")]
            for h,valor in enumerate(valores):
                CompararOfertasDialog._celda(self.detalle_bruto,k,h,valor)


def agregar_barra_archivo(parent,layout):
    barra = QHBoxLayout()
    parent.archivar = QPushButton(tr("Guardar versión…"))
    parent.archivar.setEnabled(False)
    parent.archivar.clicked.connect(parent.guardar_version)
    barra.addWidget(parent.archivar)
    parent.exportar = QPushButton(tr("Exportar informe…"))
    parent.exportar.setEnabled(False)
    parent.exportar.clicked.connect(parent.exportar_version)
    barra.addWidget(parent.exportar)
    historico = QPushButton(tr("Versiones guardadas…"))
    historico.clicked.connect(lambda: VersionesComparativasDialog(parent.pid,parent.usuario,parent).exec())
    barra.addWidget(historico)
    financiero = QPushButton(tr("Escenarios financieros…"))
    def abrir_finanzas():
        from views.escenarios_financieros_dialog import EscenariosFinancierosDialog
        EscenariosFinancierosDialog(parent.pid,parent.usuario,parent).exec()
    financiero.clicked.connect(abrir_finanzas)
    barra.addWidget(financiero)
    barra.addStretch()
    layout.addLayout(barra)


def guardar_version_dialogo(parent,ids,comparaciones):
    nombre,ok = QInputDialog.getText(parent,tr("Guardar versión de comparación"),
        tr("Nombre de la serie (el mismo nombre crea la siguiente versión):"))
    if not ok:
        return
    try:
        version = guardar_comparacion_archivada(parent.pid,ids,parent.usuario,nombre,comparaciones,
            {k:v for k,v in parent.ajustes_alcance.items() if k in ids})
    except ComparacionInvalida as e:
        QMessageBox.warning(parent,tr("Guardar versión"),str(e))
        return
    QMessageBox.information(parent,tr("Versión guardada"),f"{version.nombre} — v{version.version}")


class VersionesComparativasDialog(QDialog):
    def __init__(self,pid,usuario,parent=None):
        super().__init__(parent)
        self.pid,self.usuario = pid,usuario
        self.setWindowTitle(tr("Versiones guardadas de comparaciones"))
        self.resize(800,450)
        v = QVBoxLayout(self)
        self.lista = QListWidget()
        v.addWidget(self.lista)
        self.aviso = QLabel()
        self.aviso.setWordWrap(True)
        v.addWidget(self.aviso)
        abrir = QPushButton(tr("Abrir versión"))
        abrir.clicked.connect(self.abrir)
        v.addWidget(abrir)
        cerrar = QPushButton(tr("Cerrar"))
        cerrar.clicked.connect(self.reject)
        v.addWidget(cerrar)
        try:
            registros = listar_comparaciones_archivadas(pid,usuario)
            for r in registros:
                item = QListWidgetItem(f"{r['nombre']} — v{r['version']} — {r['creada_utc']}")
                item.setData(Qt.ItemDataRole.UserRole,r["id"])
                self.lista.addItem(item)
        except ComparacionInvalida as e:
            self.aviso.setText(str(e))
        if self.lista.count():
            self.lista.setCurrentRow(0)
        abrir.setEnabled(bool(self.lista.count()))

    def abrir(self):
        item = self.lista.currentItem()
        if item is None:
            return
        try:
            archivo = recuperar_comparacion_archivada(item.data(Qt.ItemDataRole.UserRole),self.usuario)
        except ComparacionInvalida as e:
            QMessageBox.warning(self,tr("Versión histórica"),str(e))
            return
        ComparacionHistoricaDialog(archivo,self).exec()


class ComparacionHistoricaDialog(QDialog):
    def __init__(self,archivo,parent=None):
        super().__init__(parent)
        self.archivo = archivo
        self.setWindowTitle(f"{archivo.nombre} — v{archivo.version}")
        self.resize(1250,720)
        v = QVBoxLayout(self)
        self.resumen = QLabel()
        self.resumen.setTextFormat(Qt.TextFormat.PlainText)
        self.resumen.setWordWrap(True)
        v.addWidget(self.resumen)
        barra = QHBoxLayout()
        self.selector = QComboBox()
        for i,o in enumerate(archivo.ofertas):
            self.selector.addItem(f"{o.comparacion.nombre_nuevo} (#{o.proyecto_id})",i)
        barra.addWidget(self.selector,1)
        for nombre,accion in (("Homogeneización",self.homogeneizacion),
                ("Capítulos",self.capitulos),("Recursos",self.recursos),("Descompuestos",self.descompuestos),
                ("Exportar informe…",self.exportar_informe)):
            boton = QPushButton(tr(nombre))
            boton.clicked.connect(accion)
            barra.addWidget(boton)
        v.addLayout(barra)
        self.tabla = QTableWidget()
        self.tabla.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.tabla.setAlternatingRowColors(True)
        self.tabla.horizontalHeader().setSectionResizeMode(QHeaderView.Interactive)
        v.addWidget(self.tabla,1)
        cerrar = QPushButton(tr("Cerrar"))
        cerrar.clicked.connect(self.reject)
        v.addWidget(cerrar)
        self.selector.currentIndexChanged.connect(self.refrescar)
        self.refrescar()

    def refrescar(self,*_):
        o = self.archivo.ofertas[self.selector.currentData()]
        c = o.comparacion
        fmt = lambda x: "—" if x is None else format(x,f".{c.decimales}f")
        self.resumen.setText(f"{self.archivo.nombre} — v{self.archivo.version} — {self.archivo.creada_utc}\n"
            f"{c.nombre_base} → {c.nombre_nuevo} ({c.moneda}) | {tr('Coste directo')}: {fmt(c.pem_base)} → {fmt(c.pem_nuevo)} | "
            f"{tr('Total con pie')}: {fmt(c.total_base)} → {fmt(c.total_nuevo)}\n"+tr("Instantánea histórica de solo lectura."))
        cab = ("Subpresupuesto base","Código base","Descripción base","Subpresupuesto oferta","Código oferta",
            "Descripción oferta","Ud.","Medición base","Medición oferta","PU base","PU oferta",
            "Importe base","Importe oferta","Diferencia","Efecto medición","Efecto precio","Estado")
        self.tabla.setColumnCount(len(cab))
        self.tabla.setHorizontalHeaderLabels([tr(x) for x in cab])
        self.tabla.setRowCount(len(c.filas))
        for i,f in enumerate(c.filas):
            a,b = f.base,f.nueva
            valores = [a.sub if a else "",a.codigo if a else "",a.descripcion if a else "",
                b.sub if b else "",b.codigo if b else "",b.descripcion if b else "",
                (b or a).unidad,str(a.medicion) if a else "",str(b.medicion) if b else "",
                str(a.precio) if a else "",str(b.precio) if b else "",
                fmt(a.importe if a else None),fmt(b.importe if b else None),fmt(f.importe),
                fmt(f.efecto_medicion),fmt(f.efecto_precio),tr(f.estado)]
            for j,valor in enumerate(valores):
                CompararOfertasDialog._celda(self.tabla,i,j,valor)

    def exportar_informe(self):
        exportar_informe_dialogo(self,self.archivo)

    def homogeneizacion(self):
        ofertas = self.archivo.ofertas
        HomogeneizarOfertasDialog(tuple(o.comparacion for o in ofertas),self,
            ajustes=tuple(o.ajustes for o in ofertas),historicos=tuple(o.homogeneizacion for o in ofertas)).exec()

    def capitulos(self):
        ofertas = self.archivo.ofertas
        CompararCapitulosDialog(tuple(o.comparacion for o in ofertas),self,
            historicos={"referencia":tuple(o.capitulos_referencia for o in ofertas),
                        "original":tuple(o.capitulos_originales for o in ofertas)}).exec()

    def recursos(self):
        CompararRecursosDialog(tuple(o.recursos for o in self.archivo.ofertas),self).exec()

    def descompuestos(self):
        CompararDescompuestosDialog(tuple(o.descompuestos for o in self.archivo.ofertas),self).exec()


def exportar_vigente_dialogo(parent,ids,comparaciones):
    try:
        archivo = capturar_comparacion_vigente(parent.pid,ids,parent.usuario,comparaciones,
            {k:v for k,v in parent.ajustes_alcance.items() if k in ids})
    except ComparacionInvalida as e:
        QMessageBox.warning(parent,tr("Exportar informe"),str(e))
        return
    exportar_informe_dialogo(parent,archivo)


def exportar_informe_dialogo(parent,archivo):
    from pathlib import Path
    from core.reportes_comparativos import INFORMES, exportar_comparacion
    from ingepresupuestos.api import ErrorComplemento
    claves = list(INFORMES)
    claves.append('dinamico')
    etiquetas = [tr(INFORMES[k]) if k in INFORMES else tr('Excel dinámico (simulación completa)') for k in claves]
    elegido,ok = QInputDialog.getItem(parent,tr("Exportar informe comparativo"),
        tr("Contenido del informe"),etiquetas,len(etiquetas)-2,False)
    if not ok:
        return
    clave = claves[etiquetas.index(elegido)]
    pdf,excel = "PDF (*.pdf)","Excel (*.xlsx)"
    destino,filtro = QFileDialog.getSaveFileName(parent,tr("Guardar informe"),"comparativo",
        excel if clave=="dinamico" else pdf+";;"+excel)
    if not destino:
        return
    ruta = Path(destino)
    ext = ".xlsx" if filtro==excel else ".pdf"
    if not ruta.suffix:
        ruta = ruta.with_suffix(ext)
        if ruta.exists() and QMessageBox.question(parent,tr("Sobrescribir"),
                tr("El archivo existe. ¿Desea sustituirlo?"))!=QMessageBox.Yes:
            return
    if ruta.suffix.lower() not in (".pdf",".xlsx"):
        QMessageBox.warning(parent,tr("Exportar informe"),tr("Utilice una extensión PDF o XLSX."))
        return
    try:
        if clave=="dinamico":
            from core.excel_comparativos import exportar_excel_dinamico
            exportar_excel_dinamico(archivo,ruta)
        else:
            exportar_comparacion(archivo,ruta,clave)
    except (ComparacionInvalida,ErrorComplemento,OSError,ValueError) as e:
        QMessageBox.warning(parent,tr("Exportar informe"),str(e))
        return
    QMessageBox.information(parent,tr("Informe exportado"),str(ruta))
