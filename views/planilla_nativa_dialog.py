# SPDX-License-Identifier: GPL-3.0-or-later
"""Selección del editor por procedencia; PZH y BC3 con subtotales protegidos."""
from PySide6.QtCore import Qt
from PySide6.QtWidgets import (QDialog, QVBoxLayout, QLabel, QTableWidget,
    QTableWidgetItem, QHeaderView, QDialogButtonBox, QMessageBox)
from core.database import get_db
from core.interfaz_planillas_nativas import (tipo_planilla, leer_planilla,
    texto_dimension, interpretar_dimension, previsualizar, guardar_planilla)
from utils.i18n import tr


class PlanillaSubtotalesDialog(QDialog):
    def __init__(self, partida, tipo, parent=None, editable=True):
        super().__init__(parent)
        self.partida, self.tipo, self.editable = partida, tipo, editable
        conn = get_db()
        try:
            self.grupo = leer_planilla(conn, partida, tipo)
        finally:
            conn.close()
        self.cambios = {}
        self.actual = self.grupo['actual']
        self._cargando = False
        self.setWindowTitle(tr('Medición nativa') + ' — ' + tipo.upper())
        self.resize(960, 520)
        layout = QVBoxLayout(self)
        nota = QLabel(tr('Unidades, largo, ancho y alto. Vacío y cero son distintos. '
                         'Las marcas, los parciales y los subtotales se conservan o recalculan; '
                         'no se pueden insertar, borrar ni reordenar filas. Las modificaciones respetan los dos '
                         'decimales y los comentarios de hasta 64 bytes CP1252 del BC3 contrastado.'))
        nota.setWordWrap(True)
        layout.addWidget(nota)
        self.tabla = QTableWidget(len(self.actual['filas']), 9)
        self.tabla.setHorizontalHeaderLabels([tr('Fila'), tr('Marca'), tr('Comentario'),
            tr('Unidades'), tr('Largo'), tr('Ancho'), tr('Alto'), tr('Parcial'), tr('Subtotal')])
        self.tabla.verticalHeader().hide()
        self.tabla.horizontalHeader().setSectionResizeMode(2, QHeaderView.Stretch)
        for c in (0, 1, 3, 4, 5, 6, 7, 8):
            self.tabla.horizontalHeader().setSectionResizeMode(c, QHeaderView.ResizeToContents)
        self.tabla.itemChanged.connect(self._cambio)
        layout.addWidget(self.tabla, 1)
        self.total = QLabel()
        layout.addWidget(self.total)
        botones = QDialogButtonBox(QDialogButtonBox.Save | QDialogButtonBox.Cancel
                                   if editable else QDialogButtonBox.Close)
        botones.rejected.connect(self.reject)
        if editable:
            self.guardar = botones.button(QDialogButtonBox.Save)
            self.guardar.clicked.connect(self._guardar)
        layout.addWidget(botones)
        self._pintar()

    def _pintar(self):
        self._cargando = True
        try:
            for r, f in enumerate(self.actual['filas']):
                marca = tr('Subtotal') if f['indicador'] == 2 else ''
                textos = [str(r + 1), marca, bytes.fromhex(f['comentario_hex']).decode('cp1252'),
                          *(texto_dimension(x) for x in f['dimensiones']),
                          texto_dimension(f['parcial']), texto_dimension(f['subtotal'])]
                for c, t in enumerate(textos):
                    it = self.tabla.item(r, c)
                    if it is None:
                        it = QTableWidgetItem()
                        self.tabla.setItem(r, c, it)
                    it.setText(t)
                    it.setFlags(Qt.ItemIsSelectable | Qt.ItemIsEnabled |
                                (Qt.ItemIsEditable if self.editable and 2 <= c <= 6 else Qt.NoItemFlags))
                    if c >= 3:
                        it.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)
                    if c == 0:
                        it.setToolTip(tr('Identificador de origen: {n}').format(n=f['identificador']))
            self.total.setText(tr('Total: {q}').format(q=texto_dimension(self.actual['total'])))
            if self.editable:
                self.guardar.setEnabled(bool(self.cambios))
        finally:
            self._cargando = False

    def _cambio(self, it):
        if self._cargando or not self.editable:
            return
        f = self.actual['filas'][it.row()]
        i, c = f['identificador'], it.column()
        e = dict(self.cambios.get(i, {}))
        try:
            if c == 2:
                e['comentario'] = it.text()
            elif 3 <= c <= 6:
                dims = f['dimensiones'].copy()
                dims[c-3] = interpretar_dimension(it.text(), self.tipo)
                e['dimensiones'] = dims
            else:
                raise ValueError(tr('Celda no editable.'))
            anterior = self.grupo['actual']['filas'][it.row()]
            if 'comentario' in e and e['comentario'] == bytes.fromhex(anterior['comentario_hex']).decode('cp1252'):
                del e['comentario']
            if 'dimensiones' in e and e['dimensiones'] == anterior['dimensiones']:
                del e['dimensiones']
            cambios = dict(self.cambios)
            if e:
                cambios[i] = e
            else:
                cambios.pop(i, None)
            actual = previsualizar(self.grupo, cambios, self.tipo)
            self.cambios, self.actual = cambios, actual
        except (ValueError, ArithmeticError) as exc:
            QMessageBox.warning(self, tr('Medición no válida'), str(exc))
        self._pintar()

    def _guardar(self):
        if not self.editable or not self.cambios:
            return
        conn = get_db()
        try:
            conn.execute('BEGIN IMMEDIATE')
            guardar_planilla(conn, self.partida, self.tipo, self.grupo, self.cambios)
            conn.commit()
        except Exception as exc:
            conn.rollback()
            QMessageBox.warning(self, tr('No se pudo guardar'), str(exc))
            return
        finally:
            conn.close()
        self.cambios.clear()
        self.accept()

    def reject(self):
        if self.cambios and QMessageBox.question(self, tr('Descartar cambios'),
                tr('Hay cambios sin guardar. ¿Descartarlos?'),
                QMessageBox.Yes | QMessageBox.No, QMessageBox.No) != QMessageBox.Yes:
            return
        super().reject()


def abrir_planilla_nativa(parent, partida, editable):
    try:
        conn = get_db()
        try:
            tipo = tipo_planilla(conn, partida)
        finally:
            conn.close()
        if tipo == 'ole':
            from views.planilla_nativa_ole_dialog import abrir_planilla_nativa_ole
            return abrir_planilla_nativa_ole(parent, partida, editable)
        if tipo in ('pzh', 'bc3'):
            return bool(PlanillaSubtotalesDialog(partida, tipo, parent, editable).exec())
        raise ValueError(tr('No existe una planilla nativa para esta partida.'))
    except Exception as exc:
        QMessageBox.warning(parent, tr('Medición nativa'), str(exc))
        return False
