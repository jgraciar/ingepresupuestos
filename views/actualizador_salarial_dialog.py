# SPDX-License-Identifier: GPL-3.0-or-later
"""Actualización explícita del catálogo salarial desde el gestor de complementos."""
from pathlib import Path

from PySide6.QtCore import QThread, Signal, Qt
from PySide6.QtWidgets import (QDialog,QVBoxLayout,QHBoxLayout,QLabel,
    QPlainTextEdit,QPushButton,QComboBox,QFileDialog,QMessageBox)

from core import config
from core.complementos import gestor
from core.almacen_salarial import abrir_almacen_local, combinar_paquete
from core.descarga_salarial import origen_configurado, descargar_paquete
from core.paquetes_salariales import verificar_paquete
from core.salarios_territoriales import catalogo_territorial_versionado
from utils.i18n import tr


class _Descarga(QThread):
    resultado=Signal(object)

    def __init__(self,url,clave,padre):
        super().__init__(padre)
        self.url=url
        self.clave=clave
        self.valor=None

    def run(self):
        try:
            self.valor=descargar_paquete(self.url,self.clave)
        except Exception as e:
            self.valor=e


class ActualizadorSalarialDialog(QDialog):
    def __init__(self,parent=None):
        super().__init__(parent)
        self.setWindowTitle(tr("Catálogo salarial de España"))
        self.resize(690,460)
        self.raiz=config.USER_DATA_DIR/"salarios_paquetes"
        self.almacen=None
        self._pendiente=None
        self._hilo=None
        self._max_version=0
        self._url=None
        l=QVBoxLayout(self)
        nota=QLabel(tr("Las actualizaciones requieren una clave de confianza y confirmación expresa. No modifican documentos anteriores."))
        nota.setWordWrap(True)
        l.addWidget(nota)
        self.estado=QLabel()
        self.estado.setTextFormat(Qt.PlainText)
        self.estado.setWordWrap(True)
        l.addWidget(self.estado)
        h=QHBoxLayout()
        self.btn_local=QPushButton(tr("Comprobar archivo…"))
        self.btn_local.clicked.connect(self._local)
        self.btn_red=QPushButton(tr("Buscar actualización"))
        self.btn_red.clicked.connect(self._descargar)
        h.addWidget(self.btn_local)
        h.addWidget(self.btn_red)
        l.addLayout(h)
        self.detalle=QPlainTextEdit()
        self.detalle.setReadOnly(True)
        l.addWidget(self.detalle,1)
        self.btn_instalar=QPushButton(tr("Instalar actualización"))
        self.btn_instalar.clicked.connect(self._instalar)
        l.addWidget(self.btn_instalar)
        h=QHBoxLayout()
        self.versiones=QComboBox()
        self.btn_restaurar=QPushButton(tr("Restaurar versión"))
        self.btn_restaurar.clicked.connect(self._restaurar)
        h.addWidget(self.versiones,1)
        h.addWidget(self.btn_restaurar)
        l.addLayout(h)
        self.versiones.currentIndexChanged.connect(self._botones)
        cerrar=QPushButton(tr("Cerrar"))
        cerrar.clicked.connect(self.reject)
        l.addWidget(cerrar)
        self._recargar()

    def _permitido(self):
        return gestor.puede_gestionar() and not gestor.modo_seguro()

    def _mensaje(self,texto,icono=QMessageBox.Warning):
        m=QMessageBox(icono,self.windowTitle(),"",QMessageBox.Ok,self)
        m.setTextFormat(Qt.PlainText)
        m.setText(str(texto)[:4000])
        m.exec()

    def _confirmar(self,texto):
        m=QMessageBox(QMessageBox.Question,self.windowTitle(),"",
                      QMessageBox.Yes|QMessageBox.No,self)
        m.setTextFormat(Qt.PlainText)
        m.setText(texto)
        m.setDefaultButton(QMessageBox.No)
        return m.exec()==QMessageBox.Yes

    def _recargar(self):
        self._pendiente=None
        self.almacen=None
        self._url=None
        self._max_version=0
        self.versiones.clear()
        if not self._permitido():
            self.estado.setText(tr("Solo un administrador puede gestionar complementos."))
            self._botones()
            return
        try:
            a=abrir_almacen_local(self.raiz)
            historial=a.versiones()
            activo=a.activo()
            self.almacen=a
            self._max_version=max((p.version for p in historial),default=0)
            for p in reversed(historial):
                self.versiones.addItem(f"{p.version} | {p.publicado}",p.version)
            self.estado.setText(tr("Versión activa: {n}").format(n=activo.version)
                                if activo else tr("Sin paquete activo."))
            self._url=origen_configurado(self.raiz)
            if not self._url:
                self.estado.setText(self.estado.text()+"\n"+tr("No hay origen de descarga configurado."))
        except (OSError,ValueError,TypeError) as e:
            self.estado.setText(str(e))
        self._botones()

    def _botones(self,*_):
        disponible=self._permitido() and self.almacen is not None and self._hilo is None
        self.btn_local.setEnabled(disponible)
        self.btn_red.setEnabled(disponible and bool(self._url))
        self.btn_instalar.setEnabled(disponible and self._pendiente is not None)
        self.btn_restaurar.setEnabled(disponible and self.versiones.count()>0)

    def _previsualizar(self,datos):
        self._pendiente=None
        p=verificar_paquete(datos,self.almacen.clave_publica)
        base=catalogo_territorial_versionado(incluir_paquete=False)
        combinar_paquete(base,p)
        historial=self.almacen.versiones()
        self._max_version=max((x.version for x in historial),default=0)
        lineas=[tr("Versión: {n}").format(n=p.version),p.publicado,
                tr("Referencias: {n}").format(n=p.referencias),
                "SHA-256: "+p.sha256,"Ed25519: "+p.clave_id,
                "",*(n for n,_ in p.archivos)]
        if p.version>self._max_version:
            if historial and (p.publicado<historial[-1].publicado or
                any(dict(p.archivos).get(n)!=b for n,b in historial[-1].archivos)):
                raise ValueError(tr("La actualización no conserva el historial anterior."))
            self._pendiente=(datos,p)
        else:
            lineas.append(tr("No es una versión nueva; use la restauración si procede."))
        self.detalle.setPlainText("\n".join(lineas))
        self._botones()

    def _local(self):
        if not self._permitido() or self.almacen is None:
            return
        ruta,_=QFileDialog.getOpenFileName(self,tr("Comprobar archivo…"),"","JSON (*.json)")
        if not ruta:
            return
        self._pendiente=None
        self.detalle.clear()
        self._botones()
        try:
            with Path(ruta).open("rb") as f:
                self._previsualizar(f.read(16*1024*1024+1))
        except (OSError,ValueError,TypeError) as e:
            self._mensaje(e)

    def _descargar(self):
        if not self._permitido() or not self.almacen or not self._url or self._hilo:
            return
        self._pendiente=None
        self.detalle.setPlainText(tr("Comprobando actualización…"))
        h=_Descarga(self._url,self.almacen.clave_publica,self)
        self._hilo=h
        h.finished.connect(self._descargado)
        self._botones()
        h.start()

    def _descargado(self):
        h=self._hilo
        self._hilo=None
        valor=h.valor
        h.deleteLater()
        self.detalle.clear()
        try:
            if isinstance(valor,Exception):
                raise valor
            if self._permitido():
                self._previsualizar(valor[0])
        except Exception as e:
            self._mensaje(e)
        finally:
            self._botones()

    def _instalar(self):
        if not self._permitido() or not self.almacen or self._pendiente is None:
            return
        datos,p=self._pendiente
        if not self._confirmar(tr("¿Activar la versión {n} del catálogo salarial?").format(n=p.version)):
            return
        if not self._permitido():
            return
        try:
            base=catalogo_territorial_versionado(incluir_paquete=False)
            abrir_almacen_local(self.raiz).instalar(datos,base)
            self.detalle.clear()
            self._recargar()
        except (OSError,ValueError,TypeError) as e:
            self._mensaje(e)
            self._recargar()

    def _restaurar(self):
        if not self._permitido() or not self.almacen or self.versiones.count()==0:
            return
        n=self.versiones.currentData()
        if not self._confirmar(tr("¿Restaurar la versión {n} del catálogo salarial?").format(n=n)):
            return
        if not self._permitido():
            return
        try:
            base=catalogo_territorial_versionado(incluir_paquete=False)
            abrir_almacen_local(self.raiz).restaurar(n,base)
            self.detalle.clear()
            self._recargar()
        except (OSError,ValueError,TypeError) as e:
            self._mensaje(e)
            self._recargar()

    def done(self,r):
        if self._hilo is not None:
            return
        super().done(r)

    def closeEvent(self,e):
        if self._hilo is not None:
            e.ignore()
        else:
            super().closeEvent(e)
