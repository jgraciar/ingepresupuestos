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


def documento_comparativo(archivo, informe="completo"):
    if informe not in INFORMES or not archivo.ofertas:
        raise ComparacionInvalida("Informe comparativo no válido.")
    c=archivo.ofertas[0].comparacion
    bloques=[api.Campos([("Presupuesto base",c.nombre_base),("Moneda",c.moneda),
        ("Serie",archivo.nombre),("Versión",str(archivo.version) if archivo.version else "Sin archivar"),
        ("Captura UTC",archivo.creada_utc),("Ofertas",str(len(archivo.ofertas)))])]
    if informe in ("resumen","completo"):
        bloques.extend(_resumen(archivo))
    secciones={"partidas":_partidas,"alcance":_alcance,"capitulos":_capitulos,
               "recursos":_recursos,"descompuestos":_descompuestos}
    if informe!="resumen":
        for i,o in enumerate(archivo.ofertas):
            if i or informe=="completo":
                bloques.append(api.SaltoPagina())
            bloques.append(api.Titulo(o.comparacion.nombre_nuevo+" (#"+str(o.proyecto_id)+")",1))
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
