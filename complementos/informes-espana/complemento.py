# SPDX-License-Identifier: GPL-3.0-or-later
"""Cuadros de recursos por naturaleza, sin modificar el presupuesto."""
from math import fsum
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP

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
    app.accion("configurar-certificacion", "Informes de España: condiciones de certificación…", configurar_certificacion)
    for clave, tipo, titulo in CUADROS:
        def reporte(p, tipo=tipo, titulo=titulo):
            return cuadro(p, tipo, titulo)
        app.reporte(clave, titulo, reporte, formatos=("pdf", "xlsx"))
    for clave, titulo, fn in (
        ("precios-auxiliares", "Cuadro de precios auxiliares", precios_auxiliares),
        ("precios-descompuestos", "Cuadro de precios descompuestos", precios_descompuestos),
        ("precios-1", "Cuadro de precios n.º 1", cuadro_precios_1),
        ("precios-2", "Cuadro de precios n.º 2", cuadro_precios_2),
        ("justificacion-precios", "Anejo de descomposición de precios", justificacion_precios),
        ("estado-mediciones", "Estado de mediciones", estado_mediciones),
        ("mediciones-presupuesto", "Mediciones y presupuesto", mediciones_presupuesto),
        ("presupuesto-capitulos", "Presupuesto por capítulos", presupuesto_capitulos),
        ("resumen-presupuesto", "Resumen del presupuesto", resumen_presupuesto),
        ("certificacion-parcial", "Relación valorada del período", certificacion_parcial),
        ("certificacion-origen", "Relación valorada a origen", certificacion_origen),
        ("certificacion-mediciones", "Control de mediciones certificadas", control_mediciones),
        ("certificacion-economica", "Simulación económica de certificación", certificacion_economica),
    ):
        app.reporte(clave, titulo, fn, formatos=("pdf", "xlsx"))


def _naturaleza(r):
    # El motor conserva cuatro familias de recursos. Los porcentajes de
    # costes indirectos tienen identidad propia en el informe español.
    import re
    unidad = (r.unidad or "").strip().lower()
    descripcion = (r.descripcion or "").strip()
    # Líneas de salvaguarda creadas por el importador BC3: representan
    # precios declarados, no compras, servicios ni subcontratas acreditadas.
    if (descripcion.casefold().startswith("precio declarado sin desglose utilizable:")
            or descripcion.casefold().endswith(" — importe global sin desglose")):
        return "SIN_DESGLOSE"
    if (unidad.startswith("%ci") or
            re.match(r"^(?:costes?|costos?|c\.)\s+indirectos\b", descripcion, re.I)):
        return "CI"
    if r.tipo == "SC" and unidad == "%prev":
        return "OTROS_PCT"
    return r.tipo


def _cuadro_porcentuales(p, tipo, titulo, nota=None):
    recursos = sorted((r for r in p.insumos if _naturaleza(r)==tipo),
                      key=lambda r:(r.codigo or "",r.descripcion or ""))
    if not recursos:
        return []
    filas = [[r.codigo,r.descripcion,r.parcial] for r in recursos]
    filas.append(api.Fila(["","Total",api.redondear(fsum(r.parcial for r in recursos),p.decimales)],"subtotal"))
    return [api.Titulo(titulo,2),
            api.Parrafo(nota or ("Importes acumulados de los análisis. Las bases y los porcentajes "
                        "por unidad de obra figuran en sus precios descompuestos.")),
            api.Tabla([api.Columna("Código",18),api.Columna("Concepto",62),
                       api.Columna("Importe",20,"derecha",p.decimales)],filas)]


def cuadro(p, tipo, titulo):
    """Consolida exclusivamente la naturaleza solicitada.

    Las cantidades, precios e importes proceden del presupuesto calculado
    por IngePresupuestos. No se recalculan a partir de valores mostrados.
    """
    recursos = sorted(
        (r for r in p.insumos if _naturaleza(r) == tipo),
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
    ("OTROS_PCT", "Otros conceptos porcentuales"), ("CI", "Costes indirectos"),
    ("SIN_DESGLOSE", "Importes declarados sin desglose disponible"),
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
    elif any(_naturaleza(i) == "SIN_DESGLOSE" for i in x.acu):
        bloques.append(api.Parrafo("Se conserva un importe declarado sin descomposición "
                                  "utilizable. No acredita su composición ni su naturaleza."))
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
                                       if _naturaleza(i) == tipo), p.decimales)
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
    return api.Documento("Cuadro de precios n.º 2", bloques)


