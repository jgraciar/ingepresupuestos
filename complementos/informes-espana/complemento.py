# SPDX-License-Identifier: GPL-3.0-or-later
"""Cuadros de recursos por naturaleza, sin modificar el presupuesto."""
from math import fsum, isfinite
import hashlib
import json

from ingepresupuestos import api, piezas

CUADROS = (
    ("materiales", "MAT", "Cuadro de materiales"),
    ("mano-obra", "MO", "Cuadro de mano de obra"),
    ("maquinaria", "EQ", "Cuadro de maquinaria y herramientas"),
    ("subcontratas", "SC", "Cuadro de subcontratas y servicios"),
)


def registrar(app):
    app.accion("configurar-presupuesto", "Informes de España: criterios del presupuesto…", configurar_presupuesto)
    app.accion("seleccionar-certificacion", "Informes de España: seleccionar certificación…", seleccionar_certificacion)
    app.accion("justificar-precios", "Informes de España: justificación de precios…", configurar_justificacion)
    app.accion("unidades-incompletas", "Informes de España: unidades incompletas…", configurar_incompletas)
    app.accion("economia-certificacion", "Informes de España: importes de certificación…", configurar_economia_certificacion)
    app.accion("datos-liquidacion", "Informes de España: datos de liquidación…", configurar_liquidacion)
    for clave, tipo, titulo in CUADROS:
        def reporte(p, tipo=tipo, titulo=titulo):
            return cuadro(p, tipo, titulo)
        app.reporte(clave, titulo, reporte, formatos=("pdf", "xlsx"))
    for clave, titulo, fn in (
        ("precios-auxiliares", "Cuadro de precios auxiliares", precios_auxiliares),
        ("precios-descompuestos", "Cuadro de precios descompuestos", precios_descompuestos),
        ("precios-1", "Cuadro de precios n.º 1", cuadro_precios_1),
        ("precios-2", "Cuadro de precios n.º 2", cuadro_precios_2),
        ("justificacion-precios", "Anejo de justificación de precios", justificacion_precios),
        ("estado-mediciones", "Estado de mediciones", estado_mediciones),
        ("mediciones-presupuesto", "Mediciones y presupuesto", mediciones_presupuesto),
        ("presupuesto-capitulos", "Presupuesto por capítulos", presupuesto_capitulos),
        ("resumen-presupuesto", "Resumen del presupuesto", resumen_presupuesto),
        ("certificacion-parcial", "Certificación parcial", certificacion_parcial),
        ("certificacion-origen", "Certificación a origen", certificacion_origen),
        ("liquidacion", "Propuesta de liquidación de obra", liquidacion_obra),
    ):
        app.reporte(clave, titulo, fn, formatos=("pdf", "xlsx"))


def cuadro(p, tipo, titulo):
    """Consolida exclusivamente la naturaleza solicitada.

    Las cantidades, precios e importes proceden del presupuesto calculado
    por IngePresupuestos. No se recalculan a partir de valores mostrados.
    """
    recursos = sorted(
        (r for r in p.insumos if r.tipo == tipo),
        key=lambda r: (r.codigo or "", r.descripcion or "", r.recurso_id),
    )
    d = p.decimales
    columnas = [
        api.Columna("Código", 12),
        api.Columna("Descripción", 38),
        api.Columna("Ud.", 8, "centro"),
        api.Columna("Cantidad", 13, "derecha", p.decimales_metrado),
        api.Columna("Precio unitario", 14, "derecha", d),
        api.Columna("Importe", 15, "derecha", d),
    ]
    filas = [
        [r.codigo, r.descripcion, r.unidad, r.cantidad, r.precio, r.parcial]
        for r in recursos
    ]
    if not filas:
        return api.Documento(titulo, [
            api.Parrafo("No hay recursos de esta naturaleza en el presupuesto.")
        ])
    total = api.redondear(fsum(r.parcial for r in recursos), d)
    filas.append(api.Fila(["", "Total", None, None, None, total], "subtotal"))
    return api.Documento(titulo, [
        api.Campos([("Proyecto", p.nombre), ("Moneda", p.moneda.nombre)]),
        api.Tabla(columnas, filas),
    ])


# Cuadros de precios: los importes son los del motor, no los de una
# multiplicación de cifras impresas (especialmente en medios porcentuales).
NATURALEZAS = (
    ("MO", "Mano de obra"), ("MAT", "Materiales"),
    ("EQ", "Maquinaria y herramientas"), ("SC", "Subcontratas y servicios"),
)


def _cabecera(p):
    return api.Campos([("Proyecto", p.nombre), ("Moneda", p.moneda.nombre)])


def _identificacion(x):
    return f"{x.item} — {x.unidad} — {x.descripcion}"


def _auxiliares_usados(p):
    """Cierre transitivo de auxiliares usados; sin duplicados ni bucles."""
    por_id = {a.id: a for a in p.auxiliares}
    pendientes = [i.auxiliar_id for x in p.hojas() for i in x.acu
                  if i.auxiliar_id]
    vistos = set()
    while pendientes:
        aid = pendientes.pop()
        if aid in vistos:
            continue
        vistos.add(aid)
        a = por_id.get(aid)
        if a is not None:
            pendientes.extend(i.auxiliar_id for i in a.acu if i.auxiliar_id)
    return [a for a in p.auxiliares if a.id in vistos]


