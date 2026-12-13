# SPDX-License-Identifier: GPL-3.0-or-later
"""Cuadros de recursos por naturaleza, sin modificar el presupuesto."""
from math import fsum

from ingepresupuestos import api

CUADROS = (
    ("materiales", "MAT", "Cuadro de materiales"),
    ("mano-obra", "MO", "Cuadro de mano de obra"),
    ("maquinaria", "EQ", "Cuadro de maquinaria y herramientas"),
    ("subcontratas", "SC", "Cuadro de subcontratas y servicios"),
)


def registrar(app):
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
    return api.Documento("Cuadro de precios n.º 2", bloques)


def justificacion_precios(p):
    bloques = [_cabecera(p), api.Parrafo(
        "Referencias: artículos 130 y 131 del Real Decreto 1098/2001 y "
        "artículo 233 de la Ley 9/2017. Los precios se reproducen sin "
        "modificar el presupuesto. La justificación de la procedencia de "
        "precios y del porcentaje de costes indirectos debe completarla "
        "el autor del proyecto.")]
    for _, tipo, titulo in CUADROS:
        bloques.extend([api.Titulo(titulo, 2),
                        *cuadro(p, tipo, titulo).bloques[-1:]])
    bloques += [api.SaltoPagina(), api.Titulo("Precios auxiliares", 2),
                *_bloques_descompuestos(p, _auxiliares_usados(p)),
                api.SaltoPagina(), api.Titulo("Precios descompuestos", 2),
                *_bloques_descompuestos(p, p.hojas())]
    return api.Documento("Anejo de justificación de precios", bloques)
