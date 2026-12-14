# SPDX-License-Identifier: GPL-3.0-or-later
"""Informes de comparaciones capturadas, independientes de los precios vivos."""
from types import SimpleNamespace
from decimal import Decimal
from ingepresupuestos import api
from core.complementos import reportes, contexto
from core.comparar_presupuestos import ComparacionInvalida

INFORMES = {
    "resumen": "Resumen económico de ofertas",
    "partidas": "Comparación de partidas",
    "alcance": "Homogeneización del alcance",
    "capitulos": "Comparación por capítulos",
    "recursos": "Comparación de recursos",
    "descompuestos": "Comparación de precios descompuestos",
    "completo": "Informe comparativo completo",
    "diferencias": "Informe de diferencias y alertas",
    "estadistica": "Análisis estadístico de ofertas",
}


def _n(x):
    return None if x is None else float(x)


def _tabla(cab, filas, dec=2):
    # Las columnas de texto se identifican con un nombre; las numéricas
    # con (nombre, precisión). No se convierten códigos a números.
    cols = [api.Columna(c[0],0,"derecha",c[1]) if isinstance(c,tuple)
            else api.Columna(c) for c in cab]
    return api.Tabla(cols,filas)


def _sub(p):
    return ("Principal" if p.principal else p.sub) if p else ""


def _ident(p):
    return (_sub(p)+" / "+p.codigo) if p else ""


def _resumen(archivo):
    filas = []
    for o in archivo.ofertas:
        c,h = o.comparacion,o.homogeneizacion
        filas.append([c.nombre_nuevo+" (#"+str(o.proyecto_id)+")",_n(c.pem_base),_n(c.pem_nuevo),
            _n(c.diferencia),_n(c.total_base),_n(c.total_nuevo),_n(c.diferencia_total),
            _n(h.coste_homogeneizado),h.pendientes,h.estimaciones])
    dec = archivo.ofertas[0].comparacion.decimales
    return [api.Titulo("Resumen económico",2),
        _tabla(["Oferta",("CD base",dec),("CD oferta",dec),("Dif. CD",dec),
                ("Total base",dec),("Total oferta",dec),("Dif. total",dec),
                ("CD homog.",dec),("Pend.",0),("Estim.",0)],filas),
        api.Parrafo("El coste directo homogeneizado queda en blanco si hay partidas pendientes. "
                    "No incluye conceptos del pie de presupuesto ni constituye una recomendación de adjudicación.")]


def _partidas(o):
    c = o.comparacion
    d = c.decimales
    filas = []
    for f in c.filas:
        a,b = f.base,f.nueva
        filas.append([_ident(a),a.descripcion if a else "",_ident(b),b.descripcion if b else "",
            (b or a).unidad,f.estado,_n(a.importe if a else None),_n(b.importe if b else None),_n(f.importe)])
    detalle = [[_ident(f.base),_ident(f.nueva),_n(f.base.medicion if f.base else None),
        _n(f.nueva.medicion if f.nueva else None),_n(f.base.precio if f.base else None),
        _n(f.nueva.precio if f.nueva else None),_n(f.efecto_medicion),_n(f.efecto_precio)]
        for f in c.filas]
    return [api.Titulo("Partidas y correspondencias",2),
        _tabla(["Código base","Descripción base","Código oferta","Descripción oferta","Ud.","Estado",
                ("Base",d),("Oferta",d),("Diferencia",d)],filas),
        api.Titulo("Mediciones y precios unitarios",3),
        _tabla(["Código base","Código oferta",("Med. base",6),("Med. oferta",6),("PU base",6),
                ("PU oferta",6),("Efecto medición",d),("Efecto precio",d)],detalle)]


