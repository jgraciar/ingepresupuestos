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


# Valencia: BOP 234, anuncio 14434/2025, pp. 4–7.
# Nivel, salario base, complemento de actividad, gratificación/vacaciones
# (por cada una), extra laborable, extra dominical/festiva/nocturna.
# La resolución no publica cómputo anual ni aportación al plan de pensiones.
FUENTE_VALENCIA = "https://bop.dival.es/bop/downloads?anuncioNumReg=2025%2F14434&lang=es"
CALENDARIO_VALENCIA = "https://bop.dival.es/bop/downloads?anuncioNumReg=2025%2F14731&lang=es"
CONVENIO_VALENCIA = "46000035011982"
_VALENCIA = {
    (2025,"Mensual"): """II 1601.46 585.43 2776.48 21.43 35.29
III 1243.23 461.64 2158.79 16.70 27.47
IV 1196.66 450.84 2083.76 16.14 26.56
V 1123.80 418.64 1949.16 15.11 24.86""",
    (2025,"Diario"): """VI 35.29 21.28 1901.74 14.68 24.16
VII 34.62 20.48 1851.63 14.32 23.57
VIII 33.54 20.12 1805.27 13.96 23.05
IX 32.53 18.84 1728.32 13.36 22.03
X 32.36 17.60 1688.97 13.07 21.50
XI 32.36 17.60 1688.97 13.07 21.50
XII 32.31 17.47 1683.33 13.03 21.39""",
    (2026,"Mensual"): """II 1649.50 603.40 2859.77 22.07 36.35
III 1280.52 475.49 2223.56 17.20 28.30
IV 1232.56 464.37 2146.27 16.62 27.36
V 1157.51 431.20 2007.30 15.56 25.60""",
    (2026,"Diario"): """VI 36.35 21.92 1958.79 15.12 24.88
VII 35.66 21.10 1907.18 14.75 24.27
VIII 34.54 20.72 1859.42 14.37 23.74
IX 33.50 19.40 1780.17 13.76 22.69
X 33.33 18.13 1739.64 13.46 22.14
XI 33.33 18.13 1739.64 13.46 22.14
XII 33.28 17.99 1734.35 13.42 22.03""",
}


# Castellón: BOP 2, 03/01/2026, anuncio 05992-2025, pp. 2-4.
# Copia del anuncio publicado alojada en el Instituto Valenciano de la Edificación.
# Nivel, base diaria, asistencia, actividad, transporte, cada paga extra
# (igual a vacaciones en estas tablas), extra ordinaria, extra especial,
# salario anual y aportación al plan de pensiones.
# Las tablas de mármoles y piedras tienen un ámbito distinto y no se mezclan.
FUENTE_CASTELLON = "https://descargas.five.es/archivos/bdc/INTRODUCCION_BDC/2026/Cal_Castellon_2026.pdf"
CONVENIO_CASTELLON = "12000525011973"
_CASTELLON = {
    2025: """II 55.45 14.72 6.85 4.24 2770.42 21.44 29.28 32488.23 641.48
III 45.28 13.99 6.85 4.24 2334.62 16.70 22.81 27615.77 543.88
IV 44.22 13.77 6.85 4.24 2285.02 16.14 22.05 27066.53 532.41
V 41.00 13.33 6.85 4.24 2141.53 15.10 20.64 25458.54 500.64
VI 37.01 13.22 6.85 4.24 1976.94 14.68 20.05 23603.87 463.48
VII 36.31 12.39 6.85 4.24 1921.12 14.31 19.55 23023.19 451.84
VIII 35.69 11.26 6.85 4.24 1859.37 13.96 19.08 22387.21 439.10
IX 33.26 10.38 6.85 4.24 1731.99 13.37 18.26 20997.22 413.10
X 33.15 9.19 6.85 4.24 1690.41 13.06 17.84 20579.54 402.91
XI 33.15 7.50 6.85 4.24 1636.01 13.03 17.80 20047.94 392.26
XII 33.15 6.69 6.85 4.24 1609.89 13.03 17.80 19795.82 387.19""",
    2026: """II 57.11 15.17 7.06 4.37 2853.54 22.08 30.16 33462.87 725.14
III 46.64 14.41 7.06 4.37 2404.65 17.20 23.49 28444.24 614.99
IV 45.55 14.19 7.06 4.37 2353.57 16.63 22.71 27878.53 602.10
V 42.23 13.72 7.06 4.37 2205.78 15.55 21.26 26222.30 566.20
VI 38.12 13.61 7.06 4.37 2036.25 15.12 20.65 24311.98 524.26
VII 37.40 12.76 7.06 4.37 1978.75 14.74 20.14 23713.88 511.13
VIII 36.76 11.60 7.06 4.37 1915.16 14.37 19.65 23058.83 496.74
IX 34.26 10.69 7.06 4.37 1783.94 13.77 18.81 21627.14 467.17
X 34.15 9.47 7.06 4.37 1741.12 13.45 18.38 21196.92 455.90
XI 34.15 7.72 7.06 4.37 1685.09 13.42 18.33 20649.38 443.88
XII 34.15 6.90 7.06 4.37 1658.19 13.42 18.33 20389.70 438.17""",
}


