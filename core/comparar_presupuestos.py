# SPDX-License-Identifier: GPL-3.0-or-later
"""Comparación de presupuestos existentes, sin escribir en la base de datos.

Emparejamiento conservador por subpresupuesto, código y unidad. Si cambia
la descripción, se muestra la diferencia, pero se exige revisar la identidad
de la unidad de obra. Se admiten correspondencias manuales explícitas entre
partidas no emparejadas, de igual unidad; no se usan heurísticas.
"""
from dataclasses import dataclass
from decimal import Decimal
from core.database import get_db, calcular_totales, get_decimales_ppto, parcial_wysiwyg, _rn
from core.mcp_operaciones import Operaciones, ErrorMCP


class ComparacionInvalida(ValueError):
    pass


def _d(x):
    return Decimal(str(x or 0))


def _norm(s):
    return " ".join((s or "").split()).casefold()


@dataclass(frozen=True)
class PartidaComparada:
    sub: str
    codigo: str
    unidad: str
    descripcion: str
    medicion: Decimal
    precio: Decimal
    importe: Decimal
    principal: bool = True

    @property
    def clave(self):
        return self.principal, _norm(self.sub), _norm(self.codigo), _norm(self.unidad)


@dataclass(frozen=True)
class Diferencia:
    base: PartidaComparada | None
    nueva: PartidaComparada | None
    estado: str
    importe: Decimal
    efecto_medicion: Decimal | None
    efecto_precio: Decimal | None
    manual: bool = False


@dataclass(frozen=True)
class Comparacion:
    nombre_base: str
    nombre_nuevo: str
    moneda: str
    decimales: int
    filas: tuple[Diferencia, ...]
    pem_base: Decimal
    pem_nuevo: Decimal
    total_base: Decimal
    total_nuevo: Decimal

    @property
    def diferencia(self):
        return self.pem_nuevo - self.pem_base

    @property
    def diferencia_total(self):
        return self.total_nuevo - self.total_base


def _indexar(partidas):
    out = {}
    codigos = set()
    for p in partidas:
        if not p.codigo.strip():
            raise ComparacionInvalida("Existe una partida sin código; identifíquela antes de comparar.")
        codigo = p.clave[:-1]
        if codigo in codigos:
            raise ComparacionInvalida(f"Código ambiguo en el subpresupuesto: {p.sub} / {p.codigo} / {p.unidad}")
        codigos.add(codigo)
        out[p.clave] = p
    return out


def comparar_partidas(base, nueva, decimales, correspondencias=()):
    a, b = _indexar(base), _indexar(nueva)
    # Solo altas/bajas: no se deshacen coincidencias exactas automáticamente.
    # La clave incluye principal/subpresupuesto, código y unidad.
    manuales = {}
    usados = set()
    for par in correspondencias:
        if not isinstance(par, (tuple, list)) or len(par) != 2:
            raise ComparacionInvalida("Correspondencia manual no válida.")
        ka, kb = par
        if not isinstance(ka, tuple) or not isinstance(kb, tuple) or len(ka) != 4 or len(kb) != 4:
            raise ComparacionInvalida("Clave de correspondencia no válida.")
        try:
            valido = ka in a and kb in b and ka not in b and kb not in a and ka not in manuales and kb not in usados
        except TypeError:
            raise ComparacionInvalida("Clave de correspondencia no válida.") from None
        if not valido:
            raise ComparacionInvalida("Correspondencia obsoleta, repetida o en conflicto con una coincidencia exacta.")
        if ka[-1] != kb[-1] or not ka[-1]:
            raise ComparacionInvalida("La correspondencia exige la misma unidad de medida no vacía.")
        manuales[ka] = kb
        usados.add(kb)
    filas = []
    for k in sorted(a.keys() | b.keys()):
        if k in usados:
            continue
        manual = k in manuales
        x, y = a.get(k), b.get(manuales[k] if manual else k)
        if x is None:
            filas.append(Diferencia(None, y, "Alta", y.importe, None, None))
        elif y is None:
            filas.append(Diferencia(x, None, "Baja", -x.importe, None, None))
        else:
            delta = y.importe - x.importe
            if not manual and _norm(x.descripcion) != _norm(y.descripcion):
                filas.append(Diferencia(x, y, "Revisar descripción", delta, None, None))
                continue
            # Puente: cantidad nueva a precio base; residuo monetario exacto.
            intermedio = _d(parcial_wysiwyg(float(y.medicion), float(x.precio), decimales))
            em = intermedio - x.importe
            ep = y.importe - intermedio
            estado = "Sin cambios" if (x.medicion, x.precio, x.importe) == (y.medicion, y.precio, y.importe) else "Modificada"
            filas.append(Diferencia(x, y, "Correspondencia manual" if manual else estado, delta, em, ep, manual))
    return tuple(filas)


