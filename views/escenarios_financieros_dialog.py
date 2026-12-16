# SPDX-License-Identifier: GPL-3.0-or-later
"""Edición explícita y consulta histórica de escenarios financieros."""
from datetime import date
from decimal import Decimal, InvalidOperation
from PySide6.QtWidgets import (QDialog,QVBoxLayout,QHBoxLayout,QFormLayout,QLabel,QLineEdit,
    QComboBox,QTableWidget,QTableWidgetItem,QPushButton,QCheckBox,QMessageBox,
    QAbstractItemView,QFileDialog,QInputDialog)
from PySide6.QtCore import Qt
from core.comparar_presupuestos import (ComparacionInvalida,listar_comparaciones_archivadas,
    recuperar_comparacion_archivada)
from core.archivo_financiero import (guardar_escenario_ofertas,guardar_escenario_tesoreria,
    recuperar_escenario,listar_escenarios)
from core.finanzas_ofertas import Pago,Escenario,analizar_finanzas
from core.tesoreria_obra import Flujo,CLASES,analizar_tesoreria
from core.financiacion_obra import LineaCredito,simular_linea_credito
from core.sensibilidad_financiera import (HipotesisTesoreria, sensibilidad_tesoreria,
    sensibilidad_ofertas)
from utils.i18n import tr
from core.database import get_decimales_ppto

def _fecha(s):
    f=date.fromisoformat(s.strip())
    if f.isoformat()!=s.strip():
        raise ValueError("Fecha: utilice AAAA-MM-DD.")
    return f

def _num(s):
    x=Decimal(s.strip().replace(",","."))
    if not x.is_finite():
        raise ValueError("Importe o tasa no finitos.")
    return x

def _tabla(tabla,cab,filas):
    tabla.setColumnCount(len(cab))
    tabla.setHorizontalHeaderLabels([tr(x) for x in cab])
    tabla.setRowCount(len(filas))
    for i,f in enumerate(filas):
        for j,x in enumerate(f):
            tabla.setItem(i,j,QTableWidgetItem("—" if x is None else str(x)))

def _resultado(tabla,clase,r):
    if clase=="ofertas":
        _tabla(tabla,("Oferta ID","Contrato","Adicionales","Nominal","Valor actual","Máximo diario"),
            [[x.oferta_id,x.total_oferta,x.adicionales,x.total_nominal,x.valor_actual,
              x.desembolso_maximo_diario] for x in r])
    else:
        x=r.get("resultado",r)
        _tabla(tabla,("Mes","Cobros","Pagos","Crédito dispuesto","Amortización","Intereses y comisiones",
            "Saldo sin financiación","Saldo final","Mínimo diario"),
            [[p.mes,p.cobros,p.pagos,p.disposiciones,p.amortizaciones,p.costes_financieros,
              p.saldo_operativo,p.saldo_final,p.saldo_minimo] for p in x["periodos"]])

def _resumen(clase,r):
    if clase=="ofertas":
        return tr("Valor actual del coste; los alcances originales pueden diferir.")
    x=r.get("resultado",r)
    tir=x["tir_operativa"]
    s=(f"Saldo final: {x['saldo_final']} | Necesidad máxima: {x['financiacion_necesaria']} | "
       f"Déficit residual: {x['deficit_residual']} | VAN operativo: {x['van_operativo']} | "
       f"TIR operativa: {tir*100 if tir is not None else x['estado_tir']}"
       +(" %" if tir is not None else ""))
    if "deuda_final" in r:
        s+=f" | Deuda pendiente: {r['deuda_final']} | Costes financieros: {r['costes_financieros']}"
    return s