def _descomposicion(p, x):
    d = p.decimales
    filas = [[i.codigo, i.descripcion, i.unidad, i.cantidad, i.precio, i.parcial]
             for i in x.acu]
    diferencia = api.redondear(x.precio_unitario - fsum(i.parcial for i in x.acu), d)
    if diferencia:
        filas.append(["", "Diferencia no desglosada", "", None, None, diferencia])
    filas.append(api.Fila(["", "Precio unitario", "", None, None,
                           x.precio_unitario], "subtotal"))
    bloques = [api.Titulo(_identificacion(x), 2)]
    if not x.acu:
        bloques.append(api.Parrafo("Precio sin descomposición disponible."))
    elif diferencia:
        bloques.append(api.Parrafo(
            "Existe una diferencia entre los componentes y el precio registrado; "
            "debe justificarse antes de aprobar el documento."))
    bloques.append(api.Tabla([
        api.Columna("Código", 12), api.Columna("Descripción", 38),
        api.Columna("Ud.", 8, "centro"),
        api.Columna("Rendimiento", 14, "derecha", 4),
        api.Columna("Precio unitario", 14, "derecha", d),
        api.Columna("Importe", 14, "derecha", d)], filas))
    return bloques


def _bloques_descompuestos(p, partidas):
    bloques = []
    for x in partidas:
        bloques.extend(_descomposicion(p, x))
    return bloques or [api.Parrafo("No existen partidas de este tipo.")]


def precios_auxiliares(p):
    return api.Documento("Cuadro de precios auxiliares",
                         [_cabecera(p), *_bloques_descompuestos(p, _auxiliares_usados(p))])


def precios_descompuestos(p):
    return api.Documento("Cuadro de precios descompuestos",
                         [_cabecera(p), *_bloques_descompuestos(p, p.hojas())])


_UNIDADES = ("cero", "uno", "dos", "tres", "cuatro", "cinco", "seis",
             "siete", "ocho", "nueve", "diez", "once", "doce", "trece",
             "catorce", "quince", "dieciséis", "diecisiete", "dieciocho",
             "diecinueve", "veinte", "veintiuno", "veintidós", "veintitrés",
             "veinticuatro", "veinticinco", "veintiséis", "veintisiete",
             "veintiocho", "veintinueve")
_DECENAS = ("", "", "veinte", "treinta", "cuarenta", "cincuenta",
            "sesenta", "setenta", "ochenta", "noventa")
_CENTENAS = ("", "ciento", "doscientos", "trescientos", "cuatrocientos",
             "quinientos", "seiscientos", "setecientos", "ochocientos",
             "novecientos")


def _apocopar(texto):
    if texto.endswith("veintiuno"):
        return texto[:-9] + "veintiún"
    if texto.endswith("uno"):
        return texto[:-3] + "un"
    return texto


def _entero_letras(n):
    if n < 0:
        return "menos " + _entero_letras(-n)
    if n < 30:
        return _UNIDADES[n]
    if n < 100:
        q, r = divmod(n, 10)
        return _DECENAS[q] + (" y " + _UNIDADES[r] if r else "")
    if n == 100:
        return "cien"
    if n < 1000:
        q, r = divmod(n, 100)
        return _CENTENAS[q] + (" " + _entero_letras(r) if r else "")
    for escala, singular, plural in (
        (10**12, "billón", "billones"), (10**6, "millón", "millones"),
        (1000, "mil", "mil"),
    ):
        if n >= escala:
            q, r = divmod(n, escala)
            pref = ("mil" if escala == 1000 and q == 1 else
                    "un " + singular if q == 1 else
                    _apocopar(_entero_letras(q)) + " " + plural)
            return pref + (" " + _entero_letras(r) if r else "")
    raise ValueError(n)


def _precio_letras(p, valor):
    from decimal import Decimal
    # Usar la precisión real de precio del proyecto, sin perder decimales.
    d = p.decimales
    v = Decimal(str(api.redondear(valor, d)))
    signo = "menos " if v < 0 else ""
    entero, _, frac = format(abs(v), f".{d}f").partition(".")
    n = int(entero)
    es_euro = p.moneda.simbolo == "€"
    if es_euro and d == 2:
        texto = _apocopar(_entero_letras(n))
        texto += (" de euros" if n and n % 10**6 == 0 else
                  " euro" if n == 1 else " euros")
        c = int(frac)
        if c:
            texto += " con " + _apocopar(_entero_letras(c))
            texto += " céntimo" if c == 1 else " céntimos"
        return signo + texto
    texto = _entero_letras(n)
    if frac:
        texto += " coma " + " ".join(_UNIDADES[int(c)] for c in frac)
    return signo + texto + " (" + p.moneda.simbolo + ")"


def cuadro_precios_1(p):
    filas = [[x.item, x.unidad, x.descripcion, x.precio_unitario,
              _precio_letras(p, x.precio_unitario)] for x in p.hojas()]
    return api.Documento("Cuadro de precios n.º 1", [_cabecera(p),
        api.Tabla([api.Columna("Código", 10), api.Columna("Ud.", 7),
                   api.Columna("Descripción", 37),
                   api.Columna("Precio unitario", 15, "derecha", p.decimales),
                   api.Columna("Precio en letra", 31)], filas)])


def cuadro_precios_2(p):
    bloques = [_cabecera(p), api.Parrafo(
        "Desglose de los precios registrados por componentes. La valoración "
        "de unidades incompletas se ajustará al pliego aplicable.")]
    for x in p.hojas():
        # No sumar simultáneamente auxiliares y sus componentes abiertos.
        grupos = []
        for tipo, nombre in NATURALEZAS:
            valor = api.redondear(fsum(i.parcial for i in x.acu_abierto
                                       if i.tipo == tipo), p.decimales)
            if valor:
                grupos.append([nombre, valor])
        resto = api.redondear(x.precio_unitario - fsum(f[1] for f in grupos),
                              p.decimales)
        if resto:
            grupos.append(["Diferencia no desglosada (requiere justificación)", resto])
        grupos.append(api.Fila(["Precio unitario", x.precio_unitario], "subtotal"))
        bloques += [api.Titulo(_identificacion(x), 2),
                    api.Tabla([api.Columna("Concepto", 75),
                               api.Columna("Importe", 25, "derecha", p.decimales)],
                              grupos)]
        if not x.acu:
            bloques.append(api.Parrafo("Precio sin descomposición disponible."))
        bloques.extend(_incompletas(p, x))
    return api.Documento("Cuadro de precios n.º 2", bloques)


