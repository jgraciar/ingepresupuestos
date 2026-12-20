# SPDX-License-Identifier: GPL-3.0-or-later
"""Editor específico de planillas nativas: no usa la aritmética ordinaria."""
from decimal import Decimal
import re
import sqlite3
from PySide6.QtCore import Qt
from PySide6.QtWidgets import (QDialog, QVBoxLayout, QHBoxLayout, QLabel,
    QTableWidget, QTableWidgetItem, QHeaderView, QDialogButtonBox, QMessageBox,
    QAbstractItemView)
from core.database import get_db
from core.revision_mediciones_ole import editar_detalle_ole
from core.planilla_nativa_ole import leer_planilla_ole, guardar_ediciones_planilla_ole
from utils.i18n import tr


def texto_decimal(v):
    # Sin miles ni redondeo: distingue ausencia de cero, admite exponentes
    # de la fuente y el separador decimal español al introducir valores.
    return '' if v is None else str(v).replace('.',',')


def dimension_decimal(texto):
    s=texto.strip().replace(',','.')
    if not re.fullmatch(r'[+-]?(?:[0-9]+(?:\.[0-9]*)?|\.[0-9]+)(?:[eE][+-]?[0-9]+)?',s):
        raise ValueError(tr('Introduzca un número decimal sin separadores de miles.'))
    if len(s)>24:
        raise ValueError(tr('Dimensión demasiado larga.'))
    return str(Decimal(s))