def _alcance(o):
    h = o.homogeneizacion
    d = o.comparacion.decimales
    bloques = [api.Titulo("Homogeneización del alcance",2),
        _tabla(["Concepto",("Importe",d)],[
            ["CD original",_n(o.comparacion.pem_nuevo)],["Adicionales excluidos",_n(-h.adicionales)],
            ["Original pendiente de equivalencia",_n(-h.importe_pendiente_original)],
            ["Ajuste de medición",_n(h.ajustes_medicion)],["Omisiones estimadas",_n(h.ajustes_omisiones)],
            ["Subtotal valorado",_n(h.subtotal_valorado)],["Base pendiente",_n(h.base_pendiente)],
            ["CD homogeneizado completo",_n(h.coste_homogeneizado)]]),
        api.Parrafo(f"Partidas pendientes: {h.pendientes}. Estimaciones: {h.estimaciones}. Los precios estimados no son precios de oferta."),
        _tabla(["Código base","Descripción base","Código oferta",("Med. común",6),("PU aplicado",6),
            ("Importe",d),"Estado","Justificación"],[
            [_ident(f.base),f.base.descripcion,_ident(f.oferta),_n(f.base.medicion),_n(f.precio_aplicado),
             _n(f.importe),f.estado,f.referencia] for f in h.filas])]
    return bloques


def _capitulos(o):
    d = o.comparacion.decimales
    bloques = [api.Titulo("Capítulos y subcapítulos",2),
        api.Parrafo("Los subtotales incluyen sus descendientes; no deben sumarse padres e hijos. Importes originales.")]
    for nombre,filas in (("Agrupación de referencia",o.capitulos_referencia),("Estructura original",o.capitulos_originales)):
        bloques.extend([api.Titulo(nombre,3),_tabla(["Capítulo",("Nivel",0),("Base",d),("Oferta",d),
            ("Diferencia",d),("Dif. %",2),("Medición",d),("Precio",d),("Otras",d)],[
            ["  "*r.nivel+r.nombre,r.nivel,_n(r.base),_n(r.oferta),_n(r.diferencia),
             _n(r.porcentaje),_n(r.efecto_medicion),_n(r.efecto_precio),_n(r.otras_diferencias)] for r in filas])])
    return bloques


def _recursos(o):
    d = o.comparacion.decimales
    filas = []
    for f in o.recursos.filas:
        a,b=f.base,f.oferta
        p=b or a
        filas.append([p.tipo,p.codigo,p.descripcion,p.unidad,_n(a.cantidad if a else None),_n(b.cantidad if b else None),
            _n(a.importe if a else None),_n(b.importe if b else None),_n(f.diferencia),
            _n(f.efecto_cantidad),_n(f.efecto_coste_unitario)])
    return [api.Titulo("Recursos",2),
        api.Parrafo("Costes atribuidos por el núcleo, no precios de compra. Los porcentajes no tienen consumo físico comparable."),
        _tabla(["Tipo","Código","Descripción","Ud.",("Cant. base",6),("Cant. oferta",6),("Base",d),
            ("Oferta",d),("Dif.",d),("Efecto cant.",d),("Efecto coste",d)],filas)]


