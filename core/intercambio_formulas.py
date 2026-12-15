# SPDX-License-Identifier: GPL-3.0-or-later
"""Intercambio de fórmulas de reajuste, incluidos vínculos a subpresupuestos."""
from core.intercambio_ejecucion import _existe, _filas, _insertar

_TABLAS = ('formulas', 'formula_monomios', 'formula_monomio_iu')


def _asignaciones(conn, pid, esquema):
    if not _existe(conn, 'formula_subpresupuestos', esquema):
        return []
    if not _existe(conn, 'formulas', esquema):
        raise ValueError("Falta la tabla de fórmulas")
    return conn.execute(
        f"SELECT a.* FROM {esquema}.formula_subpresupuestos a "
        f"JOIN {esquema}.formulas f ON f.id=a.formula_id "
        "WHERE f.proyecto_id=? ORDER BY a.formula_id,a.sub_presupuesto_id",
        (pid,)).fetchall()


def exportar_formulas(src, dst, pid):
    for tabla in _TABLAS:
        for fila in _filas(src, tabla, pid, 'main'):
            _insertar(dst, tabla, dict(fila))
    for fila in _asignaciones(src, pid, 'main'):
        _insertar(dst, 'formula_subpresupuestos', dict(fila))


def importar_formulas(conn, origen, destino, map_subppto):
    """Preserva las fórmulas antiguas con formula_id nulo; remapea las nuevas."""
    map_formula = {}

    def mapear(valor, mapa, nombre):
        if valor is None:
            return None
        if valor not in mapa:
            raise ValueError(f"{nombre} ajeno o inexistente: {valor}")
        return mapa[valor]

    for tabla in _TABLAS:
        filas = _filas(conn, tabla, origen, 'src')
        if not filas:
            continue
        columnas = {r[1] for r in conn.execute(f"PRAGMA main.table_info({tabla})")}
        for fila in filas:
            d = {k: fila[k] for k in fila.keys() if k != 'id' and k in columnas}
            d['proyecto_id'] = destino
            if 'formula_id' in d:
                d['formula_id'] = mapear(d['formula_id'], map_formula, 'Fórmula')
            nuevo = _insertar(conn, tabla, d)
            if tabla == 'formulas':
                map_formula[fila['id']] = nuevo

    for fila in _asignaciones(conn, origen, 'src'):
        _insertar(conn, 'formula_subpresupuestos', {
            'formula_id': mapear(fila['formula_id'], map_formula, 'Fórmula'),
            'sub_presupuesto_id': mapear(fila['sub_presupuesto_id'], map_subppto, 'Subpresupuesto'),
        })
