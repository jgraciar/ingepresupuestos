# SPDX-License-Identifier: GPL-3.0-or-later
"""Simulación económica de certificaciones por contrata.

Modelo de relación valorada del art. 148 RGLCAP: valoración a precios del
proyecto, GG/BI pactados y coeficiente de adjudicación. IVA explícito.
No emite ni aprueba certificados, no modifica el presupuesto ni el avance,
y no supone que las tasas de un presupuesto equivalen a las del contrato.
Los importes históricos se leen de las valorizaciones del núcleo.
"""
from dataclasses import dataclass
from decimal import Decimal, ROUND_HALF_UP, InvalidOperation
from core.database import get_db, get_decimales_ppto
from core.mcp_operaciones import Operaciones, ErrorMCP
from core.valorizacion import get_valorizacion_detalle


class CertificacionInvalida(ValueError):
    pass


def _d(x):
    try:
        v = Decimal(str(x))
    except (InvalidOperation, ValueError):
        raise CertificacionInvalida("Valor numérico no válido.") from None
    if not v.is_finite():
        raise CertificacionInvalida("El valor debe ser finito.")
    return v


@dataclass(frozen=True)
class Condiciones:
    gg_pct: Decimal
    bi_pct: Decimal
    coeficiente: Decimal
    iva_pct: Decimal

    def __post_init__(self):
        for k in ("gg_pct", "bi_pct", "coeficiente", "iva_pct"):
            object.__setattr__(self, k, _d(getattr(self, k)))
        if any(not 0 <= v <= 100 for v in (self.gg_pct, self.bi_pct, self.iva_pct)):
            raise CertificacionInvalida("Los porcentajes deben estar entre 0 y 100.")
        if not 0 < self.coeficiente <= 10:
            raise CertificacionInvalida("El coeficiente debe ser positivo y no superior a 10.")


@dataclass(frozen=True)
class Importes:
    ejecucion: Decimal
    gastos_generales: Decimal
    beneficio_industrial: Decimal
    antes_adjudicacion: Decimal
    ajuste_adjudicacion: Decimal
    base_imponible: Decimal
    iva: Decimal
    total: Decimal


def calcular_importes(ejecucion, condiciones, decimales=2):
    if type(decimales) is not int or not 0 <= decimales <= 6:
        raise CertificacionInvalida("Precisión monetaria no válida.")
    quantum = Decimal(1).scaleb(-decimales)
    def r(v):
        return v.quantize(quantum, rounding=ROUND_HALF_UP)
    pem = r(_d(ejecucion))
    gg = r(pem * condiciones.gg_pct / 100)
    bi = r(pem * condiciones.bi_pct / 100)
    antes = pem + gg + bi
    neto = r(antes * condiciones.coeficiente)
    iva = r(neto * condiciones.iva_pct / 100)
    return Importes(pem, gg, bi, antes, neto - antes, neto, iva, neto + iva)


def sumar_importes(lista):
    return Importes(*(sum((getattr(x, k) for x in lista), Decimal(0))
                      for k in Importes.__dataclass_fields__))


@dataclass(frozen=True)
class Simulacion:
    numero: int
    desde: str
    hasta: str
    estado: str
    condiciones: Condiciones
    anterior: Importes
    periodo: Importes
    origen: Importes
    avisos: tuple[str, ...]


def simular_periodo(pid, val_id, usuario, condiciones, *, precios_proyecto_confirmados=False):
    if usuario is None or not precios_proyecto_confirmados:
        raise CertificacionInvalida("Confirme que los precios de las unidades son precios de proyecto sin coeficiente de adjudicación.")
    conn = get_db()
    try:
        conn.execute("BEGIN")
        try:
            p = Operaciones(usuario)._proyecto(conn, pid)
        except ErrorMCP as e:
            raise CertificacionInvalida(str(e)) from None
        from core.precision_proyecto import leer_precision
        precision = leer_precision(conn,pid)
        decimales = precision.monto if precision else get_decimales_ppto()
        if decimales != 2:
            raise CertificacionInvalida("Esta simulación está contrastada a dos decimales monetarios.")
        if p.get("moneda") != "Euros":
            raise CertificacionInvalida("Este modelo de simulación está limitado a proyectos en euros.")
        v = conn.execute("SELECT * FROM valorizaciones WHERE proyecto_id=? AND id=?",
                         (pid, val_id)).fetchone()
        if v is None:
            raise CertificacionInvalida("Período no disponible en este proyecto.")
        if conn.execute("""SELECT 1 FROM valorizaciones WHERE proyecto_id=? AND numero<=?
            AND nativa_ic_documento IS NOT NULL""",(pid,v['numero'])).fetchone():
            raise CertificacionInvalida("La serie incluye certificaciones nativas congeladas; no se pueden aplicar condiciones económicas al histórico sin conciliación documental.")
        periodos = conn.execute("SELECT id,numero,estado FROM valorizaciones WHERE proyecto_id=? AND numero<=? ORDER BY numero",
                               (pid, v["numero"])).fetchall()
        importes = []
        avisos = ["Simulación: se aplican las mismas condiciones a todos los períodos; los importes anteriores no son pagos ni certificaciones aprobadas.",
                  "No incluye revisión de precios, acopios, anticipos, retenciones, penalizaciones ni otros ajustes contractuales."]
        for x in periodos:
            _, res = get_valorizacion_detalle(x["id"], incluir_reajuste=False, conn=conn)
            if not res:
                raise CertificacionInvalida("No se pudo leer un período.")
            importes.append(calcular_importes(res["act_val"], condiciones, decimales))
            if x["estado"] != "cerrada":
                avisos.append(f"Período {x['numero']} abierto: importe provisional.")
        return Simulacion(v["numero"], v["periodo_desde"] or "", v["periodo_hasta"] or "",
                          v["estado"], condiciones, sumar_importes(importes[:-1]),
                          importes[-1], sumar_importes(importes), tuple(avisos))
    finally:
        conn.close()