def justificacion_precios(p):
    bloques = [_cabecera(p), api.Parrafo(
        "Referencias: artículos 130 y 131 del Real Decreto 1098/2001 y "
        "artículo 233 de la Ley 9/2017. Los precios se reproducen sin "
        "modificar el presupuesto. La procedencia de los precios y la justificación del coeficiente "
        "de costes indirectos no forman parte de este informe; deben "
        "documentarse por separado cuando proceda.")]
    for _, tipo, titulo in CUADROS:
        bloques.extend([api.Titulo(titulo, 2),
                        *cuadro(p, tipo, titulo).bloques[-1:]])
    bloques.extend(_cuadro_porcentuales(p,"OTROS_PCT","Otros conceptos porcentuales"))
    bloques.extend(_cuadro_porcentuales(p,"CI","Costes indirectos"))
    bloques.extend(_cuadro_porcentuales(p,"SIN_DESGLOSE",
        "Importes declarados sin desglose disponible",
        "Precios declarados conservados por el importador. No se asignan a una "
        "naturaleza de recurso sin justificación documental."))
    auxiliares = _auxiliares_usados(p)
    if auxiliares:
        bloques += [api.SaltoPagina(), api.Titulo("Precios auxiliares", 2),
                    *_bloques_descompuestos(p, auxiliares)]
    bloques += [api.SaltoPagina(), api.Titulo("Precios descompuestos", 2),
                *_bloques_descompuestos(p, p.hojas())]
    return api.Documento("Anejo de descomposición de precios", bloques)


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
    return api.Documento(f"Relación valorada del período n.º {c.periodo.numero}",
                         [*_cabecera_certificacion(p, c),
                          _tabla_certificacion(p, c, False),
                          _resumen_certificacion(p, c)], horizontal=True)


def certificacion_origen(p):
    c = _certificacion_elegida(p)
    return api.Documento(f"Relación valorada a origen n.º {c.periodo.numero}",
                         [*_cabecera_certificacion(p, c),
                          _tabla_certificacion(p, c, True),
                          _resumen_certificacion(p, c)], horizontal=True)


# Informes de ejecución adicionales. El complemento solo usa la API pública.
def control_mediciones(p):
    c = _certificacion_elegida(p)
    dm = p.decimales_metrado
    columnas = [api.Columna("Código", 9), api.Columna("Descripción", 30),
                api.Columna("Ud.", 5, "centro")]
    columnas += [api.Columna(t, 11 if i < 4 else 12, "derecha", dm)
                 for i, t in enumerate(("Prevista", "Anterior", "Período",
                                        "A origen", "Pendiente"))]
    filas = []
    anterior = None
    varios = len({x.sub_presupuesto for x in c.lineas}) > 1
    for x in c.lineas:
        if varios and x.sub_presupuesto != anterior:
            filas.append(api.Fila(["", "Subpresupuesto: " + (x.sub_presupuesto or "Principal")], "titulo"))
        anterior = x.sub_presupuesto
        filas.append([x.codigo, x.descripcion, x.unidad, x.medicion_base,
                      x.medicion_anterior, x.medicion_periodo, x.medicion_origen,
                      x.medicion_saldo])
    return api.Documento(f"Control de mediciones certificadas n.º {c.periodo.numero}",
                         [*_cabecera_certificacion(p, c),
                          api.Parrafo("No se suman cantidades de unidades de medida distintas. "
                                      "El saldo negativo indica exceso respecto a la medición vigente."),
                          api.Tabla(columnas, filas)], horizontal=True)


_CERT_TASAS = (("cert_gg", "Gastos generales (%)", 100, 2),
               ("cert_bi", "Beneficio industrial (%)", 100, 2),
               ("cert_coef", "Coeficiente de adjudicación", 10, 8),
               ("cert_iva", "IVA (%)", 100, 2))
_CERT_CONFIRM = "cert_precios_proyecto"


def _decimal_cert(x):
    if isinstance(x, bool):
        raise api.ErrorComplemento("Condición económica no válida.")
    try:
        v = Decimal(str(x))
    except (InvalidOperation, ValueError):
        raise api.ErrorComplemento("Condición económica no válida.") from None
    if not v.is_finite():
        raise api.ErrorComplemento("Condición económica no finita.")
    return v


def _condiciones_cert(ajustes):
    if ajustes.get(_CERT_CONFIRM) is not True:
        raise api.ErrorComplemento("Configure las condiciones y confirme precios de proyecto sin baja.")
    valores = []
    for clave, titulo, maximo, decimales in _CERT_TASAS:
        v = _decimal_cert(ajustes.get(clave))
        if not 0 <= v <= maximo or (clave == "cert_coef" and v == 0):
            raise api.ErrorComplemento(titulo + ": valor fuera de rango.")
        valores.append(v)
    return tuple(valores)