# Murcia: BORM 135, 15/06/2026, anuncio 2844, pp. 13866-13871.
# Tablas subsanadas (incluyen pensiones corregidas para retribución diaria).
# Subnivel, régimen, base, asistencia, beneficios/suplidos, paga, pensión,
# extra laborable, extra sábado/festivo, remuneración bruta anual (anexo V).
# VI.b distingue las dos aportaciones publicadas. IX.b: la periodicidad
# de la base no es inequívoca en la tabla; se conserva aparte sin asignarla.
FUENTE_MURCIA = "https://www.borm.es/services/anuncio/ano/2026/numero/2844/pdf?id=843526"
CONVENIO_MURCIA = "30000345011981"
_MURCIA = {
    2025: """II Mensual 2687.49 - 53.23 3487.18 803.36 26.76 29.08 40609.62
III.a Mensual 2278.09 - 53.23 2954.44 680.89 22.72 24.71 34507.66
III.b Mensual 2053.76 - 53.23 2662.66 613.79 20.53 22.30 31164.95
IV Mensual 1988.82 - 44.36 2574.67 594.16 19.83 21.53 30089.06
V Mensual 1870.45 - 40.82 2419.21 558.66 18.62 20.25 28281.72
VI.a Mensual 1815.43 - 39.00 2346.95 542.16 18.06 19.64 27439.61
VI.b-adm Mensual 1743.90 - 38.14 2253.50 521.02 17.35 18.87 26362.99
VI.b-prog Mensual 1743.90 - 38.14 2253.50 520.75 17.35 18.87 26362.99
VII Mensual 1714.26 - 38.14 2215.01 511.88 17.08 18.55 25921.35
VIII.a Mensual 1677.47 - 37.26 2166.76 500.84 16.71 18.15 25362.33
VIII.b Diario 39.33 18.67 4.28 1730.80 453.83 15.38 16.72 23667.20
IX.a Mensual 1566.55 - 35.46 2021.69 467.62 15.38 16.72 23687.25
IX.b Mixto 1171.74 18.67 4.28 1701.08 450.34 15.14 16.46 23296.63
IX.c Diario 38.31 18.67 4.28 1691.80 444.79 15.12 16.42 23250.34
X Diario 36.97 18.67 4.28 1640.44 432.78 14.71 15.99 22642.64
XI Diario 36.47 18.67 4.28 1619.63 428.23 14.57 15.84 22414.90
XII Diario 35.76 18.67 4.28 1591.05 421.82 14.09 15.31 22091.75""",
    2026: """II Mensual 2768.12 - 54.83 3591.80 907.57 27.56 29.95 41827.91
III.a Mensual 2346.43 - 54.83 3043.08 769.22 23.40 25.45 35542.89
III.b Mensual 2115.37 - 54.83 2742.54 693.41 21.14 22.97 32099.90
IV Mensual 2048.49 - 45.69 2651.91 671.24 20.43 22.18 30991.73
V Mensual 1926.57 - 42.05 2491.78 631.13 19.18 20.86 29130.17
VI.a Mensual 1869.89 - 40.17 2417.36 612.49 18.60 20.23 28262.80
VI.b-adm Mensual 1796.22 - 39.29 2321.10 588.57 17.87 19.44 27153.88
VI.b-prog Mensual 1796.22 - 39.29 2321.10 588.30 17.87 19.44 27153.88
VII Mensual 1765.68 - 39.29 2281.46 578.29 17.59 19.11 26698.99
VIII.a Mensual 1727.80 - 38.38 2231.76 565.81 17.21 18.69 26123.20
VIII.b Diario 40.50 19.23 4.41 1782.73 512.71 15.84 17.22 24377.22
IX.a Mensual 1613.54 - 36.52 2082.34 528.28 15.84 17.22 24397.87
IX.b Mixto 1206.89 19.23 4.41 1752.11 508.76 15.60 16.95 23995.53
IX.c Diario 39.46 19.23 4.41 1742.56 502.49 15.58 16.92 23947.85
X Diario 38.08 19.23 4.41 1689.65 488.93 15.16 16.47 23321.92
XI Diario 37.56 19.23 4.41 1668.22 483.79 15.00 16.31 23087.35
XII Diario 36.83 19.23 4.41 1638.78 476.54 14.51 15.77 22754.51""",
}