def proyectos_visibles(usuario, excluir=None):
    if usuario is None:
        raise ComparacionInvalida("No hay sesión de usuario.")
    conn = get_db()
    try:
        cond, args = Operaciones(usuario)._visible_sql()
        return [dict(r) for r in conn.execute(
            f"SELECT id,nombre,moneda FROM proyectos WHERE {cond} ORDER BY nombre,id", args)
            if r["id"] != excluir]
    finally:
        conn.close()


def _leer(conn, pid, usuario):
    try:
        p = Operaciones(usuario)._proyecto(conn, pid)
    except ErrorMCP as e:
        raise ComparacionInvalida(str(e)) from None
    items, t = calcular_totales(pid, conn)
    nombres = {r["id"]: r["nombre"] or "" for r in conn.execute(
        "SELECT id,nombre FROM sub_presupuestos WHERE proyecto_id=?", (pid,))}
    hojas = []
    for i in items:
        f = i["partida"]
        if f["es_titulo"]:
            continue
        sid = f["sub_presupuesto_id"]
        hojas.append(PartidaComparada(nombres.get(sid, ""), f["item"] or "",
            f["unidad"] or "", f["descripcion"] or "", _d(f["metrado"]),
            _d(f["precio_unitario"]), _d(i["total"]), sid is None))
    dec = get_decimales_ppto()
    total = _rn(t["total"], dec)
    pem = _d(_rn(t["cd"], dec))
    if sum((f.importe for f in hojas), Decimal(0)) != pem:
        raise ComparacionInvalida("La suma de partidas no coincide con el coste directo del núcleo.")
    return p, hojas, pem, _d(total)


def comparar_proyectos(pid_base, pid_nuevo, usuario, correspondencias=()):
    if usuario is None or pid_base == pid_nuevo:
        raise ComparacionInvalida("Seleccione dos proyectos distintos en una sesión válida.")
    conn = get_db()
    try:
        conn.execute("BEGIN")
        a, pa, pema, ta = _leer(conn, pid_base, usuario)
        b, pb, pemb, tb = _leer(conn, pid_nuevo, usuario)
        moneda = a.get("moneda") or "Soles"
        if moneda != (b.get("moneda") or "Soles"):
            raise ComparacionInvalida("Los presupuestos tienen monedas diferentes; no se aplica cambio implícito.")
        dec = get_decimales_ppto()
        filas = comparar_partidas(pa, pb, dec, correspondencias)
        if sum((f.importe for f in filas), Decimal(0)) != pemb - pema:
            raise ComparacionInvalida("Las diferencias no reconcilian el presupuesto.")
        return Comparacion(a["nombre"], b["nombre"], moneda, dec, filas, pema, pemb, ta, tb)
    finally:
        conn.close()


@dataclass(frozen=True)
class OfertaComparada:
    proyecto_id: int
    comparacion: Comparacion


@dataclass(frozen=True)
class FilaOfertas:
    referencia: PartidaComparada
    es_base: bool
    diferencias: tuple[Diferencia | None, ...]


