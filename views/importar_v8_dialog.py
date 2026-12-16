# SPDX-License-Identifier: GPL-3.0-or-later
"""Vista previa y confirmación de importación nativa V8."""
from pathlib import Path
from PySide6.QtCore import QThread, Signal
from PySide6.QtWidgets import (QDialog,QVBoxLayout,QHBoxLayout,QFormLayout,
    QLabel,QLineEdit,QComboBox,QPushButton,QFileDialog,QPlainTextEdit,
    QDialogButtonBox)
from utils.i18n import tr
from core.importacion_biblioteca_v8 import (
    preparar_importacion_v8,importar_preparacion_v8,
    resumen_preparacion_v8,exportar_revision_v8)


class _TrabajoV8(QThread):
    progreso=Signal(str)
    def __init__(self,funcion,parent):
        super().__init__(parent)
        self.funcion=funcion
        self.resultado=None
        self.error=None

    def run(self):
        try:
            self.resultado=self.funcion(self.progreso.emit)
        except Exception as e:
            self.error=str(e)


class DialogoImportarV8(QDialog):
    def __init__(self,parent=None):
        super().__init__(parent)
        self.setWindowTitle(tr("Importar catálogo nativo V8"))
        self.resize(760,560)
        self.preparacion=None
        self.resultado=None
        self._trabajo=None
        self._fase=None
        layout=QVBoxLayout(self)
        layout.addWidget(QLabel(tr("La revisión no modifica la biblioteca. Los datos originales se archivarán junto con la importación.")))
        form=QFormLayout()
        self.ruta=QLineEdit()
        self.examinar=QPushButton(tr("Examinar"))
        fila=QHBoxLayout()
        fila.addWidget(self.ruta,1)
        fila.addWidget(self.examinar)
        form.addRow(tr("Archivo nativo"),fila)
        self.divisa=QLineEdit("EUR")
        self.divisa.setMaxLength(3)
        form.addRow(tr("Divisa"),self.divisa)
        self.precio=QComboBox()
        self.precio.addItem(tr("Recalcular y registrar diferencias"),"recalculado")
        self.precio.addItem(tr("Conservar precios declarados si son compatibles"),"declarado")
        form.addRow(tr("Modo de precio"),self.precio)
        self.modo=QComboBox()
        self.modo.addItem(tr("Duplicar"),"duplicar")
        self.modo.addItem(tr("Actualizar existentes"),"merge")
        self.modo.addItem(tr("Solo nuevos"),"solo_nuevos")
        form.addRow(tr("Modo de importación"),self.modo)
        layout.addLayout(form)
        self.informe=QPlainTextEdit()
        self.informe.setReadOnly(True)
        layout.addWidget(self.informe,1)
        self.estado=QLabel("")
        self.estado.setWordWrap(True)
        layout.addWidget(self.estado)
        botones=QHBoxLayout()
        self.revisar=QPushButton(tr("Revisar catálogo"))
        self.exportar=QPushButton(tr("Guardar informe de revisión"))
        self.confirmar=QPushButton(tr("Confirmar e importar"))
        self.cancelar=QDialogButtonBox(QDialogButtonBox.StandardButton.Cancel)
        for b in (self.revisar,self.exportar,self.confirmar,self.cancelar):
            botones.addWidget(b)
        layout.addLayout(botones)
        self.examinar.clicked.connect(self._elegir)
        self.ruta.textChanged.connect(self._invalidar)
        self.divisa.textChanged.connect(self._invalidar)
        self.precio.currentIndexChanged.connect(self._invalidar)
        self.revisar.clicked.connect(self._revisar)
        self.exportar.clicked.connect(self._exportar)
        self.confirmar.clicked.connect(self._confirmar)
        self.cancelar.rejected.connect(self.reject)
        self._habilitar()

    def _elegir(self):
        ruta,_=QFileDialog.getOpenFileName(self,tr("Archivo nativo"),"",
                                         "PZ8 / PT8 (*.pz8 *.PZ8 *.zip *.ZIP)")
        if ruta:
            self.ruta.setText(ruta)

    def _invalidar(self,*_):
        self.preparacion=None
        self.informe.clear()
        self.estado.clear()
        self._habilitar()

    def _habilitar(self):
        libre=self._trabajo is None
        for w in (self.ruta,self.examinar,self.divisa,self.precio,self.modo,self.revisar,self.cancelar):
            w.setEnabled(libre)
        self.exportar.setEnabled(libre and self.preparacion is not None)
        self.confirmar.setEnabled(libre and self.preparacion is not None)
        self.revisar.setEnabled(libre and bool(self.ruta.text().strip()))

    def _iniciar(self,fase,funcion):
        self._fase=fase
        self._trabajo=_TrabajoV8(funcion,self)
        self._trabajo.progreso.connect(self.estado.setText)
        self._trabajo.finished.connect(self._terminado)
        self._habilitar()
        self._trabajo.start()

    def _revisar(self):
        self._invalidar()
        ruta=self.ruta.text().strip()
        divisa=self.divisa.text().strip().upper()
        precio=self.precio.currentData()
        self._iniciar("revision",lambda progreso:preparar_importacion_v8(
            ruta,divisa=divisa,modo_precio=precio,progreso=progreso))

    def _mostrar_revision(self,p):
        r=resumen_preparacion_v8(p)
        lineas=[
            tr("Conceptos recuperados: {n}").format(n=r["conceptos"]),
            tr("Relaciones recuperadas: {n}").format(n=r["relaciones"]),
            tr("Precios descompuestos que se importarán: {n}").format(n=r["cu"]),
            tr("Conceptos simples conservados en el modelo original: {n}").format(n=r["simples_archivados"]),
            tr("Registros sin precio archivados: {n}").format(n=r["sin_precio_archivados"]),
            tr("Diferencias de precio: {n}").format(n=r["cambios"]),
            tr("Incidencias de conversión: {n}").format(n=r["incidencias"]),
            "",
            tr("Código | Declarado | BC3 | Biblioteca"),
        ]
        lineas.extend(" | ".join(x) for x in p.cambios[:100])
        lineas.append("")
        lineas.extend(f"{n}: {motivo}" for motivo,n in r["tipos_incidencia"].items())
        lineas.append("")
        lineas.append(tr("Guarde el informe para consultar todas las diferencias. Al confirmar acepta los costes efectivos de la biblioteca y las incidencias indicadas."))
        self.informe.setPlainText("\n".join(lineas))

    def _exportar(self):
        if self.preparacion is None:
            return
        ruta,_=QFileDialog.getSaveFileName(self,tr("Guardar informe de revisión"),
                                         "revision_v8.json","JSON (*.json)")
        if not ruta:
            return
        try:
            exportar_revision_v8(self.preparacion,ruta)
        except Exception as e:
            self.estado.setText(str(e))
        else:
            self.estado.setText(tr("Informe guardado"))

    def _confirmar(self):
        if self.preparacion is None:
            return
        p=self.preparacion
        modo=self.modo.currentData()
        self._iniciar("importacion",lambda progreso:importar_preparacion_v8(
            p,confirmar=True,modo=modo,progreso=progreso))

    def _terminado(self):
        trabajo=self._trabajo
        self._trabajo=None
        trabajo.deleteLater()
        if trabajo.error:
            self.estado.setText(trabajo.error)
            self._habilitar()
            return
        if self._fase=="revision":
            self.preparacion=trabajo.resultado
            self._mostrar_revision(self.preparacion)
            self.estado.setText(tr("Revise el resultado antes de confirmar"))
            self._habilitar()
        else:
            self.resultado=trabajo.resultado
            self.accept()

    def reject(self):
        if self._trabajo is None:
            super().reject()

    def closeEvent(self,event):
        if self._trabajo is not None:
            event.ignore()
        else:
            super().closeEvent(event)