def catalogo_territorial_versionado(*, incluir_paquete=True):
    """Filas con ID inequívoco, vigencia y fuente. No extrapola ejercicios."""
    filas = []
    for (anio, regimen), datos in _DATOS.items():
        for linea in datos.splitlines():
            nivel, *importes = linea.split()
            filas.append((f"03-{anio}-{regimen}-{nivel}", "Alicante",
                CONVENIO_ALICANTE, anio, f"Nivel {nivel} / {regimen}",
                *map(D,importes), 1736 if anio==2026 else None,
                PUBLICACION, FUENTE_ALICANTE,
                CALENDARIO_ALICANTE if anio==2026 else None,None,None))
    for (anio,regimen), datos in _VALENCIA.items():
        for linea in datos.splitlines():
            nivel, *importes = linea.split()
            base, actividad, gratificacion, extra, extra_especial = map(D,importes)
            filas.append((f"46-{anio}-{regimen}-{nivel}","Valencia",
                CONVENIO_VALENCIA,anio,f"Nivel {nivel} / {regimen}",
                base,None,D("111.00" if anio==2025 else "117.00"),None,extra,
                gratificacion,None,None,1736 if anio==2026 else None,
                "2025-12-05",FUENTE_VALENCIA,
                CALENDARIO_VALENCIA if anio==2026 else None,actividad,extra_especial))
    for anio, datos in _CASTELLON.items():
        for linea in datos.splitlines():
            nivel, *importes = linea.split()
            base, asistencia, actividad, transporte, paga, extra, especial, anual, pension = map(D,importes)
            filas.append((f"12-{anio}-Diario-{nivel}","Castellón",
                CONVENIO_CASTELLON,anio,f"Nivel {nivel} / Diario",
                base,asistencia,transporte,None,extra,paga,anual,pension,
                1736 if anio==2026 else None,"2026-01-03",FUENTE_CASTELLON,
                FUENTE_CASTELLON if anio==2026 else None,actividad,especial))
    # Mantener los índices de columnas existentes y extender las filas.
    filas = [fila+(None,None,None) for fila in filas]
    for anio, datos in _MURCIA.items():
        for linea in datos.splitlines():
            nivel, regimen, *importes = linea.split()
            base, asistencia, suplidos, paga, pension, extra, sabado, anual = (
                None if x=="-" else D(x) for x in importes)
            nombre = {"VI.b-adm":"VI.b (oficial administrativo de 1ª)",
                      "VI.b-prog":"VI.b (programador)",
                      "IX.b":"IX.b (auxiliar administrativo de obra)"}.get(nivel,nivel)
            filas.append((f"30-{anio}-{regimen}-{nivel}","Murcia",
                CONVENIO_MURCIA,anio,f"Nivel {nombre} / {regimen}",
                base if regimen!="Mixto" else None,asistencia,None,None,extra,paga,
                anual,pension,None,"2026-06-15",FUENTE_MURCIA,None,None,None,
                suplidos,sabado,base if regimen=="Mixto" else None))
    from core.config import BASE_DIR, USER_DATA_DIR
    from core.catalogo_salarial_datos import cargar_catalogo_versionado
    # Los paquetes locales se incorporan como referencias adicionales, no
    # sustituyen de oficio las existentes. Las fuentes se exportan como texto.
    filas = [fila+(None,None,None,"Construcción y obras públicas") for fila in filas]
    base=cargar_catalogo_versionado(filas,
        BASE_DIR / "resources" / "salarios_territoriales",
        USER_DATA_DIR / "salarios_territoriales")
    raiz=USER_DATA_DIR / "salarios_paquetes"
    if incluir_paquete and (raiz / "activo").exists():
        from core.almacen_salarial import abrir_almacen_local
        return abrir_almacen_local(raiz).catalogo(base)
    return base


def referencias_territoriales():
    """Referencias anuales seleccionables; se conserva el historial separado."""
    from datetime import date
    return catalogo_territorial_versionado().anuales(date.today())


