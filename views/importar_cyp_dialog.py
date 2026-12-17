# SPDX-License-Identifier: GPL-3.0-or-later
"""Revisión y confirmación de obras y catálogos DBD/IDX/DAT."""
from contextlib import closing
from decimal import Decimal
from PySide6.QtCore import QThread
from PySide6.QtWidgets import (QDialog,QVBoxLayout,QHBoxLayout,QFormLayout,
    QLabel,QLineEdit,QComboBox,QPushButton,QFileDialog,QPlainTextEdit,
    QDialogButtonBox,QCheckBox,QTableWidget,QTableWidgetItem,QTabWidget)
from utils.i18n import tr
from core.config import MONEDAS
from core.importacion_obra_cyp import (preparar_archivo_obra_cyp,
    leer_preparacion,guardar_archivo_obra_cyp)
from core.importacion_catalogo_cyp import preparar_catalogo_cyp,importar_catalogo_cyp
from core.proyecto_obra_cyp import importar_proyecto_cyp

class _Trabajo(QThread):
    def __init__(self,funcion,parent):
        super().__init__(parent)
        self.funcion=funcion
        self.resultado=None
        self.error=None

    def run(self):
        try:
            self.resultado=self.funcion()
        except Exception as e:
            self.error=str(e)

class DialogoImportarCYP(QDialog):
    def __init__(self,parent=None,*,catalogo=False):
        super().__init__(parent)
        self.catalogo=catalogo
        self.setWindowTitle(tr("Importar catálogo DBD") if catalogo else tr("Importar obra DBD"))
        self.resize(820,610)
        self.preparacion=None
        self.modelo=None
        self.resultado=None
        self._trabajo=None
        self._fase=None
        self._mediciones={}
        layout=QVBoxLayout(self)
        aviso=QLabel(tr("La revisión no modifica los datos existentes. Se conservará la fuente original."))
        aviso.setWordWrap(True)
        layout.addWidget(aviso)
        form=QFormLayout()
        fila=QHBoxLayout()
        self.ruta=QLineEdit()
        self.examinar=QPushButton(tr("Examinar"))
        fila.addWidget(self.ruta,1)
        fila.addWidget(self.examinar)
        form.addRow(tr("Archivo nativo"),fila)
        self.moneda=QComboBox()
        self.moneda.addItems(list(MONEDAS))
        self.moneda.setCurrentText("Euros")
        self.divisa=QLineEdit("EUR")
        self.divisa.setMaxLength(3)
        if catalogo:
            form.addRow(tr("Divisa"),self.divisa)
        else:
            form.addRow(tr("Moneda"),self.moneda)
        layout.addLayout(form)
        self.tabs=QTabWidget()
        self.informe=QPlainTextEdit()
        self.informe.setReadOnly(True)
        self.tabs.addTab(self.informe,tr("Revisión"))
        self.tabla=QTableWidget(0,3)
        self.tabla.setHorizontalHeaderLabels([tr("Código"),tr("Cantidad"),tr("Puesto de medición")])
        self.tabla.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.tabla.horizontalHeader().setStretchLastSection(True)
        if not catalogo:
            self.tabs.addTab(self.tabla,tr("Mediciones"))
        layout.addWidget(self.tabs,1)
        self.aceptar_riesgo=QCheckBox(tr("Acepto las diferencias e incidencias de la revisión") if catalogo
            else tr("Acepto recuperar únicamente los registros indexados; puede faltar información."))
        self.aceptar_riesgo.setVisible(False)
        layout.addWidget(self.aceptar_riesgo)
        self.estado=QLabel()
        self.estado.setWordWrap(True)
        layout.addWidget(self.estado)
        botones=QHBoxLayout()
        self.revisar=QPushButton(tr("Revisar catálogo") if catalogo else tr("Revisar obra"))
        self.archivar=QPushButton(tr("Archivar sin crear proyecto"))
        self.archivar.setVisible(not catalogo)
        self.confirmar=QPushButton(tr("Confirmar e importar") if catalogo else tr("Crear proyecto editable"))
        self.cancelar=QDialogButtonBox(QDialogButtonBox.StandardButton.Cancel)
        for w in (self.revisar,self.archivar,self.confirmar,self.cancelar):
            botones.addWidget(w)
        layout.addLayout(botones)
        self.examinar.clicked.connect(self._elegir)
        self.ruta.textChanged.connect(self._invalidar)
        self.divisa.textChanged.connect(self._invalidar)
        self.moneda.currentIndexChanged.connect(self._invalidar)
        self.aceptar_riesgo.toggled.connect(self._habilitar)
        self.revisar.clicked.connect(self._revisar)
        self.archivar.clicked.connect(self._archivar)
        self.confirmar.clicked.connect(self._confirmar)
        self.cancelar.rejected.connect(self.reject)
        self._habilitar()

    def _elegir(self):
        ruta,_=QFileDialog.getOpenFileName(self,tr("Archivo nativo"),"","DBD (*.dbd *.DBD)")
        if ruta:
            self.ruta.setText(ruta)

    def _invalidar(self,*_):
        self.preparacion=None
        self.modelo=None
        self._mediciones={}
        self.tabla.setRowCount(0)
        self.aceptar_riesgo.setChecked(False)
        self.aceptar_riesgo.hide()
        self.informe.clear()
        self.estado.clear()
        self._habilitar()

    def _habilitar(self,*_):
        libre=self._trabajo is None
        preparado=self.preparacion is not None
        for w in (self.ruta,self.examinar,self.divisa,self.moneda,self.cancelar,
                  self.tabla,self.aceptar_riesgo):
            w.setEnabled(libre)
        self.revisar.setEnabled(libre and bool(self.ruta.text().strip()))
        self.archivar.setEnabled(libre and preparado and not self.catalogo)
        requiere=preparado and (bool(self.preparacion.diferencias or self.preparacion.incidencias)
            if self.catalogo else bool(self.modelo["huecos_no_indexados"]))
        self.confirmar.setEnabled(libre and preparado and
            (not requiere or self.aceptar_riesgo.isChecked()))

    def _iniciar(self,fase,funcion):
        if self._trabajo is not None:
            return
        self._fase=fase
        self._trabajo=_Trabajo(funcion,self)
        self._trabajo.finished.connect(self._terminado)
        self._habilitar()
        self._trabajo.start()

    def _revisar(self):
        self._invalidar()
        ruta=self.ruta.text().strip()
        divisa=self.divisa.text().strip().upper()
        if self.catalogo:
            self._iniciar("revision",lambda:preparar_catalogo_cyp(ruta,divisa=divisa))
        else:
            def preparar():
                p=preparar_archivo_obra_cyp(ruta)
                return p,leer_preparacion(p)
            self._iniciar("revision",preparar)

    def _mostrar_catalogo(self,p):
        lineas=[tr("Conceptos recuperados: {n}").format(n=p.conceptos),
                tr("Relaciones recuperadas: {n}").format(n=p.relaciones),
                tr("Diferencias de precio: {n}").format(n=len(p.diferencias)),
                tr("Incidencias de conversión: {n}").format(n=len(p.incidencias)),
                tr("Código | Declarado | BC3 | Biblioteca")]
        lineas.extend(" | ".join(x) for x in p.diferencias)
        lineas.extend(" | ".join(x) for x in p.incidencias)
        self.informe.setPlainText("\n".join(lineas))
        self.aceptar_riesgo.setVisible(bool(p.diferencias or p.incidencias))

    def _mostrar_obra(self,m):
        eco=m["economia"]
        conf=eco["condiciones"]
        lineas=[tr("Conceptos recuperados: {n}").format(n=len(m["conceptos"])),
            tr("PEM declarado: {n}").format(n=eco["declarado"]),
            tr("PEM recalculado: {n}").format(n=eco["calculado"]),
            tr("Decimales de medición de origen: {n}").format(n=conf["decimales_medicion"]),
            tr("Acumulado certificado: {n}").format(n=m["acumulado_certificado"]),
            tr("Las certificaciones históricas se archivan, no se crean periodos activos."),
            tr("Seleccione expresamente los puestos de medición que correspondan al presupuesto."),
            tr("Bytes no indexados: {n}").format(n=sum(b-a for a,b in m["huecos_no_indexados"]))]
        lineas.extend(m["avisos"])
        for x in eco["capitulos"]:
            if Decimal(x["diferencia"]):
                lineas.append(f'{x["concepto"]}: {x["diferencia"]}')
        self.informe.setPlainText("\n".join(lineas))
        self.aceptar_riesgo.setVisible(bool(m["huecos_no_indexados"]))
        for f in eco["partidas"]:
            k=f["medicion"]
            if not k:
                continue
            mm=m["mediciones"][k]
            puestos=mm.get("puestos",mm.get("cantidades"))
            opciones=[(i,x) for i,x in enumerate(puestos) if x["tabla"]
                      and Decimal(x["cantidad"])==Decimal(f["cantidad"])]
            if not opciones:
                continue
            i=self.tabla.rowCount()
            self.tabla.insertRow(i)
            codigo=bytes.fromhex(f["concepto"])[2:].decode("cp1252",errors="replace")
            self.tabla.setItem(i,0,QTableWidgetItem(codigo))
            self.tabla.setItem(i,1,QTableWidgetItem(f["cantidad"]))
            combo=QComboBox()
            combo.addItem(tr("Conservar solo en el archivo"),None)
            for pos,x in opciones:
                combo.addItem(f'{pos+1}: {x["cantidad"]} ({x["tabla"]})',pos)
            self.tabla.setCellWidget(i,2,combo)
            self._mediciones[k]=combo

    def _archivar(self):
        if self.preparacion is None or self.catalogo:
            return
        p=self.preparacion
        def guardar():
            from core.database import get_db
            with closing(get_db()) as c,c:
                return {"archivo_id":guardar_archivo_obra_cyp(c,p,confirmar=True)}
        self._iniciar("guardar",guardar)

    def _confirmar(self):
        if self.preparacion is None or not self.confirmar.isEnabled():
            return
        p=self.preparacion
        riesgo=self.aceptar_riesgo.isChecked()
        if self.catalogo:
            self._iniciar("guardar",lambda:importar_catalogo_cyp(
                p,confirmar=True,aceptar_diferencias=riesgo))
        else:
            moneda=self.moneda.currentText()
            seleccion={k:w.currentData() for k,w in self._mediciones.items()
                       if w.currentData() is not None}
            def guardar():
                from core.database import get_db
                with closing(get_db()) as c,c:
                    return importar_proyecto_cyp(c,p,confirmar=True,moneda=moneda,
                        seleccion_mediciones=seleccion,aceptar_recuperacion_indexada=riesgo)
            self._iniciar("guardar",guardar)

    def _terminado(self):
        trabajo=self._trabajo
        self._trabajo=None
        trabajo.deleteLater()
        if trabajo.error:
            self.estado.setText(trabajo.error)
        elif self._fase=="revision":
            if self.catalogo:
                self.preparacion=trabajo.resultado
                self._mostrar_catalogo(self.preparacion)
            else:
                self.preparacion,self.modelo=trabajo.resultado
                self._mostrar_obra(self.modelo)
            self.estado.setText(tr("Revise el resultado antes de confirmar"))
        else:
            self.resultado=trabajo.resultado
            self.accept()
        self._habilitar()

    def reject(self):
        if self._trabajo is None:
            super().reject()

    def closeEvent(self,event):
        if self._trabajo is not None:
            event.ignore()
        else:
            super().closeEvent(event)