def justificacion_precios(p):
    bloques = [_cabecera(p), api.Parrafo(
        "Referencias: artículos 130 y 131 del Real Decreto 1098/2001 y "
        "artículo 233 de la Ley 9/2017. Los precios se reproducen sin "
        "modificar el presupuesto. La justificación de la procedencia de "
        "precios y del porcentaje de costes indirectos debe completarla "
        "el autor del proyecto.")]
    bloques.extend(_justificacion_documentada(p))
    for _, tipo, titulo in CUADROS:
        bloques.extend([api.Titulo(titulo, 2),
                        *cuadro(p, tipo, titulo).bloques[-1:]])
    bloques += [api.SaltoPagina(), api.Titulo("Precios auxiliares", 2),
                *_bloques_descompuestos(p, _auxiliares_usados(p)),
                api.SaltoPagina(), api.Titulo("Precios descompuestos", 2),
                *_bloques_descompuestos(p, p.hojas())]
    return api.Documento("Anejo de justificación de precios", bloques)


# Mediciones y presupuesto: usar las cantidades y los parciales registrados.
# El área y el peso lineal del acero se conservan; no deducirlos de dimensiones.

def configurar_presupuesto(ctx):
    respuesta = ctx.pedir_datos(
        "Criterios del presupuesto",
        [api.Dato("pem_confirmado", "La suma de partidas incluye los costes "
                  "indirectos de ejecución aplicables", "si_no",
                  ctx.ajustes.get("pem_confirmado") is True),
         api.Dato("licitacion_publica", "Presupuesto base de licitación de obra pública",
                  "si_no", ctx.ajustes.get("licitacion_publica") is True)],
        texto="El informe reproduce los importes del proyecto. Estas opciones "
              "solo identifican los conceptos y no cambian precios ni porcentajes.")
    if respuesta is not None:
        ctx.guardar_ajustes({**ctx.ajustes, **respuesta})


def _lineas_medicion(p, x):
    if not x.mediciones:
        return [["Medición directa registrada", None, None, None, None,
                 None, None, x.metrado]]
    return [[m.descripcion, m.unidades, m.largo, m.ancho, m.alto,
             m.area, m.kg_m, m.parcial] for m in x.mediciones]


def _tabla_medicion(p, x):
    dm = p.decimales_metrado
    filas = _lineas_medicion(p, x)
    subtotal = api.redondear(fsum(f[-1] for f in filas), dm)
    diferencia = api.redondear(x.metrado - subtotal, dm)
    if diferencia:
        filas.append(api.Fila(["Suma del detalle", None, None, None, None,
                              None, None, subtotal], "subtotal"))
        filas.append(["Diferencia respecto a la medición registrada",
                      None, None, None, None, None, None, diferencia])
    filas.append(api.Fila([f"Medición total ({x.unidad})", None, None, None,
                          None, None, None, x.metrado], "subtotal"))
    return api.Tabla([
        api.Columna("Descripción", 30),
        api.Columna("N.º", 10, "derecha", 4),
        api.Columna("Largo", 10, "derecha", 4),
        api.Columna("Ancho", 10, "derecha", 4),
        api.Columna("Alto", 10, "derecha", 4),
        api.Columna("Área", 10, "derecha", 4),
        api.Columna("kg/m", 10, "derecha", 4),
        api.Columna("Parcial", 10, "derecha", dm)], filas)


def _bloques_mediciones(p, valorar=False):
    bloques = []
    for x, sub in piezas.recorrer(p):
        if sub:
            bloques.append(api.Titulo("Subpresupuesto: " + sub, 1))
        if x.es_titulo:
            bloques.append(api.Titulo(f"{x.item} — {x.descripcion}", 2))
            continue
        bloques.append(api.Titulo(_identificacion(x), 2))
        if x.especificacion:
            bloques.append(api.Parrafo(x.especificacion))
        bloques.append(_tabla_medicion(p, x))
        if valorar:
            bloques.append(api.Tabla([
                api.Columna("Medición", 30, "derecha", p.decimales_metrado),
                api.Columna("Precio unitario", 35, "derecha", p.decimales),
                api.Columna("Importe", 35, "derecha", p.decimales)],
                [[x.metrado, x.precio_unitario, x.parcial]]))
    return bloques or [api.Parrafo("El presupuesto no contiene partidas.")]


def estado_mediciones(p):
    return api.Documento("Estado de mediciones",
                         [_cabecera(p), *_bloques_mediciones(p)],
                         horizontal=True)


def mediciones_presupuesto(p):
    return api.Documento("Mediciones y presupuesto",
                         [_cabecera(p), *_bloques_mediciones(p, valorar=True),
                          api.SaltoPagina(), *_bloques_resumen(p)], horizontal=True)


def presupuesto_capitulos(p):
    filas = []
    for x, sub in piezas.recorrer(p):
        if sub:
            filas.append(api.Fila(["", "Subpresupuesto: " + sub], "titulo"))
        if x.es_titulo:
            filas.append(api.Fila([x.item, x.descripcion, None, None, None,
                                  x.parcial], "subtotal"))
        else:
            filas.append([x.item, x.descripcion, x.unidad, x.metrado,
                          x.precio_unitario, x.parcial])
    filas.append(api.Fila(["", "Suma de partidas", None, None, None,
                           p.costo_directo], "subtotal"))
    tabla = api.Tabla([
        api.Columna("Código", 12), api.Columna("Descripción", 40),
        api.Columna("Ud.", 8, "centro"),
        api.Columna("Medición", 13, "derecha", p.decimales_metrado),
        api.Columna("Precio unitario", 13, "derecha", p.decimales),
        api.Columna("Importe", 14, "derecha", p.decimales)], filas)
    return api.Documento("Presupuesto por capítulos",
                         [_cabecera(p), tabla, api.SaltoPagina(),
                          *_bloques_resumen(p)])


