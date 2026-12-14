# SPDX-License-Identifier: GPL-3.0-or-later
"""Presentación y protección contra modificaciones accidentales del XLSX.

La protección sin contraseña no es seguridad ni certificación de integridad.
Las referencias posicionales exigen conservar el orden de las filas.
"""
from openpyxl.styles import PatternFill, Font, Alignment
from openpyxl.formatting.rule import FormulaRule
from openpyxl.worksheet.hyperlink import Hyperlink


def preparar_presentacion(wb):
    from core.excel_comparativos import _hoja,_v
    # Usar el constructor compartido sin alterar las referencias por nombre.
    entrada=_hoja(wb,"Inicio","Simulación económica. Edite únicamente las celdas azules; "
        "las fórmulas y referencias están protegidas contra cambios accidentales.",
        ["Sección","Hoja","Uso"])
    wb.move_sheet(entrada,offset=-wb.index(entrada))
    wb.active=0
    entrada.column_dimensions["A"].width=24
    entrada.column_dimensions["B"].width=36
    entrada.column_dimensions["C"].width=76
    entrada.freeze_panes="A4"
    entrada.sheet_properties.tabColor="17365D"
    secciones={
        "Resumen":("Resultados","Importes originales, simulados, cobertura y conciliación."),
        "Estadística ofertas":("Resultados","Estadística descriptiva y mínimo teórico, sin estimaciones."),
        "Mínimo teórico":("Comparación","Estadística por partida a medición común."),
        "Precios comparables":("Comparación","Importes por partida y oferta admitidos en el mínimo teórico."),
        "Partidas":("Comparación","Mediciones, precios, diferencias y efectos."),
        "Homogeneización":("Comparación","Justificación de omisiones y equivalencias; estimaciones."),
        "Capítulos":("Comparación","Subtotales jerárquicos en ambas agrupaciones."),
        "Materiales":("Recursos","Comparación de consumos y costes directos."),
        "Mano de obra":("Recursos","Comparación de consumos y costes directos."),
        "Maquinaria":("Recursos","Comparación de consumos y costes directos."),
        "Subcontratas":("Recursos","Comparación de consumos y costes directos."),
        "Otros recursos":("Recursos","Porcentajes, subpartidas y residuos."),
        "Descompuestos":("Entradas","Cuadrillas, cantidades, precios y desperdicios."),
        "Datos partidas":("Entradas","Medición, rendimiento y ajuste del precio unitario."),
        "Jornadas":("Entradas","Horas de trabajo por presupuesto."),
        "Parámetros económicos":("Entradas","Reglas del pie y parámetros de cálculo."),
        "Comprobaciones":("Revisión","Identidades económicas y cambios frente al original."),
        "Recursos originales":("Originales","Reparto de recursos de la captura original."),
        "España - presupuesto":("España","PEM, CD/CI, GG, BI, IVA y revisión documental."),
        "España - costes":("España","Clasificación y justificación de costes."),
        "España - indirectos":("España","Contraste de indirectos por unidad de obra."),
        "España - mano de obra":("España","Coste comparable y referencias."),
        "España - coste horario":("España","Modelo anual del coste empresarial."),
        "España - mínimos estatales":("España","Referencias sectoriales publicadas."),
        "España - criterios":("España","Fuentes y alcance de los controles."),
        "Instrucciones":("Ayuda","Reglas de edición y límites del modelo."),
    }
    colores={"Resultados":"17365D","Comparación":"4472C4","Recursos":"508A94",
             "Entradas":"0070C0","Revisión":"806000","Originales":"808080",
             "España":"497D54","Ayuda":"808080"}
    def enlace(c,nombre):
        local="'"+nombre.replace("'","''")+"'!A1"
        c.hyperlink=Hyperlink(ref=c.coordinate,location=local,display=c.value)
        c.font=Font(color="175A9E",underline="single",bold=True)
    for r,ws in enumerate((s for s in wb if s is not entrada and s.sheet_state=="visible"),4):
        grupo,uso=secciones.get(ws.title,("Ayuda","Consultar datos de esta hoja."))
        _v(entrada,r,1,grupo)
        enlace(_v(entrada,r,2,ws.title),ws.title)
        _v(entrada,r,3,uso)
        entrada.cell(r,3).alignment=Alignment(wrap_text=True,vertical="center")
        entrada.row_dimensions[r].height=30
        ws.sheet_properties.tabColor=colores[grupo]
        # El título sirve de vuelta al índice, sin enlaces externos.
        enlace(ws["A1"],"Inicio")
    # Formatos condicionales: la diferencia económica no es un error de
    # cálculo. Solo se resalta como alerta un control incumplido.
    rojo=PatternFill("solid",fgColor="FCE8E6")
    ambar=PatternFill("solid",fgColor="FFF2CC")
    verde=PatternFill("solid",fgColor="E2F0D9")
    def regla(ws,col,formula,fill):
        if ws.max_row>=4:
            ws.conditional_formatting.add(f"{col}4:{col}{ws.max_row}",
                FormulaRule(formula=[formula],fill=fill))
    for nombre,col in (("Resumen","R"),("Comprobaciones","E")):
        ws=wb[nombre]
        regla(ws,col,f'{col}4="REVISAR"',rojo)
        regla(ws,col,f'{col}4="OK"',verde)
    regla(wb["Resumen"],"T",'T4="Pendiente"',rojo)
    regla(wb["Resumen"],"T",'T4="Con estimaciones"',ambar)
    regla(wb["Resumen"],"T",'T4="Completa"',verde)
    regla(wb["Comprobaciones"],"E",'E4="Modificado"',ambar)
    for nombre,col in (("Homogeneización","O"),("Descompuestos","AB"),
                      ("España - presupuesto","AF"),("España - costes","N"),
                      ("España - indirectos","R"),("España - mano de obra","M"),
                      ("España - coste horario","W")):
        if nombre in wb:
            ws=wb[nombre]
            regla(ws,col,f'OR(ISNUMBER(SEARCH("revisar",{col}4)),ISNUMBER(SEARCH("pendiente",{col}4)))',ambar)
    # Excel y Calc: filtrar datos sin cambiar la posición de las filas.
    # No se fija contraseña; el usuario puede quitar la protección, pero
    # las fórmulas dejan de estar garantizadas si reorganiza la estructura.
    for ws in wb:
        ws.protection.sheet=True
        ws.protection.autoFilter=False
        ws.protection.sort=True
        ws.protection.selectLockedCells=False
        ws.protection.selectUnlockedCells=False
        ws.protection.insertRows=True
        ws.protection.deleteRows=True
        ws.protection.insertColumns=True
        ws.protection.deleteColumns=True
        ws.protection.formatCells=True
        ws.protection.formatRows=True
        ws.protection.formatColumns=True
        ws.sheet_view.zoomScale=90 if ws.max_column>10 else 100
        if ws.sheet_state=="visible":
            ws.sheet_properties.pageSetUpPr.fitToPage=True
            # Hojas muy anchas: no comprimir treinta columnas en una
            # página de papel. El PDF estático es la salida de impresión.
            ws.page_setup.fitToWidth=0 if ws.max_column>15 else 1
            ws.page_setup.fitToHeight=0
    wb.security.lockStructure=True
