# SPDX-License-Identifier: GPL-3.0-or-later
"""Referencias salariales oficiales, sin inferir convenios ni cargas sociales."""
from decimal import Decimal

CONVENIO = "99005585011900"
FUENTE = "https://www.boe.es/diario_boe/txt.php?id=BOE-A-2025-25234"
PUBLICACION = "2025-12-10"
# Art. 53.2 del VII CGSC en la redacción del acuerdo 3 de la resolución.
# Son remuneraciones mínimas anuales por todos los conceptos, no salario
# base, salario bruto estrictamente salarial ni coste de empresa.
_NIVELES = {
    "XII": ("17919.57","18457.16","18964.73","19707.01","20298.22"),
    "XI": ("18188.36","18734.01","19249.19","20002.60","20602.68"),
    "X": ("18461.17","19015.01","19537.92","20302.63","20911.71"),
    "IX": ("18738.09","19300.23","19830.99","20607.17","21225.39"),
    "VIII": ("19019.16","19589.73","20128.45","20916.28","21543.77"),
    "VII": ("19304.42","19883.56","20430.36","21230.00","21866.90"),
    "VI": ("19593.99","20181.81","20736.81","21548.45","22194.90"),
    "V": ("19887.89","20484.53","21047.85","21871.66","22527.81"),
    "IV": ("20186.21","20791.79","21363.57","22199.74","22865.73"),
    "III": ("20488.99","21103.66","21684.01","22532.72","23208.70"),
    "II": ("20796.32","21420.21","22009.26","22870.70","23556.82"),
}


def minimos_construccion():
    return tuple((f"{anio}-{nivel}",CONVENIO,anio,nivel,Decimal(valores[anio-2022]),
                  PUBLICACION,FUENTE)
                 for anio in range(2022,2027) for nivel,valores in _NIVELES.items())