def _capitulos(p):
    """Raíces por subpresupuesto; no volver a sumar títulos subordinados."""
    importes = {x.id: x.parcial for x in p.hojas()}
    subtotales = piezas.sumar_titulos(p, importes)
    raices, filas = set(), []
    for x in p.partidas:
        sub = x.sub_presupuesto
        if any(s == sub and (x.item == i or x.item.startswith(i + "."))
               for s, i in raices):
            continue
        if x.es_titulo:
            raices.add((sub, x.item))
        filas.append([sub, x.item, x.descripcion,
                      subtotales[x.id] if x.es_titulo else importes[x.id]])
    return filas


def _rotulo_pie(p, l):
    nombre = l.nombre or ""
    n = nombre.strip().lower()
    sufijo = (f" — {piezas.pct(p, 100 * l.valor / p.costo_directo)} sobre partidas"
              if p.costo_directo else "")
    if l.codigo == "GG" and n.startswith("gastos generales"):
        return "Gastos generales (GG)" + sufijo
    if l.codigo == "UTIL" and (n.startswith("utilidad") or
                                n.startswith("beneficio industrial")):
        return "Beneficio industrial (BI)" + sufijo
    return l.etiqueta or nombre


def _bloques_resumen(p):
    d = p.decimales
    confirmado = p.ajustes.get("pem_confirmado") is True
    licitacion = p.ajustes.get("licitacion_publica") is True
    capitulos = _capitulos(p)
    suma = api.redondear(fsum(f[-1] for f in capitulos), d)
    diferencia = api.redondear(p.costo_directo - suma, d)
    if diferencia:
        capitulos.append(["", "", "Diferencia respecto a la suma registrada",
                          diferencia])
    capitulos.append(api.Fila(["", "", "Suma de partidas", p.costo_directo],
                               "subtotal"))
    bloques = [api.Titulo("Resumen por capítulos", 2),
               api.Tabla([api.Columna("Subpresupuesto", 20),
                          api.Columna("Código", 12),
                          api.Columna("Capítulo", 48),
                          api.Columna("Importe", 20, "derecha", d)], capitulos)]
    base = api.redondear(p.costo_directo, d)
    filas = [api.Fila(["Presupuesto de ejecución material (PEM)" if confirmado
                       else "Suma de partidas (base del PEM por comprobar)", base],
                      "subtotal")]
    sin_impuesto = [l for l in p.pie if l.tipo != "subtotal" and not l.es_impuesto]
    impuestos = [l for l in p.pie if l.tipo != "subtotal" and l.es_impuesto]
    for l in sin_impuesto:
        filas.append([_rotulo_pie(p, l), l.valor])
    base = api.redondear(base + fsum(l.valor for l in sin_impuesto), d)
    filas.append(api.Fila(["Presupuesto antes de impuestos", base], "subtotal"))
    for l in impuestos:
        filas.append([l.etiqueta or l.nombre, l.valor])
    calculado = api.redondear(base + fsum(l.valor for l in impuestos), d)
    descuadre = api.redondear(p.total - calculado, d)
    if descuadre:
        filas.append(["Diferencia respecto al total registrado", descuadre])
    import re
    solo_iva = bool(impuestos) and all(re.search(r"\bIVA\b", l.nombre or "", re.I)
                                       and l.tipo == "pct_sub" for l in impuestos)
    gg = [l for l in sin_impuesto if _rotulo_pie(p, l).startswith("Gastos generales (GG)")]
    bi = [l for l in sin_impuesto if _rotulo_pie(p, l).startswith("Beneficio industrial (BI)")]
    # El art. 131 establece 13–17 % y 6 % para su ámbito. No modificar
    # porcentajes ni ocultar partidas extra cuando el proyecto no encaja.
    cd = p.costo_directo
    tasas_ok = (cd > 0 and len(gg) == len(bi) == 1
                and api.redondear(cd * .13, d) <= gg[0].valor <= api.redondear(cd * .17, d)
                and bi[0].valor == api.redondear(cd * .06, d)
                and not any(l.valor for l in sin_impuesto if l not in gg + bi))
    base_iva_ok = (solo_iva and len(impuestos) == 1 and
                   impuestos[0].valor == api.redondear(base * impuestos[0].pct / 100, d))
    es_pbl = (confirmado and licitacion and tasas_ok and base_iva_ok
              and not descuadre and not diferencia)
    filas.append(api.Fila(["Presupuesto base de licitación (PBL)" if es_pbl else
                           "Total del presupuesto", p.total], "subtotal"))
    bloques += [api.Titulo("Resumen económico", 2),
                api.Tabla([api.Columna("Concepto", 75),
                           api.Columna("Importe", 25, "derecha", d)], filas)]
    if not confirmado:
        bloques.append(api.Parrafo(
            "Para identificar la suma de partidas como PEM, verificar los "
            "costes indirectos de ejecución conforme al artículo 130 del "
            "Real Decreto 1098/2001 cuando resulte aplicable."))
    if licitacion:
        bloques.append(api.Parrafo(
            "Comprobar el artículo 131 del Real Decreto 1098/2001 y el artículo "
            "100 de la Ley 9/2017: porcentajes de gastos generales y beneficio "
            "industrial aplicables, base del IVA y demás requisitos del contrato. "
            "No se modifican los importes para hacerlos coincidir con una tasa "
            "predeterminada."))
    if licitacion and not (tasas_ok and base_iva_ok):
        bloques.append(api.Parrafo(
            "El desglose no coincide con el modelo general del artículo 131 "
            "(GG del 13 al 17 %, BI del 6 % e IVA sobre el subtotal). "
            "Comprobar el régimen aplicable; no se etiqueta automáticamente como PBL.",
            negrita=True))
    if impuestos and not solo_iva:
        bloques.append(api.Parrafo(
            "El presupuesto contiene impuestos distintos del IVA ordinario "
            "sobre el subtotal o usa otra base. Revisar la configuración fiscal."))
    if diferencia or descuadre:
        bloques.append(api.Parrafo(
            "Hay diferencias entre el desglose y los importes registrados. "
            "Revisar el presupuesto antes de aprobar el informe.", negrita=True))
    return bloques


