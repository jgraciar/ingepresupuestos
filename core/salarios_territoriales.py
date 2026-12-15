# SPDX-License-Identifier: GPL-3.0-or-later
"""Catálogo territorial versionado. Importes publicados, sin estimar cotizaciones."""
from decimal import Decimal as D

FUENTE_ALICANTE = "https://www.dip-alicante.es/bop2/pdftotal/2025/12/15_238/2025_009075.pdf"
CALENDARIO_ALICANTE = "https://www.dip-alicante.es/bop2/pdftotal/2025/12/15_238/2025_009076.pdf"
CONVENIO_ALICANTE = "03000795011982"
PUBLICACION = "2025-12-15"
# Nivel, salario base (mes o día), plus asistencia, plus transporte,
# hora normal, hora extra, pagas/vacaciones, cómputo anual, plan de pensiones.
# BOP 238, edicto 9075/2025, pp. 6-9. No incluir la tabla base 2024
# sin efectos retroactivos como si fuese una tabla aplicable en 2024.
_DATOS = {
    (2025,"Mensual"): """II 2238.12 15.19 6.24 22.49 23.32 3190.83 39034.99 747.05
III 1818.86 15.19 6.24 18.83 19.54 2614.59 32694.41 621.19
IV 1768.36 15.19 6.24 18.39 19.05 2545.08 31930.38 606.02
V 1632.90 15.19 6.24 17.21 17.85 2358.95 29881.93 565.37
VI 1454.20 15.19 6.24 15.66 16.21 2113.37 27179.49 511.73
VII 1286.03 15.19 6.24 14.19 14.70 1882.24 24636.23 461.24
VIII 1205.63 15.19 6.24 13.49 14.61 1771.74 23420.33 437.11""",
    (2025,"Diario"): """V 46.62 15.19 6.24 15.32 15.89 2042.63 26588.77 500.00
VII 43.36 15.19 6.24 14.44 14.99 1902.15 25075.23 469.88
VIII 41.54 15.19 6.24 13.97 14.48 1833.29 24258.95 453.79
IX 41.15 15.19 6.24 13.87 14.40 1814.87 24073.04 450.06
X 40.75 15.19 6.24 13.76 14.31 1798.52 23889.99 446.40
XI 40.29 15.19 6.24 13.64 14.19 1778.75 23676.58 442.16
XII 39.37 15.19 6.24 13.40 13.94 1743.27 23261.94 434.32""",
    (2026,"Mensual"): """II 2305.26 15.65 6.43 23.16 24.02 3286.55 40185.51 841.11
III 1873.43 15.65 6.43 19.40 20.13 2693.03 33654.82 699.40
IV 1821.41 15.65 6.43 18.94 19.62 2621.43 32867.80 682.32
V 1681.89 15.65 6.43 17.73 18.39 2429.72 30757.95 636.55
VI 1497.83 15.65 6.43 16.13 16.70 2176.77 27974.44 576.15
VII 1324.61 15.65 6.43 14.62 15.14 1938.71 25354.84 519.26
VIII 1241.80 15.65 6.43 13.90 15.05 1824.89 24102.47 492.13""",
    (2026,"Diario"): """V 48.02 15.65 6.43 15.78 16.37 2103.91 27366.43 562.95
VII 44.66 15.65 6.43 14.88 15.44 1959.21 25806.73 529.04
VIII 42.79 15.65 6.43 14.39 14.91 1888.29 24967.52 510.91
IX 42.38 15.65 6.43 14.28 14.83 1869.32 24773.26 506.72
X 41.97 15.65 6.43 14.17 14.74 1852.48 24585.39 502.60
XI 41.50 15.65 6.43 14.05 14.62 1832.11 24366.83 497.83
XII 40.55 15.65 6.43 13.80 14.36 1795.57 23938.96 488.95""",
}


def referencias_territoriales():
    """Filas con ID inequívoco, vigencia y fuente. No extrapola ejercicios."""
    filas = []
    for (anio, regimen), datos in _DATOS.items():
        for linea in datos.splitlines():
            nivel, *importes = linea.split()
            filas.append((f"03-{anio}-{regimen}-{nivel}", "Alicante",
                CONVENIO_ALICANTE, anio, f"Nivel {nivel} / {regimen}",
                *map(D,importes), 1736 if anio==2026 else None,
                PUBLICACION, FUENTE_ALICANTE,
                CALENDARIO_ALICANTE if anio==2026 else None))
    return tuple(filas)


