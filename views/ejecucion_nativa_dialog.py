# SPDX-License-Identifier: GPL-3.0-or-later
from PySide6.QtWidgets import (QDialog,QVBoxLayout,QLabel,QTabWidget,
    QTableWidget,QTableWidgetItem,QDialogButtonBox)
from utils.i18n import tr

class DialogoEjecucionNativa(QDialog):
    def __init__(self,datos,parent=None):
        super().__init__(parent)
        self.setWindowTitle(tr("Certificaciones históricas importadas"))
        self.resize(900,600)
        v=QVBoxLayout(self)
        aviso=QLabel(tr("Consulta de la fuente original. Estos importes no se incluyen en las valorizaciones activas."))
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
        b=QDialogButtonBox(QDialogButtonBox.StandardButton.Close)
        b.rejected.connect(self.reject)
        v.addWidget(b)

    def _tabla(self,cab,filas):
        t=QTableWidget(len(filas),len(cab))
        t.setHorizontalHeaderLabels(cab)
        t.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        for i,f in enumerate(filas):
            for j,x in enumerate(f):
                t.setItem(i,j,QTableWidgetItem("—" if x is None else str(x)))
        t.horizontalHeader().setStretchLastSection(True)
        return t