def resumen_presupuesto(p):
    return api.Documento("Resumen del presupuesto",
                         [_cabecera(p), *_bloques_resumen(p)])


# Certificaciones: el motor conserva los importes de cada período cerrado.
# Cerrar un período en el programa no equivale a aprobación administrativa.

def seleccionar_certificacion(ctx):
    p = ctx.presupuesto
    if not p.certificaciones:
        raise api.ErrorComplemento("No hay períodos registrados en ejecución de obra.")
    opciones = [f"{c.numero} — {c.desde or 'sin fecha'} / {c.hasta or 'sin fecha'}"
                f" ({c.estado})" for c in p.certificaciones]
    elegido = ctx.ajustes.get("certificacion_numero")
    indice = next((i for i, c in enumerate(p.certificaciones)
                   if c.numero == elegido), len(opciones) - 1)
    r = ctx.pedir_datos("Seleccionar certificación", [
        api.Dato("periodo", "Período", "opcion", opciones[indice],
                 opciones=opciones)])
    if r is not None:
        numero = p.certificaciones[opciones.index(r["periodo"])].numero
        ctx.guardar_ajustes({**ctx.ajustes, "certificacion_numero": numero})


def _certificacion_elegida(p):
    if not p.certificaciones:
        raise api.ErrorComplemento("No hay períodos registrados en ejecución de obra.")
    n = p.ajustes.get("certificacion_numero")
    if n is None:
        n = max(c.numero for c in p.certificaciones)
    return p.certificacion(n)


def _cabecera_certificacion(p, c):
    anterior_abierto = any(x.numero < c.periodo.numero and x.estado != "cerrada"
                          for x in p.certificaciones)
    bloques = [_cabecera(p), api.Campos([
        ("Certificación n.º", str(c.periodo.numero)),
        ("Desde", c.periodo.desde or "Sin fecha"),
        ("Hasta", c.periodo.hasta or "Sin fecha"),
        ("Estado interno", c.periodo.estado)]),
        api.Parrafo("Relación valorada de la obra registrada. Importes a precios "
                    "de las partidas, sin gastos generales, beneficio industrial, "
                    "IVA ni otros ajustes contractuales añadidos por este informe.")]
    if c.periodo.estado != "cerrada" or anterior_abierto:
        bloques.append(api.Parrafo(
            "BORRADOR: existen períodos abiertos con precios o mediciones "
            "susceptibles de modificación.", negrita=True))
    bloques.append(api.Parrafo(
        "El presupuesto de referencia es el vigente en el programa, no una copia "
        "inmutable del contrato inicial. El estado cerrado no acredita aprobación, "
        "firma ni pago."))
    return bloques


def _tabla_certificacion(p, c, origen):
    dm, d = p.decimales_metrado, p.decimales
    columnas = [api.Columna("Código", 9), api.Columna("Descripción", 27 if origen else 36),
                api.Columna("Ud.", 5, "centro")]
    if origen:
        columnas += [
            api.Columna("Medición a origen", 10, "derecha", dm),
            api.Columna("Importe anterior", 12, "derecha", d),
            api.Columna("Importe del período", 12, "derecha", d),
            api.Columna("Importe a origen", 13, "derecha", d),
            api.Columna("Saldo de obra", 12, "derecha", d)]
    else:
        columnas += [
            api.Columna("Medición del período", 15, "derecha", dm),
            api.Columna("Precio unitario del período", 17, "derecha", d),
            api.Columna("Importe del período", 18, "derecha", d)]
    filas = []
    anterior = None
    varios = len({x.sub_presupuesto for x in c.lineas}) > 1
    for x in c.lineas:
        if varios and x.sub_presupuesto != anterior:
            filas.append(api.Fila(["", "Subpresupuesto: " + (x.sub_presupuesto or "Principal")],
                                  "titulo"))
        anterior = x.sub_presupuesto
        base = [x.codigo, x.descripcion, x.unidad]
        if origen:
            filas.append(base + [x.medicion_origen, x.importe_anterior,
                                 x.importe_periodo, x.importe_origen, x.importe_saldo])
        else:
            filas.append(base + [x.medicion_periodo, x.precio_unitario, x.importe_periodo])
    if origen:
        tot = ["", "Total", None, None, c.importe_anterior, c.importe_periodo,
               c.importe_origen, c.importe_saldo]
    else:
        tot = ["", "Total", None, None, None, c.importe_periodo]
    filas.append(api.Fila(tot, "subtotal"))
    return api.Tabla(columnas, filas)


def _resumen_certificacion(p, c):
    filas = [["Presupuesto de referencia (partidas)", c.importe_base],
             ["Importe anterior", c.importe_anterior],
             ["Importe del período", c.importe_periodo],
             api.Fila(["Importe a origen", c.importe_origen], "subtotal"),
             ["Saldo respecto al presupuesto de referencia", c.importe_saldo]]
    return api.Tabla([api.Columna("Concepto", 75),
                      api.Columna("Importe", 25, "derecha", p.decimales)], filas)


