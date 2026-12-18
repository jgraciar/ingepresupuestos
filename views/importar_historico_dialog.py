# SPDX-License-Identifier: GPL-3.0-or-later
"""Importación con revisión monetaria estricta y trazabilidad."""
from pathlib import Path
from contextlib import closing
from PySide6.QtWidgets import (QDialog,QVBoxLayout,QHBoxLayout,QFormLayout,QLabel,QLineEdit,
    QComboBox,QPushButton,QFileDialog,QPlainTextEdit,QCheckBox)
from utils.i18n import tr
from core.config import MONEDAS
from views.importar_cyp_dialog import _Trabajo


def preparar_historico(ruta,contraste,modo,raiz,aplicar_pie):
    """Resolver automáticamente solo una raíz inequívoca."""
    def leer(p):
        p=Path(p)
        if p.stat().st_size>256*1024*1024:raise ValueError('Archivo superior al límite de lectura.')
        return p.read_bytes()
    b=leer(ruta)
    c=leer(contraste) if modo=='PZH' else None
    if modo=='F10':
        from core.campos_conceptos_modernos import leer_campos_conceptos
        from core.proyecto_moderno_9_2 import preparar_proyecto_f10
        rs=[x.codigo for x in leer_campos_conceptos(b) if x.clase is None]
        preparar=lambda k:preparar_proyecto_f10(b,raiz=k,aplicar_pie=aplicar_pie)
    else:
        d=c if modo=='PZH' else b
        rs=[l.split(b'|')[1].rstrip(b'#') for l in d.splitlines()
            if l.startswith(b'~C|') and l.split(b'|')[1].endswith(b'##')]
        if modo=='PZH':
            from core.proyecto_pzh_contrastado import preparar_proyecto_pzh_contrastado
            preparar=lambda k:preparar_proyecto_pzh_contrastado(b,c,raiz=k)
        elif modo=='BC3':
            from core.proyecto_bc3_conciliado import preparar_proyecto_bc3_conciliado
            preparar=lambda k:preparar_proyecto_bc3_conciliado(b,raiz=k)
        else:raise ValueError('Modalidad no reconocida.')
    if raiz:
        k=raiz.encode('cp1252')
        if k not in rs:raise ValueError('La raíz indicada no pertenece a la obra.')
    elif len(rs)==1:k=rs[0]
    else:raise ValueError('Indique una raíz explícita: '+', '.join(x.decode('cp1252') for x in rs))
    return preparar(k)