def _descompuestos(o):
    d=o.comparacion.decimales
    filas=[]
    detalle=[]
    efectos=[]
    for f in o.descompuestos.filas:
        a,b=f.base,f.oferta
        p,q=a.partida if a else None,b.partida if b else None
        etiqueta=_ident(p)+" → "+_ident(q)
        filas.append([_ident(p),_ident(q),f.estado_partida,_n(a.rendimiento if a else None),
            _n(b.rendimiento if b else None),_n(p.precio if p else None),_n(q.precio if q else None),
            _n(f.diferencia_pu),_n(f.diferencia_analisis),_n(f.diferencia_residuo)])
        for lado,x in (("Base",a),("Oferta",b)):
            if not x:
                continue
            for l in x.lineas:
                detalle.append([etiqueta,lado,l.codigo,l.descripcion,l.tipo,l.unidad,_n(l.cuadrilla),
                    _n(l.cantidad_neta),_n(l.desperdicio),_n(l.cantidad_efectiva),_n(l.precio),_n(l.parcial)])
        for l in f.lineas:
            r=(l.base or l.oferta)[0]
            efectos.append([etiqueta,r.codigo,r.descripcion,l.estado,_n(l.diferencia),
                            _n(l.efecto_consumo),_n(l.efecto_precio)])
    return [api.Titulo("Precios descompuestos",2),
        api.Parrafo("Análisis por unidad de obra. Las subpartidas no se desarrollan recursivamente. El residuo PU menos análisis no se atribuye a los recursos."),
        _tabla(["Código base","Código oferta","Estado",("Rend. base",6),("Rend. oferta",6),
            ("PU base",6),("PU oferta",6),("Dif. PU",d),("Dif. análisis",d),("Dif. residuo",d)],filas),
        api.Titulo("Diferencias por recurso del análisis",3),
        _tabla(["Partida","Código","Descripción","Estado",("Dif.",d),("Consumo",d),("Precio",d)],efectos),
        api.Titulo("Líneas originales del análisis",3),
        _tabla(["Partida","Lado","Código","Descripción","Tipo","Ud.",("Cuadrilla",6),("Cant. neta",6),
            ("Desp. %",4),("Cant. efectiva",6),("Precio / base %",6),("Parcial",d)],detalle)]



def _partida_alerta(f):
    a,b=f.base,f.nueva
    return (f.estado!="Sin cambios" or f.importe!=0 or not a or not b
            or not a.unidad.strip() or a.capitulos!=b.capitulos)