def certificacion_parcial(p):
    c = _certificacion_elegida(p)
    return api.Documento(f"Certificación parcial n.º {c.periodo.numero}",
                         [*_cabecera_certificacion(p, c),
                          _tabla_certificacion(p, c, False),
                          _resumen_certificacion(p, c), *_economia_certificacion(p, c, False)], horizontal=True)


def certificacion_origen(p):
    c = _certificacion_elegida(p)
    return api.Documento(f"Certificación a origen n.º {c.periodo.numero}",
                         [*_cabecera_certificacion(p, c),
                          _tabla_certificacion(p, c, True),
                          _resumen_certificacion(p, c), *_economia_certificacion(p, c, True)], horizontal=True)


def configurar_liquidacion(ctx):
    p = ctx.presupuesto
    if not p.certificaciones:
        raise api.ErrorComplemento("No hay períodos registrados en ejecución de obra.")
    c = p.certificacion(max(x.numero for x in p.certificaciones))
    a = ctx.ajustes
    r = ctx.pedir_datos("Datos de la propuesta de liquidación", [
        api.Dato("liq_referencia", "Referencia de la certificación final y expediente",
                 "texto", piezas.texto(a, "liq_referencia")),
        api.Dato("liq_recepcion", "Acta de recepción: fecha y referencia", "texto",
                 piezas.texto(a, "liq_recepcion")),
        api.Dato("liq_garantia", "Garantía: vencimiento, informe y situación", "parrafo",
                 piezas.texto(a, "liq_garantia", maximo=5000)),
        api.Dato("liq_final", "Total final reconocido, incluidos impuestos",
                 valor=piezas.numero(a, "liq_final", 0, 0, 1e12)),
        api.Dato("liq_abonos", "Abonos efectivamente realizados (misma base)",
                 valor=piezas.numero(a, "liq_abonos", 0, 0, 1e12)),
        api.Dato("liq_otros_creditos", "Otros créditos no incluidos en total final",
                 valor=piezas.numero(a, "liq_otros_creditos", 0, 0, 1e12)),
        api.Dato("liq_deducciones", "Deducciones no incluidas en total final ni abonos",
                 valor=piezas.numero(a, "liq_deducciones", 0, 0, 1e12)),
        api.Dato("liq_detalle", "Justificación de ajustes, retenciones y pagos",
                 "parrafo", piezas.texto(a, "liq_detalle", maximo=5000)),
        api.Dato("liq_confirmado", "Datos contrastados con documentación contractual y contable",
                 "si_no", a.get("liq_confirmado") is True)],
        texto="Introduce importes en la moneda del proyecto, todos con la misma "
              "base fiscal. No confundas certificaciones emitidas con pagos. "
              "No incluyas dos veces los mismos ajustes. La propuesta no aprueba "
              "ni liquida administrativamente el contrato.")
    if r is not None:
        ctx.guardar_ajustes({**a, **r, "liq_huella": _huella_liquidacion(p, c)})


def _huella_liquidacion(p, c):
    return _huella(c.periodo.numero, c.importe_origen, c.importe_base,
                   [(x.numero, x.desde, x.hasta, x.estado) for x in p.certificaciones],
                   [(x.partida_id, x.medicion_origen, x.importe_origen) for x in c.lineas])


def liquidacion_obra(p):
    if not p.certificaciones:
        raise api.ErrorComplemento("No hay períodos registrados en ejecución de obra.")
    c = p.certificacion(max(x.numero for x in p.certificaciones))
    a = p.ajustes
    ref = piezas.texto(a, "liq_referencia")
    claves = ("liq_final", "liq_abonos", "liq_otros_creditos", "liq_deducciones")
    import math
    valores_validos = all(type(a.get(k)) in (int, float)
                          and math.isfinite(a[k]) and 0 <= a[k] <= 1e12 for k in claves)
    completos = (a.get("liq_confirmado") is True and bool(ref) and valores_validos
                 and all(x.estado == "cerrada" for x in p.certificaciones)
                 and a.get("liq_huella") == _huella_liquidacion(p, c))
    detalle = piezas.texto(a, "liq_detalle", maximo=5000)
    if valores_validos and (a["liq_otros_creditos"] or a["liq_deducciones"]) and not detalle:
        completos = False
    bloques = [_cabecera(p), api.Parrafo("PROPUESTA — no constituye una liquidación "
                 "aprobada. Referencia: artículo 243 de la Ley 9/2017 y artículos "
                 "166 y 169 del Real Decreto 1098/2001, según su ámbito.", negrita=True),
               api.Titulo("Resumen de ejecución registrado", 2),
               _resumen_certificacion(p, c),
               api.Campos([("Acta de recepción", piezas.texto(a, "liq_recepcion") or "Sin documentar"),
                           ("Garantía e informe", piezas.texto(a, "liq_garantia", maximo=5000) or "Sin documentar")])]
    if not completos:
        bloques.append(api.Parrafo(
            "Saldo de liquidación no calculado: cerrar los períodos internos, "
            "aportar la referencia de la certificación final, los importes "
            "reconocidos, pagos y ajustes, y confirmar la documentación en "
            "«Informes de España: datos de liquidación». Si ha cambiado la ejecución, "
            "volver a contrastar los importes. No se deduce el saldo "
            "a pagar de la obra pendiente de ejecutar.", negrita=True))
    else:
        d = p.decimales
        final, abonos, creditos, deducciones = (a[k] for k in claves)
        saldo = api.redondear(fsum([final, creditos, -deducciones, -abonos]), d)
        bloques += [api.Campos([("Referencia", ref)]),
                    api.Titulo("Cuenta de liquidación propuesta", 2),
                    api.Tabla([api.Columna("Concepto", 75),
                               api.Columna("Importe", 25, "derecha", d)],
                              [["Total final reconocido", final],
                               ["Otros créditos", creditos],
                               ["Deducciones", -deducciones],
                               ["Abonos efectivamente realizados", -abonos],
                               api.Fila(["Saldo propuesto (positivo a favor del contratista)",
                                         saldo], "subtotal")])]
        if detalle:
            bloques.append(api.Parrafo(detalle))
    return api.Documento("Propuesta de liquidación de obra", bloques)