def configurar_certificacion(ctx):
    p = ctx.presupuesto
    if p.moneda.nombre not in ("Euro", "Euros") or p.decimales != 2:
        raise api.ErrorComplemento("La simulación requiere un proyecto en euros con dos decimales monetarios.")
    a = ctx.ajustes
    campos = [api.Dato(k, t, "numero", a.get(k, 1 if k == "cert_coef" else 0),
                       minimo=0, maximo=m, decimales=d)
              for k, t, m, d in _CERT_TASAS]
    campos.append(api.Dato(_CERT_CONFIRM,
                          "Confirmo los precios de proyecto sin coeficiente y las condiciones indicadas",
                          "si_no", False))
    r = ctx.pedir_datos("Condiciones para simulación económica", campos,
                       texto="Indique los valores del contrato. No se deducen del presupuesto. "
                             "No constituye emisión, aprobación ni pago de certificaciones.")
    if r is not None:
        _condiciones_cert(r)
        ctx.guardar_ajustes({**a, **r})


def _red_cert(x):
    return x.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def _importes_cert(importe, condiciones):
    gg_pct, bi_pct, coef, iva_pct = condiciones
    pem = _red_cert(_decimal_cert(importe))
    gg = _red_cert(pem * gg_pct / 100)
    bi = _red_cert(pem * bi_pct / 100)
    antes = pem + gg + bi
    base = _red_cert(antes * coef)
    iva = _red_cert(base * iva_pct / 100)
    return (pem, gg, bi, antes, base - antes, base, iva, base + iva)


def _sumar_cert(importes):
    return tuple(sum((x[i] for x in importes), Decimal(0)) for i in range(8))


def certificacion_economica(p):
    if p.moneda.nombre not in ("Euro", "Euros") or p.decimales != 2:
        raise api.ErrorComplemento("La simulación requiere euros y dos decimales monetarios.")
    condiciones = _condiciones_cert(p.ajustes)
    c = _certificacion_elegida(p)
    periodos = sorted((x for x in p.certificaciones if x.numero <= c.periodo.numero),
                      key=lambda x: x.numero)
    importes = []
    for periodo in periodos:
        dato = c if periodo.numero == c.periodo.numero else p.certificacion(periodo.numero)
        if dato.periodo.numero != periodo.numero:
            raise api.ErrorComplemento("No coincide el período consultado.")
        importes.append(_importes_cert(dato.importe_periodo, condiciones))
    anterior = _sumar_cert(importes[:-1])
    actual = importes[-1]
    origen = _sumar_cert(importes)
    if (anterior[0] != _red_cert(_decimal_cert(c.importe_anterior))
            or origen[0] != _red_cert(_decimal_cert(c.importe_origen))):
        raise api.ErrorComplemento("Los importes históricos no concilian con la relación valorada; revise los períodos.")
    gg, bi, coef, iva = condiciones
    nombres = ("Ejecución a precios de proyecto", f"Gastos generales ({gg} %)",
               f"Beneficio industrial ({bi} %)", "Importe antes de adjudicación",
               f"Ajuste por coeficiente ({coef})", "Base antes de IVA",
               f"IVA ({iva} %)", "Total simulado con IVA")
    filas = []
    for i, nombre in enumerate(nombres):
        valores = [nombre, float(anterior[i]), float(actual[i]), float(origen[i])]
        filas.append(api.Fila(valores, "subtotal" if i in (3, 5, 7) else "normal"))
    return api.Documento(f"Simulación económica de certificación n.º {c.periodo.numero}",
                         [*_cabecera_certificacion(p, c),
                          api.Parrafo("SIMULACIÓN. No es una certificación administrativa. "
                                      "Se aplican las mismas condiciones a todos los períodos; "
                                      "el acumulado suma los importes redondeados de cada período.",
                                      negrita=True),
                          api.Tabla([api.Columna("Concepto", 46),
                                     api.Columna("Anterior", 18, "derecha", 2),
                                     api.Columna("Período", 18, "derecha", 2),
                                     api.Columna("A origen", 18, "derecha", 2)], filas),
                          api.Parrafo("No incluye revisión de precios, acopios, anticipos, amortizaciones, "
                                      "retenciones, penalizaciones ni otros ajustes contractuales. "
                                      "Los importes anteriores no acreditan pagos.")], horizontal=True)