def _diferencias(o):
    """Informe de revisión, no una sustitución del anexo completo.

    No filtra por importe: una omisión a cero, un cambio compensado o una
    discrepancia técnica también deben aparecer. Los totales son los de la
    captura completa, nunca los de las filas visibles de una tabla parcial.
    """
    from collections import Counter
    c,h=o.comparacion,o.homogeneizacion
    d=c.decimales
    bloques=[]
    def tabla(titulo,cab,filas,vacio="Sin diferencias ni alertas en esta sección."):
        bloques.append(api.Titulo(titulo,2))
        if filas:
            bloques.append(_tabla(cab,filas))
        else:
            bloques.append(api.Parrafo(vacio))

    estados=Counter(f.estado for f in c.filas)
    cambios=[f for f in c.filas if _partida_alerta(f)]
    omitidas=len(c.filas)-len(cambios)
    bloques.append(api.Parrafo(
        f"Partidas comparadas: {len(c.filas)}. Filas mostradas: {len(cambios)}. "
        f"Filas sin cambio ni alerta omitidas: {omitidas}. "
        "El informe completo conserva todas las filas y los análisis originales."))
    tabla("Estados de comparación",["Estado",("Partidas",0)],
          [[k,v] for k,v in sorted(estados.items())])
    tabla("Conciliación económica",["Concepto",("Importe",d)],[
        ["Suma de unidades de obra base",_n(c.pem_base)],
        ["Suma de unidades de obra oferta",_n(c.pem_nuevo)],
        ["Diferencia total de partidas",_n(c.diferencia)],
        ["Efecto medición",_n(sum((f.efecto_medicion or Decimal(0) for f in c.filas),Decimal(0)))],
        ["Efecto precio",_n(sum((f.efecto_precio or Decimal(0) for f in c.filas),Decimal(0)))],
        ["Otras diferencias",_n(sum((f.importe-(f.efecto_medicion or 0)-(f.efecto_precio or 0) for f in c.filas),Decimal(0)))],
        ["Total con pie base",_n(c.total_base)],["Total con pie oferta",_n(c.total_nuevo)],
        ["Variación del total con pie",_n(c.diferencia_total)]])
    filas=[]
    detalle=[]
    for f in cambios:
        a,b=f.base,f.nueva
        estado=f.estado
        if a and not a.unidad.strip() or b and not b.unidad.strip():
            estado+="; unidad sin identificar"
        if a and b and a.capitulos!=b.capitulos:
            estado+="; cambio de capítulo"
        # Una descripción idéntica no se imprime dos veces. Si cambia,
        # se conservan ambos textos completos, sin abreviar.
        da=a.descripcion if a else ""
        db=b.descripcion if b else ""
        filas.append([_ident(a),_ident(b),da or db,
            db if a and b and da!=db else "",estado,
            _n(a.importe if a else None),_n(b.importe if b else None),_n(f.importe)])
        detalle.append([_ident(a),_ident(b),(b or a).unidad,
            _n(a.medicion if a else None),_n(b.medicion if b else None),
            _n(a.precio if a else None),_n(b.precio if b else None),
            _n(f.efecto_medicion),_n(f.efecto_precio)])
    tabla("Partidas modificadas y alertas",
        ["Código base","Código oferta","Descripción","Descripción nueva si difiere","Estado",
         ("Base",d),("Oferta",d),("Diferencia",d)],filas)
    if detalle:
        tabla("Mediciones y precios unitarios de las partidas seleccionadas",
            ["Código base","Código oferta","Ud.",("Med. base",6),("Med. oferta",6),
             ("PU base",6),("PU oferta",6),("Medición",d),("Precio",d)],detalle)
    tabla("Homogeneización: puente económico completo",["Concepto",("Importe",d)],[
        ["Suma original de unidades de obra oferta",_n(c.pem_nuevo)],
        ["Adicionales excluidos",_n(-h.adicionales)],
        ["Original pendiente de equivalencia",_n(-h.importe_pendiente_original)],
        ["Ajuste de medición",_n(h.ajustes_medicion)],["Omisiones estimadas",_n(h.ajustes_omisiones)],
        ["Subtotal valorado",_n(h.subtotal_valorado)],["Base pendiente",_n(h.base_pendiente)],
        ["Total homogeneizado completo",_n(h.coste_homogeneizado)]])
    bloques.append(api.Parrafo(f"Pendientes: {h.pendientes}. Estimaciones: {h.estimaciones}. "
        "El importe completo queda vacío si hay pendientes. Las estimaciones no son precios de oferta."))
    claves={f.base.clave for f in cambios if f.base}
    hf=[f for f in h.filas if f.base.clave in claves or f.estado!="Precio ofertado" or f.referencia]
    tabla("Partidas de alcance que requieren revisión",
        ["Código base","Código oferta",("Med. común",6),("PU aplicado",6),("Importe",d),"Estado","Justificación"],
        [[_ident(f.base),_ident(f.oferta),_n(f.base.medicion),_n(f.precio_aplicado),_n(f.importe),
          f.estado,f.referencia] for f in hf])
    for nombre,fs in (("Referencia",o.capitulos_referencia),("Original",o.capitulos_originales)):
        visibles=[r for r in fs if r.diferencia or r.efecto_medicion or r.efecto_precio or r.otras_diferencias
            or r.altas or r.bajas or r.revisiones or r.manuales or any(_partida_alerta(f) for f in r.detalle)]
        tabla("Capítulos con cambios — "+nombre,
            ["Capítulo",("Nivel",0),("Base",d),("Oferta",d),("Diferencia",d),
             ("Medición",d),("Precio",d),("Otras",d)],
            [["  "*r.nivel+r.nombre,r.nivel,_n(r.base),_n(r.oferta),_n(r.diferencia),
              _n(r.efecto_medicion),_n(r.efecto_precio),_n(r.otras_diferencias)] for r in visibles])
    bloques.append(api.Parrafo("No sumar capítulos padre e hijo. La agrupación original permite localizar traslados."))
    recursos=[f for f in o.recursos.filas if f.estado!="Sin cambios" or f.diferencia]
    tabla("Recursos con cambios o sin desglose",
        ["Tipo","Código","Descripción","Ud.","Estado",("Cant. base",6),("Cant. oferta",6),
         ("Base",d),("Oferta",d),("Diferencia",d)],[
        [(f.oferta or f.base).tipo,(f.oferta or f.base).codigo,(f.oferta or f.base).descripcion,
         (f.oferta or f.base).unidad,f.estado,_n(f.base.cantidad if f.base else None),
         _n(f.oferta.cantidad if f.oferta else None),_n(f.base.importe if f.base else None),
         _n(f.oferta.importe if f.oferta else None),_n(f.diferencia)] for f in recursos])
    bloques.append(api.Parrafo(f"Recursos mostrados: {len(recursos)} de {len(o.recursos.filas)}. "
        "Los importes atribuidos no equivalen a precios de compra."))
    acu=[]
    lineas=[]
    for f in o.descompuestos.filas:
        a,b=f.base,f.oferta
        p,q=a.partida if a else None,b.partida if b else None
        alertas=[l for l in f.lineas if l.estado!="Sin cambios" or l.diferencia]
        if (f.estado_partida!="Sin cambios" or not a or not b or f.diferencia_pu
                or f.diferencia_analisis or f.diferencia_residuo or alertas
                or a.rendimiento!=b.rendimiento
                or a.diferencia_pu or b.diferencia_pu
                or (not a.lineas and a.partida.precio) or (not b.lineas and b.partida.precio)
                or not p.unidad.strip()):
            acu.append([_ident(p),_ident(q),f.estado_partida,
                _n(a.rendimiento if a else None),_n(b.rendimiento if b else None),
                _n(f.diferencia_pu),_n(a.diferencia_pu if a else None),
                _n(b.diferencia_pu if b else None),_n(f.diferencia_analisis)])
            for l in alertas:
                z=(l.base or l.oferta)[0]
                lineas.append([_ident(p),_ident(q),z.codigo,z.descripcion,l.estado,
                    _n(l.diferencia),_n(l.efecto_consumo),_n(l.efecto_precio)])
    tabla("Precios descompuestos: diferencias, residuos y alertas",
        ["Código base","Código oferta","Estado partida",("Rend. base",6),("Rend. oferta",6),
         ("Dif. PU",d),("Residuo base",d),("Residuo oferta",d),("Dif. análisis",d)],acu)
    tabla("Líneas de análisis modificadas o ambiguas",
        ["Código base","Código oferta","Recurso","Descripción","Estado",("Diferencia",d),
         ("Consumo",d),("Precio",d)],lineas)
    bloques.append(api.Parrafo(f"Análisis mostrados: {len(acu)} de {len(o.descompuestos.filas)}. "
        "Para comprobar líneas originales o análisis sin correspondencia, consulte el informe completo."))
    if o.pie_base is None or o.pie_oferta is None:
        bloques.append(api.Parrafo("Pie de presupuesto histórico no capturado en uno o ambos proyectos."))
    elif o.pie_base!=o.pie_oferta:
        filas=[]
        for lado,reglas in (("Base",o.pie_base),("Oferta",o.pie_oferta)):
            for tipo,codigo,nombre,pct,fijo in reglas:
                filas.append([lado,codigo,nombre,tipo,_n(pct) if tipo.startswith("pct_") else None,
                              _n(fijo) if tipo=="fijo" else None])
        tabla("Diferencias en reglas del pie de presupuesto",
            ["Lado","Código","Concepto","Tipo",("Porcentaje",6),("Importe fijo",d)],filas)
    else:
        bloques.append(api.Parrafo("Reglas del pie de presupuesto: iguales en base y oferta. "
            "Los porcentajes se aplican sobre sus respectivos importes."))
    return bloques