class PlanillaNativaOLEDialog(QDialog):
    def __init__(self, partida_id, parent=None, editable=True):
        super().__init__(parent)
        self.partida_id=partida_id
        self.editable=editable
        self.cambios=[]
        self._cargando=True
        conn=get_db()
        try:
            self.grupo=leer_planilla_ole(conn,partida_id)
        finally:
            conn.close()
        self.version=self.grupo['version']
        self.setWindowTitle(tr('Medición nativa'))
        self.resize(960,520)
        layout=QVBoxLayout(self)
        cab=QLabel(tr('Relación {r} · precisión {n} decimales').format(
            r=self.grupo['relacion'],n=self.grupo['precision']))
        layout.addWidget(cab)
        info=QLabel(tr('A: unidades; B: largo; C: ancho; D: alto. Los ceros no se convierten en celdas vacías. '
                       'En E se mantiene la expresión del grupo; G y P se conservan.'))
        info.setWordWrap(True);layout.addWidget(info)
        self.tabla=QTableWidget(0,8)
        self.tabla.setHorizontalHeaderLabels([tr('Fila'),tr('Marca'),tr('Comentario / fórmula'),
                                             'A','B','C','D',tr('Parcial')])
        self.tabla.setSelectionMode(QAbstractItemView.SingleSelection)
        self.tabla.verticalHeader().hide()
        self.tabla.horizontalHeader().setSectionResizeMode(2,QHeaderView.Stretch)
        for c in (0,1,3,4,5,6,7):
            self.tabla.horizontalHeader().setSectionResizeMode(c,QHeaderView.ResizeToContents)
        self.tabla.itemChanged.connect(self._cambio)
        layout.addWidget(self.tabla,1)
        barra=QHBoxLayout();self.total=QLabel();barra.addWidget(self.total);barra.addStretch(1)
        self.estado=QLabel();barra.addWidget(self.estado);layout.addLayout(barra)
        botones=QDialogButtonBox(QDialogButtonBox.Save | QDialogButtonBox.Cancel if editable
                                 else QDialogButtonBox.Close)
        botones.rejected.connect(self.reject)
        if editable:
            self.guardar=botones.button(QDialogButtonBox.Save)
            self.guardar.setText(tr('Guardar cambios'))
            self.guardar.clicked.connect(self._guardar)
            self.guardar.setEnabled(False)
        layout.addWidget(botones)
        self._pintar()

    def _pintar(self):
        self._cargando=True
        try:
            fs=self.grupo['actual']['filas'];self.tabla.setRowCount(len(fs))
            for r,f in enumerate(fs):
                marca=f['marca'];formula=f['formula_hex']
                textos=[str(f['fila']),chr(marca) if marca else '',f['comentario_cp1252'],
                        *(texto_decimal(v) for v in f['dimensiones']),
                        texto_decimal(f['parcial_redondeado'])]
                for c,t in enumerate(textos):
                    it=self.tabla.item(r,c)
                    if it is None:
                        it=QTableWidgetItem();self.tabla.setItem(r,c,it)
                    it.setText(t)
                    ed=self.editable and (c==2 or 3<=c<=6 and marca in (0,69)
                                               and f['dimensiones'][c-3] is not None)
                    it.setFlags(Qt.ItemIsSelectable | Qt.ItemIsEnabled |
                                (Qt.ItemIsEditable if ed else Qt.NoItemFlags))
                    if c>=3:it.setTextAlignment(Qt.AlignRight|Qt.AlignVCenter)
                    if formula:
                        it.setToolTip(tr('Expresión activa: {f}').format(f=bytes.fromhex(formula).decode('ascii')))
                    else:it.setToolTip('')
            self.total.setText(tr('Total: {q}').format(q=texto_decimal(self.grupo['actual']['total'])))
            self.estado.setText(tr('Cambios sin guardar') if self.cambios else '')
            if self.editable:self.guardar.setEnabled(bool(self.cambios))
        finally:
            self._cargando=False

    def _cambio(self,it):
        if self._cargando or not self.editable:return
        r,c=it.row(),it.column()
        f=self.grupo['actual']['filas'][r]
        e={'fila':f['fila']}
        try:
            if c==2:
                e['comentario']=it.text()
            elif 3<=c<=6 and f['marca'] in (0,69) and f['dimensiones'][c-3] is not None:
                dims=f['dimensiones'].copy()
                dims[c-3]=dimension_decimal(it.text())
                e['dimensiones']=dims
            else:
                raise ValueError(tr('Celda no editable.'))
            actual=editar_detalle_ole(self.grupo,**e)
            if actual!=self.grupo['actual']:
                self.grupo['actual']=actual
                self.cambios.append(e)
        except (ValueError,ArithmeticError) as exc:
            QMessageBox.warning(self,tr('Medición no válida'),str(exc))
        self._pintar()

    def _guardar(self):
        if not self.editable or not self.cambios:return
        conn=get_db()
        try:
            conn.execute('BEGIN IMMEDIATE')
            from core.config import puede_editar
            estado=conn.execute("""SELECT p.estado FROM proyectos p JOIN partidas a
                    ON a.proyecto_id=p.id WHERE a.id=?""",(self.partida_id,)).fetchone()
            if estado is None or not puede_editar(estado[0] or 'elaboracion','presupuesto'):
                raise ValueError(tr('El presupuesto ya no admite edición.'))
            result=guardar_ediciones_planilla_ole(conn,self.partida_id,self.cambios,version=self.version)
            if result['actual']!=self.grupo['actual']:
                raise ValueError(tr('El cálculo guardado no coincide con la previsualización.'))
            conn.commit()
        except Exception as exc:
            conn.rollback()
            QMessageBox.warning(self,tr('No se pudo guardar'),str(exc))
            return
        finally:
            conn.close()
        self.cambios.clear()
        self.accept()

    def reject(self):
        if self.cambios and QMessageBox.question(self,tr('Descartar cambios'),
                tr('Hay cambios sin guardar. ¿Descartarlos?'),
                QMessageBox.Yes|QMessageBox.No,QMessageBox.No)!=QMessageBox.Yes:
            return
        super().reject()


def abrir_planilla_nativa_ole(parent,partida,editable):
    """Devuelve True solo al guardar una edición; informa de errores de lectura."""
    try:
        return bool(PlanillaNativaOLEDialog(partida,parent,editable).exec())
    except (ValueError,RuntimeError, sqlite3.Error) as exc:
        QMessageBox.warning(parent,tr('Medición nativa'),str(exc))
        return False