def configurar_justificacion(ctx):
    a = ctx.ajustes
    campos = [("jp_fecha", "Fecha de referencia"), ("jp_mo", "Mano de obra: convenio y costes"),
              ("jp_mat", "Materiales: ofertas, bases y transporte a obra"),
              ("jp_eq", "Maquinaria: utilización y amortización"),
              ("jp_sc", "Subcontratas: procedencia y alcance"),
              ("jp_ci_detalle", "Desglose y criterio de imputación de indirectos")]
    r = ctx.pedir_datos("Justificación de precios",
        [api.Dato(k, n, "parrafo", piezas.texto(a, k, maximo=5000)) for k, n in campos] +
        [api.Dato("jp_cd", "Costes directos de referencia", valor=piezas.numero(a, "jp_cd", 0, 0, 1e12)),
         api.Dato("jp_ci", "Costes indirectos de ejecución estimados", valor=piezas.numero(a, "jp_ci", 0, 0, 1e12)),
         api.Dato("jp_confirmado", "Datos documentados por el autor del proyecto", "si_no", False)],
        texto="Art. 130 RD 1098/2001: excluir IVA, gastos generales de estructura, "
              "beneficio industrial e indirectos ya valorados por separado.")
    if r is not None:
        ctx.guardar_ajustes({**a, **r})


def _numero_valido(v, minimo=0, maximo=1e12):
    return type(v) in (int, float) and isfinite(v) and minimo <= v <= maximo


def _justificacion_documentada(p):
    a = getattr(p, 'ajustes', {})
    bloques = [api.Titulo("Procedencia y fecha de los precios", 2)]
    for k, n in (("jp_fecha", "Fecha de referencia"), ("jp_mo", "Mano de obra"),
                 ("jp_mat", "Materiales"), ("jp_eq", "Maquinaria"), ("jp_sc", "Subcontratas")):
        bloques += [api.Titulo(n, 3), api.Parrafo(piezas.texto(a, k, maximo=5000)
                                               or "Sin documentación aportada.")]
    bloques.append(api.Titulo("Justificación de los costes indirectos", 2))
    cd, ci = a.get("jp_cd"), a.get("jp_ci")
    detalle = piezas.texto(a, "jp_ci_detalle", maximo=5000)
    if a.get("jp_confirmado") is True and _numero_valido(cd, .000001) and _numero_valido(ci) and detalle:
        bloques += [api.Tabla([api.Columna("Concepto", 75),
                              api.Columna("Importe", 25, "derecha", p.decimales)],
                             [["Costes directos de referencia", cd], ["Costes indirectos estimados", ci]]),
                    api.Parrafo(f"Coeficiente de costes indirectos: {piezas.pct(p, 100*ci/cd)}."),
                    api.Parrafo(detalle),
                    api.Parrafo("Comprobar su incorporación a los precios unitarios; no se aplica de nuevo.")]
    else:
        bloques.append(api.Parrafo("Costes indirectos pendientes de justificar; no se presume un porcentaje."))
    return bloques


def _huella(*datos):
    return hashlib.sha256(json.dumps(datos, ensure_ascii=False, sort_keys=True,
                                     separators=(",", ":")).encode("utf-8")).hexdigest()


def _huella_partida(x):
    return _huella(x.item, x.descripcion, x.unidad, x.precio_unitario,
                   [(i.codigo, i.tipo, i.unidad, i.cantidad, i.precio, i.parcial)
                    for i in x.acu_abierto])


def configurar_incompletas(ctx):
    hojas = ctx.presupuesto.hojas()
    if not hojas:
        raise api.ErrorComplemento("No hay partidas.")
    opciones = [f"{x.id} — {x.item} — {x.descripcion[:80]}" for x in hojas]
    r = ctx.pedir_datos("Unidad de obra incompleta", [
        api.Dato("partida", "Partida", "opcion", opciones[0], opciones=opciones)])
    if r is None:
        return
    x = hojas[opciones.index(r["partida"])]
    a, pref = ctx.ajustes, f"cp2_{x.id}_"
    r = ctx.pedir_datos("Valoración de unidad incompleta", [
        api.Dato("referencia", "Referencia del pliego o criterio autorizado", "texto", piezas.texto(a, pref+"referencia")),
        api.Dato("criterio", "Parte ejecutada y criterio de valoración", "parrafo", piezas.texto(a, pref+"criterio", maximo=5000)),
        api.Dato("importe", "Importe unitario reconocido por la parte ejecutada",
                 valor=piezas.numero(a, pref+"importe", 0, 0, max(0, x.precio_unitario)),
                 maximo=max(0, x.precio_unitario)),
        api.Dato("confirmado", "Valoración contrastada", "si_no", False)],
        texto="No se deduce automáticamente del porcentaje de avance ni se altera el precio completo.")
    if r is not None:
        ctx.guardar_ajustes({**a, **{pref+k: v for k, v in r.items()}, pref+"huella": _huella_partida(x)})


def _incompletas(p, x):
    pref, a = f"cp2_{x.id}_", p.ajustes if hasattr(p, "ajustes") else {}
    if pref+"huella" not in a:
        return []
    ref = piezas.texto(a, pref+"referencia")
    criterio = piezas.texto(a, pref+"criterio", maximo=5000)
    valor = a.get(pref+"importe")
    if (a.get(pref+"confirmado") is not True or not ref or not criterio or
            not _numero_valido(valor, 0, x.precio_unitario) or
            a.get(pref+"huella") != _huella_partida(x)):
        return [api.Parrafo("Valoración de unidad incompleta pendiente de revisar.", negrita=True)]
    return [api.Titulo("Valoración de unidad incompleta", 3),
            api.Campos([("Referencia", ref), ("Criterio", criterio)]),
            api.Tabla([api.Columna("Concepto", 75),
                       api.Columna("Importe unitario", 25, "derecha", p.decimales)],
                      [["Parte ejecutada reconocida", valor]])]