def _estadistica(archivo):
    from core.estadistica_ofertas import analizar_ofertas
    a = analizar_ofertas(archivo)
    d = archivo.ofertas[0].comparacion.decimales
    def vals(s):
        return [s.n,_n(s.minimo),_n(s.maximo),_n(s.media),_n(s.desviacion)]
    bloques = [api.Titulo("Estadística descriptiva",2),
        api.Parrafo("Desviación típica poblacional sobre las ofertas observadas. Se excluye el presupuesto base. "
                    "Los totales originales pueden tener alcances y pies distintos; no son necesariamente comparables. "
                    "El total homogeneizado exige cobertura completa sin estimaciones. Un solo valor no acredita dispersión de mercado."),
        _tabla(["Serie",("N.º",0),("Mínimo",d),("Máximo",d),("Media",d),("Desv. típica",d)],
               [[nombre,*vals(s)] for nombre,s in a["series"]])]
    if a["excluidas"]:
        bloques.append(_tabla([("Oferta ID",0),"Motivo de exclusión del total comparable"],
                              [list(x) for x in a["excluidas"]]))
    bloques.extend([api.Titulo("Mínimo teórico a medición común",2),
        api.Parrafo("Se selecciona el menor importe comparable de cada partida base, no el menor precio unitario "
                    "cuando la medición es negativa. Incluye precios cero expresamente ofertados, excluye omisiones "
                    "estimadas y equivalencias pendientes. Puede combinar ofertas incompletas. "
                    "No incluye pie, no es una oferta real ni un criterio de adjudicación."),
        _tabla(["Código","Descripción",("N.º",0),("Mínimo",d),("Máximo",d),("Media",d),
                ("Desv. típica",d),"Ofertas mínimas"],
               [[_ident(b),b.descripcion,*vals(s),", ".join(map(str,ids))] for b,s,ids in a["detalle"]]),
        _tabla(["Concepto",("Valor",d)],[
            ["Partidas sin precio comparable",a["faltan"]],
            ["Mínimo teórico completo",_n(a["minimo"])]])])
    if a["minimo"] is None:
        bloques.append(api.Parrafo("No se calcula un mínimo teórico completo sin cobertura de todas las partidas base."))
    return bloques


