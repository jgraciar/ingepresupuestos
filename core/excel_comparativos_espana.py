# SPDX-License-Identifier: GPL-3.0-or-later
"""Controles documentales y económicos españoles sobre el Excel de simulación.

No certifica la legalidad del proyecto, ni modifica los precios registrados.
Los importes sin clasificación no se convierten en costes directos por defecto.
"""
from openpyxl.worksheet.datavalidation import DataValidation
from openpyxl.styles import Alignment

REGIMENES = ("Sin definir","Pública art. 131","Pública otro régimen","Privada")
CLASES = ("Pendiente","Directo","Indirecto","Mixto")


def agregar_controles_espana(wb,archivo,proyectos,datos,acu,pie,tramos,totales,d):
    from core.excel_comparativos import (_hoja,_v,_f,_fila,_ref,_rango,_sum,_red,_validar_numero)

    def lista(ws,rango,opciones):
        dv=DataValidation(type="list",formula1='"'+",".join(opciones)+'"',allow_blank=False,
                          showErrorMessage=True,errorStyle="stop")
        ws.add_data_validation(dv)
        dv.add(rango)

    ficha=_hoja(wb,"España - presupuesto",
        "Modelo económico y control documental. No modifica el pie original ni acredita cumplimiento legal. "
        "Art. 130-131 RGLCAP; arts. 100, 102 y 233 LCSP.",
        ["Proyecto ID","Presupuesto","Función","Régimen aplicable","Documento régimen / pliego",
         "CI uniforme %","Justificación CI","GG %","BI %","IVA %","Referencia IVA",
         "Confirmación clasificación y PU sin IVA","Suma unidades (origen)","CD clasificado","CI clasificado",
         "Importes pendientes","Partidas pendientes","PEM clasificado","GG modelo","BI modelo",
         "Presupuesto sin IVA","IVA modelo","Total modelo con IVA","Total pie original simulado",
         "Dif. modelo − pie","Unidades CI no conciliadas","Control art. 130","Control art. 131",
         "Referencia estudio de mercado","Referencia costes salariales","Referencia desglose proyecto",
         "Estado revisión documental","PBL modelo (solo base pública)","Descuadre clasificación",
         "Contrastes salariales pendientes / inferiores"])
    cls=_hoja(wb,"España - costes",
        "Clasifique cada línea de ACU y el residuo del PU. Un indirecto ya incluido en el PU no se añade nuevamente. "
        "Las subpartidas y porcentajes requieren revisión; Mixto permite declarar su componente indirecto.",
        ["Proyecto ID","Partida ID","Código partida","Recurso","Descripción","Naturaleza / Ud.",
         "Importe unitario","Clasificación","CI unitario (mixto)","Justificación / referencia",
         "CD unitario","CI unitario","Pendiente","Estado"])
    ci=_hoja(wb,"España - indirectos",
        "Contraste por unidad de obra. No presume que una partida alzada esté exenta; la excepción exige referencia.",
        ["Proyecto ID","Partida ID","Código","Descripción","PU simulado","CD unitario","CI unitario",
         "Líneas pendientes","Medición","Importe CD","Importe CI","Importe pendiente",
         "CI real %","CI teórico","Diferencia CI","Tratamiento","Referencia partida propia","Estado CI"])
    salarios=_hoja(wb,"España - mano de obra",
        "Contraste documental del coste unitario comparable. No equivale al salario bruto ni determina por sí solo el cumplimiento del convenio.",
        ["Proyecto ID","Partida ID","Recurso","Descripción","Unidad","Precio unitario simulado",
         "Convenio y vigencia","Categoría profesional","Desagregación cuando proceda",
         "Coste mínimo comparable","Fuente y método del coste","Diferencia","Resultado"])
    explicacion=_hoja(wb,"España - criterios","Referencias para revisión profesional, no certificado de conformidad.",
        ["Concepto","Criterio"])
    criterios=[
        ("RGLCAP art. 130","Costes directos e indirectos necesarios para ejecutar las unidades, sin IVA. Indirectos mediante porcentaje común justificado salvo gastos valorados en unidades o partidas propias."),
        ("RGLCAP art. 131","Régimen ordinario aplicable: GG 13–17% y BI 6%; verificar ámbito, pliego y reglas especiales. El IVA se aplica sobre PEM + GG + BI."),
        ("LCSP arts. 100 y 102","PBL con IVA salvo disposición contraria; desglose de costes y estimación adecuada al mercado. Costes salariales según convenio cuando corresponda."),
        ("LCSP art. 233","Presupuesto y justificación de precios integrados en la documentación del proyecto de obra cuando sea exigible."),
        ("Clasificación","Las líneas físicas ordinarias se proponen como directas; son propuestas, no una calificación jurídica. Porcentajes, subpartidas y residuos deben revisarse. Mixto requiere importe CI explícito."),
        ("Presupuesto base y ofertas","El PBL modelo solo se identifica para el presupuesto de referencia público; el total de una oferta no se denomina PBL. No se calcula valor estimado del contrato."),
        ("Obra privada y régimen especial","No se imponen los porcentajes del art. 131. Introducir los parámetros pactados o las disposiciones aplicables y su referencia."),
        ("Costes salariales","Comparar costes de la misma unidad, categoría y alcance (incluidas cargas cuando proceda); el dato de referencia requiere fuente. No se supone un convenio ni se inventan tablas salariales."),
        ("Alcance","El modelo GG + BI + IVA es una simulación separada; si el pie incluye otros conceptos, la diferencia se muestra. Revisar fiscalidad, retenciones, excepciones y documentación."),
        ("Fuentes","https://www.boe.es/buscar/act.php?id=BOE-A-2001-19995#a130 ; https://www.boe.es/buscar/act.php?id=BOE-A-2017-12902")]
    for r,f in enumerate(criterios,4):
        _fila(explicacion,r,f)
        explicacion.cell(r,2).alignment=Alignment(wrap_text=True,vertical="top")
        explicacion.row_dimensions[r].height=52
    explicacion.column_dimensions["A"].width=32
    explicacion.column_dimensions["B"].width=110

    # Rangos por proyecto y partida; cada importe de ACU se cuenta una vez.
    frows={pid:r for r,(pid,*_) in enumerate(proyectos,4)}
    acu_por_partida={}
    for ar in range(4,acu.max_row+1):
        aid=acu.cell(ar,1).value
        if aid is not None:
            acu_por_partida.setdefault(aid,[]).append(ar)
    lr=ur=sr=4
    intervalos={}
    for pid,nombre,partidas,reglas,cd,total in proyectos:
        inicio=ur
        f=frows[pid]
        di,df=tramos[pid]
        for dr in range(di,df+1):
            codigo=datos.cell(dr,5).value
            ini=lr
            for ar in acu_por_partida.get(dr,[]):
                unidad=acu.cell(ar,7).value or ""
                tipo=acu.cell(ar,6).value or ""
                sub=acu.cell(ar,20).value=="Sí"
                pct=unidad.startswith("%")
                nombre_rec=acu.cell(ar,5).value
                _fila(cls,lr,[pid,dr,codigo,acu.cell(ar,4).value,nombre_rec,tipo+" / "+unidad])
                _f(cls,lr,7,_ref(acu,"N",ar),d)
                _v(cls,lr,8,"Pendiente" if pct or sub or not unidad.strip() else "Directo",editable=True)
                _v(cls,lr,9,None,editable=True,dec=d)
                _v(cls,lr,10,None,editable=True)
                lr+=1
                if tipo=="MO" and not pct and not sub:
                    _fila(salarios,sr,[pid,dr,acu.cell(ar,4).value,nombre_rec,unidad])
                    _f(salarios,sr,6,_ref(acu,"M",ar),8)
                    for j in (7,8,9,10,11):
                        _v(salarios,sr,j,None,editable=True,dec=8 if j==10 else None)
                    ok=f"AND(ISNUMBER(J{sr}),J{sr}>=0,LEN(TRIM(G{sr}))>0,LEN(TRIM(H{sr}))>0,LEN(TRIM(K{sr}))>0)"
                    _f(salarios,sr,12,f'IF({ok},F{sr}-J{sr},"")',8)
                    _f(salarios,sr,13,f'IF(NOT({ok}),"Pendiente",IF(L{sr}<0,"Revisar: inferior a referencia","Contraste aritmético OK"))')
                    sr+=1
            _fila(cls,lr,[pid,dr,codigo,"","Residuo PU (incluido en precio)","Ajuste / sin desglose"])
            _f(cls,lr,7,_ref(datos,"L",dr),8)
            _v(cls,lr,8,"Pendiente",editable=True)
            _v(cls,lr,9,None,editable=True,dec=8)
            _v(cls,lr,10,None,editable=True)
            lr+=1
            fin=lr-1
            for r in range(ini,fin+1):
                # Indirectos o costes mixtos solo con referencia. Los residuos
                # no nulos, aun directos, requieren justificación explícita.
                ref=f"LEN(TRIM(J{r}))>0"
                directo=f'AND(H{r}="Directo"'+(","+ref if r==fin or cls.cell(r,8).value=="Pendiente" else "")+")"
                indirecto=f'AND(H{r}="Indirecto",{ref})'
                mixto=f'AND(H{r}="Mixto",{ref},ISNUMBER(I{r}),I{r}>=0,I{r}<=G{r})'
                valido=f"OR(G{r}=0,AND(G{r}>=0,OR({directo},{indirecto},{mixto})))"
                _f(cls,r,13,f"IF({valido},0,1)",0)
                _f(cls,r,12,f'IF(M{r}=1,"",IF(G{r}=0,0,IF(H{r}="Indirecto",G{r},IF(H{r}="Mixto",I{r},0))))',8)
                _f(cls,r,11,f'IF(M{r}=1,"",G{r}-L{r})',8)
                _f(cls,r,14,f'IF(M{r}=1,"Revisar clasificación / signo","Clasificado")')
            _fila(ci,ur,[pid,dr,codigo,datos.cell(dr,6).value])
            _f(ci,ur,5,_ref(datos,"N",dr),8)
            _f(ci,ur,8,_sum(cls,"M",ini,fin),0)
            _f(ci,ur,6,f'IF(H{ur}>0,"",'+_sum(cls,"K",ini,fin)+')',8)
            _f(ci,ur,7,f'IF(H{ur}>0,"",'+_sum(cls,"L",ini,fin)+')',8)
            _f(ci,ur,9,_ref(datos,"Q",dr),8)
            _f(ci,ur,11,f'IF(H{ur}>0,"",'+_red(f"G{ur}*I{ur}",d)+')',d)
            _f(ci,ur,10,f'IF(H{ur}>0,"",'+_ref(datos,"O",dr)+f'-K{ur})',d)
            _f(ci,ur,12,f"IF(H{ur}>0,"+_ref(datos,"O",dr)+",0)",d)
            _f(ci,ur,13,f'IF(OR(H{ur}>0,N(F{ur})=0),"",G{ur}/F{ur}*100)',6)
            pct=_ref(ficha,"F",f)
            _f(ci,ur,14,f'IF(OR(H{ur}>0,NOT(ISNUMBER({pct}))),"",'+_red(f"F{ur}*{pct}/100",d)+')',d)
            _f(ci,ur,15,f'IF(ISNUMBER(N{ur}),'+_red(f"G{ur}-N{ur}",d)+',"")',d)
            _v(ci,ur,16,"Uniforme",editable=True)
            _v(ci,ur,17,None,editable=True)
            _f(ci,ur,18,f'IF(H{ur}>0,"Pendiente",IF(P{ur}="Partida propia",IF(LEN(TRIM(Q{ur}))>0,"Excepción documentada","Pendiente"),IF(OR(NOT(ISNUMBER(O{ur})),NOT(ISNUMBER({pct})),{pct}<0),"Pendiente",IF(O{ur}=0,"Conciliado","Revisar porcentaje"))))')
            ur+=1
        intervalos[pid]=(inicio,ur-1)
    if lr>4:
        lista(cls,f"H4:H{lr-1}",CLASES)
        _validar_numero(cls,[f"I4:I{lr-1}"],0)
    if ur>4:
        lista(ci,f"P4:P{ur-1}",("Uniforme","Partida propia"))
    if sr>4:
        _validar_numero(salarios,[f"J4:J{sr-1}"],0)

    # Pie modelado, independiente del pie original. Solo se precargan
    # porcentajes de reglas identificadas unívocamente y con base correcta.
    def porcentaje(reglas,tipo,codigo):
        encontrados=[x[3] for x in (reglas or ()) if x[0]==tipo and x[1]==codigo]
        return encontrados[0] if len(encontrados)==1 else None
    for pid,nombre,partidas,reglas,cd,total in proyectos:
        r=frows[pid]
        ini,fin=intervalos[pid]
        _fila(ficha,r,[pid,nombre,"Referencia" if pid==archivo.proyecto_base_id else "Oferta"])
        _v(ficha,r,4,"Sin definir",editable=True)
        for j in (5,6,7,11,12,29,30,31):
            _v(ficha,r,j,"No" if j==12 else None,editable=True,dec=6 if j==6 else None)
        for j,tipo,codigo in ((8,"pct_cd","GG"),(9,"pct_cd","UTIL"),(10,"pct_sub","IGV")):
            _v(ficha,r,j,porcentaje(reglas,tipo,codigo),editable=True,dec=6)
        cdrow,totalrow=totales[pid]
        _f(ficha,r,13,_ref(pie,"I",cdrow),d)
        for j,col in ((14,"J"),(15,"K"),(16,"L")):
            _f(ficha,r,j,_sum(ci,col,ini,fin),d)
        pendientes="0" if fin<ini else "COUNTIF("+_rango(ci,"H",ini,fin)+',">0")'
        _f(ficha,r,17,pendientes,0)
        _f(ficha,r,18,f'IF(AND(Q{r}=0,L{r}="Sí"),M{r},"")',d)
        for j,p in ((19,"H"),(20,"I")):
            _f(ficha,r,j,f'IF(AND(ISNUMBER(R{r}),ISNUMBER({p}{r}),{p}{r}>=0),'+_red(f"R{r}*{p}{r}/100",d)+',"")',d)
        _f(ficha,r,21,f'IF(AND(ISNUMBER(S{r}),ISNUMBER(T{r})),R{r}+S{r}+T{r},"")',d)
        _f(ficha,r,22,f'IF(AND(ISNUMBER(U{r}),ISNUMBER(J{r}),J{r}>=0,J{r}<=100),'+_red(f"U{r}*J{r}/100",d)+',"")',d)
        _f(ficha,r,23,f'IF(ISNUMBER(V{r}),U{r}+V{r},"")',d)
        if totalrow is not None:
            _f(ficha,r,24,_ref(pie,"I",totalrow),d)
        _f(ficha,r,25,f'IF(AND(ISNUMBER(W{r}),ISNUMBER(X{r})),W{r}-X{r},"")',d)
        no_concilian="0" if fin<ini else (
            "COUNTIF("+_rango(ci,"R",ini,fin)+',"Pendiente")+COUNTIF('+_rango(ci,"R",ini,fin)+',"Revisar*")')
        _f(ficha,r,26,no_concilian,0)
        _f(ficha,r,27,f'IF(D{r}<>"Pública art. 131","Revisar régimen",IF(AND(Q{r}=0,Z{r}=0,ISNUMBER(F{r}),F{r}>=0,LEN(TRIM(G{r}))>0,L{r}="Sí"),"Contraste CI OK","Pendiente / revisar"))')
        _f(ficha,r,28,f'IF(D{r}<>"Pública art. 131","No aplicado automáticamente",IF(AND(ISNUMBER(H{r}),H{r}>=13,H{r}<=17,ISNUMBER(I{r}),I{r}=6,ISNUMBER(J{r}),J{r}>=0,J{r}<=100,LEN(TRIM(K{r}))>0,LEN(TRIM(E{r}))>0),"Contraste porcentajes OK","Pendiente / revisar"))')
        _f(ficha,r,32,f'IF(AND(D{r}<>"Sin definir",LEN(TRIM(E{r}))>0,L{r}="Sí",Q{r}=0,AH{r}=0,AI{r}=0,ISNUMBER(W{r}),LEN(TRIM(K{r}))>0,LEN(TRIM(AC{r}))>0,LEN(TRIM(AD{r}))>0,LEN(TRIM(AE{r}))>0,IF(D{r}="Pública art. 131",AND(AA{r}="Contraste CI OK",AB{r}="Contraste porcentajes OK"),TRUE)),"Referencias consignadas; revisión profesional","Pendiente / revisar")')
        _f(ficha,r,33,f'IF(AND(C{r}="Referencia",OR(D{r}="Pública art. 131",D{r}="Pública otro régimen"),ISNUMBER(W{r})),W{r},"")',d)
        _f(ficha,r,34,_red(f"M{r}-N{r}-O{r}-P{r}",d),d)
        no_salario="0" if sr<=4 else ("COUNTIFS("+_rango(salarios,"A",4,sr-1)+","+str(pid)+","+_rango(salarios,"M",4,sr-1)+',"Pendiente")+COUNTIFS('+_rango(salarios,"A",4,sr-1)+","+str(pid)+","+_rango(salarios,"M",4,sr-1)+',"Revisar*")')
        _f(ficha,r,35,no_salario,0)
    from core.salarios_espana import agregar_referencias_salariales
    agregar_referencias_salariales(wb,salarios,sr,archivo.ofertas[0].comparacion.moneda)
    ult=3+len(proyectos)
    lista(ficha,f"D4:D{ult}",REGIMENES)
    lista(ficha,f"L4:L{ult}",("No","Sí"))
    _validar_numero(ficha,[f"F4:F{ult}",f"H4:J{ult}"],0,100)
    for ws,cols in ((ficha,("B","E","G","K","AC","AD","AE","AF")),(cls,("E","J","N")),
                    (ci,("D","Q","R")),(salarios,("D","G","H","K","M"))):
        for col in cols:
            ws.column_dimensions[col].width=32