class EditorFinancieroDialog(QDialog):
    def __init__(self,pid,usuario,clase,archivo=None,parent=None):
        super().__init__(parent)
        if clase not in ("ofertas","tesoreria") or (clase=="ofertas" and archivo is None):
            raise ComparacionInvalida("Origen de escenario no válido.")
        self.pid,self.usuario,self.clase,self.archivo=pid,usuario,clase,archivo
        self.decimales=get_decimales_ppto()
        self.setWindowTitle(tr("Análisis financiero de ofertas" if clase=="ofertas" else "Tesorería de obra"))
        self.resize(1100,750)
        v=QVBoxLayout(self)
        nota=QLabel(tr("Introduzca fechas e importes expresos. No se modifican los presupuestos ni se efectúan pagos."))
        nota.setWordWrap(True)
        v.addWidget(nota)
        form=QFormLayout()
        self.nombre=QLineEdit()
        self.inicio=QLineEdit(date.today().isoformat())
        self.tasa=QLineEdit("0")
        form.addRow(tr("Nombre de serie"),self.nombre)
        form.addRow(tr("Fecha base (AAAA-MM-DD)"),self.inicio)
        form.addRow(tr("Tasa efectiva anual (%)"),self.tasa)
        if clase=="tesoreria":
            self.saldo=QLineEdit("0")
            self.credito=QCheckBox(tr("Simular línea de crédito renovable"))
            self.limite=QLineEdit("0")
            self.tin=QLineEdit("0")
            self.comision=QLineEdit("0")
            self.fin=QLineEdit(date.today().isoformat())
            form.addRow(tr("Saldo inicial"),self.saldo)
            form.addRow(self.credito)
            for nombre,widget in (("Límite",self.limite),("TIN anual (%)",self.tin),
                ("Comisión de apertura (importe)",self.comision),("Fin del horizonte",self.fin)):
                form.addRow(tr(nombre),widget)
                widget.setEnabled(False)
                self.credito.toggled.connect(widget.setEnabled)
        else:
            c=archivo.ofertas[0].comparacion
            info=QLabel(" | ".join(f"#{o.proyecto_id} {o.comparacion.nombre_nuevo}: {o.comparacion.total_nuevo} {c.moneda}" for o in archivo.ofertas))
            info.setWordWrap(True)
            info.setTextFormat(Qt.TextFormat.PlainText)
            v.addWidget(info)
        v.addLayout(form)
        self.mov=QTableWidget(0,5 if clase=="ofertas" else 4)
        self.mov.setHorizontalHeaderLabels([tr(x) for x in
            (("Oferta","Fecha","Clase","Importe","Concepto") if clase=="ofertas"
                else ("Fecha","Clase","Importe","Concepto"))])
        self.mov.horizontalHeader().setStretchLastSection(True)
        v.addWidget(self.mov,2)
        barra=QHBoxLayout()
        for nombre,fn in (("Añadir movimiento",self.agregar),("Quitar movimiento",self.quitar),
                           ("Calcular",self.calcular),("Sensibilidad…",self.abrir_sensibilidad),("Guardar versión",self.guardar)):
            btn=QPushButton(tr(nombre))
            btn.clicked.connect(fn)
            if nombre=="Guardar versión":
                btn.setEnabled(not usuario.es_invitado)
            barra.addWidget(btn)
        v.addLayout(barra)
        self.resumen=QLabel()
        self.resumen.setTextFormat(Qt.TextFormat.PlainText)
        self.resumen.setWordWrap(True)
        v.addWidget(self.resumen)
        self.resultados=QTableWidget()
        self.resultados.setEditTriggers(QAbstractItemView.NoEditTriggers)
        v.addWidget(self.resultados,2)
        cerrar=QPushButton(tr("Cerrar"))
        cerrar.clicked.connect(self.reject)
        v.addWidget(cerrar)
        self.agregar()

    def cargar_version(self, version, duplicar=False):
        if version.clase!=self.clase or version.proyecto_id!=self.pid:
            raise ComparacionInvalida("Origen de escenario no válido.")
        if self.clase=="ofertas" and version.comparacion_id!=self.archivo.id:
            raise ComparacionInvalida("Origen de comparación no válido.")
        e=version.entradas
        self.nombre.setText("" if duplicar else version.nombre)
        self.inicio.setText(e["fecha_base"].isoformat())
        self.tasa.setText(str(e["tasa_anual"]*100))
        self.mov.setRowCount(0)
        if self.clase=="ofertas":
            filas=((esc.oferta_id,p.fecha,"Adicional" if p.adicional else "Contractual",p.importe,p.concepto) for esc in e["escenarios"] for p in esc.pagos)
        else:
            self.decimales=e["decimales"]
            self.saldo.setText(str(e["saldo_inicial"]))
            linea=e["linea"]
            self.credito.setChecked(linea is not None)
            if linea is not None:
                self.limite.setText(str(linea.limite))
                self.tin.setText(str(linea.tin_anual*100))
                self.comision.setText(str(linea.comision_apertura))
                self.fin.setText(linea.fecha_fin.isoformat())
            filas=((f.fecha,f.clase,f.importe,f.concepto) for f in e["flujos"])
        for fila in filas:
            self.agregar()
            i=self.mov.rowCount()-1
            offset=1 if self.clase=="ofertas" else 0
            if offset:
                sel=self.mov.cellWidget(i,0)
                sel.setCurrentIndex(sel.findData(fila[0]))
            fecha,clase,importe,concepto=fila[offset:]
            self.mov.item(i,offset).setText(fecha.isoformat())
            sel=self.mov.cellWidget(i,offset+1)
            sel.setCurrentIndex(sel.findData(clase))
            self.mov.item(i,offset+2).setText(str(importe))
            self.mov.item(i,offset+3).setText(concepto)
        self.resultados.setRowCount(0)
        self.resumen.setText(tr("Entradas históricas recuperadas. Guarde una nueva versión para conservar los cambios."))

    def agregar(self):
        r=self.mov.rowCount()
        self.mov.insertRow(r)
        offset=1 if self.clase=="ofertas" else 0
        if offset:
            sel=QComboBox()
            for o in self.archivo.ofertas:
                sel.addItem(f"#{o.proyecto_id} {o.comparacion.nombre_nuevo}",o.proyecto_id)
            self.mov.setCellWidget(r,0,sel)
        self.mov.setItem(r,offset,QTableWidgetItem(self.inicio.text()))
        sel=QComboBox()
        for x in (("Contractual","Adicional") if offset else CLASES):
            sel.addItem(tr(x),x)
        self.mov.setCellWidget(r,offset+1,sel)
        self.mov.setItem(r,offset+2,QTableWidgetItem(""))
        self.mov.setItem(r,offset+3,QTableWidgetItem(""))

    def quitar(self):
        r=self.mov.currentRow()
        if r>=0:
            self.mov.removeRow(r)

    def entradas(self):
        inicio=_fecha(self.inicio.text())
        tasa=_num(self.tasa.text())/100
        offset=1 if self.clase=="ofertas" else 0
        pagos={o.proyecto_id:[] for o in self.archivo.ofertas} if offset else {}
        flujos=[]
        def txt(i,j):
            x=self.mov.item(i,j)
            return x.text() if x else ""
        for i in range(self.mov.rowCount()):
            f=_fecha(txt(i,offset))
            clase=self.mov.cellWidget(i,offset+1).currentData()
            importe=_num(txt(i,offset+2))
            concepto=txt(i,offset+3)
            if offset:
                pid=self.mov.cellWidget(i,0).currentData()
                pagos[pid].append(Pago(f,importe,concepto,clase=="Adicional"))
            else:
                flujos.append(Flujo(f,clase,importe,concepto))
        if offset:
            return dict(escenarios=tuple(Escenario(pid,tuple(p)) for pid,p in pagos.items()),
                fecha_base=inicio,tasa_anual=tasa)
        linea=(LineaCredito(_num(self.limite.text()),_num(self.tin.text())/100,
                _num(self.comision.text()),_fecha(self.fin.text())) if self.credito.isChecked() else None)
        return dict(flujos=tuple(flujos),fecha_base=inicio,saldo_inicial=_num(self.saldo.text()),
                    tasa_anual=tasa,linea=linea,decimales=self.decimales)

    def evaluar(self,e):
        if self.clase=="ofertas":
            return analizar_finanzas(self.archivo,**e)
        if e["linea"] is not None:
            return simular_linea_credito(e["flujos"],e["fecha_base"],e["saldo_inicial"],e["tasa_anual"],e["linea"],e["decimales"])
        return analizar_tesoreria(**{k:v for k,v in e.items() if k!="linea"})

    def calcular(self):
        try:
            r=self.evaluar(self.entradas())
        except (ValueError,ArithmeticError) as e:
            self.resultados.setRowCount(0)
            self.resumen.setText(str(e))
            return
        _resultado(self.resultados,self.clase,r)
        self.resumen.setText(_resumen(self.clase,r))
        return r

    def calcular_sensibilidad(self, hipotesis):
        """Muestra alternativas independientes sin guardar ni modificar los movimientos."""
        try:
            e=self.entradas()
            if self.clase=="ofertas":
                filas=sensibilidad_ofertas(self.archivo,e["escenarios"],e["fecha_base"],hipotesis)
                cab=("Tasa (%)","Oferta ID","Nominal","Valor actual","Diferencia con mínimo","Menor coste")
                datos=[[r["tasa"]*100,r["oferta_id"],r["nominal"],r["valor_actual"],
                        r["diferencia_minimo"],tr("Sí") if r["menor_coste"] else tr("No")] for r in filas]
            else:
                filas=sensibilidad_tesoreria(**e,hipotesis=hipotesis)
                cab=("Hipótesis","Saldo final","Financiación necesaria","Déficit residual",
                     "VAN operativo","TIR (%)","Costes financieros","Deuda final","Variación VAN","Variación financiación")
                datos=[[r["nombre"],r["saldo_final"],r["necesidad"],r["deficit"],r["van"],
                        None if r["tir"] is None else r["tir"]*100,r["costes_financieros"],
                        r["deuda_final"],r["diferencia_van"],r["diferencia_necesidad"]] for r in filas]
        except (ValueError,ArithmeticError) as e:
            self.resultados.setRowCount(0)
            self.resumen.setText(str(e))
            return
        _tabla(self.resultados,cab,datos)
        self.resumen.setText(tr("Simulación de sensibilidad no archivada. No modifica las entradas originales."))
        return filas

    def abrir_sensibilidad(self):
        if self.clase=="ofertas":
            texto,ok=QInputDialog.getText(self,tr("Sensibilidad de ofertas"),
                tr("Tasas efectivas anuales (%), separadas por punto y coma"),text=self.tasa.text())
            if not ok:
                return
            try:
                tasas=tuple(_num(x)/100 for x in texto.split(";"))
            except (ValueError,ArithmeticError) as e:
                self.resumen.setText(str(e))
                return
            return self.calcular_sensibilidad(tasas)
        dlg=QDialog(self)
        dlg.setWindowTitle(tr("Hipótesis de tesorería"))
        v=QVBoxLayout(dlg)
        nota=QLabel(tr("Una fila por hipótesis. Las tasas se modifican en puntos porcentuales; los costes, en porcentaje relativo."))
        nota.setWordWrap(True)
        v.addWidget(nota)
        tabla=QTableWidget(1,5)
        tabla.setHorizontalHeaderLabels([tr(x) for x in ("Nombre","Retraso (días)",
            "Costes (%)","TIN (p.p.)","Descuento (p.p.)")])
        def agregar():
            i=tabla.rowCount()
            if i>=12:
                return
            tabla.insertRow(i)
            for j,x in enumerate(("", "0", "0", "0", "0")):
                tabla.setItem(i,j,QTableWidgetItem(x))
        for j,x in enumerate(("", "0", "0", "0", "0")):
            tabla.setItem(0,j,QTableWidgetItem(x))
        v.addWidget(tabla)
        barra=QHBoxLayout()
        for nombre,fn in (("Añadir hipótesis",agregar),
            ("Quitar hipótesis",lambda: tabla.removeRow(tabla.currentRow()) if tabla.currentRow()>=0 else None),
            ("Calcular",dlg.accept),("Cancelar",dlg.reject)):
            b=QPushButton(tr(nombre))
            b.clicked.connect(fn)
            barra.addWidget(b)
        v.addLayout(barra)
        dlg.resize(760,340)
        if not dlg.exec():
            return
        try:
            hs=tuple(HipotesisTesoreria(tabla.item(i,0).text(),int(tabla.item(i,1).text()),
                *(_num(tabla.item(i,j).text())/100 for j in (2,3,4))) for i in range(tabla.rowCount()))
        except (ValueError,ArithmeticError) as e:
            self.resumen.setText(str(e))
            return
        return self.calcular_sensibilidad(hs)

    def guardar(self):
        try:
            e=self.entradas()
            if self.clase=="ofertas":
                v=guardar_escenario_ofertas(self.archivo.id,self.usuario,self.nombre.text(),**e)
            else:
                v=guardar_escenario_tesoreria(self.pid,self.usuario,self.nombre.text(),**e)
        except (ValueError,ArithmeticError) as e:
            self.resumen.setText(str(e))
            return
        _resultado(self.resultados,self.clase,v.resultado)
        self.resumen.setText(f"{v.nombre} — v{v.version}\n"+_resumen(self.clase,v.resultado))
        return v

