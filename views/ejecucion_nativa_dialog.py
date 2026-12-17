# SPDX-License-Identifier: GPL-3.0-or-later
from contextlib import closing
from decimal import Decimal
from PySide6.QtWidgets import (QDialog,QVBoxLayout,QLabel,QTabWidget,
    QTableWidget,QTableWidgetItem,QDialogButtonBox,QFormLayout,QLineEdit,
    QSpinBox,QCheckBox,QPushButton)
from utils.i18n import tr

class DialogoEjecucionNativa(QDialog):
    def __init__(self,datos,parent=None,*,proyecto_id=None,permitir_activar=False,saldo=None):
        super().__init__(parent)
        self.proyecto_id=proyecto_id
        self.saldo=saldo
        self.activado=False
        self.setWindowTitle(tr("Certificaciones históricas importadas"))
        self.resize(900,600)
        v=QVBoxLayout(self)
        aviso=QLabel(tr("Saldo histórico confirmado: se incluye en el avance anterior, no en el período actual.") if saldo is not None else tr("Consulta de la fuente original. Estos importes no se incluyen en las valorizaciones activas."))
        aviso.setWordWrap(True)
        v.addWidget(aviso)
        v.addWidget(QLabel(tr("Acumulado certificado: {n}").format(n=datos["acumulado"])))
        if datos["diferencia"] is not None:
            v.addWidget(QLabel(tr("Diferencia con acumulado declarado: {n}").format(n=datos["diferencia"])))
        if datos["sin_asociar"]:
            v.addWidget(QLabel(tr("Registros sin partida inequívoca: {n}").format(n=len(datos["sin_asociar"]))))
        for msg in datos["avisos"]:
            lbl=QLabel(msg)
            lbl.setWordWrap(True)
            v.addWidget(lbl)
        tabs=QTabWidget()
        self.partidas=self._tabla([tr("Código"),tr("Descripción"),tr("Unidad"),tr("Cantidad"),tr("Precio"),tr("Importe")],
            [(x["codigo"],x["descripcion"],x["unidad"],x["cantidad"],x["precio"],x["importe"]) for x in datos["partidas"]])
        self.historial=self._tabla([tr("Posición en el historial"),tr("Acumulado"),tr("IVA (%)")],
            [(x["ordinal"],x["acumulado"],x["impuesto_pct"]) for x in datos["historial"]])
        tabs.addTab(self.partidas,tr("Partidas"))
        tabs.addTab(self.historial,tr("Historial declarado"))
        v.addWidget(tabs,1)
        if saldo is not None:
            v.addWidget(QLabel(tr("Fecha de corte: {fecha} | Última certificación: {n}").format(
                fecha=saldo["fecha_corte"],n=saldo["ultima_certificacion"])))
        elif (permitir_activar and proyecto_id is not None and datos["partidas"]
              and not datos["sin_asociar"] and datos["diferencia"] is not None
              and Decimal(datos["diferencia"])==0 and datos["alcance"]=="presupuesto_indexado"):
            form=QFormLayout()
            self.fecha_corte=QLineEdit()
            self.fecha_corte.setPlaceholderText("AAAA-MM-DD")
            self.ultima=QSpinBox()
            self.ultima.setRange(0,1000000)
            self.ultima.setSpecialValueText(tr("Sin confirmar"))
            form.addRow(tr("Fecha de corte (AAAA-MM-DD)"),self.fecha_corte)
            form.addRow(tr("Última certificación"),self.ultima)
            v.addLayout(form)
            self.confirmacion=QCheckBox(tr("He comprobado documentalmente el acumulado, la fecha y la numeración."))
            v.addWidget(self.confirmacion)
            self.btn_activar=QPushButton(tr("Activar saldo inicial"))
            self.btn_activar.setEnabled(False)
            self.btn_activar.clicked.connect(self._activar)
            self.confirmacion.toggled.connect(self._habilitar_activacion)
            self.fecha_corte.textChanged.connect(self._habilitar_activacion)
            self.ultima.valueChanged.connect(self._habilitar_activacion)
            v.addWidget(self.btn_activar)
            self.error_activacion=QLabel()
            self.error_activacion.setWordWrap(True)
            v.addWidget(self.error_activacion)
        b=QDialogButtonBox(QDialogButtonBox.StandardButton.Close)
        b.rejected.connect(self.reject)
        v.addWidget(b)

    def _habilitar_activacion(self,*_):
        self.btn_activar.setEnabled(self.confirmacion.isChecked()
            and bool(self.fecha_corte.text().strip()) and self.ultima.value()>0)

    def _activar(self):
        if not self.btn_activar.isEnabled() or self.activado:
            return
        from core.database import get_db
        from core.saldo_inicial_cyp import activar_saldo_inicial
        self.btn_activar.setEnabled(False)
        try:
            with closing(get_db()) as c,c:
                self.saldo=activar_saldo_inicial(c,self.proyecto_id,
                    fecha_corte=self.fecha_corte.text().strip(),
                    ultima_certificacion=self.ultima.value(),confirmar=True)
        except Exception as e:
            self.error_activacion.setText(str(e))
            self._habilitar_activacion()
        else:
            self.activado=True
            self.accept()

    def _tabla(self,cab,filas):
        t=QTableWidget(len(filas),len(cab))
        t.setHorizontalHeaderLabels(cab)
        t.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        for i,f in enumerate(filas):
            for j,x in enumerate(f):
                t.setItem(i,j,QTableWidgetItem("—" if x is None else str(x)))
        t.horizontalHeader().setStretchLastSection(True)
        return t
