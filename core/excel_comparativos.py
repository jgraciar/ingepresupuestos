# SPDX-License-Identifier: GPL-3.0-or-later
"""Excel de simulación: fórmulas propias, datos capturados y referencias internas.

No se escriben presupuestos ni se evalúan fórmulas aportadas por los usuarios.
El análisis directo es distinto del reparto proporcional de insumos del núcleo.
"""
from pathlib import Path
from decimal import Decimal
import os
import tempfile
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment, Protection
from openpyxl.utils import get_column_letter
from openpyxl.workbook.properties import CalcProperties
from openpyxl.worksheet.datavalidation import DataValidation

from core.comparar_presupuestos import ComparacionInvalida, _ruta_capitulo
from core.database import base_overhead, mascara_prev3, recurso_por_hora, recurso_por_dia, partida_global, admite_desperdicio

TIPOS = {"MO":"Mano de obra","MAT":"Materiales","EQ":"Maquinaria","SC":"Subcontratas"}
AZUL = "17365D"
ENTRADA = "E7F0FA"


def _v(ws,r,c,x,*,formula=False,editable=False,dec=None):
    cel = ws.cell(r,c)
    if isinstance(x,Decimal):
        x = float(x)
    cel.value = x
    if isinstance(x,str) and not formula:
        cel.data_type = "s"
    if editable:
        cel.fill = PatternFill("solid",fgColor=ENTRADA)
        cel.font = Font(color="174A94")
        cel.protection = Protection(locked=False)
    elif formula:
        cel.font = Font(color="222222")
        cel.protection = Protection(locked=True)
    if dec is not None:
        cel.number_format = "#,##0"+("."+"0"*dec if dec else "")+";[Red]-#,##0"+("."+"0"*dec if dec else "")
    return cel


def _fila(ws,r,datos):
    for j,x in enumerate(datos,1):
        _v(ws,r,j,x)


def _f(ws,r,c,x,dec=None):
    return _v(ws,r,c,"="+x,formula=True,dec=dec)


def _hoja(wb,nombre,nota,cab):
    ws=wb.create_sheet(nombre)
    _v(ws,1,1,nombre).font=Font(size=15,bold=True,color=AZUL)
    _v(ws,2,1,nota).font=Font(italic=True,color="555555")
    ws.merge_cells(start_row=2,start_column=1,end_row=2,end_column=max(2,len(cab)))
    ws.row_dimensions[2].height=30
    ws["A2"].alignment=Alignment(wrap_text=True,vertical="center")
    for j,h in enumerate(cab,1):
        c=_v(ws,3,j,h)
        c.font=Font(color="FFFFFF",bold=True)
        c.fill=PatternFill("solid",fgColor=AZUL)
        c.alignment=Alignment(wrap_text=True,vertical="center")
        ws.column_dimensions[get_column_letter(j)].width=max(13,min(32,len(h)+3))
    ws.row_dimensions[3].height=33
    ws.freeze_panes="D4" if len(cab)>3 else "A4"
    ws.sheet_view.showGridLines=False
    ws.sheet_properties.pageSetUpPr.fitToPage=True
    ws.page_setup.orientation="landscape"
    ws.page_setup.fitToWidth=1
    ws.page_setup.fitToHeight=0
    ws.print_title_rows="1:3"
    return ws


def _ref(ws,col,r):
    return "'"+ws.title.replace("'","''")+"'!"+col+str(r)


def _rango(ws,col,prim,ult):
    return "'"+ws.title.replace("'","''")+"'!$"+col+"$"+str(prim)+":$"+col+"$"+str(ult)


def _sum(ws,col,prim,ult):
    return "0" if ult<prim else "SUM("+_rango(ws,col,prim,ult)+")"


def _sumif(ws,clave,valor,prim,ult,criterio):
    if ult<prim:
        return "0"
    return "SUMIF("+_rango(ws,clave,prim,ult)+","+str(criterio)+","+_rango(ws,valor,prim,ult)+")"


def _red(expr,d):
    # _rn del núcleo normaliza a diez decimales antes del redondeo comercial.
    return f"ROUND(ROUND({expr},10),{d})"


def _ident(p):
    return (("Principal" if p.principal else p.sub)+" / "+p.codigo) if p else ""


def _validar_numero(ws,rangos,minimo=-1e12,maximo=1e12):
    dv=DataValidation(type="decimal",operator="between",formula1=minimo,formula2=maximo,
        allow_blank=True,showErrorMessage=True,errorStyle="stop",
        errorTitle="Valor no válido",error="Introduzca un número dentro del intervalo permitido.")
    ws.add_data_validation(dv)
    for rg in rangos:
        dv.add(rg)


def _proyectos(archivo):
    primero=archivo.ofertas[0]
    base=archivo.proyecto_base_id
    def lado(o,cual):
        return {x.partida.clave:x for f in o.descompuestos.filas
                for x in (getattr(f,cual),) if x is not None}
    referencia=lado(primero,"base")
    proyectos=[(base,primero.comparacion.nombre_base,referencia,primero.pie_base,
                primero.comparacion.pem_base,primero.comparacion.total_base)]
    for o in archivo.ofertas:
        if lado(o,"base")!=referencia:
            raise ComparacionInvalida("Las ofertas no comparten la misma instantánea base.")
        proyectos.append((o.proyecto_id,o.comparacion.nombre_nuevo,lado(o,"oferta"),
                          o.pie_oferta,o.comparacion.pem_nuevo,o.comparacion.total_nuevo))
    return proyectos