def documento_comparativo(archivo, informe="completo"):
    if informe not in INFORMES or not archivo.ofertas:
        raise ComparacionInvalida("Informe comparativo no válido.")
    c=archivo.ofertas[0].comparacion
    bloques=[api.Campos([("Presupuesto base",c.nombre_base),("Moneda",c.moneda),
        ("Serie",archivo.nombre),("Versión",str(archivo.version) if archivo.version else "Sin archivar"),
        ("Captura UTC",archivo.creada_utc),("Ofertas",str(len(archivo.ofertas)))])]
    if informe in ("resumen","completo","diferencias"):
        bloques.extend(_resumen(archivo))
    secciones={"partidas":_partidas,"alcance":_alcance,"capitulos":_capitulos,
               "recursos":_recursos,"descompuestos":_descompuestos}
    if informe in ("estadistica","completo"):
        bloques.extend(_estadistica(archivo))
    if informe not in ("resumen","estadistica"):
        for i,o in enumerate(archivo.ofertas):
            if i or informe in ("completo","diferencias"):
                bloques.append(api.SaltoPagina())
            bloques.append(api.Titulo(o.comparacion.nombre_nuevo+" (#"+str(o.proyecto_id)+")",1))
            if informe=="diferencias":
                bloques.extend(_diferencias(o))
            else:
                for clave,fn in secciones.items():
                    if informe in (clave,"completo"):
                        bloques.extend(fn(o))
    doc=api.Documento(INFORMES[informe],bloques,horizontal=True)
    reportes.comprobar(doc)
    return doc


def exportar_comparacion(archivo,ruta,informe="completo"):
    doc=documento_comparativo(archivo,informe)
    c=archivo.ofertas[0].comparacion
    p=SimpleNamespace(id=archivo.proyecto_base_id,nombre=c.nombre_base,moneda=contexto.moneda(c.moneda))
    # No recuperar nombre, cliente ni datos económicos del proyecto vivo
    # para el encabezado histórico. Se conserva solo la identidad de formato.
    proyecto={"id":archivo.proyecto_base_id,"nombre":c.nombre_base,"moneda":c.moneda}
    reportes.generar_documento(doc,p,ruta,proyecto=proyecto)