def agregar_catalogo_territorial(wb, ws, sr):
    from core.excel_comparativos import _hoja,_v,_f,_fila,_rango
    from openpyxl.worksheet.datavalidation import DataValidation
    from openpyxl.styles import Alignment, Font, PatternFill
    cat = _hoja(wb,"España - tablas territoriales",
        "Referencias publicadas de construcción. Selección expresa por ámbito, código, ejercicio y nivel/régimen. "
        "No son coste de empresa; no incluyen automáticamente cotizaciones. Cobertura inicial: Alicante, niveles ordinarios 2025-2026.",
        ["Referencia ID","Provincia","Código convenio","Ejercicio","Nivel / régimen",
         "Base EUR","Plus asistencia","Plus transporte","Hora normal","Hora extra",
         "Pagas extra / vacaciones","Cómputo anual","Plan pensiones","Horas anuales",
         "Publicación","Fuente tabla","Fuente calendario"])
    for r,fila in enumerate(referencias_territoriales(),4):
        _fila(cat,r,fila)
        for j in range(6,14):
            _v(cat,r,j,fila[j-1],dec=2)
    for col in ("P","Q"):
        cat.column_dimensions[col].width=75
    fin=cat.max_row
    for j,h in enumerate(("Referencia territorial opcional","Cómputo anual publicado",
            "Plan de pensiones publicado","Horas convenio publicadas","Contraste territorial"),25):
        cel=_v(ws,3,j,h)
        cel.font=Font(color="FFFFFF",bold=True)
        cel.fill=PatternFill("solid",fgColor="17365D")
        cel.alignment=Alignment(wrap_text=True)
        ws.column_dimensions[cel.column_letter].width=28
    ids=_rango(cat,"A",4,fin)
    def indice(col,match):
        return f"INDEX({_rango(cat,col,4,fin)},{match})"
    for r in range(4,sr):
        _v(ws,r,25,None,editable=True)
        ws.cell(r,5).number_format = '@'  # Código REGCON: conservar ceros iniciales.
        m=f"MATCH(Y{r},{ids},0)"
        # Código REGCON se compara como texto, conservando el cero inicial.
        coinc=f'AND(Y{r}<>"",D{r}={indice("B",m)},E{r}={indice("C",m)},G{r}={indice("D",m)},F{r}={indice("E",m)})'
        for j,col in ((26,"L"),(27,"M"),(28,"N")):
            valor=indice(col,m)
            _f(ws,r,j,f'IFERROR(IF(AND({coinc},ISNUMBER({valor}),{valor}>0),{valor},""),"")',2)
        _f(ws,r,29,f'IF(Y{r}="","No seleccionado",IF(OR(NOT(ISNUMBER(Z{r})),NOT(ISNUMBER(L{r}))),"Pendiente / revisar",IF(L{r}<Z{r},"Inferior a referencia territorial","Contraste aritmético OK")))')
        # La selección territorial añade un control, sin sustituir el cálculo
        # manual ni rellenar las cargas o la jornada por presunción.
        anterior=ws.cell(r,23).value
        if not isinstance(anterior,str) or not anterior.startswith("="):
            raise ValueError("No se reconoce la fórmula de referencia anual.")
        _f(ws,r,23,f'IF(AND({anterior[1:]}="Referencia documentada",OR(Y{r}="",AC{r}="Contraste aritmético OK")),"Referencia documentada","Pendiente / revisar")')
    if sr>4:
        dv=DataValidation(type="list",allow_blank=True,showErrorMessage=True)
        dv.formula1="INDIRECT(\"'España - tablas territoriales'!$A$4:$A$"+str(fin)+"\")"
        ws.add_data_validation(dv)
        dv.add(f"Y4:Y{sr-1}")
    nota=wb["España - criterios"]
    _fila(nota,nota.max_row+1,["Tablas territoriales",
        "Elegir una referencia solo tras confirmar vigencia y aplicabilidad. Indicar provincia, código REGCON como texto y nivel/régimen exactos. "
        "Cómputo anual, pensiones y horas son campos publicados, no costes empresariales automáticos. No se asigna categoría a partir del nombre del recurso."])
    nota.cell(nota.max_row,2).alignment=Alignment(wrap_text=True,vertical="top")
    nota.row_dimensions[nota.max_row].height=70