@dataclass(frozen=True)
class ComparacionOfertas:
    nombre_base: str
    moneda: str
    decimales: int
    pem_base: Decimal
    total_base: Decimal
    ofertas: tuple[OfertaComparada, ...]
    filas: tuple[FilaOfertas, ...]


def comparar_ofertas(pid_base, proyectos, usuario, correspondencias=None):
    """Una transacción de lectura y una referencia común para todas las ofertas.

    None en una celda significa ausencia de esa partida adicional; una baja
    es una Diferencia explícita con base y sin nueva. Un importe cero con
    partida presente nunca se interpreta como ausencia.
    """
    if usuario is None or type(pid_base) is not int:
        raise ComparacionInvalida("Seleccione un proyecto base en una sesión válida.")
    if not isinstance(proyectos, (tuple, list)) or not 2 <= len(proyectos) <= 20:
        raise ComparacionInvalida("Seleccione entre dos y veinte ofertas.")
    if any(type(n) is not int for n in proyectos) or len(set(proyectos)) != len(proyectos) or pid_base in proyectos:
        raise ComparacionInvalida("Las ofertas deben ser proyectos distintos del presupuesto base.")
    mapas = {} if correspondencias is None else correspondencias
    if not isinstance(mapas, dict) or any(k not in proyectos for k in mapas):
        raise ComparacionInvalida("Existen correspondencias de ofertas no seleccionadas.")
    conn = get_db()
    try:
        conn.execute("BEGIN")
        a, pa, pema, ta = _leer(conn, pid_base, usuario)
        moneda = a.get("moneda") or "Soles"
        dec = get_decimales_ppto()
        base = _indexar(pa)
        matrices = {k: [None] * len(proyectos) for k in base}
        adicionales = {}
        ofertas = []
        for i, pid in enumerate(proyectos):
            b, pb, pemb, tb = _leer(conn, pid, usuario)
            if moneda != (b.get("moneda") or "Soles"):
                raise ComparacionInvalida("Oferta " + b["nombre"] + ": los presupuestos tienen monedas diferentes.")
            filas = comparar_partidas(pa, pb, dec, mapas.get(pid, ()))
            if sum((f.importe for f in filas), Decimal(0)) != pemb - pema:
                raise ComparacionInvalida("Las diferencias no reconcilian el presupuesto de " + b["nombre"] + ".")
            ofertas.append(OfertaComparada(pid, Comparacion(a["nombre"], b["nombre"], moneda, dec, filas, pema, pemb, ta, tb)))
            for f in filas:
                if f.base is not None:
                    matrices[f.base.clave][i] = f
                else:
                    # No equiparar dos adicionales de igual código si difiere
                    # su descripción: se muestran en filas independientes.
                    p = f.nueva
                    clave = (*p.clave, _norm(p.descripcion))
                    if clave not in adicionales:
                        adicionales[clave] = (p, [None] * len(proyectos))
                    adicionales[clave][1][i] = f
        if any(f is None for celdas in matrices.values() for f in celdas):
            raise ComparacionInvalida("La matriz no cubre todas las partidas base.")
        salida = tuple(FilaOfertas(base[k], True, tuple(matrices[k])) for k in sorted(base))
        salida += tuple(FilaOfertas(adicionales[k][0], False, tuple(adicionales[k][1])) for k in sorted(adicionales))
        for i, oferta in enumerate(ofertas):
            diferencias = [r.diferencias[i] for r in salida if r.diferencias[i] is not None]
            if (sum((f.importe for f in diferencias), Decimal(0)) != oferta.comparacion.diferencia
                    or sum((f.nueva.importe for f in diferencias if f.nueva is not None), Decimal(0)) != oferta.comparacion.pem_nuevo):
                raise ComparacionInvalida("No concilian las columnas de la matriz.")
        return ComparacionOfertas(a["nombre"], moneda, dec, pema, ta, tuple(ofertas), salida)
    finally:
        conn.close()