def agregar_referencias_salariales(wb,salarios,sr,moneda):
    from core.excel_comparativos import _hoja,_v,_f,_fila,_ref,_rango,_validar_numero
    from openpyxl.worksheet.datavalidation import DataValidation
    from openpyxl.styles import Alignment

    cat=_hoja(wb,"España - mínimos estatales",
        "VII CGSC, art. 53.2: remuneración mínima anual a jornada completa, todos los conceptos. "
        "No son tablas provinciales ni costes empresariales. Publicación de 10/12/2025.",
        ["Referencia ID","Código convenio","Ejercicio","Nivel","Mínimo anual EUR","Publicación","Fuente BOE"])
    for r,linea in enumerate(minimos_construccion(),4):
        _fila(cat,r,linea)
        _v(cat,r,5,linea[4],dec=2)
    cat.column_dimensions["G"].width=75
    fin=cat.max_row

    # Una referencia documentada por línea de mano de obra (posible
    # repetición por partida). Los conceptos monetarios anuales son
    # mutuamente excluyentes; no estimamos cotizaciones ni extras.
    ws=_hoja(wb,"España - coste horario",
        "Introduzca los datos anuales a jornada completa y horas efectivas de un trabajador representativo. "
        "Separa retribuciones, cotizaciones empresariales y otros costes. La tabla estatal solo se aplica si se selecciona expresamente.",
        ["Proyecto ID","Partida ID","Recurso","Provincia / ámbito","Convenio aplicable y código",
         "Categoría","Ejercicio","Fuente tabla territorial / vigencia","Referencia estatal opcional",
         "Retribución salarial anual (incluye pagas)","Percepciones extrasalariales anuales",
         "Retribución anual total","Mínimo estatal anual","Contraste mínimo estatal",
         "Cotizaciones empresa anuales","Plan pensiones empresa anual","Otros costes anuales",
         "Fuente cargas y método","Horas efectivas anuales","Coste empresa anual",
         "Coste empresa EUR/h","Confirmación unidad y alcance","Estado referencia","Coste comparable para contraste"])
    nota=wb["España - criterios"]
    _fila(nota,nota.max_row+1,["Mínimos sectoriales 2022–2026",
        "BOE-A-2025-25234, art. 53.2. Seleccionar solo cuando proceda. No extrapolar a otros sectores ni ejercicios. "
        "El coste empresarial anual requiere datos propios de cotización, pensiones, extrasalariales y horas efectivas; evitar duplicidades."])
    nota.cell(nota.max_row,2).alignment=Alignment(wrap_text=True,vertical="top")
    nota.row_dimensions[nota.max_row].height=52
    # Las fórmulas anteriores de mano de obra permanecen como método
    # manual. Se añade una selección independiente del modelo anual.
    for j,h in enumerate(("Método referencia","Coste anual calculado EUR/h","Referencia aplicada"),14):
        cel=_v(salarios,3,j,h)
        from openpyxl.styles import Font, PatternFill
        cel.font=Font(color="FFFFFF",bold=True)
        cel.fill=PatternFill("solid",fgColor="17365D")
        cel.alignment=Alignment(wrap_text=True)
        salarios.column_dimensions[cel.column_letter].width=24
    for r in range(4,sr):
        _fila(ws,r,[salarios.cell(r,1).value,salarios.cell(r,2).value,salarios.cell(r,3).value])
        for j in (4,5,6,7,8,9,10,11,15,16,17,18,19,22):
            _v(ws,r,j,"No" if j==22 else None,editable=True,dec=2 if j in (10,11,15,16,17,19) else None)
        _f(ws,r,12,f'IF(AND(ISNUMBER(J{r}),ISNUMBER(K{r}),J{r}>=0,K{r}>=0),J{r}+K{r},"")',2)
        ids=_rango(cat,"A",4,fin)
        importes=_rango(cat,"E",4,fin)
        anios=_rango(cat,"C",4,fin)
        match=f"MATCH(I{r},{ids},0)"
        _f(ws,r,13,f'IFERROR(IF(AND(I{r}<>"",ISNUMBER(G{r}),INDEX({anios},{match})=G{r}),INDEX({importes},{match}),""),"")',2)
        _f(ws,r,14,f'IF(I{r}="","No seleccionado",IF(OR(NOT(ISNUMBER(M{r})),NOT(ISNUMBER(L{r}))),"Pendiente / revisar",IF(L{r}<M{r},"Inferior al mínimo seleccionado","Contraste aritmético OK")))')
        completo=f"AND(ISNUMBER(L{r}),ISNUMBER(O{r}),O{r}>=0,ISNUMBER(P{r}),P{r}>=0,ISNUMBER(Q{r}),Q{r}>=0)"
        _f(ws,r,20,f'IF({completo},L{r}+O{r}+P{r}+Q{r},"")',2)
        _f(ws,r,21,f'IF(AND(ISNUMBER(T{r}),ISNUMBER(S{r}),S{r}>0),T{r}/S{r},"")',6)
        docs=f"AND(LEN(TRIM(D{r}))>0,LEN(TRIM(E{r}))>0,LEN(TRIM(F{r}))>0,ISNUMBER(G{r}),G{r}=INT(G{r}),G{r}>=1900,G{r}<=2100,LEN(TRIM(H{r}))>0,LEN(TRIM(R{r}))>0)"
        _f(ws,r,23,f'IF(AND({docs},ISNUMBER(U{r}),V{r}="Sí",OR(I{r}="",N{r}="Contraste aritmético OK")),"Referencia documentada","Pendiente / revisar")')
        # EUR/h solo si se confirma equivalencia con la línea y la moneda
        # del presupuesto. No se convierte una jornada o un precio global.
        es_euro=moneda.casefold().strip() in ("euro","euros","eur","€")
        _f(ws,r,24,f'IF(W{r}="Referencia documentada",U{r},"")' if es_euro else '""',6)
        _v(salarios,r,14,"Manual",editable=True)
        _f(salarios,r,15,f'IF(ISNUMBER({_ref(ws,"X",r)}),{_ref(ws,"X",r)},"")',6)
        _f(salarios,r,16,f'IF(N{r}="Anual",IF(ISNUMBER(O{r}),O{r},""),IF(ISNUMBER(J{r}),J{r},""))',8)
        manual=f'AND(N{r}="Manual",ISNUMBER(J{r}),J{r}>=0,LEN(TRIM(G{r}))>0,LEN(TRIM(H{r}))>0,LEN(TRIM(K{r}))>0)'
        anual=f'AND(N{r}="Anual",ISNUMBER(O{r}))'
        ok=f"OR({manual},{anual})"
        _f(salarios,r,12,f'IF({ok},F{r}-P{r},"")',8)
        _f(salarios,r,13,f'IF(NOT({ok}),"Pendiente",IF(L{r}<0,"Revisar: inferior a referencia","Contraste aritmético OK"))')
    if sr>4:
        end=sr-1
        # INDIRECT evita que Excel rechace una lista en otra hoja.
        dv=DataValidation(type="list",allow_blank=True,showErrorMessage=True)
        dv.formula1="INDIRECT(\"'España - mínimos estatales'!$A$4:$A$"+str(fin)+"\")"
        ws.add_data_validation(dv)
        dv.add(f"I4:I{end}")
        for hoja,rg,opciones in ((ws,f"V4:V{end}","No,Sí"),(salarios,f"N4:N{end}","Manual,Anual")):
            dv=DataValidation(type="list",formula1='"'+opciones+'"',showErrorMessage=True)
            hoja.add_data_validation(dv)
            dv.add(rg)
        _validar_numero(ws,[f"J4:K{end}",f"O4:Q{end}"],0)
        _validar_numero(ws,[f"S4:S{end}"],0.000001,8784)
        _validar_numero(ws,[f"G4:G{end}"],1900,2100)
    for col in ("D","E","F","H","R","W"):
        ws.column_dimensions[col].width=32
    from core.salarios_territoriales import agregar_catalogo_territorial
    agregar_catalogo_territorial(wb,ws,sr)