class EscenariosFinancierosDialog(QDialog):
    def __init__(self,pid,usuario,parent=None):
        super().__init__(parent)
        self.pid,self.usuario=pid,usuario
        self.setWindowTitle(tr("Escenarios financieros"))
        self.resize(1100,620)
        v=QVBoxLayout(self)
        barra=QHBoxLayout()
        for nombre,fn in (("Nueva tesorería…",self.nueva_tesoreria),("Nuevo análisis de ofertas…",self.nuevas_ofertas),
                           ("Consultar versión",self.consultar),("Exportar versión…",self.exportar),("Editar versión",lambda: self.editar(False)),("Duplicar escenario",lambda: self.editar(True)),("Actualizar",self.refrescar)):
            b=QPushButton(tr(nombre))
            b.clicked.connect(fn)
            barra.addWidget(b)
        v.addLayout(barra)
        self.lista=QComboBox()
        v.addWidget(self.lista)
        self.resumen=QLabel()
        self.resumen.setTextFormat(Qt.TextFormat.PlainText)
        self.resumen.setWordWrap(True)
        v.addWidget(self.resumen)
        self.tabla=QTableWidget()
        self.tabla.setEditTriggers(QAbstractItemView.NoEditTriggers)
        v.addWidget(self.tabla,1)
        cerrar=QPushButton(tr("Cerrar"))
        cerrar.clicked.connect(self.reject)
        v.addWidget(cerrar)
        self.refrescar()

    def refrescar(self):
        self.lista.clear()
        self.tabla.setRowCount(0)
        self.resumen.clear()
        try:
            for r in listar_escenarios(self.pid,self.usuario):
                self.lista.addItem(f"{r['nombre']} — {r['clase']} — v{r['version']} — {r['creada_utc']}",r["id"])
        except ComparacionInvalida as e:
            self.resumen.setText(str(e))

    def consultar(self):
        if self.lista.currentData() is None:
            return
        try:
            v=recuperar_escenario(self.lista.currentData(),self.usuario)
        except ComparacionInvalida as e:
            self.tabla.setRowCount(0)
            self.resumen.setText(str(e))
            return
        _resultado(self.tabla,v.clase,v.resultado)
        self.resumen.setText(f"{v.nombre} — v{v.version} — {v.moneda}\n"+_resumen(v.clase,v.resultado))
        return v

    def exportar(self):
        if self.lista.currentData() is None:
            return
        try:
            v=recuperar_escenario(self.lista.currentData(),self.usuario)
            ruta,filtro=QFileDialog.getSaveFileName(self,tr("Exportar versión"),"",
                "PDF (*.pdf);;Excel (*.xlsx)")
            if not ruta:
                return
            extension=".xlsx" if "*.xlsx" in filtro else ".pdf"
            if not ruta.lower().endswith(extension):
                ruta+=extension
            e=v.entradas
            if v.clase=="ofertas":
                from core.reportes_financieros import exportar_financiero
                archivo=recuperar_comparacion_archivada(v.comparacion_id,self.usuario)
                exportar_financiero(archivo,**e,ruta=ruta,resultados_archivados=v.resultado)
            else:
                from core.reportes_tesoreria import exportar_tesoreria
                exportar_tesoreria(v.proyecto_id,f"{v.nombre} — v{v.version}",v.moneda,
                    **{k:x for k,x in e.items() if k!="linea"},ruta=ruta,
                    resultado_archivado=v.resultado)
            self.resumen.setText(tr("Versión histórica exportada."))
        except (ValueError,ArithmeticError,OSError) as exc:
            self.resumen.setText(str(exc))

    def editar(self, duplicar=False):
        if self.lista.currentData() is None:
            return
        try:
            v=recuperar_escenario(self.lista.currentData(),self.usuario)
            archivo=(recuperar_comparacion_archivada(v.comparacion_id,self.usuario) if v.clase=="ofertas" else None)
            dlg=EditorFinancieroDialog(self.pid,self.usuario,v.clase,archivo,self)
            dlg.cargar_version(v,duplicar)
            dlg.exec()
            self.refrescar()
        except ComparacionInvalida as e:
            self.resumen.setText(str(e))

    def nueva_tesoreria(self):
        EditorFinancieroDialog(self.pid,self.usuario,"tesoreria",parent=self).exec()
        self.refrescar()

    def nuevas_ofertas(self):
        try:
            registros=listar_comparaciones_archivadas(self.pid,self.usuario)
            if not registros:
                raise ComparacionInvalida("Guarde primero una versión de comparación de ofertas.")
            nombres=[f"{r['nombre']} — v{r['version']} (#{r['id']})" for r in registros]
            elegido,ok=QInputDialog.getItem(self,tr("Comparación archivada"),tr("Origen de ofertas"),nombres,0,False)
            if not ok:
                return
            archivo=recuperar_comparacion_archivada(registros[nombres.index(elegido)]["id"],self.usuario)
            EditorFinancieroDialog(self.pid,self.usuario,"ofertas",archivo,self).exec()
            self.refrescar()
        except ComparacionInvalida as e:
            self.resumen.setText(str(e))