def agregar_catalogo_territorial(wb, ws, sr):
    from core.excel_comparativos import _hoja,_v,_f,_fila,_rango
    from openpyxl.worksheet.datavalidation import DataValidation
    from openpyxl.styles import Alignment, Font, PatternFill
    cat = _hoja(wb,"España - tablas territoriales",
        "Referencias publicadas de construcción. Selección expresa por ámbito, código, ejercicio y nivel/régimen. "
        "No son coste de empresa; no incluyen automáticamente cotizaciones. Catálogo de referencias ordinarias, ampliable con ficheros JSON revisados. Celdas vacías: concepto no publicado o no verificado.",
        ["Referencia ID","Provincia","Código convenio","Ejercicio","Nivel / régimen",
         "Base EUR","Plus asistencia","Plus transporte","Hora normal","Hora extra",
         "Pagas extra / vacaciones","Cómputo anual","Plan pensiones","Horas anuales",
         "Publicación","Fuente tabla","Fuente calendario","Complemento actividad","Hora extra domingo/festiva/nocturna",
         "Beneficios asistenciales y suplidos","Hora extra sábado/festivo","Base publicada (unidad pendiente)",
         "Plus extrasalarial","Referencia documental","Notas de interpretación","Sector"])
    from datetime import date
    catalogo=catalogo_territorial_versionado()
    corte=date.today()
    seleccion=catalogo.anuales(corte)
    seleccionados={f[0] for f in seleccion}
    for r,fila in enumerate(seleccion,4):
        _fila(cat,r,fila)
        for j in (*range(6,14),18,19,20,21,22,23):
            _v(cat,r,j,fila[j-1],dec=2)
    for col in ("P","Q","X","Y"):
        cat.column_dimensions[col].width=75
    fin=cat.max_row
    # El historial no alimenta el selector ni el contraste automático.
    historial=_hoja(wb,"España - historial salarial",
        "Versiones documentales conservadas. Corte de conocimiento: "+corte.isoformat()+
        ". Una fecha de efectos vacía significa no documentada. No equivale a una declaración de vigencia jurídica.",
        [cat.cell(3,j).value for j in range(1,27)]+
        ["Sustituye a","Efectos desde","Selección anual"])
    for r,v in enumerate(catalogo.versiones,4):
        _fila(historial,r,v.fila+(v.sustituye,
            v.efectos_desde.isoformat() if v.efectos_desde else None,
            "Seleccionable" if v.fila[0] in seleccionados else "No seleccionable"))
        for j in (*range(6,14),18,19,20,21,22,23):
            _v(historial,r,j,v.fila[j-1],dec=2)
    for col in ("P","Q","X","Y"):
        historial.column_dimensions[col].width=75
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
    if sr>4 and seleccion:
        dv=DataValidation(type="list",allow_blank=True,showErrorMessage=True)
        dv.formula1="INDIRECT(\"'España - tablas territoriales'!$A$4:$A$"+str(fin)+"\")"
        ws.add_data_validation(dv)
        dv.add(f"Y4:Y{sr-1}")
    nota=wb["España - criterios"]
    _fila(nota,nota.max_row+1,["Tablas territoriales",
        "Elegir una referencia solo tras confirmar vigencia y aplicabilidad. Indicar provincia, código REGCON como texto y nivel/régimen exactos. "
        "Cómputo anual, pensiones y horas son campos publicados, no costes empresariales automáticos. En Valencia el complemento de actividad se conserva separado del plus de asistencia; el transporte y las gratificaciones se interpretan según la fuente. En Castellón se excluyen las tablas específicas de mármoles y piedras. Los pluses y las pagas se interpretan con sus unidades y condiciones publicadas; no se suman automáticamente al salario anual. En Murcia se utiliza la remuneración bruta anual del anexo V y las pensiones subsanadas de junio de 2026; no se supone jornada anual. Los beneficios asistenciales y suplidos no equivalen a transporte. La base IX.b se conserva separada por su unidad dudosa. En Sevilla las pagas y pluses se expresan conforme al anuncio y no se presume el anual. Los catálogos JSON adicionales se comprueban estructuralmente, no se acredita su autenticidad por el mero hecho de cargarlos. Sin cómputo anual publicado no se autoriza el contraste anual automático. No se asigna categoría por el nombre del recurso."])
    nota.cell(nota.max_row,2).alignment=Alignment(wrap_text=True,vertical="top")
    nota.row_dimensions[nota.max_row].height=70