def construir_excel_dinamico(archivo):
    if not archivo.ofertas:
        raise ComparacionInvalida("No hay ofertas para exportar.")
    c=archivo.ofertas[0].comparacion
    d=c.decimales
    dm=archivo.ofertas[0].decimales_medicion
    da=dict(archivo.ofertas[0].decimales_acu)
    if any(o.comparacion.decimales!=d or o.decimales_medicion!=dm or
           dict(o.decimales_acu)!=da for o in archivo.ofertas):
        raise ComparacionInvalida("Las precisiones de las ofertas no son homogéneas.")
    proyectos=_proyectos(archivo)
    base=archivo.proyecto_base_id
    wb=Workbook()
    wb.remove(wb.active)
    wb.calculation=CalcProperties(calcMode="auto",fullCalcOnLoad=True,forceFullCalc=True)
    res=_hoja(wb,"Resumen","SIMULACIÓN independiente. Azul claro: editable. Originales: datos capturados. "
        "No se modifica IngePresupuestos. "+archivo.nombre+" / "+("v"+str(archivo.version) if archivo.version else "vigente")+
        " / "+archivo.creada_utc+" / "+c.moneda,
        ["Oferta","Suma PU base original","Suma PU oferta original","Suma PU base simulada","Suma PU oferta simulada","Diferencia suma PU",
         "Desviación %","Total base original","Total oferta original","Total base simulado","Total oferta simulado",
         "Diferencia total","Subtotal homog.","CD homog. completo","Pendientes","Estimaciones","Base pendiente",
         "Control interno","Variaciones frente a original","Cobertura de alcance"])
    par=_hoja(wb,"Partidas","Comparación de partidas. Las cantidades y precios se modifican en Datos partidas y Descompuestos.",
        ["Oferta ID","Código base","Código oferta","Descripción base","Descripción oferta","Ud.","Estado original",
         "Med. base","Med. oferta","PU base","PU oferta","Importe base","Importe oferta","Diferencia",
         "Desviación %","Efecto medición","Efecto precio","Otras diferencias"])
    hom=_hoja(wb,"Homogeneización","Medición común de la base. Una omisión exige precio estimado y justificación; "
        "una descripción discrepante exige confirmar equivalencia técnica en Justificación.",
        ["Oferta ID","Código base","Código oferta","Justificación","Medición común","PU estimado","PU aplicado",
         "Importe común","Pendiente","Base pendiente","Estimación","Ajuste medición","Original pendiente",
         "Omisiones valoradas","Estado"])
    cap=_hoja(wb,"Capítulos","Dos agrupaciones: referencia y original. Los niveles superiores incluyen sus descendientes.",
        ["Oferta ID","Agrupación","Capítulo","Nivel","Base","Oferta","Diferencia","Desviación %",
         "Efecto medición","Efecto precio","Otras diferencias"])
    hojas_rec={tipo:_hoja(wb,nombre,"Recursos del análisis DIRECTO simulado; no equivalen al reparto proporcional de insumos original.",
        ["Oferta ID","Código","Descripción","Ud.","Cantidad base","Cantidad oferta","Importe base",
         "Importe oferta","Diferencia","Efecto cantidad","Efecto coste unitario"]) for tipo,nombre in TIPOS.items()}
    otros=_hoja(wb,"Otros recursos","Subpartidas no expandidas, porcentajes y residuo de PU: no son consumos físicos equivalentes.",
        ["Oferta ID","Código","Descripción","Ud.","Cantidad base","Cantidad oferta","Importe base",
         "Importe oferta","Diferencia","Efecto cantidad","Efecto coste unitario"])
    acu=_hoja(wb,"Descompuestos","Editar cantidad bruta, desperdicio y precio elemental. Las bases porcentuales se calculan "
        "según el núcleo. Cuadrilla, rendimiento y jornada recalculan consumos elegibles. Los análisis antiguos con %PREV sin orden conservan sus bases.",
        ["Partida ID","Proyecto ID","Código partida","Código recurso","Descripción","Tipo","Ud.","Cuadrilla",
         "Cantidad bruta / %","Desperdicio %","Precio elemental","Cantidad efectiva / %","Precio / base %",
         "Parcial unitario","Efectiva original","Parcial original","Grupo ID","Cantidad proyecto","Importe proyecto",
         "Subpartida","Precio original","Coste bruto físico","Parcial físico",
         "Modo consumo","Consumo neto simulado","Cuadrilla original","Cantidad original","Estado consumo"])
    pie=_hoja(wb,"Parámetros económicos","Reglas de pie capturadas por proyecto. Editar porcentajes o importes fijos. "
        "Las versiones sin reglas históricas no calculan un total simulado.",
        ["Proyecto ID","Proyecto","Regla","Código","Concepto","Porcentaje","Importe fijo","Base de cálculo",
         "Importe línea","Acumulado","Último subtotal","Utilidad acumulada"])
    datos=_hoja(wb,"Datos partidas","Editar medición y ajuste/residuo PU. PU simulado = suma de ACU + residuo. "
        "Para una partida sin análisis, el residuo es su PU editable. Base común a todas las ofertas.",
        ["Partida ID","Proyecto ID","Proyecto","Subpresupuesto","Código","Descripción","Ud.","Medición",
         "Medición original","PU original","ACU original","Ajuste / residuo PU","ACU simulado","PU simulado",
         "Importe simulado","Importe original","Medición redondeada","Rendimiento","Residuo coste proyecto","Rendimiento original"])
    jornadas=_hoja(wb,"Jornadas","Jornada de trabajo por presupuesto. Horas/día; si no está archivada, introducir un valor explícito.",
        ["Proyecto ID","Proyecto","Horas/día","Jornada original"])
    orig=_hoja(wb,"Recursos originales","Valores congelados del reparto de insumos de IngePresupuestos; no se recalculan.",
        ["Oferta ID","Tipo","Código","Descripción","Ud.","Cantidad base","Cantidad oferta","Importe base","Importe oferta"])
    check=_hoja(wb,"Comprobaciones","Los descuadres internos deben ser cero. Las diferencias respecto al original "
        "son esperables cuando se modifican entradas. Revisar versiones antiguas y redondeos.",
        ["Proyecto / oferta","Control","Resultado","Tipo","Estado"])
    ayuda=_hoja(wb,"Instrucciones","Cómo utilizar el libro de simulación.",["Concepto","Detalle"])
    notas=[
        ("Origen",archivo.nombre+" / "+archivo.creada_utc),
        ("Edición","Solo celdas azul claro, desbloqueadas. Las hojas se protegen sin contraseña contra cambios accidentales. Use los filtros; no ordene ni inserte filas, pues las fórmulas enlazan posiciones."),
        ("Base común","Una sola fila editable por partida base: modifica todas las comparaciones."),
        ("Precios","En Datos partidas edite el ajuste/residuo PU; para cambiar precios elementales use Descompuestos."),
        ("Rendimiento","Consumo horario = cuadrilla × jornada / rendimiento; diario = cuadrilla / rendimiento. Partidas alzadas, porcentajes y subpartidas conservan consumo directo. Sin cambios se conserva el consumo original, incluso si estaba justificado manualmente."),
        ("Homogeneización","Las estimaciones requieren justificación y no se convierten en ofertas. Sin cobertura completa, el total queda vacío."),
        ("Recursos","Las hojas de simulación suman análisis directos; las subpartidas no se desarrollan. Recursos originales conserva el reparto proporcional."),
        ("Pie","Se conservan porcentajes sobre la suma de las unidades de obra (PEM si incluye costes indirectos), subtotal y utilidad, y montos fijos. No se reconstruye el detalle de gastos generales."),
        ("España","Hojas España - presupuesto, costes, indirectos, mano de obra y criterios: revisión documentada de CD/CI, PEM y modelo GG/BI/IVA, independiente del pie capturado. Las estimaciones no modifican ofertas ni acreditan la adecuación al mercado."),
        ("Redondeos",f"Montos: {d}; mediciones: {dm}; cantidades ACU: {da}. Excel/Calc pueden diferir en empates binarios extremos."),
        ("Archivos antiguos","Si no se archivó el pie, no se supone; las precisiones anteriores usan los valores por defecto. En ACU con %PREV sin orden, se conservan las bases porcentuales originales."),
        ("Integridad","Libro de simulación editable, no certificación, firma ni documento de adjudicación."),
        ("Compatibilidad","Fórmulas estándar de Excel/Calc; se recalculan al abrir. No contiene macros ni vínculos externos.")]
    for i,x in enumerate(notas,4):
        _fila(ayuda,i,x)
        ayuda.cell(i,2).alignment=Alignment(wrap_text=True,vertical="top")
        ayuda.row_dimensions[i].height=34
    ayuda.column_dimensions["B"].width=100

    # Partidas únicas y análisis directos. El ID es numérico y no depende del código.
    pmap={}
    tramos={}
    grupo={}
    info_grupo={}
    jornada_capturada={base:archivo.ofertas[0].jornada_base}
    jornada_capturada.update({o.proyecto_id:o.jornada_oferta for o in archivo.ofertas})
    jornada_filas={}
    for jr,(pid,nombre,_,_,_,_) in enumerate(proyectos,4):
        jornada_filas[pid]=jr
        j=jornada_capturada[pid]
        _fila(jornadas,jr,[pid,nombre])
        _v(jornadas,jr,3,j,editable=True,dec=4)
        _v(jornadas,jr,4,j,dec=4)
    _validar_numero(jornadas,[f"C4:C{3+len(proyectos)}"],0.000001,24)
    dr=ar=4
    for pid,nombre,partidas,reglas,cd,total in proyectos:
        inicio=dr
        for clave,x in sorted(partidas.items()):
            p=x.partida
            pmap[pid,clave]=dr
            _fila(datos,dr,[dr,pid,nombre,"Principal" if p.principal else p.sub,p.codigo,p.descripcion,p.unidad])
            _v(datos,dr,8,p.medicion,editable=True,dec=dm)
            _v(datos,dr,9,p.medicion,dec=dm)
            _v(datos,dr,10,p.precio,dec=max(d,6))
            _v(datos,dr,11,x.suma_analisis,dec=d)
            _v(datos,dr,12,x.diferencia_pu,editable=True,dec=max(d,6))
            _v(datos,dr,16,p.importe,dec=d)
            _v(datos,dr,18,x.rendimiento,editable=not partida_global(p.unidad),dec=6)
            _v(datos,dr,20,x.rendimiento,dec=6)
            _f(datos,dr,17,_red(f"H{dr}",dm),dm)
            lineas=list(x.lineas)
            es_pct=lambda l:l.unidad.startswith("%")
            prev=any(es_pct(l) and base_overhead(l.unidad)=="PREV" for l in lineas)
            orden_conocido=all(l.orden is not None for l in lineas)
            if prev and orden_conocido:
                lineas.sort(key=lambda l:l.orden)
            else:
                lineas=[l for l in lineas if not es_pct(l)]+sorted(
                    (l for l in lineas if es_pct(l)),key=lambda l:base_overhead(l.unidad) in ("CI","CI_BRUTO"))
            ai=ar
            af=ai+len(lineas)-1
            for l in lineas:
                k=(pid,l.clave)
                if k not in grupo:
                    grupo[k]=len(grupo)+1
                    info_grupo[k]=l
                gid=grupo[k]
                tipo=l.tipo if l.tipo in TIPOS else ("EQ" if es_pct(l) else "MAT")
                _fila(acu,ar,[dr,pid,p.codigo,l.codigo,l.descripcion,tipo,l.unidad])
                diario=recurso_por_dia(l.tipo,l.unidad)
                derivable=not (es_pct(l) or l.subpartida or partida_global(p.unidad)) and (diario or recurso_por_hora(l.tipo,l.unidad))
                modo="Diario" if derivable and diario else "Horario" if derivable else "Directo"
                _v(acu,ar,8,l.cuadrilla,editable=derivable,dec=6)
                bruto=l.cantidad_bruta if l.cantidad_bruta is not None else l.cantidad_neta
                qdec=da.get(tipo,4)
                _v(acu,ar,9,bruto,editable=True,dec=8)
                _v(acu,ar,10,l.desperdicio,editable=admite_desperdicio(l.tipo,l.unidad,l.subpartida),dec=4)
                _v(acu,ar,24,modo)
                _v(acu,ar,26,l.cuadrilla,dec=6)
                _v(acu,ar,27,bruto,dec=8)
                rend=_ref(datos,"R",dr)
                rend0=_ref(datos,"T",dr)
                j=_ref(jornadas,"C",jornada_filas[pid])
                j0=_ref(jornadas,"D",jornada_filas[pid])
                cambio=f"OR(H{ar}<>Z{ar},AND(H{ar}>0,OR({rend}<>{rend0}"+(f",{j}<>{j0}" if modo=="Horario" else "")+")))"
                valido=f"AND(ISNUMBER({rend}),{rend}>0,ISNUMBER(H{ar}),H{ar}>=0"+(f",ISNUMBER({j}),{j}>0" if modo=="Horario" else "")+")"
                derivado=_red(f"H{ar}*"+(j if modo=="Horario" else "1")+f"/{rend}",qdec)
                if derivable:
                    # Cuando no se modifica cuadrilla/rendimiento/jornada,
                    # mantener la cantidad capturada o su edición directa.
                    _f(acu,ar,25,f'IF(AND({cambio},{valido}),{derivado},I{ar})',qdec)
                    _f(acu,ar,28,f'IF(AND({cambio},NOT({valido})),"REVISAR: falta rendimiento/jornada",IF(AND({cambio},{valido}),"Derivado","Directo conservado"))')
                else:
                    _f(acu,ar,25,f"I{ar}",qdec)
                    _v(acu,ar,28,"Directo")
                _v(acu,ar,11,None if es_pct(l) else l.precio,editable=not es_pct(l),dec=8)
                _v(acu,ar,15,l.cantidad_efectiva,dec=8)
                _v(acu,ar,16,l.parcial,dec=d)
                _v(acu,ar,17,gid)
                _v(acu,ar,20,"Sí" if l.subpartida else "No")
                _v(acu,ar,21,l.precio,dec=8)
                if not es_pct(l):
                    efectiva=_red(f"Y{ar}*(1+J{ar}/100)",qdec)
                    if l.cantidad_bruta is None:
                        efectiva=f"IF(AND(Y{ar}=AA{ar},J{ar}={float(l.desperdicio)!r}),O{ar},{efectiva})"
                    _f(acu,ar,12,efectiva,qdec)
                    _f(acu,ar,13,f"K{ar}",8)
                    _f(acu,ar,14,_red(f"L{ar}*M{ar}",d),d)
                    _f(acu,ar,18,f"L{ar}*"+_ref(datos,"Q",dr),8)
                    _f(acu,ar,22,f"L{ar}*M{ar}",8)
                    _f(acu,ar,23,f"N{ar}",d)
                else:
                    _f(acu,ar,12,f"I{ar}",8)
                    b=base_overhead(l.unidad)
                    if prev and not orden_conocido:
                        expr=f"U{ar}"
                    elif b=="PREV":
                        mascara=mascara_prev3(l.unidad)
                        if mascara and ar>ai:
                            expr=f'SUMPRODUCT(--EXACT(LEFT(D{ai}:D{ar-1},1),"{mascara}"),N{ai}:N{ar-1})'
                        else:
                            expr=_sum(acu,"N",ai,ar-1)
                    elif b=="CI_BRUTO":
                        expr=_sum(acu,"V",ai,af)
                    elif b=="CI":
                        expr=_sum(acu,"W",ai,af)
                    elif prev:
                        expr=_sumif(acu,"F","W",ai,af,'"'+b+'"')
                    else:
                        expr=_sumif(acu,"F","N",ai,ar-1,'"'+b+'"')
                    if mascara_prev3(l.unidad) is not None and (orden_conocido or not prev):
                        expr=f"ROUND(({expr})/100,3)*100"
                    _f(acu,ar,13,expr,8)
                    parcial=_red(f"L{ar}*M{ar}/100",d)
                    if prev and not orden_conocido:
                        parcial=f"IF(I{ar}={float(bruto)!r},P{ar},{parcial})"
                    _f(acu,ar,14,parcial,d)
                    _v(acu,ar,22,0)
                    _v(acu,ar,23,0)
                _f(acu,ar,19,_red(f"N{ar}*"+_ref(datos,"Q",dr),d),d)
                ar+=1
            _f(datos,dr,13,_sum(acu,"N",ai,af),d)
            _f(datos,dr,14,f"M{dr}+L{dr}",max(d,6))
            _f(datos,dr,15,_red(f"Q{dr}*N{dr}",d),d)
            _f(datos,dr,19,_red(f"O{dr}-"+_sum(acu,"S",ai,af),d),d)
            dr+=1
        tramos[pid]=(inicio,dr-1)
    if dr>4:
        _validar_numero(datos,[f"H4:H{dr-1}",f"L4:L{dr-1}"])
        _validar_numero(datos,[f"R4:R{dr-1}"],0)
    if ar>4:
        _validar_numero(acu,[f"I4:I{ar-1}",f"J4:J{ar-1}",f"K4:K{ar-1}"])
        _validar_numero(acu,[f"H4:H{ar-1}"],0)

    # Pie: mismas bases y orden que core.pie. Los fijos se mantienen editables.
    totales={}
    pr=4
    for pid,nombre,partidas,reglas,cd,total in proyectos:
        ini,fin=tramos[pid]
        cdexpr=_sum(datos,"O",ini,fin)
        _fila(pie,pr,[pid,nombre,"CD","CD","Coste directo"])
        _f(pie,pr,9,cdexpr,d)
        _f(pie,pr,10,f"I{pr}",d)
        _f(pie,pr,11,f"I{pr}",d)
        _v(pie,pr,12,0,dec=d)
        cdrow=pr
        pr+=1
        if reglas is None:
            _fila(pie,pr,[pid,nombre,"No archivado","","Pie histórico no disponible"])
            totales[pid]=(cdrow,None)
            pr+=1
            continue
        for tipo,codigo,nomb,pct,fijo in reglas:
            ant=pr-1
            _fila(pie,pr,[pid,nombre,tipo,codigo,nomb])
            _v(pie,pr,6,pct,editable=tipo.startswith("pct_"),dec=6)
            _v(pie,pr,7,fijo,editable=tipo=="fijo",dec=d)
            bases={"pct_cd":f"I{cdrow}","pct_sub":f"K{ant}","pct_util":f"L{ant}"}
            if tipo=="subtotal":
                _f(pie,pr,9,f"J{ant}",d)
            elif tipo=="fijo":
                _f(pie,pr,9,_red(f"G{pr}",d),d)
            elif tipo in bases:
                _f(pie,pr,8,bases[tipo],d)
                _f(pie,pr,9,_red(f"H{pr}*F{pr}/100",d),d)
            else:
                raise ComparacionInvalida("Regla de pie no admitida.")
            _f(pie,pr,10,f"J{ant}" if tipo=="subtotal" else _red(f"J{ant}+I{pr}",d),d)
            _f(pie,pr,11,f"J{pr}" if tipo=="subtotal" else f"K{ant}",d)
            _f(pie,pr,12,f"L{ant}+I{pr}" if codigo=="UTIL" and tipo!="subtotal" else f"L{ant}",d)
            pr+=1
        _fila(pie,pr,[pid,nombre,"TOTAL","","Total simulado"])
        _f(pie,pr,9,f"J{pr-1}",d)
        totales[pid]=(cdrow,pr)
        pr+=1
    _validar_numero(pie,[f"F4:G{pr-1}"])

    # Comparación y alcance: una misma fila base alimenta todas las ofertas.
    tramos_par={}
    tramos_hom={}
    filas_estadistica={}
    comparativas={}
    rr=hr=4
    for o in archivo.ofertas:
        pid=o.proyecto_id
        a0,h0=rr,hr
        hm={f.base.clave:f for f in o.homogeneizacion.filas}
        for f in o.comparacion.filas:
            a,b=f.base,f.nueva
            ra=pmap[base,a.clave] if a else None
            rb=pmap[pid,b.clave] if b else None
            comparativas[pid,a.clave if a else None,b.clave if b else None]=rr
            _fila(par,rr,[pid,_ident(a),_ident(b),a.descripcion if a else "",b.descripcion if b else "",
                (b or a).unidad,f.estado])
            for col,scol,origen,dec in ((8,"Q",ra,dm),(9,"Q",rb,dm),(10,"N",ra,6),(11,"N",rb,6),
                                        (12,"O",ra,d),(13,"O",rb,d)):
                if origen:
                    _f(par,rr,col,_ref(datos,scol,origen),dec)
            _f(par,rr,14,_red(f"N(M{rr})-N(L{rr})",d),d)
            _f(par,rr,15,f'IF(N(L{rr})=0,"",N{rr}/L{rr})').number_format="0.00%"
            if f.efecto_medicion is not None and ra and rb:
                inter=_red(f"I{rr}*J{rr}",d)
                _f(par,rr,16,inter+f"-L{rr}",d)
                _f(par,rr,17,f"M{rr}-"+inter,d)
            _f(par,rr,18,f"N{rr}-N(P{rr})-N(Q{rr})",d)
            if a:
                h=hm[a.clave]
                filas_estadistica[pid,a.clave]=hr
                _fila(hom,hr,[pid,_ident(a),_ident(b)])
                revisable=bool(a.clave[-1]) and (not b or f.estado=="Revisar descripción")
                _v(hom,hr,4,h.referencia,editable=revisable)
                _f(hom,hr,5,_ref(datos,"Q",ra),dm)
                if not b and a.clave[-1]:
                    _v(hom,hr,6,h.precio_aplicado,editable=True,dec=6)
                    _f(hom,hr,7,f'IF(AND(ISNUMBER(F{hr}),F{hr}>=0,LEN(TRIM(D{hr}))>0),F{hr},"")',6)
                elif b and a.clave[-1]:
                    pu=_ref(datos,"N",rb)
                    _f(hom,hr,7,f'IF(LEN(TRIM(D{hr}))>0,{pu},"")' if f.estado=="Revisar descripción" else pu,6)
                _f(hom,hr,8,f'IF(ISNUMBER(G{hr}),'+_red(f"E{hr}*G{hr}",d)+',"")',d)
                _f(hom,hr,9,f"IF(ISNUMBER(H{hr}),0,1)",0)
                _f(hom,hr,10,f"IF(I{hr}=1,"+_ref(datos,"O",ra)+",0)",d)
                _f(hom,hr,11,f"IF(I{hr}=0,1,0)" if not b else "0",0)
                _f(hom,hr,12,f"IF(I{hr}=0,H{hr}-"+_ref(datos,"O",rb)+",0)" if b else "0",d)
                _f(hom,hr,13,f"IF(I{hr}=1,"+_ref(datos,"O",rb)+",0)" if b else "0",d)
                _f(hom,hr,14,f"IF(I{hr}=0,H{hr},0)" if not b else "0",d)
                _f(hom,hr,15,f'IF(I{hr}=1,"Pendiente","'+("Omisión estimada" if not b else "Precio ofertado")+'")')
                hr+=1
            rr+=1
        tramos_par[pid]=(a0,rr-1)
        tramos_hom[pid]=(h0,hr-1)
    if hr>4:
        _validar_numero(hom,[f"F4:F{hr-1}"],0)

    # Auxiliar de asignaciones por capítulo: evita fórmulas de longitud
    # ilimitada y asegura que un traslado no duplica el importe.
    agr=wb.create_sheet("Asignaciones")
    agr.append(["Capítulo ID","Base","Oferta","Efecto medición","Efecto precio"])
    cr=4
    for o in archivo.ofertas:
        pid=o.proyecto_id
        for modo,filas in (("Referencia",o.capitulos_referencia),("Original",o.capitulos_originales)):
            for t in filas:
                _fila(cap,cr,[pid,modo,t.nombre,t.nivel])
                ini=agr.max_row+1
                for f in t.detalle:
                    a,b=f.base,f.nueva
                    n=comparativas[pid,a.clave if a else None,b.clave if b else None]
                    ia=bool(a and (modo=="Referencia" or t.clave in dict(_ruta_capitulo(a))))
                    ib=bool(b and (modo=="Referencia" or t.clave in dict(_ruta_capitulo(b))))
                    k=agr.max_row+1
                    _v(agr,k,1,cr)
                    _f(agr,k,2,"N("+_ref(par,"L",n)+")" if ia else "0",d)
                    _f(agr,k,3,"N("+_ref(par,"M",n)+")" if ib else "0",d)
                    _f(agr,k,4,"N("+_ref(par,"P",n)+")" if ia and ib else "0",d)
                    _f(agr,k,5,"N("+_ref(par,"Q",n)+")" if ia and ib else "0",d)
                fin=agr.max_row
                for j,col in ((5,"B"),(6,"C"),(9,"D"),(10,"E")):
                    _f(cap,cr,j,_sum(agr,col,ini,fin),d)
                _f(cap,cr,7,f"F{cr}-E{cr}",d)
                _f(cap,cr,8,f'IF(E{cr}=0,"",G{cr}/E{cr})').number_format="0.00%"
                _f(cap,cr,11,f"G{cr}-I{cr}-J{cr}",d)
                cr+=1
    agr.sheet_state="hidden"

    # Comparación de recursos simulados del análisis directo.
    filas_rec={}
    for o in archivo.ofertas:
        pid=o.proyecto_id
        claves=sorted({k for p,k in grupo if p in (base,pid)})
        grupos_por_hoja={ws:[] for ws in [*hojas_rec.values(),otros]}
        for k in claves:
            p=info_grupo.get((pid,k)) or info_grupo[base,k]
            es_fisico=bool(p.unidad.strip()) and not p.unidad.startswith("%") and not p.subpartida
            ws=hojas_rec.get(p.tipo,otros) if es_fisico else otros
            r=ws.max_row+1
            _fila(ws,r,[pid,p.codigo,p.descripcion,p.unidad])
            for lado,pc,qcol,icol in (("base",base,5,7),("oferta",pid,6,8)):
                gid=grupo.get((pc,k))
                if gid is not None:
                    if es_fisico:
                        _f(ws,r,qcol,_sumif(acu,"Q","R",4,ar-1,gid),8)
                    _f(ws,r,icol,_sumif(acu,"Q","S",4,ar-1,gid),d)
            _f(ws,r,9,f"N(H{r})-N(G{r})",d)
            if es_fisico and (base,k) in grupo and (pid,k) in grupo:
                _f(ws,r,10,f'IF(OR(E{r}<=0,F{r}<=0),"",'+_red(f"F{r}*G{r}/E{r}",d)+f'-G{r})',d)
                _f(ws,r,11,f'IF(ISNUMBER(J{r}),I{r}-J{r},"")',d)
            grupos_por_hoja[ws].append(r)
        r=otros.max_row+1
        _fila(otros,r,[pid,"","Residuo PU y redondeo de partida",""])
        for j,pc in ((7,base),(8,pid)):
            ini,fin=tramos[pc]
            _f(otros,r,j,_sum(datos,"S",ini,fin),d)
        _f(otros,r,9,f"H{r}-G{r}",d)
        grupos_por_hoja[otros].append(r)
        filas_rec[pid]=grupos_por_hoja
        for f in o.recursos.filas:
            a,b=f.base,f.oferta
            p=b or a
            _fila(orig,orig.max_row+1,[pid,p.tipo,p.codigo,p.descripcion,p.unidad,
                a.cantidad if a else None,b.cantidad if b else None,a.importe if a else None,b.importe if b else None])

    # Resumen y controles de identidad. Las sumas están acotadas por oferta.
    for i,o in enumerate(archivo.ofertas,4):
        pid=o.proyecto_id
        cp=o.comparacion
        a0,a1=tramos_par[pid]
        h0,h1=tramos_hom[pid]
        cd0,t0=totales[base]
        cd1,t1=totales[pid]
        _fila(res,i,[cp.nombre_nuevo+" (#"+str(pid)+")",cp.pem_base,cp.pem_nuevo])
        for j,r in ((4,cd0),(5,cd1)):
            _f(res,i,j,_ref(pie,"I",r),d)
        _f(res,i,6,f"E{i}-D{i}",d)
        _f(res,i,7,f'IF(D{i}=0,"",F{i}/D{i})').number_format="0.00%"
        _v(res,i,8,cp.total_base,dec=d)
        _v(res,i,9,cp.total_nuevo,dec=d)
        if t0 is not None:
            _f(res,i,10,_ref(pie,"I",t0),d)
        if t1 is not None:
            _f(res,i,11,_ref(pie,"I",t1),d)
        _f(res,i,12,f'IF(AND(ISNUMBER(J{i}),ISNUMBER(K{i})),K{i}-J{i},"")',d)
        _f(res,i,13,_sum(hom,"H",h0,h1),d)
        _f(res,i,15,_sum(hom,"I",h0,h1),0)
        _f(res,i,14,f'IF(O{i}=0,M{i},"")',d)
        _f(res,i,16,_sum(hom,"K",h0,h1),0)
        _f(res,i,17,_sum(hom,"J",h0,h1),d)
        altas=_sumif(par,"G","M",a0,a1,'"Alta"')
        recursos_b=[]
        recursos_n=[]
        for ws,rs in filas_rec[pid].items():
            if rs:
                recursos_b.append(_sum(ws,"G",rs[0],rs[-1]))
                recursos_n.append(_sum(ws,"H",rs[0],rs[-1]))
        controles=[
            ("Partidas base − CD simulado",_sum(par,"L",a0,a1)+"-"+_ref(res,"D",i)),
            ("Partidas oferta − CD simulado",_sum(par,"M",a0,a1)+"-"+_ref(res,"E",i)),
            ("Puente diferencias",_sum(par,"P",a0,a1)+"+"+_sum(par,"Q",a0,a1)+"+"+_sum(par,"R",a0,a1)+"-"+_ref(res,"F",i)),
            ("Puente homogeneización",_ref(res,"E",i)+"-"+altas+"-"+_sum(hom,"M",h0,h1)+"+"+
                _sum(hom,"L",h0,h1)+"+"+_sum(hom,"N",h0,h1)+"-"+_ref(res,"M",i)),
            ("Recursos directos base + residuo − CD","+".join(recursos_b or ["0"])+"-"+_ref(res,"D",i)),
            ("Recursos directos oferta + residuo − CD","+".join(recursos_n or ["0"])+"-"+_ref(res,"E",i)),
            ("Variación CD base frente original",_ref(res,"D",i)+"-"+_ref(res,"B",i)),
            ("Variación CD oferta frente original",_ref(res,"E",i)+"-"+_ref(res,"C",i))]
        for modo in ("Referencia","Original"):
            # SUMIFS sobre las raíces, evitando sumar simultáneamente
            # padres e hijos y fórmulas largas en obras con muchos capítulos.
            def total_raices(col):
                if cr<=4:
                    return "0"
                return ("SUMIFS("+_rango(cap,col,4,cr-1)+","+_rango(cap,"A",4,cr-1)+","+str(pid)+
                    ","+_rango(cap,"B",4,cr-1)+',"' + modo + '",'+_rango(cap,"D",4,cr-1)+",0)")
            controles.extend([(f"Capítulos {modo} base − CD",total_raices("E")+"-"+_ref(res,"D",i)),
                              (f"Capítulos {modo} oferta − CD",total_raices("F")+"-"+_ref(res,"E",i))])
        if ar>4:
            for pc in (base,pid):
                controles.append((f"Consumos con parámetros incompletos (#{pc})",
                    "COUNTIFS("+_rango(acu,"B",4,ar-1)+","+str(pc)+","+_rango(acu,"AB",4,ar-1)+',"REVISAR*")'))
        if t0 is not None:
            controles.append(("Variación total base frente original",_ref(res,"J",i)+"-"+_ref(res,"H",i)))
        if t1 is not None:
            controles.append(("Variación total oferta frente original",_ref(res,"K",i)+"-"+_ref(res,"I",i)))
        inicio_control=check.max_row+1
        for nombre,expr in controles:
            r=check.max_row+1
            tipo="Variación" if nombre.startswith("Variación") else "Identidad"
            _fila(check,r,[cp.nombre_nuevo,nombre])
            _f(check,r,3,_red(expr,d),d)
            _v(check,r,4,tipo)
            _f(check,r,5,f'IF(NOT(ISNUMBER(C{r})),"REVISAR",IF(D{r}="Variación",IF(C{r}=0,"Sin variación","Modificado"),IF(C{r}=0,"OK","REVISAR")))')
        fin_control=check.max_row
        estados=_rango(check,"E",inicio_control,fin_control)
        _f(res,i,18,f'IF(COUNTIF({estados},"REVISAR")=0,"OK","REVISAR")')
        _f(res,i,19,f'COUNTIF({estados},"Modificado")',0)
        _f(res,i,20,f'IF(O{i}>0,"Pendiente",IF(P{i}>0,"Con estimaciones","Completa"))')
    from core.estadistica_ofertas import agregar_excel_estadistico
    hoja_estadistica=agregar_excel_estadistico(wb,archivo,res,hom,filas_estadistica,d)
    from core.excel_comparativos_espana import agregar_controles_espana
    agregar_controles_espana(wb,archivo,proyectos,datos,acu,pie,tramos,totales,d)
    for ws in wb:
        if ws is not agr and ws.max_row>=4 and ws is not ayuda and ws is not hoja_estadistica and ws.title!="España - criterios":
            ws.auto_filter.ref=f"A3:{get_column_letter(ws.max_column)}{ws.max_row}"
    for ws,col in ((par,"D"),(par,"E"),(datos,"F"),(acu,"E"),(cap,"C"),(hom,"D")):
        ws.column_dimensions[col].width=36
    from core.excel_comparativos_presentacion import preparar_presentacion
    preparar_presentacion(wb)
    return wb


def exportar_excel_dinamico(archivo,ruta):
    ruta=Path(ruta)
    if ruta.suffix.lower()!=".xlsx":
        raise ComparacionInvalida("La simulación solo se exporta en formato XLSX.")
    wb=construir_excel_dinamico(archivo)
    fd,tmp=tempfile.mkstemp(dir=ruta.parent,prefix=".comparativo-",suffix=".xlsx")
    os.close(fd)
    try:
        wb.save(tmp)
        os.replace(tmp,ruta)
    finally:
        wb.close()
        if os.path.exists(tmp):
            os.unlink(tmp)
