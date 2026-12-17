# SPDX-License-Identifier: GPL-3.0-or-later
"""Cuadros de recursos por naturaleza, sin modificar el presupuesto."""
import hashlib
import importlib.util
from pathlib import Path
import re
import csv
import io
import unicodedata
from html.parser import HTMLParser
from urllib.request import urlopen, Request
from urllib.error import URLError, HTTPError
from xml.etree import ElementTree as ET
import json
from datetime import date, timedelta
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
    app.accion("configurar-modelo-carreteras", "Informes de España: modelo de Carreteras…", configurar_modelo_carreteras)
    app.accion("configurar-anualidades", "Informes de España: distribución por anualidades…", configurar_anualidades)
    app.accion("configurar-desglose-pbl", "Informes de España: desglose de costes del PBL…", configurar_desglose_pbl)
    app.accion("configurar-expediente", "Informes de España: identificación del expediente…", configurar_expediente)
    app.accion("configurar-vec", "Informes de España: valor estimado del contrato…", configurar_vec)
    app.accion("configurar-presupuesto", "Informes de España: criterios del presupuesto…", configurar_presupuesto)
    app.accion("justificar-indirectos", "Informes de España: justificar costes indirectos…", configurar_indirectos)
    app.accion("seleccionar-certificacion", "Informes de España: seleccionar certificación…", seleccionar_certificacion)
    app.accion("configurar-certificacion", "Informes de España: condiciones de certificación…", configurar_certificacion)
    app.accion("configurar-contrato", "Informes de España: datos del contrato…", configurar_contrato)
    app.accion("proponer-precio-contradictorio", "Informes de España: registrar propuesta de precio contradictorio…", proponer_precio_contradictorio)
    app.accion("resolver-precio-contradictorio", "Informes de España: registrar resolución de precio contradictorio…", resolver_precio_contradictorio)
    app.accion("valorar-unidad-incompleta", "Informes de España: valorar unidad de obra incompleta…", registrar_unidad_incompleta)
    app.accion("registrar-certificacion", "Informes de España: registrar resumen económico…", registrar_certificacion)
    app.accion("seleccionar-archivo-certificacion", "Informes de España: seleccionar certificación archivada…", seleccionar_archivo_certificacion)
    app.accion("registrar-modificacion-contrato", "Informes de España: registrar modificación contractual…", registrar_modificacion_contrato)
    app.accion("registrar-rectificacion-certificacion", "Informes de España: registrar rectificación económica…", registrar_rectificacion_certificacion)
    app.accion("revertir-movimiento-certificacion", "Informes de España: registrar reversión de movimiento…", revertir_movimiento_certificacion)
    app.accion("registrar-revision-precios", "Informes de España: calcular y registrar revisión de precios…", registrar_revision_precios)
    app.accion("revision-oficial-boe", "Informes de España: revisión de precios con datos BOE…", revision_oficial_boe)
    app.accion("revision-unidades-nuevas", "Informes de España: revisión diferenciada de unidades nuevas…", revision_unidades_nuevas)
    app.accion("simular-revision-excepcional", "Informes de España: simulación de revisión excepcional RDL 3/2022…", simular_revision_excepcional)
    app.accion("actualizar-calendario-boe", "Informes de España: actualizar calendario histórico BOE…", actualizar_calendario_boe)
    app.accion("registrar-abono-cuenta", "Informes de España: registrar abono a cuenta por operación preparatoria…", registrar_abono_cuenta)
    app.accion("amortizar-abono-cuenta", "Informes de España: registrar reintegro de abono a cuenta…", amortizar_abono_cuenta)
    app.accion("plan-devolucion-abono", "Informes de España: plan de devolución de abono…", plan_devolucion_abono)
    app.accion("liberar-garantia-abono", "Informes de España: registrar cancelación de garantía de abono…", liberar_garantia_abono)
    app.accion("revertir-abono-cuenta", "Informes de España: revertir abono o reintegro…", revertir_abono_cuenta)
    app.accion("registrar-deduccion", "Informes de España: registrar retención o deducción…", registrar_deduccion)
    app.accion("devolver-retencion", "Informes de España: devolver retención…", devolver_retencion)
    app.accion("revertir-deduccion", "Informes de España: revertir deducción…", revertir_deduccion)
    app.accion("calcular-penalidad-demora", "Informes de España: calcular penalidad por demora…", calcular_penalidad_demora)
    app.accion("calcular-reajuste-garantia", "Informes de España: calcular reajuste de garantía…", calcular_reajuste_garantia)
    app.accion("aprobar-certificacion", "Informes de España: registrar aprobación de certificación…", aprobar_certificacion)
    app.accion("registrar-factura-certificacion", "Informes de España: registrar factura de certificación…", registrar_factura_certificacion)
    app.accion("registrar-pago-certificacion", "Informes de España: registrar pago de certificación…", registrar_pago_certificacion)
    app.accion("revertir-tramite-certificacion", "Informes de España: revertir trámite documental…", revertir_tramite_certificacion)
    app.accion("regularizar-factura-certificacion", "Informes de España: registrar factura rectificativa…", regularizar_factura_certificacion)
    app.accion("registrar-reembolso-certificacion", "Informes de España: registrar devolución de cobro…", registrar_reembolso_certificacion)
    app.accion("calcular-intereses-demora", "Informes de España: calcular intereses de demora y costes de cobro…", calcular_intereses_demora)
    app.accion("preparar-certificacion-final", "Informes de España: preparar medición general y certificación final…", preparar_certificacion_final)
    app.accion("calcular-revision-final", "Informes de España: calcular revisión del adicional final…", calcular_revision_final)
    app.accion("aprobar-certificacion-final", "Informes de España: registrar aprobación final…", aprobar_certificacion_final)
    app.accion("facturar-certificacion-final", "Informes de España: registrar factura final…", facturar_certificacion_final)
    app.accion("cobrar-certificacion-final", "Informes de España: registrar cobro final…", cobrar_certificacion_final)
    app.accion("revertir-tramite-final", "Informes de España: revertir trámite final…", revertir_tramite_final)
    app.accion("configurar-garantia-obra", "Informes de España: registrar plazo de garantía de obra…", configurar_garantia_obra)
    app.accion("registrar-actuacion-garantia", "Informes de España: registrar actuación durante garantía…", registrar_actuacion_garantia)
    app.accion("preparar-liquidacion-obra", "Informes de España: preparar propuesta de liquidación…", preparar_liquidacion_obra)
    app.accion("aprobar-liquidacion-obra", "Informes de España: registrar aprobación de liquidación…", aprobar_liquidacion_obra)
    app.accion("registrar-cobro-liquidacion", "Informes de España: registrar cobro o reintegro de liquidación…", registrar_cobro_liquidacion)
    app.accion("registrar-cancelacion-garantia", "Informes de España: registrar devolución o cancelación de garantía definitiva…", registrar_cancelacion_garantia)
    app.accion("cerrar-contrato-obra", "Informes de España: registrar cierre contractual…", cerrar_contrato_obra)
    for clave, tipo, titulo in CUADROS:
        def reporte(p, tipo=tipo, titulo=titulo):
            return cuadro(p, tipo, titulo)
        app.reporte(clave, titulo, _con_expediente(reporte, recurso=True), formatos=("pdf", "xlsx"))
    for clave, titulo, fn in (
        ("precios-auxiliares", "Cuadro de precios auxiliares", precios_auxiliares),
        ("precios-descompuestos", "Cuadro de precios descompuestos", precios_descompuestos),
        ("precios-1", "Cuadro de precios n.º 1", cuadro_precios_1),
        ("precios-2", "Cuadro de precios n.º 2", cuadro_precios_2),
        ("precios-contradictorios", "Cuadro de precios contradictorios", precios_contradictorios),
        ("unidades-incompletas", "Valoración de unidades de obra incompletas", unidades_incompletas),
        ("justificacion-indirectos", "Anejo de justificación de costes indirectos", justificacion_indirectos),
        ("justificacion-precios", "Anejo de descomposición de precios", justificacion_precios),
        ("estado-mediciones", "Estado de mediciones", estado_mediciones),
        ("mediciones-presupuesto", "Mediciones y presupuesto", mediciones_presupuesto),
        ("presupuesto-capitulos", "Presupuesto por capítulos", presupuesto_capitulos),
        ("resumen-presupuesto", "Resumen del presupuesto", resumen_presupuesto),
        ("anualidades", "Distribución del presupuesto por anualidades", informe_anualidades),
        ("desglose-pbl", "Desglose de costes del presupuesto base de licitación", informe_desglose_pbl),
        ("valor-estimado", "Valor estimado del contrato", informe_vec),
        ("portada-expediente", "Portada e identificación del expediente", portada_expediente),
        ("resumen-licitacion", "Resumen económico de licitación", resumen_licitacion),
        ("certificacion-parcial", "Relación valorada del período", certificacion_parcial),
        ("certificacion-origen", "Relación valorada a origen", certificacion_origen),
        ("certificacion-mediciones", "Control de mediciones certificadas", control_mediciones),
        ("certificacion-economica", "Simulación económica de certificación", certificacion_economica),
        ("certificacion-capitulos", "Resumen de certificación por capítulos", certificacion_capitulos),
        ("hoja-economica-certificacion", "Hoja económica de certificación registrada", hoja_economica_certificacion),
        ("registro-certificaciones", "Registro histórico de certificaciones", registro_certificaciones),
        ("certificacion-archivada", "Certificación archivada: detalle y resumen", certificacion_archivada),
        ("seguimiento-contrato", "Seguimiento económico del contrato y rectificaciones", seguimiento_contrato),
        ("revision-precios", "Revisión de precios: cálculo y registro", revision_precios),
        ("catalogo-formulas-revision", "Catálogo español de fórmulas-tipo de revisión", catalogo_formulas_revision),
        ("revision-excepcional", "Revisión excepcional de precios: simulación RDL 3/2022", informe_revision_excepcional),
        ("abonos-cuenta", "Abonos a cuenta, acopios y reintegros", informe_abonos_cuenta),
        ("retenciones-deducciones", "Retenciones, penalidades y deducciones", informe_deducciones),
        ("penalidades-garantias", "Cálculo auxiliar de penalidades y reajuste de garantías", informe_penalidades_garantias),
        ("aprobaciones-pagos", "Aprobaciones, facturas, vencimientos y pagos", informe_aprobaciones_pagos),
        ("intereses-demora", "Intereses de demora y costes de cobro", informe_intereses_demora),
        ("certificacion-final", "Medición general y propuesta de certificación final", informe_certificacion_final),
        ("tramites-finales", "Certificación final: aprobación, factura y cobros", informe_tramites_finales),
        ("garantia-obra", "Período de garantía y estado de las obras", informe_garantia_obra),
        ("liquidacion-obra", "Liquidación del contrato de obras", informe_liquidacion_obra),
        ("cierre-contrato-obra", "Conciliación y cierre contractual", informe_cierre_contrato),
    ):
        app.reporte(clave, titulo, _con_expediente(fn), formatos=("pdf", "xlsx"))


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
    if r.tipo == "SC" and unidad in ("%prev", "%prev3", "%prev3:f", "%prev3:u"):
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
    if _configuracion(p, "modelo_carreteras").get("activo"):
        return _cuadro_carreteras(p, 1)
    filas = [[x.item, x.unidad, x.descripcion, x.precio_unitario,
              _precio_letras(p, x.precio_unitario)] for x in p.hojas()]
    return api.Documento("Cuadro de precios n.º 1", [_cabecera(p),
        api.Tabla([api.Columna("Código", 10), api.Columna("Ud.", 7),
                   api.Columna("Descripción", 37),
                   api.Columna("Precio unitario", 15, "derecha", p.decimales),
                   api.Columna("Precio en letra", 31)], filas)])


def cuadro_precios_2(p):
    if _configuracion(p, "modelo_carreteras").get("activo"):
        return _cuadro_carreteras(p, 2)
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



# Estimación documentada del coeficiente K, independiente del cálculo del núcleo.
_CI_JUST = "ci_justificacion"
_CI_TRATAMIENTOS = ("Indirecto de obra", "Partida o partida alzada",
                    "Gasto general de empresa", "Otro excluido")


def _ci_decimal(v, maximo, decimales, positivo=False):
    x = _decimal_cert(v)
    q = Decimal(1).scaleb(-decimales)
    if x < 0 or x > maximo or (positivo and not x) or x != x.quantize(q):
        raise api.ErrorComplemento("Valor fuera de rango o con precisión no válida.")
    return x.quantize(q)


def _ci_normalizar(d):
    if not isinstance(d, dict):
        raise api.ErrorComplemento("Justificación de costes indirectos no válida.")
    cd = _ci_decimal(d.get("directos"), _LIMITE_MOVIMIENTO, 2, positivo=True)
    k = _ci_decimal(d.get("adoptado"), Decimal(1000), 4)
    lineas = d.get("lineas")
    if not isinstance(lineas, list) or not 1 <= len(lineas) <= 100:
        raise api.ErrorComplemento("Introduzca de 1 a 100 conceptos documentados.")
    filas, vistos = [], set()
    incluido = Decimal(0)
    for l in lineas:
        if not isinstance(l, dict) or l.get("tratamiento") not in _CI_TRATAMIENTOS:
            raise api.ErrorComplemento("Clasificación del coste no válida.")
        concepto = _texto_mov(l.get("concepto"), "Concepto", 200)
        ref = _texto_mov(l.get("referencia"), "Fuente del coste", 160)
        clave = (concepto.casefold(), ref.casefold())
        if clave in vistos:
            raise api.ErrorComplemento("Concepto y referencia documental duplicados.")
        vistos.add(clave)
        cantidad = _ci_decimal(l.get("cantidad"), Decimal("1000000000"), 6, positivo=True)
        precio = _ci_decimal(l.get("precio"), Decimal("1000000000"), 6, positivo=True)
        importe = _red_cert(cantidad * precio)
        if not 0 < importe <= _LIMITE_MOVIMIENTO:
            raise api.ErrorComplemento("Importe de concepto fuera de rango.")
        if l["tratamiento"] == _CI_TRATAMIENTOS[0]:
            incluido += importe
        filas.append(dict(concepto=concepto, tratamiento=l["tratamiento"],
                          unidad=_texto_mov(l.get("unidad"), "Unidad de coste", 24),
                          cantidad=str(cantidad), precio=str(precio), importe=str(importe),
                          referencia=ref))
    if incluido > _LIMITE_MOVIMIENTO:
        raise api.ErrorComplemento("Costes indirectos fuera de rango.")
    calculado = (incluido / cd * 100).quantize(Decimal("0.0001"), rounding=ROUND_HALF_UP)
    importe_adoptado = _red_cert(cd * k / 100)
    if importe_adoptado > _LIMITE_MOVIMIENTO:
        raise api.ErrorComplemento("Importe adoptado fuera de rango.")
    motivo = _texto_mov(d.get("motivo"), "Justificación del coeficiente", 1000)
    return dict(version=1, fecha=_fecha_cert(d.get("fecha")).isoformat(),
                directos=str(cd), fuente=_texto_mov(d.get("fuente"), "Fuente de costes directos", 300),
                plazo=_texto_mov(d.get("plazo"), "Plazo y condiciones de ejecución", 300),
                adoptado=str(k), motivo=motivo, lineas=filas,
                indirectos=str(incluido), calculado=str(calculado),
                importe_adoptado=str(importe_adoptado),
                diferencia=str(importe_adoptado-incluido))


def _ci_leer(p):
    crudo = p.ajustes.get(_CI_JUST)
    if crudo is None:
        return None
    try:
        d = json.loads(crudo)
    except (TypeError, ValueError, RecursionError):
        raise api.ErrorComplemento("Anejo de costes indirectos ilegible.") from None
    normal = _ci_normalizar(d)
    if normal != d:
        raise api.ErrorComplemento("Anejo de costes indirectos inconsistente.")
    return normal


def configurar_indirectos(ctx):
    p = ctx.presupuesto
    if p.moneda.nombre not in ("Euro", "Euros") or p.decimales != 2:
        raise api.ErrorComplemento("Este anejo requiere euros y precisión monetaria a céntimos.")
    anterior = _ci_leer(p) or {}
    lineas = [{**l, "cantidad":float(_decimal_cert(l["cantidad"])),
               "precio":float(_decimal_cert(l["precio"]))} for l in anterior.get("lineas", [])]
    d = ctx.pedir_datos("Justificación de costes indirectos", [
        api.Dato("fecha", "Fecha de referencia (AAAA-MM-DD)", "texto", anterior.get("fecha", "")),
        api.Dato("directos", "Costes directos sin indirectos (€)", "numero",
                 float(anterior.get("directos", 0)), maximo=1e12, decimales=2),
        api.Dato("fuente", "Fuente y alcance de los costes directos", "texto", anterior.get("fuente", "")),
        api.Dato("plazo", "Plazo y condiciones de ejecución", "texto", anterior.get("plazo", "")),
        api.Dato("lineas", "Estimación de gastos (sin IVA)", "tabla", lineas, columnas=(
            api.Dato("concepto", "Concepto", "texto", ""),
            api.Dato("tratamiento", "Tratamiento", "opcion", _CI_TRATAMIENTOS[0], opciones=_CI_TRATAMIENTOS),
            api.Dato("unidad", "Ud. (mes, ud, etc.)", "texto", ""),
            api.Dato("cantidad", "Cantidad total", "numero", 1, maximo=1e9, decimales=6),
            api.Dato("precio", "Coste unitario (€)", "numero", 0, maximo=1e9, decimales=6),
            api.Dato("referencia", "Fuente documental", "texto", ""))),
        api.Dato("confirmado", "Confirmo la base directa, el plazo, las fuentes y la ausencia de duplicidades", "si_no", False)],
        texto="Art. 130 RGLCAP: no incluir costes ya valorados en partidas ni gastos generales de empresa. No se presupone ningún porcentaje fijo.")
    if d is None:
        return
    if d.get("confirmado") is not True:
        raise api.ErrorComplemento("Confirme la base y la clasificación de costes.")
    preliminar = _ci_normalizar({**d, "adoptado":0, "motivo":"Cálculo preliminar"})
    r = ctx.pedir_datos("Coeficiente de costes indirectos", [
        api.Dato("adoptado", "Coeficiente adoptado (%)", "numero",
                 float(anterior.get("adoptado", preliminar["calculado"])), maximo=1000, decimales=4),
        api.Dato("motivo", "Justificación del coeficiente adoptado", "parrafo", anterior.get("motivo", ""))],
        texto=f"Costes indirectos estimados: {preliminar['indirectos']} €. K calculado: {preliminar['calculado']} %. Justifique el coeficiente adoptado.")
    if r is None:
        return
    normal = _ci_normalizar({**d, **r})
    if not ctx.preguntar(f"Guardar anejo editable: K adoptado {normal['adoptado']} %. No modifica precios ni mediciones. ¿Continuar?"):
        return
    a = dict(p.ajustes)
    q = ctx.presupuesto
    if dict(q.ajustes) != a or q.moneda != p.moneda or q.decimales != p.decimales or q.estado != p.estado:
        raise api.ErrorComplemento("Los datos han cambiado. Vuelva a abrir la acción.")
    _guardar_cert_ajustes(ctx, p, a, {**a, _CI_JUST:_json_cert(normal)})
    ctx.avisar("Anejo de costes indirectos guardado.")


def _ci_contraste(p, adoptado):
    """Diagnóstico de los análisis actuales: no supone que todo CI sea identificable."""
    k = _decimal_cert(adoptado)
    filas = []
    for x in p.hojas():
        pu = _decimal_cert(x.precio_unitario)
        acu = x.acu_abierto
        if (not acu or any(_naturaleza(r) == "SIN_DESGLOSE" for r in acu)
                or _red_cert(sum((_decimal_cert(r.parcial) for r in acu), Decimal(0))) != _red_cert(pu)):
            filas.append([x.sub_presupuesto or "Principal", x.item, x.descripcion,
                          float(pu), None, None, None, None, "Sin desglose conciliado"])
            continue
        ci = _red_cert(sum((_decimal_cert(r.parcial) for r in acu if _naturaleza(r) == "CI"), Decimal(0)))
        base = _red_cert(pu-ci)
        if base <= 0 or ci < 0:
            filas.append([x.sub_presupuesto or "Principal", x.item, x.descripcion,
                          float(pu), float(ci), float(base), None, None, "Base no comprobable"])
            continue
        efectivo = ci/base*100
        estimado = _red_cert(base*k/100)
        filas.append([x.sub_presupuesto or "Principal", x.item, x.descripcion,
                      float(pu), float(ci), float(base), float(efectivo),
                      float(ci-estimado), "Coincide" if ci==estimado else "Revisar"])
    return filas


def justificacion_indirectos(p):
    d = _ci_leer(p)
    bloques = [_cabecera(p), api.Parrafo("Artículos 130 y 131 del RGLCAP. Estimación documentada de costes indirectos de obra, "
                "separada de los gastos generales de empresa. No modifica el presupuesto.", negrita=True)]
    if not d:
        return api.Documento("Anejo de justificación de costes indirectos",
                             [*bloques, api.Parrafo("Configure el anejo mediante la acción Justificar costes indirectos.")])
    bloques.append(api.Campos([("Fecha",d["fecha"]), ("Plazo y condiciones",d["plazo"]), ("Fuente de costes directos",d["fuente"])]))
    filas = [[l["concepto"],l["tratamiento"],l["unidad"],float(_decimal_cert(l["cantidad"])),
              float(_decimal_cert(l["precio"])),float(_decimal_cert(l["importe"])),l["referencia"]] for l in d["lineas"]]
    bloques.extend([api.Titulo("Estimación y clasificación de costes",2),
        api.Tabla([api.Columna("Concepto",21),api.Columna("Tratamiento",18),api.Columna("Ud.",7),
                   api.Columna("Cantidad",11,"derecha",6),api.Columna("Coste unitario (€)",13,"derecha",6),
                   api.Columna("Importe (€)",12,"derecha",2),api.Columna("Fuente",18)],filas),
        api.Parrafo("Solo los conceptos clasificados como indirectos de obra se incorporan al numerador. "
                    "Los demás se muestran para justificar su exclusión."),
        api.Titulo("Cálculo del coeficiente",2),
        api.Tabla([api.Columna("Concepto",76),api.Columna("Importe (€)",24,"derecha",2)],[
            ["Costes directos documentados",float(_decimal_cert(d["directos"]))],
            ["Costes indirectos estimados",float(_decimal_cert(d["indirectos"]))],
            ["Indirectos con coeficiente adoptado",float(_decimal_cert(d["importe_adoptado"]))],
            ["Diferencia adoptado menos estimado",float(_decimal_cert(d["diferencia"]))]]),
        api.Parrafo("K = 100 × costes indirectos / costes directos."),
        api.Tabla([api.Columna("Coeficiente",76),api.Columna("%",24,"derecha",4)],[
            ["K calculado",float(_decimal_cert(d["calculado"]))],
            api.Fila(["K adoptado",float(_decimal_cert(d["adoptado"]))],"subtotal")]),
        api.Parrafo("Justificación: "+d["motivo"]),
        api.Titulo("Contraste orientativo con el presupuesto actual",2)])
    identificados = _red_cert(sum((_decimal_cert(r.parcial) for r in p.insumos if _naturaleza(r)=="CI"), Decimal(0)))
    bloques.extend([api.Tabla([api.Columna("Concepto",76),api.Columna("Importe (€)",24,"derecha",2)],[
        ["Suma de partidas del núcleo",p.costo_directo],
        ["CI identificados en recursos del presupuesto",float(identificados)],
        ["Directos documentados + indirectos adoptados",float(_decimal_cert(d["directos"])+_decimal_cert(d["importe_adoptado"]))],
        ["Diferencia suma de partidas menos estimación adoptada",float(_red_cert(_decimal_cert(p.costo_directo)-_decimal_cert(d["directos"])-_decimal_cert(d["importe_adoptado"])))]]),
        api.Parrafo("Los CI identificados son únicamente los reconocibles por el tipo o descripción del recurso. "
                    "La diferencia no acredita por sí sola un error. El presupuesto puede contener importes globales o bases distintas."),
        api.Tabla([api.Columna("Subpresupuesto",9),api.Columna("Código",8),api.Columna("Descripción",23),
                   api.Columna("PU (€)",10,"derecha",2),api.Columna("CI identificado (€)",10,"derecha",2),
                   api.Columna("PU menos CI (€)",11,"derecha",2),api.Columna("K efectivo %",9,"derecha",4),
                   api.Columna("Dif. CI (€)",10,"derecha",2),api.Columna("Control",10)],_ci_contraste(p,d["adoptado"])),
        api.Parrafo("Contraste por unidad: diferencia entre CI identificado y CI estimado sobre el precio sin CI identificado. "
                    "No implica que esa base sea el coste directo contractual. Revise las partidas sin desglose y las discrepancias. "
                    "En obra pública, justifique el porcentaje común conforme al art. 130; no se certifica cumplimiento normativo.")])
    return api.Documento("Anejo de justificación de costes indirectos", bloques, horizontal=True)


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
        a = dict(ctx.ajustes)
        _guardar_cert_ajustes(ctx, p, a, {**a, "certificacion_numero": numero})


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


def _resumen_capitulos_cert(p, c):
    """Agrupación exclusiva de las líneas valoradas; no suma padres e hijos."""
    titulos = {}
    for x in p.partidas:
        if x.es_titulo:
            titulos.setdefault(x.sub_presupuesto, []).append(x)
    campos = ("importe_base", "importe_anterior", "importe_periodo",
              "importe_origen", "importe_saldo")
    quantum = Decimal(1).scaleb(-p.decimales)
    def red(v):
        return _decimal_cert(v).quantize(quantum, rounding=ROUND_HALF_UP)
    grupos = {}
    vistos = set()
    for x in c.lineas:
        if x.partida_id in vistos:
            raise api.ErrorComplemento("Partida duplicada en la relación valorada.")
        vistos.add(x.partida_id)
        candidatos = [t for t in titulos.get(x.sub_presupuesto, ())
                      if x.codigo.startswith(t.item + ".")]
        if candidatos:
            nivel = min(len(t.item.split(".")) for t in candidatos)
            raices = [t for t in candidatos if len(t.item.split(".")) == nivel]
            if len(raices) != 1:
                raise api.ErrorComplemento("Capítulo ambiguo en el subpresupuesto: " + x.sub_presupuesto)
            raiz = raices[0]
            clave = (x.sub_presupuesto, raiz.id, True)
            codigo, nombre = raiz.item, raiz.descripcion
        else:
            clave = (x.sub_presupuesto, x.partida_id, False)
            codigo, nombre = x.codigo, x.descripcion
        if clave not in grupos:
            grupos[clave] = [x.sub_presupuesto or "Principal", codigo, nombre,
                             *[Decimal(0) for _ in campos]]
        fila = grupos[clave]
        for j, campo in enumerate(campos, 3):
            fila[j] += _decimal_cert(getattr(x, campo))
    esperado = [red(getattr(c, k)) for k in campos]
    filas = [f[:3] + [red(v) for v in f[3:]] for f in grupos.values()]
    suma = [sum((f[j] for f in filas), Decimal(0)) for j in range(3, 8)]
    if suma != esperado:
        raise api.ErrorComplemento("Los subtotales de capítulos no concilian con la relación valorada.")
    salida = []
    for fila in filas:
        base, ant, periodo, origen, saldo = fila[3:]
        avance = float(origen / base * 100) if base > 0 else None
        salida.append(fila[:3] + [float(v) for v in fila[3:]] + [avance])
    avance = float(esperado[3] / esperado[0] * 100) if esperado[0] > 0 else None
    salida.append(api.Fila(["", "", "TOTAL", *[float(v) for v in esperado], avance], "subtotal"))
    columnas = [api.Columna("Subpresupuesto", 12), api.Columna("Código", 9),
                api.Columna("Capítulo / partida suelta", 23)]
    columnas += [api.Columna(k, 10, "derecha", p.decimales) for k in
                 ("Presupuesto", "Anterior", "Período", "A origen", "Pendiente")]
    columnas.append(api.Columna("Avance %", 6, "derecha", 2))
    return api.Tabla(columnas, salida)


def certificacion_capitulos(p):
    c = _certificacion_elegida(p)
    return api.Documento(f"Resumen de certificación por capítulos n.º {c.periodo.numero}",
                         [*_cabecera_certificacion(p, c),
                          api.Parrafo("Agrupación por capítulos raíz de la estructura vigente. "
                                      "Las partidas sin capítulo se muestran por separado. "
                                      "Los subtotales son excluyentes; no se vuelven a sumar subcapítulos. "
                                      "El avance económico se calcula sobre el importe de referencia positivo; "
                                      "no se limita al 100 %. No equivale al avance físico."),
                          _resumen_capitulos_cert(p, c)], horizontal=True)


def hoja_economica_certificacion(p):
    """Presentación de importes registrados, sin volver a calcular períodos pasados."""
    registros = _registros_cert(p.ajustes)
    if not registros:
        raise api.ErrorComplemento("No existen certificaciones con resumen económico registrado.")
    n = p.ajustes.get("cert_archivo_numero", registros[-1][0]["numero"])
    if type(n) is not int or not 1 <= n <= len(registros):
        raise api.ErrorComplemento("Seleccione una certificación registrada válida.")
    r, contrato, actual = registros[n-1]
    anterior = _sumar_cert([m for _, _, m in registros[:n-1]])
    origen = _sumar_cert([m for _, _, m in registros[:n]])
    nombres = ("Ejecución a precios de proyecto", "Gastos generales",
               "Beneficio industrial", "Importe antes de adjudicación",
               "Ajuste por coeficiente", "Base antes de IVA", "IVA", "Total con IVA")
    filas = [api.Fila([nombre, float(anterior[i]), float(actual[i]), float(origen[i])],
                       "subtotal" if i in (3, 5, 7) else "normal")
             for i, nombre in enumerate(nombres)]
    condiciones = []
    for reg, _, montos in registros[:n]:
        gg, bi, coef, iva = _condiciones_cert(reg["condiciones"])
        condiciones.append([reg["numero"], float(gg), float(bi), float(coef), float(iva),
                            float(montos[0]), float(montos[7])])
    bloques = [
        api.Campos([("Certificación n.º", str(n)), ("Desde", r["desde"]),
                    ("Hasta", r["hasta"]), *[(t, contrato[k]) for k, t in _CONTRATO_TEXTOS]]),
        api.Parrafo("RESUMEN ECONÓMICO REGISTRADO. No acredita emisión, aprobación, firma ni pago.",
                    negrita=True),
        api.Titulo("Resumen de importes originales (€)", 2),
        api.Tabla([api.Columna("Concepto", 46), *[api.Columna(k, 18, "derecha", 2)
                    for k in ("Anterior", "Período", "A origen")]], filas),
        api.Titulo("Condiciones registradas por período", 2),
        api.Tabla([api.Columna("N.º", 8, "derecha", 0),
                   api.Columna("GG %", 12, "derecha", 2),
                   api.Columna("BI %", 12, "derecha", 2),
                   api.Columna("Coeficiente", 16, "derecha", 8),
                   api.Columna("IVA %", 12, "derecha", 2),
                   api.Columna("Ejecución (€)", 20, "derecha", 2),
                   api.Columna("Total (€)", 20, "derecha", 2)], condiciones),
        api.Parrafo("El acumulado suma los importes originales registrados, redondeados por período. "
                    "No incorpora rectificaciones, modificaciones, revisiones, abonos, retenciones, "
                    "deducciones ni cobros posteriores. Consulte los informes específicos para estos movimientos. "
                    "No es el líquido a pagar ni una liquidación contractual.")]
    return api.Documento(f"Hoja económica de certificación registrada n.º {n}", bloques, horizontal=True)


# Informes de ejecución adicionales. El complemento solo usa la API pública.
def _tabla_control_mediciones(p, c):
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
    return api.Tabla(columnas, filas)


def control_mediciones(p):
    c = _certificacion_elegida(p)
    return api.Documento(f"Control de mediciones certificadas n.º {c.periodo.numero}",
                         [*_cabecera_certificacion(p, c),
                          api.Parrafo("No se suman cantidades de unidades de medida distintas. "
                                      "El saldo negativo indica exceso respecto a la medición vigente."),
                          _tabla_control_mediciones(p, c)], horizontal=True)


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
        _guardar_cert_ajustes(ctx, p, a, {**a, **r})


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


# Registro auxiliar: persiste resúmenes económicos independientes del
# presupuesto vigente. No es un libro contable ni una firma electrónica.
_CONTRATO_TEXTOS = (("cert_expediente", "Expediente / referencia"),
                    ("cert_contrato", "Identificación del contrato"),
                    ("cert_promotor", "Promotor / órgano de contratación"),
                    ("cert_adjudicatario", "Contratista / adjudicatario"))
_CONTRATO_IMPORTE = "cert_adjudicacion_sin_iva"
_REGISTRO = "cert_registro_"


def _guardar_cert_ajustes(ctx, p, anteriores, nuevos):
    if p.estado == "ejecutado":
        ctx.guardar_ajustes_obra(nuevos, esperados=anteriores)
    else:
        ctx.guardar_ajustes(nuevos)


def _contrato_cert(a):
    datos = {}
    for clave, titulo in _CONTRATO_TEXTOS:
        v = a.get(clave)
        if not isinstance(v, str) or not v.strip() or len(v.strip()) > 300:
            raise api.ErrorComplemento(titulo + ": indique un texto de hasta 300 caracteres.")
        datos[clave] = v.strip()
    importe = _decimal_cert(a.get(_CONTRATO_IMPORTE))
    if not 0 < importe <= Decimal("1000000000000") or importe != _red_cert(importe):
        raise api.ErrorComplemento("Indique el importe de adjudicación sin IVA, positivo y a céntimos.")
    datos[_CONTRATO_IMPORTE] = str(_red_cert(importe))
    return datos


def configurar_contrato(ctx):
    p = ctx.presupuesto
    a = dict(ctx.ajustes)
    if p.moneda.nombre not in ("Euro", "Euros") or p.decimales != 2:
        raise api.ErrorComplemento("El registro requiere euros y dos decimales monetarios.")
    if any(k.startswith((_REGISTRO, _MOVIMIENTO, _ABONO, _DEDUCCION, _TRAMITE, _PC, _UI)) for k in a):
        raise api.ErrorComplemento("Ya hay certificaciones o movimientos registrados. Conserve el contrato inicial y registre una modificación contractual.")
    campos = [api.Dato(k, t, "texto", a.get(k, "")) for k, t in _CONTRATO_TEXTOS]
    campos.append(api.Dato(_CONTRATO_IMPORTE, "Adjudicación sin IVA (€)", "numero",
                           float(_decimal_cert(a.get(_CONTRATO_IMPORTE, 0))),
                           maximo=1e12, decimales=2))
    r = ctx.pedir_datos("Datos del contrato", campos,
                       texto="Introduzca las condiciones documentadas. No se toma el total del presupuesto como adjudicación.")
    if r is not None:
        _guardar_cert_ajustes(ctx, p, a, {**a, **_contrato_cert(r)})


def _configuracion(obj, clave):
    valor = getattr(obj, "ajustes", {}).get(clave, {})
    if isinstance(valor, str):
        try:
            valor = json.loads(valor)
        except (ValueError, TypeError) as exc:
            raise api.ErrorComplemento("Configuración documental no válida: " + clave) from exc
    if not isinstance(valor, dict):
        raise api.ErrorComplemento("Configuración documental no válida: " + clave)
    return valor


def _json_cert(x):
    return json.dumps(x, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False)


def _fecha_cert(s):
    if not isinstance(s, str):
        raise api.ErrorComplemento("Fecha del período no válida.")
    try:
        f = date.fromisoformat(s)
    except ValueError:
        raise api.ErrorComplemento("Fecha del período no válida.") from None
    if f.isoformat() != s:
        raise api.ErrorComplemento("Fecha del período no válida.")
    return f


def _huella_cert(c):
    # No depende de identificadores SQLite: los proyectos pueden exportarse.
    # Solo se incluyen datos de la ejecución del período, no el saldo vigente.
    filas = sorted(_json_cert([
        x.sub_presupuesto, x.codigo, x.descripcion, x.unidad,
        str(_decimal_cert(x.medicion_periodo).normalize()),
        str(_decimal_cert(x.precio_unitario).normalize()),
        str(_decimal_cert(x.importe_periodo).normalize())
    ]) for x in c.lineas if x.medicion_periodo or x.importe_periodo)
    return hashlib.sha256(_json_cert([c.periodo.numero, c.periodo.desde, c.periodo.hasta,
                                    str(_red_cert(_decimal_cert(c.importe_periodo))),
                                    filas]).encode("utf-8")).hexdigest()


def _registros_cert(a):
    registros = []
    for clave, valor in a.items():
        if not clave.startswith(_REGISTRO):
            continue
        try:
            r = json.loads(valor)
            if not isinstance(r, dict) or r.get("version") != 1 or type(r.get("numero")) is not int:
                raise ValueError()
            if r["numero"] < 1 or clave != _REGISTRO + str(r["numero"]):
                raise ValueError()
            if _fecha_cert(r["desde"]) > _fecha_cert(r["hasta"]):
                raise ValueError()
            if not isinstance(r["huella"], str) or len(r["huella"]) != 64:
                raise ValueError()
            int(r["huella"], 16)
            contrato = _contrato_cert(r["contrato"])
            condiciones = _condiciones_cert(r["condiciones"])
            montos = tuple(_decimal_cert(x) for x in r["importes"])
            if len(montos) != 8 or montos != _importes_cert(montos[0], condiciones):
                raise ValueError()
            registros.append((r, contrato, montos))
        except (ValueError, KeyError, TypeError, AttributeError, InvalidOperation, api.ErrorComplemento):
            raise api.ErrorComplemento("Registro económico ilegible o inconsistente: " + clave) from None
    registros.sort(key=lambda t: t[0]["numero"])
    for i, (r, contrato, _) in enumerate(registros):
        if r["numero"] != i + 1:
            raise api.ErrorComplemento("El registro contiene períodos no correlativos.")
        if i and (contrato != registros[i-1][1] or r["desde"] <= registros[i-1][0]["hasta"]):
            raise api.ErrorComplemento("El registro contiene contratos distintos o fechas solapadas.")
    return registros


def _crear_registro_cert(p):
    if p.estado != "ejecutado" or p.moneda.nombre not in ("Euro", "Euros") or p.decimales != 2:
        raise api.ErrorComplemento("El registro requiere una obra en ejecución, en euros y a céntimos.")
    contrato = _contrato_cert(p.ajustes)
    condiciones = _condiciones_cert(p.ajustes)
    registros = _registros_cert(p.ajustes)
    _movimientos_cert(p.ajustes, contrato, registros)
    c = _certificacion_elegida(p)
    numero = c.periodo.numero
    if numero != len(registros) + 1:
        raise api.ErrorComplemento("Registre una sola vez cada período, empezando por el primero y en orden.")
    if c.periodo.estado != "cerrada":
        raise api.ErrorComplemento("Cierre el período en Control de obra antes de registrar su resumen.")
    if _fecha_cert(c.periodo.desde) > _fecha_cert(c.periodo.hasta):
        raise api.ErrorComplemento("Las fechas del período no son válidas.")
    if registros and (contrato != registros[-1][1] or c.periodo.desde <= registros[-1][0]["hasta"]):
        raise api.ErrorComplemento("Ha cambiado el contrato o las fechas no son correlativas.")
    for anterior, _, _ in registros:
        d = p.certificacion(anterior["numero"])
        if d.periodo.estado != "cerrada" or _huella_cert(d) != anterior["huella"]:
            raise api.ErrorComplemento("Ha cambiado un período registrado. Revise las diferencias antes de continuar.")
    montos = _importes_cert(c.importe_periodo, condiciones)
    anterior = _sumar_cert([m for _, _, m in registros])
    if anterior[0] != _red_cert(_decimal_cert(c.importe_anterior)):
        raise api.ErrorComplemento("La ejecución anterior no concilia con el registro.")
    if anterior[0] + montos[0] != _red_cert(_decimal_cert(c.importe_origen)):
        raise api.ErrorComplemento("La ejecución acumulada no concilia con el registro.")
    return {"version": 1, "numero": numero, "desde": c.periodo.desde, "hasta": c.periodo.hasta,
            "contrato": contrato,
            "condiciones": {**{k: str(v) for (k, _, _, _), v in zip(_CERT_TASAS, condiciones)},
                            _CERT_CONFIRM: True},
            "importes": [str(v) for v in montos], "huella": _huella_cert(c)}


def registrar_certificacion(ctx):
    p = ctx.presupuesto
    anteriores = dict(p.ajustes)
    r = _crear_registro_cert(p)
    if not ctx.preguntar(f"Registrar el resumen económico interno del período {r['numero']} "
                         f"por {r['importes'][-1]} € con IVA. No acredita firma, aprobación ni pago. "
                         "Las rectificaciones económicas posteriores se registran por separado. ¿Continuar?"):
        return
    # Volver a consultar después de la confirmación; rechazar cambios de datos.
    q = ctx.presupuesto
    if dict(q.ajustes) != anteriores or _crear_registro_cert(q) != r:
        raise api.ErrorComplemento("Los datos han cambiado. Vuelva a abrir la acción.")
    previo = tuple(q.certificacion(n) for n in range(1, r["numero"]))
    actual = q.certificacion(r["numero"])
    for d, (hist, _, _) in zip(previo, _registros_cert(anteriores)):
        if _huella_cert(d) != hist["huella"] or d.periodo.estado != "cerrada":
            raise api.ErrorComplemento("Ha cambiado un período registrado.")
    if _huella_cert(actual) != r["huella"] or actual.periodo.estado != "cerrada":
        raise api.ErrorComplemento("Ha cambiado el período seleccionado.")
    ctx.archivar_certificacion(actual, _json_cert(r),
                              ajustes={**anteriores, _REGISTRO + str(r["numero"]): _json_cert(r)},
                              esperados=anteriores, anteriores=previo)
    ctx.avisar("Resumen económico registrado. No constituye certificación administrativa.")


def registro_certificaciones(p):
    registros = _registros_cert(p.ajustes)
    bloques = [_cabecera(p), api.Parrafo(
        "REGISTRO ECONÓMICO INTERNO. No acredita emisión, aprobación, firma, pago ni recepción. "
        "Los períodos registrados desde la versión 0.8.0 tienen instantánea independiente. Los anteriores solo conservan el resumen. Puede restaurarse desde copias del proyecto.", negrita=True)]
    if not registros:
        bloques.append(api.Parrafo("No existen resúmenes económicos registrados."))
        return api.Documento("Registro histórico de certificaciones", bloques)
    contrato = registros[0][1]
    bloques.append(api.Campos([(t, contrato[k]) for k, t in _CONTRATO_TEXTOS]))
    filas = []
    acumulado = Decimal(0)
    avisos = []
    for r, _, montos in registros:
        acumulado += montos[7]
        filas.append([r["numero"], r["desde"], r["hasta"], float(montos[0]), float(montos[5]),
                      float(montos[6]), float(montos[7]), float(acumulado)])
        try:
            actual = p.certificacion(r["numero"])
            coincide = actual.periodo.estado == "cerrada" and _huella_cert(actual) == r["huella"]
        except api.ErrorComplemento:
            coincide = False
        if not coincide:
            avisos.append(f"Período {r['numero']}: los datos actuales no coinciden con la huella registrada.")
    total = _sumar_cert([m for _, _, m in registros])
    filas.append(api.Fila(["", "Total", "", float(total[0]), float(total[5]), float(total[6]),
                          float(total[7]), float(total[7])], "subtotal"))
    columnas = [api.Columna("N.º", 5, "derecha", 0), api.Columna("Desde", 12), api.Columna("Hasta", 12)]
    columnas += [api.Columna(t, 14 if i < 4 else 15, "derecha", 2) for i, t in enumerate(
        ("Ejecución", "Base sin IVA", "IVA", "Total período", "Total a origen"))]
    bloques.append(api.Tabla(columnas, filas))
    adjudicacion = _decimal_cert(contrato[_CONTRATO_IMPORTE])
    bloques.append(api.Tabla([api.Columna("Concepto", 75), api.Columna("Importe (€)", 25, "derecha", 2)],
                             [["Adjudicación sin IVA", float(adjudicacion)],
                              ["Base sin IVA acumulada", float(total[5])],
                              ["Diferencia respecto a adjudicación sin IVA", float(adjudicacion - total[5])]]))
    bloques.extend(api.Parrafo(a, negrita=True) for a in avisos)
    bloques.append(api.Parrafo("Importes originales: consulte «Seguimiento económico del contrato y rectificaciones» "
                              "para incorporar los movimientos registrados. No incorpora modificaciones contractuales, revisión de precios, acopios, "
                              "anticipos, retenciones, deducciones ni pagos. La diferencia no es una liquidación."))
    return api.Documento("Registro histórico de certificaciones", bloques, horizontal=True)


def seleccionar_archivo_certificacion(ctx):
    p = ctx.presupuesto
    numeros = p.certificaciones_archivadas
    if not numeros:
        raise api.ErrorComplemento("No hay certificaciones archivadas.")
    opciones = [str(n) for n in numeros]
    actual = str(p.ajustes.get("cert_archivo_numero", numeros[-1]))
    a = dict(p.ajustes)
    r = ctx.pedir_datos("Seleccionar archivo histórico", [
        api.Dato("numero", "Certificación", "opcion",
                 actual if actual in opciones else opciones[-1], opciones=opciones)])
    if r is not None:
        _guardar_cert_ajustes(ctx, p, a, {**a, "cert_archivo_numero": int(r["numero"])})


def certificacion_archivada(p):
    numeros = p.certificaciones_archivadas
    if not numeros:
        return api.Documento("Certificación archivada: detalle y resumen", [
            api.Parrafo("No existen instantáneas completas. Los registros anteriores a 0.8.0 solo contienen resúmenes.")])
    n = p.ajustes.get("cert_archivo_numero", max(numeros))
    a = p.archivo_certificacion(n)
    c = a.certificacion
    registros = _registros_cert({_REGISTRO + str(n): a.resumen}) if n == 1 else None
    # Validar un resumen aislado sin exigir que sea el primer período.
    if n != 1:
        try:
            r = json.loads(a.resumen)
            if r["numero"] != n:
                raise ValueError()
            contrato = _contrato_cert(r["contrato"])
            condiciones = _condiciones_cert(r["condiciones"])
            montos = tuple(_decimal_cert(x) for x in r["importes"])
            if len(montos) != 8 or montos != _importes_cert(montos[0], condiciones):
                raise ValueError()
        except (ValueError, KeyError, TypeError, AttributeError, api.ErrorComplemento):
            raise api.ErrorComplemento("Resumen histórico no válido.") from None
    else:
        r, contrato, montos = registros[0]
    if (r["desde"] != c.periodo.desde or r["hasta"] != c.periodo.hasta
            or r["huella"] != _huella_cert(c) or montos[0] != _red_cert(_decimal_cert(c.importe_periodo))):
        raise api.ErrorComplemento("El resumen no coincide con la instantánea archivada.")
    gg, bi, coef, iva = _condiciones_cert(r["condiciones"])
    bloques = [
        api.Campos([("Proyecto al archivar", a.proyecto), ("Certificación n.º", str(n)),
                    ("Desde", c.periodo.desde), ("Hasta", c.periodo.hasta),
                    ("Archivo UTC", a.creada_utc), *[(t, contrato[k]) for k, t in _CONTRATO_TEXTOS]]),
        api.Parrafo("INSTANTÁNEA HISTÓRICA INTERNA. No acredita firma, aprobación ni pago.", negrita=True),
        api.Parrafo("SHA-256 del archivo: " + a.huella),
        api.Titulo("Relación valorada del período", 2),
        _tabla_certificacion(a, c, False),
        api.Titulo("Relación valorada a origen", 2),
        _tabla_certificacion(a, c, True),
        api.Titulo("Control de mediciones históricas por partida", 2),
        _tabla_control_mediciones(a, c),
        api.Titulo("Resumen de importes históricos a precios de las partidas", 2),
        _resumen_certificacion(a, c),
        api.Titulo("Resumen económico del período", 2)]
    nombres = ("Ejecución a precios de proyecto", f"Gastos generales ({gg} %)",
               f"Beneficio industrial ({bi} %)", "Antes de adjudicación",
               f"Ajuste por coeficiente ({coef})", "Base antes de IVA", f"IVA ({iva} %)", "Total con IVA")
    bloques.append(api.Tabla([api.Columna("Concepto", 75), api.Columna("Importe (€)", 25, "derecha", 2)],
                             [api.Fila([t, float(v)], "subtotal" if i in (3, 5, 7) else "normal")
                              for i, (t, v) in enumerate(zip(nombres, montos))]))
    bloques.append(api.Parrafo("El saldo de obra se refiere al presupuesto existente al archivar, "
                              "no a una liquidación del contrato. No se incluyen ajustes contractuales adicionales."))
    return api.Documento(f"Certificación archivada n.º {n}: detalle y resumen", bloques, horizontal=True)



# Cuadro auxiliar: las propuestas y resoluciones se conservan por separado.
# No incorpora precios al presupuesto ni sustituye los trámites del contrato.
_PC = "cert_precio_contradictorio_"


def _pc_precio(x):
    v = _decimal_cert(x)
    if not 0 <= v <= Decimal("1000000000") or v != v.quantize(Decimal("0.000001")):
        raise api.ErrorComplemento("Precio unitario no válido (máximo seis decimales).")
    return str(v.quantize(Decimal("0.000001")))


def _pc_propuesta(d, contrato, numero):
    if not isinstance(d, dict) or type(numero) is not int or numero < 1:
        raise api.ErrorComplemento("Propuesta de precio no válida.")
    fecha = _fecha_cert(d.get("fecha"))
    base = _fecha_cert(d.get("fecha_base"))
    if base > fecha:
        raise api.ErrorComplemento("La fecha de referencia del precio es posterior a la propuesta.")
    sub = d.get("sub", "")
    if not isinstance(sub, str) or len(sub.strip()) > 120:
        raise api.ErrorComplemento("Subpresupuesto no válido.")
    regimen = d.get("regimen")
    if regimen not in ("Público", "Privado"):
        raise api.ErrorComplemento("Indique el régimen del contrato.")
    return dict(version=1, numero=numero, contrato=contrato, tipo="propuesta",
                regimen=regimen, sub=sub.strip(),
                codigo=_texto_mov(d.get("codigo"), "Código de unidad de obra", 80),
                descripcion=_texto_mov(d.get("descripcion"), "Descripción de la unidad", 600),
                unidad=_texto_mov(d.get("unidad"), "Unidad de medida", 24),
                fecha=fecha.isoformat(), fecha_base=base.isoformat(),
                referencia=_texto_mov(d.get("referencia"), "Referencia de propuesta", 160),
                fundamento=_texto_mov(d.get("fundamento"), "Justificación y origen de costes", 1000),
                precio=_pc_precio(d.get("precio")))


def _pc_resolucion(d, propuesta, numero):
    estado = d.get("estado")
    if estado not in ("Aprobado", "Rechazado"):
        raise api.ErrorComplemento("Resolución no válida.")
    fecha = _fecha_cert(d.get("fecha"))
    if fecha < _fecha_cert(propuesta["fecha"]):
        raise api.ErrorComplemento("La resolución es anterior a la propuesta.")
    audiencia = d.get("audiencia", "")
    if not isinstance(audiencia, str) or len(audiencia.strip()) > 300:
        raise api.ErrorComplemento("Referencia de audiencia no válida.")
    if propuesta["regimen"] == "Público" and not audiencia.strip():
        raise api.ErrorComplemento("Indique la referencia de audiencia o su justificación documental.")
    return dict(version=1, numero=numero, contrato=propuesta["contrato"],
                tipo="resolucion", propuesta=propuesta["numero"],
                estado=estado, fecha=fecha.isoformat(),
                referencia=_texto_mov(d.get("referencia"), "Referencia de resolución", 160),
                audiencia=audiencia.strip(),
                precio=_pc_precio(d.get("precio")) if estado == "Aprobado" else None)


def _pc_registro(ajustes):
    brutos = []
    for k, valor in ajustes.items():
        if not k.startswith(_PC):
            continue
        try:
            n = int(k[len(_PC):])
            if n < 1 or k != _PC + str(n):
                raise ValueError()
            d = json.loads(valor)
            if not isinstance(d, dict) or type(d.get("numero")) is not int or d["numero"] != n:
                raise ValueError()
            brutos.append((n, d))
        except (ValueError, TypeError, AttributeError):
            raise api.ErrorComplemento("Registro de precios contradictorios ilegible.") from None
    if not brutos:
        return {}, {}
    contrato = _contrato_cert(ajustes)
    propuestas, resoluciones = {}, {}
    for esperado, (n, d) in enumerate(sorted(brutos), 1):
        if n != esperado:
            raise api.ErrorComplemento("Registro de precios contradictorios no correlativo.")
        if d.get("tipo") == "propuesta":
            normal = _pc_propuesta(d, contrato, n)
            clave = (normal["sub"].casefold(), normal["codigo"].casefold())
            if any((p["sub"].casefold(), p["codigo"].casefold()) == clave
                   and resoluciones.get(k, {}).get("estado") != "Rechazado"
                   for k, p in propuestas.items()):
                raise api.ErrorComplemento("Ya existe una propuesta pendiente o aprobada para ese código y subpresupuesto.")
            propuestas[n] = normal
        elif d.get("tipo") == "resolucion":
            k = d.get("propuesta")
            if type(k) is not int or k not in propuestas or k in resoluciones:
                raise api.ErrorComplemento("La resolución no corresponde a una propuesta pendiente.")
            normal = _pc_resolucion(d, propuestas[k], n)
            resoluciones[k] = normal
        else:
            raise api.ErrorComplemento("Tipo de asiento de precio contradictorio no válido.")
        if d != normal:
            raise api.ErrorComplemento("Registro de precio contradictorio alterado o incompatible con el contrato.")
    return propuestas, resoluciones


def _pc_guardar(ctx, p, d):
    a = dict(p.ajustes)
    nuevos = {**a, _PC + str(d["numero"]): _json_cert(d)}
    _pc_registro(nuevos)
    if not ctx.preguntar("Registrar el documento de precio contradictorio sin cambiar el presupuesto ni las certificaciones. ¿Continuar?"):
        return
    q = ctx.presupuesto
    if dict(q.ajustes) != a or q.estado != p.estado or q.moneda != p.moneda or q.decimales != p.decimales:
        raise api.ErrorComplemento("Los datos han cambiado. Vuelva a abrir la acción.")
    ctx.guardar_ajustes_obra(nuevos, esperados=a)
    ctx.avisar("Documento interno registrado.")


def _pc_obra(p):
    if p.estado != "ejecutado" or p.moneda.nombre not in ("Euro", "Euros") or p.decimales != 2:
        raise api.ErrorComplemento("El registro requiere obra en ejecución, euros y dos decimales monetarios.")
    return _contrato_cert(p.ajustes)


def proponer_precio_contradictorio(ctx):
    p = ctx.presupuesto
    contrato = _pc_obra(p)
    propuestas, resoluciones = _pc_registro(p.ajustes)
    r = ctx.pedir_datos("Propuesta de precio contradictorio", [
        api.Dato("regimen", "Régimen del contrato", "opcion", "Público", opciones=("Público", "Privado")),
        api.Dato("sub", "Subpresupuesto (vacío si principal)", "texto", ""),
        api.Dato("codigo", "Código de la unidad nueva o modificada", "texto", ""),
        api.Dato("descripcion", "Descripción", "parrafo", ""),
        api.Dato("unidad", "Unidad de medida", "texto", ""),
        api.Dato("precio", "Precio unitario de ejecución material (€)", "numero", 0, maximo=1e9, decimales=6),
        api.Dato("fecha_base", "Fecha de referencia de los costes (AAAA-MM-DD)", "texto", ""),
        api.Dato("fecha", "Fecha de propuesta (AAAA-MM-DD)", "texto", ""),
        api.Dato("referencia", "Documento de propuesta", "texto", ""),
        api.Dato("fundamento", "Justificación, costes elementales y fuente", "parrafo", ""),
        api.Dato("confirmado", "Confirmo los datos documentados", "si_no", False)],
        texto="Sin GG, BI, coeficiente de adjudicación ni IVA. En contratos públicos, arts. 242.2 LCSP y 158 RGLCAP: documente la base de costes y el procedimiento. No acredita aprobación.")
    if r is None:
        return
    if r.get("confirmado") is not True:
        raise api.ErrorComplemento("Confirme la propuesta documentada.")
    _pc_guardar(ctx, p, _pc_propuesta(r, contrato, len(propuestas) + len(resoluciones) + 1))


def resolver_precio_contradictorio(ctx):
    p = ctx.presupuesto
    _pc_obra(p)
    propuestas, resoluciones = _pc_registro(p.ajustes)
    pendientes = {str(n): d for n, d in propuestas.items() if n not in resoluciones}
    if not pendientes:
        raise api.ErrorComplemento("No existen propuestas pendientes.")
    opciones = tuple(pendientes)
    r = ctx.pedir_datos("Registrar resolución documentada", [
        api.Dato("propuesta", "N.º propuesta (consulte el cuadro)", "opcion", opciones[0], opciones=opciones),
        api.Dato("estado", "Resultado", "opcion", "Aprobado", opciones=("Aprobado", "Rechazado")),
        api.Dato("precio", "Precio unitario aprobado (€; se ignora en rechazo)", "numero", 0, maximo=1e9, decimales=6),
        api.Dato("fecha", "Fecha de resolución (AAAA-MM-DD)", "texto", ""),
        api.Dato("referencia", "Acuerdo / documento de resolución", "texto", ""),
        api.Dato("audiencia", "Audiencia del contratista / justificación documental", "parrafo", ""),
        api.Dato("confirmado", "Confirmo que consta resolución expresa y el precio indicado", "si_no", False)],
        texto="La acción registra una decisión existente; no la adopta ni comprueba automáticamente su legalidad.")
    if r is None:
        return
    if r.get("confirmado") is not True or r.get("propuesta") not in pendientes:
        raise api.ErrorComplemento("Confirme la resolución y la propuesta seleccionada.")
    _pc_guardar(ctx, p, _pc_resolucion(r, pendientes[r["propuesta"]], len(propuestas) + len(resoluciones) + 1))


def precios_contradictorios(p):
    propuestas, resoluciones = _pc_registro(p.ajustes)
    bloques = [_cabecera(p), api.Parrafo("REGISTRO DOCUMENTAL INTERNO. No modifica ni incorpora automáticamente unidades o precios al contrato. "
                "Precios de ejecución material, sin gastos generales, beneficio industrial, coeficiente de adjudicación ni IVA.", negrita=True)]
    if not propuestas:
        return api.Documento("Cuadro de precios contradictorios", [*bloques, api.Parrafo("No existen propuestas registradas.")])
    contrato = _contrato_cert(p.ajustes)
    bloques.append(api.Campos([(t, contrato[k]) for k, t in _CONTRATO_TEXTOS]))
    filas = []
    for n, d in propuestas.items():
        r = resoluciones.get(n, {})
        filas.append([n, d["sub"] or "Principal", d["codigo"], d["descripcion"], d["unidad"],
                      float(_decimal_cert(d["precio"])), r.get("estado", "Pendiente"),
                      float(_decimal_cert(r["precio"])) if r.get("estado") == "Aprobado" else None])
    bloques.append(api.Tabla([
        api.Columna("N.º", 5, "derecha", 0), api.Columna("Subpresupuesto", 12),
        api.Columna("Código", 11), api.Columna("Descripción", 30), api.Columna("Ud.", 6),
        api.Columna("PU propuesto (€)", 13, "derecha", 6), api.Columna("Estado", 10),
        api.Columna("PU aprobado (€)", 13, "derecha", 6)], filas))
    for n, d in propuestas.items():
        r = resoluciones.get(n)
        bloques.extend([api.Titulo(f"Propuesta {n} — {d['codigo']}", 2),
                        api.Campos([("Régimen", d["regimen"]), ("Fecha de referencia de costes", d["fecha_base"]),
                                    ("Fecha de propuesta", d["fecha"]), ("Documento", d["referencia"])]),
                        api.Parrafo(d["fundamento"])])
        if r:
            bloques.append(api.Campos([("Resolución", r["estado"]), ("Fecha", r["fecha"]),
                                       ("Documento", r["referencia"]), ("Audiencia / justificación", r["audiencia"] or "No indicada")]))
    bloques.append(api.Parrafo("Contratación pública: arts. 242.2 y 242.4.ii LCSP y 158 RGLCAP. "
                               "El cuadro no determina si procede una modificación, ni comprueba el límite global del 3 %, "
                               "ni acredita el cumplimiento de los plazos, la audiencia o la aprobación. "
                               "No se incluyen precios unitarios pendientes o rechazados como aprobados."))
    return api.Documento("Cuadro de precios contradictorios", bloques, horizontal=True)



# Valoración auxiliar de unidades incompletas mediante el cuadro de precios 2.
# La instantánea documentada no modifica las mediciones ni certificaciones.
_UI = "cert_unidad_incompleta_"
_UI_TIPOS = tuple(k for k, _ in NATURALEZAS if k != "SIN_DESGLOSE")


def _ui_cantidad(v):
    x = _decimal_cert(v)
    if not 0 < x <= Decimal("1000000000") or x != x.quantize(Decimal("0.000001")):
        raise api.ErrorComplemento("Medición positiva, con un máximo de seis decimales.")
    return x


def _ui_base(p, partida):
    """Importes por naturaleza del cuadro 2; no distribuir diferencias."""
    if p.decimales != 2 or not partida.acu or not partida.acu_abierto:
        raise api.ErrorComplemento("Se requiere descomposición utilizable a céntimos.")
    if any(_naturaleza(r) not in _UI_TIPOS for r in partida.acu_abierto):
        raise api.ErrorComplemento("La partida contiene importes sin desglose utilizable.")
    pu = _importe_mov(partida.precio_unitario)
    grupos = {}
    for tipo in _UI_TIPOS:
        v = _red_cert(sum((_decimal_cert(r.parcial) for r in partida.acu_abierto
                           if _naturaleza(r) == tipo), Decimal(0)))
        if v < 0:
            raise api.ErrorComplemento("Existen componentes negativos; se requiere valoración contractual específica.")
        if v:
            grupos[tipo] = str(v)
    if pu <= 0 or sum((_decimal_cert(v) for v in grupos.values()), Decimal(0)) != pu:
        raise api.ErrorComplemento("El cuadro de precios n.º 2 no concilia con el precio unitario.")
    return dict(sub=partida.sub_presupuesto or "", codigo=partida.item,
                descripcion=partida.descripcion, unidad=partida.unidad,
                precio=str(pu), grupos=grupos)


def _ui_normalizar(d, contrato, numero):
    if not isinstance(d, dict) or type(numero) is not int or numero < 1:
        raise api.ErrorComplemento("Valoración de unidad incompleta no válida.")
    base = d.get("base")
    if not isinstance(base, dict) or not isinstance(base.get("grupos"), dict):
        raise api.ErrorComplemento("Falta desglose de referencia.")
    sub = base.get("sub", "")
    if not isinstance(sub, str) or len(sub.strip()) > 120:
        raise api.ErrorComplemento("Subpresupuesto no válido.")
    pu = _importe_mov(base.get("precio"))
    grupos = {}
    for tipo, v in base["grupos"].items():
        if tipo not in _UI_TIPOS:
            raise api.ErrorComplemento("Componente no identificable en el cuadro de precios n.º 2.")
        x = _importe_mov(v)
        if x <= 0:
            raise api.ErrorComplemento("Componente de referencia no positivo.")
        grupos[tipo] = str(x)
    if pu <= 0 or sum((_decimal_cert(v) for v in grupos.values()), Decimal(0)) != pu:
        raise api.ErrorComplemento("El desglose de referencia no concilia.")
    valores = d.get("valorados")
    if not isinstance(valores, dict) or set(valores) != set(grupos):
        raise api.ErrorComplemento("Valore explícitamente todos los componentes de referencia.")
    elegidos = {}
    for tipo, v in valores.items():
        x = _importe_mov(v)
        if not 0 <= x <= _decimal_cert(grupos[tipo]):
            raise api.ErrorComplemento("La valoración de un componente supera su importe de referencia o es negativa.")
        elegidos[tipo] = str(x)
    parcial = sum((_decimal_cert(v) for v in elegidos.values()), Decimal(0))
    if not 0 < parcial < pu:
        raise api.ErrorComplemento("El precio valorado debe ser positivo e inferior al precio de la unidad completa.")
    cantidad = _ui_cantidad(d.get("cantidad"))
    importe = _red_cert(cantidad * parcial)
    if importe <= 0 or importe > _LIMITE_MOVIMIENTO:
        raise api.ErrorComplemento("Importe valorado fuera de rango.")
    return dict(version=1, numero=numero, contrato=contrato,
                base=dict(sub=sub.strip(),
                          codigo=_texto_mov(base.get("codigo"), "Código de partida", 80),
                          descripcion=_texto_mov(base.get("descripcion"), "Descripción", 600),
                          unidad=_texto_mov(base.get("unidad"), "Unidad de medida", 24),
                          precio=str(pu), grupos=grupos),
                valorados=elegidos, cantidad=str(cantidad.normalize()),
                precio_parcial=str(parcial), importe=str(importe),
                fecha=_fecha_cert(d.get("fecha")).isoformat(),
                referencia=_texto_mov(d.get("referencia"), "Referencia documental", 160),
                pliego=_texto_mov(d.get("pliego"), "Referencia del pliego o criterio contractual", 300),
                zona=_texto_mov(d.get("zona"), "Localización de la medición", 200),
                fundamento=_texto_mov(d.get("fundamento"), "Justificación de los componentes valorados", 1000))


def _ui_registro(ajustes):
    brutos = []
    for k, valor in ajustes.items():
        if not k.startswith(_UI):
            continue
        try:
            n = int(k[len(_UI):])
            d = json.loads(valor)
            if n < 1 or k != _UI + str(n) or not isinstance(d, dict) or type(d.get("numero")) is not int or d["numero"] != n:
                raise ValueError()
            brutos.append((n, d))
        except (ValueError, TypeError, AttributeError):
            raise api.ErrorComplemento("Registro de unidades incompletas ilegible.") from None
    if not brutos:
        return []
    contrato = _contrato_cert(ajustes)
    registros, refs, zonas = [], set(), set()
    for esperado, (n, d) in enumerate(sorted(brutos), 1):
        if n != esperado:
            raise api.ErrorComplemento("Registro de unidades incompletas no correlativo.")
        normal = _ui_normalizar(d, contrato, n)
        if d != normal:
            raise api.ErrorComplemento("Valoración alterada o incompatible con el contrato.")
        base = d["base"]
        ref = d["referencia"].casefold()
        zona = (base["sub"].casefold(), base["codigo"].casefold(), d["zona"].casefold())
        if ref in refs or zona in zonas:
            raise api.ErrorComplemento("Ya existe una valoración para esa referencia o partida y localización.")
        refs.add(ref)
        zonas.add(zona)
        registros.append(normal)
    return registros


def registrar_unidad_incompleta(ctx):
    p = ctx.presupuesto
    contrato = _pc_obra(p)
    registros = _ui_registro(p.ajustes)
    opciones = {f"{i+1} — {x.sub_presupuesto or 'Principal'} / {x.item} — {x.descripcion}": x
                for i, x in enumerate(p.hojas())}
    if not opciones:
        raise api.ErrorComplemento("No existen partidas de obra.")
    r = ctx.pedir_datos("Unidad de obra incompleta", [
        api.Dato("partida", "Partida de referencia", "opcion", next(iter(opciones)), opciones=tuple(opciones))],
        texto="Seleccione la partida cuyo cuadro de precios n.º 2 contractual desea utilizar.")
    if r is None:
        return
    if r.get("partida") not in opciones:
        raise api.ErrorComplemento("Partida de referencia no válida.")
    partida = opciones[r["partida"]]
    base = _ui_base(p, partida)
    campos = [api.Dato("cantidad", "Medición de unidades incompletas", "numero", 0, maximo=1e9, decimales=min(6, p.decimales_metrado))]
    for tipo, nombre in NATURALEZAS:
        if tipo in base["grupos"]:
            limite = float(base["grupos"][tipo])
            campos.append(api.Dato(tipo, f"{nombre}: importe reconocido por unidad (máx. {limite:.2f} €)",
                                   "numero", 0, maximo=limite, decimales=2))
    campos += [api.Dato("fecha", "Fecha del documento (AAAA-MM-DD)", "texto", ""),
               api.Dato("referencia", "Documento justificativo único", "texto", ""),
               api.Dato("pliego", "Pliego / criterio contractual aplicable", "texto", ""),
               api.Dato("zona", "Localización de las unidades incompletas", "texto", ""),
               api.Dato("fundamento", "Justificación de los componentes y mediciones", "parrafo", ""),
               api.Dato("confirmado", "Confirmo el cuadro contractual, el criterio aplicable y que no existe doble valoración", "si_no", False)]
    d = ctx.pedir_datos("Valoración por componentes", campos,
                       texto="Introduzca importes parciales por unidad conforme al cuadro de precios y al pliego. "
                             "No se aplica un porcentaje general ni se añaden indirectos automáticamente.")
    if d is None:
        return
    if d.get("confirmado") is not True:
        raise api.ErrorComplemento("Confirme la base contractual y la ausencia de duplicidad.")
    normal = _ui_normalizar({**d, "base": base,
                             "valorados": {k: d.get(k) for k in base["grupos"]}},
                            contrato, len(registros)+1)
    a = dict(p.ajustes)
    nuevos = {**a, _UI + str(normal["numero"]): _json_cert(normal)}
    _ui_registro(nuevos)
    if not ctx.preguntar(f"Registrar valoración auxiliar de {normal['importe']} € sin modificar certificaciones ni presupuesto. ¿Continuar?"):
        return
    q = ctx.presupuesto
    candidatas = [x for x in q.hojas() if x.id == partida.id]
    if (dict(q.ajustes) != a or q.estado != p.estado or q.moneda != p.moneda or q.decimales != p.decimales
            or q.decimales_metrado != p.decimales_metrado or len(candidatas) != 1
            or _ui_base(q, candidatas[0]) != base):
        raise api.ErrorComplemento("Los datos han cambiado. Vuelva a abrir la acción.")
    ctx.guardar_ajustes_obra(nuevos, esperados=a)
    ctx.avisar("Valoración auxiliar registrada.")


def unidades_incompletas(p):
    registros = _ui_registro(p.ajustes)
    bloques = [_cabecera(p), api.Parrafo("VALORACIÓN AUXILIAR DOCUMENTADA. No acredita aprobación ni abono, "
        "no modifica certificaciones y no constituye una liquidación. Aplicación sujeta al cuadro de precios contractual y al pliego.",
        negrita=True)]
    if not registros:
        return api.Documento("Valoración de unidades de obra incompletas", [*bloques, api.Parrafo("No existen valoraciones registradas.")])
    contrato = _contrato_cert(p.ajustes)
    bloques.append(api.Campos([(t, contrato[k]) for k, t in _CONTRATO_TEXTOS]))
    filas = []
    for d in registros:
        b = d["base"]
        filas.append([d["numero"], b["sub"] or "Principal", b["codigo"], b["descripcion"], b["unidad"],
                      float(_decimal_cert(d["cantidad"])), float(_decimal_cert(b["precio"])),
                      float(_decimal_cert(d["precio_parcial"])), float(_decimal_cert(d["importe"]))])
    bloques.append(api.Tabla([
        api.Columna("N.º", 5, "derecha", 0), api.Columna("Subpresupuesto", 10),
        api.Columna("Código", 9), api.Columna("Descripción", 23), api.Columna("Ud.", 5),
        api.Columna("Medición", 12, "derecha", 6), api.Columna("PU completo (€)", 12, "derecha", 2),
        api.Columna("PU parcial (€)", 12, "derecha", 2), api.Columna("Importe (€)", 12, "derecha", 2)], filas))
    for d in registros:
        b = d["base"]
        bloques.extend([api.Titulo(f"Valoración {d['numero']} — {b['codigo']}", 2),
                        api.Campos([("Localización", d["zona"]), ("Fecha", d["fecha"]),
                                    ("Documento", d["referencia"]), ("Pliego / criterio", d["pliego"])]),
                        api.Parrafo(d["fundamento"])])
        detalle = [[nombre, float(_decimal_cert(b["grupos"][k])), float(_decimal_cert(d["valorados"][k]))]
                   for k, nombre in NATURALEZAS if k in b["grupos"]]
        detalle.append(api.Fila(["Total por unidad", float(_decimal_cert(b["precio"])),
                                float(_decimal_cert(d["precio_parcial"]))], "subtotal"))
        bloques.append(api.Tabla([api.Columna("Componente", 56), api.Columna("Referencia (€)", 22, "derecha", 2),
                                  api.Columna("Valorado (€)", 22, "derecha", 2)], detalle))
    bloques.append(api.Parrafo("Los importes son a precios de ejecución material, sin añadir GG, BI, coeficiente ni IVA. "
        "No se suman automáticamente al importe certificado: compruebe mediciones, acopios y abonos anteriores. "
        "Los importes se conservan según el desglose documentado al registrar, no según el presupuesto vigente."))
    return api.Documento("Valoración de unidades de obra incompletas", bloques, horizontal=True)


# Libro auxiliar de movimientos económicos. No modifica las mediciones,
# las condiciones iniciales ni las instantáneas de las certificaciones.
_MOVIMIENTO = "cert_movimiento_"
_LIMITE_MOVIMIENTO = Decimal("1000000000000")


def _texto_mov(v, nombre, maximo):
    if not isinstance(v, str) or not v.strip() or len(v.strip()) > maximo:
        raise api.ErrorComplemento(nombre + ": indique un texto de hasta " + str(maximo) + " caracteres.")
    return v.strip()


def _importe_mov(v):
    x = _decimal_cert(v)
    if abs(x) > _LIMITE_MOVIMIENTO or x != _red_cert(x):
        raise api.ErrorComplemento("El importe debe estar expresado a céntimos y dentro del rango admitido.")
    return _red_cert(x) if x else Decimal("0.00")


def _contrato_y_registros(a):
    contrato = _contrato_cert(a)
    registros = _registros_cert(a)
    if registros and contrato != registros[0][1]:
        raise api.ErrorComplemento("Los datos del contrato inicial no coinciden con el registro histórico.")
    return contrato, registros


def _validar_movimiento(d, contrato, registros, previos):
    if not isinstance(d, dict) or type(d.get("numero")) is not int or d["numero"] != len(previos) + 1:
        raise api.ErrorComplemento("Numeración de movimientos no correlativa.")
    if d.get("version") != 1 or d.get("contrato") != contrato:
        raise api.ErrorComplemento("Movimiento incompatible con el contrato inicial.")
    tipo = d.get("tipo")
    if tipo not in ("modificacion", "rectificacion", "revision"):
        raise api.ErrorComplemento("Tipo de movimiento no válido.")
    fecha = _fecha_cert(d.get("fecha"))
    referencia = _texto_mov(d.get("referencia"), "Referencia documental", 160)
    motivo = _texto_mov(d.get("motivo"), "Motivo", 600)
    if any(referencia.casefold() == x["referencia"].casefold() for x in previos):
        raise api.ErrorComplemento("Ya existe un movimiento con esa referencia documental.")
    base, iva = _importe_mov(d.get("base")), _importe_mov(d.get("iva"))
    cert, anula = d.get("certificacion"), d.get("anula")
    if type(cert) is not int or type(anula) is not int or cert < 0 or anula < 0:
        raise api.ErrorComplemento("Referencia de certificación o reversión no válida.")
    if tipo == "modificacion":
        if cert or iva or not base or d.get("huella_cert") != "":
            raise api.ErrorComplemento("La modificación debe indicar una variación contractual sin IVA, no una certificación.")
        inicial = _decimal_cert(contrato[_CONTRATO_IMPORTE])
        vigente = inicial + sum((_decimal_cert(x["base"]) for x in previos
                                 if x["tipo"] == "modificacion"), Decimal(0)) + base
        if not 0 < vigente <= _LIMITE_MOVIMIENTO:
            raise api.ErrorComplemento("El importe contractual resultante debe ser positivo y estar dentro del rango admitido.")
    else:
        if not 1 <= cert <= len(registros) or (tipo != "revision" and not (base or iva)):
            raise api.ErrorComplemento("El ajuste requiere una certificación registrada; la rectificación debe tener importe distinto de cero.")
        r = registros[cert - 1][0]
        if d.get("huella_cert") != r["huella"] or fecha < _fecha_cert(r["hasta"]):
            raise api.ErrorComplemento("La rectificación no coincide con la certificación de origen o su fecha es anterior al período.")
    revision = None
    if tipo == "revision":
        revision = _validar_revision(d.get("revision"), registros[cert - 1], previos, cert, anula)
        if not anula:
            co_hist = revision.get("control_ordinario") or revision.get("control_nueva_unidad") or {}
            if co_hist.get("calendario_boe"):
                corte = _fecha_cert(co_hist["calendario_boe"]["fecha_calculo"])
                if not _fecha_cert(r["hasta"]) <= corte <= fecha:
                    raise api.ErrorComplemento("La fecha histórica de cálculo debe estar entre el fin del período y la fecha del documento.")
            _validar_coherencia_desglose(revision, previos, cert)
            if revision.get("control_nueva_unidad") is not None:
                _validar_nueva_unidad(revision, contrato, registros, previos, cert)
            elif not revision.get("control_ordinario",{}).get("reparto_original"):
                _bloquear_revision_solapada(previos, cert)
        if revision.get("control_ordinario") and not anula:
            control = revision["control_ordinario"]
            _validar_contexto_modificado(control, contrato, previos)
            base_registros = _registros_originales(control, contrato, registros, previos, cert)
            if control.get("abonos_revision") is not None:
                if any(x["tipo"] in ("modificacion","rectificacion") for x in previos) or control.get("reparto_original") or control.get("contexto_modificado"):
                    raise api.ErrorComplemento("La revisión neta de abonos no admite contratos modificados, rectificados o con ámbitos separados.")
                base_registros = _registros_netos_abonos(control["abonos_revision"],registros,cert)
                if control.get("sin_demora") is not True or r["desde"][:7]!=r["hasta"][:7] or r["desde"]<control.get("limite",""):
                    raise api.ErrorComplemento("La revisión neta de abonos exige un mes completo posterior al plazo mínimo y sin demora.")
            verificado = _control_revision_ordinaria({**control, "mes": revision["mes"],
                "revisable": revision["revisable"]}, base_registros[cert-1], contrato, base_registros)
            if any(control.get(k) != v for k,v in verificado.items()):
                raise api.ErrorComplemento("El control ordinario registrado no concilia con los datos del contrato.")
        if not anula:
            previo_base, previo_iva = _saldo_revision(previos, cert, revision["mes"], _ambito_revision(revision))
            if (base != _decimal_cert(revision["reconocido_base"]) - previo_base
                    or iva != _decimal_cert(revision["reconocido_iva"]) - previo_iva):
                raise api.ErrorComplemento("La diferencia de revisión no concilia con los importes ya registrados.")
    elif d.get("revision") is not None:
        raise api.ErrorComplemento("Datos de revisión en un movimiento de otro tipo.")
    if anula:
        if not 1 <= anula <= len(previos):
            raise api.ErrorComplemento("No existe el movimiento que se pretende revertir.")
        original = previos[anula - 1]
        if original["tipo"] == "modificacion" and any(
                x["revision"]["control_nueva_unidad"]["modificacion"] == anula
                for x in _unidades_revision_activas(previos)):
            raise api.ErrorComplemento("Revierta primero las revisiones de unidades vinculadas a esta modificación.")
        if (original["anula"] or any(x["anula"] == anula for x in previos)
                or tipo != original["tipo"] or cert != original["certificacion"]
                or base != -_decimal_cert(original["base"]) or iva != -_decimal_cert(original["iva"])
                or fecha < _fecha_cert(original["fecha"])
                or (tipo == "revision" and revision != original.get("revision"))):
            raise api.ErrorComplemento("La reversión no es válida o el movimiento ya está revertido.")
    resultado = dict(version=1, numero=d["numero"], contrato=contrato, tipo=tipo,
                fecha=fecha.isoformat(), referencia=referencia, motivo=motivo,
                base=str(base), iva=str(iva), certificacion=cert,
                huella_cert=d["huella_cert"], anula=anula)
    if revision is not None:
        resultado["revision"] = revision
    return resultado


def _movimientos_cert(a, contrato, registros):
    datos = []
    for k, v in a.items():
        if not k.startswith(_MOVIMIENTO):
            continue
        try:
            d = json.loads(v)
            if type(d.get("numero")) is not int or k != _MOVIMIENTO + str(d["numero"]):
                raise ValueError()
            datos.append(d)
        except (ValueError, TypeError, AttributeError, RecursionError):
            raise api.ErrorComplemento("Movimiento económico ilegible: " + k) from None
    salida = []
    for d in sorted(datos, key=lambda x: x["numero"]):
        salida.append(_validar_movimiento(d, contrato, registros, salida))
    if any(x["revision"].get("control_ordinario",{}).get("abonos_revision") for x in _revisiones_activas(salida)):
        _comprobar_abonos_revision(salida,_abonos_cuenta(a,contrato,registros),registros)
    return salida


def _crear_movimiento(p, tipo, datos, *, anula=0):
    if p.estado != "ejecutado" or p.moneda.nombre not in ("Euro", "Euros") or p.decimales != 2:
        raise api.ErrorComplemento("Los movimientos requieren una obra en ejecución, en euros y a céntimos.")
    contrato, registros = _contrato_y_registros(p.ajustes)
    previos = _movimientos_cert(p.ajustes, contrato, registros)
    if datos.get("confirmado") is not True:
        raise api.ErrorComplemento("Confirme la existencia del documento justificativo.")
    revision = None
    if anula:
        if type(anula) is not int or not 1 <= anula <= len(previos):
            raise api.ErrorComplemento("Movimiento original no válido.")
        original = previos[anula - 1]
        tipo, cert = original["tipo"], original["certificacion"]
        base, iva = -_decimal_cert(original["base"]), -_decimal_cert(original["iva"])
        revision = original.get("revision")
    else:
        cert = datos.get("certificacion", 0)
        base, iva = datos.get("base"), datos.get("iva", 0)
    if type(cert) is not int:
        raise api.ErrorComplemento("Certificación no válida.")
    if tipo == "revision" and not anula:
        if not 1 <= cert <= len(registros):
            raise api.ErrorComplemento("La revisión requiere una certificación registrada.")
        revision = _validar_revision(datos.get("revision"), registros[cert - 1], previos, cert, 0)
        b0, i0 = _saldo_revision(previos, cert, revision["mes"], _ambito_revision(revision))
        base = _decimal_cert(revision["reconocido_base"]) - b0
        iva = _decimal_cert(revision["reconocido_iva"]) - i0
    huella = registros[cert - 1][0]["huella"] if 1 <= cert <= len(registros) else ""
    d = dict(version=1, numero=len(previos) + 1, contrato=contrato, tipo=tipo,
             fecha=datos.get("fecha"), referencia=datos.get("referencia"), motivo=datos.get("motivo"),
             base=base, iva=iva, certificacion=cert, huella_cert=huella, anula=anula)
    if revision is not None:
        d["revision"] = revision
    validado = _validar_movimiento(d, contrato, registros, previos)
    if tipo=="revision" and not anula:
        abonos=_abonos_cuenta(p.ajustes,contrato,registros)
        _comprobar_abonos_revision([validado],abonos,registros,exigir=True)
    abonos=_abonos_cuenta(p.ajustes,contrato,registros)
    ded=_deducciones_cert(p.ajustes,contrato,registros,[*previos,validado],abonos)
    _tramites_cert(p.ajustes,contrato,registros,[*previos,validado],abonos,ded)
    return validado


def _campos_documento_mov():
    return [api.Dato("fecha", "Fecha del documento (AAAA-MM-DD)", "texto", ""),
            api.Dato("referencia", "Referencia documental única", "texto", ""),
            api.Dato("motivo", "Motivo / alcance", "parrafo", ""),
            api.Dato("confirmado", "Confirmo que consta el documento justificativo", "si_no", False)]


def _guardar_movimiento(ctx, p, tipo, datos, anula=0):
    d = _crear_movimiento(p, tipo, datos, anula=anula)
    detalle = (f"Kt = {d['revision']['kt']}; revisión calculada {d['revision']['calculado']} €. "
               if d["tipo"] == "revision" else "")
    if not ctx.preguntar(detalle + f"Registrar movimiento n.º {d['numero']}: base {d['base']} €, "
                         f"IVA {d['iva']} €. No modifica las certificaciones originales ni registra un pago. ¿Continuar?"):
        return
    a = dict(p.ajustes)
    q = ctx.presupuesto
    if dict(q.ajustes) != a or _crear_movimiento(q, tipo, datos, anula=anula) != d:
        raise api.ErrorComplemento("Los datos han cambiado. Vuelva a abrir la acción.")
    ctx.guardar_ajustes_obra({**a, _MOVIMIENTO + str(d["numero"]): _json_cert(d)}, esperados=a)
    ctx.avisar("Movimiento económico interno registrado.")


def registrar_modificacion_contrato(ctx):
    p = ctx.presupuesto
    _contrato_y_registros(p.ajustes)
    campos = [api.Dato("base", "Variación del contrato sin IVA (€), con signo", "numero", 0,
                       minimo=-1e12, maximo=1e12, decimales=2), *_campos_documento_mov()]
    r = ctx.pedir_datos("Modificación contractual documentada", campos,
                       texto="Aumento positivo o reducción negativa del importe de adjudicación. "
                             "No certifica ejecución ni modifica el presupuesto o sus precios.")
    if r is not None:
        _guardar_movimiento(ctx, p, "modificacion", r)


def registrar_rectificacion_certificacion(ctx):
    p = ctx.presupuesto
    _, registros = _contrato_y_registros(p.ajustes)
    if not registros:
        raise api.ErrorComplemento("No hay certificaciones económicas registradas para rectificar.")
    opciones = [str(r["numero"]) for r, _, _ in registros]
    campos = [api.Dato("certificacion", "Certificación de origen", "opcion", opciones[-1], opciones=opciones),
              api.Dato("base", "Diferencia de base sin IVA (€), con signo", "numero", 0,
                       minimo=-1e12, maximo=1e12, decimales=2),
              api.Dato("iva", "Diferencia de IVA (€), con signo", "numero", 0,
                       minimo=-1e12, maximo=1e12, decimales=2), *_campos_documento_mov()]
    r = ctx.pedir_datos("Rectificación económica documentada", campos,
                       texto="Introduzca exclusivamente las diferencias respecto al importe ya registrado. "
                             "El IVA es el del documento; no se deduce automáticamente. No rectifica mediciones.")
    if r is not None:
        r = {**r, "certificacion": int(r["certificacion"])}
        _guardar_movimiento(ctx, p, "rectificacion", r)


def revertir_movimiento_certificacion(ctx):
    p = ctx.presupuesto
    contrato, registros = _contrato_y_registros(p.ajustes)
    movimientos = _movimientos_cert(p.ajustes, contrato, registros)
    revertidos = {x["anula"] for x in movimientos if x["anula"]}
    opciones = [str(x["numero"]) for x in movimientos if not x["anula"] and x["numero"] not in revertidos]
    if not opciones:
        raise api.ErrorComplemento("No hay movimientos pendientes de reversión.")
    campos = [api.Dato("original", "N.º de movimiento que se revierte", "opcion", opciones[-1], opciones=opciones),
              *_campos_documento_mov()]
    r = ctx.pedir_datos("Reversión documentada de movimiento", campos,
                       texto="Se conserva el original y se añade otro movimiento por los importes opuestos.")
    if r is not None:
        _guardar_movimiento(ctx, p, "", r, anula=int(r["original"]))


def seguimiento_contrato(p):
    a = p.ajustes
    bloques = [_cabecera(p), api.Parrafo(
        "SEGUIMIENTO ECONÓMICO INTERNO. No acredita aprobación de modificaciones, "
        "rectificaciones, certificaciones, facturas ni pagos.", negrita=True)]
    if not any(k in a for k, _ in _CONTRATO_TEXTOS) and not any(
            k.startswith((_REGISTRO, _MOVIMIENTO)) for k in a) and _CONTRATO_IMPORTE not in a:
        bloques.append(api.Parrafo("No se han configurado los datos del contrato."))
        return api.Documento("Seguimiento económico del contrato y rectificaciones", bloques)
    contrato, registros = _contrato_y_registros(a)
    movimientos = _movimientos_cert(a, contrato, registros)
    bloques.append(api.Campos([(t, contrato[k]) for k, t in _CONTRATO_TEXTOS]))
    filas = []
    for x in movimientos:
        b, i = _decimal_cert(x["base"]), _decimal_cert(x["iva"])
        mod = x["tipo"] == "modificacion"
        tipo = {"modificacion": "Modificación", "rectificacion": "Rectificación", "revision": "Revisión"}[x["tipo"]]
        if x["anula"]:
            tipo += f" (rev. {x['anula']})"
        filas.append([x["numero"], x["fecha"], tipo, str(x["certificacion"] or ""),
                      x["referencia"] + " — " + x["motivo"],
                      float(b) if mod else None, None if mod else float(b),
                      None if mod else float(i)])
    modif = sum((_decimal_cert(x["base"]) for x in movimientos if x["tipo"] == "modificacion"), Decimal(0))
    rect_base = sum((_decimal_cert(x["base"]) for x in movimientos if x["tipo"] == "rectificacion"), Decimal(0))
    rect_iva = sum((_decimal_cert(x["iva"]) for x in movimientos if x["tipo"] == "rectificacion"), Decimal(0))
    rev_base, rev_iva = _totales_revision(movimientos)
    if filas:
        filas.append(api.Fila(["", "", "Total", "", "", float(modif), float(rect_base + rev_base), float(rect_iva + rev_iva)], "subtotal"))
        bloques.extend([api.Titulo("Movimientos por orden de registro", 2),
                       api.Tabla([api.Columna("N.º", 5, "derecha", 0), api.Columna("Fecha", 11),
                                  api.Columna("Tipo", 14), api.Columna("Cert. n.º", 7),
                                  api.Columna("Documento y motivo", 27),
                                  api.Columna("Variación contrato", 12, "derecha", 2),
                                  api.Columna("Ajuste base", 12, "derecha", 2),
                                  api.Columna("Ajuste IVA", 12, "derecha", 2)], filas)])
    else:
        bloques.append(api.Parrafo("No hay modificaciones ni rectificaciones registradas."))
    total = _sumar_cert([m for _, _, m in registros])
    inicial = _decimal_cert(contrato[_CONTRATO_IMPORTE])
    vigente = inicial + modif
    base = total[5] + rect_base
    iva = total[6] + rect_iva
    conceptos = [("Adjudicación inicial sin IVA", inicial),
                 ("Modificaciones contractuales sin IVA", modif),
                 ("Importe contractual actualizado sin IVA", vigente),
                 ("Base sin IVA de certificaciones originales", total[5]),
                 ("Rectificaciones de base sin IVA", rect_base),
                 ("Base sin IVA acumulada rectificada", base),
                 ("IVA de certificaciones originales", total[6]),
                 ("Rectificaciones de IVA", rect_iva),
                 ("IVA acumulado rectificado", iva),
                 ("Total económico rectificado con IVA", base + iva),
                 ("Diferencia contractual sin IVA", vigente - base)]
    if any(x["tipo"] == "revision" for x in movimientos):
        conceptos.extend([("Revisión de precios sin IVA", rev_base),
                          ("IVA de revisión de precios", rev_iva),
                          ("Base acumulada con revisión", base + rev_base),
                          ("IVA acumulado con revisión", iva + rev_iva),
                          ("Total económico con revisión e IVA", base + iva + rev_base + rev_iva)])
    bloques.extend([api.Titulo("Conciliación económica", 2),
                   api.Tabla([api.Columna("Concepto", 75), api.Columna("Importe (€)", 25, "derecha", 2)],
                             [api.Fila([t, float(v)], "subtotal" if i in (2, 5, 8, 9, 10) else "normal")
                              for i, (t, v) in enumerate(conceptos)])])
    if vigente - base < 0:
        bloques.append(api.Parrafo("La base acumulada rectificada supera el importe contractual actualizado. Revise el alcance y la documentación.", negrita=True))
    abonos = _abonos_cuenta(a,contrato,registros)
    if abonos:
        neto,iva_abonos = _totales_abonos(abonos)
        bloques.extend([api.Titulo("Conciliación auxiliar de abonos a cuenta",2),
            api.Tabla([api.Columna("Concepto",75),api.Columna("Importe (€)",25,"derecha",2)],
                [["Abonos menos reintegros sin IVA",float(neto)],["IVA documentado neto de abonos",float(iva_abonos)],
                 ["Total económico con revisión, IVA y saldo de abonos",float(base+iva+rev_base+rev_iva+neto+iva_abonos)]]),
            api.Parrafo("El saldo de abonos es independiente de la obra ejecutada y del importe contractual. No equivale a pagos realizados.")])
    deducciones=_deducciones_cert(a,contrato,registros,movimientos,abonos)
    if deducciones:
        tot=_totales_deducciones(deducciones)
        na,ia=_totales_abonos(abonos)
        bruto=base+iva+rev_base+rev_iva+na+ia
        bloques.extend([api.Titulo("Conciliación de importes líquidos",2),api.Tabla(
            [api.Columna("Concepto",75),api.Columna("Importe (€)",25,"derecha",2)],
            [["Total económico con IVA y abonos",float(bruto)]]+
            [[k,float(-v)] for k,v in tot.items()]+[["Líquido documental, no saldo bancario",float(bruto-sum(tot.values(),Decimal(0)))]] )])
    tramites=_tramites_cert(a,contrato,registros,movimientos,abonos,deducciones)
    if tramites:
        resumen=_resumen_tramites(tramites)
        bloques.extend([api.Titulo("Seguimiento documental de cobros",2),api.Tabla(
            [api.Columna("Concepto",75),api.Columna("Importe (€)",25,"derecha",2)],
            [[k,float(v)] for k,v in resumen.items()])])
    bloques.append(api.Parrafo("Las modificaciones cambian el importe contractual, no la obra ejecutada. "
                              "Las rectificaciones son diferencias económicas, no cambios de mediciones. "
                              "La revisión se muestra separada y no incrementa el importe contractual por modificación. "
                              "La diferencia contractual excluye revisión de precios; no es una liquidación. "
                              "Los abonos, retenciones, deducciones y cobros documentados se muestran separadamente si existen. No se concilian cuentas bancarias."))
    return api.Documento("Seguimiento económico del contrato y rectificaciones", bloques, horizontal=True)


# Revisión polinómica: los índices y la base revisable son los del documento
# contractual. No se presupone que toda la certificación tenga derecho a revisión.
_REV_PRECISION = Decimal("0.000000000001")


def _mes_revision(s):
    if not isinstance(s, str) or len(s) != 7:
        raise api.ErrorComplemento("Indique el mes en formato AAAA-MM.")
    _fecha_cert(s + "-01")
    return s


def _numero_revision(v, minimo, maximo):
    x = _decimal_cert(v)
    if not minimo <= x <= maximo:
        raise api.ErrorComplemento("Índice o ponderación fuera de rango.")
    return x


def _calcular_revision(datos):
    if not isinstance(datos, dict):
        raise api.ErrorComplemento("Datos de revisión no válidos.")
    formula = _texto_mov(datos.get("formula"), "Referencia de fórmula contractual", 100)
    mes_base = _mes_revision(datos.get("mes_base"))
    mes = _mes_revision(datos.get("mes"))
    if mes < mes_base:
        raise api.ErrorComplemento("El mes de ejecución precede al mes base.")
    fijo = _numero_revision(datos.get("fijo"), 0, 1)
    if fijo != fijo.quantize(Decimal("0.00000001")):
        raise api.ErrorComplemento("La ponderación admite hasta ocho decimales.")
    filas = datos.get("indices")
    if not isinstance(filas, list) or not 1 <= len(filas) <= 24:
        raise api.ErrorComplemento("Introduzca de uno a 24 términos de la fórmula.")
    indices = []
    vistos = set()
    suma = fijo
    kt = fijo
    for fila in filas:
        if not isinstance(fila, dict):
            raise api.ErrorComplemento("Término de fórmula no válido.")
        codigo = _texto_mov(fila.get("codigo"), "Código de índice", 32).upper()
        if codigo in vistos:
            raise api.ErrorComplemento("Índice repetido en la fórmula.")
        vistos.add(codigo)
        peso = _numero_revision(fila.get("peso"), 0, 1)
        if not peso or peso != peso.quantize(Decimal("0.00000001")):
            raise api.ErrorComplemento("Las ponderaciones de índices deben ser positivas y de hasta ocho decimales.")
        i0 = _numero_revision(fila.get("i0"), Decimal("0.00000001"), Decimal("1000000000"))
        it = _numero_revision(fila.get("it"), Decimal("0.00000001"), Decimal("1000000000"))
        suma += peso
        kt += peso * it / i0
        indices.append(dict(codigo=codigo, peso=str(peso.normalize()),
                            i0=str(i0.normalize()), it=str(it.normalize())))
    if suma != 1:
        raise api.ErrorComplemento("La suma de las ponderaciones y el término fijo debe ser exactamente 1.")
    if not 0 < kt <= Decimal("1000000000"):
        raise api.ErrorComplemento("Coeficiente de revisión fuera de rango.")
    kt = kt.quantize(_REV_PRECISION, rounding=ROUND_HALF_UP)
    base = _importe_mov(datos.get("revisable"))
    if base <= 0:
        raise api.ErrorComplemento("La base con derecho a revisión debe ser positiva.")
    calculado = _importe_mov(_red_cert(base * (kt - 1)))
    return dict(formula=formula, mes_base=mes_base, mes=mes, fijo=str(fijo.normalize()),
                indices=sorted(indices, key=lambda x: x["codigo"]),
                revisable=str(base), kt=str(kt), calculado=str(calculado))


def _firma_revision(r):
    return (r["formula"], r["mes_base"], r["fijo"],
            tuple((x["codigo"], x["peso"], x["i0"]) for x in r["indices"]))


def _saldo_revision(movimientos, cert, mes, ambito=None):
    return tuple(sum((_decimal_cert(x[k]) for x in movimientos
                      if x["tipo"] == "revision" and x["certificacion"] == cert
                      and x["revision"]["mes"] == mes and _ambito_revision(x["revision"]) == ambito), Decimal(0))
                 for k in ("base", "iva"))


def _totales_revision(movimientos):
    return tuple(sum((_decimal_cert(x[k]) for x in movimientos
                      if x["tipo"] == "revision"), Decimal(0)) for k in ("base", "iva"))


def _validar_revision(datos, registro, previos, cert, anula):
    r, _, montos = registro
    calculo = _calcular_revision(datos)
    if not r["desde"][:7] <= calculo["mes"] <= r["hasta"][:7]:
        raise api.ErrorComplemento("El mes de revisión no pertenece al período certificado.")
    calculo["reconocido_base"] = str(_importe_mov(datos.get("reconocido_base")))
    calculo["reconocido_iva"] = str(_importe_mov(datos.get("reconocido_iva")))
    calculo["fuente_indices"] = _texto_mov(datos.get("fuente_indices"), "Fuente de los índices", 300)
    situacion = datos.get("situacion")
    if situacion not in ("Provisional", "Definitiva"):
        raise api.ErrorComplemento("Indique si los índices son provisionales o definitivos.")
    calculo["situacion"] = situacion
    control = datos.get("control_ordinario")
    if control is not None:
        if not isinstance(control, dict):
            raise api.ErrorComplemento("Control ordinario BOE no válido.")
        f = _formula_control_pliego(control)
        if (f is None or calculo["formula"] != _referencia_formula(f,control["formula"])
                or _decimal_cert(f["fijo"]) != _decimal_cert(calculo["fijo"])
                or {k:_decimal_cert(v) for k,v in f["pesos"].items()} !=
                   {i["codigo"]:_decimal_cert(i["peso"]) for i in calculo["indices"]}):
            raise api.ErrorComplemento("La revisión no coincide con la fórmula-tipo del catálogo.")
        if (not all(isinstance(control.get(k), str) and re.fullmatch(r"[a-f0-9]{64}", control[k])
                    for k in ("sha_base", "sha_mes")) or
                not all(control.get(k) is True for k in ("pliego", "expediente", "regimen_confirmado")) or
                calculo["mes_base"] != control.get("mes_base")):
            raise api.ErrorComplemento("Datos de control BOE incompletos.")
        if "indices_aplicados" in control:
            _comprobar_indices_aplicados(calculo, control, situacion)
        elif situacion != "Definitiva" or control.get("sin_demora") is not True:
            raise api.ErrorComplemento("Falta trazabilidad de índices provisionales o de demora.")
        calculo["control_ordinario"] = dict(control)
    unidad = datos.get("control_nueva_unidad")
    if unidad is not None:
        if control is not None or not isinstance(unidad, dict):
            raise api.ErrorComplemento("Ámbito de revisión de unidad nueva incompatible.")
        # La conciliación contractual completa se realiza en _validar_movimiento.
        _ambito_revision({"control_nueva_unidad": unidad})
        calculo["control_nueva_unidad"] = dict(unidad)
    ambito = _ambito_revision(calculo)
    anteriores = [x for x in previos if x["tipo"] == "revision" and x["certificacion"] == cert]
    revertidos = {x["anula"] for x in anteriores if x["anula"]}
    activos = [x for x in anteriores if not x["anula"] and x["numero"] not in revertidos]
    mismo_mes = [x for x in activos if x["revision"]["mes"] == calculo["mes"]
                 and _ambito_revision(x["revision"]) == ambito]
    if anula:
        if not mismo_mes or mismo_mes[-1]["numero"] != anula:
            raise api.ErrorComplemento("Para revertir una revisión, empiece por el último movimiento activo de ese mes.")
        return calculo
    if mismo_mes:
        ultimo = mismo_mes[-1]["revision"]
        if (_firma_revision(ultimo) != _firma_revision(calculo)
                or ultimo["revisable"] != calculo["revisable"]):
            raise api.ErrorComplemento("La fórmula, los índices base y la base revisable del mes deben conservarse.")
        if ultimo == calculo:
            raise api.ErrorComplemento("Esta revisión ya está registrada con los mismos datos.")
        if ultimo["situacion"] == "Definitiva" and situacion == "Provisional":
            raise api.ErrorComplemento("No se puede sustituir una revisión definitiva por otra provisional.")
    for x in previos:
        if (x["tipo"] == "revision" and _ambito_revision(x["revision"]) == ambito
                and x["revision"]["formula"].casefold() == calculo["formula"].casefold()
                and _firma_revision(x["revision"]) != _firma_revision(calculo)):
            raise api.ErrorComplemento("La misma referencia de fórmula debe conservar sus ponderaciones e índices base.")
    _validar_formula_pliego_invariable(calculo,previos)
    otros = {}
    for x in activos:
        rev = x["revision"]
        clave = (_ambito_revision(rev), rev["mes"])
        if clave != (ambito, calculo["mes"]):
            otros[clave] = _decimal_cert(rev["revisable"])
    limite_base=montos[5]
    if control and control.get("abonos_revision") is not None:
        filas=control["abonos_revision"].get("filas") if isinstance(control["abonos_revision"],dict) else None
        if not isinstance(filas,list) or len(filas)!=cert or not isinstance(filas[-1],dict):
            raise api.ErrorComplemento("Desglose neto de abonos no válido.")
        limite_base=_importe_mov(filas[-1].get("liquido"))
    if sum(otros.values(), _decimal_cert(calculo["revisable"])) > limite_base:
        raise api.ErrorComplemento("La suma de bases mensuales revisables supera la base original de la certificación." if not (control and control.get("abonos_revision")) else "La suma de bases mensuales revisables supera el líquido de la certificación.")
    return calculo


def registrar_revision_precios(ctx):
    p = ctx.presupuesto
    _, registros = _contrato_y_registros(p.ajustes)
    if not registros:
        raise api.ErrorComplemento("No hay certificaciones económicas registradas para revisar.")
    opciones = [str(r["numero"]) for r, _, _ in registros]
    campos = [api.Dato("certificacion", "Certificación de origen", "opcion", opciones[-1], opciones=opciones),
              api.Dato("formula", "Referencia de fórmula contractual", "texto", ""),
              api.Dato("mes_base", "Mes base (AAAA-MM)", "texto", ""),
              api.Dato("mes", "Mes de ejecución (AAAA-MM)", "texto", ""),
              api.Dato("revisable", "Importe sin IVA con derecho a revisión (€)", "numero", 0, decimales=2),
              api.Dato("fijo", "Término fijo no revisable", "numero", 0, maximo=1, decimales=8),
              api.Dato("indices", "Términos de la fórmula", "tabla", [], columnas=[
                  api.Dato("codigo", "Índice", "texto", ""),
                  api.Dato("peso", "Ponderación", "numero", 0, maximo=1, decimales=8),
                  api.Dato("i0", "Índice base", "numero", 0, maximo=1e9, decimales=8),
                  api.Dato("it", "Índice del mes", "numero", 0, maximo=1e9, decimales=8)])]
    datos = ctx.pedir_datos("Cálculo de revisión de precios", campos,
                           texto="Transcriba la fórmula contractual, sus índices y la base con derecho a revisión. "
                                 "No se determina automáticamente la procedencia legal. Introduzca un cálculo por mes y certificación.")
    if datos is None:
        return
    calculo = _calcular_revision(datos)
    segundo = ctx.pedir_datos("Importes documentados de revisión", [
        api.Dato("situacion", "Situación de los índices", "opcion", "Provisional",
                 opciones=("Provisional", "Definitiva")),
        api.Dato("fuente_indices", "Fuente / publicación de índices", "texto", ""),
        api.Dato("reconocido_base", "Revisión total reconocida para este mes sin IVA (€)", "numero",
                 float(_decimal_cert(calculo["calculado"])), minimo=-1e12, maximo=1e12, decimales=2),
        api.Dato("reconocido_iva", "IVA total reconocido para este mes (€)", "numero", 0,
                 minimo=-1e12, maximo=1e12, decimales=2), *_campos_documento_mov()],
        texto=f"Kt = {calculo['kt']}. Revisión calculada: {calculo['calculado']} €. "
              "Introduzca los totales del documento, no la diferencia respecto a una revisión anterior. "
              "Se registrará solo la diferencia pendiente; el IVA se introduce expresamente.")
    if segundo is not None:
        _guardar_movimiento(ctx, p, "revision", {
            **segundo, "certificacion": int(datos["certificacion"]), "revision": {**calculo, **segundo}})


def revision_precios(p):
    bloques = [_cabecera(p), api.Parrafo(
        "REVISIÓN DE PRECIOS. Registro económico interno. Los índices, la fórmula y el derecho a revisión "
        "deben comprobarse en el expediente. No acredita aprobación ni pago.", negrita=True)]
    if not any(k.startswith(_MOVIMIENTO) for k in p.ajustes):
        bloques.append(api.Parrafo("No existen revisiones de precios registradas."))
        return api.Documento("Revisión de precios: cálculo y registro", bloques)
    contrato, registros = _contrato_y_registros(p.ajustes)
    movimientos = _movimientos_cert(p.ajustes, contrato, registros)
    revisiones = [x for x in movimientos if x["tipo"] == "revision"]
    if not revisiones:
        bloques.append(api.Parrafo("No existen revisiones de precios registradas."))
        return api.Documento("Revisión de precios: cálculo y registro", bloques)
    for x in revisiones:
        r = x["revision"]
        co_hist = (r.get("control_ordinario") or r.get("control_nueva_unidad") or {}).get("calendario_boe")
        if co_hist:
            bloques.append(api.Parrafo("Disponibilidad histórica de índices a "+co_hist["fecha_calculo"]+
                ". Calendario BOE acotado y contrastado por orden."))
            bloques.append(api.Tabla([api.Columna("Mes",20),api.Columna("Material",15),api.Columna("Orden BOE",40),api.Columna("Publicación",25)],
                [[e["mes"],e["codigo"],e["orden"],e["publicacion"]] for e in co_hist["indices"]]))
        fp = (r.get("control_ordinario") or r.get("control_nueva_unidad") or {}).get("formula_pliego")
        if fp:
            bloques.append(api.Parrafo("Fórmula específica del pliego: " + fp["referencia"] +
                ". Plantilla inicial: " + fp["plantilla"] + ". Cláusula/justificación: " + fp["documento"] +
                ". Ponderaciones declaradas, no certificación de legalidad."))
        if r.get("control_nueva_unidad"):
            u = r["control_nueva_unidad"]
            bloques.append(api.Titulo("Revisión diferenciada — unidad " + u["unidad"], 2))
            bloques.append(api.Campos([("Modificación", str(u["modificacion"])),
                ("Referencia justificativa",u["referencia"]),("Fecha de aprobación y precio base",u["fecha_base"]),
                ("Régimen confirmado",u["regimen"]),("Importe aprobado sin IVA (€)",u["importe_unidad"]),
                ("Fecha mínima",u["limite"]),("Ejecutado anterior de la unidad (€)",u["anterior"]),
                ("Base máxima revisable (€)",u["maximo"])]))
            bloques.append(api.Tabla([api.Columna("Certificación",35),
                api.Columna("Ejecución de la unidad sin IVA (€)",65,"derecha",2)],
                [[e["certificacion"],float(_decimal_cert(e["base"]))] for e in u["ejecucion"]]))
            if u.get("tramos_unidad"):
                bloques.append(api.Parrafo("Desglose temporal de la unidad: " + u["referencia_tramos"] +
                    ". Ejecución anterior al tramo: " + u["anterior_tramo"] + " €; importe del tramo: " + u["importe_tramo"] + " €."))
                bloques.append(api.Tabla([api.Columna("Mes",24),api.Columna("Antes del plazo (€)",38,"derecha",2),
                    api.Columna("Desde el plazo (€)",38,"derecha",2)],
                    [[e["mes"],float(_decimal_cert(e["antes"])),float(_decimal_cert(e["despues"]))] for e in u["tramos_unidad"]]))
            di = u.get("indices_aplicados",{})
            if u.get("sin_demora") is False:
                bloques.append(api.Parrafo("Demora imputable de la unidad. Mes previsto: " + u["mes_previsto"] +
                    "; Kt previsto: " + di["kt_previsto"] + "; Kt real: " + di["kt_real"] + ". Se aplica el menor."))
        if r.get("control_ordinario"):
            co = r["control_ordinario"]
            bloques.append(api.Parrafo("Control ordinario declarado: " + co["regimen"] +
                ". Formalización: " + co["formalizacion"] + ". Fin ofertas: " + co["fin_ofertas"] +
                ". Fecha mínima: " + co["limite"] + ". Base máxima: " + co["maximo"] + " €."))
            if co.get("abonos_revision"):
                ar = co["abonos_revision"]
                bloques.append(api.Parrafo("Base líquida revisable con abonos y reintegros: "+ar["referencia"]+". No incluye anticipos recuperables."))
                bloques.append(api.Tabla([api.Columna("Cert.",10),api.Columna("Obra (€)",22,"derecha",2),api.Columna("Abonos revisables (€)",23,"derecha",2),api.Columna("Reintegros revisables (€)",23,"derecha",2),api.Columna("Líquido (€)",22,"derecha",2)],
                    [[e["certificacion"],float(_decimal_cert(e["obra"])),float(_decimal_cert(e["abonos"])),float(_decimal_cert(e["reintegros"])),float(_decimal_cert(e["liquido"]))] for e in ar["filas"]]))
            if co.get("reparto_original"):
                ro = co["reparto_original"]
                bloques.append(api.Parrafo("Revisión exclusiva de obra original. Reparto documentado: " + ro["referencia"] +
                    ". El umbral del 20 % solo computa la ejecución original."))
                bloques.append(api.Tabla([api.Columna("Certificación",20),api.Columna("Obra original sin IVA (€)",40,"derecha",2),
                    api.Columna("Unidades nuevas sin IVA (€)",40,"derecha",2)],
                    [[e["certificacion"],float(_decimal_cert(e["original"])),float(_decimal_cert(e["nuevas"]))] for e in ro["filas"]]))
            if co.get("contexto_modificado"):
                cm = co["contexto_modificado"]
                bloques.append(api.Parrafo("Contrato modificado: variaciones de unidades existentes a precios iniciales. "
                    "Importe inicial sin IVA: " + cm["importe_inicial"] + " €; modificaciones netas: "
                    + cm["modificaciones_netas"] + " €; importe actualizado al registrar: "
                    + cm["importe_actualizado"] + " €. Referencia del 20 %: importe inicial. "
                    "Documento justificativo: " + cm["referencia_modificaciones"] + "."))
                bloques.append(api.Tabla([api.Columna("Movimiento",12), api.Columna("Fecha",15),
                    api.Columna("Referencia",40),api.Columna("Variación sin IVA (€)",23,"derecha",2),
                    api.Columna("Reversión",10)],
                    [[x["numero"],x["fecha"],x["referencia"],float(_decimal_cert(x["base"])),str(x["anula"] or "")]
                     for x in cm["movimientos"]]))
            if co.get("desglose"):
                bloques.append(api.Parrafo("Desglose de ejecución: " + co["referencia_desglose"] +
                    ". Acumulado anterior al tramo revisable: " + co["ejecutado_anterior_tramo"] +
                    " €. Ejecución del tramo posterior al plazo mínimo: " + co["importe_tramo"] + " €."))
                bloques.append(api.Tabla([api.Columna("Mes",24),api.Columna("Antes del plazo mínimo (€)",38,"derecha",2),
                    api.Columna("Desde el plazo mínimo (€)",38,"derecha",2)],
                    [[x["mes"],float(_decimal_cert(x["antes"])),float(_decimal_cert(x["despues"]))] for x in co["desglose"]]))
            if co.get("indices_aplicados"):
                di = co["indices_aplicados"]
                bloques.append(api.Parrafo("Mes de índices reales aplicado al cálculo: " + di["mes_indices_real"] +
                    ". Kt real: " + di["kt_real"] +
                    ("; mes previsto: " + co["mes_previsto"] + "; Kt previsto: " + di["kt_previsto"]
                     + "; coeficiente menor aplicado según art. 104 LCSP." if not co["sin_demora"] else ".")))
        bloques.extend([
            api.Titulo(f"Movimiento n.º {x['numero']} — certificación n.º {x['certificacion']}"
                       + (f" (reversión del n.º {x['anula']})" if x["anula"] else ""), 2),
            api.Campos([("Documento", x["referencia"]), ("Fecha", x["fecha"]), ("Motivo", x["motivo"]),
                        ("Fórmula", r["formula"]), ("Mes base", r["mes_base"]), ("Mes revisado", r["mes"]),
                        ("Índices", r["situacion"]), ("Fuente", r["fuente_indices"])]),
            api.Tabla([api.Columna("Índice", 20), api.Columna("Ponderación", 20, "derecha", 8),
                       api.Columna("Base", 20, "derecha", 8), api.Columna("Mes", 20, "derecha", 8),
                       api.Columna("Contribución", 20, "derecha", 8)],
                      [[i["codigo"], float(_decimal_cert(i["peso"])), float(_decimal_cert(i["i0"])),
                        float(_decimal_cert(i["it"])),
                        float(_decimal_cert(i["peso"]) * _decimal_cert(i["it"]) / _decimal_cert(i["i0"]))]
                       for i in r["indices"]] +
                      [["Fijo", float(_decimal_cert(r["fijo"])), None, None, float(_decimal_cert(r["fijo"]))]]),
            api.Campos([("Coeficiente Kt", r["kt"]), ("Base revisable sin IVA (€)", r["revisable"]),
                        ("Revisión calculada (€)", r["calculado"]), ("Total reconocido sin IVA (€)", r["reconocido_base"]),
                        ("Diferencia reconocido - calculado (€)", str(_red_cert(_decimal_cert(r["reconocido_base"]) - _decimal_cert(r["calculado"])))),
                        ("IVA reconocido (€)", r["reconocido_iva"]), ("Diferencia registrada sin IVA (€)", x["base"]),
                        ("Diferencia de IVA (€)", x["iva"])])])
    base, iva = _totales_revision(movimientos)
    bloques.append(api.Tabla([api.Columna("Concepto", 75), api.Columna("Importe (€)", 25, "derecha", 2)],
                             [["Revisión neta registrada sin IVA", float(base)],
                              ["IVA neto registrado", float(iva)],
                              api.Fila(["Revisión neta con IVA", float(base + iva)], "subtotal")]))
    bloques.append(api.Parrafo("Las revisiones sucesivas registran diferencias, no suman dos veces los importes totales. "
                              "El coeficiente se redondea a doce decimales y la revisión a céntimos."))
    return api.Documento("Revisión de precios: cálculo y registro", bloques, horizontal=True)


# Fuentes públicas BOE. Descarga explícita, sin enviar datos de la obra.
_BOE_FORMULAS = "BOE-A-2011-16749"
_BOE_URL = "https://www.boe.es/buscar/doc.php?id="
_MATERIALES = set("ABCEFLMOPQRSTUVX")
_MESES_BOE = dict(zip(("ene","feb","mar","abr","may","jun","jul","ago","sep","oct","nov","dic"), range(1,13)))


class _TextoBOE(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.texto = []
        self.tablas = []
        self.tabla = None
        self.fila = None
        self.celda = None

    def handle_starttag(self, tag, attrs):
        if tag in ("p", "h2", "h3", "h4", "h5", "br", "div", "tr"):
            self.texto.append("\n")
        if tag == "table":
            self.tabla = []
        elif tag == "tr" and self.tabla is not None:
            self.fila = []
        elif tag in ("td", "th") and self.fila is not None:
            self.celda = []

    def handle_data(self, data):
        self.texto.append(re.sub(r"\s+", " ", data))
        if self.celda is not None:
            self.celda.append(data)

    def handle_endtag(self, tag):
        if tag in ("td", "th") and self.celda is not None:
            self.fila.append(" ".join("".join(self.celda).split()))
            self.celda = None
        elif tag == "tr" and self.fila is not None:
            self.tabla.append(self.fila)
            self.fila = None
        elif tag == "table" and self.tabla is not None:
            self.tablas.append(self.tabla)
            self.tabla = None
        if tag in ("p", "h2", "h3", "h4", "h5", "div", "tr"):
            self.texto.append("\n")


def _descargar_boe(id_boe):
    if not isinstance(id_boe, str) or not re.fullmatch(r"BOE-A-\d{4}-\d{1,7}", id_boe):
        raise api.ErrorComplemento("Identificador BOE-A no válido.")
    try:
        with urlopen(_BOE_URL + id_boe, timeout=15) as respuesta:
            datos = respuesta.read(8_000_001)
        if len(datos) > 8_000_000:
            raise ValueError()
        html = datos.decode("utf-8")
    except (OSError, URLError, ValueError):
        raise api.ErrorComplemento("No se pudo obtener el documento del BOE. Compruebe la conexión o importe el HTML descargado.") from None
    return html


def _parsear_formulas_boe(html):
    p = _TextoBOE()
    p.feed(html)
    texto = "".join(p.texto)
    # Los subíndices HTML quedan como At/A0. Se admite la errata /+ de la 111.
    patron = r"F[ÓO]RMULA\s+(\d{3})\s*\.\s*(.*?)\s*K\s*t\s*=\s*([^\n]+)"
    resultado = {}
    errores = []
    for m in re.finditer(patron, texto, re.I | re.S):
        n, titulo, expr = m.groups()
        titulo = " ".join(titulo.split())
        expr = re.sub(r"\s+", "", expr).replace("/+", "+").replace(",", ".")
        partes = expr.rstrip(".;").split("+")
        pesos = {}
        fijo = None
        try:
            for t in partes:
                q = re.fullmatch(r"(\d+(?:\.\d+)?)([A-Z])t/\2[0O]", t)
                if q:
                    if q[2] in pesos:
                        raise ValueError()
                    pesos[q[2]] = Decimal(q[1])
                elif re.fullmatch(r"\d+(?:\.\d+)?", t) and fijo is None:
                    fijo = Decimal(t)
                else:
                    raise ValueError()
            if fijo is None or sum(pesos.values(), fijo) != 1 or not pesos or n in resultado:
                raise ValueError()
            resultado[n] = dict(titulo=titulo, fijo=str(fijo), pesos={k:str(v) for k,v in pesos.items()})
        except (ValueError, InvalidOperation):
            errores.append(n)
    # Solo las fórmulas de obras, no los suministros militares.
    resultado = {k:v for k,v in resultado.items() if k[0] in "12345678"}
    errores = [k for k in errores if k[0] in "12345678"]
    esperadas = {k for k in re.findall(r"F[ÓO]RMULA\s+(\d{3})\s*\.", texto, re.I) if k[0] in "12345678"}
    if errores or set(resultado) != esperadas or len(resultado) < 30:
        raise api.ErrorComplemento("Catálogo BOE no reconocido por completo. Fórmulas pendientes: " +
                                  ", ".join(sorted(set(errores) | (esperadas - set(resultado)))))
    return resultado


def _parsear_indices_boe(html):
    p = _TextoBOE()
    p.feed(html)
    resultado = {}
    for tabla in p.tablas:
        # Las tablas de materiales generales en base dic-11 se identifican
        # por sus códigos y denominaciones, no por una posición fija.
        if not any(re.match(r"^A\s*\.\s*Aluminio", fila[0], re.I) for fila in tabla if fila):
            continue
        meses = None
        for fila in tabla:
            fechas = []
            for celda in fila[1:]:
                m = re.fullmatch(r"([A-Za-z]{3,10})[.\s-]*(\d{2}|\d{4})\.?", celda)
                nombre = m[1].lower()[:3] if m else ""
                if nombre == "set":
                    nombre = "sep"
                if not m or nombre not in _MESES_BOE:
                    break
                y = int(m[2])
                fechas.append(f"{y+2000 if y<100 else y:04d}-{_MESES_BOE[nombre]:02d}")
            if fechas and len(fechas) == len(fila)-1:
                meses = fechas
                continue
            if not meses or len(fila) != len(meses)+1:
                continue
            m = re.match(r"^([A-Z])\s*\.", fila[0])
            if not m or m[1] not in _MATERIALES:
                continue
            for mes, valor in zip(meses, fila[1:]):
                try:
                    v = Decimal(valor.replace(".", "").replace(",", "."))
                    if not v.is_finite() or v <= 0:
                        raise InvalidOperation()
                except InvalidOperation:
                    continue
                clave = (mes, m[1])
                if clave in resultado and resultado[clave] != v:
                    raise api.ErrorComplemento("Valores BOE incompatibles para " + str(clave))
                resultado[clave] = v
    if not resultado:
        raise api.ErrorComplemento("No se reconocen índices mensuales de materiales generales en este documento.")
    return resultado


def _anadir_meses(fecha, n):
    import calendar
    total = fecha.year * 12 + fecha.month - 1 + n
    ano, mes = divmod(total, 12)
    return date(ano, mes+1, min(fecha.day, calendar.monthrange(ano, mes+1)[1]))


def _control_revision_ordinaria(datos, registro, contrato, registros):
    from decimal import ROUND_FLOOR
    r, _, montos = registro
    formal = _fecha_cert(datos.get("formalizacion"))
    oferta = _fecha_cert(datos.get("fin_ofertas"))
    if oferta > formal or oferta < date(2018, 3, 9):
        raise api.ErrorComplemento("Fechas fuera del régimen ordinario LCSP 2017 automatizado.")
    regimen = datos.get("regimen")
    if regimen not in ("LCSP: un año", "LCSP: dos años"):
        raise api.ErrorComplemento("Régimen no automatizado. Revise las normas transitorias o excepcionales.")
    inicio_expediente = datos.get("inicio_expediente")
    if inicio_expediente:
        inicio_expediente = _fecha_cert(inicio_expediente)
        if inicio_expediente > oferta:
            raise api.ErrorComplemento("La fecha de inicio del expediente no puede ser posterior al fin de ofertas.")
    # Si consta el inicio, no confundirlo con el fin del plazo de ofertas.
    # Mantener el comportamiento de los registros anteriores sin ese dato.
    if (inicio_expediente or oferta) >= date(2023, 5, 10) and regimen != "LCSP: un año":
        raise api.ErrorComplemento("El régimen ordinario vigente para expedientes posteriores a la reforma de 2023 es de un año.")
    if not all(datos.get(k) is True for k in ("pliego", "expediente", "regimen_confirmado")):
        raise api.ErrorComplemento("Falta acreditar el pliego, expediente o régimen aplicable.")
    if datos.get("sin_demora") is not True:
        if datos.get("sin_demora") is not False or datos.get("demora_documentada") is not True:
            raise api.ErrorComplemento("Falta acreditar la situación de demora imputable.")
        mes_previsto = _mes_revision(datos.get("mes_previsto"))
        if mes_previsto >= _mes_revision(datos.get("mes")):
            raise api.ErrorComplemento("El mes contractual previsto debe preceder al mes real.")
    limite = _anadir_meses(formal, 12 if regimen == "LCSP: un año" else 24)
    inicio, fin = _fecha_cert(r["desde"]), _fecha_cert(r["hasta"])
    previos = registros[:r["numero"] - 1]
    if any(m[5] < 0 for _, _, m in previos) or montos[5] <= 0:
        raise api.ErrorComplemento("Importes de ejecución negativos o nulos: requiere revisión individual.")
    acumulado_anterior = sum((m[5] for _, _, m in previos), Decimal(0))
    importe = _decimal_cert(contrato[_CONTRATO_IMPORTE])
    mes = _mes_revision(datos.get("mes"))
    mixto = inicio < limite or inicio.strftime("%Y-%m") != fin.strftime("%Y-%m")
    detalle = {}
    if mixto:
        if datos.get("desglose_confirmado") is not True:
            raise api.ErrorComplemento("El período comienza antes de cumplir el plazo mínimo o comprende varios meses. Requiere desglose documentado.")
        referencia = _texto_mov(datos.get("referencia_desglose"), "Referencia del desglose", 160)
        filas = _desglose_revision_periodo(datos.get("desglose"), inicio, fin, limite, montos[5])
        if mes not in {x["mes"] for x in filas}:
            raise api.ErrorComplemento("El mes solicitado no pertenece al período certificado.")
        anterior_mes = acumulado_anterior
        for fila in filas:
            antes, despues = _decimal_cert(fila["antes"]), _decimal_cert(fila["despues"])
            if fila["mes"] == mes:
                anterior_tramo = anterior_mes + antes
                importe_tramo = despues
                break
            anterior_mes += antes + despues
        detalle = dict(desglose=filas, desglose_confirmado=True, referencia_desglose=referencia,
                       ejecutado_anterior_tramo=str(_red_cert(anterior_tramo)),
                       importe_tramo=str(_red_cert(importe_tramo)))
    else:
        if mes != inicio.strftime("%Y-%m"):
            raise api.ErrorComplemento("El mes solicitado no coincide con la certificación.")
        anterior_tramo, importe_tramo = acumulado_anterior, montos[5]
        if datos.get("desglose"):
            raise api.ErrorComplemento("No se necesita desglose para este período de un solo mes posterior al plazo mínimo.")
    maximo = max(Decimal(0), min(importe_tramo, anterior_tramo + importe_tramo - importe * Decimal("0.20")))
    maximo = maximo.quantize(Decimal("0.01"), rounding=ROUND_FLOOR)
    base = _importe_mov(datos.get("revisable"))
    if not 0 < base <= maximo:
        raise api.ErrorComplemento("La base revisable supera el máximo tras excluir el primer 20 % ejecutado.")
    base_fecha = min(formal, _anadir_meses(oferta, 3))
    return dict(mes_base=base_fecha.isoformat()[:7], limite=limite.isoformat(),
                ejecutado_anterior=str(_red_cert(acumulado_anterior)), maximo=str(maximo), regimen=regimen, **detalle)


def _leer_boe(ctx, id_boe):
    try:
        return _descargar_boe(id_boe)
    except api.ErrorComplemento:
        if not re.fullmatch(r"BOE-A-\d{4}-\d{1,7}", id_boe or ""):
            raise
        if not ctx.preguntar("No se pudo descargar " + id_boe + ". ¿Importar el HTML oficial guardado en el equipo?"):
            raise
        ruta = ctx.pedir_archivo(("html", "htm"))
        if not ruta:
            raise api.ErrorComplemento("Importación cancelada.")
        try:
            with open(ruta, "rb") as archivo:
                datos = archivo.read(8_000_001)
            if len(datos) > 8_000_000:
                raise ValueError()
            html = datos.decode("utf-8")
        except (OSError, ValueError):
            raise api.ErrorComplemento("HTML no válido o demasiado grande.") from None
        if id_boe not in html:
            raise api.ErrorComplemento("El documento importado no contiene el identificador BOE solicitado.")
        return html


def revision_oficial_boe(ctx):
    p = ctx.presupuesto
    contrato, registros = _contrato_y_registros(p.ajustes)
    if not registros:
        raise api.ErrorComplemento("Registre primero una certificación económica.")
    if not ctx.preguntar("Consultar los índices públicos del INE y BOE por Internet. No se envían datos de la obra. ¿Continuar?"):
        return
    catalogo = _catalogo_obras_boe()
    opciones = [n + " — " + v["titulo"] for n,v in sorted(catalogo.items())]
    numeros = [str(r["numero"]) for r,_,_ in registros]
    d = ctx.pedir_datos("Revisión ordinaria de contrato público de obras", [
        api.Dato("certificacion", "Certificación", "opcion", numeros[-1], opciones=numeros),
        api.Dato("formula", "Fórmula-tipo del pliego o plantilla de partida", "opcion", opciones[0], opciones=opciones),
        api.Dato("personalizar_formula", "Introducir fórmula específica del pliego (editar ponderaciones)", "si_no", False),
        api.Dato("formalizacion", "Formalización (AAAA-MM-DD)", "texto", ""),
        api.Dato("fin_ofertas", "Fin de ofertas (AAAA-MM-DD)", "texto", ""),
        api.Dato("inicio_expediente", "Inicio del expediente (AAAA-MM-DD, si consta)", "texto", ""),
        api.Dato("regimen", "Régimen aplicable confirmado", "opcion", "LCSP: un año", opciones=("LCSP: un año","LCSP: dos años","Otro")),
        api.Dato("revisable", "Base mensual revisable sin IVA (€)", "numero", 0),
        api.Dato("mes", "Mes de ejecución (AAAA-MM)", "texto", ""),
        api.Dato("pliego", "El pliego prevé esta fórmula invariable", "si_no", False),
        api.Dato("expediente", "Consta justificación en el expediente", "si_no", False),
        api.Dato("sin_demora", "Sin demora imputable al contratista", "si_no", False),
        api.Dato("demora_documentada", "Si hay demora imputable, consta el mes previsto en el programa contractual", "si_no", False),
        api.Dato("mes_previsto", "Mes contractual previsto si hay demora (AAAA-MM)", "texto", ""),
        api.Dato("provisional", "Permitir cálculo provisional con últimos índices publicados", "si_no", False),
        api.Dato("regimen_confirmado", "Confirmo régimen ordinario aplicable al expediente", "si_no", False),
        api.Dato("separar_original", "Revisar solo unidades originales: hay ejecución de unidades nuevas", "si_no", False),
        api.Dato("fecha_calculo_boe", "Fecha histórica de cálculo (AAAA-MM-DD; opcional)", "texto", ""),
        api.Dato("orden_base", "BOE-A de índices base (opcional)", "texto", ""),
        api.Dato("orden_mes", "BOE-A de índices del mes real (opcional)", "texto", ""),
        api.Dato("orden_previsto", "BOE-A de índices del mes previsto (opcional)", "texto", "")],
        texto="Art. 103 LCSP y RD 55/2017. Seleccione el régimen temporal aplicable al expediente. "
              "Aplica el art. 104 si se acredita demora. Permite períodos mixtos con desglose documentado. Admite revisión separada de la obra original cuando hay unidades nuevas. Excluye supuestos excepcionales.")
    if d is None:
        return
    movimientos = _movimientos_cert(p.ajustes, contrato, registros)
    separado = d.get("separar_original") is True
    if not separado and (_unidades_revision_activas(movimientos) or _repartos_originales_activos(movimientos)):
        raise api.ErrorComplemento("Hay unidades nuevas o reparto documentado. Active la revisión separada de obra original.")
    if any(x["tipo"] == "rectificacion" for x in movimientos):
        raise api.ErrorComplemento("Hay rectificaciones económicas: requiere comprobación individual de la ejecución.")
    contexto_modificado = None
    modificaciones = [x for x in movimientos if x["tipo"] == "modificacion"]
    if modificaciones and not separado:
        estado = _estado_modificaciones(contrato, movimientos)
        respuesta = ctx.pedir_datos("Revisión de contrato modificado: unidades existentes", [
            api.Dato("referencia_modificaciones", "Referencia del informe o expediente que justifica el criterio", "texto", ""),
            api.Dato("unidades_existentes", "Todas las modificaciones afectan exclusivamente a unidades existentes a precios iniciales", "si_no", False),
            api.Dato("sin_unidades_nuevas", "No hay unidades nuevas, precios contradictorios ni prestaciones con base de revisión independiente", "si_no", False),
            api.Dato("criterio_precio_inicial", "Confirmo que procede mantener la adjudicación inicial como referencia del 20 %", "si_no", False)],
            texto="Adjudicación inicial: " + estado["importe_inicial"] + " €. Importe actualizado según movimientos: "
                  + estado["importe_actualizado"] + " €. El control no recalcula revisiones históricas ni trata como nueva "
                  "adjudicación una modificación de mediciones a precios iniciales. Si hay unidades nuevas, utilice el flujo manual.")
        if respuesta is None:
            return
        contexto_modificado = _contexto_modificado(respuesta, contrato, movimientos)
    n = int(d["certificacion"])
    if not 1 <= n <= len(registros):
        raise api.ErrorComplemento("Certificación no válida.")
    reparto_original = None
    abonos_revision = None
    base_registros = registros
    abonos = _abonos_cuenta(p.ajustes,contrato,registros)
    if _abonos_relevantes(abonos,n):
        if separado or modificaciones or d.get("sin_demora") is not True:
            raise api.ErrorComplemento("La revisión con abonos revisables admite inicialmente contrato sin modificaciones, ámbito único y sin demora.")
        # Las revisiones previas del mismo contrato no pueden haber computado otra base.
        _comprobar_abonos_revision(movimientos,abonos,registros,exigir=True)
        previo = next((x["revision"]["control_ordinario"]["abonos_revision"] for x in reversed(_revisiones_activas(movimientos))
                       if x["revision"].get("control_ordinario",{}).get("abonos_revision")),None)
        datos_abonos = ctx.pedir_datos("Revisión sobre líquido con abonos revisables",[
            api.Dato("referencia","Referencia del detalle de abonos y criterio del expediente","texto",previo["referencia"] if previo else ""),
            api.Dato("confirmado","Confirmo criterio de importe líquido, todos los acopios sin riesgo de deterioro y vínculo a sus relaciones valoradas","si_no",False)],
            texto="Anexo XI RGLCAP: sumar abonos revisables y restar reintegros revisables. El criterio documentado computa ese líquido para el primer 20 %. Se excluyen operaciones recuperables. No admite abonos independientes sin certificación ni períodos que atraviesen el plazo mínimo.")
        if datos_abonos is None:
            return
        abonos_revision = _contexto_abonos_revision(datos_abonos,abonos,registros,n)
        base_registros = _registros_netos_abonos(abonos_revision,registros,n)
    if separado:
        reparto_original = _pedir_reparto_original(ctx, contrato, registros, movimientos, n)
        if reparto_original is None:
            return
        base_registros = _registros_originales({"reparto_original":reparto_original}, contrato, registros, movimientos, n)
    reg = registros[n-1][0]
    inicio, fin = _fecha_cert(reg["desde"]), _fecha_cert(reg["hasta"])
    if d["regimen"] in ("LCSP: un año", "LCSP: dos años"):
        limite = _anadir_meses(_fecha_cert(d["formalizacion"]), 12 if d["regimen"] == "LCSP: un año" else 24)
        if inicio < limite or inicio.strftime("%Y-%m") != fin.strftime("%Y-%m"):
            if abonos_revision:
                raise api.ErrorComplemento("Revisión con abonos: el período seleccionado debe ser de un mes posterior al plazo mínimo.")
            # Reutilizar el desglose documentado del mismo período si existe.
            previo = next((x["revision"]["control_ordinario"] for x in
                _movimientos_cert(p.ajustes, contrato, registros)
                if x["tipo"] == "revision" and x["certificacion"] == n
                and x["revision"].get("control_ordinario", {}).get("desglose")), None)
            filas = _meses_periodo_revision(inicio, fin)
            datos_desglose = ctx.pedir_datos("Desglose documentado de ejecución", [
                api.Dato("referencia_desglose", "Referencia de mediciones o relación valorada", "texto",
                         previo["referencia_desglose"] if previo else ""),
                api.Dato("desglose", "Importes sin IVA por mes y tramo temporal", "tabla",
                         previo["desglose"] if previo else [dict(mes=m, antes=0, despues=0) for m in filas],
                         columnas=[
                             api.Dato("mes", "Mes AAAA-MM", "texto"),
                             api.Dato("antes", "Antes de fecha mínima (€)", "numero", 0, decimales=2),
                             api.Dato("despues", "Desde fecha mínima (€)", "numero", 0, decimales=2)]),
                api.Dato("desglose_confirmado", "Confirmo que son importes de ejecución documentados, no prorrateos por días", "si_no", False)],
                texto=f"Fecha mínima: {limite.isoformat()}. El total de todos los meses debe coincidir con la base sin IVA "
                      f"objeto de revisión ({base_registros[n-1][2][5]} €). Introduzca el importe de cada tramo, incluso si es cero.")
            if datos_desglose is None:
                return
            d = {**d, **datos_desglose}
    control = _control_revision_ordinaria(d, base_registros[n-1], contrato, base_registros)
    mes = _mes_revision(d["mes"])
    codigo = d["formula"].split(" — ",1)[0]
    f = catalogo[codigo]
    formula_pliego = None
    if d.get("personalizar_formula") is True:
        formula_pliego = _pedir_formula_pliego(ctx,codigo,f,movimientos,None)
        if formula_pliego is None:
            return
        f = _formula_control_pliego({"formula":codigo,"formula_pliego":formula_pliego})
    calendario = None
    demora = d.get("sin_demora") is False
    if d.get("fecha_calculo_boe"):
        base,actual,previsto,calendario = _fuentes_boe_historicas(ctx,f,control["mes_base"],mes,
            d["fecha_calculo_boe"],d.get("mes_previsto") if demora else None,
            d.get("provisional") is True,extension=_leer_extension_boe(p.ajustes))
        html_base = html_mes = html_previsto = _json_cert(calendario)
        id_base = id_mes = "BOE histórico"
        id_previsto = "BOE histórico" if demora else ""
        plantas = []
    else:
        id_base, id_mes = d["orden_base"].strip(), d["orden_mes"].strip()
        id_previsto = d.get("orden_previsto", "").strip()
        demora = d.get("sin_demora") is False
        serie = _leer_ine(ctx) if not id_base or not id_mes or (demora and not id_previsto) else None
        html_base = _leer_boe(ctx, id_base) if id_base else serie
        html_mes = html_base if id_base == id_mes else (_leer_boe(ctx, id_mes) if id_mes else serie)
        base = _parsear_indices_boe(html_base) if id_base else _parsear_indices_ine(html_base)
        actual = _parsear_indices_boe(html_mes) if id_mes else _parsear_indices_ine(html_mes)
        html_previsto = (_leer_boe(ctx, id_previsto) if id_previsto else serie) if demora else None
        previsto = (_parsear_indices_boe(html_previsto) if id_previsto else _parsear_indices_ine(html_previsto)) if demora else None
        plantas = []
        if "O" in f["pesos"]:
            series = [(base, control["mes_base"]), (actual, mes)]
            if d.get("provisional") is True:
                series.extend((actual, m) for m in sorted({m for m,k in actual})
                               if control["mes_base"] <= m < mes
                               and all((m,k) in actual for k in set(f["pesos"]) - {"O"}))
            if demora:
                series.append((previsto, d["mes_previsto"]))
            for serie_ind, fecha_ind in series:
                if (fecha_ind,"O") not in serie_ind:
                    valor = _planta_publicada(fecha_ind)
                    if valor is not None:
                        indice, orden = valor
                        serie_ind[fecha_ind,"O"] = indice
                        plantas.append(orden)
    calculo, detalle = _resolver_indices_revision(f, d["formula"].split(" — ",1)[0],
        control["mes_base"], mes, d["revisable"], base, actual,
        mes_previsto=d.get("mes_previsto") if demora else None, previsto=previsto,
        permitir_provisional=d.get("provisional") is True)
    situacion = "Provisional" if detalle["mes_indices_real"] != mes else "Definitiva"
    if situacion == "Provisional" and not ctx.preguntar(
            "No constan todos los índices del mes real. Se usará el último mes completo anterior "
            + detalle["mes_indices_real"] + ". Confirme que son los últimos índices publicados "
            "en la fecha de cálculo, conforme al art. 106 RGLCAP. ¿Continuar?"):
        return
    fuente = (id_base or "INE 77209") + " / " + (id_mes or "INE 77209")
    if demora:
        fuente += " / previsto: " + (id_previsto or "INE 77209")
    if plantas:
        fuente += " / O: " + ", ".join(sorted(set(plantas)))
    control = {**control, "formalizacion": d["formalizacion"], "fin_ofertas": d["fin_ofertas"],
               "formula": d["formula"].split(" — ",1)[0], "pliego": True, "expediente": True,
               **({"formula_pliego":formula_pliego} if formula_pliego is not None else {}),
               **({"inicio_expediente": d["inicio_expediente"]} if d.get("inicio_expediente") else {}),
               "sin_demora": not demora, "regimen_confirmado": True,
               "indices_aplicados": detalle, "provisional_confirmado": situacion == "Provisional",
               **({"demora_documentada": True, "mes_previsto": d["mes_previsto"],
                   "sha_previsto": hashlib.sha256(html_previsto.encode("utf-8")).hexdigest()} if demora else {}),
               **({"contexto_modificado": contexto_modificado} if contexto_modificado is not None else {}),
               **({"reparto_original": reparto_original} if reparto_original is not None else {}),
               **({"abonos_revision": abonos_revision} if abonos_revision is not None else {}),
               **({"calendario_boe":calendario} if calendario is not None else {}),
               "sha_base": hashlib.sha256(html_base.encode("utf-8")).hexdigest(),
               "sha_mes": hashlib.sha256(html_mes.encode("utf-8")).hexdigest()}
    r = ctx.pedir_datos("Confirmación documental de revisión BOE", [
        api.Dato("reconocido_base","Importe total reconocido sin IVA (€)","numero",float(calculo["calculado"]),minimo=-1e12,maximo=1e12),
        api.Dato("reconocido_iva","IVA reconocido (€)","numero",0,minimo=-1e12,maximo=1e12),
        *_campos_documento_mov()], texto=f"Control ordinario superado según datos declarados. Kt = {calculo['kt']}. "
        f"Revisión {situacion.lower()}: {calculo['calculado']} €. Fuentes: {fuente}.")
    if r is not None:
        _guardar_movimiento(ctx,p,"revision",{**r,"certificacion":n,"revision":{
            **calculo,**r,"situacion":situacion,"fuente_indices":fuente,"control_ordinario":control}})


# RD 1359/2011 anexo II, apartados 1 a 8 (obras).
# Coeficientes exactos en centésimas; descripciones abreviadas de las tipologías.
_CATALOGO_OBRAS = """111|Hormigón armado y pretensado|35 A1 B5 C12 E9 F1 M1 P3 Q1 R8 S23 T1
121|Iluminación de carreteras|30 A3 C4 E6 F9 P3 R3 S18 T2 U22
131|Instalaciones en túneles|24 B1 C4 E2 F3 P3 Q1 R2 S30 T25 U5
141|Construcción de firmes bituminosos|39 A1 B5 C9 E11 M1 O1 P2 Q1 R12 S17 U1
151|Rehabilitación de firmes: betún medio, sin barreras|29 B33 C5 E14 F1 P1 Q1 R15 S1
152|Rehabilitación de firmes: betún alto, sin barreras|24 B40 C7 E14 Q1 R14
153|Rehabilitación de firmes: betún muy alto, sin barreras|20 B48 C7 E9 P1 R15
154|Rehabilitación de firmes: betún medio, con barreras|24 B24 C7 E12 F1 P3 Q2 R12 S14 U1
155|Rehabilitación de firmes: betún alto, con barreras|30 B34 C4 E13 Q2 R15 S2
156|Rehabilitación de firmes: betún muy alto, con barreras|24 B41 C6 E9 P1 Q2 R13 S3 V1
161|Señalización horizontal|44 E14 Q33 S1 V8
171|Señalización vertical y balizamiento|29 A4 C2 E2 P12 R1 S50
172|Barreras de seguridad metálicas|19 C2 E3 P2 R1 S73
181|Túneles con tuneladora|49 B1 C8 E16 P2 Q2 R7 S12 T2 U1
211|Electrificación ferroviaria, catenaria|25 A7 C1 E2 F1 L1 R1 S31 T4 U27
221|Estación ferroviaria de estructura metálica|24 A2 B1 C6 E6 F2 L2 P2 Q2 R4 S25 T19 U1 V4
222|Estación ferroviaria de estructura mixta|33 A7 B1 C5 E4 F1 L1 P4 R15 S18 T4 U5 V2
231|Vía sobre balasto sin aportación de materiales|69 B2 C1 E20 R4 S4
232|Vía sobre balasto con aportación de materiales|17 C8 E6 P1 R23 S45
233|Vía en placa sin aportación de materiales|39 B6 C23 E2 P3 R11 S15 U1
234|Vía en placa con aportación de materiales|26 B4 C22 E1 P2 R11 S34
235|Bases de montaje de vía|31 A2 C5 E8 F1 M1 P2 R15 S25 T2 U8
241|Plataformas ferroviarias con túneles y viaductos|40 A1 C10 E12 M1 P2 Q1 R9 S23 X1
242|Plataformas ferroviarias: hormigón armado|42 B1 C9 E10 M1 P2 R5 S30
243|Plataformas ferroviarias: hormigón pretensado|37 B1 C11 E10 M1 P2 R10 S28
244|Plataformas ferroviarias: túneles|47 C11 E11 M1 P3 Q1 R6 S17 X3
245|Plataformas ferroviarias sin elementos singulares|34 B1 C11 E15 M1 P2 R22 S13 X1
246|Plataforma y vía|32 B1 C8 E8 M1 O1 P2 R18 S28 T1
251|Señalización y telecomunicaciones|34 A3 C2 E2 P1 R1 S8 T35 U14
261|Subestaciones eléctricas con equipamiento|25 A1 C2 E4 P1 R2 S7 T27 U31
262|Subestaciones eléctricas sin equipamiento|37 C3 E6 F1 P1 R3 S11 T22 U16
263|Telemando de energía ferroviario: media distancia|24 S3 T51 U22
264|Telemando de energía ferroviario: gran distancia|56 P1 S6 T31 U6
271|Telecomunicaciones móviles: obra civil|32 A4 C4 E3 P1 R2 S22 T31 U1
272|Telecomunicaciones móviles: instalaciones|76 T24
273|Telecomunicaciones fijas y protección civil|30 A1 C1 E2 P1 R1 S6 T57 U1
281|Control de tráfico: seguridad y comunicaciones|25 A4 C3 E2 F1 P2 R2 S10 T44 U7
282|Control de tráfico: afecciones|30 A2 C2 E1 P3 R1 S4 T36 U21
311|Diques en talud: escollera|43 C4 E16 P2 R29 S6
312|Diques en talud: bloques de hormigón|28 C21 E13 R37 S1
321|Diques verticales|29 C19 E7 R30 S15
331|Dragado en roca|79 E21
332|Dragado sin roca|88 E12
341|Edificación marina con predominio de acero|32 A3 B1 C5 E2 F2 L1 M3 P2 Q1 R5 S26 T5 U2 V10
351|Rellenos portuarios con suministro externo|35 E34 P7 R24
352|Rellenos portuarios sin suministro externo|44 E33 X23
361|Muelles de gravedad|39 C8 E13 P1 R27 S12
362|Muelles de pilotes|51 B1 C6 E12 P1 R10 S19
363|Muelles de tablestacas|33 C3 E10 P3 Q3 R3 S45
371|Pavimentos de hormigón sin armar|33 C18 E15 F1 M1 P1 Q2 R20 S7 T1 U1
381|Urbanización y viales portuarios|39 B4 C11 E8 F1 L1 M1 O1 P5 R10 S16 T1 U2
382|Urbanización y viales urbanos|32 B3 C12 E2 F8 M9 O3 P3 R14 S12 T1 U1
411|Centrales eléctricas aeroportuarias|16 A7 C3 E1 F1 P1 R2 S13 T45 U11
421|Pistas y calles de rodadura: terreno ondulado|38 A1 B7 C9 E23 F3 O2 P1 R7 S6 T2 U1
422|Pistas y calles de rodadura: terreno llano|33 B3 C3 E27 F1 P5 Q1 R22 S4 U1
431|Estacionamiento de aeronaves|42 B7 C13 E13 P1 Q2 R10 S7 T3 U2
441|Recrecido de pistas y calles de rodadura|42 B15 C3 E16 O1 P3 Q7 R7 S3 T2 U1
451|Terminales aeroportuarias|32 A8 B1 C7 E2 F1 M1 P3 Q1 R6 S26 T6 U4 V2
461|Torres de control en ambiente normal|34 A2 C5 E2 F3 L2 M2 O1 P2 Q3 R4 S28 T7 U2 V3
462|Torres de control en ambiente marino|29 A1 B1 C7 E3 F2 L1 M4 P13 Q1 R10 S18 T4 U5 V1
511|Encauzamientos y restauración fluvial|57 B1 C6 E5 M1 O5 P5 R12 S8
521|Presas de materiales sueltos y escollera|57 C6 E13 O2 R13 S8 X1
522|Presas y canales con mucho hormigón|46 B3 C14 E9 O2 R15 S10 T1
531|Automatismos: acero, electrónica y cemento|26 C7 E2 M3 P2 R5 S42 T13
541|Regadíos y conducciones plásticas|51 C5 E8 P15 R6 S14 T1
551|Control electrónico y automatización|52 C5 E3 R6 S10 T23 U1
561|Abastecimiento y saneamiento|46 C10 E5 P2 R8 S28 T1
611|Dragados para aporte de arena|84 E9 S7
621|Playas con espigones de bloques|46 C26 E9 R19
622|Playas con espigones de escollera|60 E15 R25
631|Paseos marítimos sin madera|44 C14 E4 F5 L3 O3 P3 R15 S8 U1
632|Paseos marítimos con madera|56 C7 E3 F4 M19 R8 S3
641|Acondicionamiento litoral y senderos|54 C6 E3 L1 M13 O1 R16 S6
711|Repoblación forestal|76 E4 O11 P9
721|Obras forestales con madera y acero|66 E3 M10 O7 P5 S9
811|Edificación general|42 A4 B1 C8 E1 F2 L3 M8 P4 Q1 R6 S15 T2 U2 V1
812|Edificación general con instalaciones|42 A4 B1 C8 E1 F2 L3 M4 P4 Q1 R6 S15 T6 U2 V1
813|Edificación general con vidrio|41 A4 B1 C8 E1 F2 L3 M8 P4 Q1 R6 S10 T2 U2 V7
821|Edificación con metales e instalaciones; oficinas|42 A8 B1 C5 E1 F2 L1 M4 P3 Q1 R3 S18 T8 U1 V2
831|Restauración de edificios|57 B1 C5 E1 F3 L2 M2 P2 Q1 R8 S11 T4 U1 V2
832|Restauración de edificios con madera|52 B1 C2 E1 F3 L2 M10 P2 Q1 R8 S11 T4 U1 V2"""


def _catalogo_obras_boe():
    resultado = {}
    for linea in _CATALOGO_OBRAS.splitlines():
        n, titulo, coeficientes = linea.split("|")
        fijo, *pesos = coeficientes.split()
        valores = {x[0]: Decimal(x[1:]) / 100 for x in pesos}
        constante = Decimal(fijo) / 100
        if n in resultado or len(valores) != len(pesos) or not set(valores) <= _MATERIALES or sum(valores.values(), constante) != 1:
            raise api.ErrorComplemento("Catálogo de fórmulas inconsistente: " + n)
        resultado[n] = dict(titulo=titulo, fijo=str(constante), pesos={k:str(v) for k,v in valores.items()})
    return resultado


# INE, tabla oficial de materiales generales en base diciembre 2011.
_INE_CSV = "https://www.ine.es/jaxiT3/files/t/es/csv_bdsc/77209.csv"
_NOMBRES_MATERIALES = dict(zip("ABCEFLMOPQRSTUVX", (
    "Aluminio", "Materiales bituminosos", "Cemento", "Energía",
    "Focos y luminarias", "Materiales cerámicos", "Madera", "Plantas",
    "Productos plásticos", "Productos químicos", "Áridos y rocas",
    "Materiales siderúrgicos", "Materiales electrónicos", "Cobre", "Vidrio",
    "Materiales explosivos")))


def _normalizar_material(s):
    return "".join(x for x in unicodedata.normalize("NFD", s.strip().casefold())
                   if not unicodedata.combining(x))


def _parsear_indices_ine(contenido):
    equivalencias = {_normalizar_material(v):k for k,v in _NOMBRES_MATERIALES.items()}
    lector = csv.DictReader(io.StringIO(contenido.lstrip("\ufeff")), delimiter=";")
    if set(lector.fieldnames or []) != {"Materiales", "Periodo", "Total"}:
        raise api.ErrorComplemento("CSV INE no reconocido (se requiere la tabla 77209 en base dic-2011).")
    resultado = {}
    for fila in lector:
        codigo = equivalencias.get(_normalizar_material(fila.get("Materiales") or ""))
        mes = (fila.get("Periodo") or "").replace("M", "-")
        if not codigo:
            continue
        _mes_revision(mes)
        bruto = (fila.get("Total") or "").strip()
        if bruto in ("", "..", "...", "."):
            continue
        try:
            v = Decimal(bruto.replace(".", "").replace(",", "."))
        except InvalidOperation:
            raise api.ErrorComplemento("Valor de índice INE no válido.") from None
        if not v.is_finite() or v <= 0:
            raise api.ErrorComplemento("Valor de índice INE no positivo.")
        clave = mes, codigo
        if clave in resultado and resultado[clave] != v:
            raise api.ErrorComplemento("Índice INE duplicado e incompatible.")
        resultado[clave] = v
    if not resultado:
        raise api.ErrorComplemento("No se reconocen índices en el CSV del INE.")
    return resultado


def _leer_ine(ctx):
    try:
        with urlopen(_INE_CSV, timeout=15) as respuesta:
            datos = respuesta.read(8_000_001)
        if len(datos) > 8_000_000:
            raise ValueError()
        contenido = datos.decode("utf-8-sig")
        _parsear_indices_ine(contenido)
        return contenido
    except (OSError, ValueError, api.ErrorComplemento):
        if not ctx.preguntar("No se pudo consultar la tabla INE 77209. ¿Importar el CSV oficial guardado en el equipo?"):
            raise api.ErrorComplemento("Consulta de índices cancelada.") from None
        ruta = ctx.pedir_archivo(("csv",))
        if not ruta:
            raise api.ErrorComplemento("Importación cancelada.")
        try:
            with open(ruta, "rb") as archivo:
                datos = archivo.read(8_000_001)
            if len(datos) > 8_000_000:
                raise ValueError()
            contenido = datos.decode("utf-8-sig")
        except (OSError, ValueError):
            raise api.ErrorComplemento("CSV INE no válido.") from None
        _parsear_indices_ine(contenido)
        return contenido


# Serie O publicada expresamente por Orden HAC/351/2026 y órdenes trimestrales
# posteriores. Cada tramo reproduce los meses publicados, no extrapola.
def _planta_publicada(mes):
    tramos = (
        ("2011-12","2011-12","100.000","BOE-A-2026-8464"),
        ("2012-01","2014-12","103.147","BOE-A-2026-8464"),
        ("2015-01","2018-04","113.489","BOE-A-2026-8464"),
        ("2018-05","2022-04","113.787","BOE-A-2026-8464"),
        ("2022-05","2023-04","140.372","BOE-A-2026-8464"),
        ("2023-05","2024-04","143.293","BOE-A-2026-8464"),
        ("2024-05","2025-03","153.685","BOE-A-2026-8464"),
        ("2025-04","2025-04","153.685","BOE-A-2026-9676"),
        ("2025-05","2025-06","160.790","BOE-A-2026-9676"),
        ("2025-07","2025-09","160.790","BOE-A-2026-13351"),
        ("2025-10","2025-12","160.790","BOE-A-2026-15367"),
        ("2026-01","2026-03","160.790","BOE-A-2026-19466"),
    )
    for inicio, fin, valor, orden in tramos:
        if inicio <= mes <= fin:
            return Decimal(valor), orden
    return None


def catalogo_formulas_revision(p):
    familias = dict(zip("12345678", ("Carreteras", "Ferrocarriles", "Puertos",
                    "Aeropuertos", "Hidráulicas", "Costas", "Forestales", "Edificación")))
    filas = []
    for n, f in _catalogo_obras_boe().items():
        expresion = " + ".join(v.replace(".",",") + " " + k + "t/" + k + "0"
                               for k,v in f["pesos"].items())
        expresion += " + " + f["fijo"].replace(".",",")
        filas.append([n, familias[n[0]], f["titulo"], expresion])
    return api.Documento("Catálogo español de fórmulas-tipo de revisión", [
        api.Parrafo("RD 1359/2011, anexo II, apartados 1 a 8. 81 fórmulas de obras. "
                    "Tipologías abreviadas; seleccione la fórmula prevista en el pliego."),
        api.Parrafo("Fuente: https://www.boe.es/eli/es/rd/2011/10/07/1359/con"),
        api.Tabla([api.Columna("Código",7),api.Columna("Familia",15),
                   api.Columna("Tipología",28),api.Columna("Kt",50)],filas),
        api.Parrafo("t: mes de ejecución; 0: mes de referencia conforme al régimen aplicable. "
                    "La fórmula no implica por sí sola el derecho a revisión.")], horizontal=True)


# Art. 104 LCSP: comparar coeficientes completos, nunca mínimos por material.
# Art. 106 RGLCAP: último mes completo publicado, sin interpolación.
def _resolver_indices_revision(f, codigo, mes_base, mes, revisable, base, actual,
                              *, mes_previsto=None, previsto=None, permitir_provisional=False):
    codigos = set(f["pesos"])
    if any((mes_base, k) not in base for k in codigos):
        raise api.ErrorComplemento("Faltan índices del mes base; no se sustituyen.")
    fecha_real = mes
    if any((mes, k) not in actual for k in codigos):
        if not permitir_provisional:
            raise api.ErrorComplemento("Faltan índices del mes real. Puede autorizar una revisión provisional.")
        meses = sorted({m for m, k in actual if mes_base <= m < mes}, reverse=True)
        fecha_real = next((m for m in meses if all((m, k) in actual for k in codigos)), None)
        if fecha_real is None:
            raise api.ErrorComplemento("No existe un mes anterior con todos los índices necesarios.")
    if mes_previsto is not None and (mes_previsto < mes_base or mes_previsto >= mes or
            previsto is None or any((mes_previsto,k) not in previsto for k in codigos)):
        raise api.ErrorComplemento("Faltan índices definitivos del mes previsto o la fecha no es válida.")
    def calcular(serie, fecha):
        indices = [dict(codigo=k,peso=v,i0=str(base[mes_base,k]),it=str(serie[fecha,k]))
                   for k,v in f["pesos"].items()]
        return _calcular_revision(dict(formula=_referencia_formula(f,codigo), mes_base=mes_base,
                        mes=mes, fijo=f["fijo"], indices=indices, revisable=revisable))
    real = calcular(actual, fecha_real)
    detalle = dict(mes_indices_real=fecha_real, kt_real=real["kt"], indices_reales=real["indices"])
    if mes_previsto is None:
        return real, detalle
    programado = calcular(previsto, mes_previsto)
    detalle.update(kt_previsto=programado["kt"], indices_previstos=programado["indices"])
    elegido = programado if _decimal_cert(programado["kt"]) < _decimal_cert(real["kt"]) else real
    return elegido, detalle


def _comprobar_indices_aplicados(calculo, control, situacion):
    d = control["indices_aplicados"]
    if not isinstance(d, dict):
        raise api.ErrorComplemento("Detalle de índices no válido.")
    mes = _mes_revision(d.get("mes_indices_real"))
    if not calculo["mes_base"] <= mes <= calculo["mes"]:
        raise api.ErrorComplemento("Mes de índices fuera del intervalo.")
    if (situacion == "Provisional") != (mes < calculo["mes"]):
        raise api.ErrorComplemento("La situación provisional no coincide con el mes de índices.")
    if situacion == "Provisional" and control.get("provisional_confirmado") is not True:
        raise api.ErrorComplemento("Falta confirmar los últimos índices publicados.")
    real = _calcular_revision({**calculo,"indices":d.get("indices_reales")})
    if _firma_revision(real) != _firma_revision(calculo) or real["kt"] != d.get("kt_real"):
        raise api.ErrorComplemento("Coeficiente real no conciliado.")
    elegido = real
    if control.get("sin_demora") is False:
        previsto = _mes_revision(control.get("mes_previsto"))
        if (control.get("demora_documentada") is not True or not calculo["mes_base"] <= previsto < calculo["mes"]
                or not re.fullmatch(r"[a-f0-9]{64}", str(control.get("sha_previsto", "")))):
            raise api.ErrorComplemento("Falta acreditar los índices del mes previsto.")
        programado = _calcular_revision({**calculo,"indices":d.get("indices_previstos")})
        if _firma_revision(programado) != _firma_revision(calculo) or programado["kt"] != d.get("kt_previsto"):
            raise api.ErrorComplemento("Coeficiente previsto no conciliado.")
        if _decimal_cert(programado["kt"]) < _decimal_cert(real["kt"]):
            elegido = programado
    elif control.get("sin_demora") is not True:
        raise api.ErrorComplemento("Situación de demora no definida.")
    if elegido["indices"] != calculo["indices"] or elegido["kt"] != calculo["kt"]:
        raise api.ErrorComplemento("El coeficiente aplicado no concilia con el régimen declarado.")
    if control.get("calendario_boe") is not None:
        _validar_calendario_boe(calculo,control)


def _meses_periodo_revision(inicio, fin):
    meses = []
    actual = inicio.replace(day=1)
    while actual <= fin:
        meses.append(actual.strftime("%Y-%m"))
        if len(meses) > 36:
            raise api.ErrorComplemento("El desglose automático admite un máximo de 36 meses por certificación.")
        actual = _anadir_meses(actual, 1)
    return meses


def _desglose_revision_periodo(datos, inicio, fin, limite, total):
    meses = _meses_periodo_revision(inicio, fin)
    if not isinstance(datos, list) or len(datos) != len(meses):
        raise api.ErrorComplemento("Debe desglosar todos los meses del período, incluso los de importe cero.")
    vistos = {}
    for fila in datos:
        if not isinstance(fila, dict):
            raise api.ErrorComplemento("Fila de desglose no válida.")
        mes = _mes_revision(fila.get("mes"))
        if mes not in meses or mes in vistos:
            raise api.ErrorComplemento("Mes de desglose repetido o ajeno al período.")
        antes, despues = _importe_mov(fila.get("antes")), _importe_mov(fila.get("despues"))
        if antes < 0 or despues < 0:
            raise api.ErrorComplemento("El desglose ordinario no admite importes negativos.")
        inicio_mes = max(inicio, _fecha_cert(mes + "-01"))
        fin_mes = min(fin, _anadir_meses(_fecha_cert(mes + "-01"), 1) - timedelta(days=1))
        if (fin_mes < limite and despues) or (inicio_mes >= limite and antes):
            raise api.ErrorComplemento("El desglose atribuye ejecución a un tramo temporal inexistente.")
        vistos[mes] = dict(mes=mes, antes=str(antes), despues=str(despues))
    if sum((_decimal_cert(x["antes"])+_decimal_cert(x["despues"]) for x in vistos.values()), Decimal(0)) != total:
        raise api.ErrorComplemento("La suma del desglose no coincide con la certificación original sin IVA.")
    return [vistos[m] for m in meses]


def _validar_coherencia_desglose(revision, previos, cert):
    control = revision.get("control_ordinario", {})
    nuevo = control.get("desglose")
    anteriores = [x for x in previos if x["tipo"] == "revision" and x["certificacion"] == cert]
    revertidos = {x["anula"] for x in anteriores if x["anula"]}
    activos = [x for x in anteriores if not x["anula"] and x["numero"] not in revertidos]
    for x in activos:
        if _ambito_revision(x["revision"]) != _ambito_revision(revision):
            continue
        previo = x["revision"].get("control_ordinario", {})
        if control.get("abonos_revision") != previo.get("abonos_revision"):
            raise api.ErrorComplemento("Conserve el desglose de abonos y reintegros; revierta antes la revisión incompatible.")
        if bool(control.get("reparto_original")) != bool(previo.get("reparto_original")):
            raise api.ErrorComplemento("No se puede cambiar de revisión global a separada sin revertir la revisión anterior.")
        viejo = previo.get("desglose")
        if nuevo is None and viejo is None:
            continue
        if nuevo is None or viejo is None or nuevo != viejo or any(
                control.get(k) != previo.get(k) for k in ("regimen", "formalizacion", "fin_ofertas",
                "inicio_expediente", "mes_base", "limite", "formula", "referencia_desglose")):
            raise api.ErrorComplemento("Las revisiones de una certificación mixta deben conservar el mismo desglose y régimen. "
                                      "Revierta antes los movimientos incompatibles.")


# Interpretación de la Secretaría Técnica de la JCCP de Cataluña, 11/05/2023:
# en modificaciones de unidades existentes se conserva el precio inicial como
# referencia del 20 %. Nuevas unidades requieren un ámbito de cálculo propio.
def _estado_modificaciones(contrato, movimientos):
    mods = [{k:x[k] for k in ("numero", "fecha", "referencia", "base", "anula")}
            for x in movimientos if x["tipo"] == "modificacion"]
    inicial = _decimal_cert(contrato[_CONTRATO_IMPORTE])
    neto = sum((_decimal_cert(x["base"]) for x in mods), Decimal(0))
    return dict(importe_inicial=str(_red_cert(inicial)), modificaciones_netas=str(_red_cert(neto)),
                importe_actualizado=str(_red_cert(inicial+neto)), movimientos=mods)


def _contexto_modificado(datos, contrato, movimientos):
    if not isinstance(datos, dict) or not all(datos.get(k) is True for k in
            ("unidades_existentes", "sin_unidades_nuevas", "criterio_precio_inicial")):
        raise api.ErrorComplemento("Solo se automatizan modificaciones de unidades existentes a precios iniciales, con criterio documentado.")
    if any(x["tipo"] == "rectificacion" for x in movimientos):
        raise api.ErrorComplemento("Hay rectificaciones económicas: requiere comprobación individual de la ejecución.")
    estado = _estado_modificaciones(contrato, movimientos)
    if not estado["movimientos"]:
        raise api.ErrorComplemento("No existen modificaciones registradas.")
    referencia = _texto_mov(datos.get("referencia_modificaciones"), "Referencia justificativa de modificaciones", 160)
    return dict(**estado, referencia_modificaciones=referencia, unidades_existentes=True,
                sin_unidades_nuevas=True, criterio_precio_inicial=True)


def _validar_contexto_modificado(control, contrato, previos):
    if any(x["tipo"] == "rectificacion" for x in previos):
        raise api.ErrorComplemento("El control automático no abarca contratos rectificados.")
    if control.get("reparto_original") is not None:
        if control.get("contexto_modificado") is not None:
            raise api.ErrorComplemento("No se pueden combinar los dos contextos de modificación.")
        return
    if _unidades_revision_activas(previos) or _repartos_originales_activos(previos):
        raise api.ErrorComplemento("El contrato incluye unidades nuevas: la revisión ordinaria automática global no puede mezclar sus bases.")
    mods = [x for x in previos if x["tipo"] == "modificacion"]
    contexto = control.get("contexto_modificado")
    if not mods:
        if contexto is not None:
            raise api.ErrorComplemento("Contexto de modificación sin movimientos registrados.")
        return
    esperado = _contexto_modificado(contexto, contrato, previos)
    if contexto != esperado:
        raise api.ErrorComplemento("El contexto de modificaciones no coincide con los movimientos registrados al calcular.")


# Ámbito independiente para cada unidad nueva a precio actualizado al modificado.
# No se confunde su ejecución con la del contrato original.
def _ambito_revision(revision):
    u = revision.get("control_nueva_unidad")
    if u is None:
        return None
    if not isinstance(u, dict) or type(u.get("modificacion")) is not int or u["modificacion"] < 1:
        raise api.ErrorComplemento("Identificador de modificación no válido.")
    codigo = _texto_mov(u.get("unidad"), "Código de unidad nueva", 80)
    return (u["modificacion"], codigo.casefold())


def _revisiones_activas(movimientos):
    revisiones = [x for x in movimientos if x["tipo"] == "revision"]
    anulados = {x["anula"] for x in revisiones if x["anula"]}
    return [x for x in revisiones if not x["anula"] and x["numero"] not in anulados]


def _unidades_revision_activas(movimientos):
    return [x for x in _revisiones_activas(movimientos)
            if _ambito_revision(x["revision"]) is not None]


def _bloquear_revision_solapada(previos, cert):
    if any(cert <= len(r["filas"]) and _decimal_cert(r["filas"][cert-1]["nuevas"]) > 0
           for r in _repartos_originales_activos(previos)):
        raise api.ErrorComplemento("La certificación tiene unidades nuevas en el reparto documentado; no admite revisión global.")
    if any(e["certificacion"] == cert and _decimal_cert(e["base"]) > 0
           for x in _unidades_revision_activas(previos)
           for e in x["revision"]["control_nueva_unidad"]["ejecucion"]):
        raise api.ErrorComplemento("La certificación contiene ejecución asignada a unidades nuevas. "
                                  "No se admite revisión global que pueda duplicarla.")


def _control_nueva_unidad(datos, registros, previos, cert, revisable, mes):
    from decimal import ROUND_FLOOR
    if type(cert) is not int or not 1 <= cert <= len(registros):
        raise api.ErrorComplemento("Certificación no válida.")
    ambito = _ambito_revision({"control_nueva_unidad":datos})
    mod, _ = ambito
    if mod > len(previos):
        raise api.ErrorComplemento("Modificación no registrada.")
    m = previos[mod - 1]
    if m["tipo"] != "modificacion" or m["anula"] or _decimal_cert(m["base"]) <= 0 or any(
            x["tipo"] == "modificacion" and x["anula"] == mod for x in previos):
        raise api.ErrorComplemento("Seleccione una modificación positiva vigente y no revertida.")
    if any(x["tipo"] == "rectificacion" for x in previos):
        raise api.ErrorComplemento("Las rectificaciones requieren comprobación individual de la ejecución.")
    if not all(datos.get(k) is True for k in ("precio_actualizado", "criterio_confirmado", "desglose_confirmado")):
        raise api.ErrorComplemento("Confirme precio nuevo fijado a la aprobación del modificado, régimen y desglose.")
    regimen = datos.get("regimen")
    if regimen not in ("LCSP: un año", "LCSP: dos años"):
        raise api.ErrorComplemento("Régimen no admitido para este control.")
    fecha = _fecha_cert(m["fecha"])
    limite = _anadir_meses(fecha, 12 if regimen == "LCSP: un año" else 24)
    referencia = _texto_mov(datos.get("referencia"), "Referencia justificativa de la unidad", 160)
    importe = _importe_mov(datos.get("importe_unidad"))
    if not 0 < importe <= _decimal_cert(m["base"]):
        raise api.ErrorComplemento("El importe aprobado de la unidad debe ser positivo y no superar el adicional registrado.")
    r, _, montos = registros[cert - 1]
    inicio, fin = _fecha_cert(r["desde"]), _fecha_cert(r["hasta"])
    if not inicio.strftime("%Y-%m") <= mes <= fin.strftime("%Y-%m"):
        raise api.ErrorComplemento("El mes de revisión no pertenece a la certificación de la unidad.")
    demora = datos.get("sin_demora") is False
    if demora:
        if datos.get("demora_documentada") is not True:
            raise api.ErrorComplemento("Debe acreditar el mes previsto de la unidad y la demora imputable.")
        previsto = _mes_revision(datos.get("mes_previsto"))
        if not fecha.strftime("%Y-%m") <= previsto < mes:
            raise api.ErrorComplemento("El mes previsto debe ser posterior o igual al mes base y anterior al real.")
    elif datos.get("sin_demora") is not True:
        raise api.ErrorComplemento("Declare la situación de demora de la unidad.")
    filas = datos.get("ejecucion")
    if not isinstance(filas, list) or len(filas) != cert or cert > 120:
        raise api.ErrorComplemento("Desglose todas las certificaciones desde la primera hasta la seleccionada (máximo 120).")
    ejec = {}
    for fila in filas:
        if not isinstance(fila, dict):
            raise api.ErrorComplemento("Fila de ejecución no válida.")
        n = fila.get("certificacion")
        if isinstance(n,str) and n.isascii() and n.isdecimal():
            n = int(n)
        if type(n) is not int or not 1 <= n <= cert or n in ejec:
            raise api.ErrorComplemento("Número de certificación repetido o inválido.")
        b = _importe_mov(fila.get("base"))
        reg, _, tot = registros[n-1]
        if b < 0 or b > max(Decimal(0),tot[5]) or (b and _fecha_cert(reg["desde"]) < fecha):
            raise api.ErrorComplemento("Ejecución de la unidad incompatible con las fechas o la base certificada.")
        ejec[n] = b
    if sum(ejec.values(),Decimal(0)) > importe:
        raise api.ErrorComplemento("La ejecución acumulada de la unidad supera su importe aprobado.")
    anterior = sum((b for n,b in ejec.items() if n < cert),Decimal(0))
    mixto = inicio < limite or inicio.strftime("%Y-%m") != fin.strftime("%Y-%m")
    detalle = {}
    if mixto:
        if datos.get("tramos_confirmados") is not True:
            raise api.ErrorComplemento("El período mixto de la unidad requiere desglose mensual y temporal documentado.")
        ref_tramos = _texto_mov(datos.get("referencia_tramos"),"Referencia del desglose de la unidad",160)
        tramos = _desglose_revision_periodo(datos.get("tramos_unidad"),inicio,fin,limite,ejec[cert])
        anterior_tramo = anterior
        for fila in tramos:
            antes, despues = _decimal_cert(fila["antes"]), _decimal_cert(fila["despues"])
            if fila["mes"] == mes:
                anterior_tramo += antes
                importe_tramo = despues
                break
            anterior_tramo += antes + despues
        detalle = dict(tramos_unidad=tramos,tramos_confirmados=True,referencia_tramos=ref_tramos,
                       anterior_tramo=str(_red_cert(anterior_tramo)),importe_tramo=str(_red_cert(importe_tramo)))
    else:
        if datos.get("tramos_unidad"):
            raise api.ErrorComplemento("No se precisa desglose temporal para un único mes posterior al plazo.")
        anterior_tramo, importe_tramo = anterior, ejec[cert]
    maximo = max(Decimal(0),min(importe_tramo, anterior_tramo + importe_tramo - importe*Decimal("0.20")))
    maximo = maximo.quantize(Decimal("0.01"),rounding=ROUND_FLOOR)
    if not 0 < _importe_mov(revisable) <= maximo:
        raise api.ErrorComplemento("La base supera el máximo revisable de la unidad tras excluir su primer 20 %.")
    # Unidades independientes: conservar importe, régimen y asignaciones ya conocidas.
    otros = {}
    for x in _unidades_revision_activas(previos):
        u = x["revision"]["control_nueva_unidad"]
        clave = _ambito_revision(x["revision"])
        if clave == ambito:
            if (u["importe_unidad"] != str(importe) or u["regimen"] != regimen
                    or u["referencia"] != referencia or u["unidad"] != datos["unidad"]):
                raise api.ErrorComplemento("La unidad debe conservar su identificación, importe, régimen y referencia.")
            if x["certificacion"] == cert and (u.get("tramos_unidad") != detalle.get("tramos_unidad")
                    or u.get("referencia_tramos") != detalle.get("referencia_tramos")):
                raise api.ErrorComplemento("No se puede alterar el desglose temporal histórico de la unidad.")
            if x["certificacion"] == cert and x["revision"]["mes"] == mes and (
                    u["sin_demora"] != (not demora) or u.get("mes_previsto") != (previsto if demora else None)):
                raise api.ErrorComplemento("Conserve la situación de demora y el mes previsto; revierta antes la revisión incompatible.")
            for e in u["ejecucion"]:
                n = e["certificacion"]
                if n <= cert and ejec[n] != _decimal_cert(e["base"]):
                    raise api.ErrorComplemento("No se puede alterar la ejecución histórica asignada a la unidad.")
        else:
            if clave[1] == ambito[1]:
                raise api.ErrorComplemento("El código de unidad ya está asignado a otra modificación activa.")
            if clave not in otros or len(u["ejecucion"]) > len(otros[clave]["ejecucion"]):
                otros[clave] = u
    total_aprobado = importe + sum((_decimal_cert(u["importe_unidad"]) for k,u in otros.items() if k[0] == mod),Decimal(0))
    if total_aprobado > _decimal_cert(m["base"]):
        raise api.ErrorComplemento("La suma de importes aprobados de las unidades supera la modificación.")
    for n,b in ejec.items():
        total = b + sum((_decimal_cert(u["ejecucion"][n-1]["base"]) for u in otros.values()
                         if n <= len(u["ejecucion"])),Decimal(0))
        if total > max(Decimal(0),registros[n-1][2][5]):
            raise api.ErrorComplemento("La ejecución asignada a varias unidades supera la certificación.")
        _validar_asignacion_nueva_en_reparto(previos, n, total)
        if b and any((x["certificacion"] == n or
                     (x["certificacion"] >= n and x["revision"].get("control_ordinario")))
                     and _ambito_revision(x["revision"]) is None
                     and not x["revision"].get("control_ordinario",{}).get("reparto_original")
                     for x in _revisiones_activas(previos)):
            raise api.ErrorComplemento("La certificación ya tiene una revisión global activa; reviértala antes de asignar unidades nuevas.")
    # Evitar contradicción con una revisión automática anterior que clasificó
    # esta misma modificación como exclusivamente unidades existentes.
    if any(x["revision"].get("control_ordinario",{}).get("contexto_modificado")
           and any(y["numero"] == mod for y in x["revision"]["control_ordinario"]["contexto_modificado"]["movimientos"])
           for x in _revisiones_activas(previos)):
        raise api.ErrorComplemento("La modificación ya fue declarada de unidades existentes en una revisión activa.")
    return dict(modificacion=mod, unidad=_texto_mov(datos["unidad"],"Código de unidad nueva",80),
                referencia=referencia, importe_unidad=str(importe), fecha_base=fecha.isoformat(),
                regimen=regimen, limite=limite.isoformat(), anterior=str(_red_cert(anterior)),maximo=str(maximo),
                ejecucion=[dict(certificacion=n,base=str(ejec[n])) for n in sorted(ejec)],
                precio_actualizado=True,criterio_confirmado=True,desglose_confirmado=True,sin_demora=not demora,
                **({"demora_documentada":True,"mes_previsto":previsto} if demora else {}),**detalle)


def _validar_nueva_unidad(revision, contrato, registros, previos, cert):
    u = revision["control_nueva_unidad"]
    esperado = _control_nueva_unidad(u, registros, previos, cert, revision["revisable"], revision["mes"])
    for k,v in esperado.items():
        if u.get(k) != v:
            raise api.ErrorComplemento("Control de la unidad nueva inconsistente.")
    f = _formula_control_pliego(u)
    if (f is None or revision["formula"] != _referencia_formula(f,u["formula"])
            or revision["mes_base"] != esperado["fecha_base"][:7]
            or _decimal_cert(f["fijo"]) != _decimal_cert(revision["fijo"])
            or {k:_decimal_cert(v) for k,v in f["pesos"].items()} !=
               {i["codigo"]:_decimal_cert(i["peso"]) for i in revision["indices"]}):
        raise api.ErrorComplemento("La fórmula o fecha base no coincide con la unidad nueva.")
    if not all(isinstance(u.get(k),str) and re.fullmatch(r"[a-f0-9]{64}",u[k]) for k in ("sha_base","sha_mes")):
        raise api.ErrorComplemento("Falta trazabilidad de índices de la unidad nueva.")
    for x in _unidades_revision_activas(previos):
        if _ambito_revision(x["revision"]) == _ambito_revision(revision) and _firma_revision(x["revision"]) != _firma_revision(revision):
            raise api.ErrorComplemento("La fórmula y sus índices base deben conservarse para la misma unidad.")
    _comprobar_indices_aplicados(revision,u,revision["situacion"])


def revision_unidades_nuevas(ctx):
    p = ctx.presupuesto
    contrato, registros = _contrato_y_registros(p.ajustes)
    movimientos = _movimientos_cert(p.ajustes,contrato,registros)
    mods = [x for x in movimientos if x["tipo"] == "modificacion" and not x["anula"]
            and _decimal_cert(x["base"]) > 0 and not any(y["tipo"] == "modificacion" and y["anula"] == x["numero"] for y in movimientos)]
    if not registros or not mods:
        raise api.ErrorComplemento("Se requieren certificaciones registradas y una modificación positiva vigente.")
    catalogo = _catalogo_obras_boe()
    opciones = [n + " — " + v["titulo"] for n,v in sorted(catalogo.items())]
    nums = [str(r["numero"]) for r,_,_ in registros]
    modificados = [str(x["numero"]) for x in mods]
    d = ctx.pedir_datos("Revisión separada de unidad nueva",[
        api.Dato("certificacion","Certificación de origen","opcion",nums[-1],opciones=nums),
        api.Dato("modificacion","Movimiento de modificación aprobado","opcion",modificados[-1],opciones=modificados),
        api.Dato("unidad","Código único de unidad nueva","texto",""),
        api.Dato("referencia","Referencia de aprobación, precio y criterio aplicable","texto",""),
        api.Dato("importe_unidad","Importe total aprobado de la unidad sin IVA (€)","numero",0),
        api.Dato("revisable","Base de la unidad con derecho a revisión (€)","numero",0),
        api.Dato("formula","Fórmula aplicable o plantilla de partida","opcion",opciones[0],opciones=opciones),
        api.Dato("personalizar_formula","Introducir fórmula específica del pliego de esta unidad","si_no",False),
        api.Dato("regimen","Régimen temporal confirmado","opcion","LCSP: un año",opciones=("LCSP: un año","LCSP: dos años")),
        api.Dato("precio_actualizado","Precio nuevo referido a la fecha de aprobación; coincide con la fecha del movimiento","si_no",False),
        api.Dato("criterio_confirmado","Consta derecho a revisión, fórmula y aplicación separada de plazo y 20 % en el expediente","si_no",False),
        api.Dato("sin_demora","Sin demora imputable de esta unidad","si_no",False),
        api.Dato("demora_documentada","Si hay demora, consta el mes previsto contractual de la unidad","si_no",False),
        api.Dato("mes_previsto","Mes previsto contractual (AAAA-MM)","texto",""),
        api.Dato("provisional","Permitir últimos índices publicados si falta el mes real","si_no",False),
        api.Dato("fecha_calculo_boe","Fecha histórica de cálculo (AAAA-MM-DD; opcional)","texto",""),
        api.Dato("orden_base","BOE-A de índices base (opcional)","texto",""),
        api.Dato("orden_mes","BOE-A de índices del mes real (opcional)","texto",""),
        api.Dato("orden_previsto","BOE-A de índices del mes previsto (opcional)","texto","")],
        texto="Solo unidades nuevas de una modificación positiva y a precios de su aprobación. "
              "Criterio separado STS 167/2020, sujeto al expediente y al régimen aplicable. "
              "Admite períodos mixtos y demora de la totalidad del tramo mensual revisado, si se documentan. Excluye revisión global solapada.")
    if d is None:
        return
    cert = int(d["certificacion"])
    mod = int(d["modificacion"])
    if not 1 <= cert <= len(registros) or str(mod) not in modificados:
        raise api.ErrorComplemento("Certificación o modificación no válida.")
    d["unidad"] = _texto_mov(d["unidad"],"Código de unidad nueva",80)
    clave = (mod,d["unidad"].casefold())
    anteriores = [x["revision"]["control_nueva_unidad"] for x in _unidades_revision_activas(movimientos)
                  if _ambito_revision(x["revision"]) == clave]
    previo = max(anteriores,key=lambda u:len(u["ejecucion"])) if anteriores else None
    bases = {e["certificacion"]:e["base"] for e in previo["ejecucion"]} if previo else {}
    if cert > 120:
        raise api.ErrorComplemento("Máximo de 120 certificaciones por desglose de unidad.")
    desglose = ctx.pedir_datos("Ejecución acumulada de la unidad",[
        api.Dato("ejecucion","Importes sin IVA de la unidad por certificación","tabla",
            [dict(certificacion=n,base=bases.get(n,0)) for n in range(1,cert+1)],
            columnas=[api.Dato("certificacion","Certificación","entero",1,minimo=1,maximo=cert),
                      api.Dato("base","Ejecución de esta unidad (€)","numero",0,decimales=2)]),
        api.Dato("desglose_confirmado","Confirmo importes documentados y no solapados con otras unidades","si_no",False)])
    if desglose is None:
        return
    reg = registros[cert-1][0]
    inicio, fin = _fecha_cert(reg["desde"]), _fecha_cert(reg["hasta"])
    fecha = _fecha_cert(movimientos[mod-1]["fecha"])
    limite = _anadir_meses(fecha,12 if d["regimen"] == "LCSP: un año" else 24)
    mes = inicio.strftime("%Y-%m")
    datos_tramos = {}
    if inicio < limite or mes != fin.strftime("%Y-%m"):
        previo_tramos = next((x["revision"]["control_nueva_unidad"] for x in _unidades_revision_activas(movimientos)
                            if _ambito_revision(x["revision"]) == clave and x["certificacion"] == cert
                            and x["revision"]["control_nueva_unidad"].get("tramos_unidad")),None)
        meses = _meses_periodo_revision(inicio,fin)
        datos_tramos = ctx.pedir_datos("Desglose temporal de la unidad nueva",[
            api.Dato("mes","Mes de revisión","opcion",meses[-1],opciones=meses),
            api.Dato("referencia_tramos","Referencia de mediciones fechadas","texto",
                     previo_tramos["referencia_tramos"] if previo_tramos else ""),
            api.Dato("tramos_unidad","Importes de esta unidad por mes y tramo","tabla",
                     previo_tramos["tramos_unidad"] if previo_tramos else [dict(mes=m,antes=0,despues=0) for m in meses],
                     columnas=[api.Dato("mes","Mes AAAA-MM","texto"),api.Dato("antes","Antes del plazo (€)","numero",0,decimales=2),
                               api.Dato("despues","Desde el plazo (€)","numero",0,decimales=2)]),
            api.Dato("tramos_confirmados","Confirmo ejecución documentada, sin prorrateo por días","si_no",False)],
            texto="Fecha mínima propia: " + limite.isoformat() + ". Desglose toda la ejecución de esta unidad en la certificación seleccionada.")
        if datos_tramos is None:
            return
        mes = _mes_revision(datos_tramos["mes"])
    u = _control_nueva_unidad({**d,**desglose,**datos_tramos,"modificacion":mod},registros,movimientos,cert,d["revisable"],mes)
    if not ctx.preguntar("Consultar índices públicos del INE y BOE. No se envían datos de la obra. ¿Continuar?"):
        return
    codigo = d["formula"].split(" — ",1)[0]
    f = catalogo[codigo]
    if d.get("personalizar_formula") is True:
        formula_pliego = _pedir_formula_pliego(ctx,codigo,f,movimientos,clave)
        if formula_pliego is None:
            return
        u["formula_pliego"] = formula_pliego
        f = _formula_control_pliego({"formula":codigo,"formula_pliego":formula_pliego})
    mes_base = u["fecha_base"][:7]
    calendario = None
    demora = u["sin_demora"] is False
    if d.get("fecha_calculo_boe"):
        base,actual,previsto,calendario = _fuentes_boe_historicas(ctx,f,mes_base,mes,
            d["fecha_calculo_boe"],u.get("mes_previsto"),d.get("provisional") is True,
            extension=_leer_extension_boe(p.ajustes))
        html_base = html_mes = html_previsto = _json_cert(calendario)
        id_base = id_mes = "BOE histórico"
        id_previsto = "BOE histórico" if demora else ""
        plantas = []
        u["calendario_boe"] = calendario
    else:
        id_base,id_mes = d["orden_base"].strip(),d["orden_mes"].strip()
        demora = u["sin_demora"] is False
        id_previsto = d.get("orden_previsto","").strip()
        serie = _leer_ine(ctx) if not id_base or not id_mes or (demora and not id_previsto) else None
        html_base = _leer_boe(ctx,id_base) if id_base else serie
        html_mes = html_base if id_base == id_mes else (_leer_boe(ctx,id_mes) if id_mes else serie)
        base = _parsear_indices_boe(html_base) if id_base else _parsear_indices_ine(html_base)
        actual = _parsear_indices_boe(html_mes) if id_mes else _parsear_indices_ine(html_mes)
        html_previsto = (_leer_boe(ctx,id_previsto) if id_previsto else serie) if demora else None
        previsto = (_parsear_indices_boe(html_previsto) if id_previsto else _parsear_indices_ine(html_previsto)) if demora else None
        plantas = []
        if "O" in f["pesos"]:
            for serie_ind,fecha_ind in [(base,mes_base),(actual,mes)] + ([(previsto,u["mes_previsto"])] if demora else []) + (
                    [(actual,m) for m in sorted({m for m,k in actual}) if mes_base <= m < mes] if d.get("provisional") is True else []):
                if (fecha_ind,"O") not in serie_ind:
                    valor = _planta_publicada(fecha_ind)
                    if valor:
                        serie_ind[fecha_ind,"O"],orden = valor
                        plantas.append(orden)
    calculo, detalle = _resolver_indices_revision(f,codigo,mes_base,mes,d["revisable"],base,actual,
                                      mes_previsto=u.get("mes_previsto"),previsto=previsto,
                                      permitir_provisional=d.get("provisional") is True)
    situacion = "Provisional" if detalle["mes_indices_real"] != mes else "Definitiva"
    if situacion == "Provisional" and not ctx.preguntar("Confirme que " + detalle["mes_indices_real"] +
            " es el último mes completo con índices publicados en la fecha del cálculo. ¿Continuar?"):
        return
    u.update(formula=codigo,indices_aplicados=detalle,provisional_confirmado=situacion=="Provisional",
             sha_base=hashlib.sha256(html_base.encode("utf-8")).hexdigest(),
             sha_mes=hashlib.sha256(html_mes.encode("utf-8")).hexdigest())
    fuente = (id_base or "INE 77209") + " / " + (id_mes or "INE 77209")
    if demora:
        u["sha_previsto"] = hashlib.sha256(html_previsto.encode("utf-8")).hexdigest()
        fuente += " / previsto: " + (id_previsto or "INE 77209")
    if plantas:
        fuente += " / O: " + ", ".join(sorted(set(plantas)))
    r = ctx.pedir_datos("Confirmación documental de revisión de unidad",[
        api.Dato("reconocido_base","Total reconocido sin IVA de esta unidad y mes (€)","numero",float(calculo["calculado"]),minimo=-1e12,maximo=1e12),
        api.Dato("reconocido_iva","IVA reconocido (€)","numero",0,minimo=-1e12,maximo=1e12),
        *_campos_documento_mov()],texto=f"Fecha mínima propia: {u['limite']}. Base máxima: {u['maximo']} €. "
          f"Kt = {calculo['kt']}. Revisión {situacion.lower()}: {calculo['calculado']} €.")
    if r is not None:
        _guardar_movimiento(ctx,p,"revision",{**r,"certificacion":cert,"revision":{
            **calculo,**r,"situacion":situacion,"fuente_indices":fuente,"control_nueva_unidad":u}})


# Reparto documentado: el cálculo de la obra original excluye TODA la
# ejecución de unidades nuevas, incluso la que aún no tiene revisión.
def _repartos_originales_activos(movimientos):
    return [x["revision"]["control_ordinario"]["reparto_original"]
            for x in _revisiones_activas(movimientos)
            if x["revision"].get("control_ordinario",{}).get("reparto_original")]


def _validar_asignacion_nueva_en_reparto(previos, n, total):
    for reparto in _repartos_originales_activos(previos):
        if n <= len(reparto["filas"]) and total > _decimal_cert(reparto["filas"][n-1]["nuevas"]):
            raise api.ErrorComplemento("La ejecución asignada a unidades nuevas supera su parte del reparto documentado.")


def _reparto_original(datos, contrato, registros, previos, cert):
    if not isinstance(datos,dict) or not all(datos.get(k) is True for k in ("confirmado","criterio_inicial")):
        raise api.ErrorComplemento("Confirme el reparto documentado y la referencia inicial del 20 % de obra original.")
    if not 1 <= cert <= min(120,len(registros)):
        raise api.ErrorComplemento("El reparto admite hasta 120 certificaciones.")
    estado = _estado_modificaciones(contrato,previos)
    if not estado["movimientos"]:
        raise api.ErrorComplemento("No hay modificaciones registradas para justificar unidades nuevas.")
    referencia = _texto_mov(datos.get("referencia"),"Referencia documental del reparto",160)
    filas = datos.get("filas")
    if not isinstance(filas,list) or len(filas) != cert:
        raise api.ErrorComplemento("Desglose todas las certificaciones hasta la seleccionada.")
    vistos = {}
    for e in filas:
        if not isinstance(e,dict):
            raise api.ErrorComplemento("Fila de reparto no válida.")
        n = e.get("certificacion")
        if isinstance(n,str) and n.isascii() and n.isdecimal():
            n = int(n)
        if type(n) is not int or not 1 <= n <= cert or n in vistos:
            raise api.ErrorComplemento("Certificación repetida o inválida en el reparto.")
        original, nuevas = _importe_mov(e.get("original")), _importe_mov(e.get("nuevas"))
        if original < 0 or nuevas < 0 or original+nuevas != registros[n-1][2][5]:
            raise api.ErrorComplemento("El reparto de obra original y nueva debe conciliar exactamente con cada certificación.")
        vistos[n] = dict(certificacion=n,original=str(original),nuevas=str(nuevas))
    ordenadas = [vistos[n] for n in range(1,cert+1)]
    for anterior in _repartos_originales_activos(previos):
        comunes = min(cert,len(anterior["filas"]))
        if ordenadas[:comunes] != anterior["filas"][:comunes]:
            raise api.ErrorComplemento("No se puede alterar un reparto histórico activo.")
    unidades = {}
    for x in _unidades_revision_activas(previos):
        u = x["revision"]["control_nueva_unidad"]
        clave = _ambito_revision(x["revision"])
        if clave not in unidades or len(u["ejecucion"]) > len(unidades[clave]["ejecucion"]):
            unidades[clave] = u
    for n,e in vistos.items():
        total = sum((_decimal_cert(u["ejecucion"][n-1]["base"]) for u in unidades.values()
                     if n <= len(u["ejecucion"])),Decimal(0))
        if total > _decimal_cert(e["nuevas"]):
            raise api.ErrorComplemento("El reparto no cubre toda la ejecución ya asignada a unidades nuevas.")
        if _decimal_cert(e["nuevas"]) and any((x["certificacion"] == n or
                (x["certificacion"] >= n and x["revision"].get("control_ordinario")))
                and _ambito_revision(x["revision"]) is None
                and not x["revision"].get("control_ordinario",{}).get("reparto_original")
                for x in _revisiones_activas(previos)):
            raise api.ErrorComplemento("Revierta antes las revisiones globales que computaron ejecución de unidades nuevas.")
    return dict(referencia=referencia,confirmado=True,criterio_inicial=True,filas=ordenadas,
                contexto=estado)


def _registros_originales(control, contrato, registros, previos, cert):
    reparto = control.get("reparto_original")
    if reparto is None:
        return registros
    esperado = _reparto_original(reparto,contrato,registros,previos,cert)
    if reparto != esperado:
        raise api.ErrorComplemento("El reparto registrado no concilia con las modificaciones y certificaciones.")
    salida = []
    for (r,co,m),e in zip(registros[:cert],esperado["filas"]):
        importes = list(m)
        importes[5] = _decimal_cert(e["original"])
        salida.append((r,co,tuple(importes)))
    return salida


def _pedir_reparto_original(ctx, contrato, registros, movimientos, cert):
    if cert > 120:
        raise api.ErrorComplemento("El reparto admite hasta 120 certificaciones.")
    anteriores = _repartos_originales_activos(movimientos)
    previo = max(anteriores,key=lambda x:len(x["filas"])) if anteriores else None
    bases = {e["certificacion"]:e for e in previo["filas"]} if previo else {}
    filas = [bases.get(n,dict(certificacion=n,original=str(registros[n-1][2][5]),nuevas=0))
             for n in range(1,cert+1)]
    r = ctx.pedir_datos("Reparto de ejecución original y unidades nuevas",[
        api.Dato("referencia","Referencia del desglose de ejecución","texto",previo["referencia"] if previo else ""),
        api.Dato("filas","Reparto de la base sin IVA de cada certificación","tabla",filas,columnas=[
            api.Dato("certificacion","Certificación","entero",1,minimo=1,maximo=cert),
            api.Dato("original","Obra original (€)","numero",0,decimales=2),
            api.Dato("nuevas","Todas las unidades nuevas (€)","numero",0,decimales=2)]),
        api.Dato("confirmado","Confirmo importes documentados, incluyendo unidades nuevas aún sin revisión","si_no",False),
        api.Dato("criterio_inicial","Confirmo procedencia del criterio de adjudicación inicial para la obra original","si_no",False)],
        texto="La suma de ambas partes debe igualar cada certificación. La revisión de obra original excluye la ejecución nueva del período y del acumulado. Las unidades nuevas se revisan con su acción específica.")
    if r is None:
        return None
    return _reparto_original(r,contrato,registros,movimientos,cert)


# Simulación histórica separada del registro ordinario. RDL 3/2022 arts. 6-10,
# redacción consolidada tras RDL 6/2022 y 14/2022; Orden HFP/1070/2022.
_EXCEPCIONAL = "cert_simulacion_excepcional"
_MATERIALES_IMPACTO = frozenset("ABSU")
_MATERIALES_AMPLIADOS = _MATERIALES_IMPACTO | frozenset("CLMPQV")


def _formula_excepcional(f, permitidos):
    pesos = {k:_decimal_cert(v) for k,v in f["pesos"].items() if k in permitidos}
    fijo = _decimal_cert(f["fijo"]) + sum((_decimal_cert(v) for k,v in f["pesos"].items()
                                         if k not in permitidos),Decimal(0))
    if fijo + sum(pesos.values(),Decimal(0)) != 1:
        raise api.ErrorComplemento("Ponderaciones excepcionales inconsistentes.")
    return fijo,pesos


def _coef_excepcional(f, permitidos, mes_base, mes, serie):
    fijo,pesos = _formula_excepcional(f,permitidos)
    kt = fijo
    for k,peso in pesos.items():
        try:
            i0,it = (_numero_revision(serie[m,k],Decimal("0.00000001"),Decimal("1000000000"))
                     for m in (mes_base,mes))
        except KeyError:
            raise api.ErrorComplemento("Falta índice definitivo de " + k + " en " + mes_base + " o " + mes + ".") from None
        kt += peso*it/i0
    return kt.quantize(_REV_PRECISION,rounding=ROUND_HALF_UP)


def _datos_excepcional(datos, contrato, registros, movimientos):
    if not isinstance(datos,dict):
        raise api.ErrorComplemento("Datos de simulación no válidos.")
    if not registros or len(registros)>120 or any(x["tipo"] in ("modificacion","rectificacion") for x in movimientos):
        raise api.ErrorComplemento("Simulación limitada a contratos sin modificaciones ni rectificaciones, con hasta 120 certificaciones.")
    if not all(datos.get(k) is True for k in ("obra_publica","regimen_confirmado","archivo_completo","formula_confirmada")):
        raise api.ErrorComplemento("Confirme ámbito, régimen histórico, fórmula y archivo completo de ejecución.")
    ambito = datos.get("ambito")
    if ambito not in ("Estatal","Comunitat Valenciana","Otro autonómico/local"):
        raise api.ErrorComplemento("Ámbito no válido.")
    territorial = _texto_mov(datos.get("norma_territorial"),"Norma o referencia territorial",160) if ambito != "Estatal" else "RDL 3/2022, art. 6"
    formal,oferta = _fecha_cert(datos.get("formalizacion")),_fecha_cert(datos.get("fin_ofertas"))
    solicitud,final = _fecha_cert(datos.get("solicitud")),_fecha_cert(datos.get("aprobacion_final"))
    if oferta>formal or not formal<=solicitud<final or solicitud<date(2022,3,2):
        raise api.ErrorComplemento("Fechas incompatibles con la solicitud histórica previa a la aprobación final.")
    pliego = datos.get("con_formula")
    if type(pliego) is not bool:
        raise api.ErrorComplemento("Declare si el pliego contenía fórmula de revisión.")
    supuesto = datos.get("supuesto_art6")
    anuncio = None
    if supuesto == "En ejecución, licitación, adjudicación o formalización a 02/03/2022":
        if final<=date(2022,3,2):
            raise api.ErrorComplemento("Fechas incompatibles con el supuesto declarado.")
    elif supuesto in ("Anuncio de adjudicación o formalización","Anuncio de licitación"):
        anuncio = _fecha_cert(datos.get("fecha_anuncio"))
        if not date(2022,3,2)<=anuncio<date(2023,3,2) or anuncio>solicitud:
            raise api.ErrorComplemento("Anuncio fuera de la ventana automatizada del artículo 6.")
        if supuesto=="Anuncio de licitación" and not pliego:
            raise api.ErrorComplemento("El supuesto de anuncio de licitación exige fórmula en el pliego.")
    else:
        raise api.ErrorComplemento("Supuesto del artículo 6 no válido.")
    duracion = datos.get("duracion_meses")
    if isinstance(duracion,float) and duracion.is_integer():
        duracion = int(duracion)
    if type(duracion) is not int or not 4<=duracion<=120:
        raise api.ErrorComplemento("La duración contractual documentada debe ser de al menos cuatro meses (meses enteros, máximo 120).")
    ampliado = datos.get("materiales_ampliados")
    if type(ampliado) is not bool:
        raise api.ErrorComplemento("Confirme si resulta aplicable la Orden HFP/1070/2022.")
    formula = _texto_mov(datos.get("formula"),"Fórmula aplicable",3)
    if formula not in _catalogo_obras_boe():
        raise api.ErrorComplemento("Seleccione una fórmula-tipo o plantilla del RD 1359/2011.")
    fp = datos.get("formula_pliego")
    if fp is not None:
        _formula_control_pliego({"formula":formula,"formula_pliego":fp})
        if datos.get("origen_formula") not in ("Pliego","Proyecto") or (datos["origen_formula"] == "Pliego") != pliego:
            raise api.ErrorComplemento("El origen documental debe ser el pliego o, en su defecto, el proyecto.")
    referencia = _texto_mov(datos.get("referencia"),"Referencia del expediente y criterio aplicable",160)
    fecha_base = date(2020,12,31) if formal<date(2021,1,1) else min(formal,_anadir_meses(oferta,3))
    desde,hasta = _mes_revision(datos.get("impacto_desde")),_mes_revision(datos.get("impacto_hasta"))
    if desde<"2021-01" or desde>hasta:
        raise api.ErrorComplemento("Período de impacto no válido.")
    meses = (int(hasta[:4])-int(desde[:4]))*12+int(hasta[5:])-int(desde[5:])+1
    if duracion>=12 and not 12<=meses<=24:
        raise api.ErrorComplemento("El período de impacto debe abarcar entre 12 y 24 meses.")
    corte = _fecha_cert(datos.get("fin_excepcional")) if pliego else None
    if corte and (corte<=date(2021,1,1) or corte<=formal):
        raise api.ErrorComplemento("Fecha de comienzo de revisión ordinaria no válida.")
    bases = []
    for r,_,m in registros:
        inicio,fin = _fecha_cert(r["desde"]),_fecha_cert(r["hasta"])
        if m[5]<0 or inicio<formal or fin>final:
            raise api.ErrorComplemento("Certificación negativa o incompatible con las fechas del contrato.")
        if fin<date(2021,1,1):
            continue
        if inicio<date(2021,1,1) or inicio.strftime("%Y-%m")!=fin.strftime("%Y-%m"):
            raise api.ErrorComplemento("Se requieren certificaciones de un solo mes sin atravesar el 01/01/2021.")
        mes=inicio.strftime("%Y-%m")
        if mes<fecha_base.strftime("%Y-%m"):
            raise api.ErrorComplemento("El mes de ejecución precede al mes base.")
        if corte and inicio<corte<=fin:
            raise api.ErrorComplemento("El inicio del derecho ordinario divide una certificación: requiere desglose fuera de esta simulación.")
        bases.append(dict(numero=r["numero"],mes=mes,base=str(m[5]),huella=r["huella"],
                           impacto=desde<=mes<=hasta,cuantia=not corte or fin<corte))
    if not bases or not any(b["impacto"] for b in bases) or not any(b["cuantia"] for b in bases):
        raise api.ErrorComplemento("No hay ejecución certificada en el período de impacto.")
    if duracion<12 and (not all(b["impacto"] for b in bases) or desde!=bases[0]["mes"] or hasta!=bases[-1]["mes"]):
        raise api.ErrorComplemento("En contratos de menos de 12 meses se exige toda la ejecución posterior al 01/01/2021.")
    if duracion>=12 and (desde<bases[0]["mes"] or hasta>bases[-1]["mes"]):
        raise api.ErrorComplemento("El período de impacto debe estar comprendido en la ejecución registrada.")
    # No sumar una revisión ordinaria sobre una certificación incluida en la cuantía excepcional.
    cuantia = {b["numero"] for b in bases if b["cuantia"]}
    if any(x["certificacion"] in cuantia for x in _revisiones_activas(movimientos)):
        raise api.ErrorComplemento("Hay revisión ordinaria activa en el período excepcional; requiere conciliación individual.")
    return dict(ambito=ambito,norma_territorial=territorial,formalizacion=formal.isoformat(),
                fin_ofertas=oferta.isoformat(),solicitud=solicitud.isoformat(),aprobacion_final=final.isoformat(),
                con_formula=pliego,supuesto_art6=supuesto,fecha_anuncio=anuncio.isoformat() if anuncio else "",
                duracion_meses=duracion,materiales_ampliados=ampliado,formula=formula,referencia=referencia,
                impacto_desde=desde,impacto_hasta=hasta,fin_excepcional=corte.isoformat() if corte else "",
                obra_publica=True,regimen_confirmado=True,archivo_completo=True,formula_confirmada=True,
                mes_base=fecha_base.strftime("%Y-%m"),bases=bases,
                adjudicacion=str(_decimal_cert(contrato[_CONTRATO_IMPORTE])),
                **({"formula_pliego":fp,"origen_formula":datos["origen_formula"]} if fp is not None else {}))


def _calcular_excepcional(control, serie):
    from decimal import ROUND_FLOOR
    f = _formula_control_pliego(control)
    permitidos = _MATERIALES_AMPLIADOS if control["materiales_ampliados"] else _MATERIALES_IMPACTO
    cuantia_codigos = set(f["pesos"])-{"E"}
    fijo_impacto,pesos_impacto = _formula_excepcional(f,permitidos)
    fijo_cuantia,pesos_cuantia = _formula_excepcional(f,cuantia_codigos)
    filas = []
    suma_base = suma_impacto = suma_cuantia = Decimal(0)
    for b in control["bases"]:
        base = _decimal_cert(b["base"])
        ki = kc = None
        impacto = cuantia = Decimal(0)
        if b["impacto"] and base:
            ki = _coef_excepcional(f,permitidos,control["mes_base"],b["mes"],serie)
            impacto = base*(ki-1)
            suma_base+=base
            suma_impacto+=impacto
        if b["cuantia"] and base:
            kc = _coef_excepcional(f,cuantia_codigos,control["mes_base"],b["mes"],serie)
            cuantia = base*(kc-1)
            suma_cuantia+=cuantia
        filas.append(dict(**b,ki=str(ki) if ki is not None else "",kc=str(kc) if kc is not None else "",
                          incremento_impacto=str(_red_cert(impacto)),incremento_cuantia=str(_red_cert(cuantia))))
    if suma_base<=0:
        raise api.ErrorComplemento("La base del período de impacto debe ser positiva.")
    supera = suma_impacto>suma_base*Decimal("0.05")
    tope = (_decimal_cert(control["adjudicacion"])*Decimal("0.20")).quantize(Decimal("0.01"),rounding=ROUND_FLOOR)
    propuesta = min(tope,max(Decimal(0),_red_cert(suma_cuantia))) if supera else Decimal("0.00")
    return dict(filas=filas,base_impacto=str(_red_cert(suma_base)),incremento_impacto=str(_red_cert(suma_impacto)),
                porcentaje=str((100*suma_impacto/suma_base).quantize(Decimal("0.000001"),rounding=ROUND_HALF_UP)),
                supera=supera,cuantia_bruta=str(_red_cert(suma_cuantia)),tope=str(tope),propuesta=str(propuesta),
                formula_impacto=dict(fijo=str(fijo_impacto),pesos={k:str(v) for k,v in pesos_impacto.items()}),
                formula_cuantia=dict(fijo=str(fijo_cuantia),pesos={k:str(v) for k,v in pesos_cuantia.items()}))


def _construir_simulacion_excepcional(control,serie,fuente,huella):
    f = _formula_control_pliego(control)
    claves=set()
    for b in control["bases"]:
        if _decimal_cert(b["base"])==0:
            continue
        codigos=set()
        if b["impacto"]:
            codigos |= set(f["pesos"]) & (_MATERIALES_AMPLIADOS if control["materiales_ampliados"] else _MATERIALES_IMPACTO)
        if b["cuantia"]:
            codigos |= set(f["pesos"])-{"E"}
        claves |= {(m,k) for k in codigos for m in (control["mes_base"],b["mes"])}
    try:
        indices = [dict(mes=m,codigo=k,valor=str(serie[m,k])) for m,k in sorted(claves)]
    except KeyError as e:
        raise api.ErrorComplemento("Falta índice definitivo: " + str(e) + ".") from None
    resultado = _calcular_excepcional(control,serie)
    return dict(version=1,control=control,indices=indices,fuente=fuente,huella_fuente=huella,resultado=resultado)


def simular_revision_excepcional(ctx):
    p=ctx.presupuesto
    if p.estado!="ejecutado" or p.moneda.nombre not in ("Euro","Euros") or p.decimales!=2:
        raise api.ErrorComplemento("La simulación requiere obra en ejecución, euros y céntimos.")
    contrato,registros=_contrato_y_registros(p.ajustes)
    movs=_movimientos_cert(p.ajustes,contrato,registros)
    if _abonos_relevantes(_abonos_cuenta(p.ajustes,contrato,registros),len(registros)):
        raise api.ErrorComplemento("La simulación excepcional con abonos revisables requiere conciliación específica.")
    if not registros:
        raise api.ErrorComplemento("Registre las certificaciones históricas.")
    catalogo=_catalogo_obras_boe()
    opciones=[n+" — "+f["titulo"] for n,f in sorted(catalogo.items())]
    supuestos=("En ejecución, licitación, adjudicación o formalización a 02/03/2022",
               "Anuncio de adjudicación o formalización","Anuncio de licitación")
    d=ctx.pedir_datos("Simulación histórica de revisión excepcional",[
        api.Dato("ambito","Ámbito","opcion","Estatal",opciones=("Estatal","Comunitat Valenciana","Otro autonómico/local")),
        api.Dato("norma_territorial","Acuerdo/norma territorial y referencia de aplicación (no estatal)","texto",""),
        api.Dato("supuesto_art6","Supuesto documentado del artículo 6","opcion",supuestos[0],opciones=supuestos),
        api.Dato("fecha_anuncio","Fecha del anuncio si procede (AAAA-MM-DD)","texto",""),
        api.Dato("formalizacion","Formalización (AAAA-MM-DD)","texto",""),
        api.Dato("fin_ofertas","Fin de ofertas (AAAA-MM-DD)","texto",""),
        api.Dato("solicitud","Solicitud histórica (AAAA-MM-DD)","texto",""),
        api.Dato("aprobacion_final","Aprobación de certificación final (AAAA-MM-DD)","texto",""),
        api.Dato("duracion_meses","Duración contractual acreditada en meses enteros","entero",12,minimo=1,maximo=120),
        api.Dato("con_formula","El pliego contiene fórmula de revisión","si_no",False),
        api.Dato("fin_excepcional","Si hay fórmula, primer día con derecho ordinario (AAAA-MM-DD)","texto",""),
        api.Dato("formula","Fórmula del pliego o, en su defecto, proyecto o RD 1359/2011","opcion",opciones[0],opciones=opciones),
        api.Dato("personalizar_formula","Reproducir fórmula específica del pliego o proyecto","si_no",False),
        api.Dato("impacto_desde","Inicio período de impacto (AAAA-MM)","texto",""),
        api.Dato("impacto_hasta","Último mes período de impacto (AAAA-MM)","texto",""),
        api.Dato("materiales_ampliados","Resulta aplicable la Orden HFP/1070/2022","si_no",True),
        api.Dato("referencia","Referencia documental de expediente y criterio","texto",""),
        api.Dato("obra_publica","Contrato público de obras dentro del art. 6","si_no",False),
        api.Dato("regimen_confirmado","Confirmo régimen consolidado, disposiciones transitorias y ámbito territorial aplicables","si_no",False),
        api.Dato("archivo_completo","Todas las certificaciones de ejecución hasta la finalización están registradas, sin lagunas de obra ni garantía","si_no",False),
        api.Dato("formula_confirmada","Fórmula y período excepcional acreditados en el expediente","si_no",False)],
        texto="Simulación histórica RDL 3/2022, redacción consolidada. No reconoce derechos, no registra pagos. "
              "Solo contratos sin modificaciones ni rectificaciones y certificaciones de un mes. "
              "Comunitat Valenciana: Acuerdo del Consell de 01/04/2022, DOGV 12/04/2022; confirme aplicabilidad territorial y temporal.")
    if d is None:
        return
    d={**d,"formula":d["formula"].split(" — ",1)[0]}
    if d.get("personalizar_formula") is True:
        fp=_pedir_formula_pliego(ctx,d["formula"],catalogo[d["formula"]],movs,None)
        if fp is None:
            return
        d={**d,"formula_pliego":fp,"origen_formula":"Pliego" if d["con_formula"] else "Proyecto"}
    control=_datos_excepcional(d,contrato,registros,movs)
    if not ctx.preguntar("Consultar la tabla de índices públicos INE 77209; no se envían datos de la obra. ¿Continuar?"):
        return
    csv_ine=_leer_ine(ctx)
    serie=_parsear_indices_ine(csv_ine)
    plantas=[]
    if "O" in _formula_control_pliego(control)["pesos"]:
        for mes in {control["mes_base"]}|{b["mes"] for b in control["bases"]}:
            if (mes,"O") not in serie:
                v=_planta_publicada(mes)
                if v:
                    serie[mes,"O"],orden=v
                    plantas.append(orden)
    fuente="INE 77209"+(" / O: "+", ".join(sorted(set(plantas))) if plantas else "")
    sim=_construir_simulacion_excepcional(control,serie,fuente,hashlib.sha256(csv_ine.encode("utf-8")).hexdigest())
    res=sim["resultado"]
    if not ctx.preguntar("Impacto "+res["porcentaje"]+" %; propuesta sin IVA "+res["propuesta"]+
            " €. Guardar esta simulación auxiliar (sustituye la anterior, no modifica el registro económico)?"):
        return
    a=dict(p.ajustes)
    if dict(ctx.presupuesto.ajustes)!=a:
        raise api.ErrorComplemento("Los datos han cambiado; vuelva a calcular.")
    ctx.guardar_ajustes_obra({**a,_EXCEPCIONAL:_json_cert(sim)},esperados=a)
    ctx.avisar("Simulación excepcional guardada. Consulte el informe independiente.")


def informe_revision_excepcional(p):
    titulo="Revisión excepcional de precios: simulación RDL 3/2022"
    a=getattr(p,"ajustes",{})
    if _EXCEPCIONAL not in a:
        return api.Documento(titulo,[api.Parrafo("No hay simulación excepcional. Use la acción correspondiente.")])
    try:
        sim=json.loads(a[_EXCEPCIONAL])
        contrato,registros=_contrato_y_registros(a)
        movs=_movimientos_cert(a,contrato,registros)
        if _abonos_relevantes(_abonos_cuenta(a,contrato,registros),len(registros)):
            raise api.ErrorComplemento("La simulación excepcional con abonos revisables requiere conciliación específica.")
        control=_datos_excepcional(sim["control"],contrato,registros,movs)
        serie={(e["mes"],e["codigo"]):_decimal_cert(e["valor"]) for e in sim["indices"]}
        if len(serie)!=len(sim["indices"]) or not re.fullmatch(r"[a-f0-9]{64}",sim["huella_fuente"]):
            raise ValueError()
        esperado=_construir_simulacion_excepcional(control,serie,sim["fuente"],sim["huella_fuente"])
        if sim!=esperado:
            raise ValueError()
    except (ValueError,TypeError,KeyError,api.ErrorComplemento) as e:
        raise api.ErrorComplemento("Simulación excepcional inconsistente o desactualizada: vuelva a calcular.") from e
    r=sim["resultado"]
    def expresion(f):
        return " + ".join([v+" "+k+"t/"+k+"0" for k,v in sorted(f["pesos"].items())]+[f["fijo"]])
    bloques=[api.Parrafo("SIMULACIÓN HISTÓRICA. No acredita reconocimiento, aprobación ni pago. No forma parte de los totales ordinarios. Aplicación de los coeficientes por mes de ejecución; la elección del período, fecha de corte y norma territorial requiere acreditación documental."),
        api.Campos([("Ámbito",control["ambito"]),("Referencia territorial",control["norma_territorial"]),
            ("Expediente",control["referencia"]),("Fórmula de partida",_referencia_formula(_formula_control_pliego(control),control["formula"])),
            ("Mes base",control["mes_base"]),("Período impacto",control["impacto_desde"]+" / "+control["impacto_hasta"]),
            ("Fuente",sim["fuente"]),("SHA-256 de la serie",sim["huella_fuente"])]),
        *([api.Parrafo("Fórmula específica: "+control["origen_formula"]+". "+control["formula_pliego"]["documento"]+". Kt original = "+expresion(_formula_control_pliego(control)))] if control.get("formula_pliego") else []),
        api.Parrafo("Art. 7 — Kt = "+expresion(r["formula_impacto"])),
        api.Parrafo("Art. 8 — Kt = "+expresion(r["formula_cuantia"])),
        api.Tabla([api.Columna("Cert.",8),api.Columna("Mes",14),api.Columna("Base sin IVA",20,"derecha",2),
            api.Columna("Kt impacto",14),api.Columna("Incremento art. 7",15,"derecha",2),
            api.Columna("Kt cuantía",14),api.Columna("Incremento art. 8",15,"derecha",2)],
            [[b["numero"],b["mes"],float(_decimal_cert(b["base"])),b["ki"],
              float(_decimal_cert(b["incremento_impacto"])),b["kc"],float(_decimal_cert(b["incremento_cuantia"]))] for b in r["filas"]]),
        api.Campos([("Base período impacto (€)",r["base_impacto"]),("Incremento impacto (€)",r["incremento_impacto"]),
            ("Impacto (%)",r["porcentaje"]),("Supera estrictamente 5 %","Sí" if r["supera"] else "No"),
            ("Cuantía bruta sin IVA (€)",r["cuantia_bruta"]),("Tope 20 % adjudicación (€)",r["tope"]),
            ("Propuesta limitada sin IVA (€)",r["propuesta"])]),
        api.Titulo("Índices utilizados",2),
        api.Tabla([api.Columna("Mes",34),api.Columna("Material",33),api.Columna("Índice",33)],
            [[e["mes"],e["codigo"],e["valor"]] for e in sim["indices"]]),
        api.Parrafo("Importes totales calculados antes del redondeo a céntimos; las filas son informativas. "
            "Art. 9: resolución del órgano de contratación. Art. 10: certificación final y regularización en liquidación; pagos a cuenta sujetos a autorización. "
            "Fuente normativa: https://www.boe.es/buscar/act.php?id=BOE-A-2022-3290")]
    return api.Documento(titulo,bloques,horizontal=True)


# Fórmulas contractuales editables sin modificar el catálogo oficial.
def _normalizar_formula_pliego(datos, plantilla):
    if not isinstance(datos,dict) or plantilla not in _catalogo_obras_boe():
        raise api.ErrorComplemento("Plantilla de fórmula no válida.")
    if datos.get("justificada") is not True:
        raise api.ErrorComplemento("Confirme la fórmula exacta del pliego y su fundamento normativo.")
    referencia = _texto_mov(datos.get("referencia"),"Identificación de fórmula del pliego",80)
    documento = _texto_mov(datos.get("documento"),"Cláusula y justificación documental",300)
    fijo = _numero_revision(datos.get("fijo"),0,1)
    if fijo != fijo.quantize(Decimal("0.00000001")):
        raise api.ErrorComplemento("El término fijo admite hasta ocho decimales.")
    filas = datos.get("terminos")
    if not isinstance(filas,list) or not 1<=len(filas)<=len(_MATERIALES):
        raise api.ErrorComplemento("Introduzca términos de materiales de la serie oficial.")
    pesos = {}
    vistos = set()
    for fila in filas:
        if not isinstance(fila,dict):
            raise api.ErrorComplemento("Término de fórmula no válido.")
        codigo = _texto_mov(fila.get("codigo"),"Código oficial de material",1).upper()
        if codigo not in _MATERIALES or codigo in vistos:
            raise api.ErrorComplemento("Código de material no oficial o repetido.")
        vistos.add(codigo)
        peso = _numero_revision(fila.get("peso"),0,1)
        if peso != peso.quantize(Decimal("0.00000001")):
            raise api.ErrorComplemento("Las ponderaciones admiten hasta ocho decimales.")
        if peso:
            pesos[codigo] = peso
    if not pesos or fijo+sum(pesos.values(),Decimal(0)) != 1:
        raise api.ErrorComplemento("La suma del término fijo y todas las ponderaciones debe ser exactamente 1.")
    return dict(plantilla=plantilla,referencia=referencia,documento=documento,
                fijo=str(fijo.normalize()),terminos=[dict(codigo=k,peso=str(v.normalize())) for k,v in sorted(pesos.items())],
                justificada=True)


def _formula_control_pliego(control):
    codigo = control.get("formula")
    f = _catalogo_obras_boe().get(codigo)
    datos = control.get("formula_pliego")
    if datos is None:
        return f
    normal = _normalizar_formula_pliego(datos,codigo)
    if normal != datos:
        raise api.ErrorComplemento("Fórmula del pliego inconsistente.")
    return dict(titulo="Fórmula específica del pliego",fijo=normal["fijo"],
                pesos={x["codigo"]:x["peso"] for x in normal["terminos"]},
                referencia_formula="Pliego: "+normal["referencia"])


def _referencia_formula(f,codigo):
    return f.get("referencia_formula","RD 1359/2011 "+codigo)


def _pedir_formula_pliego(ctx,codigo,f,movimientos,ambito):
    previos = [x["revision"] for x in _revisiones_activas(movimientos)
               if _ambito_revision(x["revision"]) == ambito]
    previo = next((co["formula_pliego"] for r in reversed(previos)
                   for co in [r.get("control_ordinario") or r.get("control_nueva_unidad") or {}]
                   if co.get("formula_pliego")),None)
    pesos = {e["codigo"]:e["peso"] for e in previo["terminos"]} if previo else f["pesos"]
    datos = ctx.pedir_datos("Fórmula específica del pliego",[
        api.Dato("referencia","Identificación de la fórmula","texto",previo["referencia"] if previo else ""),
        api.Dato("documento","Cláusula del pliego y fundamento de aplicabilidad","texto",previo["documento"] if previo else ""),
        api.Dato("fijo","Término fijo","numero",float(previo["fijo"] if previo else f["fijo"]),decimales=8,minimo=0,maximo=1),
        api.Dato("terminos","Ponderaciones de índices oficiales (cero: excluir)","tabla",
            [dict(codigo=k,peso=float(pesos.get(k,0))) for k in sorted(_MATERIALES)],
            columnas=[api.Dato("codigo","Material (código oficial)","texto"),
                      api.Dato("peso","Ponderación","numero",0,decimales=8,minimo=0,maximo=1)]),
        api.Dato("justificada","Confirmo la fórmula exacta del pliego y su aplicabilidad legal","si_no",False)],
        texto="La fórmula-tipo del RD 1359/2011 no se modifica. En contratos públicos, si existe fórmula-tipo aplicable "
              "debe respetarse (art. 103 LCSP y art. 8 RD 55/2017). Solo introduzca una fórmula específica "
              "documentada. La suma debe ser 1. Los índices se consultan por los códigos oficiales.")
    if datos is None:
        return None
    return _normalizar_formula_pliego(datos,codigo)


def _validar_formula_pliego_invariable(revision,previos):
    control = revision.get("control_ordinario") or revision.get("control_nueva_unidad") or {}
    nueva = control.get("formula_pliego")
    ambito = _ambito_revision(revision)
    for x in _revisiones_activas(previos):
        r=x["revision"]
        if _ambito_revision(r)!=ambito:
            continue
        anterior=(r.get("control_ordinario") or r.get("control_nueva_unidad") or {}).get("formula_pliego")
        if nueva is not None or anterior is not None:
            if nueva != anterior or _firma_revision(r) != _firma_revision(revision):
                raise api.ErrorComplemento("La fórmula del pliego debe permanecer invariable en su ámbito. "
                                          "Corrija el dato documental y revierta antes los registros incompatibles.")


# Calendario cerrado: no extrapola fechas de publicación ni considera que
# la serie INE actual fuera conocida en una fecha anterior.
_CALENDARIO_BOE = (
    ("2021-01","2021-03","2021-12-28","BOE-A-2021-21595"),
    ("2021-04","2021-06","2022-03-15","BOE-A-2022-4118"),
    ("2021-07","2021-09","2022-03-29","BOE-A-2022-4957"),
    ("2021-10","2021-12","2022-04-19","BOE-A-2022-6427"),
    ("2022-01","2022-03","2022-10-04","BOE-A-2022-16158"),
    ("2022-04","2022-06","2023-01-05","BOE-A-2023-338"),
    ("2022-07","2022-09","2023-03-24","BOE-A-2023-7637"),
    ("2022-10","2022-12","2023-10-02","BOE-A-2023-20480"),
    ("2023-01","2023-03","2023-10-25","BOE-A-2023-21908"),
    ("2023-04","2023-06","2023-12-20","BOE-A-2023-25867"),
    ("2023-07","2023-09","2024-06-04","BOE-A-2024-11353"),
    ("2023-10","2023-12","2024-07-15","BOE-A-2024-14495"),
    ("2024-01","2024-03","2024-10-25","BOE-A-2024-22041"),
    ("2024-04","2024-06","2025-03-14","BOE-A-2025-5093"),
    ("2024-07","2024-09","2025-07-29","BOE-A-2025-15716"),
    ("2024-10","2024-12","2025-09-26","BOE-A-2025-19087"),
    ("2025-01","2025-03","2025-12-26","BOE-A-2025-26654"),
    ("2025-04","2025-06","2026-05-04","BOE-A-2026-9676"),
    ("2025-07","2025-09","2026-06-19","BOE-A-2026-13351"),
    ("2025-10","2025-12","2026-07-14","BOE-A-2026-15367"),
    ("2026-01","2026-03","2026-09-18","BOE-A-2026-19466"),
)
_CALENDARIO_DESDE = "2021-12-28"
_CALENDARIO_HASTA = "2026-09-18"


def _publicacion_historica(mes,codigo,corte=None,extension=None):
    if extension is not None:
        clave = mes + ":" + codigo
        eventos = [e for e in extension["ordenes"] if clave in e["claves"] and (corte is None or e["publicacion"]<=corte)]
        if eventos:
            e = eventos[-1]
            return e["publicacion"],e["orden"]
    if codigo == "O" and "2021-01"<=mes<="2025-03":
        return ("2026-04-17","BOE-A-2026-8464")
    return next(((publicacion,orden) for inicio,fin,publicacion,orden in _CALENDARIO_BOE
                 if inicio<=mes<=fin),None)


def _plan_indices_historicos(f,mes_base,mes,corte,mes_previsto=None,provisional=False,*,extension=None):
    fecha = _fecha_cert(corte)
    if extension is not None:
        extension = _validar_extension_boe(extension)
    hasta = extension["hasta"] if extension else _CALENDARIO_HASTA
    if not _CALENDARIO_DESDE<=corte<=hasta:
        raise api.ErrorComplemento("Fecha fuera del calendario histórico contrastado ("+_CALENDARIO_DESDE+"–"+hasta+"). Actualice el calendario BOE.")
    if not "2021-01"<=mes_base<=mes or mes>corte[:7]:
        raise api.ErrorComplemento("Mes base fuera de la cobertura histórica desde enero de 2021 o mes de ejecución posterior al cálculo.")
    codigos = sorted(f["pesos"])
    def disponibles(m):
        return all((p:=_publicacion_historica(m,k,corte,extension)) is not None and p[0]<=corte for k in codigos)
    if not disponibles(mes_base):
        raise api.ErrorComplemento("Los índices base aún no estaban publicados en la fecha de cálculo.")
    real = mes
    if not disponibles(real):
        if not provisional:
            raise api.ErrorComplemento("Los índices reales aún no estaban publicados. Active la revisión provisional.")
        cursor = _fecha_cert(mes+"-01")
        while cursor.strftime("%Y-%m")>=mes_base and not disponibles(cursor.strftime("%Y-%m")):
            cursor = _anadir_meses(cursor,-1)
        real = cursor.strftime("%Y-%m")
        if real<mes_base:
            raise api.ErrorComplemento("No existe un mes completo publicado en el calendario.")
    if mes_previsto is not None and (not mes_base<=mes_previsto<mes or not disponibles(mes_previsto)):
        raise api.ErrorComplemento("Los índices del mes previsto aún no estaban publicados o la fecha no es válida.")
    filas=[]
    for m in sorted({mes_base,real}|({mes_previsto} if mes_previsto else set())):
        for k in codigos:
            publicacion,orden=_publicacion_historica(m,k,corte,extension)
            filas.append(dict(mes=m,codigo=k,publicacion=publicacion,orden=orden))
    return dict(fecha_calculo=fecha.isoformat(),mes_indices_real=real,indices=filas,
                **({"extension":extension} if extension is not None and corte>_CALENDARIO_HASTA else {}))


def _fuentes_boe_historicas(ctx,f,mes_base,mes,corte,mes_previsto=None,provisional=False,*,extension=None):
    plan=_plan_indices_historicos(f,mes_base,mes,corte,mes_previsto,provisional,extension=extension)
    documentos={}
    valores={}
    filas=[]
    for e in plan["indices"]:
        orden=e["orden"]
        if orden not in documentos:
            html=_leer_boe(ctx,orden)
            if orden not in html:
                raise api.ErrorComplemento("El documento no corresponde a la orden solicitada.")
            documentos[orden]=(hashlib.sha256(html.encode("utf-8")).hexdigest(),
                {} if orden=="BOE-A-2026-8464" else _parsear_indices_boe(html))
        huella,serie=documentos[orden]
        if extension is not None:
            publicado = next((o for o in extension["ordenes"] if o["orden"]==orden),None)
            if publicado and publicado["sha256"] != huella:
                raise api.ErrorComplemento("El documento BOE ha cambiado desde la actualización. Revise la orden "+orden+".")
        clave=(e["mes"],e["codigo"])
        valor=serie.get(clave)
        if valor is None and e["codigo"]=="O":
            planta=_planta_publicada(e["mes"])
            if planta and planta[1]==orden:
                valor=planta[0]
        if valor is None:
            raise api.ErrorComplemento("No se encuentra el índice publicado de "+str(clave)+" en "+orden+".")
        valores[clave]=valor
        filas.append({**e,"valor":str(_decimal_cert(valor).normalize()),"sha256":huella})
    # Solo se entregan a la resolución los meses efectivamente acreditados.
    return valores,valores,valores,{**plan,"indices":filas}


def _validar_calendario_boe(revision,control):
    cal=control["calendario_boe"]
    if not isinstance(cal,dict):
        raise api.ErrorComplemento("Calendario BOE no válido.")
    f=_formula_control_pliego(control)
    plan=_plan_indices_historicos(f,revision["mes_base"],revision["mes"],cal.get("fecha_calculo"),
                                 control.get("mes_previsto") if control.get("sin_demora") is False else None,
                                 revision["situacion"]=="Provisional",extension=cal.get("extension"))
    detalle=control["indices_aplicados"]
    if cal.get("mes_indices_real")!=plan["mes_indices_real"] or detalle["mes_indices_real"]!=plan["mes_indices_real"]:
        raise api.ErrorComplemento("Mes histórico de índices no conciliado.")
    filas=cal.get("indices")
    if not isinstance(filas,list) or len(filas)!=len(plan["indices"]):
        raise api.ErrorComplemento("Fuentes históricas incompletas.")
    valores={}
    huellas={}
    for e,p in zip(filas,plan["indices"]):
        if not isinstance(e,dict) or any(e.get(k)!=v for k,v in p.items()) or not re.fullmatch(r"[a-f0-9]{64}",str(e.get("sha256",""))):
            raise api.ErrorComplemento("Orden, fecha o huella histórica no conciliada.")
        if e["orden"] in huellas and huellas[e["orden"]]!=e["sha256"]:
            raise api.ErrorComplemento("Huellas distintas para la misma orden.")
        huellas[e["orden"]]=e["sha256"]
        publicado = next((o for o in cal.get("extension",{}).get("ordenes",[]) if o["orden"]==e["orden"]),None)
        if publicado and publicado["sha256"]!=e["sha256"]:
            raise api.ErrorComplemento("Huella de orden actualizada no conciliada.")
        valores[e["mes"],e["codigo"]]=_decimal_cert(e.get("valor"))
    for grupo,mes in (("indices_reales",plan["mes_indices_real"]),("indices_previstos",control.get("mes_previsto"))):
        for i in detalle.get(grupo,[]):
            if (valores.get((revision["mes_base"],i["codigo"]))!=_decimal_cert(i["i0"])
                    or valores.get((mes,i["codigo"]))!=_decimal_cert(i["it"])):
                raise api.ErrorComplemento("El valor del índice no concilia con la fuente histórica.")
    huella=hashlib.sha256(_json_cert(cal).encode("utf-8")).hexdigest()
    if any(control.get(k)!=huella for k in ("sha_base","sha_mes")) or (
            control.get("sin_demora") is False and control.get("sha_previsto")!=huella):
        raise api.ErrorComplemento("Huella del calendario histórico no conciliada.")


# Actualización incremental de sumarios BOE. El histórico cerrado no se
# sobrescribe: las publicaciones posteriores se conservan como eventos.
_EXTENSION_BOE = "cert_calendario_boe_ext"


def _validar_extension_boe(extension):
    if not isinstance(extension,dict) or extension.get("version")!=1:
        raise api.ErrorComplemento("Extensión de calendario BOE no válida.")
    hasta = _fecha_cert(extension.get("hasta"))
    if hasta < _fecha_cert(_CALENDARIO_HASTA):
        raise api.ErrorComplemento("Cobertura de calendario no válida.")
    ordenes=extension.get("ordenes")
    if not isinstance(ordenes,list) or len(ordenes)>200:
        raise api.ErrorComplemento("Lista de órdenes no válida o demasiado extensa.")
    vistos=set()
    claves_dia=set()
    anterior=(_CALENDARIO_HASTA,"")
    for e in ordenes:
        if not isinstance(e,dict):
            raise api.ErrorComplemento("Orden histórica no válida.")
        orden=e.get("orden","")
        pub=_fecha_cert(e.get("publicacion")).isoformat()
        if (not isinstance(orden,str) or not re.fullmatch(r"BOE-A-\d{4}-\d{1,7}",orden)
                or orden in vistos or not _CALENDARIO_HASTA<pub<=hasta.isoformat()
                or (pub,orden)<=anterior or orden[6:10]!=pub[:4]
                or not re.fullmatch(r"[a-f0-9]{64}",str(e.get("sha256","")))):
            raise api.ErrorComplemento("Identificador, fecha o huella de orden no válida.")
        claves=e.get("claves")
        if not isinstance(claves,list) or not claves or any(not isinstance(k,str) for k in claves):
            raise api.ErrorComplemento("La orden no contiene índices identificables.")
        if len(claves)>600 or claves!=sorted(set(claves)):
            raise api.ErrorComplemento("Índices repetidos o no ordenados.")
        for k in claves:
            if not re.fullmatch(r"\d{4}-\d{2}:[A-Z]",k) or k[-1] not in _MATERIALES:
                raise api.ErrorComplemento("Clave de índice oficial no válida.")
            if not "2021-01"<=_mes_revision(k[:7])<=pub[:7]:
                raise api.ErrorComplemento("Mes de índice fuera del ámbito histórico.")
            if (pub,k) in claves_dia:
                raise api.ErrorComplemento("Dos órdenes del mismo día afectan al mismo índice: requiere comprobación individual.")
            claves_dia.add((pub,k))
        vistos.add(orden)
        anterior=(pub,orden)
    return extension


def _leer_extension_boe(ajustes):
    if _EXTENSION_BOE not in ajustes:
        return None
    try:
        return _validar_extension_boe(json.loads(ajustes[_EXTENSION_BOE]))
    except (ValueError,TypeError,KeyError) as e:
        raise api.ErrorComplemento("Calendario BOE actualizado ilegible.") from e


def _parsear_sumario_indices(xml,fecha):
    try:
        if b"<!DOCTYPE" in xml.upper() or b"<!ENTITY" in xml.upper():
            raise ValueError()
        root=ET.fromstring(xml)
        if root.findtext("status/code")!="200":
            raise ValueError()
        sumario=root.find("data/sumario")
        if sumario is None or sumario.findtext("metadatos/publicacion")!="BOE":
            raise ValueError()
        dia=sumario.findtext("metadatos/fecha_publicacion") or sumario.findtext("metadatos/fecha")
        if dia!=fecha.strftime("%Y%m%d") or not sumario.findall("diario"):
            raise ValueError()
        resultado={}
        for item in sumario.iter("item"):
            titulo=item.findtext("titulo") or ""
            orden=item.findtext("identificador") or ""
            normal="".join(ch for ch in unicodedata.normalize("NFD",titulo.casefold())
                           if not unicodedata.combining(ch))
            if ("indices" not in normal or "materiales" not in normal
                    or "revision de precios" not in normal):
                continue
            if not re.fullmatch(r"BOE-A-\d{4}-\d{1,7}",orden) or orden[6:10]!=fecha.isoformat()[:4]:
                raise ValueError()
            resultado[orden]=titulo
        return sorted(resultado.items())
    except (ET.ParseError,ValueError,TypeError) as e:
        raise api.ErrorComplemento("Sumario BOE no válido para "+fecha.isoformat()+".") from e


def _leer_sumario_indices(fecha):
    url="https://www.boe.es/datosabiertos/api/boe/sumario/"+fecha.strftime("%Y%m%d")
    try:
        with urlopen(Request(url,headers={"Accept":"application/xml"}),timeout=15) as respuesta:
            xml=respuesta.read(8_000_001)
        if len(xml)>8_000_000:
            raise ValueError()
    except HTTPError as e:
        if e.code==404:
            return []
        raise api.ErrorComplemento("No se pudo consultar el sumario BOE de "+fecha.isoformat()+".") from e
    except (OSError,ValueError) as e:
        raise api.ErrorComplemento("No se pudo consultar el sumario BOE de "+fecha.isoformat()+".") from e
    return _parsear_sumario_indices(xml,fecha)


def _ampliar_calendario_boe(ctx,anterior,hasta):
    previo=anterior or dict(version=1,hasta=_CALENDARIO_HASTA,ordenes=[])
    _validar_extension_boe(previo)
    inicio=_fecha_cert(previo["hasta"])+timedelta(days=1)
    fin=_fecha_cert(hasta)
    if not inicio<=fin<date.today() or (fin-inicio).days>=31:
        raise api.ErrorComplemento("Consulte de uno a 31 días completos consecutivos, hasta ayer.")
    nuevas=[]
    publicaciones=list(previo["ordenes"])
    dia=inicio
    while dia<=fin:
        for orden,titulo in _leer_sumario_indices(dia):
            if any(o["orden"]==orden for o in publicaciones):
                raise api.ErrorComplemento("Orden repetida en los sumarios: "+orden+".")
            html=_leer_boe(ctx,orden)
            if orden not in html:
                raise api.ErrorComplemento("El documento no corresponde a "+orden+".")
            try:
                serie=_parsear_indices_boe(html)
            except api.ErrorComplemento:
                # Una corrección parcial o ajena a la serie general no se
                # puede interpretar con seguridad: no avanzar la cobertura.
                raise api.ErrorComplemento("La orden "+orden+" requiere revisar manualmente el ámbito y sus tablas. Calendario no actualizado.") from None
            claves=sorted(m+":"+k for m,k in serie if "2021-01"<=m<=dia.strftime("%Y-%m"))
            if not claves:
                raise api.ErrorComplemento("La orden no aporta índices generales en el ámbito histórico.")
            # Se conserva una nueva publicación por clave, incluso si corrige
            # un mes previo. Nunca se cambia el documento de origen.
            e=dict(orden=orden,publicacion=dia.isoformat(),sha256=hashlib.sha256(html.encode("utf-8")).hexdigest(),claves=claves)
            publicaciones.append(e)
            nuevas.append((e,titulo))
        dia+=timedelta(days=1)
    ext=dict(version=1,hasta=fin.isoformat(),ordenes=sorted(publicaciones,key=lambda e:(e["publicacion"],e["orden"])))
    return _validar_extension_boe(ext),nuevas


def actualizar_calendario_boe(ctx):
    p=ctx.presupuesto
    if p.estado!="ejecutado":
        raise api.ErrorComplemento("La actualización del calendario requiere una obra en ejecución.")
    a=dict(p.ajustes)
    anterior=_leer_extension_boe(a)
    desde=_fecha_cert(anterior["hasta"] if anterior else _CALENDARIO_HASTA)+timedelta(days=1)
    ultimo=min(desde+timedelta(days=30),date.today()-timedelta(days=1))
    if ultimo<desde:
        ctx.avisar("El calendario ya cubre todos los días completos.")
        return
    datos=ctx.pedir_datos("Actualizar calendario histórico BOE",[
        api.Dato("hasta","Último día a consultar (AAAA-MM-DD)", "texto",ultimo.isoformat()),
        api.Dato("confirmar","Autorizo la consulta de los sumarios y órdenes públicas del BOE", "si_no",False)],
        texto="Consulta consecutiva desde "+desde.isoformat()+", máximo 31 días. Se guardarán las nuevas órdenes "
              "por fecha de publicación, sin cambiar las revisiones registradas. Una orden no reconocida bloquea la ampliación.")
    if datos is None or datos.get("confirmar") is not True:
        return
    extension,nuevas=_ampliar_calendario_boe(ctx,anterior,datos["hasta"])
    resumen="\n".join(e["publicacion"]+" — "+e["orden"]+" ("+str(len(e["claves"]))+" índices): "+t
                       for e,t in nuevas)
    if not ctx.preguntar("Cobertura propuesta hasta "+extension["hasta"]+". "
            "Nuevas publicaciones: "+str(len(nuevas))+".\n"+resumen+
            "\nConfirme que las tablas corresponden a materiales generales y que no hay correcciones relevantes no identificadas. ¿Guardar?"):
        return
    if dict(ctx.presupuesto.ajustes)!=a:
        raise api.ErrorComplemento("Los ajustes han cambiado. Vuelva a abrir la acción.")
    ctx.guardar_ajustes_obra({**a,_EXTENSION_BOE:_json_cert(extension)},esperados=a)
    ctx.avisar("Calendario BOE actualizado hasta "+extension["hasta"]+".")


# Abonos a cuenta de operaciones preparatorias (LCSP art. 240.2;
# RGLCAP arts. 155–157). Registro auxiliar, no contabilización de pagos.
_ABONO = "cert_abono_"
_TIPOS_ABONO = ("Materiales acopiados","Instalaciones","Equipos")


def _positivo_abono(v):
    x = _importe_mov(v)
    if x < 0:
        raise api.ErrorComplemento("Los importes del abono deben ser no negativos.")
    return x


def _limite_abono(datos):
    from decimal import ROUND_FLOOR
    tipo = datos.get("tipo")
    if tipo not in _TIPOS_ABONO:
        raise api.ErrorComplemento("Tipo de operación preparatoria no válido.")
    referencia = _texto_mov(datos.get("valoracion_ref"),"Referencia de valoración o memoria",200)
    if tipo == _TIPOS_ABONO[0]:
        coste = _positivo_abono(datos.get("coste_inicial"))
        coef = _numero_revision(datos.get("coef"),Decimal("0.00000001"),10)
        gg = _numero_revision(datos.get("gg"),0,100)
        bi = _numero_revision(datos.get("bi"),0,100)
        modo = datos.get("modo_coste")
        info = dict(coste_inicial=str(coste),coef=str(coef.normalize()),gg=str(gg.normalize()),bi=str(bi.normalize()),modo_coste=modo)
        if modo == "Dirección de obra":
            precio = _positivo_abono(datos.get("precio_unidades"))
            if coste > precio*Decimal("0.50"):
                raise api.ErrorComplemento("Coste fijado por dirección superior al 50 % del precio de las unidades correspondientes.")
            info["precio_unidades"]=str(precio)
        elif modo != "Coste inicial de proyecto":
            raise api.ErrorComplemento("Indique el origen documentado del coste inicial.")
        valor=coste*coef*(1+(gg+bi)/100)
        maximo=valor*Decimal("0.75")
        info["valor_material"]=str(_red_cert(valor))
    else:
        # Importe proporcional de amortización fiscal acreditado por memoria,
        # no se presupone una tasa de amortización de un equipo.
        amortizacion=_positivo_abono(datos.get("amortizacion_fiscal"))
        pendiente=_positivo_abono(datos.get("pendiente"))
        tope=pendiente*(Decimal("0.50") if tipo==_TIPOS_ABONO[1] else Decimal("0.20"))
        maximo=min(amortizacion,tope)
        info=dict(amortizacion_fiscal=str(amortizacion),pendiente=str(pendiente))
    credito=_positivo_abono(datos.get("credito_base"))
    maximo=min(maximo,credito).quantize(Decimal("0.01"),rounding=ROUND_FLOOR)
    return dict(**info,valoracion_ref=referencia,credito_base=str(credito),maximo=str(maximo))


def _saldo_abono(previos,numero):
    original=previos[numero-1]
    activos=_abonos_activos(previos)
    if original not in activos:
        return Decimal("0.00"),Decimal("0.00")
    reintegros=[x for x in activos if x["clase"]=="reintegro" and x["abono"]==numero]
    return tuple(_decimal_cert(original[k])-sum((_decimal_cert(x[k]) for x in reintegros),Decimal(0)) for k in ("base","iva"))


def _validar_abono(datos,contrato,registros,previos):
    if not isinstance(datos,dict) or datos.get("version")!=1 or type(datos.get("numero")) is not int or datos["numero"]!=len(previos)+1 or datos.get("contrato")!=contrato:
        raise api.ErrorComplemento("Numeración o contrato del abono inconsistente.")
    clase=datos.get("clase")
    fecha=_fecha_cert(datos.get("fecha"))
    referencia=_texto_mov(datos.get("referencia"),"Documento único",160)
    motivo=_texto_mov(datos.get("motivo"),"Motivo",600)
    if datos.get("confirmado") is not True:
        raise api.ErrorComplemento("Confirme la documentación justificativa.")
    if any(x["referencia"].casefold()==referencia.casefold() for x in previos):
        raise api.ErrorComplemento("Documento de abono o reintegro duplicado.")
    if clase in ("plan","liberacion","reversion"):
        return _validar_gestion_abono(datos,contrato,previos,fecha,referencia,motivo)
    base,iva=(_positivo_abono(datos.get(k)) for k in ("base","iva"))
    if base<=0:
        raise api.ErrorComplemento("La base debe ser positiva.")
    cert=datos.get("certificacion",0)
    if type(cert) is not int or not 0<=cert<=len(registros):
        raise api.ErrorComplemento("Certificación no válida.")
    huella=registros[cert-1][0]["huella"] if cert else ""
    if cert and fecha<_fecha_cert(registros[cert-1][0]["hasta"]):
        raise api.ErrorComplemento("Documento anterior al cierre de su certificación.")
    comun=dict(version=1,numero=datos["numero"],contrato=contrato,clase=clase,fecha=fecha.isoformat(),
               referencia=referencia,motivo=motivo,base=str(base),iva=str(iva),certificacion=cert,huella_cert=huella,confirmado=True)
    if clase=="abono":
        tipo=datos.get("tipo")
        lote=_texto_mov(datos.get("lote"),"Lote u operación inequívoca",100)
        if any(x["clase"]=="abono" and x["lote"].casefold()==lote.casefold() for x in _abonos_activos(previos)):
            raise api.ErrorComplemento("La operación ya tiene un abono; no se admite duplicar su valoración.")
        for k in ("pliego","autorizacion","posesion","recepcion","conservacion","plan_confirmado","no_solapado"):
            if datos.get(k) is not True:
                raise api.ErrorComplemento("Falta acreditar las condiciones del pliego, autorización, posesión, recepción, conservación, devolución o ausencia de solapamiento.")
        plan=_texto_mov(datos.get("plan"),"Plan de devolución conforme por el contratista",200)
        garantia_ref=_texto_mov(datos.get("garantia_ref"),"Garantía constituida",160)
        if any(x["clase"]=="abono" and x["garantia_ref"].casefold()==garantia_ref.casefold() for x in previos):
            raise api.ErrorComplemento("La garantía ya está asignada a otro abono; requiere reparto documentado independiente.")
        garantia=_positivo_abono(datos.get("garantia"))
        credito_total=_positivo_abono(datos.get("credito_total"))
        if garantia<base+iva or credito_total<base+iva:
            raise api.ErrorComplemento("La garantía y el crédito disponible deben cubrir el total documentado, incluido el IVA consignado.")
        calculo=_limite_abono(datos)
        maximo=_decimal_cert(calculo["maximo"])
        if tipo=="Instalaciones":
            # Los gastos generales pendientes son un fondo común. Criterio
            # conservador: no volver a utilizarlo mientras haya saldo.
            if any(x["clase"]=="abono" and x["tipo"]==tipo and any(_saldo_abono(previos,x["numero"])) for x in previos):
                raise api.ErrorComplemento("Existe un abono de instalaciones pendiente: requiere valoración conjunta del fondo común.")
        if base>maximo:
            raise api.ErrorComplemento("El abono supera el máximo reglamentario o el crédito disponible.")
        recuperable=datos.get("recuperable")
        if type(recuperable) is not bool or (tipo=="Materiales acopiados" and recuperable):
            raise api.ErrorComplemento("Clasificación de recuperabilidad no válida.")
        return dict(**comun,**calculo,tipo=tipo,lote=lote,plan=plan,garantia_ref=garantia_ref,
                    garantia=str(garantia),credito_total=str(credito_total),recuperable=recuperable,
                    **{k:True for k in ("pliego","autorizacion","posesion","recepcion","conservacion","plan_confirmado","no_solapado")})
    if clase!="reintegro":
        raise api.ErrorComplemento("Clase de movimiento de abonos no válida.")
    n=datos.get("abono")
    if type(n) is not int or not 1<=n<=len(previos) or previos[n-1]["clase"]!="abono":
        raise api.ErrorComplemento("Abono de origen no válido.")
    original=previos[n-1]
    if original not in _abonos_activos(previos):
        raise api.ErrorComplemento("Abono revertido.")
    if not cert or fecha<_fecha_cert(original["fecha"]):
        raise api.ErrorComplemento("El reintegro exige certificación registrada y fecha posterior o igual al abono.")
    if any(x["clase"]=="reintegro" and x["abono"]==n and (x["certificacion"]>cert or _fecha_cert(x["fecha"])>fecha) for x in _abonos_activos(previos)):
        raise api.ErrorComplemento("Registre los reintegros en orden cronológico por abono.")
    if any(fecha<_fecha_cert(x["fecha"]) for x in _gestiones_lote(previos,n)):
        raise api.ErrorComplemento("Reintegro anterior a otra gestión registrada del lote.")
    if original["certificacion"]>cert:
        raise api.ErrorComplemento("La certificación de reintegro precede a la de abono.")
    saldo, saldo_iva=_saldo_abono(previos,n)
    if base>saldo or iva>saldo_iva or (base==saldo and iva!=saldo_iva):
        raise api.ErrorComplemento("El reintegro supera el saldo o deja IVA sin base pendiente.")
    disponible=registros[cert-1][2]
    otros=[x for x in _abonos_activos(previos) if x["clase"]=="reintegro" and x["certificacion"]==cert]
    if base+sum((_decimal_cert(x["base"]) for x in otros),Decimal(0))>disponible[5] or iva+sum((_decimal_cert(x["iva"]) for x in otros),Decimal(0))>disponible[6]:
        raise api.ErrorComplemento("Los reintegros superan la base o IVA de la certificación original.")
    if datos.get("plan_aplicado") is not True:
        raise api.ErrorComplemento("Acredite el reintegro conforme al plan o su modificación autorizada.")
    detalle={}
    plan=_ultimo_plan_abono(previos,n)
    if plan:
        if fecha<_fecha_cert(plan["fecha"]):
            raise api.ErrorComplemento("Reintegro anterior al plan vigente registrado.")
        deducido=tuple(_decimal_cert(plan[k])-s for k,s in zip(("saldo_base","saldo_iva"),(saldo,saldo_iva)))
        previsto=tuple(sum((_decimal_cert(e[k]) for e in plan["plazos"] if e["fecha"]<=fecha.isoformat()),Decimal(0)) for k in ("base","iva"))
        if any(d+v>t for d,v,t in zip(deducido,(base,iva),previsto)):
            if datos.get("anticipo_autorizado") is not True:
                raise api.ErrorComplemento("Reintegro anticipado respecto al plan: exige acuerdo autorizado.")
            detalle["anticipo_autorizado"]=True
            detalle["acuerdo_anticipo"]=_texto_mov(datos.get("acuerdo_anticipo"),"Acuerdo de reintegro anticipado",160)
        detalle["plan_numero"]=plan["numero"]
    return dict(**comun,abono=n,plan_aplicado=True,**detalle)


def _abonos_cuenta(ajustes,contrato,registros):
    filas=[]
    for k,v in ajustes.items():
        if not k.startswith(_ABONO):
            continue
        try:
            d=json.loads(v)
            if type(d.get("numero")) is not int or k!=_ABONO+str(d["numero"]):
                raise ValueError()
            filas.append(d)
        except (ValueError,TypeError,AttributeError) as e:
            raise api.ErrorComplemento("Registro de abonos ilegible.") from e
    resultado=[]
    for d in sorted(filas,key=lambda x:x["numero"]):
        validado=_validar_abono(d,contrato,registros,resultado)
        if validado!=d:
            raise api.ErrorComplemento("Registro de abono o reintegro inconsistente.")
        resultado.append(validado)
    return resultado


def _totales_abonos(abonos):
    return tuple(sum((_decimal_cert(x[k])*(1 if x["clase"]=="abono" else -1) for x in _abonos_activos(abonos)),Decimal(0)) for k in ("base","iva"))


def _guardar_abono(ctx,p,clase,datos):
    a=dict(p.ajustes)
    if p.estado!="ejecutado" or p.moneda.nombre not in ("Euro","Euros") or p.decimales!=2:
        raise api.ErrorComplemento("El registro exige obra en ejecución, euros y céntimos.")
    contrato,registros=_contrato_y_registros(a)
    previos=_abonos_cuenta(a,contrato,registros)
    d=_validar_abono({**datos,"clase":clase,"version":1,"numero":len(previos)+1,"contrato":contrato},contrato,registros,previos)
    movimientos=_movimientos_cert(a,contrato,registros)
    for x in _revisiones_activas(movimientos):
        n=x["certificacion"]
        if _abonos_relevantes(previos,n)!=_abonos_relevantes([*previos,d],n):
            raise api.ErrorComplemento("El abono/reintegro altera una base de revisión activa o su acumulado. Revierta primero las revisiones incompatibles.")
    ded=_deducciones_cert(a,contrato,registros,movimientos,[*previos,d])
    _tramites_cert(a,contrato,registros,movimientos,[*previos,d],ded)
    if not ctx.preguntar(("Máximo comprobado: "+d["maximo"]+" €. " if clase=="abono" else "")+
            "Registrar "+clase+"; documento "+d["referencia"]+". No registra pagos. ¿Continuar?"):
        return
    if dict(ctx.presupuesto.ajustes)!=a:
        raise api.ErrorComplemento("Los datos han cambiado; vuelva a abrir la acción.")
    ctx.guardar_ajustes_obra({**a,_ABONO+str(d["numero"]):_json_cert(d)},esperados=a)
    ctx.avisar("Movimiento auxiliar de abonos registrado.")


def registrar_abono_cuenta(ctx):
    p=ctx.presupuesto
    contrato,registros=_contrato_y_registros(p.ajustes)
    nums=["0"]+[str(r["numero"]) for r,_,_ in registros]
    d=ctx.pedir_datos("Abono a cuenta por operación preparatoria",[
        api.Dato("tipo","Tipo","opcion",_TIPOS_ABONO[0],opciones=_TIPOS_ABONO),
        api.Dato("lote","Lote u operación única","texto",""),
        api.Dato("certificacion","Certificación (0: relación independiente)","opcion","0",opciones=nums),
        api.Dato("valoracion_ref","Referencia de valoración o memoria explicativa","texto",""),
        api.Dato("recuperable","Instalación o equipo recuperable","si_no",False)])
    if d is None:
        return
    if d["tipo"]==_TIPOS_ABONO[0]:
        campos=[api.Dato("modo_coste","Origen del coste","opcion","Coste inicial de proyecto",opciones=("Coste inicial de proyecto","Dirección de obra")),
            api.Dato("coste_inicial","Coste inicial total del lote (€)","numero",0),
            api.Dato("precio_unidades","Precio total unidades (si fija dirección) (€)","numero",0),
            api.Dato("coef","Coeficiente de adjudicación","numero",1,decimales=8),
            api.Dato("gg","Gastos generales (%)","numero",13),api.Dato("bi","Beneficio industrial (%)","numero",6)]
    else:
        campos=[api.Dato("amortizacion_fiscal","Amortización proporcional según memoria (€)","numero",0),
            api.Dato("pendiente","GG pendientes si instalaciones; unidades pendientes necesarias si equipos (€)","numero",0)]
    campos += [api.Dato("credito_base","Crédito disponible aplicable sin IVA (€)","numero",0),
        api.Dato("credito_total","Crédito total disponible para el abono (€)","numero",0),
        api.Dato("base","Abono reconocido sin IVA (€)","numero",0),
        api.Dato("iva","IVA consignado en documento (€)","numero",0),
        api.Dato("garantia_ref","Referencia única de garantía constituida","texto",""),
        api.Dato("garantia","Garantía constituida (€)","numero",0),
        api.Dato("plan","Referencia del plan de devolución","texto",""),
        *[api.Dato(k,t,"si_no",False) for k,t in (
            ("pliego","Conforme al pliego"),("autorizacion","Autorización acreditada"),("posesion","Petición y propiedad/posesión acreditadas"),
            ("recepcion","Recepción útil y ubicación autorizada"),("conservacion","Conservación y custodia acreditadas"),
            ("plan_confirmado","Plan de devolución conforme por el contratista"),("no_solapado","Valoración y crédito no duplicados con otros abonos"))],
        *_campos_documento_mov()]
    r=ctx.pedir_datos("Valoración y garantía del abono",campos,texto="Arts. 155–157 RGLCAP. Importe e IVA reconocidos documentalmente. No es un pago ni obra ejecutada.")
    if r is not None:
        _guardar_abono(ctx,p,"abono",{**d,**r,"certificacion":int(d["certificacion"])})


def amortizar_abono_cuenta(ctx):
    p=ctx.presupuesto
    contrato,registros=_contrato_y_registros(p.ajustes)
    abonos=_abonos_cuenta(p.ajustes,contrato,registros)
    opciones=[str(x["numero"])+" — "+x["lote"]+"; saldo "+str(_saldo_abono(abonos,x["numero"])[0])+" €"
              for x in abonos if x["clase"]=="abono" and any(_saldo_abono(abonos,x["numero"]))]
    nums=[str(r["numero"]) for r,_,_ in registros]
    if not opciones or not nums:
        raise api.ErrorComplemento("Se necesita un abono pendiente y una certificación registrada.")
    r=ctx.pedir_datos("Reintegro de abono a cuenta",[
        api.Dato("abono","Abono de origen","opcion",opciones[0],opciones=opciones),
        api.Dato("certificacion","Certificación que contiene la deducción","opcion",nums[-1],opciones=nums),
        api.Dato("base","Reintegro sin IVA (€)","numero",0),api.Dato("iva","IVA del reintegro según documento (€)","numero",0),
        api.Dato("plan_aplicado","Conforme al plan de devolución o cambio autorizado","si_no",False),
        api.Dato("anticipo_autorizado","Si se adelanta al plan: acuerdo de órgano de contratación","si_no",False),
        api.Dato("acuerdo_anticipo","Referencia del acuerdo de reintegro anticipado","texto",""),
        *_campos_documento_mov()],texto="No modifica mediciones, no cancela garantías y no registra pagos.")
    if r is not None:
        _guardar_abono(ctx,p,"reintegro",{**r,"abono":int(r["abono"].split(" — ",1)[0]),"certificacion":int(r["certificacion"])})


def informe_abonos_cuenta(p):
    titulo="Abonos a cuenta, acopios y reintegros"
    a=p.ajustes
    if not any(k.startswith(_ABONO) for k in a):
        return api.Documento(titulo,[_cabecera(p),api.Parrafo("No hay abonos a cuenta registrados.")])
    contrato,registros=_contrato_y_registros(a)
    abonos=_abonos_cuenta(a,contrato,registros)
    bloques=[_cabecera(p),api.Parrafo("Registro auxiliar de abonos, reintegros y gestiones documentadas; no acredita por sí mismo pagos, cancelaciones de garantía ni recepción de obra.")]
    for x in abonos:
        if x["clase"]!="abono":
            continue
        n=x["numero"]
        saldo,iva=_saldo_abono(abonos,n)
        revertido=x not in _abonos_activos(abonos)
        bloques.extend([api.Titulo(str(n)+" — "+x["lote"]+" ("+x["tipo"]+")",2),
            api.Campos([("Documento",x["referencia"]),("Fecha",x["fecha"]),("Valoración",x["valoracion_ref"]),
                ("Máximo calculado sin IVA (€)",x["maximo"]),("Abono sin IVA (€)",x["base"]),("IVA (€)",x["iva"]),
                ("Garantía constituida (€)",x["garantia"]),("Referencia garantía",x["garantia_ref"]),("Plan devolución",x["plan"]),
                ("Recuperable","Sí" if x["recuperable"] else "No"),("Saldo sin IVA (€)",str(saldo)),("Saldo IVA (€)",str(iva)),
                ("Reintegro acumulado con IVA (€)",str(Decimal(0) if revertido else _decimal_cert(x["base"])+_decimal_cert(x["iva"])-saldo-iva)),
                ("Estado","Revertido" if revertido else "Vigente"),
                ("Garantía cancelada documentada (€)",str(_garantia_cancelada(abonos,n))),
                ("Garantía pendiente de cancelación (€)",str(_decimal_cert(x["garantia"])-_garantia_cancelada(abonos,n)))]),
            api.Tabla([api.Columna("Fecha",20),api.Columna("Certificación",15),api.Columna("Documento",35),
                api.Columna("Reintegro base (€)",15,"derecha",2),api.Columna("IVA (€)",15,"derecha",2)],
                [[y["fecha"],y["certificacion"],y["referencia"],float(_decimal_cert(y["base"])),float(_decimal_cert(y["iva"]))]
                 for y in _abonos_activos(abonos) if y["clase"]=="reintegro" and y["abono"]==n])])
        plan=_ultimo_plan_abono(abonos,n)
        if plan:
            bloques.extend([api.Titulo("Plan vigente n.º "+str(plan["numero"]),3),
                api.Tabla([api.Columna("Vencimiento",40),api.Columna("Base (€)",30,"derecha",2),api.Columna("IVA (€)",30,"derecha",2)],
                    [[e["fecha"],float(_decimal_cert(e["base"])),float(_decimal_cert(e["iva"]))] for e in plan["plazos"]])])
            corte=max([plan["fecha"]]+[r["hasta"] for r,_,_ in registros]+[y["fecha"] for y in _gestiones_lote(abonos,n)])
            vencido=tuple(max(Decimal(0),sum((_decimal_cert(e[k]) for e in plan["plazos"] if e["fecha"]<=corte),Decimal(0))-
                (_decimal_cert(plan[sk])-s)) for k,sk,s in (("base","saldo_base",saldo),("iva","saldo_iva",iva)))
            bloques.append(api.Parrafo("Pendiente vencido a "+corte+": "+str(vencido[0])+" € sin IVA; IVA "+str(vencido[1])+" €."))
        gestiones=[y for y in abonos if y["clase"] in ("plan","liberacion","reversion") and y["abono"]==n]
        if gestiones:
            bloques.extend([api.Titulo("Historial documental",3),api.Tabla([api.Columna("Fecha",18),api.Columna("Tipo",20),api.Columna("Documento",42),api.Columna("Importe liberado (€)",20,"derecha",2)],
                [[y["fecha"],y["clase"],y["referencia"],float(_decimal_cert(y["importe"])) if y["clase"]=="liberacion" else None] for y in gestiones])])
    b,i=_totales_abonos(abonos)
    bloques.extend([api.Titulo("Saldo conjunto",2),api.Campos([("Pendiente sin IVA (€)",str(b)),("IVA pendiente (€)",str(i)),("Total pendiente (€)",str(b+i))]),
        api.Parrafo("El reintegro permite solicitar cancelación total o parcial de garantía (art. 157.2 RGLCAP). Solo se registra la cancelación respaldada por documento; el informe no la tramita. "
                    "La revisión ordinaria con abonos revisables utiliza el líquido conciliado de las certificaciones si se cumplen los requisitos del flujo específico.")])
    return api.Documento(titulo,bloques,horizontal=True)


# Gestión documental de planes, cancelaciones y reversiones.
def _abonos_activos(movimientos):
    anulados={x["anula"] for x in movimientos if x["clase"]=="reversion"}
    return [x for x in movimientos if x["clase"] in ("abono","reintegro") and x["numero"] not in anulados]


def _ultimo_plan_abono(previos,n):
    return next((x for x in reversed(previos) if x["clase"]=="plan" and x["abono"]==n),None)


def _garantia_cancelada(previos,n):
    return sum((_decimal_cert(x["importe"]) for x in previos if x["clase"]=="liberacion" and x["abono"]==n),Decimal("0.00"))


def _gestiones_lote(previos,n):
    return [x for x in previos if x["numero"]==n or x.get("abono")==n]


def _validar_gestion_abono(datos,contrato,previos,fecha,referencia,motivo):
    from decimal import ROUND_FLOOR
    clase=datos["clase"]
    n=datos.get("abono")
    if type(n) is not int or not 1<=n<=len(previos) or previos[n-1]["clase"]!="abono":
        raise api.ErrorComplemento("Abono de origen no válido.")
    original=previos[n-1]
    if original not in _abonos_activos(previos):
        raise api.ErrorComplemento("Abono revertido.")
    lote=_gestiones_lote(previos,n)
    if any(fecha<_fecha_cert(x["fecha"]) for x in lote):
        raise api.ErrorComplemento("Documento anterior a otra gestión registrada del lote.")
    saldo,iva=_saldo_abono(previos,n)
    comun=dict(version=1,numero=datos["numero"],contrato=contrato,clase=clase,abono=n,
        fecha=fecha.isoformat(),referencia=referencia,motivo=motivo,confirmado=True)
    if clase=="plan":
        if saldo<=0 or datos.get("acuerdo_plan") is not True:
            raise api.ErrorComplemento("Plan de devolución sin saldo o sin conformidad documentada.")
        filas=datos.get("plazos")
        if not isinstance(filas,list) or not 1<=len(filas)<=120:
            raise api.ErrorComplemento("Indique de uno a 120 vencimientos.")
        plazos=[]
        anterior=""
        for fila in filas:
            if not isinstance(fila,dict):
                raise api.ErrorComplemento("Vencimiento no válido.")
            dia=_fecha_cert(fila.get("fecha")).isoformat()
            b,i=(_positivo_abono(fila.get(k)) for k in ("base","iva"))
            if dia<fecha.isoformat() or dia<=anterior or b<=0:
                raise api.ErrorComplemento("Vencimientos positivos, únicos y cronológicos, no anteriores al plan.")
            plazos.append(dict(fecha=dia,base=str(b),iva=str(i)))
            anterior=dia
        if tuple(sum((_decimal_cert(e[k]) for e in plazos),Decimal(0)) for k in ("base","iva"))!=(saldo,iva):
            raise api.ErrorComplemento("La suma del plan debe coincidir con el saldo pendiente de base e IVA.")
        return dict(**comun,saldo_base=str(saldo),saldo_iva=str(iva),plazos=plazos,acuerdo_plan=True)
    if clase=="liberacion":
        garantia=_decimal_cert(original["garantia"])
        total=_decimal_cert(original["base"])+_decimal_cert(original["iva"])
        pendiente=saldo+iva
        # Cota proporcional conservadora, nunca deja descubierto el saldo.
        maximo=min(garantia-pendiente,garantia*(total-pendiente)/total).quantize(Decimal("0.01"),rounding=ROUND_FLOOR)
        disponible=maximo-_garantia_cancelada(previos,n)
        importe=_positivo_abono(datos.get("importe"))
        if not 0<importe<=disponible or datos.get("cancelacion_acreditada") is not True:
            raise api.ErrorComplemento("Cancelación no acreditada o superior al importe liberable por reintegros.")
        return dict(**comun,importe=str(importe),maximo_disponible=str(disponible),cancelacion_acreditada=True)
    anula=datos.get("anula")
    if type(anula) is not int or not 1<=anula<=len(previos):
        raise api.ErrorComplemento("Movimiento a revertir no válido.")
    x=previos[anula-1]
    activos=_abonos_activos(previos)
    if x not in activos or x not in lote:
        raise api.ErrorComplemento("Movimiento ya revertido o ajeno al abono.")
    # Solo se revierte el último movimiento económico activo, sin gestiones
    # dependientes posteriores (planes o cancelaciones).
    if any(y["numero"]>anula and (y in activos or y["clase"] in ("plan","liberacion")) for y in lote):
        raise api.ErrorComplemento("Existen movimientos o gestiones dependientes posteriores; requiere rectificación individual.")
    if x["clase"]=="abono" and any(y["clase"]=="liberacion" for y in lote):
        raise api.ErrorComplemento("Abono con garantía cancelada; requiere rectificación individual.")
    return dict(**comun,anula=anula)


def _opciones_gestion_abono(p):
    contrato,registros=_contrato_y_registros(p.ajustes)
    movs=_abonos_cuenta(p.ajustes,contrato,registros)
    opciones=[str(x["numero"])+" — "+x["lote"] for x in _abonos_activos(movs) if x["clase"]=="abono"]
    if not opciones:
        raise api.ErrorComplemento("No hay abonos vigentes.")
    return movs,opciones


def plan_devolucion_abono(ctx):
    p=ctx.presupuesto
    movs,opciones=_opciones_gestion_abono(p)
    d=ctx.pedir_datos("Plan de devolución",[
        api.Dato("abono","Abono de origen","opcion",opciones[0],opciones=opciones),
        *_campos_documento_mov(),api.Dato("acuerdo_plan","Plan o modificación aprobada y conforme por el contratista","si_no",False)])
    if d is None:
        return
    n=int(d["abono"].split(" — ",1)[0])
    saldo,iva=_saldo_abono(movs,n)
    if saldo<=0:
        raise api.ErrorComplemento("Abono sin saldo pendiente.")
    r=ctx.pedir_datos("Vencimientos del saldo pendiente",[
        api.Dato("plazos","Calendario documentado","tabla",[dict(fecha=d["fecha"],base=float(saldo),iva=float(iva))],
            columnas=[api.Dato("fecha","Fecha AAAA-MM-DD","texto"),api.Dato("base","Base (€)","numero",0,decimales=2),
                      api.Dato("iva","IVA (€)","numero",0,decimales=2)])],
        texto="Saldo pendiente: "+str(saldo)+" € más IVA "+str(iva)+" €. El plan sustituye al anterior solo para el saldo restante.")
    if r is not None:
        _guardar_abono(ctx,p,"plan",{**d,**r,"abono":n})


def liberar_garantia_abono(ctx):
    p=ctx.presupuesto
    movs,opciones=_opciones_gestion_abono(p)
    r=ctx.pedir_datos("Registro de cancelación de garantía",[
        api.Dato("abono","Abono de origen","opcion",opciones[0],opciones=opciones),
        api.Dato("importe","Importe de garantía cancelado (€)","numero",0),
        api.Dato("cancelacion_acreditada","Cancelación ya acreditada documentalmente","si_no",False),
        *_campos_documento_mov()],texto="No ordena la devolución ni cancelación. Comprueba el límite en función de reintegros registrados.")
    if r is not None:
        _guardar_abono(ctx,p,"liberacion",{**r,"abono":int(r["abono"].split(" — ",1)[0])})


def revertir_abono_cuenta(ctx):
    p=ctx.presupuesto
    movs,_=_opciones_gestion_abono(p)
    opciones=[str(x["numero"])+" — "+x["referencia"] for x in _abonos_activos(movs)]
    r=ctx.pedir_datos("Reversión documental de abono o reintegro",[
        api.Dato("anula","Movimiento original","opcion",opciones[-1],opciones=opciones),
        *_campos_documento_mov()],texto="No borra el original. Solo admite movimientos sin dependencias posteriores incompatibles.")
    if r is not None:
        n=int(r["anula"].split(" — ",1)[0])
        x=movs[n-1]
        _guardar_abono(ctx,p,"reversion",{**r,"anula":n,"abono":x["numero"] if x["clase"]=="abono" else x["abono"]})


# Revisión sobre el líquido de certificación con abonos revisables:
# anexo XI, notas 20–21 RGLCAP. Criterio interpretativo sobre acopios
# (Informe 6/2016 de la Comisión Consultiva de Andalucía, legislación anterior).
def _abonos_relevantes(abonos,cert):
    activos=_abonos_activos(abonos)
    revisables={x["numero"] for x in activos if x["clase"]=="abono" and not x["recuperable"]}
    resultado=[]
    for x in activos:
        n=x["numero"] if x["clase"]=="abono" else x["abono"]
        if n in revisables and x["certificacion"]<=cert:
            resultado.append({k:x[k] for k in ("numero","clase","certificacion","base","huella_cert","fecha","referencia")} |
                             {"abono":n})
    return resultado


def _contexto_abonos_revision(datos,abonos,registros,cert):
    if not isinstance(datos,dict) or datos.get("confirmado") is not True:
        raise api.ErrorComplemento("Confirme la clasificación, vinculación y criterio de revisión de abonos.")
    referencia=_texto_mov(datos.get("referencia"),"Referencia documental de abonos revisables",160)
    movimientos=_abonos_relevantes(abonos,cert)
    if not movimientos:
        raise api.ErrorComplemento("No existen abonos revisables vinculados al período o acumulado.")
    if any(x["certificacion"]==0 for x in movimientos):
        raise api.ErrorComplemento("Abono revisable independiente: falta vincularlo a una relación valorada registrada.")
    if not 1<=cert<=len(registros):
        raise api.ErrorComplemento("Certificación no válida.")
    filas=[]
    for r,_,m in registros[:cert]:
        n=r["numero"]
        if r["desde"][:7]!=r["hasta"][:7] and any(x["certificacion"]==n for x in movimientos):
            raise api.ErrorComplemento("Abonos en una certificación plurimensual: requiere desglose individual.")
        a=sum((_decimal_cert(x["base"]) for x in movimientos if x["clase"]=="abono" and x["certificacion"]==n),Decimal(0))
        b=sum((_decimal_cert(x["base"]) for x in movimientos if x["clase"]=="reintegro" and x["certificacion"]==n),Decimal(0))
        neto=m[5]+a-b
        if m[5]<0 or neto<0:
            raise api.ErrorComplemento("Líquido negativo: requiere conciliación individual.")
        filas.append(dict(certificacion=n,obra=str(_red_cert(m[5])),abonos=str(_red_cert(a)),reintegros=str(_red_cert(b)),
                          liquido=str(_red_cert(neto))))
    return dict(referencia=referencia,confirmado=True,movimientos=movimientos,filas=filas)


def _registros_netos_abonos(contexto,registros,cert):
    if not isinstance(contexto,dict) or contexto.get("confirmado") is not True:
        raise api.ErrorComplemento("Falta acreditar el criterio de revisión de abonos.")
    _texto_mov(contexto.get("referencia"),"Referencia documental",160)
    filas=contexto.get("filas")
    if not isinstance(filas,list) or len(filas)!=cert or not 1<=cert<=len(registros):
        raise api.ErrorComplemento("Desglose de abonos incompleto.")
    salida=[]
    for (r,co,m),e in zip(registros[:cert],filas):
        if not isinstance(e,dict) or e.get("certificacion")!=r["numero"]:
            raise api.ErrorComplemento("Numeración de abonos no válida.")
        obra,a,b,neto=(_positivo_abono(e.get(k)) for k in ("obra","abonos","reintegros","liquido"))
        if obra!=m[5] or obra+a-b!=neto:
            raise api.ErrorComplemento("El líquido de abonos no concilia con la certificación.")
        ms=list(m)
        ms[5]=neto
        salida.append((r,co,tuple(ms)))
    return salida


def _comprobar_abonos_revision(movimientos,abonos,registros,*,exigir=False):
    for x in _revisiones_activas(movimientos):
        cert=x["certificacion"]
        control=x["revision"].get("control_ordinario",{})
        contexto=control.get("abonos_revision")
        relevantes=_abonos_relevantes(abonos,cert)
        if contexto is not None:
            esperado=_contexto_abonos_revision(contexto,abonos,registros,cert)
            if contexto!=esperado:
                raise api.ErrorComplemento("La base líquida de abonos ha cambiado; no concilia con la revisión registrada.")
        elif relevantes and exigir:
            raise api.ErrorComplemento("La revisión requiere conciliar los abonos revisables y su acumulado. Revierta antes revisiones incompatibles.")


# Retenciones y deducciones de pago, separadas de rectificaciones de precio/IVA.
_DEDUCCION="cert_deduccion_"
_TIPOS_DEDUCCION=("Garantía definitiva por retención","Otra retención contractual","Penalidad","Otra deducción de pago")


def _deducciones_activas(filas):
    anuladas={x["anula"] for x in filas if x["clase"]=="reversion"}
    return [x for x in filas if x["clase"]!="reversion" and x["numero"] not in anuladas]


def _totales_deducciones(filas):
    return {tipo:sum((_decimal_cert(x["importe"])*(1 if x["clase"]=="deduccion" else -1)
                     for x in _deducciones_activas(filas) if x["tipo"]==tipo),Decimal(0))
            for tipo in _TIPOS_DEDUCCION}


def _saldo_retencion(filas,n):
    return _decimal_cert(filas[n-1]["importe"])-sum((_decimal_cert(y["importe"]) for y in _deducciones_activas(filas)
                                             if y["clase"]=="devolucion" and y["origen"]==n),Decimal(0))


def _bruto_cert_deducciones(registros,movimientos,abonos,n):
    m=registros[n-1][2]
    ajuste=sum((_decimal_cert(x["base"])+_decimal_cert(x["iva"]) for x in movimientos if x["certificacion"]==n),Decimal(0))
    anticipo=sum(((_decimal_cert(x["base"])+_decimal_cert(x["iva"]))*(1 if x["clase"]=="abono" else -1)
                   for x in _abonos_activos(abonos) if x["certificacion"]==n),Decimal(0))
    return m[5]+m[6]+ajuste+anticipo


def _validar_deduccion(d,contrato,registros,previos):
    if (not isinstance(d,dict) or d.get("version")!=1 or type(d.get("numero")) is not int
            or d["numero"]!=len(previos)+1 or d.get("contrato")!=contrato):
        raise api.ErrorComplemento("Numeración o contrato de deducción inconsistente.")
    clase=d.get("clase")
    fecha=_fecha_cert(d.get("fecha"))
    ref=_texto_mov(d.get("referencia"),"Documento de aplicación",160)
    motivo=_texto_mov(d.get("motivo"),"Motivo",600)
    if d.get("confirmado") is not True or any(x["referencia"].casefold()==ref.casefold() for x in previos):
        raise api.ErrorComplemento("Documento no confirmado o referencia repetida.")
    cert=d.get("certificacion",0)
    if type(cert) is not int or not 0<=cert<=len(registros):
        raise api.ErrorComplemento("Certificación no válida.")
    huella=registros[cert-1][0]["huella"] if cert else ""
    if cert and fecha<_fecha_cert(registros[cert-1][0]["hasta"]):
        raise api.ErrorComplemento("Documento anterior al cierre de certificación.")
    comun=dict(version=1,numero=d["numero"],contrato=contrato,clase=clase,fecha=fecha.isoformat(),
               referencia=ref,motivo=motivo,certificacion=cert,huella_cert=huella,confirmado=True)
    activos=_deducciones_activas(previos)
    if clase=="reversion":
        n=d.get("anula")
        if type(n) is not int or not 1<=n<=len(previos) or previos[n-1] not in activos:
            raise api.ErrorComplemento("Movimiento a revertir inexistente o ya revertido.")
        x=previos[n-1]
        if cert!=x["certificacion"] or fecha<_fecha_cert(x["fecha"]):
            raise api.ErrorComplemento("La reversión debe conservar certificación y respetar cronología.")
        if x["clase"]=="deduccion" and any(y.get("origen")==n for y in activos):
            raise api.ErrorComplemento("Revierta primero las devoluciones dependientes.")
        return dict(**comun,anula=n,tipo=x["tipo"],importe=x["importe"])
    importe=_positivo_abono(d.get("importe"))
    if importe<=0:
        raise api.ErrorComplemento("Importe positivo requerido.")
    if clase=="devolucion":
        n=d.get("origen")
        if type(n) is not int or not 1<=n<=len(previos) or previos[n-1] not in activos:
            raise api.ErrorComplemento("Retención de origen no vigente.")
        x=previos[n-1]
        if x["clase"]!="deduccion" or x["tipo"] not in _TIPOS_DEDUCCION[:2] or fecha<_fecha_cert(x["fecha"]):
            raise api.ErrorComplemento("Solo se devuelven retenciones vigentes con fecha posterior.")
        if cert and cert<x["certificacion"]:
            raise api.ErrorComplemento("La devolución precede a la certificación de retención.")
        if importe>_saldo_retencion(previos,n) or d.get("devolucion_acreditada") is not True:
            raise api.ErrorComplemento("Devolución no acreditada o superior al saldo retenido.")
        return dict(**comun,origen=n,tipo=x["tipo"],importe=str(importe),devolucion_acreditada=True)
    if clase!="deduccion" or not cert or d.get("tipo") not in _TIPOS_DEDUCCION:
        raise api.ErrorComplemento("Deducción requiere tipo y certificación registrados.")
    tipo=d["tipo"]
    if d.get("sin_cambio_iva") is not True or d.get("autorizada") is not True:
        raise api.ErrorComplemento("Confirme autorización y que no se modifica la base imponible ni el IVA.")
    acuerdo=_texto_mov(d.get("acuerdo"),"Cláusula o resolución que autoriza",160)
    limite=_positivo_abono(d.get("limite"))
    if limite<=0:
        raise api.ErrorComplemento("Importe total autorizado positivo requerido.")
    grupo=[x for x in activos if x["clase"]=="deduccion" and x["tipo"]==tipo and x["acuerdo"].casefold()==acuerdo.casefold()]
    if any(_decimal_cert(x["limite"])!=limite for x in grupo):
        raise api.ErrorComplemento("El importe autorizado del mismo acuerdo debe conservarse.")
    if importe+sum((_decimal_cert(x["importe"]) for x in grupo),Decimal(0))>limite:
        raise api.ErrorComplemento("La deducción supera el importe autorizado acumulado.")
    detalle={}
    if tipo==_TIPOS_DEDUCCION[0]:
        tasa=_numero_revision(d.get("tasa_garantia"),5,10)
        if tasa!=5 and d.get("complementaria") is not True:
            raise api.ErrorComplemento("La garantía superior al 5 % requiere complementaria documentada.")
        maximo=_red_cert(_decimal_cert(contrato[_CONTRATO_IMPORTE])*tasa/100)
        if limite>maximo or d.get("pcap_retencion") is not True:
            raise api.ErrorComplemento("Retención de garantía sin previsión de pliego o superior al máximo inicial.")
        total=sum((_decimal_cert(x["importe"]) for x in activos if x["clase"]=="deduccion" and x["tipo"]==tipo),Decimal(0))
        if total+importe>maximo:
            raise api.ErrorComplemento("El total de garantías retenidas supera el límite inicial.")
        detalle=dict(tasa_garantia=str(tasa.normalize()),complementaria=tasa!=5,pcap_retencion=True)
    return dict(**comun,tipo=tipo,importe=str(importe),acuerdo=acuerdo,limite=str(limite),
                sin_cambio_iva=True,autorizada=True,**detalle)


def _deducciones_cert(ajustes,contrato,registros,movimientos,abonos):
    filas=[]
    for k,v in ajustes.items():
        if not k.startswith(_DEDUCCION):
            continue
        try:
            d=json.loads(v)
            if type(d.get("numero")) is not int or k!=_DEDUCCION+str(d["numero"]):
                raise ValueError()
            filas.append(d)
        except (ValueError,TypeError,AttributeError) as e:
            raise api.ErrorComplemento("Registro de deducciones ilegible.") from e
    resultado=[]
    for d in sorted(filas,key=lambda x:x["numero"]):
        x=_validar_deduccion(d,contrato,registros,resultado)
        if x!=d:
            raise api.ErrorComplemento("Registro de deducción inconsistente.")
        resultado.append(x)
    activos=_deducciones_activas(resultado)
    for n in {x["certificacion"] for x in activos if x["clase"]=="deduccion"}:
        total=sum((_decimal_cert(x["importe"]) for x in activos if x["clase"]=="deduccion" and x["certificacion"]==n),Decimal(0))
        if total>_bruto_cert_deducciones(registros,movimientos,abonos,n):
            raise api.ErrorComplemento("Las deducciones superan el líquido disponible de la certificación; revise o revierta movimientos incompatibles.")
    return resultado


def _guardar_deduccion(ctx,p,clase,datos):
    a=dict(p.ajustes)
    if p.estado!="ejecutado" or p.moneda.nombre not in ("Euro","Euros") or p.decimales!=2:
        raise api.ErrorComplemento("El registro exige obra en ejecución, euros y céntimos.")
    contrato,registros=_contrato_y_registros(a)
    movs=_movimientos_cert(a,contrato,registros)
    abonos=_abonos_cuenta(a,contrato,registros)
    previos=_deducciones_cert(a,contrato,registros,movs,abonos)
    if clase=="deduccion" and datos.get("tipo")==_TIPOS_DEDUCCION[0] and any(x["tipo"]=="modificacion" for x in movs):
        raise api.ErrorComplemento("Garantía en contrato modificado: requiere conciliar el reajuste documentado fuera de este flujo.")
    d=_validar_deduccion({**datos,"clase":clase,"version":1,"numero":len(previos)+1,"contrato":contrato},contrato,registros,previos)
    nuevo={**a,_DEDUCCION+str(d["numero"]):_json_cert(d)}
    ded=_deducciones_cert(nuevo,contrato,registros,movs,abonos)
    _tramites_cert(nuevo,contrato,registros,movs,abonos,ded)
    if not ctx.preguntar("Registrar "+clase+" de "+d["importe"]+" € sin modificar base ni IVA. No acredita pago. ¿Continuar?"):
        return
    if dict(ctx.presupuesto.ajustes)!=a:
        raise api.ErrorComplemento("Los datos han cambiado; vuelva a abrir la acción.")
    ctx.guardar_ajustes_obra(nuevo,esperados=a)
    ctx.avisar("Movimiento documental de deducción registrado.")


def registrar_deduccion(ctx):
    p=ctx.presupuesto
    _,registros=_contrato_y_registros(p.ajustes)
    nums=[str(r["numero"]) for r,_,_ in registros]
    if not nums:
        raise api.ErrorComplemento("Registre primero una certificación.")
    d=ctx.pedir_datos("Retención o deducción de pago",[
        api.Dato("certificacion","Certificación","opcion",nums[-1],opciones=nums),
        api.Dato("tipo","Naturaleza","opcion",_TIPOS_DEDUCCION[0],opciones=_TIPOS_DEDUCCION),
        api.Dato("acuerdo","Cláusula o acuerdo de imposición","texto",""),
        api.Dato("limite","Importe total autorizado (€)","numero",0),
        api.Dato("importe","Deducción de esta certificación (€)","numero",0),
        api.Dato("tasa_garantia","Garantía total sobre adjudicación inicial (%)","numero",5,decimales=2),
        api.Dato("complementaria","Garantía complementaria prevista en el pliego","si_no",False),
        api.Dato("pcap_retencion","Pliego permite constitución por retención en precio","si_no",False),
        api.Dato("autorizada","Consta autorización o acuerdo ejecutivo aplicable","si_no",False),
        api.Dato("sin_cambio_iva","Confirmo que es una minoración de pago sin rectificar base imponible ni IVA","si_no",False),
        *_campos_documento_mov()],texto="Arts. 107–109 y 192–194 LCSP. No impone penalidades, calcula impuestos ni ejecuta pagos. "
          "Si la minoración modifica el precio o IVA, utilice rectificación económica documentada.")
    if d is not None:
        _guardar_deduccion(ctx,p,"deduccion",{**d,"certificacion":int(d["certificacion"])})


def _contexto_deducciones(p):
    contrato,registros=_contrato_y_registros(p.ajustes)
    movs=_movimientos_cert(p.ajustes,contrato,registros)
    return registros,_deducciones_cert(p.ajustes,contrato,registros,movs,_abonos_cuenta(p.ajustes,contrato,registros))


def devolver_retencion(ctx):
    p=ctx.presupuesto
    regs,filas=_contexto_deducciones(p)
    opciones=[str(x["numero"])+" — "+x["referencia"] for x in _deducciones_activas(filas)
              if x["clase"]=="deduccion" and x["tipo"] in _TIPOS_DEDUCCION[:2] and _saldo_retencion(filas,x["numero"])>0]
    if not opciones:
        raise api.ErrorComplemento("No hay retenciones pendientes de devolución.")
    nums=["0"]+[str(r["numero"]) for r,_,_ in regs]
    d=ctx.pedir_datos("Devolución documentada de retención",[
        api.Dato("origen","Retención original","opcion",opciones[0],opciones=opciones),
        api.Dato("certificacion","Certificación (0: devolución independiente)","opcion","0",opciones=nums),
        api.Dato("importe","Importe reconocido a devolver (€)","numero",0),
        api.Dato("devolucion_acreditada","Consta acuerdo de devolución aplicable","si_no",False),
        *_campos_documento_mov()],texto="No implica transferencia ni cancelación automática de garantía.")
    if d is not None:
        _guardar_deduccion(ctx,p,"devolucion",{**d,"origen":int(d["origen"].split(" — ",1)[0]),"certificacion":int(d["certificacion"])})


def revertir_deduccion(ctx):
    p=ctx.presupuesto
    _,filas=_contexto_deducciones(p)
    opciones=[str(x["numero"])+" — "+x["referencia"] for x in _deducciones_activas(filas)]
    if not opciones:
        raise api.ErrorComplemento("No hay movimientos vigentes.")
    d=ctx.pedir_datos("Reversión documental",[
        api.Dato("anula","Movimiento original","opcion",opciones[-1],opciones=opciones),*_campos_documento_mov()])
    if d is not None:
        n=int(d["anula"].split(" — ",1)[0])
        _guardar_deduccion(ctx,p,"reversion",{**d,"anula":n,"certificacion":filas[n-1]["certificacion"]})


def informe_deducciones(p):
    titulo="Retenciones, penalidades y deducciones"
    if not any(k.startswith(_DEDUCCION) for k in p.ajustes):
        return api.Documento(titulo,[_cabecera(p),api.Parrafo("No hay deducciones registradas.")])
    regs,filas=_contexto_deducciones(p)
    contrato,_=_contrato_y_registros(p.ajustes)
    movs=_movimientos_cert(p.ajustes,contrato,regs)
    abonos=_abonos_cuenta(p.ajustes,contrato,regs)
    activos=_deducciones_activas(filas)
    bloques=[_cabecera(p),api.Parrafo("Registro de minoraciones de pago y devoluciones documentadas. No modifica la base imponible ni acredita pagos."),
        api.Tabla([api.Columna("N.º",6),api.Columna("Fecha",13),api.Columna("Cert.",7),api.Columna("Concepto",26),
                   api.Columna("Documento",25),api.Columna("Importe (€)",13,"derecha",2),api.Columna("Estado",10)],
            [[x["numero"],x["fecha"],str(x["certificacion"] or "Indep."),x["clase"]+" / "+x["tipo"],
              x["referencia"],float(_decimal_cert(x["importe"])),"Reversión" if x["clase"]=="reversion" else ("Vigente" if x in activos else "Revertido")] for x in filas]),
        api.Titulo("Líquido por certificación",2),
        api.Tabla([api.Columna("Cert.",10),api.Columna("Importe con IVA y ajustes (€)",30,"derecha",2),
                   api.Columna("Deducciones (€)",20,"derecha",2),api.Columna("Devoluciones (€)",20,"derecha",2),api.Columna("Líquido (€)",20,"derecha",2)],
            [[n,float(bruto),float(d),float(v),float(bruto-d+v)]
             for n in range(1,len(regs)+1)
             for bruto in [_bruto_cert_deducciones(regs,movs,abonos,n)]
             for d in [sum((_decimal_cert(x["importe"]) for x in activos if x["certificacion"]==n and x["clase"]=="deduccion"),Decimal(0))]
             for v in [sum((_decimal_cert(x["importe"]) for x in activos if x["certificacion"]==n and x["clase"]=="devolucion"),Decimal(0))]]),
        api.Campos([(k+" (€)",str(v)) for k,v in _totales_deducciones(filas).items()]),
        api.Parrafo("Las devoluciones independientes (certificación 0) se incluyen en el saldo conjunto, no en las filas por certificación. "
                    "Las retenciones de garantía no se reajustan automáticamente por modificaciones; no se calcula el devengo del IVA ni la procedencia de penalidades.")]
    return api.Documento(titulo,bloques,horizontal=True)


# Cálculos auxiliares sin reconocimiento de obligaciones ni modificación del
# registro económico. LCSP arts. 107, 109, 193 y 194; DA 12.
_SIM_PENALIDAD="cert_calculo_penalidad"
_SIM_GARANTIA="cert_calculo_garantia"


def _entero_control(v,minimo,maximo):
    if isinstance(v,float) and v.is_integer():
        v=int(v)
    if type(v) is not int or not minimo<=v<=maximo:
        raise api.ErrorComplemento("Número entero fuera de rango.")
    return v


def _calculo_penalidad_demora(datos,contrato,movimientos):
    if not isinstance(datos,dict) or not all(datos.get(k) is True for k in ("imputable","plazo_confirmado","precio_confirmado","no_solapado")):
        raise api.ErrorComplemento("Acredite el plazo vigente, la demora imputable, el precio aplicable y la ausencia de duplicidad.")
    plazo,desde,hasta=(_fecha_cert(datos.get(k)) for k in ("plazo","desde","hasta"))
    if not plazo<desde<=hasta:
        raise api.ErrorComplemento("El tramo de demora debe comenzar después del plazo contractual vigente.")
    dias=(hasta-desde).days+1
    excluidos=_entero_control(datos.get("dias_excluidos",0),0,dias)
    referencia=_texto_mov(datos.get("referencia"),"Expediente, programa y justificación de imputabilidad",240)
    motivo_exclusion=_texto_mov(datos.get("motivo_exclusion"),"Justificación de días excluidos",240) if excluidos else ""
    estado=_estado_modificaciones(contrato,movimientos)
    # No atribuir automáticamente a un tramo histórico el precio de una
    # modificación posterior. El expediente confirma el precio efectivo.
    if any(x["fecha"]>=desde.isoformat() for x in estado["movimientos"]):
        raise api.ErrorComplemento("Hay modificaciones o reversiones en el tramo o posteriores: requiere cálculo por períodos con precio documentado.")
    precio=_decimal_cert(estado["importe_actualizado"])
    modo=datos.get("modo")
    detalle={}
    if modo=="LCSP ordinaria":
        tasa=Decimal("0.60")
        diaria=precio*tasa/1000
    elif modo in ("Pliego: euros por mil","Pliego: euros diarios"):
        if datos.get("pliego_justificado") is not True:
            raise api.ErrorComplemento("La penalidad específica exige cláusula y justificación en el expediente.")
        detalle=dict(pliego_justificado=True,clausula=_texto_mov(datos.get("clausula"),"Cláusula y justificación",240))
        tasa=_numero_revision(datos.get("tasa"),Decimal("0.00000001"),Decimal("1000000000"))
        if tasa!=tasa.quantize(Decimal("0.00000001")):
            raise api.ErrorComplemento("La tasa admite hasta ocho decimales.")
        diaria=precio*tasa/1000 if modo=="Pliego: euros por mil" else tasa
    else:
        raise api.ErrorComplemento("Modalidad de penalidad no válida.")
    anterior=_positivo_abono(datos.get("penalidades_previas",0))
    propuesta=_importe_mov(_red_cert(diaria*(dias-excluidos)))
    acumulado=_importe_mov(anterior+propuesta)
    hito=precio*Decimal("0.05")
    hitos_previos=int(anterior//hito)
    hitos_totales=int(acumulado//hito)
    return dict(plazo=plazo.isoformat(),desde=desde.isoformat(),hasta=hasta.isoformat(),
                dias=dias,dias_excluidos=excluidos,dias_imputables=dias-excluidos,motivo_exclusion=motivo_exclusion,
                referencia=referencia,modo=modo,tasa=str(tasa.normalize()),**detalle,
                imputable=True,plazo_confirmado=True,precio_confirmado=True,no_solapado=True,
                precio=str(precio),estado_contrato=estado,penalidades_previas=str(anterior),
                diaria_exacta=str(diaria.normalize()),propuesta=str(propuesta),acumulado=str(acumulado),
                primer_hito=str(_red_cert(hito)),hitos_previos=hitos_previos,hitos_totales=hitos_totales,
                hitos_nuevos=hitos_totales-hitos_previos)


def _calculo_reajuste_garantia(datos,contrato,movimientos,deducciones):
    if not isinstance(datos,dict) or not all(datos.get(k) is True for k in ("regimen_confirmado","saldo_confirmado","notificacion_confirmada")):
        raise api.ErrorComplemento("Acredite el régimen, la notificación y la garantía efectiva, sin duplicar importes.")
    estado=_estado_modificaciones(contrato,movimientos)
    mods=estado["movimientos"]
    if not mods:
        raise api.ErrorComplemento("Registre primero la modificación contractual.")
    ultimo=mods[-1]
    if ultimo["anula"]:
        raise api.ErrorComplemento("La última variación es una reversión; requiere comprobar individualmente el reajuste.")
    if datos.get("modificacion")!=ultimo["numero"]:
        raise api.ErrorComplemento("Seleccione la última modificación contractual vigente.")
    notificacion,corte=(_fecha_cert(datos.get(k)) for k in ("notificacion","fecha_control"))
    if not _fecha_cert(ultimo["fecha"])<=notificacion<=corte or any(x["fecha"]>corte.isoformat() for x in mods):
        raise api.ErrorComplemento("Fechas incompatibles con la modificación y su notificación.")
    tasa=_numero_revision(datos.get("tasa_garantia"),5,10)
    if tasa!=5 and datos.get("complementaria") is not True:
        raise api.ErrorComplemento("El porcentaje superior al 5 % requiere garantía complementaria acreditada.")
    ref=_texto_mov(datos.get("referencia"),"Acuerdo, notificación y cláusula de garantía",240)
    externa=_positivo_abono(datos.get("garantia_externa"))
    # Las retenciones se toman del registro a la fecha de control, nunca
    # de la base certificada; el resto se introduce como saldo documental.
    anteriores=[x for x in deducciones if x["fecha"]<=corte.isoformat()]
    retenida=_totales_deducciones(anteriores)[_TIPOS_DEDUCCION[0]]
    if retenida<0:
        raise api.ErrorComplemento("Saldo de retenciones inconsistente.")
    vigente=_decimal_cert(estado["importe_actualizado"])
    precio_anterior=vigente-_decimal_cert(ultimo["base"])
    antes=_red_cert(precio_anterior*tasa/100)
    objetivo=_red_cert(vigente*tasa/100)
    total=retenida+externa
    diferencia=objetivo-total
    nominal=notificacion+timedelta(days=15)
    # DA 12: no se presupone que el día nominal sea hábil en el
    # calendario administrativo aplicable.
    vencimiento=None
    if datos.get("vencimiento_confirmado"):
        vencimiento=_fecha_cert(datos.get("vencimiento_confirmado"))
        if vencimiento<nominal or datos.get("calendario_confirmado") is not True:
            raise api.ErrorComplemento("Fecha de vencimiento no acreditada o anterior al plazo nominal.")
    return dict(modificacion=ultimo["numero"],notificacion=notificacion.isoformat(),fecha_control=corte.isoformat(),
                referencia=ref,tasa_garantia=str(tasa.normalize()),complementaria=tasa!=5,
                regimen_confirmado=True,saldo_confirmado=True,notificacion_confirmada=True,
                garantia_externa=str(externa),retencion_neta=str(_red_cert(retenida)),garantia_efectiva=str(_red_cert(total)),
                estado_contrato=estado,precio_anterior=str(_red_cert(precio_anterior)),
                garantia_anterior_teorica=str(antes),garantia_objetivo=str(objetivo),
                variacion_teorica=str(_red_cert(objetivo-antes)),diferencia=str(_red_cert(diferencia)),
                plazo_nominal=nominal.isoformat(),vencimiento_confirmado=vencimiento.isoformat() if vencimiento else "",
                calendario_confirmado=bool(vencimiento),fuera_plazo=bool(vencimiento and corte>vencimiento and diferencia>0))


def _contexto_calculos(p):
    contrato,registros=_contrato_y_registros(p.ajustes)
    movs=_movimientos_cert(p.ajustes,contrato,registros)
    ded=_deducciones_cert(p.ajustes,contrato,registros,movs,_abonos_cuenta(p.ajustes,contrato,registros))
    return contrato,movs,ded


def _guardar_calculo_auxiliar(ctx,p,clave,datos):
    a=dict(p.ajustes)
    if p.estado!="ejecutado" or p.moneda.nombre not in ("Euro","Euros") or p.decimales!=2:
        raise api.ErrorComplemento("El cálculo requiere obra en ejecución, euros y céntimos.")
    contrato,movs,ded=_contexto_calculos(p)
    resultado=(_calculo_penalidad_demora(datos,contrato,movs) if clave==_SIM_PENALIDAD
               else _calculo_reajuste_garantia(datos,contrato,movs,ded))
    importe=resultado["propuesta"] if clave==_SIM_PENALIDAD else resultado["diferencia"]
    if not ctx.preguntar("Resultado auxiliar: "+importe+" €. Guardar cálculo (sustituye el anterior de este tipo; no registra una deducción ni una garantía)?"):
        return
    if dict(ctx.presupuesto.ajustes)!=a:
        raise api.ErrorComplemento("Los datos han cambiado; vuelva a calcular.")
    ctx.guardar_ajustes_obra({**a,clave:_json_cert(dict(version=1,contrato=contrato,resultado=resultado))},esperados=a)
    ctx.avisar("Cálculo auxiliar guardado. Consulte el informe correspondiente.")


def calcular_penalidad_demora(ctx):
    p=ctx.presupuesto
    d=ctx.pedir_datos("Cálculo auxiliar de penalidad por demora",[
        api.Dato("plazo","Último día del plazo vigente (AAAA-MM-DD)","texto",""),
        api.Dato("desde","Primer día del tramo de demora (AAAA-MM-DD)","texto",""),
        api.Dato("hasta","Último día del tramo, incluido (AAAA-MM-DD)","texto",""),
        api.Dato("dias_excluidos","Días del tramo no imputables","entero",0,minimo=0),
        api.Dato("motivo_exclusion","Justificación de exclusiones","texto",""),
        api.Dato("modo","Regla diaria","opcion","LCSP ordinaria",opciones=("LCSP ordinaria","Pliego: euros por mil","Pliego: euros diarios")),
        api.Dato("tasa","Importe específico del pliego (€/1000 o €/día)","numero",0,decimales=8),
        api.Dato("clausula","Cláusula y justificación del pliego","texto",""),
        api.Dato("pliego_justificado","Regla específica acreditada y justificada","si_no",False),
        api.Dato("penalidades_previas","Penalidades de demora ya impuestas antes del tramo (€)","numero",0,decimales=2),
        api.Dato("referencia","Expediente, programa y criterio de imputabilidad","texto",""),
        api.Dato("imputable","La demora computada es imputable al contratista","si_no",False),
        api.Dato("plazo_confirmado","Plazo total vigente, incluidas prórrogas/suspensiones acreditadas","si_no",False),
        api.Dato("precio_confirmado","Precio contractual del tramo, sin IVA, coincide con el registrado","si_no",False),
        api.Dato("no_solapado","No se duplica ningún tramo ni penalidad previa","si_no",False)],
        texto="Art. 193 LCSP: 0,60 € por cada 1.000 € y día salvo regla distinta justificada en el pliego. "
              "Los múltiplos del 5 % facultan al órgano para decidir; no son un tope ni una resolución automática. "
              "Se calcula el tramo, no se imputa ni impone una penalidad.")
    if d is not None:
        _guardar_calculo_auxiliar(ctx,p,_SIM_PENALIDAD,d)


def calcular_reajuste_garantia(ctx):
    p=ctx.presupuesto
    contrato,movs,_=_contexto_calculos(p)
    mods=_estado_modificaciones(contrato,movs)["movimientos"]
    if not mods:
        raise api.ErrorComplemento("Registre primero una modificación contractual.")
    d=ctx.pedir_datos("Cálculo auxiliar de reajuste de garantía",[
        api.Dato("notificacion","Notificación de la última modificación (AAAA-MM-DD)","texto",""),
        api.Dato("fecha_control","Fecha de control de garantía (AAAA-MM-DD)","texto",""),
        api.Dato("tasa_garantia","Garantía total (%)","numero",5,decimales=2),
        api.Dato("complementaria","Garantía complementaria acreditada","si_no",False),
        api.Dato("garantia_externa","Saldo efectivo de garantía no retenida en precio (€)","numero",0,decimales=2),
        api.Dato("referencia","Acuerdo, notificación y cláusula","texto",""),
        api.Dato("vencimiento_confirmado","Vencimiento hábil acreditado (opcional, AAAA-MM-DD)","texto",""),
        api.Dato("calendario_confirmado","Vencimiento comprobado con calendario administrativo","si_no",False),
        api.Dato("regimen_confirmado","Porcentaje de garantía aplicable acreditado","si_no",False),
        api.Dato("saldo_confirmado","Saldo externo efectivo acreditado, sin duplicar retenciones registradas","si_no",False),
        api.Dato("notificacion_confirmada","Fecha de notificación de la modificación acreditada","si_no",False)],
        texto="Art. 109.3 LCSP: reajuste según nuevo precio modificado sin revisión de precios. "
              "Se añade la retención neta registrada al saldo externo declarado. El plazo nominal de 15 días naturales "
              "requiere comprobar si el último día es inhábil (DA 12). No constituye ni cancela garantías.")
    if d is not None:
        _guardar_calculo_auxiliar(ctx,p,_SIM_GARANTIA,{**d,"modificacion":mods[-1]["numero"]})


def informe_penalidades_garantias(p):
    titulo="Cálculo auxiliar de penalidades y reajuste de garantías"
    bloques=[_cabecera(p),api.Parrafo("CÁLCULOS AUXILIARES. No constituyen acuerdos de imposición, constitución, reajuste o devolución ni acreditan pagos.",negrita=True)]
    if not any(k in p.ajustes for k in (_SIM_PENALIDAD,_SIM_GARANTIA)):
        return api.Documento(titulo,[*bloques,api.Parrafo("No hay cálculos auxiliares guardados.")])
    contrato,movs,ded=_contexto_calculos(p)
    for clave in (_SIM_PENALIDAD,_SIM_GARANTIA):
        if clave not in p.ajustes:
            continue
        try:
            sim=json.loads(p.ajustes[clave])
            if sim.get("version")!=1 or sim.get("contrato")!=contrato:
                raise ValueError()
            r=sim["resultado"]
            actual=(_calculo_penalidad_demora(r,contrato,movs) if clave==_SIM_PENALIDAD
                    else _calculo_reajuste_garantia(r,contrato,movs,ded))
            if actual!=r:
                raise ValueError()
        except (ValueError,TypeError,KeyError,AttributeError,api.ErrorComplemento) as e:
            raise api.ErrorComplemento("Cálculo auxiliar desactualizado o inconsistente: vuelva a calcular.") from e
        if clave==_SIM_PENALIDAD:
            bloques.extend([api.Titulo("Penalidad por demora — art. 193 LCSP",2),
                api.Campos([("Referencia",r["referencia"]),("Plazo vigente",r["plazo"]),("Tramo",r["desde"]+" / "+r["hasta"]),
                    ("Días naturales",str(r["dias"])),("Días excluidos",str(r["dias_excluidos"])),("Días imputables",str(r["dias_imputables"])),
                    ("Regla",r["modo"]),("Precio sin IVA (€)",r["precio"]),("Importe diario exacto (€)",r["diaria_exacta"]),
                    ("Propuesta (€)",r["propuesta"]),("Penalidades previas declaradas (€)",r["penalidades_previas"]),
                    ("Acumulado (€)",r["acumulado"]),("Primer múltiplo del 5 % (€)",r["primer_hito"]),
                    ("Nuevos múltiplos alcanzados",str(r["hitos_nuevos"]))]),
                api.Parrafo("Los múltiplos del 5 % no limitan automáticamente el importe. La imposición y su deducción requieren acuerdo (art. 194).")])
            if r.get("clausula"):
                bloques.append(api.Parrafo("Regla específica: "+r["clausula"]))
            if r["motivo_exclusion"]:
                bloques.append(api.Parrafo("Exclusiones: "+r["motivo_exclusion"]))
        else:
            bloques.extend([api.Titulo("Reajuste de garantía — art. 109.3 LCSP",2),
                api.Campos([("Referencia",r["referencia"]),("Modificación",str(r["modificacion"])),
                    ("Precio previo sin IVA (€)",r["precio_anterior"]),("Precio actualizado sin IVA (€)",r["estado_contrato"]["importe_actualizado"]),
                    ("Porcentaje",r["tasa_garantia"]),("Garantía teórica anterior (€)",r["garantia_anterior_teorica"]),
                    ("Garantía objetivo (€)",r["garantia_objetivo"]),("Variación teórica (€)",r["variacion_teorica"]),
                    ("Retención neta (€)",r["retencion_neta"]),("Garantía externa efectiva (€)",r["garantia_externa"]),
                    ("Garantía efectiva total (€)",r["garantia_efectiva"]),("Diferencia a conciliar (€)",r["diferencia"]),
                    ("Notificación",r["notificacion"]),("Fecha de control",r["fecha_control"]),("Plazo nominal",r["plazo_nominal"]),
                    ("Vencimiento comprobado",r["vencimiento_confirmado"] or "No acreditado"),
                    ("Pendiente fuera de plazo confirmado","Sí" if r["fuera_plazo"] else ("No" if r["vencimiento_confirmado"] else "No comprobado"))]),
                api.Parrafo("Diferencia positiva: importe pendiente de constituir; negativa: exceso a conciliar, sin devolución automática. "
                    "No incluye revisión de precios. No determina la reposición de garantía ejecutada (art. 109.2).")])
    return api.Documento(titulo,bloques)


# Circuito documental ordinario, una aprobación y una factura por
# certificación, con varios cobros y reversiones sin borrar los originales.
_TRAMITE="cert_tramite_"


def _tramites_activos(filas):
    anulados={x["anula"] for x in filas if x["clase"]=="reversion"}
    return [x for x in filas if x["clase"]!="reversion" and x["numero"] not in anulados]


def _snapshot_liquido(registros,movs,abonos,ded,n):
    r,_,m=registros[n-1]
    economicos=[x for x in movs if x["certificacion"]==n]
    anticipos=[x for x in _abonos_activos(abonos) if x["certificacion"]==n]
    descuentos=[x for x in _deducciones_activas(ded) if x["certificacion"]==n]
    b=m[5]+sum((_decimal_cert(x["base"]) for x in economicos),Decimal(0))
    i=m[6]+sum((_decimal_cert(x["iva"]) for x in economicos),Decimal(0))
    ab=sum((_decimal_cert(x["base"])*(1 if x["clase"]=="abono" else -1) for x in anticipos),Decimal(0))
    ai=sum((_decimal_cert(x["iva"])*(1 if x["clase"]=="abono" else -1) for x in anticipos),Decimal(0))
    d=sum((_decimal_cert(x["importe"]) for x in descuentos if x["clase"]=="deduccion"),Decimal(0))
    v=sum((_decimal_cert(x["importe"]) for x in descuentos if x["clase"]=="devolucion"),Decimal(0))
    fechas=[r["hasta"]]+[x["fecha"] for x in economicos+anticipos+descuentos]
    huella=hashlib.sha256(_json_cert(dict(certificacion=r["huella"],economicos=economicos,
                   anticipos=anticipos,deducciones=descuentos)).encode("utf-8")).hexdigest()
    return dict(base=str(_red_cert(b+ab)),iva=str(_red_cert(i+ai)),deducciones=str(_red_cert(d)),
                devoluciones=str(_red_cert(v)),liquido=str(_red_cert(b+ab+i+ai-d+v)),fecha_fuentes=max(fechas),huella=huella)


def _validar_snapshot_tramite(s,*,permitir_cero=False):
    if not isinstance(s,dict) or not re.fullmatch(r"[a-f0-9]{64}",str(s.get("huella",""))):
        raise api.ErrorComplemento("Huella del importe aprobado no válida.")
    b,i,d,v,l=(_positivo_abono(s.get(k)) for k in ("base","iva","deducciones","devoluciones","liquido"))
    if b+i-d+v!=l or (l==0 and not permitir_cero):
        raise api.ErrorComplemento("La aprobación requiere líquido positivo y conciliado.")
    return dict(base=str(b),iva=str(i),deducciones=str(d),devoluciones=str(v),liquido=str(l),
                fecha_fuentes=_fecha_cert(s.get("fecha_fuentes")).isoformat(),huella=s["huella"])


def _validar_tramite(d,contrato,registros,previos):
    if not isinstance(d,dict) or d.get("version")!=1 or type(d.get("numero")) is not int or d["numero"]!=len(previos)+1 or d.get("contrato")!=contrato:
        raise api.ErrorComplemento("Numeración o contrato del trámite inconsistente.")
    n=d.get("certificacion")
    if type(n) is not int or not 1<=n<=len(registros):
        raise api.ErrorComplemento("Certificación no válida.")
    r=registros[n-1][0]
    fecha=_fecha_cert(d.get("fecha"))
    ref=_texto_mov(d.get("referencia"),"Referencia documental única",160)
    motivo=_texto_mov(d.get("motivo"),"Motivo",600)
    if fecha<_fecha_cert(r["hasta"]) or d.get("confirmado") is not True:
        raise api.ErrorComplemento("Documento no acreditado o anterior al cierre de certificación.")
    if any(x["referencia"].casefold()==ref.casefold() for x in previos):
        raise api.ErrorComplemento("Referencia documental duplicada.")
    clase=d.get("clase")
    activos=_tramites_activos(previos)
    propios=[x for x in activos if x["certificacion"]==n]
    aprob=next((x for x in propios if x["clase"]=="aprobacion"),None)
    factura=next((x for x in propios if x["clase"]=="factura"),None)
    comun=dict(version=1,numero=d["numero"],contrato=contrato,certificacion=n,huella_cert=r["huella"],
               clase=clase,fecha=fecha.isoformat(),referencia=ref,motivo=motivo,confirmado=True)
    if clase=="reversion":
        anula=d.get("anula")
        if type(anula) is not int or not 1<=anula<=len(previos) or previos[anula-1] not in propios:
            raise api.ErrorComplemento("Trámite no vigente o ajeno a la certificación.")
        x=previos[anula-1]
        if fecha<_fecha_cert(x["fecha"]):
            raise api.ErrorComplemento("Reversión anterior al documento original.")
        if any(y["clase"]=="regularizacion" for y in propios):
            raise api.ErrorComplemento("Con facturas rectificativas no se revierten trámites; requiere nueva rectificación o ajuste individual documentado.")
        if x["clase"]=="aprobacion" and any(y["clase"] in ("factura","pago") for y in propios) or x["clase"]=="factura" and any(y["clase"]=="pago" for y in propios):
            raise api.ErrorComplemento("Revierta antes los trámites dependientes.")
        return dict(**comun,anula=anula)
    if clase=="aprobacion":
        if aprob:
            raise api.ErrorComplemento("Ya existe una aprobación vigente de la certificación.")
        s=_validar_snapshot_tramite(d.get("snapshot"))
        if fecha<_fecha_cert(s["fecha_fuentes"]) or d.get("aprobada") is not True:
            raise api.ErrorComplemento("Aprobación anterior a los ajustes incluidos o no acreditada.")
        return dict(**comun,snapshot=s,aprobada=True)
    if not aprob:
        raise api.ErrorComplemento("Registre primero la aprobación documentada.")
    if clase=="regularizacion":
        return _validar_regularizacion(d,comun,propios,activos,aprob,factura)
    if clase=="factura":
        if factura or d.get("correcta") is not True:
            raise api.ErrorComplemento("Ya hay factura vigente o no consta presentación correcta.")
        numero=_texto_mov(d.get("numero_factura"),"Serie y número de factura",100)
        if any(x["clase"] in ("factura","regularizacion") and x["numero_factura"].casefold()==numero.casefold() for x in activos):
            raise api.ErrorComplemento("Número de factura ya utilizado.")
        emision,entrega=(_fecha_cert(d.get(k)) for k in ("emision","entrega"))
        if entrega>emision or emision>fecha:
            raise api.ErrorComplemento("Fechas de entrega, emisión y registro incompatibles.")
        if d.get("importe_bruto_confirmado") is not True:
            raise api.ErrorComplemento("Confirme la conciliación de factura y deducciones.")
        bruto=_positivo_abono(d.get("bruto_factura"))
        s=aprob["snapshot"]
        if bruto!=_decimal_cert(s["base"])+_decimal_cert(s["iva"]):
            raise api.ErrorComplemento("La factura no coincide con la base e IVA aprobados.")
        # Art. 198.4: fecha nominal de pago e inicio de intereses son
        # conceptos distintos; la presentación tardía exige otro cómputo.
        plazo_factura=entrega+timedelta(days=30)
        nominal=_fecha_cert(aprob["fecha"])+timedelta(days=30)
        tardia=fecha>plazo_factura
        vencimiento=""
        if d.get("vencimiento_confirmado"):
            v=_fecha_cert(d["vencimiento_confirmado"])
            minimo=max(nominal,fecha+timedelta(days=30)) if tardia else nominal
            if d.get("calendario_confirmado") is not True or v<minimo:
                raise api.ErrorComplemento("Vencimiento de control no acreditado o anterior al mínimo nominal aplicable.")
            vencimiento=v.isoformat()
        return dict(**comun,aprobacion=aprob["numero"],numero_factura=numero,emision=emision.isoformat(),
                    entrega=entrega.isoformat(),correcta=True,importe_bruto_confirmado=True,bruto_factura=str(bruto),
                    limite_presentacion=plazo_factura.isoformat(),presentacion_tardia=tardia,
                    vencimiento_nominal=nominal.isoformat(),vencimiento_confirmado=vencimiento,
                    calendario_confirmado=bool(vencimiento))
    if clase not in ("pago","reembolso") or not factura:
        raise api.ErrorComplemento("El cobro o reembolso requiere aprobación y factura registrada.")
    ultima=_ultima_regularizacion(propios)
    if ultima and fecha<_fecha_cert(ultima["fecha"]):
        raise api.ErrorComplemento("La fecha del cobro o reembolso precede a la última rectificación.")
    if fecha<max(_fecha_cert(aprob["fecha"]),_fecha_cert(factura["fecha"])) or d.get("cobro_acreditado") is not True:
        raise api.ErrorComplemento("Cobro no acreditado o anterior a la aprobación/presentación.")
    importe=_positivo_abono(d.get("importe"))
    saldo=_decimal_cert(_snapshot_vigente(aprob,propios)["liquido"])-_cobro_neto(propios)
    if clase=="reembolso":
        if not ultima or not 0<importe<=-saldo:
            raise api.ErrorComplemento("El reembolso excede el cobro en exceso tras la rectificación.")
    elif not 0<importe<=saldo:
        raise api.ErrorComplemento("El cobro supera el saldo aprobado pendiente o no es positivo.")
    return dict(**comun,factura=factura["numero"],importe=str(importe),cobro_acreditado=True)


def _tramites_cert(a,contrato,registros,movs,abonos,ded):
    filas=[]
    for k,v in a.items():
        if not k.startswith(_TRAMITE):
            continue
        try:
            d=json.loads(v)
            if type(d.get("numero")) is not int or k!=_TRAMITE+str(d["numero"]):
                raise ValueError()
            filas.append(d)
        except (ValueError,TypeError,AttributeError) as e:
            raise api.ErrorComplemento("Registro documental de cobros ilegible.") from e
    resultado=[]
    for d in sorted(filas,key=lambda x:x["numero"]):
        x=_validar_tramite(d,contrato,registros,resultado)
        if x!=d:
            raise api.ErrorComplemento("Registro documental de cobros inconsistente.")
        resultado.append(x)
    activos=_tramites_activos(resultado)
    for x in activos:
        if x["clase"]!="aprobacion":
            continue
        n=x["certificacion"]
        rects=[y for y in activos if y["certificacion"]==n and y["clase"]=="regularizacion"]
        numeros={y["movimiento"] for y in rects}
        if len(numeros)!=len(rects):
            raise api.ErrorComplemento("Movimiento de rectificación repetido.")
        base=[m for m in movs if m["numero"] not in numeros]
        if x["snapshot"]!=_snapshot_liquido(registros,base,abonos,ded,n):
            raise api.ErrorComplemento("El importe o sus documentos han cambiado respecto a la aprobación vigente. Revierta los trámites incompatibles.")
        for y in rects:
            k=y["movimiento"]
            if not 1<=k<=len(movs):
                raise api.ErrorComplemento("Falta movimiento de rectificación vinculado.")
            m=movs[k-1]
            if m["numero"]!=k or m["tipo"]!="rectificacion" or m["anula"] or m["certificacion"]!=n or m["base"]!=y["delta_base"] or m["iva"]!=y["delta_iva"] or m["fecha"]!=y["fecha_acuerdo"] or m["referencia"]!=y["acuerdo"]:
                raise api.ErrorComplemento("Movimiento económico no conciliado con factura rectificativa.")
            base=sorted([*base,m],key=lambda z:z["numero"])
            if y["snapshot"]!=_snapshot_liquido(registros,base,abonos,ded,n):
                raise api.ErrorComplemento("La factura rectificativa no concilia con sus fuentes.")
    return resultado


def _contexto_tramites(p):
    contrato,regs=_contrato_y_registros(p.ajustes)
    movs=_movimientos_cert(p.ajustes,contrato,regs)
    abonos=_abonos_cuenta(p.ajustes,contrato,regs)
    ded=_deducciones_cert(p.ajustes,contrato,regs,movs,abonos)
    filas=_tramites_cert(p.ajustes,contrato,regs,movs,abonos,ded)
    return contrato,regs,movs,abonos,ded,filas


def _guardar_tramite(ctx,p,clase,datos):
    a=dict(p.ajustes)
    if p.estado!="ejecutado" or p.moneda.nombre not in ("Euro","Euros") or p.decimales!=2:
        raise api.ErrorComplemento("El registro exige obra en ejecución, euros y céntimos.")
    contrato,regs,movs,abonos,ded,filas=_contexto_tramites(p)
    d=dict(**datos,version=1,numero=len(filas)+1,contrato=contrato,clase=clase)
    if clase=="aprobacion":
        n=d.get("certificacion")
        if type(n) is not int or not 1<=n<=len(regs):
            raise api.ErrorComplemento("Certificación no válida.")
        d["snapshot"]=_snapshot_liquido(regs,movs,abonos,ded,n)
    x=_validar_tramite(d,contrato,regs,filas)
    if clase=="factura" and any(y["clase"]=="factura" and y["numero_factura"].casefold()==x["numero_factura"].casefold() for y in _tramites_activos(_tramites_finales(p))):
        raise api.ErrorComplemento("Número de factura ya utilizado en certificación final.")
    nuevo={**a,_TRAMITE+str(x["numero"]):_json_cert(x)}
    _tramites_cert(nuevo,contrato,regs,movs,abonos,ded)
    if not ctx.preguntar("Registrar "+clase+" con referencia "+x["referencia"]+
        (". Líquido aprobado: "+x["snapshot"]["liquido"]+" €" if clase=="aprobacion" else "")+
        ". Solo registro documental; no transmite facturas ni efectúa pagos. ¿Continuar?"):
        return
    if dict(ctx.presupuesto.ajustes)!=a:
        raise api.ErrorComplemento("Los datos han cambiado; vuelva a abrir la acción.")
    ctx.guardar_ajustes_obra(nuevo,esperados=a)
    ctx.avisar("Trámite documental registrado.")


def _numeros_tramite(p,clase):
    _,regs,_,_,_,filas=_contexto_tramites(p)
    activos=_tramites_activos(filas)
    nums=[]
    for n in range(1,len(regs)+1):
        propios=[x for x in activos if x["certificacion"]==n]
        a=next((x for x in propios if x["clase"]=="aprobacion"),None)
        f=next((x for x in propios if x["clase"]=="factura"),None)
        cobrado=_cobro_neto(propios)
        liquido=_decimal_cert(_snapshot_vigente(a,propios)["liquido"]) if a else Decimal(0)
        if (clase=="aprobacion" and not a or clase=="factura" and a and not f
                or clase=="regularizacion" and a and f
                or clase=="pago" and a and f and cobrado<liquido
                or clase=="reembolso" and a and f and cobrado>liquido):
            nums.append(str(n))
    if not nums:
        raise api.ErrorComplemento("No hay certificaciones disponibles para este trámite.")
    return nums


def aprobar_certificacion(ctx):
    p=ctx.presupuesto
    nums=_numeros_tramite(p,"aprobacion")
    d=ctx.pedir_datos("Registrar aprobación de certificación",[
        api.Dato("certificacion","Certificación","opcion",nums[-1],opciones=nums),
        api.Dato("aprobada","Consta acuerdo de aprobación del órgano competente","si_no",False),
        *_campos_documento_mov()],texto="La aprobación conserva el líquido documentado y sus fuentes. No equivale a recepción de las obras.")
    if d is not None:
        _guardar_tramite(ctx,p,"aprobacion",{**d,"certificacion":int(d["certificacion"])})


def registrar_factura_certificacion(ctx):
    p=ctx.presupuesto
    nums=_numeros_tramite(p,"factura")
    d=ctx.pedir_datos("Registrar factura de certificación",[
        api.Dato("certificacion","Certificación","opcion",nums[-1],opciones=nums),
        api.Dato("numero_factura","Serie y número de factura","texto",""),
        api.Dato("entrega","Entrega efectiva/prestación acreditada (AAAA-MM-DD)","texto",""),
        api.Dato("emision","Emisión de factura (AAAA-MM-DD)","texto",""),
        api.Dato("bruto_factura","Total factura con IVA antes de deducciones de pago (€)","numero",0,decimales=2),
        api.Dato("correcta","Presentación correcta acreditada en el registro correspondiente","si_no",False),
        api.Dato("importe_bruto_confirmado","Factura y minoraciones de pago conciliadas","si_no",False),
        api.Dato("vencimiento_confirmado","Vencimiento de control acreditado (opcional, AAAA-MM-DD)","texto",""),
        api.Dato("calendario_confirmado","Cómputo y calendario administrativo comprobados","si_no",False),
        *_campos_documento_mov()],texto="Fecha del documento: fecha de presentación correcta en registro. El vencimiento nominal se obtiene de la aprobación; la presentación tardía se señala por separado (art. 198.4 LCSP).")
    if d is not None:
        _guardar_tramite(ctx,p,"factura",{**d,"certificacion":int(d["certificacion"])})


def registrar_pago_certificacion(ctx):
    p=ctx.presupuesto
    nums=_numeros_tramite(p,"pago")
    d=ctx.pedir_datos("Registrar cobro de certificación",[
        api.Dato("certificacion","Certificación","opcion",nums[-1],opciones=nums),
        api.Dato("importe","Importe efectivamente cobrado (€)","numero",0,decimales=2),
        api.Dato("cobro_acreditado","Cobro efectivo acreditado por justificante","si_no",False),
        *_campos_documento_mov()],texto="Fecha del documento: fecha efectiva del cobro. No se ordena transferencia. Se admiten cobros parciales.")
    if d is not None:
        _guardar_tramite(ctx,p,"pago",{**d,"certificacion":int(d["certificacion"])})


def revertir_tramite_certificacion(ctx):
    p=ctx.presupuesto
    *_,filas=_contexto_tramites(p)
    opciones=[str(x["numero"])+" — "+x["clase"]+" / "+x["referencia"] for x in _tramites_activos(filas)]
    if not opciones:
        raise api.ErrorComplemento("No hay trámites vigentes.")
    d=ctx.pedir_datos("Revertir trámite documental",[
        api.Dato("anula","Trámite","opcion",opciones[-1],opciones=opciones),*_campos_documento_mov()],
        texto="Solo corrige un registro documental acreditado; no anula facturas reales ni devuelve pagos.")
    if d is not None:
        n=int(d["anula"].split(" — ",1)[0])
        _guardar_tramite(ctx,p,"reversion",{**d,"anula":n,"certificacion":filas[n-1]["certificacion"]})


def _resumen_tramites(filas):
    activos=_tramites_activos(filas)
    aprobado=facturado=pendiente=exceso=Decimal(0)
    for a in activos:
        if a["clase"]!="aprobacion":
            continue
        propios=[x for x in activos if x["certificacion"]==a["certificacion"]]
        l=_decimal_cert(_snapshot_vigente(a,propios)["liquido"])
        aprobado+=l
        if any(x["clase"]=="factura" for x in propios):
            facturado+=l
            saldo=l-_cobro_neto(propios)
            pendiente+=max(Decimal(0),saldo)
            exceso+=max(Decimal(0),-saldo)
    cobrado=sum((_decimal_cert(x["importe"]) for x in activos if x["clase"]=="pago"),Decimal(0))
    reembolso=sum((_decimal_cert(x["importe"]) for x in activos if x["clase"]=="reembolso"),Decimal(0))
    return {"Líquido aprobado":aprobado,"Líquido facturado":facturado,"Cobros acreditados":cobrado,
            "Reembolsos acreditados":reembolso,"Cobros netos":cobrado-reembolso,
            "Aprobado pendiente de facturar":aprobado-facturado,"Facturado pendiente de cobro":pendiente,"Cobros en exceso pendientes de devolución":exceso}



def datos_cobros_tesoreria(p):
    """Instantánea de solo lectura de certificaciones y cierre de obra.

    Reutiliza las validaciones documentales, el líquido vigente y los
    trámites activos. No es una reconstrucción histórica a otra fecha ni
    incluye reconstrucciones de fechas anteriores ni cobros no acreditados.
    Los abonos, reintegros, deducciones y devoluciones incluidos en el
    líquido no se vuelven a introducir como cobros independientes.
    """
    if not any(k.startswith(_REGISTRO) for k in p.ajustes):
        return dict(version=1,moneda="EUR",corte=None,cuentas=(),efectivos=())
    if p.decimales!=2 or p.moneda.nombre not in ("Euro","Euros"):
        raise api.ErrorComplemento("La previsión documental requiere euros y céntimos.")
    _,regs,movs,abonos,ded,filas=_contexto_tramites(p)
    activos=_tramites_activos(filas)
    fechas=[r["hasta"] for r,_,_ in regs]
    fechas.extend(x["fecha"] for x in [*movs,*abonos,*ded,*filas])
    cuentas=[]
    efectivos=[]
    for r,_,_ in regs:
        n=r["numero"]
        propios=[x for x in activos if x["certificacion"]==n]
        a=next((x for x in propios if x["clase"]=="aprobacion"),None)
        f=next((x for x in propios if x["clase"]=="factura"),None)
        ultima=_ultima_regularizacion(propios)
        s=_snapshot_vigente(a,propios) if a else _snapshot_liquido(regs,movs,abonos,ded,n)
        liquido=_decimal_cert(s["liquido"])
        neto=_cobro_neto(propios)
        saldo=liquido-neto if a else None
        cuentas.append(dict(certificacion=n,fecha_fuentes=s["fecha_fuentes"],
            estado="Facturada" if f else ("Aprobada sin factura" if a else "Sin aprobar"),
            factura=f["numero_factura"] if f else "",
            rectificada=bool(ultima),vencimiento=f["vencimiento_confirmado"] if f and not ultima else "",
            base=s["base"],iva=s["iva"],deducciones=s["deducciones"],devoluciones=s["devoluciones"],
            liquido=str(liquido),cobrado_neto=str(neto),saldo=str(saldo) if saldo is not None else None,
            huella=s["huella"]))
        for x in propios:
            if x["clase"] in ("pago","reembolso"):
                efectivos.append(dict(certificacion=n,clase=x["clase"],fecha=x["fecha"],
                    referencia=x["referencia"],importe=x["importe"],numero=x["numero"]))
    # La certificación final es adicional a las ordinarias, no su acumulado.
    finales=_tramites_finales(p)
    fechas.extend(x["fecha"] for x in finales)
    activos_final=_tramites_activos(finales)
    af=next((x for x in activos_final if x["clase"]=="aprobacion"),None)
    ff=next((x for x in activos_final if x["clase"]=="factura"),None)
    if af:
        s=af["snapshot"]
        if not _snapshot_final_vigente(p,s):
            raise api.ErrorComplemento("Concilie las fuentes de la certificación final antes de prever sus cobros.")
        neto=_cobro_neto(activos_final)
        cuentas.append(dict(certificacion="Final",fecha_fuentes=max(s["fecha_fuentes"],af["fecha"]),
            estado="Facturada" if ff else "Aprobada sin factura",
            factura=ff["numero_factura"] if ff else "",rectificada=False,
            vencimiento=ff["vencimiento_confirmado"] if ff else "",
            base=s["base"],iva=s["iva"],deducciones=s["deducciones"],devoluciones="0.00",
            liquido=s["liquido"],cobrado_neto=str(neto),
            saldo=str(_decimal_cert(s["liquido"])-neto),huella=s["huella_propuesta"]))
        for x in activos_final:
            if x["clase"]=="pago":
                efectivos.append(dict(certificacion="Final",clase="pago",fecha=x["fecha"],
                    referencia=x["referencia"],importe=x["importe"],numero=x["numero"]))
    otros=[]
    revisiones=[]
    # No convertir acuerdos de devolución sueltos en cobros sin conciliación
    # de su tratamiento en liquidación y justificante de transferencia.
    for x in _deducciones_activas(ded):
        if x["clase"]=="devolucion" and x["certificacion"]==0:
            revisiones.append(dict(clase="Devolución independiente de retención",
                referencia=x["referencia"],fecha=x["fecha"],importe=x["importe"],
                motivo="Comprobar si ya está incluida en la liquidación y acreditar el cobro efectivo."))
    if _LIQ_APROB in p.ajustes:
        al=_aprobacion_liquidacion_vigente(p)
        s=al["snapshot"]
        cobros=_cobros_liquidacion(p,al)
        fechas.extend([al["fecha"],*[x["fecha"] for x in cobros]])
        neto=_saldo_cobros_liquidacion(cobros)
        cuentas.append(dict(certificacion="Liquidación",fecha_fuentes=al["fecha"],
            estado="Liquidación aprobada",factura="",rectificada=False,vencimiento="",
            base=s["adicional_base"],iva=s["adicional_iva"],deducciones=s["adicional_deduccion"],
            devoluciones="0.00",liquido=s["adicional_liquido"],cobrado_neto=str(neto),
            saldo=str(_decimal_cert(s["adicional_liquido"])-neto),huella=al["huella"]))
        for x in _tramites_activos(cobros):
            efectivos.append(dict(certificacion="Liquidación",
                clase="pago" if x["clase"]=="pago" else "reembolso",fecha=x["fecha"],
                referencia=x["referencia"],importe=x["importe"],numero=x["numero"]))
        cancel=_cancelacion_garantia(p,al)
        if cancel:
            fechas.extend([cancel["fecha"],cancel["efectividad"]])
            # Solo efectivo devuelto y acreditado. Aval y caución no son
            # entradas de caja por su nominal; la retención ya se concilió.
            if cancel["tipo"]=="Efectivo":
                otros.append(dict(clase="Devolución de garantía en efectivo",
                    fecha=cancel["efectividad"],referencia=cancel["justificante"],
                    importe=cancel["importe"]))
    elif any(k.startswith(_COBRO_LIQ) for k in p.ajustes) or _CANCEL_GAR in p.ajustes:
        raise api.ErrorComplemento("Hay trámites de cierre sin liquidación aprobada.")
    return dict(version=1,moneda="EUR",corte=max(fechas),cuentas=tuple(cuentas),
        efectivos=tuple(sorted(efectivos,key=lambda x:(x["fecha"],x["numero"]))),
        otros_efectivos=tuple(otros),pendientes_conciliacion=tuple(revisiones))


def informe_aprobaciones_pagos(p):
    titulo="Aprobaciones, facturas, vencimientos y pagos"
    if not any(k.startswith(_TRAMITE) for k in p.ajustes):
        return api.Documento(titulo,[_cabecera(p),api.Parrafo("No hay trámites de aprobación o cobro registrados.")])
    _,regs,_,_,_,filas=_contexto_tramites(p)
    activos=_tramites_activos(filas)
    corte=max([r["hasta"] for r,_,_ in regs]+[x["fecha"] for x in filas])
    rows=[]
    for r,_,_ in regs:
        n=r["numero"]
        propios=[x for x in activos if x["certificacion"]==n]
        a=next((x for x in propios if x["clase"]=="aprobacion"),None)
        f=next((x for x in propios if x["clase"]=="factura"),None)
        l=_decimal_cert(_snapshot_vigente(a,propios)["liquido"]) if a else Decimal(0)
        cobrado=_cobro_neto(propios)
        ultima=_ultima_regularizacion(propios)
        venc="" if ultima else (f["vencimiento_confirmado"] if f else "")
        estado="Sin aprobar" if not a else ("Sin factura" if not f else ("Cobrado" if cobrado==l else ("Exceso a devolver" if cobrado>l else
               ("Pendiente vencido" if venc and corte>venc else "Pendiente; vencimiento no acreditado" if not venc else "Pendiente"))))
        rows.append([n,a["fecha"] if a else "",f["numero_factura"] if f else "",venc or ("Requiere conciliación" if ultima else (f["vencimiento_nominal"]+" (nom.)" if f else "")),
                     float(l),float(cobrado),float(l-cobrado),estado])
    bloques=[_cabecera(p),api.Parrafo("Registro documental. Fecha de control: "+corte+
        " (última fecha registrada, no consulta bancaria ni fecha actual). No acredita recepción de la obra."),
        api.Tabla([api.Columna("Cert.",6),api.Columna("Aprobación",12),api.Columna("Factura",14),api.Columna("Vencimiento",15),
            api.Columna("Líquido (€)",13,"derecha",2),api.Columna("Cobrado (€)",13,"derecha",2),
            api.Columna("Pendiente (€)",13,"derecha",2),api.Columna("Estado",14)],rows),
        api.Titulo("Conciliación de cobros",2),api.Campos([(k+" (€)",str(v)) for k,v in _resumen_tramites(filas).items()]),
        api.Titulo("Historial documental",2),
        api.Tabla([api.Columna("N.º",6),api.Columna("Cert.",7),api.Columna("Fecha",14),api.Columna("Trámite",17),
            api.Columna("Documento",34),api.Columna("Importe cobrado (€)",12,"derecha",2),api.Columna("Estado",10)],
            [[x["numero"],x["certificacion"],x["fecha"],x["clase"],x["referencia"],
              float(_decimal_cert(x["importe"]))*(1 if x["clase"]=="pago" else -1) if x["clase"] in ("pago","reembolso") else None,
              "Reversión" if x["clase"]=="reversion" else ("Vigente" if x in activos else "Revertido")] for x in filas])]
    for f in activos:
        if f["clase"]=="factura":
            bloques.append(api.Parrafo("Factura "+f["numero_factura"]+": presentación "+f["fecha"]+
                "; límite nominal de presentación "+f["limite_presentacion"]+
                ("; presentación tardía." if f["presentacion_tardia"] else "; dentro del plazo nominal.")))
    rects=[x for x in activos if x["clase"]=="regularizacion"]
    if rects:
        bloques.extend([api.Titulo("Facturas rectificativas por diferencias",2),api.Tabla(
            [api.Columna("Cert.",8),api.Columna("Factura",20),api.Columna("Rectifica",20),api.Columna("Acuerdo",22),api.Columna("Δ base (€)",10,"derecha",2),api.Columna("Δ IVA (€)",10,"derecha",2),api.Columna("Líquido nuevo (€)",10,"derecha",2)],
            [[x["certificacion"],x["numero_factura"],x["factura_rectificada"],x["acuerdo"],float(_decimal_cert(x["delta_base"])),float(_decimal_cert(x["delta_iva"])),float(_decimal_cert(x["snapshot"]["liquido"]))] for x in rects]),
            api.Parrafo("Los cobros originales se conservan; los reembolsos se registran separadamente. No se asigna automáticamente un nuevo vencimiento a una deuda rectificada.")])
    bloques.append(api.Parrafo("Art. 198.4 LCSP: plazo nominal de pago desde aprobación; la presentación correcta y oportuna condiciona el devengo de intereses. "
        "No se determina automáticamente la mora legal, intereses, costes de cobro ni vencimientos hábiles. Los abonos y devoluciones independientes no están incluidos en este circuito."))
    return api.Documento(titulo,bloques,horizontal=True)


# Regularización atómica por diferencias, sin revertir cobros efectivos.
def _ultima_regularizacion(propios):
    return next((x for x in reversed(propios) if x["clase"]=="regularizacion"),None)


def _snapshot_vigente(aprob,propios):
    r=_ultima_regularizacion(propios)
    return r["snapshot"] if r else aprob["snapshot"]


def _cobro_neto(propios):
    return sum((_decimal_cert(x["importe"])*(1 if x["clase"]=="pago" else -1)
                for x in propios if x["clase"] in ("pago","reembolso")),Decimal(0))


def _validar_regularizacion(d,comun,propios,activos,aprob,factura):
    if not factura or d.get("rectificativa_acreditada") is not True or d.get("acuerdo_acreditado") is not True:
        raise api.ErrorComplemento("Se exige factura previa, acuerdo y factura rectificativa acreditados.")
    numero=_texto_mov(d.get("numero_factura"),"Serie y número de factura rectificativa",100)
    if any(x["clase"] in ("factura","regularizacion") and x["numero_factura"].casefold()==numero.casefold() for x in activos):
        raise api.ErrorComplemento("Número de factura ya utilizado.")
    ultima=_ultima_regularizacion(propios)
    rectificada=_texto_mov(d.get("factura_rectificada"),"Factura rectificada",100)
    if rectificada not in {x["numero_factura"] for x in propios if x["clase"] in ("factura","regularizacion")}:
        raise api.ErrorComplemento("La factura rectificada no pertenece a esta certificación.")
    emision,acuerdo_fecha=(_fecha_cert(d.get(k)) for k in ("emision","fecha_acuerdo"))
    fecha=_fecha_cert(comun["fecha"])
    if not _fecha_cert(factura["fecha"])<=acuerdo_fecha<=emision<=fecha or any(x["fecha"]>comun["fecha"] for x in propios):
        raise api.ErrorComplemento("Fechas incompatibles con la rectificación o trámites previos.")
    referencia=_texto_mov(d.get("acuerdo"),"Acuerdo económico de rectificación",160)
    movimiento=d.get("movimiento")
    if type(movimiento) is not int or movimiento<1 or (ultima and movimiento<=ultima["movimiento"]):
        raise api.ErrorComplemento("Movimiento económico de rectificación no válido.")
    b,i=(_importe_mov(d.get(k)) for k in ("delta_base","delta_iva"))
    if not (b or i):
        raise api.ErrorComplemento("La rectificación por diferencias debe modificar base o IVA.")
    anterior=_snapshot_vigente(aprob,propios)
    nuevo=_validar_snapshot_tramite(d.get("snapshot"),permitir_cero=True)
    if (nuevo["deducciones"]!=anterior["deducciones"] or nuevo["devoluciones"]!=anterior["devoluciones"]
            or _decimal_cert(nuevo["base"])-_decimal_cert(anterior["base"])!=b
            or _decimal_cert(nuevo["iva"])-_decimal_cert(anterior["iva"])!=i
            or fecha<_fecha_cert(nuevo["fecha_fuentes"])):
        raise api.ErrorComplemento("Las diferencias no concilian con el líquido rectificado.")
    return dict(**comun,aprobacion=aprob["numero"],factura=factura["numero"],numero_factura=numero,
                factura_rectificada=rectificada,emision=emision.isoformat(),fecha_acuerdo=acuerdo_fecha.isoformat(),
                acuerdo=referencia,movimiento=movimiento,delta_base=str(b),delta_iva=str(i),snapshot=nuevo,
                rectificativa_acreditada=True,acuerdo_acreditado=True)


def _guardar_regularizacion(ctx,p,d):
    a=dict(p.ajustes)
    if p.estado!="ejecutado" or p.moneda.nombre not in ("Euro","Euros") or p.decimales!=2:
        raise api.ErrorComplemento("La rectificación requiere obra en ejecución, euros y céntimos.")
    contrato,regs,movs,abonos,ded,filas=_contexto_tramites(p)
    n=d.get("certificacion")
    if type(n) is not int or not 1<=n<=len(regs):
        raise api.ErrorComplemento("Certificación no válida.")
    r=regs[n-1][0]
    m=_validar_movimiento(dict(version=1,numero=len(movs)+1,contrato=contrato,tipo="rectificacion",
        fecha=d.get("fecha_acuerdo"),referencia=d.get("acuerdo"),motivo=d.get("motivo"),
        base=d.get("delta_base"),iva=d.get("delta_iva"),certificacion=n,huella_cert=r["huella"],anula=0),
        contrato,regs,movs)
    nuevos=[*movs,m]
    _deducciones_cert(a,contrato,regs,nuevos,abonos)
    x=_validar_tramite({**d,"version":1,"numero":len(filas)+1,"contrato":contrato,
        "clase":"regularizacion","movimiento":m["numero"],"snapshot":_snapshot_liquido(regs,nuevos,abonos,ded,n)},
        contrato,regs,filas)
    final={**a,_MOVIMIENTO+str(m["numero"]):_json_cert(m),_TRAMITE+str(x["numero"]):_json_cert(x)}
    _tramites_cert(final,contrato,regs,nuevos,abonos,ded)
    if not ctx.preguntar("Registrar simultáneamente la rectificación económica y factura rectificativa por diferencias. "
        "Nuevo líquido: "+x["snapshot"]["liquido"]+" €. Los cobros anteriores se conservan. ¿Continuar?"):
        return
    if dict(ctx.presupuesto.ajustes)!=a:
        raise api.ErrorComplemento("Los datos han cambiado; vuelva a abrir la acción.")
    ctx.guardar_ajustes_obra(final,esperados=a)
    ctx.avisar("Rectificación y factura documentadas en una única operación.")


def regularizar_factura_certificacion(ctx):
    p=ctx.presupuesto
    nums=_numeros_tramite(p,"regularizacion")
    d=ctx.pedir_datos("Factura rectificativa por diferencias",[
        api.Dato("certificacion","Certificación","opcion",nums[-1],opciones=nums),
        api.Dato("acuerdo","Referencia única del acuerdo económico","texto",""),
        api.Dato("fecha_acuerdo","Fecha del acuerdo (AAAA-MM-DD)","texto",""),
        api.Dato("numero_factura","Serie y número de factura rectificativa","texto",""),
        api.Dato("factura_rectificada","Serie y número de factura rectificada","texto",""),
        api.Dato("emision","Emisión de rectificativa (AAAA-MM-DD)","texto",""),
        api.Dato("delta_base","Diferencia de base con signo (€)","numero",0,decimales=2),
        api.Dato("delta_iva","Diferencia de IVA con signo (€)","numero",0,decimales=2),
        api.Dato("acuerdo_acreditado","Acuerdo económico de rectificación acreditado","si_no",False),
        api.Dato("rectificativa_acreditada","Factura rectificativa por diferencias presentada correctamente","si_no",False),
        *_campos_documento_mov()],texto="Fecha documental: presentación de la rectificativa. Art. 15 RD 1619/2012. "
        "No emite facturas, no rectifica mediciones y no devuelve pagos. Solo diferencias de base e IVA documentadas.")
    if d is not None:
        _guardar_regularizacion(ctx,p,{**d,"certificacion":int(d["certificacion"])})


def registrar_reembolso_certificacion(ctx):
    p=ctx.presupuesto
    nums=_numeros_tramite(p,"reembolso")
    d=ctx.pedir_datos("Devolución efectiva de cobro en exceso",[
        api.Dato("certificacion","Certificación","opcion",nums[-1],opciones=nums),
        api.Dato("importe","Importe devuelto (€)","numero",0,decimales=2),
        api.Dato("cobro_acreditado","Reembolso efectivo acreditado documentalmente","si_no",False),
        *_campos_documento_mov()],texto="No ordena la devolución. Solo registra la transferencia de devolución ya realizada.")
    if d is not None:
        _guardar_tramite(ctx,p,"reembolso",{**d,"certificacion":int(d["certificacion"])})


# Tipos legales de interés de demora comercial, Ley 3/2004 art. 7.
# No confundir con interés legal del dinero ni interés tributario.
_TIPOS_MORA = {
    "2021-1":("8.00","BOE-A-2020-17415"),
    "2021-2":("8.00","BOE-A-2021-10869"),
    "2022-1":("8.00","BOE-A-2021-21959"),
    "2022-2":("8.00","BOE-A-2022-10844"),
    "2023-1":("10.50","BOE-A-2022-24416"),
    "2023-2":("12.00","BOE-A-2023-15221"),
    "2024-1":("12.50","BOE-A-2023-26709"),
    "2024-2":("12.25","BOE-A-2024-13089"),
    "2025-1":("11.15","BOE-A-2024-27618"),
    "2025-2":("10.15","BOE-A-2025-13217"),
    "2026-1":("10.15","BOE-A-2025-27201"),
    "2026-2":("10.40","BOE-A-2026-14327"),
}
_SIM_MORA="cert_calculo_mora"


def _tramos_interes_mora(principal,vencimiento,corte,pagos,base_dias):
    # Interés simple: desde el día siguiente al vencimiento hasta el
    # cobro o corte inclusive. El cobro reduce el saldo al día siguiente.
    if base_dias not in ("Actual/365","Actual/Actual"):
        raise api.ErrorComplemento("Convención de días no admitida.")
    if not date(2021,1,1)<=vencimiento<=corte<=date(2026,12,31):
        raise api.ErrorComplemento("Fechas fuera de cobertura de tipos BOE 2021–2026.")
    import calendar
    saldo=principal
    por_fecha={}
    for pago in pagos:
        dia=_fecha_cert(pago["fecha"])
        if dia<=corte:
            por_fecha[dia]=por_fecha.get(dia,Decimal(0))+_positivo_abono(pago["importe"])
    if sum(por_fecha.values(),Decimal(0))>principal:
        raise api.ErrorComplemento("Los cobros exceden el principal de la factura.")
    for dia,importe in por_fecha.items():
        if dia<=vencimiento:
            saldo-=importe
    desde=vencimiento+timedelta(days=1)
    filas=[]
    total=Decimal(0)
    while desde<=corte and saldo>0:
        semestre=1 if desde.month<=6 else 2
        tipo,boe=_TIPOS_MORA[f"{desde.year}-{semestre}"]
        fin_semestre=date(desde.year,6,30) if semestre==1 else date(desde.year,12,31)
        hasta=min(corte,fin_semestre,min((d for d in por_fecha if d>=desde),default=corte))
        dias=(hasta-desde).days+1
        divisor=366 if base_dias=="Actual/Actual" and calendar.isleap(desde.year) else 365
        interes=saldo*Decimal(tipo)*dias/(100*divisor)
        total+=interes
        filas.append(dict(desde=desde.isoformat(),hasta=hasta.isoformat(),dias=dias,
                         principal=str(_red_cert(saldo)),tipo=tipo,boe=boe,divisor=divisor,
                         interes=str(_red_cert(interes)),cobro=str(_red_cert(por_fecha.get(hasta,Decimal(0))))))
        saldo-=por_fecha.get(hasta,Decimal(0))
        desde=hasta+timedelta(days=1)
    pendiente=principal-sum(por_fecha.values(),Decimal(0))
    return dict(tramos=filas,interes=str(_red_cert(total)),pendiente=str(_red_cert(pendiente)),
                dias_mora=sum(x["dias"] for x in filas))


def _calculo_mora(datos,registros,tramites):
    if not isinstance(datos,dict) or not all(datos.get(k) is True for k in ("regimen_confirmado","mora_acreditada","base_confirmada","criterio_confirmado")):
        raise api.ErrorComplemento("Confirme el régimen, vencimiento, principal exigible y criterio de cómputo documentados.")
    n=datos.get("certificacion")
    if type(n) is not int or not 1<=n<=len(registros):
        raise api.ErrorComplemento("Certificación no válida.")
    corte=_fecha_cert(datos.get("fecha_control"))
    activos=_tramites_activos(tramites)
    propios=[x for x in activos if x["certificacion"]==n]
    aprob=next((x for x in propios if x["clase"]=="aprobacion"),None)
    factura=next((x for x in propios if x["clase"]=="factura"),None)
    if not aprob or not factura or not factura["vencimiento_confirmado"]:
        raise api.ErrorComplemento("Se exige aprobación, factura y vencimiento acreditado.")
    if any(x["clase"] in ("regularizacion","reembolso") for x in propios):
        raise api.ErrorComplemento("Facturas rectificativas o reembolsos requieren conciliación individual por deuda y vencimiento.")
    vencimiento=_fecha_cert(factura["vencimiento_confirmado"])
    if corte<_fecha_cert(factura["fecha"]):
        raise api.ErrorComplemento("Fecha de control anterior a la presentación de factura.")
    principal=_positivo_abono(aprob["snapshot"]["liquido"])
    pagos=[{k:x[k] for k in ("numero","fecha","importe","referencia")} for x in propios
           if x["clase"]=="pago" and x["fecha"]<=corte.isoformat()]
    calculo=_tramos_interes_mora(principal,vencimiento,corte,pagos,datos.get("base_dias"))
    referencia=_texto_mov(datos.get("referencia"),"Expediente y fundamento del cálculo",240)
    adicionales=_positivo_abono(datos.get("costes_adicionales",0))
    # Art. 8: fijo de 40 euros por deuda/operación, no por tramo o pago.
    fijo=Decimal("40.00") if calculo["dias_mora"] else Decimal("0.00")
    ref_costes=""
    if adicionales:
        if not fijo or datos.get("costes_acreditados") is not True:
            raise api.ErrorComplemento("Costes adicionales requieren mora y acreditación, sin duplicar la cuantía fija.")
        ref_costes=_texto_mov(datos.get("referencia_costes"),"Justificación de costes adicionales",240)
    reconocidos=_positivo_abono(datos.get("ya_reconocido",0))
    total=_decimal_cert(calculo["interes"])+fijo+adicionales
    if reconocidos>total:
        raise api.ErrorComplemento("Importe ya reconocido superior a la cuantía calculada; requiere conciliación individual.")
    return dict(certificacion=n,fecha_control=corte.isoformat(),referencia=referencia,
                regimen_confirmado=True,mora_acreditada=True,base_confirmada=True,criterio_confirmado=True,
                base_dias=datos["base_dias"],factura=factura["numero_factura"],aprobacion=aprob["numero"],
                tramite_factura=factura["numero"],huella=aprob["snapshot"]["huella"],vencimiento=vencimiento.isoformat(),
                principal=str(principal),pagos=pagos,**calculo,indemnizacion_fija=str(fijo),
                costes_adicionales=str(adicionales),costes_acreditados=bool(adicionales),
                referencia_costes=ref_costes,ya_reconocido=str(reconocidos),total=str(_red_cert(total)),
                diferencia=str(_red_cert(total-reconocidos)))


def calcular_intereses_demora(ctx):
    p=ctx.presupuesto
    if p.estado!="ejecutado" or p.moneda.nombre not in ("Euro","Euros") or p.decimales!=2:
        raise api.ErrorComplemento("El cálculo requiere obra en ejecución, euros y céntimos.")
    a=dict(p.ajustes)
    contrato,regs,_,_,_,tramites=_contexto_tramites(p)
    nums=[str(x["certificacion"]) for x in _tramites_activos(tramites) if x["clase"]=="factura" and x["vencimiento_confirmado"]]
    if not nums:
        raise api.ErrorComplemento("Registre una factura con vencimiento acreditado.")
    d=ctx.pedir_datos("Cálculo auxiliar de intereses de demora",[
        api.Dato("certificacion","Certificación","opcion",nums[-1],opciones=nums),
        api.Dato("fecha_control","Fecha de corte (AAAA-MM-DD)","texto",""),
        api.Dato("base_dias","Convención de cálculo acreditada","opcion","Actual/365",opciones=("Actual/365","Actual/Actual")),
        api.Dato("referencia","Expediente y fundamento del cálculo","texto",""),
        api.Dato("costes_adicionales","Costes acreditados adicionales a los 40 euros (€)","numero",0,decimales=2),
        api.Dato("costes_acreditados","Costes adicionales acreditados, no duplicados","si_no",False),
        api.Dato("referencia_costes","Justificación de costes adicionales","texto",""),
        api.Dato("ya_reconocido","Intereses e indemnización ya reconocidos para esta deuda (€)","numero",0,decimales=2),
        *[api.Dato(k,t,"si_no",False) for k,t in (
            ("regimen_confirmado","Régimen LCSP y Ley 3/2004 aplicable y requisitos acreditados"),
            ("mora_acreditada","Vencimiento e imputabilidad del retraso comprobados"),
            ("base_confirmada","Líquido aprobado coincide con el principal exigible, incluido IVA cuando proceda"),
            ("criterio_confirmado","Convención de días y tratamiento del día de cobro confirmados"))]],
        texto="Interés simple desde el día siguiente al vencimiento hasta el cobro/corte inclusive, "
        "con tipos semestrales BOE 2021–2026. Una cuantía fija de 40 € por operación en mora, no por tramo. "
        "No presume derecho ni registra intereses como cobros. Rectificativas requieren cálculo individual.")
    if d is None:
        return
    r=_calculo_mora({**d,"certificacion":int(d["certificacion"])},regs,tramites)
    if not ctx.preguntar("Intereses: "+r["interes"]+" €; indemnización fija: "+r["indemnizacion_fija"]+
        " €. Guardar cálculo auxiliar (sustituye el anterior de esta certificación)?"):
        return
    if dict(ctx.presupuesto.ajustes)!=a:
        raise api.ErrorComplemento("Los datos han cambiado; vuelva a calcular.")
    ctx.guardar_ajustes_obra({**a,_SIM_MORA+"_"+str(r["certificacion"]):_json_cert(dict(version=1,contrato=contrato,resultado=r))},esperados=a)
    ctx.avisar("Cálculo auxiliar de mora guardado.")


def informe_intereses_demora(p):
    titulo="Intereses de demora y costes de cobro"
    bloques=[_cabecera(p),api.Parrafo("Cálculo auxiliar, no reconocimiento de derecho ni registro de pago. LCSP art. 198.4; Ley 3/2004 arts. 5–8.",negrita=True)]
    claves=[k for k in p.ajustes if k.startswith(_SIM_MORA+"_")]
    if not claves:
        return api.Documento(titulo,[*bloques,api.Parrafo("No hay cálculos auxiliares guardados.")])
    contrato,regs,_,_,_,tramites=_contexto_tramites(p)
    calculos=[]
    for k in claves:
        try:
            sim=json.loads(p.ajustes[k])
            r=sim["resultado"]
            if sim.get("version")!=1 or sim.get("contrato")!=contrato or k!=_SIM_MORA+"_"+str(r["certificacion"]) or _calculo_mora(r,regs,tramites)!=r:
                raise ValueError()
        except (ValueError,TypeError,KeyError,AttributeError,api.ErrorComplemento) as e:
            raise api.ErrorComplemento("Cálculo de mora desactualizado o inconsistente: vuelva a calcular.") from e
        calculos.append(r)
    for r in sorted(calculos,key=lambda x:x["certificacion"]):
        bloques.extend([api.Titulo("Certificación "+str(r["certificacion"])+" — factura "+r["factura"],2),
            api.Campos([("Referencia",r["referencia"]),("Vencimiento acreditado",r["vencimiento"]),("Fecha de control",r["fecha_control"]),
                ("Principal exigible (€)",r["principal"]),("Principal pendiente (€)",r["pendiente"]),("Convención",r["base_dias"])]),
            api.Tabla([api.Columna("Desde",12),api.Columna("Hasta",12),api.Columna("Días",7),
                api.Columna("Principal (€)",14,"derecha",2),api.Columna("Tipo (%)",9),api.Columna("Divisor",7),
                api.Columna("BOE",17),api.Columna("Interés (€)",12,"derecha",2),api.Columna("Cobro (€)",10,"derecha",2)],
                [[e["desde"],e["hasta"],e["dias"],float(_decimal_cert(e["principal"])),e["tipo"],e["divisor"],
                    e["boe"],float(_decimal_cert(e["interes"])),float(_decimal_cert(e["cobro"]))] for e in r["tramos"]]),
            api.Campos([("Intereses (€)",r["interes"]),("Indemnización fija (€)",r["indemnizacion_fija"]),
                ("Costes adicionales (€)",r["costes_adicionales"]),("Total calculado (€)",r["total"]),
                ("Ya reconocido (€)",r["ya_reconocido"]),("Diferencia (€)",r["diferencia"])])])
    bloques.append(api.Parrafo("Se redondea el interés total, no cada tramo intermedio. Los tipos corresponden a operaciones comerciales, "
        "no al interés legal del dinero. La cuantía fija no se multiplica por cobros parciales. Cobertura hasta 31/12/2026; no se extrapolan tipos posteriores."))
    return api.Documento(titulo,bloques,horizontal=True)


# Medición general y propuesta de certificación final (LCSP 242.4.i y 243;
# RGLCAP 166). No equivale a aprobación, factura, pago ni liquidación.
_FINAL="cert_propuesta_final"


def _fuentes_final(p):
    contrato,regs,movs,abonos,ded,_=_contexto_tramites(p)
    if not regs or tuple(sorted(p.certificaciones_archivadas))!=tuple(range(1,len(regs)+1)):
        raise api.ErrorComplemento("Se exige el archivo completo de las certificaciones a cuenta.")
    if any(x.numero>len(regs) or x.estado!="cerrada" for x in p.certificaciones):
        raise api.ErrorComplemento("Existen períodos abiertos o sin registrar: complete antes el archivo.")
    if any(x["tipo"]=="rectificacion" for x in movs):
        raise api.ErrorComplemento("Contratos rectificados requieren conciliación específica de la medición general.")
    if any(_totales_abonos(abonos)):
        raise api.ErrorComplemento("Existen abonos pendientes de reintegro; concilie primero su tratamiento final.")
    condiciones=regs[0][0]["condiciones"]
    if any(_condiciones_cert(r["condiciones"])!=_condiciones_cert(condiciones) for r,_,_ in regs):
        raise api.ErrorComplemento("Las condiciones económicas cambiaron entre períodos: requiere cálculo individual.")
    mods=[x for x in movs if x["tipo"]=="modificacion"]
    if mods:
        return _fuentes_final_modificado(p,contrato,regs,movs,condiciones,mods)
    partidas={}
    huellas=[]
    for r,_,m in regs:
        n=r["numero"]
        a=p.archivo_certificacion(n)
        cert=a.certificacion
        if (json.loads(a.resumen)!=r or cert.periodo.estado!="cerrada" or _huella_cert(cert)!=r["huella"]
                or _red_cert(_decimal_cert(cert.importe_periodo))!=m[0]):
            raise api.ErrorComplemento("Archivo de certificación no conciliado con su registro.")
        huellas.append(dict(numero=n,archivo=a.huella,periodo=r["huella"]))
        actuales={}
        for x in cert.lineas:
            clave=(x.sub_presupuesto,x.codigo)
            if clave in actuales:
                raise api.ErrorComplemento("Código repetido dentro del subpresupuesto: requiere identificación individual.")
            precio=_decimal_cert(x.precio_unitario)
            prevista=_decimal_cert(x.medicion_base)
            if precio<0 or prevista<0:
                raise api.ErrorComplemento("Precio o medición contractual negativos: requiere cálculo individual.")
            info=dict(sub=x.sub_presupuesto,codigo=x.codigo,descripcion=x.descripcion,unidad=x.unidad,
                      precio=str(precio.normalize()),prevista=str(prevista.normalize()))
            actuales[clave]=info
            if n==1:
                partidas[clave]={**info,"cantidad":Decimal(0),"importe":Decimal(0)}
            elif clave not in partidas or any(partidas[clave][k]!=v for k,v in info.items()):
                raise api.ErrorComplemento("Cambios de partidas, precios o mediciones contractuales entre archivos.")
            qperiodo=_decimal_cert(x.medicion_periodo)
            iperiodo=_decimal_cert(x.importe_periodo)
            if _red_cert(qperiodo*precio)!=_red_cert(iperiodo):
                raise api.ErrorComplemento("La partida del período no concilia con su precio fijo.")
            partidas[clave]["cantidad"]+=qperiodo
            partidas[clave]["importe"]+=iperiodo
        if set(actuales)!=set(partidas):
            raise api.ErrorComplemento("Los archivos no comparten el mismo catálogo contractual.")
    if not partidas or len(partidas)>5000:
        raise api.ErrorComplemento("Catálogo vacío o superior a 5000 partidas.")
    filas=[]
    for n,(_,x) in enumerate(sorted(partidas.items()),1):
        q,pem=x["cantidad"],x["importe"]
        if q<0 or pem<0:
            raise api.ErrorComplemento("Medición o valoración a cuenta acumulada negativa.")
        filas.append({k:v for k,v in x.items() if k not in ("cantidad","importe")} |
                     dict(linea=n,certificada=str(q.normalize()),importe_certificado=str(_red_cert(pem))))
    anterior=_sumar_cert([m for _,_,m in regs])
    if sum((_decimal_cert(x["importe_certificado"]) for x in filas),Decimal(0))!=anterior[0]:
        raise api.ErrorComplemento("Las partidas archivadas no concilian con el PEM certificado.")
    base_contrato=_importes_cert(sum((_red_cert(_decimal_cert(x["prevista"])*_decimal_cert(x["precio"])) for x in filas),Decimal(0)),
                                _condiciones_cert(condiciones))[5]
    if base_contrato!=_decimal_cert(contrato[_CONTRATO_IMPORTE]):
        raise api.ErrorComplemento("El catálogo y las condiciones archivadas no concilian con la adjudicación inicial sin IVA.")
    return contrato,regs,movs,condiciones,filas,anterior,huellas



def _fuentes_final_modificado(p,contrato,regs,movs,condiciones,mods):
    # Caso verificable: catálogo inicial archivado y cada modificación
    # aprobada entre dos períodos completos, con un catálogo posterior.
    if any(x["anula"] for x in mods):
        raise api.ErrorComplemento("Modificaciones revertidas requieren conciliación individual.")
    if any(x["fecha"]<=regs[0][0]["hasta"] for x in mods):
        raise api.ErrorComplemento("Se necesita un catálogo inicial archivado antes de la primera modificación.")
    if any(x["fecha"]>regs[-1][0]["desde"] for x in mods):
        raise api.ErrorComplemento("Falta un período completo archivado después de la modificación.")
    def valorar(cat):
        pem=sum((_red_cert(_decimal_cert(x["prevista"])*_decimal_cert(x["precio"])) for x in cat.values()),Decimal(0))
        return _importes_cert(pem,_condiciones_cert(condiciones))[5]
    partidas={}
    anterior_cat={}
    huellas=[]
    aplicadas=set()
    inicial=_decimal_cert(contrato[_CONTRATO_IMPORTE])
    vigente=inicial
    for r,_,m in regs:
        n=r["numero"]
        a=p.archivo_certificacion(n)
        cert=a.certificacion
        if (json.loads(a.resumen)!=r or cert.periodo.estado!="cerrada" or _huella_cert(cert)!=r["huella"]
                or _red_cert(_decimal_cert(cert.importe_periodo))!=m[0]):
            raise api.ErrorComplemento("Archivo de certificación no conciliado con su registro.")
        h=dict(numero=n,archivo=a.huella,periodo=r["huella"])
        huellas.append(h)
        cat={}
        ejecucion={}
        for x in cert.lineas:
            clave=(x.sub_presupuesto,x.codigo)
            pu=_decimal_cert(x.precio_unitario)
            prevista=_decimal_cert(x.medicion_base)
            if clave in cat or pu<0 or prevista<0:
                raise api.ErrorComplemento("Catálogo modificado con código duplicado, precio o medición negativos.")
            cat[clave]=dict(sub=x.sub_presupuesto,codigo=x.codigo,descripcion=x.descripcion,unidad=x.unidad,
                           precio=str(pu.normalize()),prevista=str(prevista.normalize()))
            q=_decimal_cert(x.medicion_periodo)
            imp=_decimal_cert(x.importe_periodo)
            if _red_cert(q*pu)!=_red_cert(imp):
                raise api.ErrorComplemento("La ejecución del período no concilia con el precio archivado.")
            ejecucion[clave]=(q,imp)
        if not cat:
            raise api.ErrorComplemento("Catálogo contractual vacío.")
        if n==1:
            if valorar(cat)!=inicial:
                raise api.ErrorComplemento("El primer catálogo no concilia con la adjudicación inicial.")
        else:
            desde=r["desde"]
            hasta_anterior=regs[n-2][0]["hasta"]
            tramo=[x for x in mods if hasta_anterior<x["fecha"]<=desde]
            if len(tramo)>1 or any(x["numero"] in aplicadas for x in tramo):
                raise api.ErrorComplemento("Se exige un catálogo archivado independiente para cada modificación.")
            if cat!=anterior_cat and not tramo:
                raise api.ErrorComplemento("Cambio de catálogo sin modificación aprobada entre períodos.")
            if tramo:
                mod=tramo[0]
                nuevo=valorar(cat)
                if nuevo-vigente!=_decimal_cert(mod["base"]):
                    raise api.ErrorComplemento("La variación del catálogo no concilia con el importe del modificado.")
                h["modificacion"]=dict(numero=mod["numero"],fecha=mod["fecha"],referencia=mod["referencia"],
                    base=mod["base"],anterior=str(vigente),vigente=str(nuevo))
                vigente=nuevo
                aplicadas.add(mod["numero"])
        for clave,x in cat.items():
            if clave in partidas:
                previo=partidas[clave]
                if clave not in anterior_cat or any(previo[k]!=x[k] for k in ("precio","descripcion","unidad")):
                    raise api.ErrorComplemento("Reaparición o cambio de precio, descripción o unidad: requiere conciliación individual.")
                previo["prevista"]=x["prevista"]
            else:
                partidas[clave]={**x,"inicial":x["prevista"] if n==1 else "0",
                    "modificacion_alta":0 if n==1 else h["modificacion"]["numero"],
                    "cantidad":Decimal(0),"importe":Decimal(0)}
            q,imp=ejecucion[clave]
            partidas[clave]["cantidad"]+=q
            partidas[clave]["importe"]+=imp
        for clave in set(anterior_cat)-set(cat):
            x=partidas[clave]
            if x["cantidad"] or x["importe"]:
                raise api.ErrorComplemento("Partida suprimida con ejecución anterior: requiere conciliación individual.")
            x["prevista"]="0"
            x["suprimida"]=True
        anterior_cat=cat
    if aplicadas!={x["numero"] for x in mods}:
        raise api.ErrorComplemento("No se han conciliado todas las modificaciones entre períodos completos.")
    if len(partidas)>5000:
        raise api.ErrorComplemento("Catálogo superior a 5000 partidas.")
    filas=[]
    for n,(_,x) in enumerate(sorted(partidas.items()),1):
        q,pem=x["cantidad"],x["importe"]
        if q<0 or pem<0:
            raise api.ErrorComplemento("Medición o valoración a cuenta acumulada negativa.")
        filas.append({k:v for k,v in x.items() if k not in ("cantidad","importe")} |
                     dict(linea=n,certificada=str(q.normalize()),importe_certificado=str(_red_cert(pem))))
    anterior=_sumar_cert([m for _,_,m in regs])
    if sum((_decimal_cert(x["importe_certificado"]) for x in filas),Decimal(0))!=anterior[0]:
        raise api.ErrorComplemento("Las partidas archivadas no concilian con el PEM certificado.")
    return contrato,regs,movs,condiciones,filas,anterior,huellas


def _calculo_final(p,d):
    contrato,regs,movs,condiciones,filas,anterior,huellas=_fuentes_final(p)
    if not isinstance(d,dict) or not all(d.get(k) is True for k in ("recepcion_confirmada","medicion_confirmada","audiencia_confirmada","archivo_completo","criterio_confirmado")):
        raise api.ErrorComplemento("Acredite recepción conforme, medición general, audiencia, archivo completo y criterio contractual.")
    recepcion,medicion,expedicion=(_fecha_cert(d.get(k)) for k in ("recepcion","medicion","expedicion"))
    if not _fecha_cert(regs[-1][0]["hasta"])<=recepcion<=medicion<=expedicion:
        raise api.ErrorComplemento("Fechas incompatibles con la última certificación a cuenta y la recepción.")
    ref_recepcion=_texto_mov(d.get("ref_recepcion"),"Acta de recepción",160)
    ref_medicion=_texto_mov(d.get("ref_medicion"),"Acta de medición general",160)
    ref_audiencia=_texto_mov(d.get("ref_audiencia"),"Audiencia y resolución de reparos",160)
    ref_expedicion=_texto_mov(d.get("ref_expedicion"),"Certificación final expedida",160)
    plazo_medicion=_entero_control(d.get("plazo_medicion",1),1,12)
    plazo_aprobacion=_entero_control(d.get("plazo_aprobacion",3),3,5)
    ampliacion=""
    if plazo_medicion!=1 or plazo_aprobacion!=3:
        ampliacion=_texto_mov(d.get("ref_ampliacion"),"Previsión del PCAP y justificación de ampliación",200)
    valor_estimado=_positivo_abono(d.get("valor_estimado",0))
    if plazo_aprobacion>3 and (valor_estimado<=Decimal("12000000") or d.get("complejidad_confirmada") is not True):
        raise api.ErrorComplemento("La ampliación de aprobación exige valor estimado superior a 12 millones y especial complejidad documentada.")
    limite_medicion=_anadir_meses(recepcion,plazo_medicion)
    limite_expedicion=limite_medicion+timedelta(days=10)
    limite_aprobacion=_anadir_meses(recepcion,plazo_aprobacion)
    # El plazo de aprobación se toma de la LCSP vigente, no del plazo
    # de dos meses del antiguo art. 166.9 RGLCAP.
    entradas=d.get("mediciones")
    if not isinstance(entradas,list) or len(entradas)!=len(filas):
        raise api.ErrorComplemento("La medición general debe comprender todas las partidas archivadas.")
    sal=[]
    for x,e in zip(filas,entradas):
        if not isinstance(e,dict) or e.get("linea")!=x["linea"]:
            raise api.ErrorComplemento("Numeración de la medición general no conciliada.")
        q=_numero_revision(e.get("final"),0,Decimal("1000000000000"))
        if q!=q.quantize(Decimal("0.00000001")):
            raise api.ErrorComplemento("La medición admite hasta ocho decimales.")
        if x.get("suprimida") and q:
            raise api.ErrorComplemento("Una partida suprimida sin ejecución no admite medición final positiva.")
        pu=_decimal_cert(x["precio"])
        prevista=_decimal_cert(x["prevista"])
        certificada=_decimal_cert(x["certificada"])
        imp=_red_cert(q*pu)
        sal.append({**x,"final":str(q.normalize()),"importe_final":str(imp),
                    "dif_medicion":str((q-prevista).normalize()),
                    "dif_certificada":str((q-certificada).normalize()),
                    "dif_importe":str(_red_cert(imp-_decimal_cert(x["importe_certificado"])))})
    pem=sum((_decimal_cert(x["importe_final"]) for x in sal),Decimal(0))
    final=_importes_cert(pem,_condiciones_cert(condiciones))
    dif=tuple(f-a for f,a in zip(final,anterior))
    adjudicacion=_decimal_cert(contrato[_CONTRATO_IMPORTE])
    modificaciones=[h["modificacion"] for h in huellas if "modificacion" in h]
    vigente=adjudicacion+sum((_decimal_cert(x["base"]) for x in modificaciones),Decimal(0))
    variacion=final[5]-adjudicacion
    exceso=final[5]-vigente
    ref_excesos=""
    if exceso>adjudicacion*Decimal("0.10"):
        raise api.ErrorComplemento("El incremento global supera el 10 % del precio inicial; no se admite por el flujo simplificado de excesos de medición.")
    if any(_decimal_cert(x["dif_medicion"])>0 for x in sal):
        if d.get("solo_mediciones") is not True:
            raise api.ErrorComplemento("Acredite que los excesos corresponden exclusivamente a cantidades de unidades previstas.")
        ref_excesos=_texto_mov(d.get("ref_excesos"),"Justificación y cobertura de excesos de medición",200)
    rb,ri=_totales_revision(movs)
    # No se extrapola el último Kt a la diferencia final. La revisión
    # definitiva pendiente se concilia en otro procedimiento.
    resultado=dict(recepcion=recepcion.isoformat(),medicion=medicion.isoformat(),expedicion=expedicion.isoformat(),
                ref_recepcion=ref_recepcion,ref_medicion=ref_medicion,ref_audiencia=ref_audiencia,ref_expedicion=ref_expedicion,
                recepcion_confirmada=True,medicion_confirmada=True,audiencia_confirmada=True,archivo_completo=True,criterio_confirmado=True,
                plazo_medicion=plazo_medicion,plazo_aprobacion=plazo_aprobacion,valor_estimado=str(valor_estimado),
                complejidad_confirmada=plazo_aprobacion>3,ref_ampliacion=ampliacion,
                limite_medicion=limite_medicion.isoformat(),limite_expedicion=limite_expedicion.isoformat(),
                limite_aprobacion=limite_aprobacion.isoformat(),solo_mediciones=bool(ref_excesos),ref_excesos=ref_excesos,
                mediciones=[dict(linea=x["linea"],final=x["final"]) for x in sal],filas=sal,
                condiciones=condiciones,archivos=huellas,contrato=contrato,importe_anterior=list(map(str,anterior)),
                importe_final=list(map(str,final)),diferencias=list(map(str,dif)),
                variacion_sin_iva=str(_red_cert(variacion)),porcentaje_variacion=str(_red_cert(100*variacion/adjudicacion)),
                revision_registrada_base=str(_red_cert(rb)),revision_registrada_iva=str(_red_cert(ri)))
    if modificaciones:
        resultado.update(modificaciones=modificaciones,contrato_vigente=str(_red_cert(vigente)),
                         exceso_sobre_vigente=str(_red_cert(exceso)))
    return resultado


def _guardar_propuesta_final(ctx,p,d):
    _bloquear_edicion_final(p)
    a=dict(p.ajustes)
    if p.estado!="ejecutado" or p.moneda.nombre not in ("Euro","Euros") or p.decimales!=2:
        raise api.ErrorComplemento("La propuesta requiere obra en ejecución, euros y céntimos.")
    r=_calculo_final(p,d)
    g=_garantia_obra(p)
    if g and (g["recepcion"]!=r["recepcion"] or g["ref_recepcion"]!=r["ref_recepcion"]):
        raise api.ErrorComplemento("La recepción de la propuesta no coincide con la garantía registrada.")
    if not ctx.preguntar("Diferencia de valoración de obra con IVA: "+r["diferencias"][7]+
        " €. Guardar propuesta de certificación final (sustituye la anterior, no aprueba ni registra pago)?"):
        return
    q=ctx.presupuesto
    if dict(q.ajustes)!=a or _calculo_final(q,d)!=r:
        raise api.ErrorComplemento("Los datos han cambiado; vuelva a abrir la acción.")
    # Guardar cantidades y documentación, no duplicar el catálogo archivado.
    derivadas={"filas","mediciones","condiciones","archivos","contrato","importe_anterior","importe_final","diferencias",
               "variacion_sin_iva","porcentaje_variacion","revision_registrada_base","revision_registrada_iva",
               "limite_medicion","limite_expedicion","limite_aprobacion","modificaciones","contrato_vigente","exceso_sobre_vigente"}
    entrada={k:v for k,v in r.items() if k not in derivadas}
    entrada["cantidades"]=[x["final"] for x in r["mediciones"]]
    huella=hashlib.sha256(_json_cert(r).encode("utf-8")).hexdigest()
    ctx.guardar_ajustes_obra({**a,_FINAL:_json_cert(dict(version=1,entrada=entrada,huella=huella))},esperados=a)
    ctx.avisar("Propuesta de certificación final guardada.")


def preparar_certificacion_final(ctx):
    p=ctx.presupuesto
    _,_,_,_,filas,_,_=_fuentes_final(p)
    d=ctx.pedir_datos("Medición general y certificación final",[
        api.Dato("recepcion","Recepción conforme (AAAA-MM-DD)","texto",""),
        api.Dato("ref_recepcion","Acta de recepción","texto",""),
        api.Dato("medicion","Fecha de medición general (AAAA-MM-DD)","texto",""),
        api.Dato("ref_medicion","Acta de medición general y relación valorada","texto",""),
        api.Dato("ref_audiencia","Notificación, audiencia y resolución de reparos","texto",""),
        api.Dato("expedicion","Expedición de certificación final (AAAA-MM-DD)","texto",""),
        api.Dato("ref_expedicion","Referencia del documento expedido","texto",""),
        api.Dato("plazo_medicion","Plazo de medición en meses según PCAP","entero",1,minimo=1,maximo=12),
        api.Dato("plazo_aprobacion","Plazo de aprobación en meses","entero",3,minimo=3,maximo=5),
        api.Dato("ref_ampliacion","Cláusula y justificación de ampliación","texto",""),
        api.Dato("valor_estimado","Valor estimado, sin IVA, si se amplía aprobación (€)","numero",0),
        api.Dato("complejidad_confirmada","Especial complejidad de medición/liquidación acreditada","si_no",False),
        api.Dato("solo_mediciones","Excesos exclusivamente de cantidades de unidades previstas","si_no",False),
        api.Dato("ref_excesos","Justificación y cobertura documentadas de excesos","texto",""),
        *[api.Dato(k,t,"si_no",False) for k,t in (
            ("recepcion_confirmada","Acta de recepción conforme acreditada"),
            ("medicion_confirmada","Medición general y relación valorada acreditadas"),
            ("audiencia_confirmada","Audiencia y reparos resueltos acreditados"),
            ("archivo_completo","Todas las certificaciones a cuenta están archivadas"),
            ("criterio_confirmado","Catálogos, precios y condiciones acreditados; modificados y altas aprobados antes de certificar, si existen"))]],
        texto="LCSP arts. 242.4.i y 243; RGLCAP art. 166. La propuesta distingue valoración final de obra y revisión de precios. No es liquidación.")
    if d is None:
        return
    e=ctx.pedir_datos("Cantidades de la medición general",[
        api.Dato("mediciones","Introduzca únicamente la cantidad final real de cada partida","tabla",
            [dict(linea=x["linea"],codigo=x["sub"]+" / "+x["codigo"],descripcion=x["descripcion"],unidad=x["unidad"],
                  prevista=x["prevista"],certificada=x["certificada"],final=float(_decimal_cert(x["certificada"]))) for x in filas],
            columnas=[api.Dato("linea","N.º","entero",0),api.Dato("codigo","Código","texto",""),api.Dato("descripcion","Descripción","texto",""),
                      api.Dato("unidad","Ud.","texto",""),api.Dato("prevista","Contractual","texto",""),api.Dato("certificada","A cuenta","texto",""),
                      api.Dato("final","Medición final","numero",0,decimales=min(8,max(2,p.decimales_metrado)))])],
        texto="La numeración identifica las partidas archivadas. Las descripciones y precios se recuperan del archivo, no de la tabla editable.")
    if e is not None:
        _guardar_propuesta_final(ctx,p,{**d,**e})


def _recuperar_propuesta_final(p):
    if _FINAL not in p.ajustes:
        raise api.ErrorComplemento("Prepare primero la propuesta de certificación final.")
    try:
        sim=json.loads(p.ajustes[_FINAL])
        entrada=dict(sim["entrada"])
        cantidades=entrada.pop("cantidades")
        if sim.get("version")!=1 or not isinstance(cantidades,list):
            raise ValueError()
        r=_calculo_final(p,{**entrada,"mediciones":[dict(linea=n,final=q) for n,q in enumerate(cantidades,1)]})
        if hashlib.sha256(_json_cert(r).encode("utf-8")).hexdigest()!=sim["huella"]:
            raise ValueError()
    except (ValueError,TypeError,KeyError,AttributeError,api.ErrorComplemento) as e:
        raise api.ErrorComplemento("Propuesta final desactualizada o inconsistente: vuelva a calcular.") from e
    return r


def informe_certificacion_final(p):
    titulo="Medición general y propuesta de certificación final"
    if _FINAL not in p.ajustes:
        return api.Documento(titulo,[_cabecera(p),api.Parrafo("No hay propuesta final guardada.")])
    r=_recuperar_propuesta_final(p)
    bloques=[_cabecera(p),api.Parrafo("PROPUESTA INTERNA. No constituye aprobación, recepción, factura ni liquidación del contrato.",negrita=True),
        api.Campos([("Recepción",r["recepcion"]+" / "+r["ref_recepcion"]),("Medición general",r["medicion"]+" / "+r["ref_medicion"]),
            ("Audiencia",r["ref_audiencia"]),("Expedición",r["expedicion"]+" / "+r["ref_expedicion"]),
            ("Límite nominal medición",r["limite_medicion"]),("Límite nominal expedición",r["limite_expedicion"]),
            ("Límite nominal aprobación",r["limite_aprobacion"])]),
        api.Titulo("Medición general y diferencias por partida",2),
        api.Tabla([api.Columna("Código",12),api.Columna("Partida",20),api.Columna("Ud.",5),
            api.Columna("Prevista",9,"derecha",p.decimales_metrado),api.Columna("A cuenta",9,"derecha",p.decimales_metrado),
            api.Columna("Final",9,"derecha",p.decimales_metrado),api.Columna("Exceso/defecto",9,"derecha",p.decimales_metrado),
            api.Columna("PU (€)",8,"derecha",2),api.Columna("Final (€)",10,"derecha",2),api.Columna("Dif. a cuenta (€)",9,"derecha",2)],
            [[x["sub"]+" / "+x["codigo"],x["descripcion"],x["unidad"],*[float(_decimal_cert(x[k])) for k in
                ("prevista","certificada","final","dif_medicion","precio","importe_final","dif_importe")]] for x in r["filas"]]),
        api.Titulo("Conciliación de valoración económica de obra",2),
        api.Tabla([api.Columna("Concepto",46),api.Columna("A cuenta (€)",18,"derecha",2),api.Columna("A origen final (€)",18,"derecha",2),
            api.Columna("Diferencia (€)",18,"derecha",2)],
            [[t,*[float(_decimal_cert(r[k][i])) for k in ("importe_anterior","importe_final","diferencias")]] for i,t in enumerate(
                ("PEM","Gastos generales","Beneficio industrial","Antes de adjudicación","Ajuste adjudicación","Base sin IVA","IVA","Total con IVA"))]),
        api.Campos([("Variación global sobre adjudicación sin IVA (€)",r["variacion_sin_iva"]),
            ("Variación global (%)",r["porcentaje_variacion"]),("Revisión ya registrada sin IVA (€)",r["revision_registrada_base"]),
            ("IVA de revisión registrado (€)",r["revision_registrada_iva"])]),
        api.Parrafo("El saldo de valoración no equivale al saldo de cobro. No se descuentan pagos, retenciones ni se añade revisión pendiente; "
                    "las diferencias de revisión se concilian separadamente. Los plazos son nominales y requieren comprobación del calendario aplicable.")]
    if r.get("modificaciones"):
        bloques.extend([api.Titulo("Conciliación de modificaciones contractuales",2),
            api.Tabla([api.Columna("Fecha",15),api.Columna("Documento",25),
                api.Columna("Variación (€)",20,"derecha",2),api.Columna("Anterior (€)",20,"derecha",2),
                api.Columna("Vigente (€)",20,"derecha",2)],
                [[x["fecha"],x["referencia"],*[float(_decimal_cert(x[k])) for k in ("base","anterior","vigente")]]
                    for x in r["modificaciones"]]),
            api.Campos([("Contrato vigente sin IVA (€)",r["contrato_vigente"]),
                ("Diferencia sobre contrato vigente (€)",r["exceso_sobre_vigente"])]),
            api.Titulo("Evolución de cantidades contractuales",2),
            api.Tabla([api.Columna("Código",20),api.Columna("Partida",32),
                api.Columna("Inicial",16,"derecha",p.decimales_metrado),
                api.Columna("Vigente",16,"derecha",p.decimales_metrado),api.Columna("Alta modificado n.º",16)],
                [[x["sub"]+" / "+x["codigo"],x["descripcion"],float(_decimal_cert(x["inicial"])),
                  float(_decimal_cert(x["prevista"])),str(x["modificacion_alta"]) if x["modificacion_alta"] else "Inicial"]
                 for x in r["filas"]]),
            api.Parrafo("La diferencia sobre el contrato vigente excluye los modificados ya aprobados; "
                        "el límite de exceso se contrasta con el 10 % del precio inicial. "
                        "La procedencia y el cómputo de excesos anteriores deben acreditarse en el expediente.")])
    if r["ref_excesos"]:
        bloques.append(api.Parrafo("Excesos de medición: "+r["ref_excesos"]))
    if r["medicion"]>r["limite_medicion"] or r["expedicion"]>r["limite_expedicion"]:
        bloques.append(api.Parrafo("Se han superado plazos nominales de medición o expedición; revise el expediente.",negrita=True))
    bloques.extend(_bloques_revision_final(p,r))
    return api.Documento(titulo,bloques,horizontal=True)


# Art. 106 RGLCAP: media aritmética de meses, no de certificaciones.
_REV_FINAL = "cert_revision_final"

def _calculo_revision_final(final, movimientos, d):
    if final.get("modificaciones"):
        return _calculo_revision_final_modificada(final,movimientos,d)
    return _calculo_revision_final_ambito(final,movimientos,d)


def _calculo_revision_final_ambito(final,movimientos,d,ambito=None):
    if not isinstance(d,dict) or not all(d.get(k) is True for k in
            ("meses_confirmados","base_confirmada","criterio_confirmado","iva_confirmado")):
        raise api.ErrorComplemento("Acredite todos los meses con derecho a revisión, base, criterio e IVA.")
    referencia=_texto_mov(d.get("referencia"),"Justificación contractual y relación mensual",200)
    entrada=d.get("meses")
    if not isinstance(entrada,str):
        raise api.ErrorComplemento("Indique los meses con derecho a revisión.")
    meses=[_mes_revision(x.strip()) for x in entrada.split(",")]
    if len(set(meses))!=len(meses):
        raise api.ErrorComplemento("No repita meses en la relación documentada.")
    meses=sorted(meses)
    adicional=_importe_mov(final["diferencias"][5])
    base=_importe_mov(d.get("base_revisable"))
    if abs(base)>abs(adicional) or (base and (base>0)!=(adicional>0)):
        raise api.ErrorComplemento("La base revisable debe tener el signo del adicional y no superar su importe absoluto.")
    iva_pct=_condiciones_cert(final["condiciones"])[3]
    # Tomar el último movimiento activo de cada certificación y mes.
    # Los movimientos de regularización sustituyen, no añaden coeficientes.
    ultimos={}
    for x in _revisiones_activas(movimientos):
        rev=x["revision"]
        control=rev.get("control_ordinario") or {}
        if _ambito_revision(rev)!=ambito or control.get("abonos_revision"):
            raise api.ErrorComplemento("Las revisiones de otro ámbito o con abonos requieren conciliación individual.")
        ultimos[(x["certificacion"],rev["mes"])]=x
    if not ultimos or {m for _,m in ultimos}!=set(meses):
        raise api.ErrorComplemento("Los meses documentados no coinciden con todos los meses de revisión activos.")
    firmas={_firma_revision(x["revision"]) for x in ultimos.values()}
    if len(firmas)!=1:
        raise api.ErrorComplemento("Se exige una única fórmula contractual e índices base invariantes.")
    filas=[]
    coeficientes={}
    provisionales=set()
    calculado_previo=Decimal(0)
    reconocido_previo=Decimal(0)
    iva_previo=Decimal(0)
    iva_teorico=Decimal(0)
    for (cert,mes),x in sorted(ultimos.items()):
        r=x["revision"]
        kt=_decimal_cert(r["kt"])
        if mes in coeficientes and coeficientes[mes]!=kt:
            raise api.ErrorComplemento("Coeficientes distintos para el mismo mes: requiere conciliación individual.")
        coeficientes[mes]=kt
        if r["situacion"]=="Provisional":
            provisionales.add(mes)
        b,i=_saldo_revision(movimientos,cert,mes,ambito)
        calculado=_decimal_cert(r["calculado"])
        calculado_previo+=calculado
        reconocido_previo+=b
        iva_previo+=i
        iva_teorico+=_red_cert(calculado*iva_pct/100)
        filas.append(dict(certificacion=cert,mes=mes,movimiento=x["numero"],kt=str(kt),
            situacion=r["situacion"],fuente=r["fuente_indices"],calculado=str(calculado),
            reconocido=str(b),iva=str(i)))
    # No redondear la media antes de calcular el importe monetario.
    media=sum(coeficientes.values(),Decimal(0))/len(coeficientes)
    revision=_importe_mov(_red_cert(base*(media-1)))
    iva_revision=_importe_mov(_red_cert(revision*iva_pct/100))
    diferencia=_importe_mov(_red_cert(calculado_previo-reconocido_previo))
    diferencia_iva=_importe_mov(_red_cert(iva_teorico-iva_previo))
    return dict(referencia=referencia,meses=",".join(meses),base_revisable=str(base),
        meses_confirmados=True,base_confirmada=True,criterio_confirmado=True,iva_confirmado=True,
        adicional=str(adicional),formula=next(iter(firmas))[0],filas=filas,
        coeficientes=[dict(mes=m,kt=str(coeficientes[m]),situacion="Provisional" if m in provisionales else "Definitiva") for m in meses],
        situacion="Provisional" if provisionales else "Definitiva",
        media=str(media.quantize(_REV_PRECISION,rounding=ROUND_HALF_UP)),
        revision=str(revision),iva_revision=str(iva_revision),
        revision_previa_calculada=str(_red_cert(calculado_previo)),revision_previa_reconocida=str(_red_cert(reconocido_previo)),
        regularizacion_base=str(diferencia),regularizacion_iva=str(diferencia_iva),
        total_estimado=str(_red_cert(_decimal_cert(final["diferencias"][7])+revision+iva_revision+diferencia+diferencia_iva)),
        huella_propuesta=hashlib.sha256(_json_cert(final).encode("utf-8")).hexdigest())


def _guardar_revision_final(ctx,p,d):
    _bloquear_edicion_final(p)
    a=dict(p.ajustes)
    final=_recuperar_propuesta_final(p)
    _,_,movs,_,_,_,_=_fuentes_final(p)
    r=_calculo_revision_final(final,movs,d)
    if not ctx.preguntar("Revisión del adicional: "+r["revision"]+" € sin IVA ("+r["situacion"]+
            "). Guardar cálculo auxiliar sin aprobar, facturar ni reconocer deuda?"):
        return
    q=ctx.presupuesto
    if dict(q.ajustes)!=a:
        raise api.ErrorComplemento("Los datos han cambiado; vuelva a abrir la acción.")
    resultado=_calculo_revision_final(_recuperar_propuesta_final(q),_fuentes_final(q)[2],d)
    if resultado!=r:
        raise api.ErrorComplemento("La propuesta o las revisiones han cambiado.")
    claves=("referencia","meses_confirmados","base_confirmada","criterio_confirmado","iva_confirmado")
    entrada={k:r[k] for k in claves}
    if final.get("modificaciones"):
        entrada["ambitos"]=r["ambitos_entrada"]
    else:
        entrada.update(meses=r["meses"],base_revisable=r["base_revisable"])
    huella=hashlib.sha256(_json_cert(r).encode("utf-8")).hexdigest()
    ctx.guardar_ajustes_obra({**a,_REV_FINAL:_json_cert(dict(version=1,entrada=entrada,huella=huella))},esperados=a)
    ctx.avisar("Cálculo auxiliar de revisión final guardado.")


def calcular_revision_final(ctx):
    p=ctx.presupuesto
    final=_recuperar_propuesta_final(p)
    movs=_fuentes_final(p)[2]
    if final.get("modificaciones"):
        return _pedir_revision_final_modificada(ctx,p,final,movs)
    meses=sorted({x["revision"]["mes"] for x in _revisiones_activas(movs)})
    if not meses:
        raise api.ErrorComplemento("No existen revisiones mensuales activas.")
    d=ctx.pedir_datos("Revisión de precios del adicional final",[
        api.Dato("meses","Todos los meses con derecho a revisión, separados por comas","parrafo",",".join(meses)),
        api.Dato("base_revisable","Parte del adicional con derecho a revisión, sin IVA (€)","numero",0,minimo=-1e12,maximo=1e12,decimales=2),
        api.Dato("referencia","Referencia de la fórmula, relación mensual y justificación","texto",""),
        api.Dato("meses_confirmados","He comprobado que están todos los meses procedentes, sin omisiones","si_no",False),
        api.Dato("base_confirmada","Base revisable y signo acreditados en el expediente","si_no",False),
        api.Dato("criterio_confirmado","Una única fórmula y criterio de regularización acreditados","si_no",False),
        api.Dato("iva_confirmado","IVA de las condiciones archivadas aplicable a las diferencias","si_no",False)],
        texto="Art. 106 RGLCAP. Se usa una media aritmética por mes, no ponderada por importe. "
              "Adicional sin IVA: "+final["diferencias"][5]+" €. El cálculo no reconoce deuda.")
    if d is not None:
        _guardar_revision_final(ctx,p,d)


def _bloques_revision_final(p,final):
    if _REV_FINAL not in p.ajustes:
        return [api.Parrafo("No se ha calculado la revisión de precios del adicional final.")]
    try:
        sim=json.loads(p.ajustes[_REV_FINAL])
        r=_calculo_revision_final(final,_fuentes_final(p)[2],sim["entrada"])
        if sim.get("version")!=1 or hashlib.sha256(_json_cert(r).encode("utf-8")).hexdigest()!=sim["huella"]:
            raise ValueError()
    except (ValueError,TypeError,KeyError,AttributeError,api.ErrorComplemento):
        # No impedir imprimir la medición general si caduca el cálculo auxiliar.
        return [api.Parrafo("Revisión final desactualizada o inconsistente: recalcule antes de conciliar.",negrita=True)]
    if final.get("modificaciones"):
        return _informe_revision_final_modificada(r)
    return [api.Titulo("Revisión de precios del adicional final (art. 106 RGLCAP)",2),
        api.Campos([("Referencia",r["referencia"]),("Fórmula",r["formula"]),("Situación",r["situacion"]),
            ("Base revisable sin IVA (€)",r["base_revisable"]),("Media aritmética Kt",r["media"])]),
        api.Tabla([api.Columna("Mes",25),api.Columna("Kt",40),api.Columna("Situación",35)],
            [[x["mes"],x["kt"],x["situacion"]] for x in r["coeficientes"]]),
        api.Tabla([api.Columna("Certificación",12),api.Columna("Mes",12),api.Columna("Movimiento",12),
            api.Columna("Situación",15),api.Columna("Calculado (€)",15,"derecha",2),
            api.Columna("Reconocido (€)",17,"derecha",2),api.Columna("Fuente",17)],
            [[x["certificacion"],x["mes"],x["movimiento"],x["situacion"],
              float(_decimal_cert(x["calculado"])),float(_decimal_cert(x["reconocido"])),x["fuente"]] for x in r["filas"]]),
        api.Campos([("Revisión del adicional sin IVA (€)",r["revision"]),("IVA de revisión del adicional (€)",r["iva_revision"]),
            ("Diferencias previas de revisión sin IVA (€)",r["regularizacion_base"]),("Diferencias previas de IVA (€)",r["regularizacion_iva"]),
            ("Adicional total estimado con diferencias (€)",r["total_estimado"])]),
        api.Parrafo("Cálculo auxiliar: las diferencias previas se muestran frente a los importes reconocidos, "
            "no se registran como nuevos movimientos. Si cambian los índices o el adicional, recalcule; no extrapole "
            "el último coeficiente. No equivale a aprobación, factura, saldo bancario o liquidación.",negrita=True)]


# Revisión diferenciada del adicional de contratos modificados.
def _ambitos_final(final,movimientos):
    condiciones=_condiciones_cert(final["condiciones"])
    grupos={None:dict(nombre="Obra original",anterior=Decimal(0),final=Decimal(0))}
    for x in final["filas"]:
        mod=x["modificacion_alta"]
        clave=(mod,x["codigo"].casefold()) if mod else None
        if mod and clave in grupos:
            raise api.ErrorComplemento("Código de unidad nueva ambiguo entre subpresupuestos.")
        g=grupos.setdefault(clave,dict(nombre="Mod. "+str(mod)+" / "+x["codigo"],anterior=Decimal(0),final=Decimal(0)))
        g["anterior"]+=_decimal_cert(x["importe_certificado"])
        g["final"]+=_decimal_cert(x["importe_final"])
    activos=_revisiones_activas(movimientos)
    primeras={h["modificacion"]["numero"]:h["numero"] for h in final["archivos"] if "modificacion" in h}
    altas=[primeras[k[0]] for k in grupos if k is not None]
    for x in activos:
        rev=x["revision"]
        clave=_ambito_revision(rev)
        co=rev.get("control_ordinario") or {}
        if clave not in grupos:
            raise api.ErrorComplemento("Una revisión activa no corresponde a una unidad del catálogo final.")
        if co.get("abonos_revision"):
            raise api.ErrorComplemento("Las revisiones con abonos requieren conciliación individual.")
        if clave is None and altas and x["certificacion"]>=min(altas) and not co.get("reparto_original"):
            raise api.ErrorComplemento("Se exige el reparto documentado de obra original y nueva en revisiones posteriores al alta.")
    salida=[]
    for n,(clave,g) in enumerate(grupos.items(),1):
        a,b=(_importes_cert(g[k],condiciones)[5] for k in ("anterior","final"))
        meses=sorted({x["revision"]["mes"] for x in activos if _ambito_revision(x["revision"])==clave})
        salida.append(dict(numero=n,clave=clave,nombre=g["nombre"],anterior=str(a),final=str(b),
                           adicional=str(b-a),meses=",".join(meses)))
    return salida


def _calculo_revision_final_modificada(final,movimientos,d):
    if not isinstance(d,dict) or not all(d.get(k) is True for k in
            ("meses_confirmados","base_confirmada","criterio_confirmado","iva_confirmado")):
        raise api.ErrorComplemento("Para el contrato modificado, acredite reparto por ámbitos, meses, criterio e IVA.")
    referencia=_texto_mov(d.get("referencia"),"Justificación del reparto y revisión diferenciada",200)
    grupos=_ambitos_final(final,movimientos)
    entradas=d.get("ambitos")
    if not isinstance(entradas,list) or len(entradas)!=len(grupos):
        raise api.ErrorComplemento("Introduzca todos los ámbitos, incluidos los no revisables.")
    resultado=[]
    detalle=[]
    claves_totales=("revision","iva_revision","regularizacion_base","regularizacion_iva")
    totales={k:Decimal(0) for k in claves_totales}
    iva_pct=_condiciones_cert(final["condiciones"])[3]
    for g,e in zip(grupos,entradas):
        if not isinstance(e,dict) or type(e.get("numero")) is not int or e["numero"]!=g["numero"]:
            raise api.ErrorComplemento("Numeración de ámbitos no conciliada.")
        base=_importe_mov(e.get("base_revisable"))
        meses=e.get("meses")
        adicional=_decimal_cert(g["adicional"])
        if abs(base)>abs(adicional) or (base and (base>0)!=(adicional>0)):
            raise api.ErrorComplemento("Base revisable incompatible con el adicional de "+g["nombre"]+".")
        if not g["meses"]:
            if base or meses!="":
                raise api.ErrorComplemento("No hay coeficientes registrados para "+g["nombre"]+".")
            r=dict(situacion="Sin revisión",media="",formula="",coeficientes=[],filas=[],
                   **{k:"0.00" for k in claves_totales})
        else:
            dif=["0"]*8
            dif[5]=str(adicional)
            dif[7]=str(_red_cert(adicional+_red_cert(adicional*iva_pct/100)))
            parcial={**final,"diferencias":dif}
            propios=[x for x in movimientos if x["tipo"]=="revision" and _ambito_revision(x["revision"])==g["clave"]]
            r=_calculo_revision_final_ambito(parcial,propios,{**d,"meses":meses,"base_revisable":str(base)},g["clave"])
            meses=r["meses"]
        resultado.append(dict(numero=g["numero"],meses=meses,base_revisable=str(base)))
        detalle.append({**g,"base_revisable":str(base),"meses":meses,
            **{k:r[k] for k in (*claves_totales,"situacion","media","formula","coeficientes","filas")}})
        for k in claves_totales:
            totales[k]+=_decimal_cert(r[k])
    residuo=_decimal_cert(final["diferencias"][5])-sum((_decimal_cert(g["adicional"]) for g in grupos),Decimal(0))
    return dict(referencia=referencia,meses_confirmados=True,base_confirmada=True,criterio_confirmado=True,iva_confirmado=True,
        ambitos_entrada=resultado,ambitos=detalle,residuo_no_revisado=str(_red_cert(residuo)),
        situacion="Provisional" if any(g["situacion"]=="Provisional" for g in detalle) else "Definitiva",
        **{k:str(_importe_mov(v)) for k,v in totales.items()},
        total_estimado=str(_red_cert(_decimal_cert(final["diferencias"][7])+sum(totales.values(),Decimal(0)))),
        huella_propuesta=hashlib.sha256(_json_cert(final).encode("utf-8")).hexdigest())


def _pedir_revision_final_modificada(ctx,p,final,movs):
    grupos=_ambitos_final(final,movs)
    d=ctx.pedir_datos("Revisión diferenciada del adicional final",[
        api.Dato("referencia","Referencia documental de reparto, fórmulas y criterios","texto",""),
        api.Dato("ambitos","Base revisable y meses de cada ámbito","tabla",[
            dict(numero=g["numero"],nombre=g["nombre"],adicional=g["adicional"],meses=g["meses"],base_revisable=0)
            for g in grupos],columnas=[api.Dato("numero","N.º","entero",1),api.Dato("nombre","Ámbito","texto",""),
                api.Dato("adicional","Adicional estimado (€)","texto",""),api.Dato("meses","Meses separados por comas","texto",""),
                api.Dato("base_revisable","Base revisable (€)","numero",0,minimo=-1e12,maximo=1e12,decimales=2)]),
        api.Dato("meses_confirmados","Todos los meses procedentes están acreditados por ámbito","si_no",False),
        api.Dato("base_confirmada","Reparto, redondeos y bases revisables comprobados con expediente","si_no",False),
        api.Dato("criterio_confirmado","Procede la aplicación diferenciada del criterio a cada ámbito","si_no",False),
        api.Dato("iva_confirmado","IVA de condiciones archivadas aplicable a las diferencias","si_no",False)],
        texto="Cada unidad nueva tiene su propia media. El reparto se estima a partir de PEM acumulados por ámbito; "
              "cualquier residuo de redondeo respecto del adicional global queda fuera de revisión automática. "
              "No sustituye el reparto aprobado ni reconoce deuda.")
    if d is not None:
        _guardar_revision_final(ctx,p,d)


def _informe_revision_final_modificada(r):
    bloques=[api.Titulo("Revisión diferenciada del adicional final",2),api.Parrafo("Referencia: "+r["referencia"]),
        api.Parrafo("Cálculo auxiliar por ámbito, sujeto a acreditación del criterio y reparto. "
                    "No constituye aprobación ni reconocimiento de deuda.",negrita=True)]
    for g in r["ambitos"]:
        bloques.extend([api.Titulo(g["nombre"],2),api.Campos([("Adicional estimado sin IVA (€)",g["adicional"]),
            ("Base revisable (€)",g["base_revisable"]),("Fórmula",g["formula"] or "No aplicada"),
            ("Situación",g["situacion"]),("Media Kt",g["media"] or "No aplicada"),
            ("Revisión sin IVA (€)",g["revision"]),("IVA (€)",g["iva_revision"]),
            ("Regularización previa sin IVA (€)",g["regularizacion_base"]),("IVA regularización (€)",g["regularizacion_iva"])])])
        if g["coeficientes"]:
            bloques.append(api.Tabla([api.Columna("Mes",25),api.Columna("Kt",40),api.Columna("Situación",35)],
                [[x["mes"],x["kt"],x["situacion"]] for x in g["coeficientes"]]))
            bloques.append(api.Tabla([api.Columna("Certificación",16),api.Columna("Mes",18),api.Columna("Movimiento",16),
                api.Columna("Fuente de índices",50)],[[x["certificacion"],x["mes"],x["movimiento"],x["fuente"]] for x in g["filas"]]))
    bloques.append(api.Campos([("Residuo sin IVA no revisado (€)",r["residuo_no_revisado"]),
        ("Revisión total adicional (€)",r["revision"]),("IVA revisión (€)",r["iva_revision"]),
        ("Regularización previa (€)",r["regularizacion_base"]),("IVA regularización (€)",r["regularizacion_iva"]),
        ("Adicional total estimado con diferencias (€)",r["total_estimado"])]))
    return bloques


# Registro documental de la certificación final, independiente del registro
# periódico. No es liquidación del contrato ni orden de pago.
_TRAMITE_FINAL="cert_final_tramite_"


def _snapshot_final(p,d):
    f=_recuperar_propuesta_final(p)
    _,_,movs,abonos,deducciones,_=_contexto_tramites(p)
    modo=d.get("modo_revision")
    if modo not in ("Sin revisión pendiente","Revisión definitiva conciliada"):
        raise api.ErrorComplemento("Declare el tratamiento de la revisión del adicional.")
    referencia=_texto_mov(d.get("ref_revision"),"Justificación documental de revisión",200)
    if d.get("conciliado") is not True:
        raise api.ErrorComplemento("Acredite importes, revisión, deducciones y ausencia de duplicidades.")
    b,i=map(_decimal_cert,f["diferencias"][5:7])
    rb=ri=Decimal(0)
    huella_revision=""
    if modo=="Revisión definitiva conciliada":
        try:
            s=json.loads(p.ajustes[_REV_FINAL])
            r=_calculo_revision_final(f,movs,s["entrada"])
            huella_revision=hashlib.sha256(_json_cert(r).encode("utf-8")).hexdigest()
            if s.get("version")!=1 or s["huella"]!=huella_revision or r["situacion"]!="Definitiva":
                raise ValueError()
        except (ValueError,TypeError,KeyError,AttributeError,api.ErrorComplemento) as e:
            raise api.ErrorComplemento("Se exige un cálculo de revisión final definitivo, vigente y conciliado.") from e
        rb=_decimal_cert(r["revision"])+_decimal_cert(r["regularizacion_base"])
        ri=_decimal_cert(r["iva_revision"])+_decimal_cert(r["regularizacion_iva"])
    elif _revisiones_activas(movs) or _REV_FINAL in p.ajustes:
        raise api.ErrorComplemento("Hay revisiones registradas: concilie su cálculo definitivo antes de aprobar.")
    bruto=b+i+rb+ri
    ded=_positivo_abono(d.get("deducciones",0))
    ref_ded=_texto_mov(d.get("ref_deducciones"),"Justificación de deducciones finales no contabilizadas antes",200) if ded else ""
    if b+rb<0 or i+ri<0 or bruto<0 or ded>bruto:
        raise api.ErrorComplemento("Saldo final negativo o deducciones superiores al bruto: requiere expediente individual.")
    return dict(base_obra=str(_importe_mov(b)),iva_obra=str(_importe_mov(i)),revision_base=str(_importe_mov(rb)),
        revision_iva=str(_importe_mov(ri)),base=str(_importe_mov(b+rb)),iva=str(_importe_mov(i+ri)),
        bruto=str(_importe_mov(bruto)),deducciones=str(ded),liquido=str(_importe_mov(bruto-ded)),
        modo_revision=modo,ref_revision=referencia,ref_deducciones=ref_ded,conciliado=True,
        expedicion=f["expedicion"],limite_aprobacion=f["limite_aprobacion"],
        fecha_fuentes=max([f["expedicion"],*[x["fecha"] for x in movs+abonos+deducciones]]),
        huella_economica=hashlib.sha256(_json_cert(dict(movimientos=movs,abonos=abonos,deducciones=deducciones)).encode("utf-8")).hexdigest(),
        huella_propuesta=hashlib.sha256(_json_cert(f).encode("utf-8")).hexdigest(),huella_revision=huella_revision)


def _validar_snapshot_final(s):
    if not isinstance(s,dict):
        raise api.ErrorComplemento("Falta instantánea de aprobación final.")
    b,i,rb,ri,base,iva,bruto,ded,liq=(_importe_mov(s.get(k)) for k in
        ("base_obra","iva_obra","revision_base","revision_iva","base","iva","bruto","deducciones","liquido"))
    if base!=b+rb or iva!=i+ri or bruto!=base+iva or liq!=bruto-ded or min(base,iva,ded,liq)<0:
        raise api.ErrorComplemento("Instantánea económica final no conciliada.")
    if not all(re.fullmatch(r"[a-f0-9]{64}",str(s.get(k,""))) for k in ("huella_propuesta","huella_economica")) or s.get("conciliado") is not True:
        raise api.ErrorComplemento("Fuentes de aprobación final no válidas.")
    modo=s.get("modo_revision")
    h=s.get("huella_revision")
    if modo=="Sin revisión pendiente":
        if rb or ri or h!="":
            raise api.ErrorComplemento("Revisión incompatible con la aprobación.")
    elif modo!="Revisión definitiva conciliada" or not re.fullmatch(r"[a-f0-9]{64}",str(h)):
        raise api.ErrorComplemento("Huella de revisión final no válida.")
    for k in ("expedicion","limite_aprobacion","fecha_fuentes"):
        _fecha_cert(s.get(k))
    _texto_mov(s.get("ref_revision"),"Justificación de revisión",200)
    if ded:
        _texto_mov(s.get("ref_deducciones"),"Justificación de deducciones",200)
    return s


def _validar_tramite_final(d,previos,contrato):
    if not isinstance(d,dict) or d.get("version")!=1 or type(d.get("numero")) is not int or d["numero"]!=len(previos)+1 or d.get("contrato")!=contrato:
        raise api.ErrorComplemento("Numeración o contrato del trámite final inconsistente.")
    fecha=_fecha_cert(d.get("fecha"))
    ref=_texto_mov(d.get("referencia"),"Referencia documental única",160)
    motivo=_texto_mov(d.get("motivo"),"Motivo",600)
    if d.get("confirmado") is not True or any(x["referencia"].casefold()==ref.casefold() for x in previos):
        raise api.ErrorComplemento("Documento no acreditado o referencia duplicada.")
    clase=d.get("clase")
    activos=_tramites_activos(previos)
    a=next((x for x in activos if x["clase"]=="aprobacion"),None)
    f=next((x for x in activos if x["clase"]=="factura"),None)
    comun=dict(version=1,numero=d["numero"],contrato=contrato,clase=clase,fecha=fecha.isoformat(),
               referencia=ref,motivo=motivo,confirmado=True)
    if clase=="reversion":
        n=d.get("anula")
        x=next((x for x in activos if x["numero"]==n),None)
        if type(n) is not int or not x or fecha<_fecha_cert(x["fecha"]):
            raise api.ErrorComplemento("Trámite final no vigente o fecha de reversión incompatible.")
        if x["clase"]=="aprobacion" and any(y["clase"] in ("factura","pago") for y in activos) or x["clase"]=="factura" and any(y["clase"]=="pago" for y in activos):
            raise api.ErrorComplemento("Revierta antes los trámites dependientes.")
        return dict(**comun,anula=n)
    if clase=="aprobacion":
        if a or d.get("aprobada") is not True:
            raise api.ErrorComplemento("Ya existe aprobación final vigente o no está acreditada.")
        s=_validar_snapshot_final(d.get("snapshot"))
        if fecha<_fecha_cert(s["fecha_fuentes"]):
            raise api.ErrorComplemento("Aprobación anterior a la expedición o a sus fuentes.")
        return dict(**comun,aprobada=True,snapshot=s)
    if not a:
        raise api.ErrorComplemento("Registre primero la aprobación final.")
    s=a["snapshot"]
    if clase=="factura":
        if f or d.get("correcta") is not True or d.get("importe_bruto_confirmado") is not True:
            raise api.ErrorComplemento("Factura final ya registrada o no acreditada.")
        num=_texto_mov(d.get("numero_factura"),"Serie y número de factura",100)
        emision,entrega=(_fecha_cert(d.get(k)) for k in ("emision","entrega"))
        if not entrega<=emision<=fecha:
            raise api.ErrorComplemento("Fechas de entrega, emisión y registro incompatibles.")
        bruto=_positivo_abono(d.get("bruto_factura"))
        if bruto!=_decimal_cert(s["bruto"]) or not bruto:
            raise api.ErrorComplemento("Factura incompatible con el bruto aprobado o sin importe.")
        nominal=_fecha_cert(a["fecha"])+timedelta(days=30)
        limite=entrega+timedelta(days=30)
        tardia=fecha>limite
        venc=""
        if d.get("vencimiento_confirmado"):
            v=_fecha_cert(d["vencimiento_confirmado"])
            minimo=max(nominal,fecha+timedelta(days=30)) if tardia else nominal
            if d.get("calendario_confirmado") is not True or v<minimo:
                raise api.ErrorComplemento("Vencimiento de control no acreditado o anterior al mínimo nominal.")
            venc=v.isoformat()
        return dict(**comun,aprobacion=a["numero"],numero_factura=num,emision=emision.isoformat(),
            entrega=entrega.isoformat(),bruto_factura=str(bruto),correcta=True,importe_bruto_confirmado=True,
            vencimiento_nominal=nominal.isoformat(),limite_presentacion=limite.isoformat(),presentacion_tardia=tardia,
            vencimiento_confirmado=venc,calendario_confirmado=bool(venc))
    if clase!="pago" or not f or d.get("cobro_acreditado") is not True:
        raise api.ErrorComplemento("El cobro requiere aprobación, factura y justificante.")
    if fecha<max(_fecha_cert(a["fecha"]),_fecha_cert(f["fecha"])):
        raise api.ErrorComplemento("Cobro anterior a aprobación o presentación de factura.")
    importe=_positivo_abono(d.get("importe"))
    saldo=_decimal_cert(s["liquido"])-_cobro_neto(activos)
    if not 0<importe<=saldo:
        raise api.ErrorComplemento("Cobro no positivo o superior al saldo pendiente de la certificación final.")
    return dict(**comun,factura=f["numero"],importe=str(importe),cobro_acreditado=True)


def _tramites_finales(p):
    contrato=_contrato_cert(p.ajustes) if any(k.startswith(_TRAMITE_FINAL) for k in p.ajustes) else None
    datos=[]
    for k,v in p.ajustes.items():
        if k.startswith(_TRAMITE_FINAL):
            try:
                d=json.loads(v)
                if type(d.get("numero")) is not int or k!=_TRAMITE_FINAL+str(d["numero"]):
                    raise ValueError()
                datos.append(d)
            except (ValueError,TypeError,AttributeError) as e:
                raise api.ErrorComplemento("Registro de trámites finales ilegible.") from e
    filas=[]
    for d in sorted(datos,key=lambda x:x["numero"]):
        x=_validar_tramite_final(d,filas,contrato)
        if x!=d:
            raise api.ErrorComplemento("Registro de trámites finales inconsistente.")
        filas.append(x)
    return filas


def _bloquear_edicion_final(p):
    if any(x["clase"]=="aprobacion" for x in _tramites_activos(_tramites_finales(p))):
        raise api.ErrorComplemento("Hay aprobación final vigente. No se sustituye su propuesta o revisión sin revertir los trámites dependientes.")


def _snapshot_final_vigente(p,s):
    try:
        return _snapshot_final(p,s)==s
    except (ValueError,TypeError,KeyError,AttributeError,api.ErrorComplemento):
        return False


def _guardar_tramite_final(ctx,p,clase,d):
    a=dict(p.ajustes)
    if p.estado!="ejecutado" or p.moneda.nombre not in ("Euro","Euros") or p.decimales!=2:
        raise api.ErrorComplemento("Se exige obra en ejecución, euros y céntimos.")
    filas=_tramites_finales(p)
    activos=_tramites_activos(filas)
    aprob=next((x for x in activos if x["clase"]=="aprobacion"),None)
    contrato=_contrato_cert(a)
    entrada=dict(d,version=1,numero=len(filas)+1,contrato=contrato,clase=clase)
    if clase=="aprobacion":
        entrada["snapshot"]=_snapshot_final(p,d)
    elif clase!="reversion":
        if not aprob or not _snapshot_final_vigente(p,aprob["snapshot"]):
            raise api.ErrorComplemento("Aprobación final ausente o fuentes cambiadas: concilie el expediente antes de continuar.")
    x=_validar_tramite_final(entrada,filas,contrato)
    if clase=="factura":
        previos=_tramites_activos(_contexto_tramites(p)[5])
        if any(y["clase"] in ("factura","regularizacion") and y["numero_factura"].casefold()==x["numero_factura"].casefold() for y in previos):
            raise api.ErrorComplemento("Número de factura ya utilizado en certificaciones a cuenta.")
    if not ctx.preguntar("Registrar "+clase+" de certificación final: "+x["referencia"]+
        ". No se transmite factura, ordena pago ni liquida el contrato. ¿Continuar?"):
        return
    if dict(ctx.presupuesto.ajustes)!=a:
        raise api.ErrorComplemento("Los datos han cambiado; vuelva a abrir la acción.")
    if clase=="aprobacion" and _snapshot_final(ctx.presupuesto,d)!=x["snapshot"]:
        raise api.ErrorComplemento("La propuesta ha cambiado.")
    ctx.guardar_ajustes_obra({**a,_TRAMITE_FINAL+str(x["numero"]):_json_cert(x)},esperados=a)
    ctx.avisar("Trámite final registrado.")


def aprobar_certificacion_final(ctx):
    p=ctx.presupuesto
    _bloquear_edicion_final(p)
    d=ctx.pedir_datos("Registrar aprobación de certificación final",[
        api.Dato("modo_revision","Tratamiento de revisión","opcion","Sin revisión pendiente",
            opciones=("Sin revisión pendiente","Revisión definitiva conciliada")),
        api.Dato("ref_revision","Justificación de revisión o de su improcedencia","texto",""),
        api.Dato("deducciones","Deducciones finales no contabilizadas antes (€)","numero",0,decimales=2),
        api.Dato("ref_deducciones","Justificación de deducciones","texto",""),
        api.Dato("conciliado","Importes aprobados, IVA, revisión y deducciones conciliados","si_no",False),
        api.Dato("aprobada","Acuerdo del órgano competente acreditado","si_no",False),
        *_campos_documento_mov()],texto="La aprobación conserva una instantánea del saldo de valoración. "
            "No se admiten saldos negativos ni revisión provisional en este flujo. No constituye liquidación.")
    if d is not None:
        _guardar_tramite_final(ctx,p,"aprobacion",d)


def facturar_certificacion_final(ctx):
    p=ctx.presupuesto
    d=ctx.pedir_datos("Registrar factura final",[
        api.Dato("numero_factura","Serie y número","texto",""),
        api.Dato("entrega","Entrega efectiva acreditada (AAAA-MM-DD)","texto",""),
        api.Dato("emision","Emisión (AAAA-MM-DD)","texto",""),
        api.Dato("bruto_factura","Factura con IVA antes de deducciones (€)","numero",0,decimales=2),
        api.Dato("correcta","Presentación correcta acreditada","si_no",False),
        api.Dato("importe_bruto_confirmado","Factura y deducciones conciliadas","si_no",False),
        api.Dato("vencimiento_confirmado","Vencimiento de control acreditado (opcional)","texto",""),
        api.Dato("calendario_confirmado","Cómputo y calendario administrativo comprobados","si_no",False),
        *_campos_documento_mov()],texto="Fecha del documento: presentación correcta de factura. "
            "El vencimiento nominal se muestra separado de la presentación tardía y del cómputo acreditado (art. 198.4 LCSP).")
    if d is not None:
        _guardar_tramite_final(ctx,p,"factura",d)


def cobrar_certificacion_final(ctx):
    p=ctx.presupuesto
    d=ctx.pedir_datos("Registrar cobro de certificación final",[
        api.Dato("importe","Importe efectivamente cobrado (€)","numero",0,decimales=2),
        api.Dato("cobro_acreditado","Justificante de cobro acreditado","si_no",False),
        *_campos_documento_mov()],texto="Admite cobros parciales. No se computan aquí pagos de certificaciones a cuenta.")
    if d is not None:
        _guardar_tramite_final(ctx,p,"pago",d)


def revertir_tramite_final(ctx):
    p=ctx.presupuesto
    activos=_tramites_activos(_tramites_finales(p))
    if not activos:
        raise api.ErrorComplemento("No existen trámites finales vigentes.")
    opciones=[str(x["numero"])+" — "+x["clase"]+" / "+x["referencia"] for x in activos]
    d=ctx.pedir_datos("Revertir trámite final",[
        api.Dato("anula","Trámite a revertir","opcion",opciones[-1],opciones=opciones),
        *_campos_documento_mov()],texto="Solo con documento de reversión acreditado. No elimina el historial.")
    if d is not None:
        _guardar_tramite_final(ctx,p,"reversion",{**d,"anula":int(d["anula"].split(" — ")[0])})


def informe_tramites_finales(p):
    titulo="Certificación final: aprobación, factura y cobros"
    filas=_tramites_finales(p)
    activos=_tramites_activos(filas)
    a=next((x for x in activos if x["clase"]=="aprobacion"),None)
    f=next((x for x in activos if x["clase"]=="factura"),None)
    bloques=[_cabecera(p),api.Parrafo("REGISTRO DOCUMENTAL. Certificación final a cuenta de la liquidación (art. 243 LCSP).",negrita=True)]
    if not a:
        bloques.append(api.Parrafo("No hay aprobación final vigente."))
    else:
        s=a["snapshot"]
        cobrado=_cobro_neto(activos)
        bloques.extend([api.Campos([("Aprobación",a["fecha"]+" / "+a["referencia"]),
            ("Límite nominal aprobación",s["limite_aprobacion"]),("Base de obra (€)",s["base_obra"]),
            ("IVA de obra (€)",s["iva_obra"]),("Revisión y diferencias sin IVA (€)",s["revision_base"]),
            ("IVA de revisión (€)",s["revision_iva"]),("Bruto aprobado (€)",s["bruto"]),
            ("Deducciones finales (€)",s["deducciones"]),("Líquido aprobado (€)",s["liquido"]),
            ("Cobrado (€)",str(_red_cert(cobrado))),("Pendiente (€)",str(_red_cert(_decimal_cert(s["liquido"])-cobrado))),
            ("Justificación revisión",s["ref_revision"]),("Justificación deducciones",s["ref_deducciones"] or "Sin deducciones")])])
        if a["fecha"]>s["limite_aprobacion"]:
            bloques.append(api.Parrafo("Aprobación posterior al límite nominal; comprobar calendario y expediente.",negrita=True))
        if not _snapshot_final_vigente(p,s):
            bloques.append(api.Parrafo("Las fuentes actuales difieren de la aprobación histórica; conciliar antes de nuevos trámites.",negrita=True))
        if f:
            bloques.append(api.Campos([("Factura",f["numero_factura"]),("Presentación",f["fecha"]),
                ("Límite nominal presentación",f["limite_presentacion"]),("Presentación tardía","Sí" if f["presentacion_tardia"] else "No"),
                ("Vencimiento nominal",f["vencimiento_nominal"]),("Vencimiento acreditado",f["vencimiento_confirmado"] or "No acreditado")]))
    if filas:
        bloques.extend([api.Titulo("Historial de trámites finales",2),
            api.Tabla([api.Columna("N.º",7),api.Columna("Fecha",15),api.Columna("Trámite",17),
                api.Columna("Referencia",30),api.Columna("Importe cobrado (€)",16,"derecha",2),api.Columna("Estado",15)],
                [[x["numero"],x["fecha"],x["clase"],x["referencia"],
                  float(_decimal_cert(x.get("importe",0))),"Vigente" if x in activos else "Reversión" if x["clase"]=="reversion" else "Revertido"]
                 for x in filas])])
    bloques.append(api.Parrafo("Los plazos son nominales salvo fecha de control acreditada. "
        "No equivale a devolución de garantías, cálculo de intereses, factura electrónica ni liquidación definitiva."))
    return api.Documento(titulo,bloques,horizontal=True)


# Garantía de obra: LCSP arts. 243 y 244 y RGLCAP art. 167.
# No confundir plazo de garantía con garantía definitiva constituida.
_GARANTIA_OBRA="cert_garantia_obra"
_ACT_GARANTIA="cert_garantia_act_"


def _datos_garantia_obra(d,contrato):
    if not isinstance(d,dict) or d.get("recepcion_confirmada") is not True or d.get("pliego_confirmado") is not True:
        raise api.ErrorComplemento("Acredite recepción total conforme y plazo previsto en el PCAP.")
    inicio=_fecha_cert(d.get("recepcion"))
    meses=_entero_control(d.get("meses"),1,120)
    excepcion=""
    if meses<12:
        excepcion=_texto_mov(d.get("excepcion"),"Justificación del caso especial de garantía inferior a un año",240)
    fin=_anadir_meses(inicio,meses)
    return dict(version=1,contrato=contrato,recepcion=inicio.isoformat(),
        ref_recepcion=_texto_mov(d.get("ref_recepcion"),"Acta de recepción",160),
        ref_pliego=_texto_mov(d.get("ref_pliego"),"Cláusula del PCAP",160),
        meses=meses,excepcion=excepcion,recepcion_confirmada=True,pliego_confirmado=True,
        vencimiento=fin.isoformat(),inicio_informe=(fin-timedelta(days=15)).isoformat())


def _garantia_obra(p):
    if _GARANTIA_OBRA not in p.ajustes:
        if any(k.startswith(_ACT_GARANTIA) for k in p.ajustes):
            raise api.ErrorComplemento("Falta configuración de garantía de obra.")
        return None
    try:
        g=json.loads(p.ajustes[_GARANTIA_OBRA])
        if _datos_garantia_obra(g,_contrato_cert(p.ajustes))!=g:
            raise ValueError()
    except (ValueError,TypeError,KeyError,AttributeError,api.ErrorComplemento) as e:
        raise api.ErrorComplemento("Configuración de garantía ilegible o inconsistente.") from e
    return g


def _estado_garantia(filas):
    activos=_tramites_activos(filas)
    incidencias={x["numero"]:x for x in activos if x["clase"]=="incidencia"}
    cerradas={x["incidencia"]:x for x in activos if x["clase"]=="subsanacion"}
    pendientes={k:v for k,v in incidencias.items() if k not in cerradas}
    informes=[x for x in activos if x["clase"]=="informe"]
    ultimo=informes[-1] if informes else None
    return pendientes,cerradas,ultimo


def _garantia_apta_para_liquidar(filas):
    pendientes,_,ultimo=_estado_garantia(filas)
    if not ultimo or ultimo["resultado"]!="Favorable" or pendientes:
        return False
    return not any(x["numero"]>ultimo["numero"] and x["clase"] in ("incidencia","subsanacion")
                   for x in _tramites_activos(filas))


def _validar_actuacion_garantia(d,g,previos):
    if not isinstance(d,dict) or d.get("version")!=1 or type(d.get("numero")) is not int or d["numero"]!=len(previos)+1:
        raise api.ErrorComplemento("Numeración de actuaciones de garantía inconsistente.")
    huella=hashlib.sha256(_json_cert(g).encode("utf-8")).hexdigest()
    if d.get("huella_garantia")!=huella:
        raise api.ErrorComplemento("La actuación no corresponde al plazo de garantía registrado.")
    fecha=_fecha_cert(d.get("fecha"))
    if fecha<_fecha_cert(g["recepcion"]) or (previos and fecha<_fecha_cert(previos[-1]["fecha"])):
        raise api.ErrorComplemento("Fecha anterior a la recepción o a la última actuación.")
    ref=_texto_mov(d.get("referencia"),"Referencia documental única",160)
    motivo=_texto_mov(d.get("motivo"),"Descripción y alcance",600)
    if d.get("confirmado") is not True or any(x["referencia"].casefold()==ref.casefold() for x in previos):
        raise api.ErrorComplemento("Actuación no acreditada o referencia documental repetida.")
    clase=d.get("clase")
    comun=dict(version=1,numero=d["numero"],huella_garantia=huella,clase=clase,
        fecha=fecha.isoformat(),referencia=ref,motivo=motivo,confirmado=True)
    activos=_tramites_activos(previos)
    pendientes,cerradas,ultimo=_estado_garantia(previos)
    if clase=="reversion":
        n=d.get("anula")
        if type(n) is not int or not activos or activos[-1]["numero"]!=n:
            raise api.ErrorComplemento("Solo se revierte la última actuación vigente; conserve el orden de dependencias.")
        return dict(**comun,anula=n)
    if _garantia_apta_para_liquidar(previos) and fecha>_fecha_cert(g["vencimiento"]):
        raise api.ErrorComplemento("Existe informe favorable y plazo vencido; las responsabilidades posteriores requieren expediente independiente.")
    if clase=="incidencia":
        causa=d.get("causa")
        if causa not in ("Deficiencia de ejecución","Uso o conservación","Pendiente de determinar"):
            raise api.ErrorComplemento("Clasifique la incidencia según el expediente.")
        plazo=""
        instrucciones=""
        if causa=="Deficiencia de ejecución":
            instrucciones=_texto_mov(d.get("instrucciones"),"Instrucciones documentadas de la dirección facultativa",240)
            limite=_fecha_cert(d.get("limite_reparacion"))
            if limite<fecha:
                raise api.ErrorComplemento("El plazo concedido no puede preceder a la instrucción.")
            plazo=limite.isoformat()
        return dict(**comun,causa=causa,instrucciones=instrucciones,limite_reparacion=plazo)
    if clase=="subsanacion":
        n=d.get("incidencia")
        if type(n) is not int or n not in pendientes or d.get("verificada") is not True:
            raise api.ErrorComplemento("Seleccione una incidencia pendiente y acredite su resolución por la dirección facultativa.")
        inc=pendientes[n]
        return dict(**comun,incidencia=n,verificada=True,
            fuera_plazo=bool(inc["limite_reparacion"] and comun["fecha"]>inc["limite_reparacion"]))
    if clase=="informe":
        resultado=d.get("resultado")
        if resultado not in ("Favorable","Desfavorable") or d.get("direccion_confirmada") is not True:
            raise api.ErrorComplemento("Acredite el informe de la dirección facultativa.")
        if fecha<_fecha_cert(g["inicio_informe"]):
            raise api.ErrorComplemento("El informe de fin de garantía se registra desde los quince días anteriores al vencimiento.")
        if resultado=="Favorable" and pendientes:
            raise api.ErrorComplemento("No se admite informe favorable con incidencias pendientes de resolución.")
        if resultado=="Desfavorable" and not pendientes:
            raise api.ErrorComplemento("Registre primero las incidencias que motivan el informe desfavorable.")
        return dict(**comun,resultado=resultado,direccion_confirmada=True,
            informe_tardio=not ultimo and fecha>_fecha_cert(g["vencimiento"]),
            incidencias_pendientes=sorted(pendientes))
    raise api.ErrorComplemento("Tipo de actuación de garantía no válido.")


def _actuaciones_garantia(p,g=None):
    if g is None:
        g=_garantia_obra(p)
    datos=[]
    for k,v in p.ajustes.items():
        if k.startswith(_ACT_GARANTIA):
            try:
                d=json.loads(v)
                if type(d.get("numero")) is not int or k!=_ACT_GARANTIA+str(d["numero"]):
                    raise ValueError()
                datos.append(d)
            except (ValueError,TypeError,AttributeError) as e:
                raise api.ErrorComplemento("Actuación de garantía ilegible.") from e
    if datos and not g:
        raise api.ErrorComplemento("Falta configuración de garantía.")
    salida=[]
    for d in sorted(datos,key=lambda x:x["numero"]):
        x=_validar_actuacion_garantia(d,g,salida)
        if x!=d:
            raise api.ErrorComplemento("Historial de garantía inconsistente.")
        salida.append(x)
    return salida


def _comprobar_recepcion_garantia(p,g):
    if _FINAL in p.ajustes:
        f=_recuperar_propuesta_final(p)
        if f["recepcion"]!=g["recepcion"] or f["ref_recepcion"]!=g["ref_recepcion"]:
            raise api.ErrorComplemento("La recepción de garantía no coincide con la propuesta final.")


def _guardar_garantia_obra(ctx,p,d):
    a=dict(p.ajustes)
    if p.estado!="ejecutado":
        raise api.ErrorComplemento("El registro exige obra en ejecución.")
    if _actuaciones_garantia(p):
        raise api.ErrorComplemento("El plazo de garantía con actuaciones históricas no puede sustituirse.")
    g=_datos_garantia_obra(d,_contrato_cert(a))
    _comprobar_recepcion_garantia(p,g)
    if not ctx.preguntar("Registrar plazo de garantía hasta "+g["vencimiento"]+"? No cancela garantías económicas."):
        return
    q=ctx.presupuesto
    if dict(q.ajustes)!=a:
        raise api.ErrorComplemento("Los datos han cambiado; vuelva a abrir la acción.")
    _comprobar_recepcion_garantia(q,g)
    ctx.guardar_ajustes_obra({**a,_GARANTIA_OBRA:_json_cert(g)},esperados=a)
    ctx.avisar("Plazo de garantía registrado.")


def _guardar_actuacion_garantia(ctx,p,d):
    a=dict(p.ajustes)
    if p.estado!="ejecutado":
        raise api.ErrorComplemento("El registro exige obra en ejecución.")
    g=_garantia_obra(p)
    if not g:
        raise api.ErrorComplemento("Registre primero el plazo de garantía.")
    _comprobar_recepcion_garantia(p,g)
    previos=_actuaciones_garantia(p,g)
    x=_validar_actuacion_garantia(dict(d,version=1,numero=len(previos)+1,
        huella_garantia=hashlib.sha256(_json_cert(g).encode("utf-8")).hexdigest()),g,previos)
    if not ctx.preguntar("Registrar actuación de garantía: "+x["referencia"]+"? No modifica la valoración de obra."):
        return
    q=ctx.presupuesto
    if dict(q.ajustes)!=a:
        raise api.ErrorComplemento("Los datos han cambiado; vuelva a abrir la acción.")
    _comprobar_recepcion_garantia(q,g)
    ctx.guardar_ajustes_obra({**a,_ACT_GARANTIA+str(x["numero"]):_json_cert(x)},esperados=a)
    ctx.avisar("Actuación de garantía registrada.")


def configurar_garantia_obra(ctx):
    p=ctx.presupuesto
    f=_recuperar_propuesta_final(p) if _FINAL in p.ajustes else {}
    d=ctx.pedir_datos("Plazo de garantía de obra",[
        api.Dato("recepcion","Recepción total conforme (AAAA-MM-DD)","texto",f.get("recepcion","")),
        api.Dato("ref_recepcion","Acta de recepción","texto",f.get("ref_recepcion","")),
        api.Dato("ref_pliego","Cláusula del PCAP","texto",""),
        api.Dato("meses","Plazo contractual en meses","entero",12,minimo=1,maximo=120),
        api.Dato("excepcion","Justificación del plazo inferior a un año, si procede","texto",""),
        api.Dato("recepcion_confirmada","Recepción total conforme acreditada","si_no",False),
        api.Dato("pliego_confirmado","Plazo contractual acreditado","si_no",False)],
        texto="Art. 243 LCSP. No abarca recepciones parciales, ocupación anticipada o contratos sin plazo de garantía.")
    if d is not None:
        _guardar_garantia_obra(ctx,p,d)


def registrar_actuacion_garantia(ctx):
    p=ctx.presupuesto
    g=_garantia_obra(p)
    if not g:
        raise api.ErrorComplemento("Registre primero el plazo de garantía.")
    filas=_actuaciones_garantia(p,g)
    pendientes,_,_=_estado_garantia(filas)
    activos=_tramites_activos(filas)
    tipos=["incidencia","informe"]
    if pendientes:
        tipos.append("subsanacion")
    if activos:
        tipos.append("reversion")
    d=ctx.pedir_datos("Actuación de garantía",[
        api.Dato("clase","Tipo","opcion","incidencia",opciones=tipos),
        *_campos_documento_mov()],texto="Conservación, incidencias, subsanación verificada, informe facultativo o reversión documental.")
    if d is None:
        return
    clase=d["clase"]
    e={}
    if clase=="incidencia":
        e=ctx.pedir_datos("Incidencia",[
            api.Dato("causa","Causa documentada","opcion","Pendiente de determinar",
                opciones=("Deficiencia de ejecución","Uso o conservación","Pendiente de determinar")),
            api.Dato("instrucciones","Instrucciones de reparación de la dirección facultativa","texto",""),
            api.Dato("limite_reparacion","Plazo concedido (AAAA-MM-DD)","texto","")],
            texto="Para deficiencias de ejecución son obligatorias las instrucciones y el plazo concedido.")
    elif clase=="subsanacion":
        opciones=[str(n) for n in pendientes]
        e=ctx.pedir_datos("Subsanación o resolución",[
            api.Dato("incidencia","Número de incidencia","opcion",opciones[0],opciones=opciones),
            api.Dato("verificada","Resolución verificada por dirección facultativa","si_no",False)])
        if e is not None:
            e["incidencia"]=int(e["incidencia"])
    elif clase=="informe":
        e=ctx.pedir_datos("Informe sobre estado de las obras",[
            api.Dato("resultado","Resultado","opcion","Favorable",opciones=("Favorable","Desfavorable")),
            api.Dato("direccion_confirmada","Informe de dirección facultativa acreditado","si_no",False)],
            texto="Ventana nominal: "+g["inicio_informe"]+" a "+g["vencimiento"]+
                  ". Si el informe es desfavorable por ejecución deficiente, la conservación continúa durante el plazo concedido sin remuneración por ampliación.")
    elif clase=="reversion":
        e=dict(anula=activos[-1]["numero"])
    if e is not None:
        _guardar_actuacion_garantia(ctx,p,{**d,**e})


def informe_garantia_obra(p):
    titulo="Período de garantía y estado de las obras"
    bloques=[_cabecera(p),api.Parrafo("REGISTRO DOCUMENTAL. Arts. 243 y 244 LCSP y 167 RGLCAP.",negrita=True)]
    g=_garantia_obra(p)
    if not g:
        bloques.append(api.Parrafo("No se ha registrado el plazo de garantía de la obra."))
        return api.Documento(titulo,bloques)
    filas=_actuaciones_garantia(p,g)
    pendientes,cerradas,ultimo=_estado_garantia(filas)
    activos=_tramites_activos(filas)
    bloques.append(api.Campos([("Recepción",g["recepcion"]+" / "+g["ref_recepcion"]),
        ("PCAP",g["ref_pliego"]),("Plazo (meses)",str(g["meses"])),("Vencimiento nominal",g["vencimiento"]),
        ("Inicio ventana nominal de informe",g["inicio_informe"]),
        ("Caso especial",g["excepcion"] or "No"),("Incidencias pendientes",str(len(pendientes))),
        ("Último informe",ultimo["resultado"]+" / "+ultimo["fecha"] if ultimo else "No registrado")]))
    try:
        _comprobar_recepcion_garantia(p,g)
    except api.ErrorComplemento:
        bloques.append(api.Parrafo("Recepción de garantía y propuesta final no conciliadas; revise el expediente.",negrita=True))
    if _garantia_apta_para_liquidar(filas):
        bloques.append(api.Campos([("Fecha nominal de disponibilidad para liquidar",
            max(g["vencimiento"],ultimo["fecha"]))]))
    elif ultimo and ultimo["resultado"]=="Favorable":
        bloques.append(api.Parrafo("El informe favorable precede a actuaciones posteriores; se exige nuevo informe antes de liquidar.",negrita=True))
    if ultimo and ultimo["informe_tardio"]:
        bloques.append(api.Parrafo("Informe inicial registrado después del vencimiento nominal.",negrita=True))
    if any(x["causa"]=="Deficiencia de ejecución" for x in pendientes.values()):
        bloques.append(api.Parrafo("Reparaciones por deficiencia de ejecución pendientes. Si el informe es desfavorable por esa causa, continúa la conservación sin remuneración por la ampliación.",negrita=True))
    if filas:
        bloques.append(api.Tabla([api.Columna("N.º",6),api.Columna("Fecha",13),api.Columna("Actuación",15),
            api.Columna("Documento",22),api.Columna("Detalle",32),api.Columna("Estado",12)],
            [[x["numero"],x["fecha"],x["clase"],x["referencia"],
                x["motivo"]+(" / "+x["causa"]+" / "+x["instrucciones"]+" / "+x["limite_reparacion"] if x["clase"]=="incidencia" else
                " / Incidencia "+str(x["incidencia"])+(" / fuera de plazo" if x["fuera_plazo"] else "") if x["clase"]=="subsanacion" else
                " / "+x["resultado"] if x["clase"]=="informe" else " / Anula "+str(x["anula"])),
                "Reversión" if x["clase"]=="reversion" else "Revertido" if x not in activos else
                "Pendiente" if x["numero"] in pendientes else "Resuelta" if x["numero"] in cerradas else "Vigente"]
                for x in filas]))
    bloques.append(api.Parrafo("Fechas nominales sujetas a calendario y expediente. No cancela garantías, no reconoce pagos y no extingue la responsabilidad por vicios ocultos."))
    return api.Documento(titulo,bloques,horizontal=True)


# Liquidación ordinaria al término de la garantía. Art. 169 RGLCAP
# y art. 243 LCSP. No confundir saldo de valoración con saldo de tesorería.
_LIQ_OBRA="cert_liquidacion_propuesta"
_LIQ_APROB="cert_liquidacion_aprobada"


def _fuentes_liquidacion(p):
    g=_garantia_obra(p)
    if not g:
        raise api.ErrorComplemento("Registre primero la garantía de obra.")
    _comprobar_recepcion_garantia(p,g)
    actuaciones=_actuaciones_garantia(p,g)
    if not _garantia_apta_para_liquidar(actuaciones):
        raise api.ErrorComplemento("Se exige informe favorable vigente y ausencia de incidencias pendientes.")
    ultimo=_estado_garantia(actuaciones)[2]
    habilitacion=max(g["vencimiento"],ultimo["fecha"])
    contrato,regs,movs,abonos,ded,tramites=_contexto_tramites(p)
    finales=_tramites_activos(_tramites_finales(p))
    af=next((x for x in finales if x["clase"]=="aprobacion"),None)
    if not af or not _snapshot_final_vigente(p,af["snapshot"]):
        raise api.ErrorComplemento("Se exige aprobación de certificación final vigente y conciliada.")
    activos=_tramites_activos(tramites)
    filas=[]
    fechas=[habilitacion]
    fuentes=[]
    for n in range(1,len(regs)+1):
        propios=[x for x in activos if x["certificacion"]==n]
        a=next((x for x in propios if x["clase"]=="aprobacion"),None)
        if not a:
            raise api.ErrorComplemento("Falta aprobación de certificación a cuenta "+str(n)+".")
        s=_snapshot_vigente(a,propios)
        cobro=_cobro_neto(propios)
        if cobro<0 or cobro>_decimal_cert(s["liquido"]):
            raise api.ErrorComplemento("Hay cobros a cuenta en exceso o negativos: concilie antes de liquidar.")
        filas.append(dict(certificacion=str(n),referencia=a["referencia"],base=s["base"],iva=s["iva"],
            deducciones=str(_importe_mov(_decimal_cert(s["deducciones"])-_decimal_cert(s["devoluciones"]))),
            liquido=s["liquido"],cobrado=str(_importe_mov(cobro)),
            pendiente=str(_importe_mov(_decimal_cert(s["liquido"])-cobro))))
        documentos=[x for x in propios if x["clase"] in ("aprobacion","regularizacion")]
        fuentes.extend(documentos)
        fechas.extend(x["fecha"] for x in documentos)
    s=af["snapshot"]
    cobro=_cobro_neto(finales)
    if cobro<0 or cobro>_decimal_cert(s["liquido"]):
        raise api.ErrorComplemento("Cobros finales no conciliados.")
    filas.append(dict(certificacion="Final",referencia=af["referencia"],base=s["base"],iva=s["iva"],
        deducciones=s["deducciones"],liquido=s["liquido"],cobrado=str(_importe_mov(cobro)),
        pendiente=str(_importe_mov(_decimal_cert(s["liquido"])-cobro))))
    fuentes.append(af)
    fechas.append(af["fecha"])
    totales={k:str(_importe_mov(sum((_decimal_cert(x[k]) for x in filas),Decimal(0)))) for k in
        ("base","iva","deducciones","liquido","cobrado","pendiente")}
    final=_recuperar_propuesta_final(p)
    huella=hashlib.sha256(_json_cert(dict(garantia=g,actuaciones=actuaciones,
        reconocimientos=fuentes,propuesta_final=final)).encode("utf-8")).hexdigest()
    return dict(contrato=contrato,habilitacion=habilitacion,fecha_fuentes=max(fechas),
        informe=ultimo["referencia"],filas=filas,totales=totales,huella=huella)


def _calculo_liquidacion(p,d):
    f=_fuentes_liquidacion(p)
    if not isinstance(d,dict) or not all(d.get(k) is True for k in
            ("valoracion_confirmada","ajustes_confirmados","audiencia_confirmada")):
        raise api.ErrorComplemento("Acredite valoración contractual definitiva, ajustes sin duplicidad y audiencia.")
    fecha,notificacion=(_fecha_cert(d.get(k)) for k in ("fecha_propuesta","notificacion"))
    if not _fecha_cert(f["fecha_fuentes"])<=fecha<=notificacion:
        raise api.ErrorComplemento("Propuesta o notificación anterior a las fuentes o garantía.")
    resultado=d.get("audiencia")
    limite=notificacion+timedelta(days=10)
    if resultado not in ("Conformidad","Reparos resueltos","Sin contestación"):
        raise api.ErrorComplemento("Declare el resultado de la audiencia.")
    if resultado=="Sin contestación":
        if d.get("contestacion"):
            raise api.ErrorComplemento("No indique contestación si no la hubo.")
        contestacion=""
        cierre=limite
    else:
        cont=_fecha_cert(d.get("contestacion"))
        if cont<notificacion:
            raise api.ErrorComplemento("Contestación anterior a la notificación.")
        contestacion=cont.isoformat()
        cierre=cont
    ajustes=[]
    entrada=d.get("ajustes",[])
    if not isinstance(entrada,list) or len(entrada)>200:
        raise api.ErrorComplemento("Relación de ajustes no válida.")
    refs=set()
    for x in entrada:
        if not isinstance(x,dict):
            raise api.ErrorComplemento("Fila de ajuste no válida.")
        concepto=_texto_mov(x.get("concepto"),"Concepto del ajuste",160)
        ref=_texto_mov(x.get("referencia"),"Documento justificativo único",160)
        if ref.casefold() in refs:
            raise api.ErrorComplemento("Referencia de ajuste repetida.")
        refs.add(ref.casefold())
        base,iva,ded=(_importe_mov(x.get(k,0)) for k in ("base","iva","deduccion"))
        if not (base or iva or ded):
            raise api.ErrorComplemento("Ajuste sin importe.")
        ajustes.append(dict(concepto=concepto,referencia=ref,base=str(base),iva=str(iva),deduccion=str(ded),
            liquido=str(_importe_mov(base+iva-ded))))
    t=f["totales"]
    ab,ai,ad=(sum((_decimal_cert(x[k]) for x in ajustes),Decimal(0)) for k in ("base","iva","deduccion"))
    adicional=_importe_mov(ab+ai-ad)
    definitiva={k:str(_importe_mov(_decimal_cert(t[k])+delta)) for k,delta in
        (("base",ab),("iva",ai),("deducciones",ad),("liquido",adicional))}
    if min(_decimal_cert(definitiva[k]) for k in ("base","iva","liquido"))<0:
        raise api.ErrorComplemento("Valoración contractual definitiva negativa: requiere expediente individual.")
    return dict(version=1,fecha_propuesta=fecha.isoformat(),notificacion=notificacion.isoformat(),
        audiencia=resultado,contestacion=contestacion,fecha_cierre_audiencia=cierre.isoformat(),
        ref_propuesta=_texto_mov(d.get("ref_propuesta"),"Propuesta de dirección facultativa",160),
        ref_audiencia=_texto_mov(d.get("ref_audiencia"),"Notificación y resultado de audiencia",200),
        valoracion_confirmada=True,ajustes_confirmados=True,audiencia_confirmada=True,ajustes=ajustes,
        limite_propuesta=_anadir_meses(_fecha_cert(f["habilitacion"]),1).isoformat(),
        limite_audiencia=limite.isoformat(),limite_reglamentario=_anadir_meses(cierre,2).isoformat(),
        limite_pago_lcsp=(_fecha_cert(f["habilitacion"])+timedelta(days=60)).isoformat(),
        fuente_huella=f["huella"],contrato=f["contrato"],informe=f["informe"],habilitacion=f["habilitacion"],
        reconocido={k:t[k] for k in ("base","iva","deducciones","liquido")},
        adicional_base=str(_importe_mov(ab)),adicional_iva=str(_importe_mov(ai)),
        adicional_deduccion=str(_importe_mov(ad)),adicional_liquido=str(adicional),definitiva=definitiva)


def _recuperar_liquidacion(p):
    try:
        s=json.loads(p.ajustes[_LIQ_OBRA])
        r=_calculo_liquidacion(p,s["entrada"])
        if s.get("version")!=1 or hashlib.sha256(_json_cert(r).encode("utf-8")).hexdigest()!=s["huella"]:
            raise ValueError()
    except (ValueError,TypeError,KeyError,AttributeError,api.ErrorComplemento) as e:
        raise api.ErrorComplemento("Propuesta de liquidación ausente, desactualizada o inconsistente.") from e
    return r


def _guardar_liquidacion(ctx,p,d):
    a=dict(p.ajustes)
    if p.estado!="ejecutado" or p.moneda.nombre not in ("Euro","Euros") or p.decimales!=2:
        raise api.ErrorComplemento("Se exige obra en ejecución, euros y céntimos.")
    if _LIQ_APROB in a:
        raise api.ErrorComplemento("La liquidación aprobada no se sustituye por este flujo.")
    r=_calculo_liquidacion(p,d)
    if not ctx.preguntar("Guardar propuesta de liquidación con adicional líquido de "+r["adicional_liquido"]+" €? No reconoce deuda."):
        return
    q=ctx.presupuesto
    if dict(q.ajustes)!=a or _calculo_liquidacion(q,d)!=r:
        raise api.ErrorComplemento("Las fuentes han cambiado.")
    entrada={k:r[k] for k in ("fecha_propuesta","notificacion","audiencia","contestacion","ref_propuesta",
        "ref_audiencia","valoracion_confirmada","ajustes_confirmados","audiencia_confirmada","ajustes")}
    ctx.guardar_ajustes_obra({**a,_LIQ_OBRA:_json_cert(dict(version=1,entrada=entrada,
        huella=hashlib.sha256(_json_cert(r).encode("utf-8")).hexdigest()))},esperados=a)
    ctx.avisar("Propuesta de liquidación guardada.")


def _guardar_aprobacion_liquidacion(ctx,p,d):
    a=dict(p.ajustes)
    if _LIQ_APROB in a:
        raise api.ErrorComplemento("Ya existe liquidación aprobada; rectificaciones requieren expediente individual.")
    r=_recuperar_liquidacion(p)
    fecha=_fecha_cert(d.get("fecha"))
    if d.get("confirmado") is not True or d.get("aprobada") is not True or fecha<_fecha_cert(r["fecha_cierre_audiencia"]):
        raise api.ErrorComplemento("Se exige acuerdo acreditado posterior al cierre de audiencia.")
    x=dict(version=1,fecha=fecha.isoformat(),referencia=_texto_mov(d.get("referencia"),"Acuerdo de liquidación",160),
        motivo=_texto_mov(d.get("motivo"),"Alcance del acuerdo",600),confirmado=True,aprobada=True,snapshot=r,
        huella=hashlib.sha256(_json_cert(r).encode("utf-8")).hexdigest())
    if not ctx.preguntar("Registrar aprobación de liquidación por adicional de "+r["adicional_liquido"]+
        " €? No realiza el pago ni cancela garantías."):
        return
    q=ctx.presupuesto
    if dict(q.ajustes)!=a or _recuperar_liquidacion(q)!=r:
        raise api.ErrorComplemento("Las fuentes han cambiado.")
    ctx.guardar_ajustes_obra({**a,_LIQ_APROB:_json_cert(x)},esperados=a)
    ctx.avisar("Aprobación de liquidación registrada.")


def preparar_liquidacion_obra(ctx):
    p=ctx.presupuesto
    f=_fuentes_liquidacion(p)
    d=ctx.pedir_datos("Propuesta de liquidación ordinaria",[
        api.Dato("fecha_propuesta","Fecha propuesta de dirección facultativa","texto",f["habilitacion"]),
        api.Dato("ref_propuesta","Referencia propuesta y valoración definitiva","texto",""),
        api.Dato("notificacion","Notificación al contratista (AAAA-MM-DD)","texto",""),
        api.Dato("audiencia","Resultado","opcion","Conformidad",opciones=("Conformidad","Reparos resueltos","Sin contestación")),
        api.Dato("contestacion","Fecha contestación, si existe","texto",""),
        api.Dato("ref_audiencia","Referencia de audiencia y resolución de reparos","texto",""),
        api.Dato("valoracion_confirmada","Valoración definitiva según contrato y medición general acreditada","si_no",False),
        api.Dato("ajustes_confirmados","Importes adicionales justificados, sin duplicar certificaciones ni revisiones","si_no",False),
        api.Dato("audiencia_confirmada","Audiencia y cierre documentados; calendario comprobado","si_no",False),
        api.Dato("ajustes","Solo diferencias documentadas no reconocidas anteriormente","tabla",[],columnas=[
            api.Dato("concepto","Concepto","texto",""),api.Dato("referencia","Documento","texto",""),
            api.Dato("base","Diferencia base (€)","numero",0,minimo=-1e12,maximo=1e12,decimales=2),
            api.Dato("iva","Diferencia IVA (€)","numero",0,minimo=-1e12,maximo=1e12,decimales=2),
            api.Dato("deduccion","Deducción adicional (+) / devolución (-) (€)","numero",0,minimo=-1e12,maximo=1e12,decimales=2)])],
        texto="Art. 169 RGLCAP y art. 243 LCSP. Valor reconocido sin IVA: "+f["totales"]["base"]+
            " €. No se vuelva a introducir el saldo pendiente de cobro. No se calcula automáticamente una revisión nueva de liquidación.")
    if d is not None:
        _guardar_liquidacion(ctx,p,d)


def aprobar_liquidacion_obra(ctx):
    p=ctx.presupuesto
    r=_recuperar_liquidacion(p)
    d=ctx.pedir_datos("Aprobación de liquidación",[
        api.Dato("aprobada","Acuerdo del órgano competente acreditado","si_no",False),
        *_campos_documento_mov()],texto="Adicional líquido: "+r["adicional_liquido"]+" €. No equivale al pago o devolución de garantía.")
    if d is not None:
        _guardar_aprobacion_liquidacion(ctx,p,d)


def informe_liquidacion_obra(p):
    titulo="Liquidación del contrato de obras"
    bloques=[_cabecera(p),api.Parrafo("REGISTRO DOCUMENTAL. Liquidación ordinaria, art. 169 RGLCAP y art. 243 LCSP.",negrita=True)]
    if _LIQ_OBRA not in p.ajustes and _LIQ_APROB not in p.ajustes:
        bloques.append(api.Parrafo("No se ha registrado propuesta de liquidación."))
        return api.Documento(titulo,bloques)
    vigente=True
    aprob=None
    if _LIQ_APROB in p.ajustes:
        try:
            aprob=json.loads(p.ajustes[_LIQ_APROB])
            r=aprob["snapshot"]
            if aprob.get("version")!=1 or aprob.get("aprobada") is not True or aprob.get("confirmado") is not True or hashlib.sha256(_json_cert(r).encode("utf-8")).hexdigest()!=aprob["huella"]:
                raise ValueError()
        except (ValueError,TypeError,KeyError,AttributeError) as e:
            raise api.ErrorComplemento("Aprobación de liquidación ilegible.") from e
        try:
            vigente=_recuperar_liquidacion(p)==r
        except api.ErrorComplemento:
            vigente=False
        bloques.append(api.Campos([("Aprobación",aprob["fecha"]+" / "+aprob["referencia"])]))
    else:
        r=_recuperar_liquidacion(p)
        bloques.append(api.Parrafo("Propuesta pendiente de aprobación.",negrita=True))
    bloques.append(api.Campos([("Informe favorable",r["informe"]),("Fecha habilitante",r["habilitacion"]),
        ("Propuesta",r["fecha_propuesta"]+" / "+r["ref_propuesta"]),("Notificación",r["notificacion"]),
        ("Audiencia",r["audiencia"]+" / "+r["ref_audiencia"]),("Cierre audiencia",r["fecha_cierre_audiencia"]),
        ("Límite nominal propuesta",r["limite_propuesta"]),("Límite nominal audiencia",r["limite_audiencia"]),
        ("Referencia reglamentaria aprobación y pago",r["limite_reglamentario"]),
        ("Referencia nominal 60 días LCSP",r["limite_pago_lcsp"])]))
    if r["fecha_propuesta"]>r["limite_propuesta"] or (aprob and aprob["fecha"]>min(r["limite_reglamentario"],r["limite_pago_lcsp"])):
        bloques.append(api.Parrafo("Plazo nominal superado; compruebe el cómputo y régimen aplicables.",negrita=True))
    bloques.append(api.Tabla([api.Columna("Concepto",40),api.Columna("Reconocido (€)",20,"derecha",2),
        api.Columna("Adicional (€)",20,"derecha",2),api.Columna("Definitivo (€)",20,"derecha",2)],
        [[t,float(_decimal_cert(r["reconocido"][k])),float(_decimal_cert(r[a])),float(_decimal_cert(r["definitiva"][k]))]
        for t,k,a in (("Base","base","adicional_base"),("IVA","iva","adicional_iva"),
            ("Deducciones netas","deducciones","adicional_deduccion"),("Líquido","liquido","adicional_liquido"))]))
    if r["ajustes"]:
        bloques.append(api.Tabla([api.Columna("Concepto",26),api.Columna("Documento",22),
            api.Columna("Base (€)",13,"derecha",2),api.Columna("IVA (€)",13,"derecha",2),
            api.Columna("Deducción (€)",13,"derecha",2),api.Columna("Líquido (€)",13,"derecha",2)],
            [[x["concepto"],x["referencia"],*[float(_decimal_cert(x[k])) for k in ("base","iva","deduccion","liquido")]]
                for x in r["ajustes"]]))
    if vigente:
        f=_fuentes_liquidacion(p)
        bloques.extend([api.Titulo("Conciliación de cobros previos",2),
            api.Tabla([api.Columna("Certificación",16),api.Columna("Aprobación",24),
                api.Columna("Líquido (€)",20,"derecha",2),api.Columna("Cobrado (€)",20,"derecha",2),
                api.Columna("Pendiente (€)",20,"derecha",2)],
                [[x["certificacion"],x["referencia"],*[float(_decimal_cert(x[k])) for k in ("liquido","cobrado","pendiente")]]
                    for x in f["filas"]]),
            api.Campos([("Cobros previos totales (€)",f["totales"]["cobrado"]),
                ("Pendiente previamente reconocido (€)",f["totales"]["pendiente"]),
                ("Adicional de liquidación (€)",r["adicional_liquido"]),
                ("Saldo global estimado (€)",str(_importe_mov(_decimal_cert(f["totales"]["pendiente"])+_decimal_cert(r["adicional_liquido"]))))])])
    else:
        bloques.append(api.Parrafo("Las fuentes actuales difieren de la aprobación histórica. Conciliación de cobros suspendida.",negrita=True))
    bloques.append(api.Parrafo("El adicional no repite cantidades ya reconocidas. El saldo global es informativo; "
        "no compensa automáticamente deudas, no emite facturas, no registra pagos de liquidación y no devuelve garantías. "
        "Los plazos son referencias nominales; prevalece el régimen legal aplicable."))
    return api.Documento(titulo,bloques,horizontal=True)


# Cierre ordinario documentado. Las garantías económicas no se confunden
# con el líquido de certificaciones ni con el plazo de garantía de obra.
_COBRO_LIQ="cert_liquidacion_cobro_"
_CANCEL_GAR="cert_garantia_cancelacion"
_CIERRE_OBRA="cert_cierre_obra"


def _aprobacion_liquidacion_vigente(p):
    try:
        a=json.loads(p.ajustes[_LIQ_APROB])
        r=a["snapshot"]
        if (a.get("version")!=1 or a.get("aprobada") is not True or a.get("confirmado") is not True
                or hashlib.sha256(_json_cert(r).encode("utf-8")).hexdigest()!=a["huella"]
                or _recuperar_liquidacion(p)!=r):
            raise ValueError()
        if _fecha_cert(a["fecha"])<_fecha_cert(r["fecha_cierre_audiencia"]):
            raise ValueError()
        _texto_mov(a["referencia"],"Acuerdo de liquidación",160)
    except (ValueError,TypeError,KeyError,AttributeError,api.ErrorComplemento) as e:
        raise api.ErrorComplemento("Se exige liquidación aprobada, vigente y conciliada.") from e
    return a


def _validar_cobro_liquidacion(d,a,previos):
    if not isinstance(d,dict) or d.get("version")!=1 or type(d.get("numero")) is not int or d["numero"]!=len(previos)+1:
        raise api.ErrorComplemento("Numeración de cobros de liquidación inconsistente.")
    if d.get("huella_liquidacion")!=a["huella"] or d.get("confirmado") is not True:
        raise api.ErrorComplemento("Cobro no acreditado o ajeno a la liquidación.")
    fecha=_fecha_cert(d.get("fecha"))
    if fecha<_fecha_cert(a["fecha"]) or (previos and fecha<_fecha_cert(previos[-1]["fecha"])):
        raise api.ErrorComplemento("Fecha anterior a aprobación o al último trámite.")
    ref=_texto_mov(d.get("referencia"),"Justificante único",160)
    if any(x["referencia"].casefold()==ref.casefold() for x in previos):
        raise api.ErrorComplemento("Justificante ya registrado.")
    comun=dict(version=1,numero=d["numero"],huella_liquidacion=a["huella"],fecha=fecha.isoformat(),
        referencia=ref,motivo=_texto_mov(d.get("motivo"),"Motivo",600),confirmado=True)
    clase=d.get("clase")
    activos=_tramites_activos(previos)
    if clase=="reversion":
        n=d.get("anula")
        if type(n) is not int or not activos or activos[-1]["numero"]!=n:
            raise api.ErrorComplemento("Solo se revierte el último movimiento de liquidación vigente.")
        return dict(**comun,clase=clase,anula=n)
    importe=_positivo_abono(d.get("importe"))
    saldo=_decimal_cert(a["snapshot"]["adicional_liquido"])-_saldo_cobros_liquidacion(previos)
    if d.get("cobro_acreditado") is not True or not importe:
        raise api.ErrorComplemento("Acredite el movimiento efectivo y su importe positivo.")
    if (clase=="pago" and importe<=saldo) or (clase=="reintegro" and importe<=-saldo):
        return dict(**comun,clase=clase,importe=str(importe),cobro_acreditado=True,
            documento_economico=_texto_mov(d.get("documento_economico"),"Factura, documento contable o carta de pago",160))
    raise api.ErrorComplemento("Sentido o importe incompatible con el saldo pendiente de liquidación.")


def _saldo_cobros_liquidacion(filas):
    return sum((_decimal_cert(x["importe"])*(1 if x["clase"]=="pago" else -1)
        for x in _tramites_activos(filas)),Decimal(0))


def _cobros_liquidacion(p,a):
    datos=[]
    for k,v in p.ajustes.items():
        if k.startswith(_COBRO_LIQ):
            try:
                d=json.loads(v)
                if type(d.get("numero")) is not int or k!=_COBRO_LIQ+str(d["numero"]):
                    raise ValueError()
                datos.append(d)
            except (ValueError,TypeError,AttributeError) as e:
                raise api.ErrorComplemento("Registro de cobros de liquidación ilegible.") from e
    filas=[]
    for d in sorted(datos,key=lambda x:x["numero"]):
        x=_validar_cobro_liquidacion(d,a,filas)
        if x!=d:
            raise api.ErrorComplemento("Registro de cobros de liquidación inconsistente.")
        filas.append(x)
    return filas


def _validar_cancelacion_garantia(d,a,g):
    if not isinstance(d,dict) or not all(d.get(k) is True for k in
            ("confirmado","responsabilidades_depuradas","importe_confirmado","sin_duplicidad")):
        raise api.ErrorComplemento("Acredite acuerdo, responsabilidades depuradas, garantía y ausencia de duplicidades.")
    fecha=_fecha_cert(d.get("fecha"))
    if fecha<max(_fecha_cert(a["fecha"]),_fecha_cert(g["vencimiento"])):
        raise api.ErrorComplemento("La cancelación ordinaria exige liquidación aprobada y garantía vencida.")
    tipo=d.get("tipo")
    if tipo not in ("Efectivo","Aval","Seguro de caución","Retención en precio","Sin garantía constituida"):
        raise api.ErrorComplemento("Tipo de garantía no admitido.")
    importe=_positivo_abono(d.get("importe"))
    if (tipo=="Sin garantía constituida")!= (importe==0):
        raise api.ErrorComplemento("Importe incompatible con la garantía declarada.")
    ref=_texto_mov(d.get("referencia"),"Acuerdo o justificación de ausencia de garantía",160)
    efectividad=_fecha_cert(d.get("efectividad"))
    if efectividad<fecha:
        raise api.ErrorComplemento("La devolución efectiva no puede preceder al acuerdo.")
    # La retención en precio debe estar ya conciliada como devolución
    # económica en la liquidación o en los registros de certificación.
    if tipo=="Retención en precio" and d.get("retencion_conciliada") is not True:
        raise api.ErrorComplemento("Concilie previamente la devolución económica de la retención en precio.")
    return dict(version=1,huella_liquidacion=a["huella"],tipo=tipo,importe=str(importe),
        fecha=fecha.isoformat(),efectividad=efectividad.isoformat(),referencia=ref,
        justificante=_texto_mov(d.get("justificante"),"Justificante de efectividad o ausencia",160),
        confirmado=True,responsabilidades_depuradas=True,importe_confirmado=True,sin_duplicidad=True,
        retencion_conciliada=tipo=="Retención en precio")


def _cancelacion_garantia(p,a):
    if _CANCEL_GAR not in p.ajustes:
        return None
    try:
        d=json.loads(p.ajustes[_CANCEL_GAR])
        if _validar_cancelacion_garantia(d,a,_garantia_obra(p))!=d:
            raise ValueError()
    except (ValueError,TypeError,KeyError,AttributeError,api.ErrorComplemento) as e:
        raise api.ErrorComplemento("Cancelación de garantía inconsistente.") from e
    return d


def _fuentes_cierre(p):
    a=_aprobacion_liquidacion_vigente(p)
    f=_fuentes_liquidacion(p)
    cobros=_cobros_liquidacion(p,a)
    cancel=_cancelacion_garantia(p,a)
    adicional=_decimal_cert(a["snapshot"]["adicional_liquido"])
    cobrado=_saldo_cobros_liquidacion(cobros)
    saldo=adicional-cobrado
    anterior=_decimal_cert(f["totales"]["pendiente"])
    return dict(liquidacion=a,fuentes=f,cobros=cobros,cancelacion=cancel,
        adicional=str(_importe_mov(adicional)),cobrado_liquidacion=str(_importe_mov(cobrado)),
        pendiente_liquidacion=str(_importe_mov(saldo)),pendiente_previo=str(_importe_mov(anterior)),
        saldo_global=str(_importe_mov(anterior+saldo)),
        apto=bool(cancel and saldo==0 and anterior==0))


def _guardar_cobro_liquidacion(ctx,p,d):
    ajustes=dict(p.ajustes)
    if _CIERRE_OBRA in ajustes:
        raise api.ErrorComplemento("Expediente cerrado; requiere rectificación documental individual.")
    a=_aprobacion_liquidacion_vigente(p)
    filas=_cobros_liquidacion(p,a)
    x=_validar_cobro_liquidacion(dict(d,version=1,numero=len(filas)+1,huella_liquidacion=a["huella"]),a,filas)
    if not ctx.preguntar("Registrar "+x["clase"]+" de liquidación? No ejecuta movimientos bancarios."):
        return
    if dict(ctx.presupuesto.ajustes)!=ajustes or _aprobacion_liquidacion_vigente(ctx.presupuesto)!=a:
        raise api.ErrorComplemento("Las fuentes han cambiado.")
    ctx.guardar_ajustes_obra({**ajustes,_COBRO_LIQ+str(x["numero"]):_json_cert(x)},esperados=ajustes)
    ctx.avisar("Movimiento de liquidación registrado.")


def _guardar_cancelacion_garantia(ctx,p,d):
    ajustes=dict(p.ajustes)
    if _CIERRE_OBRA in ajustes or _CANCEL_GAR in ajustes:
        raise api.ErrorComplemento("Cancelación ya registrada o expediente cerrado; requiere rectificación individual.")
    a=_aprobacion_liquidacion_vigente(p)
    x=_validar_cancelacion_garantia(d,a,_garantia_obra(p))
    if not ctx.preguntar("Registrar devolución o cancelación ya acreditada de garantía? No genera un pago."):
        return
    if dict(ctx.presupuesto.ajustes)!=ajustes or _aprobacion_liquidacion_vigente(ctx.presupuesto)!=a:
        raise api.ErrorComplemento("Las fuentes han cambiado.")
    ctx.guardar_ajustes_obra({**ajustes,_CANCEL_GAR:_json_cert(x)},esperados=ajustes)
    ctx.avisar("Cancelación de garantía registrada.")


def _guardar_cierre_obra(ctx,p,d):
    ajustes=dict(p.ajustes)
    if _CIERRE_OBRA in ajustes:
        raise api.ErrorComplemento("Ya existe cierre contractual registrado.")
    f=_fuentes_cierre(p)
    if not f["apto"] or not all(d.get(k) is True for k in ("confirmado","expediente_completo","responsabilidades_depuradas")):
        raise api.ErrorComplemento("Se exigen saldos individuales a cero, garantía resuelta y expediente completo acreditado.")
    fecha=_fecha_cert(d.get("fecha"))
    _,_,_,_,_,previos=_contexto_tramites(p)
    fechas=[f["liquidacion"]["fecha"],f["cancelacion"]["efectividad"]]+[
        x["fecha"] for x in previos+_tramites_finales(p)+f["cobros"]]
    if fecha<_fecha_cert(max(fechas)):
        raise api.ErrorComplemento("El cierre no puede preceder a los documentos conciliados.")
    x=dict(version=1,fecha=fecha.isoformat(),referencia=_texto_mov(d.get("referencia"),"Documento de cierre",160),
        motivo=_texto_mov(d.get("motivo"),"Alcance del cierre",600),confirmado=True,expediente_completo=True,
        responsabilidades_depuradas=True,snapshot=f,
        huella=hashlib.sha256(_json_cert(f).encode("utf-8")).hexdigest())
    if not ctx.preguntar("Registrar cierre documental? No extingue la responsabilidad por vicios ocultos."):
        return
    if dict(ctx.presupuesto.ajustes)!=ajustes or _fuentes_cierre(ctx.presupuesto)!=f:
        raise api.ErrorComplemento("Las fuentes han cambiado.")
    ctx.guardar_ajustes_obra({**ajustes,_CIERRE_OBRA:_json_cert(x)},esperados=ajustes)
    ctx.avisar("Cierre contractual registrado.")


def registrar_cobro_liquidacion(ctx):
    p=ctx.presupuesto
    a=_aprobacion_liquidacion_vigente(p)
    filas=_cobros_liquidacion(p,a)
    activos=_tramites_activos(filas)
    tipos=["pago","reintegro"]
    if activos:
        tipos.append("reversion")
    d=ctx.pedir_datos("Cobros o reintegros de liquidación",[
        api.Dato("clase","Movimiento","opcion","pago",opciones=tipos),
        api.Dato("importe","Importe positivo (€)","numero",0,decimales=2),
        api.Dato("documento_economico","Factura, documento contable o carta de pago","texto",""),
        api.Dato("cobro_acreditado","Movimiento efectivo acreditado","si_no",False),
        *_campos_documento_mov()],texto="Solo el adicional de liquidación. Los saldos de certificaciones se tramitan en sus registros.")
    if d is not None:
        if d["clase"]=="reversion" and activos:
            d["anula"]=activos[-1]["numero"]
        _guardar_cobro_liquidacion(ctx,p,d)


def registrar_cancelacion_garantia(ctx):
    p=ctx.presupuesto
    _aprobacion_liquidacion_vigente(p)
    d=ctx.pedir_datos("Devolución o cancelación de garantía definitiva",[
        api.Dato("tipo","Forma","opcion","Aval",opciones=("Efectivo","Aval","Seguro de caución","Retención en precio","Sin garantía constituida")),
        api.Dato("importe","Importe total de garantía vigente (€)","numero",0,decimales=2),
        api.Dato("fecha","Fecha de acuerdo (AAAA-MM-DD)","texto",""),
        api.Dato("efectividad","Fecha efectiva de devolución/cancelación (AAAA-MM-DD)","texto",""),
        api.Dato("referencia","Acuerdo o justificación de ausencia","texto",""),
        api.Dato("justificante","Justificante de devolución o cancelación efectiva","texto",""),
        api.Dato("responsabilidades_depuradas","Responsabilidades del art. 110 depuradas","si_no",False),
        api.Dato("importe_confirmado","Importe total vigente y situación de todas las garantías comprobados","si_no",False),
        api.Dato("sin_duplicidad","No se duplica un reintegro económico en certificaciones o liquidación","si_no",False),
        api.Dato("retencion_conciliada","Si retención en precio, devolución ya conciliada económicamente","si_no",False),
        api.Dato("confirmado","Documentos y efectividad acreditados","si_no",False)],
        texto="Art. 111 LCSP: supuesto ordinario tras liquidación y garantía. No calcula intereses ni excepciones legales.")
    if d is not None:
        _guardar_cancelacion_garantia(ctx,p,d)


def cerrar_contrato_obra(ctx):
    p=ctx.presupuesto
    f=_fuentes_cierre(p)
    if not f["apto"]:
        raise api.ErrorComplemento("Persisten saldos pendientes o falta devolución/cancelación documentada de garantía.")
    d=ctx.pedir_datos("Cierre contractual",[
        api.Dato("expediente_completo","Expediente, facturas, pagos y reintegros completos","si_no",False),
        api.Dato("responsabilidades_depuradas","Responsabilidades y reclamaciones pendientes comprobadas","si_no",False),
        *_campos_documento_mov()],texto="No modifica el estado del proyecto ni elimina responsabilidades por vicios ocultos.")
    if d is not None:
        _guardar_cierre_obra(ctx,p,d)


def informe_cierre_contrato(p):
    titulo="Conciliación y cierre contractual"
    bloques=[_cabecera(p),api.Parrafo("REGISTRO DOCUMENTAL. Arts. 110, 111, 243 y 244 LCSP.",negrita=True)]
    cierre=None
    if _CIERRE_OBRA in p.ajustes:
        try:
            cierre=json.loads(p.ajustes[_CIERRE_OBRA])
            if cierre.get("version")!=1 or hashlib.sha256(_json_cert(cierre["snapshot"]).encode("utf-8")).hexdigest()!=cierre["huella"]:
                raise ValueError()
        except (ValueError,TypeError,KeyError,AttributeError) as e:
            raise api.ErrorComplemento("Cierre documental ilegible.") from e
    try:
        f=_fuentes_cierre(p)
    except api.ErrorComplemento as e:
        if not cierre:
            bloques.append(api.Parrafo("Cierre no disponible: "+str(e)))
            return api.Documento(titulo,bloques)
        f=cierre["snapshot"]
        bloques.append(api.Parrafo("Fuentes actuales inconsistentes; se muestra la instantánea histórica.",negrita=True))
    if cierre:
        bloques.append(api.Campos([("Cierre registrado",cierre["fecha"]+" / "+cierre["referencia"])]))
        if f!=cierre["snapshot"]:
            bloques.append(api.Parrafo("Fuentes actuales diferentes del cierre histórico: requiere conciliación individual.",negrita=True))
    bloques.append(api.Campos([("Liquidación aprobada",f["liquidacion"]["fecha"]+" / "+f["liquidacion"]["referencia"]),
        ("Pendiente certificaciones (€)",f["pendiente_previo"]),("Adicional de liquidación (€)",f["adicional"]),
        ("Cobros/reintegros netos (€)",f["cobrado_liquidacion"]),("Pendiente liquidación (€)",f["pendiente_liquidacion"]),
        ("Saldo global informativo (€)",f["saldo_global"]),("Conciliación económica", "Completa" if f["apto"] else "Pendiente")]))
    if f["cancelacion"]:
        g=f["cancelacion"]
        bloques.append(api.Campos([("Garantía",g["tipo"]),("Importe garantía (€)",g["importe"]),
            ("Acuerdo",g["fecha"]+" / "+g["referencia"]),("Efectividad",g["efectividad"]+" / "+g["justificante"])]))
    else:
        bloques.append(api.Parrafo("Pendiente justificación de devolución, cancelación o ausencia de garantía."))
    if f["cobros"]:
        activos=_tramites_activos(f["cobros"])
        bloques.append(api.Tabla([api.Columna("N.º",8),api.Columna("Fecha",15),api.Columna("Movimiento",17),
            api.Columna("Documento",30),api.Columna("Importe (€)",15,"derecha",2),api.Columna("Estado",15)],
            [[x["numero"],x["fecha"],x["clase"],x["referencia"],float(_decimal_cert(x.get("importe",0))),
                "Vigente" if x in activos else "Reversión" if x["clase"]=="reversion" else "Revertido"] for x in f["cobros"]]))
    bloques.append(api.Parrafo("El saldo global no compensa automáticamente partidas de signo contrario. "
        "La garantía económica se muestra separada para no duplicar cobros. El cierre no extingue la responsabilidad por vicios ocultos."))
    return api.Documento(titulo,bloques,horizontal=True)


def _motor_vec():
    spec = importlib.util.spec_from_file_location(
        "motor_vec", Path(__file__).with_name("valor_estimado.py"))
    motor = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(motor)
    return motor


def _guardar_configuracion_documental(ctx, clave, datos):
    p = ctx.presupuesto
    anteriores = dict(ctx.ajustes)
    nuevos = {**anteriores, clave: _json_cert(datos)}
    _guardar_cert_ajustes(ctx, p, anteriores, nuevos)


def configurar_vec(ctx):
    motor = _motor_vec()
    anterior = _configuracion(ctx, "vec")
    respuesta = ctx.pedir_datos("Valor estimado del contrato", [
        *[api.Dato(k, t, "numero", float(anterior.get(k, 0)),
                   minimo=0, maximo=1e12, decimales=ctx.presupuesto.decimales)
          for k, t in motor.CONCEPTOS],
        api.Dato("referencia", "Justificación y referencia documental", "parrafo",
                 anterior.get("referencia", "")),
        api.Dato("sin_solapes", "Importes sin IVA y sin duplicidades comprobados",
                 "si_no", False)],
        texto="Declare los importes adicionales no incluidos en la base. "
              "No se deducen automáticamente del presupuesto.")
    if respuesta is None:
        return
    if not respuesta.get("sin_solapes") or not respuesta.get("referencia", "").strip():
        raise api.ErrorComplemento("Confirme los importes y documente su procedencia.")
    try:
        filas, _ = motor.calcular({k: respuesta[k] for k, _ in motor.CONCEPTOS},
                                  ctx.presupuesto.decimales)
    except ValueError as exc:
        raise api.ErrorComplemento(str(exc)) from exc
    _guardar_configuracion_documental(ctx, "vec", {
        **{k: str(v) for k, _, v in filas},
        "referencia": respuesta["referencia"].strip(), "sin_solapes": True})


def informe_vec(p):
    motor = _motor_vec()
    datos = _configuracion(p, "vec")
    if not datos.get("sin_solapes") or not datos.get("referencia", "").strip():
        raise api.ErrorComplemento("Configure y justifique previamente el valor estimado.")
    try:
        filas, total = motor.calcular({k: datos.get(k) for k, _ in motor.CONCEPTOS},
                                     p.decimales)
    except ValueError as exc:
        raise api.ErrorComplemento(str(exc)) from exc
    return api.Documento("Valor estimado del contrato", [
        _cabecera(p),
        api.Parrafo("Artículo 101 de la Ley 9/2017. Importes declarados sin IVA. "
                    "La estimación requiere comprobación por el órgano de contratación."),
        api.Tabla([api.Columna("Concepto", 75),
                   api.Columna("Importe sin IVA", 25, "derecha", p.decimales)],
                  [[t, float(v)] for _, t, v in filas] +
                  [api.Fila(["Valor estimado del contrato (VEC)", float(total)], "subtotal")]),
        api.Parrafo("Justificación: " + datos["referencia"])])


_EXPEDIENTE_CAMPOS = (
    ("administracion", "Administración u organismo"),
    ("organo", "Órgano de contratación"),
    ("expediente", "Número de expediente"),
    ("lote", "Lote"),
    ("emplazamiento", "Emplazamiento"),
    ("autor", "Autor del proyecto"),
    ("titulacion", "Titulación del autor"),
    ("responsable", "Responsable de revisión"),
    ("fecha", "Fecha del documento (AAAA-MM-DD)"),
    ("version", "Versión del documento"),
    ("modelo", "Referencia del modelo o pliego aplicable"),
)

def configurar_expediente(ctx):
    anterior = _configuracion(ctx, "expediente_documental")
    respuesta = ctx.pedir_datos("Identificación del expediente", [
        *[api.Dato(k, t, "texto", anterior.get(k, "")) for k, t in _EXPEDIENTE_CAMPOS],
        api.Dato("incluir_en_informes", "Incluir identificación y firmas en informes de presupuesto", "si_no", anterior.get("incluir_en_informes", False))],
        texto="Datos declarados para documentos de obra. No acreditan firma ni aprobación.")
    if respuesta is None:
        return
    datos = {k: str(respuesta.get(k, "")).strip() for k, _ in _EXPEDIENTE_CAMPOS}
    datos["incluir_en_informes"] = respuesta.get("incluir_en_informes") is True
    if datos["fecha"]:
        try:
            date.fromisoformat(datos["fecha"])
        except ValueError as exc:
            raise api.ErrorComplemento("Fecha del documento no válida.") from exc
    _guardar_configuracion_documental(ctx, "expediente_documental", datos)


def _identificacion_expediente(p):
    datos = _configuracion(p, "expediente_documental")
    return api.Campos([(t, datos.get(k) or "No consignado") for k, t in _EXPEDIENTE_CAMPOS])


def _firmas_expediente(p):
    datos = _configuracion(p, "expediente_documental")
    return [api.Titulo("Identificación para firma", 2),
            api.Campos([("Autor", datos.get("autor") or "No consignado"),
                        ("Revisión", datos.get("responsable") or "No consignado")]),
            api.Parrafo("Espacio reservado para firma externa. Documento sin firma ni aprobación acreditada.")]


def portada_expediente(p):
    return api.Documento("Portada e identificación del expediente",
                         [_cabecera(p), _identificacion_expediente(p), *_firmas_expediente(p)])


def resumen_licitacion(p):
    bloques = [_cabecera(p), _identificacion_expediente(p), *_bloques_resumen(p)]
    if _configuracion(p, "vec").get("sin_solapes"):
        bloques += [api.Titulo("Valor estimado del contrato", 2), *informe_vec(p).bloques[1:]]
    else:
        bloques.append(api.Parrafo("Valor estimado del contrato pendiente de declaración."))
    bloques += _firmas_expediente(p)
    return api.Documento("Resumen económico de licitación", bloques)



def _con_expediente(fn, recurso=False):
    def reporte(p):
        doc = fn(p)
        if (fn in (portada_expediente, resumen_licitacion)
                or not _configuracion(p, "expediente_documental").get("incluir_en_informes")):
            return doc
        # No alterar documentos históricos ni registros contractuales.
        if not recurso and fn not in (precios_auxiliares, precios_descompuestos, cuadro_precios_1,
                      cuadro_precios_2, justificacion_precios, justificacion_indirectos,
                      estado_mediciones, mediciones_presupuesto, presupuesto_capitulos,
                      resumen_presupuesto, informe_vec, informe_desglose_pbl, informe_anualidades):
            return doc
        return api.Documento(doc.titulo,
            [doc.bloques[0], _identificacion_expediente(p), *doc.bloques[1:],
             *_firmas_expediente(p)], horizontal=doc.horizontal)
    return reporte


def _costes_pbl(p, datos):
    d = p.decimales
    def importe(v, admitir_negativo=False):
        try:
            if isinstance(v, bool):
                raise ValueError()
            x = Decimal(str(v))
            if not x.is_finite() or (x < 0 and not admitir_negativo):
                raise ValueError()
            return x.quantize(Decimal(1).scaleb(-d), rounding=ROUND_HALF_UP)
        except (ValueError, InvalidOperation, TypeError) as exc:
            raise api.ErrorComplemento("Importe de coste no válido.") from exc
    if not p.ajustes.get("licitacion_publica") or not p.ajustes.get("pem_confirmado"):
        raise api.ErrorComplemento("Confirme previamente los criterios del presupuesto.")
    ci = importe(datos.get("indirectos"))
    pem = importe(p.costo_directo)
    if ci > pem:
        raise api.ErrorComplemento("Los costes indirectos superan el PEM.")
    filas = [("Costes directos de ejecución", pem-ci), ("Costes indirectos de ejecución", ci)]
    for l in p.pie:
        if l.tipo != "subtotal":
            filas.append((_rotulo_pie(p,l) if not l.es_impuesto else l.etiqueta or l.nombre, importe(l.valor, admitir_negativo=True)))
    total = sum(v for _,v in filas)
    if total != importe(p.total):
        raise api.ErrorComplemento("El desglose no concilia con el total registrado.")
    if not datos.get("referencia", "").strip():
        raise api.ErrorComplemento("Indique la justificación de los costes indirectos.")
    return filas, total


def configurar_desglose_pbl(ctx):
    anterior = _configuracion(ctx, "desglose_pbl")
    respuesta = ctx.pedir_datos("Desglose de costes del PBL", [
        api.Dato("indirectos", "Costes indirectos incluidos en el PEM", "numero",
                 float(anterior.get("indirectos", 0)), minimo=0, maximo=1e12,
                 decimales=ctx.presupuesto.decimales),
        api.Dato("referencia", "Fuente y justificación del desglose", "parrafo", anterior.get("referencia", "")),
        api.Dato("aplicacion_salarial", "Aplicación del desglose salarial", "opcion",
                 anterior.get("aplicacion_salarial", "Pendiente de determinar"),
                 opciones=("Pendiente de determinar", "Aplicable", "No aplicable")),
        api.Dato("salarial", "Convenio colectivo y justificación de aplicación o exclusión",
                 "parrafo", anterior.get("salarial", "")),
        api.Dato("salarios", "Costes salariales incluidos en el presupuesto", "tabla",
                 anterior.get("salarios", []), columnas=[
            api.Dato("categoria", "Categoría profesional", "texto", ""),
            api.Dato("genero", "Género", "texto", ""),
            api.Dato("importe", "Coste salarial", "numero", 0, minimo=0,
                     maximo=1e12, decimales=ctx.presupuesto.decimales)])],
        texto="Los costes indirectos se restan del PEM para obtener los directos. No se añaden de nuevo.")
    if respuesta is None:
        return
    _costes_pbl(ctx.presupuesto, respuesta)
    _salarios_pbl(ctx.presupuesto, respuesta)
    _guardar_configuracion_documental(ctx, "desglose_pbl", {**respuesta, "indirectos": str(respuesta["indirectos"])})


def informe_desglose_pbl(p):
    datos = _configuracion(p, "desglose_pbl")
    if not datos:
        return api.Documento("Desglose de costes del presupuesto base de licitación",
            [_cabecera(p), api.Parrafo("Pendiente de configurar y conciliar los costes.")])
    filas, total = _costes_pbl(p, datos)
    return api.Documento("Desglose de costes del presupuesto base de licitación", [
        _cabecera(p), api.Parrafo("Artículo 100.2 de la Ley 9/2017. Desglose económico conciliado; requiere revisión del órgano de contratación."),
        api.Tabla([api.Columna("Concepto",75), api.Columna("Importe",25,"derecha",p.decimales)],
                  [[t,float(v)] for t,v in filas]+[api.Fila(["Total conciliado",float(total)],"subtotal")]),
        api.Parrafo("Justificación: "+datos["referencia"]),
        *_bloques_salarios_pbl(p, datos)])


def _filas_anualidades(p, datos):
    quantum = Decimal(1).scaleb(-p.decimales)
    filas = []
    vistos = set()
    distribucion = datos.get("distribucion", [])
    if isinstance(distribucion, str):
        try:
            distribucion = [dict(ejercicio=e.strip(), importe=v.strip())
                            for e,v in (l.split(";") for l in distribucion.splitlines() if l.strip())]
        except ValueError as exc:
            raise api.ErrorComplemento("Distribución anterior no válida.") from exc
    for linea in distribucion:
        try:
            ejercicio = str(linea["ejercicio"]).strip()
            if not re.fullmatch(r"[0-9]{4}", ejercicio) or not 1900 <= int(ejercicio) <= 9999 or ejercicio in vistos:
                raise ValueError()
            if isinstance(linea["importe"], bool):
                raise ValueError()
            v = Decimal(str(linea["importe"]).replace(",", "."))
            if not v.is_finite() or v < 0:
                raise ValueError()
            v = v.quantize(quantum, rounding=ROUND_HALF_UP)
        except (ValueError, InvalidOperation, TypeError, KeyError) as exc:
            raise api.ErrorComplemento("Anualidad no válida o duplicada: "+str(linea)) from exc
        vistos.add(ejercicio)
        filas.append((ejercicio, v))
    total = sum((v for _, v in filas), Decimal(0))
    return sorted(filas), total


def _anualidades(p, datos):
    filas, total = _filas_anualidades(p, datos)
    quantum = Decimal(1).scaleb(-p.decimales)
    if not filas or total != Decimal(str(p.total)).quantize(quantum, rounding=ROUND_HALF_UP):
        raise api.ErrorComplemento("Las anualidades deben conciliar con el total del presupuesto.")
    if not datos.get("referencia", "").strip():
        raise api.ErrorComplemento("Indique la referencia documental de la distribución.")
    return sorted(filas), total


def configurar_anualidades(ctx):
    anterior = _configuracion(ctx, "anualidades")
    filas = anterior.get("distribucion", [])
    # Migración de la entrada provisional sin perder datos.
    if isinstance(filas, str):
        filas = [dict(ejercicio=e.strip(), importe=float(v.strip().replace(",", ".")))
                 for e,v in (l.split(";") for l in filas.splitlines() if l.strip())]
    referencia = anterior.get("referencia", "")
    p = ctx.presupuesto
    q = Decimal(1).scaleb(-p.decimales)
    total = Decimal(str(p.total)).quantize(q, rounding=ROUND_HALF_UP)
    while True:
        asignado = _filas_anualidades(p, {"distribucion": filas})[1]
        respuesta = ctx.pedir_datos("Distribución por anualidades", [
            api.Dato("distribucion", "Anualidades", "tabla", filas, columnas=[
                api.Dato("ejercicio", "Ejercicio", "texto", ""),
                api.Dato("importe", "Importe con impuestos", "numero", 0,
                         minimo=0, maximo=1e12, decimales=p.decimales)]),
            api.Dato("referencia", "Referencia documental", "parrafo", referencia)],
            texto=f"Total: {total}. Distribuido: {asignado}. Pendiente: {total-asignado}. "
                  "Añada, edite o elimine filas. No acredita disponibilidad de crédito.")
        if respuesta is None:
            return
        filas = respuesta["distribucion"]
        referencia = respuesta["referencia"]
        asignado = _filas_anualidades(p, {"distribucion": filas})[1]
        if asignado != total:
            continue
        _anualidades(p, respuesta)
        _guardar_configuracion_documental(ctx, "anualidades", respuesta)
        return


def informe_anualidades(p):
    titulo = "Distribución del presupuesto por anualidades"
    datos = _configuracion(p, "anualidades")
    if not datos:
        return api.Documento(titulo, [_cabecera(p), api.Parrafo("Distribución pendiente de consignar.")])
    filas, total = _anualidades(p, datos)
    return api.Documento(titulo, [_cabecera(p),
        api.Parrafo("Distribución declarada del presupuesto total, impuestos incluidos. No acredita disponibilidad ni autorización de crédito."),
        api.Tabla([api.Columna("Ejercicio",40), api.Columna("Importe",60,"derecha",p.decimales)],
            [[e,float(v)] for e,v in filas]+[api.Fila(["Total",float(total)],"subtotal")]),
        api.Parrafo("Referencia: "+datos["referencia"])])


def _salarios_pbl(p, datos):
    estado = datos.get("aplicacion_salarial", "Pendiente de determinar")
    filas = []
    vistos = set()
    q = Decimal(1).scaleb(-p.decimales)
    if estado not in ("Aplicable", "No aplicable", "Pendiente de determinar"):
        raise api.ErrorComplemento("Estado del desglose salarial no válido.")
    if estado != "Pendiente de determinar" and not datos.get("salarial", "").strip():
        raise api.ErrorComplemento("Documente el convenio y la aplicabilidad del desglose salarial.")
    for f in datos.get("salarios", []):
        try:
            c, g = f["categoria"].strip(), f["genero"].strip()
            k = (c.casefold(), g.casefold())
            v = Decimal(str(f["importe"]))
            if not c or not g or k in vistos or not v.is_finite() or v < 0:
                raise ValueError()
            v = v.quantize(q, rounding=ROUND_HALF_UP)
        except (ValueError, InvalidOperation, KeyError, TypeError, AttributeError) as exc:
            raise api.ErrorComplemento("Fila salarial inválida o duplicada.") from exc
        vistos.add(k)
        filas.append((c,g,v))
    if estado == "Aplicable" and not filas:
        raise api.ErrorComplemento("Consigne el desglose salarial aplicable.")
    if estado != "Aplicable" and filas:
        raise api.ErrorComplemento("Revise la aplicabilidad antes de consignar costes salariales.")
    total = sum((v for _,_,v in filas), Decimal(0))
    if total > Decimal(str(p.costo_directo)).quantize(q, rounding=ROUND_HALF_UP):
        raise api.ErrorComplemento("Los costes salariales declarados superan el PEM.")
    return estado, filas, total


def _bloques_salarios_pbl(p, datos):
    estado, filas, total = _salarios_pbl(p, datos)
    bloques = [api.Titulo("Desglose salarial", 2),
               api.Parrafo(estado+": "+(datos.get("salarial") or "Pendiente de documentar."))]
    if filas:
        bloques.append(api.Tabla([api.Columna("Categoría profesional",45),
            api.Columna("Género",25), api.Columna("Coste salarial",30,"derecha",p.decimales)],
            [[c,g,float(v)] for c,g,v in filas]+[api.Fila(["Total salarial","",float(total)],"subtotal")]))
        bloques.append(api.Parrafo("Importes informativos incluidos en el PEM; no se adicionan al PBL."))
    return bloques


def _datos_carreteras(p, datos):
    hojas = {str(x.id): x for x in p.hojas()}
    tipos = {}
    for f in datos.get("unidades", []):
        k = str(f["id"]).strip()
        if k not in hojas or k in tipos or f["tipo"] not in ("Unidad de obra", "Alzada íntegra", "Alzada a justificar"):
            raise api.ErrorComplemento("Clasificación de unidad incorrecta o duplicada.")
        tipos[k] = f["tipo"]
    if set(tipos) != set(hojas):
        raise api.ErrorComplemento("Clasifique todas las unidades del presupuesto.")
    if not datos.get("referencia", "").strip():
        raise api.ErrorComplemento("Indique la referencia del pliego.")
    partes = {}
    q = Decimal(1).scaleb(-p.decimales)
    for f in datos.get("partes", []):
        k = str(f["id"]).strip()
        nombre = f["concepto"].strip()
        if k not in hojas or tipos[k] != "Unidad de obra" or not nombre or not f.get("referencia", "").strip():
            raise api.ErrorComplemento("Parte abonable sin unidad o justificación válida.")
        try:
            v = Decimal(str(f["importe"]))
            if not v.is_finite() or v <= 0:
                raise ValueError()
            v = v.quantize(q, rounding=ROUND_HALF_UP)
        except (ValueError, InvalidOperation) as exc:
            raise api.ErrorComplemento("Importe parcial inválido.") from exc
        if not v or any(n.casefold()==nombre.casefold() for n,_ in partes.get(k, [])):
            raise api.ErrorComplemento("Parte abonable nula o duplicada.")
        partes.setdefault(k, []).append((nombre,v))
    for k, filas in partes.items():
        if sum(v for _,v in filas) > Decimal(str(hojas[k].precio_unitario)).quantize(q, rounding=ROUND_HALF_UP):
            raise api.ErrorComplemento("Las partes abonables superan el precio unitario.")
    return tipos, partes


def configurar_modelo_carreteras(ctx):
    p = ctx.presupuesto
    anterior = _configuracion(ctx, "modelo_carreteras")
    prev = {str(f["id"]): f["tipo"] for f in anterior.get("unidades", [])}
    respuesta = ctx.pedir_datos("Modelo de Carreteras (OC 4/2026)", [
        api.Dato("activo", "Activar modelo de cuadros de precios", "si_no", anterior.get("activo", False)),
        api.Dato("referencia", "Referencia del PPTP y criterio de abono", "parrafo", anterior.get("referencia", "")),
        api.Dato("unidades", "Clasificación (conservar identificador)", "tabla",
            [dict(id=str(x.id), codigo=x.item, tipo=prev.get(str(x.id),"Unidad de obra")) for x in p.hojas()],
            columnas=[api.Dato("id","Identificador","texto",""),api.Dato("codigo","Código","texto",""),
            api.Dato("tipo","Tipo","opcion","Unidad de obra",opciones=("Unidad de obra","Alzada íntegra","Alzada a justificar"))]),
        api.Dato("partes", "Partes susceptibles de abono parcial", "tabla", anterior.get("partes", []),
            columnas=[api.Dato("id","Identificador de unidad","texto",""),
            api.Dato("concepto","Parte abonable","texto",""),
            api.Dato("importe","Importe unitario","numero",0,minimo=0,maximo=1e12,decimales=p.decimales),
            api.Dato("referencia","Justificación en PPTP","texto","")])],
        texto="OC 4/2026, apartado 10. Declare las partes abonables expresamente; no se deducen de las familias de recursos.")
    if respuesta is None:
        return
    if respuesta.get("activo"):
        _datos_carreteras(p, respuesta)
    _guardar_configuracion_documental(ctx, "modelo_carreteras", respuesta)


def _cuadro_carreteras(p, numero):
    datos = _configuracion(p, "modelo_carreteras")
    tipos, partes = _datos_carreteras(p, datos)
    titulo = f"Cuadro de precios n.º {numero}"
    bloques = [_cabecera(p), api.Parrafo("Modelo basado en OC 4/2026, apartado 10. Referencia PPTP: "+datos["referencia"])]
    if numero == 2:
        bloques.append(api.Parrafo("Aplicación exclusiva al abono de unidades de obra incompletas por rescisión u otras causas."))
    for x in p.hojas():
        k = str(x.id)
        if tipos[k] == "Alzada a justificar":
            continue
        bloques.append(api.Titulo(_identificacion(x),2))
        if numero == 1:
            bloques.append(api.Campos([("Unidad",x.unidad),("Precio unitario",p.moneda.numero(x.precio_unitario,p.decimales)),
                                      ("Precio en letra",_precio_letras(p,x.precio_unitario))]))
        else:
            filas = partes.get(k, [])
            resto = api.redondear(x.precio_unitario - fsum(float(v) for _,v in filas),p.decimales)
            r = [[n,float(v)] for n,v in filas]
            r.append(["Resto de la unidad" if filas else "Sin descomposición",resto])
            r.append(api.Fila(["Precio unitario",x.precio_unitario],"subtotal"))
            bloques.append(api.Tabla([api.Columna("Concepto",75),api.Columna("Importe",25,"derecha",p.decimales)],r))
    bloques.append(api.Parrafo("Documento pendiente de revisión y firma técnica."))
    return api.Documento(titulo,bloques)
