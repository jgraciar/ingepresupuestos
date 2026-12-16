# SPDX-License-Identifier: GPL-3.0-or-later
"""Consulta paginada de los modelos nativos recuperados."""
from PySide6.QtWidgets import (QDialog,QVBoxLayout,QHBoxLayout,QComboBox,
    QLineEdit,QTableWidget,QTableWidgetItem,QPushButton,QLabel,QFileDialog,
    QMessageBox,QAbstractItemView)
from utils.i18n import tr
from core.catalogos_archivados_v8 import (listar_catalogos_v8,cargar_catalogo_v8,
    buscar_conceptos_v8,exportar_catalogo_archivado_v8,incorporar_simple_v8)


class DialogoCatalogosV8(QDialog):
    def __init__(self,parent=None):
        super().__init__(parent)
        self.setWindowTitle(tr("Catálogos nativos V8 archivados"))
        self.resize(900,620)
        self.modelo=None
        self.mapa={}
        self.filas=[]
        self.inicio=0
        self.modificado=False
        layout=QVBoxLayout(self)
        self.catalogo=QComboBox()
        layout.addWidget(self.catalogo)
        self.buscar=QLineEdit()
        self.buscar.setPlaceholderText(tr("Buscar por código o descripción"))
        layout.addWidget(self.buscar)
        self.tabla=QTableWidget(0,5)
        self.tabla.setHorizontalHeaderLabels([tr("Código"),tr("Descripción"),
            tr("Unidad"),tr("Precio declarado"),tr("Estado")])
        self.tabla.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.tabla.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.tabla.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.tabla.horizontalHeader().setStretchLastSection(True)
        layout.addWidget(self.tabla,1)
        self.estado=QLabel()
        layout.addWidget(self.estado)
        fila=QHBoxLayout()
        self.anterior=QPushButton(tr("Anterior"))
        self.siguiente=QPushButton(tr("Siguiente"))
        self.incorporar=QPushButton(tr("Incorporar concepto simple"))
        self.exportar=QPushButton(tr("Exportar modelo recuperado"))
        for b in (self.anterior,self.siguiente,self.incorporar,self.exportar):
            fila.addWidget(b)
        layout.addLayout(fila)
        self.catalogo.currentIndexChanged.connect(self._cargar)
        self.buscar.textChanged.connect(self._reiniciar)
        self.anterior.clicked.connect(lambda:self._pagina(-100))
        self.siguiente.clicked.connect(lambda:self._pagina(100))
        self.incorporar.clicked.connect(self._incorporar)
        self.exportar.clicked.connect(self._exportar)
        self.tabla.itemSelectionChanged.connect(self._seleccion)
        self.catalogo.blockSignals(True)
        for c in listar_catalogos_v8():
            self.catalogo.addItem(f'{c["raiz"]} · {c["creado"]} · #{c["id"]}',c["id"])
        self.catalogo.blockSignals(False)
        self._cargar()

    def _cargar(self,*_):
        self.modelo=None
        self.mapa={}
        self.padres=set()
        try:
            if self.catalogo.currentData() is not None:
                self.modelo,self.mapa=cargar_catalogo_v8(self.catalogo.currentData())
                self.padres={r["padre"] for r in self.modelo["relaciones_ordenadas"]}
        except Exception as e:
            QMessageBox.warning(self,tr("Error"),str(e))
        self._reiniciar()

    def _reiniciar(self,*_):
        self.inicio=0
        self._mostrar()

    def _pagina(self,paso):
        self.inicio=max(0,self.inicio+paso)
        self._mostrar()

    def _mostrar(self):
        r=buscar_conceptos_v8(self.modelo,self.mapa,texto=self.buscar.text(),
            inicio=self.inicio) if self.modelo is not None else {"total":0,"filas":[]}
        self.filas=r["filas"]
        self.tabla.setRowCount(len(self.filas))
        for i,c in enumerate(self.filas):
            estado=(tr("En biblioteca") if c["cu_id"] is not None else
                    tr("Sin precio") if c["precio"] is None else
                    tr("En revisión") if c["estado"]=="revision" else tr("Archivado"))
            for j,valor in enumerate((c["codigo"],c["resumen"],c["unidad"],
                                       c["precio"] or "",estado)):
                self.tabla.setItem(i,j,QTableWidgetItem(valor))
        self.estado.setText(f'{self.inicio+1 if self.filas else 0}–{self.inicio+len(self.filas)} / {r["total"]}')
        self.anterior.setEnabled(self.inicio>0)
        self.siguiente.setEnabled(self.inicio+100<r["total"])
        self.exportar.setEnabled(self.modelo is not None)
        self.tabla.clearSelection()
        self._seleccion()

    def _seleccion(self):
        i=self.tabla.currentRow()
        c=self.filas[i] if 0<=i<len(self.filas) and self.tabla.selectedItems() else None
        self.incorporar.setEnabled(bool(c and c["estado"]=="precio"
            and c["precio"] is not None and c["tipo"] in (5,6,7,8)
            and c["cu_id"] is None and c["codigo"] not in self.padres))

    def _incorporar(self):
        i=self.tabla.currentRow()
        if not self.incorporar.isEnabled() or not 0<=i<len(self.filas):
            return
        c=self.filas[i]
        if QMessageBox.question(self,tr("Incorporar concepto simple"),
                f'{c["codigo"]} · {c["resumen"]}\n{c["precio"]} {c["unidad"]}',
                QMessageBox.StandardButton.Yes|QMessageBox.StandardButton.No
                )!=QMessageBox.StandardButton.Yes:
            return
        try:
            r=incorporar_simple_v8(self.catalogo.currentData(),c["codigo"],confirmar=True)
            self.modificado=True
            QMessageBox.information(self,tr("Importación completa"),
                                    tr("Concepto incorporado: {n}").format(n=r["id"]))
        except Exception as e:
            QMessageBox.warning(self,tr("Error"),str(e))

    def _exportar(self):
        ruta,_=QFileDialog.getSaveFileName(self,tr("Exportar modelo recuperado"),
                                          "catalogo_v8.json","JSON (*.json)")
        if not ruta:
            return
        try:
            exportar_catalogo_archivado_v8(self.catalogo.currentData(),ruta)
            self.estado.setText(tr("Informe guardado"))
        except Exception as e:
            QMessageBox.warning(self,tr("Error"),str(e))