_ECO = (("gg", "Gastos generales (%)", 0, 100, 0),
        ("bi", "Beneficio industrial (%)", 0, 100, 0),
        ("coef", "Coeficiente de adjudicación", 0, 10, 1),
        ("ajuste", "Otros ajustes antes de IVA", -1e12, 1e12, 0),
        ("iva", "IVA (%)", 0, 100, 0),
        ("deduccion", "Deducciones posteriores al IVA", 0, 1e12, 0))


def _huella_cert(c):
    return _huella(c.periodo.numero, c.periodo.desde, c.periodo.hasta, c.periodo.estado,
                   c.importe_periodo, [(x.partida_id, x.medicion_periodo,
                                        x.precio_unitario, x.importe_periodo)
                                       for x in c.lineas])


def configurar_economia_certificacion(ctx):
    c = _certificacion_elegida(ctx.presupuesto)
    a, pref = ctx.ajustes, f"cert_{c.periodo.numero}_"
    campos = [api.Dato("ref", "Contrato, pliego y referencia del período", "texto", piezas.texto(a, pref+"ref"))]
    campos += [api.Dato(k, n, valor=piezas.numero(a, pref+k, defecto, minimo, maximo),
                        minimo=minimo, maximo=maximo, decimales=6 if k == "coef" else 2)
               for k, n, minimo, maximo, defecto in _ECO]
    campos += [api.Dato("detalle", "Justificación de ajustes, base fiscal y deducciones",
                        "parrafo", piezas.texto(a, pref+"detalle", maximo=5000)),
               api.Dato("confirmado", "Condiciones e importes contrastados para este período",
                        "si_no", False)]
    r = ctx.pedir_datos(f"Importes de certificación n.º {c.periodo.numero}", campos,
        texto="Modelo general a precios de ejecución material: GG y BI sobre partidas, "
              "coeficiente de adjudicación, ajustes antes de IVA, IVA y deducciones posteriores. "
              "Si el contrato usa otra base fiscal, no confirmar este modelo.")
    if r is not None:
        ctx.guardar_ajustes({**a, **{pref+k: v for k, v in r.items()}, pref+"huella": _huella_cert(c)})


def _economia_periodo(p, c):
    a, pref, d = p.ajustes, f"cert_{c.periodo.numero}_", p.decimales
    if (a.get(pref+"confirmado") is not True or not piezas.texto(a, pref+"ref") or
        a.get(pref+"huella") != _huella_cert(c) or c.periodo.estado != "cerrada" or
        not all(_numero_valido(a.get(pref+k), minimo, maximo) for k, _, minimo, maximo, _ in _ECO)):
        return None
    v = {k: a[pref+k] for k, *_ in _ECO}
    if (v["ajuste"] or v["deduccion"]) and not piezas.texto(a, pref+"detalle"):
        return None
    red = lambda n: api.redondear(n, d)
    pem = c.importe_periodo
    gg, bi = red(pem*v["gg"]/100), red(pem*v["bi"]/100)
    adjudicado = red((pem+gg+bi)*v["coef"])
    base = red(adjudicado+v["ajuste"])
    iva = red(base*v["iva"]/100)
    bruto = red(base+iva)
    return (pem, gg, bi, adjudicado, v["ajuste"], base, iva, bruto,
            -v["deduccion"], red(bruto-v["deduccion"]))


def _economia_certificacion(p, c, origen):
    periodos = [x for x in p.certificaciones if x.numero <= c.periodo.numero] if origen else [c.periodo]
    calculos = []
    for periodo in periodos:
        dato = c if periodo.numero == c.periodo.numero else p.certificacion(periodo.numero)
        eco = _economia_periodo(p, dato)
        if eco is None:
            return [api.Parrafo("Desglose contractual no disponible para todos los períodos solicitados. "
                               "No se aplican porcentajes actuales a períodos anteriores.", negrita=True)]
        calculos.append(eco)
    if not calculos:
        return []
    totales = [api.redondear(fsum(col), p.decimales) for col in zip(*calculos)]
    nombres = ("Importe de partidas", "Gastos generales", "Beneficio industrial",
               "Importe tras coeficiente de adjudicación", "Ajustes antes de IVA",
               "Base imponible", "IVA", "Importe con IVA", "Deducciones", "Importe neto propuesto")
    filas = [[n, v] for n, v in zip(nombres, totales)]
    filas[-1] = api.Fila(filas[-1], "subtotal")
    bloques = [api.Titulo("Desglose económico " + ("a origen" if origen else "del período"), 2),
               api.Tabla([api.Columna("Concepto", 75),
                          api.Columna("Importe", 25, "derecha", p.decimales)], filas)]
    for periodo in periodos:
        pref, a = f"cert_{periodo.numero}_", p.ajustes
        bloques.append(api.Parrafo(f"Período {periodo.numero}: {piezas.texto(a, pref+'ref')}; "
            f"GG {piezas.pct(p, a[pref+'gg'])}; BI {piezas.pct(p, a[pref+'bi'])}; "
            f"coeficiente {p.moneda.numero(a[pref+'coef'], 6)}; IVA {piezas.pct(p, a[pref+'iva'])}. "
            + piezas.texto(a, pref+"detalle", maximo=5000)))
    bloques.append(api.Parrafo("Importe calculado según las condiciones aportadas. No acredita aprobación ni pago."))
    return bloques