class DialogoImportarHistorico(QDialog):
    def __init__(self,parent=None):
        super().__init__(parent)
        self.setWindowTitle(tr('Importar obra conciliada'))
        self.resize(770,590)
        self.vista=None;self.resultado=None;self._trabajo=None;self._fase=None
        layout=QVBoxLayout(self)
        aviso=QLabel(tr('Se conservan los precios declarados y el archivo original. Los descompuestos incompatibles quedan archivados sin modificar el PEM.'))
        aviso.setWordWrap(True);layout.addWidget(aviso)
        form=QFormLayout();layout.addLayout(form)
        self.modo=QComboBox()
        for nombre,k in (('Binario histórico (10/0 y 10/2)','F10'),('PZH con BC3 de contraste','PZH'),('BC3 con precios declarados','BC3')):
            self.modo.addItem(tr(nombre),k)
        form.addRow(tr('Formato'),self.modo)
        self.ruta=QLineEdit();self.elegir=QPushButton(tr('Examinar'))
        fila=QHBoxLayout();fila.addWidget(self.ruta,1);fila.addWidget(self.elegir);form.addRow(tr('Archivo'),fila)
        self.contraste=QLineEdit();self.elegir_bc3=QPushButton(tr('Examinar'))
        fila=QHBoxLayout();fila.addWidget(self.contraste,1);fila.addWidget(self.elegir_bc3);form.addRow(tr('BC3 de contraste'),fila)
        self.raiz=QLineEdit();self.raiz.setPlaceholderText(tr('Automática si existe una sola raíz'))
        form.addRow(tr('Código de raíz'),self.raiz)
        self.moneda=QComboBox();self.moneda.addItems(list(MONEDAS));self.moneda.setCurrentText('Euros')
        form.addRow(tr('Moneda'),self.moneda)
        self.pie=QCheckBox(tr('Aplicar variables económicas declaradas (si están completas)'))
        form.addRow(self.pie)
        self.informe=QPlainTextEdit();self.informe.setReadOnly(True);layout.addWidget(self.informe,1)
        self.saldo=QCheckBox(tr('Activar saldo histórico con corte y número documentalmente confirmados'))
        layout.addWidget(self.saldo);self.saldo.setEnabled(False)
        sf=QFormLayout();layout.addLayout(sf)
        self.fecha=QLineEdit();self.fecha.setPlaceholderText('AAAA-MM-DD');sf.addRow(tr('Fecha de corte'),self.fecha)
        self.numero=QLineEdit();sf.addRow(tr('Última certificación'),self.numero)
        self.riesgo=QCheckBox(tr('Acepto los datos ausentes, los descompuestos archivados y la clasificación provisional.'))
        layout.addWidget(self.riesgo)
        self.estado=QLabel();self.estado.setWordWrap(True);layout.addWidget(self.estado)
        fila=QHBoxLayout();layout.addLayout(fila)
        self.revisar=QPushButton(tr('Revisar'));self.importar=QPushButton(tr('Crear proyecto editable'));self.cancelar=QPushButton(tr('Cancelar'))
        for w in (self.revisar,self.importar,self.cancelar):fila.addWidget(w)
        self.elegir.clicked.connect(lambda:self._elegir(self.ruta))
        self.elegir_bc3.clicked.connect(lambda:self._elegir(self.contraste,'BC3 (*.bc3 *.BC3)'))
        for w in (self.ruta,self.contraste,self.raiz):w.textChanged.connect(self._invalidar)
        self.modo.currentIndexChanged.connect(self._invalidar);self.pie.toggled.connect(self._invalidar)
        self.riesgo.toggled.connect(self._habilitar);self.saldo.toggled.connect(self._habilitar)
        self.fecha.textChanged.connect(self._habilitar);self.numero.textChanged.connect(self._habilitar)
        self.revisar.clicked.connect(self._revisar);self.importar.clicked.connect(self._importar);self.cancelar.clicked.connect(self.reject)
        self._habilitar()

    def _elegir(self,w,filtro='Todos (*)'):
        ruta,_=QFileDialog.getOpenFileName(self,tr('Seleccionar archivo'),'',filtro)
        if ruta:w.setText(ruta)

    def _invalidar(self,*_):
        self.vista=None;self.riesgo.setChecked(False);self.saldo.setChecked(False)
        self.informe.clear();self.estado.clear();self._habilitar()

    def _habilitar(self,*_):
        libre=self._trabajo is None;modo=self.modo.currentData()
        for w in (self.modo,self.ruta,self.elegir,self.raiz,self.moneda,self.riesgo,self.cancelar):w.setEnabled(libre)
        for w in (self.contraste,self.elegir_bc3):w.setEnabled(libre and modo=='PZH')
        self.pie.setEnabled(libre and modo=='F10')
        self.saldo.setEnabled(libre and self.vista is not None and self.vista.acumulado_conciliado is not None)
        for w in (self.fecha,self.numero):w.setEnabled(libre and self.saldo.isEnabled() and self.saldo.isChecked())
        self.revisar.setEnabled(libre and bool(self.ruta.text().strip()) and (modo!='PZH' or bool(self.contraste.text().strip())))
        self.importar.setEnabled(libre and self.vista is not None and self.riesgo.isChecked()
            and (not self.saldo.isChecked() or bool(self.fecha.text().strip() and self.numero.text().strip())))

    def _iniciar(self,fase,funcion):
        self._fase=fase;self._trabajo=_Trabajo(funcion,self);self._trabajo.finished.connect(self._terminado)
        self.estado.setText(tr('Procesando…'));self._habilitar();self._trabajo.start()

    def _revisar(self):
        modo=self.modo.currentData();args=(self.ruta.text().strip(),self.contraste.text().strip(),modo,self.raiz.text().strip(),modo=='F10' and self.pie.isChecked())
        self._invalidar();self._iniciar('revision',lambda:preparar_historico(*args))

    def _importar(self):
        if not self.importar.isEnabled():return
        v=self.vista;moneda=self.moneda.currentText();saldo=self.saldo.isChecked()
        fecha=self.fecha.text().strip();numero=self.numero.text().strip()
        def guardar():
            from core.database import get_db
            from core.proyecto_moderno_9_2 import importar_proyecto_92
            from core.proyecto_pzh_contrastado import importar_proyecto_pzh_contrastado
            from core.proyecto_bc3_conciliado import importar_proyecto_bc3_conciliado
            from core.acumulado_ejecucion_f10 import activar_saldo_inicial_f10
            fn={'F10':importar_proyecto_92,'PZH':importar_proyecto_pzh_contrastado,'BC3':importar_proyecto_bc3_conciliado}[v.formato_origen]
            with closing(get_db()) as c,c:
                c.execute('BEGIN')
                r=fn(c,v,moneda=moneda,confirmar=True,aceptar_acu_parciales=True,aceptar_ausencias_proyectadas=True)
                if saldo:activar_saldo_inicial_f10(c,r['proyecto_id'],fecha_corte=fecha,ultima_certificacion=int(numero),confirmar=True)
                return r
        self._iniciar('importar',guardar)

    def _terminado(self):
        t=self._trabajo
        # finished puede emitirse antes de que Qt termine la limpieza del
        # hilo. Esperar antes de destruir su QObject y habilitar el diálogo.
        t.wait()
        self._trabajo=None
        t.deleteLater()
        if t.error:self.estado.setText(t.error)
        elif self._fase=='revision':
            self.vista=v=t.resultado
            lineas=[f'PEM: {v.pem}',f'{tr("Capítulos")}: {v.capitulos}',f'{tr("Partidas")}: {v.partidas}',
                f'{tr("Mediciones editables")}: {v.mediciones_editables}',f'{tr("Textos")}: {v.textos_concepto}',
                f'{tr("Descompuestos editables")}: {len(v.acu_editables)+len(v.auxiliares_editables)}',
                f'{tr("Descompuestos archivados")}: {len(v.acu_archivados)}',
                f'{tr("Partidas o capítulos con datos ausentes")}: {v.ausencias_presupuesto}',
                f'{tr("Saldo histórico conciliado")}: {v.acumulado_conciliado if v.acumulado_conciliado is not None else "—"}',
                tr('Precisión requerida: 2 decimales en presupuesto y mediciones; 3 en cantidades de ACU.')]
            lineas.extend(k.decode('cp1252')+': '+', '.join(m) for k,m in v.acu_archivados)
            self.informe.setPlainText('\n'.join(lineas));self.estado.setText(tr('Revise el resultado antes de confirmar'))
        else:
            self.resultado=t.resultado;self.accept()
        self._habilitar()

    def reject(self):
        if self._trabajo is None:super().reject()

    def closeEvent(self,event):
        if self._trabajo is not None:event.ignore()
        else:super().closeEvent(event)
