# SPDX-License-Identifier: GPL-3.0-or-later
"""Consulta y archivado de evidencia documental de una certificación IC."""
from pathlib import Path
from PySide6.QtWidgets import (QDialog,QVBoxLayout,QLabel,QPushButton,QTableWidget,
    QTableWidgetItem,QHeaderView,QAbstractItemView,QFileDialog,QMessageBox)
from PySide6.QtCore import Qt
from core.database import get_db
from core.conciliacion_economica_ic import (consultar_economia_ic,archivar_decompte,
                                             filas_evidencia,MAX_PDF)
from utils.i18n import tr


class ConciliacionEconomicaICDialog(QDialog):
    def __init__(self,pid,val_id,usuario,parent=None):
        super().__init__(parent)
        self.pid,self.val_id,self.usuario=pid,val_id,usuario
        self.setWindowTitle(tr('Economía de certificación nativa IC'))
        self.resize(850,640)
        v=QVBoxLayout(self)
        self.aviso=QLabel('')
        self.aviso.setTextFormat(Qt.TextFormat.PlainText)
        self.aviso.setWordWrap(True);v.addWidget(self.aviso)
        self.tabla=QTableWidget(0,2)
        self.tabla.setHorizontalHeaderLabels([tr('Concepto'),tr('Valor documentado / configurado')])
        self.tabla.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.tabla.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        v.addWidget(self.tabla,1)
        self.btn=QPushButton(tr('Contrastar y archivar PDF original…'))
        self.btn.clicked.connect(self.archivar);v.addWidget(self.btn)
        cerrar=QPushButton(tr('Cerrar'));cerrar.clicked.connect(self.reject);v.addWidget(cerrar)
        self.cargar()

    def cargar(self):
        c=get_db()
        self.btn.setEnabled(False);self.tabla.setRowCount(0)
        try:
            p=c.execute('SELECT usuario_id FROM proyectos WHERE id=?',(self.pid,)).fetchone()
            es_propietario=p and self.usuario and p[0]==getattr(self.usuario,'id',None)
            if not p or not self.usuario or not (es_propietario or getattr(self.usuario,'es_admin',False)):
                raise ValueError(tr('Proyecto no disponible.'))
            datos=consultar_economia_ic(c,self.pid,self.val_id)
            if not datos:raise ValueError(tr('No es una certificación nativa congelada.'))
            self.btn.setEnabled(bool(es_propietario and not getattr(self.usuario,'es_invitado',True)))
            self.aviso.setText(f"N.º {datos['numero']} · {datos['fecha']}\n{datos['aviso']}")
            filas=[('Incremento nativo',datos['importe_periodo']),
                   ('Acumulado nativo',datos['importe_acumulado']),
                   ('Impuesto declarado en el período (%)',datos['impuesto_original_pct']),
                   ('Procedencia de la configuración',datos['contexto_configuracion'])]
            cfg=datos['configuracion']
            if cfg:
                filas += [('GG configurados (%)',cfg['gg_pct']),('BI configurado (%)',cfg['bi_pct']),
                          ('Etiqueta de impuesto configurada',cfg['etiqueta_impuesto']),
                          ('Impuesto configurado (%)',cfg['impuesto_pct']),
                          ('Retención configurada (%)',cfg['retencion_pct'])]
            else:filas.append(('Configuración económica','No contrastada'))
            if not datos['evidencias']:
                filas.append(('Evidencias PDF','Ninguna archivada'))
            for e in datos['evidencias']:
                filas.append(('Contraste documental','Conciliado, no equivale a aprobación ni pago'))
                filas.extend(filas_evidencia(e))
            self.tabla.setRowCount(len(filas))
            for i,(k,x) in enumerate(filas):
                self.tabla.setItem(i,0,QTableWidgetItem(tr(k)))
                self.tabla.setItem(i,1,QTableWidgetItem('—' if x is None else str(x)))
            self.tabla.resizeRowsToContents()
        except Exception as exc:self.aviso.setText(str(exc))
        finally:c.close()

    def archivar(self):
        ruta,_=QFileDialog.getOpenFileName(self,tr('PDF de certificación original'),'',
                                           tr('Documento PDF (*.pdf)'))
        if not ruta:return
        if QMessageBox.question(self,tr('Archivar evidencia'),
            tr('Se contrastará el PDF con las partidas e importes originales y se guardará íntegro si coincide. '
               'No se modifica la certificación ni se acredita pago. ¿Continuar?'))!=QMessageBox.Yes:return
        c=get_db()
        try:
            with Path(ruta).open('rb') as f:contenido=f.read(MAX_PDF+1)
            archivar_decompte(c,self.pid,self.val_id,contenido,nombre=Path(ruta).name,
                             propietario_id=getattr(self.usuario,'id',None))
            c.commit()
        except Exception as exc:
            c.rollback();QMessageBox.warning(self,tr('Contraste económico'),str(exc));return
        finally:c.close()
        self.cargar()
