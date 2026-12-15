# SPDX-License-Identifier: GPL-3.0-or-later
"""Intercambio SQLite de los documentos de ejecución de un proyecto.

No confirma transacciones: el importador y el exportador son responsables
de confirmar o revertir la operación completa.
"""

_DOCUMENTOS = (
    ('valorizaciones', (('valorizacion_detalle', 'valorizacion_id'),)),
    ('parte_diario', (
        ('parte_diario_metrado', 'parte_id'),
        ('parte_diario_metrado_detalle', 'parte_id'),
        ('parte_diario_recurso', 'parte_id'),
    )),
    ('requerimientos', (('requerimiento_detalle', 'requerimiento_id'),)),
)
_DIRECTAS = ('curva_reprogramada', 'almacen_ingreso')


def _existe(conn, tabla, esquema='main'):
    return conn.execute(
        f"SELECT 1 FROM {esquema}.sqlite_master WHERE type='table' AND name=?",
        (tabla,)).fetchone() is not None


def _filas(conn, tabla, pid, esquema, padre=None, fk=None):
    if not _existe(conn, tabla, esquema):
        return []
    if padre is None:
        return conn.execute(
            f"SELECT * FROM {esquema}.{tabla} WHERE proyecto_id=? ORDER BY id",
            (pid,)).fetchall()
    if not _existe(conn, padre, esquema):
        raise ValueError(f"Falta la tabla de documentos {padre}")
    return conn.execute(
        f"SELECT t.* FROM {esquema}.{tabla} t "
        f"JOIN {esquema}.{padre} d ON d.id=t.{fk} "
        "WHERE d.proyecto_id=? ORDER BY t.id", (pid,)).fetchall()


def _insertar(conn, tabla, datos):
    cols = list(datos)
    return conn.execute(
        f"INSERT INTO {tabla} ({','.join(cols)}) "
        f"VALUES ({','.join('?' for _ in cols)})",
        tuple(datos[c] for c in cols)).lastrowid


def exportar_ejecucion(src, dst, pid):
    """Copia documentos, detalles y los recursos usados solo en ejecución."""
    recursos = set()

    def copiar(tabla, padre=None, fk=None):
        for r in _filas(src, tabla, pid, 'main', padre, fk):
            datos = dict(r)
            rid = datos.get('recurso_id')
            if rid is not None:
                recursos.add(rid)
            _insertar(dst, tabla, datos)

    for padre, hijos in _DOCUMENTOS:
        copiar(padre)
        for tabla, fk in hijos:
            copiar(tabla, padre, fk)
    for tabla in _DIRECTAS:
        copiar(tabla)
    for rid in sorted(recursos):
        r = src.execute("SELECT * FROM recursos WHERE id=?", (rid,)).fetchone()
        if r is None:
            raise ValueError(f"Recurso de ejecución inexistente: {rid}")
        if dst.execute("SELECT 1 FROM recursos WHERE id=?", (rid,)).fetchone() is None:
            _insertar(dst, 'recursos', dict(r))


def importar_ejecucion(conn, origen, destino, map_partida, map_recurso):
    """Traslada los documentos con todas sus referencias reasignadas.

    Las tablas que no existían en una versión antigua se omiten, no se
    omiten errores de inserción ni referencias de filas presentes.
    """
    from core.database import _siguiente_codigo_inei

    def comunes(tabla, fila):
        cols = {r[1] for r in conn.execute(f"PRAGMA main.table_info({tabla})")}
        if not cols:
            raise ValueError(f"Falta la tabla de destino {tabla}")
        return {k: fila[k] for k in fila.keys() if k != 'id' and k in cols}

    def recurso(rid):
        if rid is None:
            return None
        if rid in map_recurso:
            return map_recurso[rid]
        r = conn.execute("SELECT * FROM src.recursos WHERE id=?", (rid,)).fetchone()
        if r is None:
            raise ValueError(f"Recurso de ejecución inexistente: {rid}")
        datos = comunes('recursos', r)
        # Para un recurso que solo interviene en la ejecución, exigir
        # equivalencia de todos los atributos compartidos por ambos esquemas.
        condicion = ' AND '.join(f"{k} IS ?" for k in datos)
        usados = set(map_recurso.values())
        candidatos = conn.execute(
            f"SELECT id FROM recursos WHERE {condicion} ORDER BY id",
            tuple(datos.values())).fetchall()
        nuevo = next((f[0] for f in candidatos if f[0] not in usados), None)
        if nuevo is None:
            codigo = datos.get('codigo')
            if codigo and conn.execute(
                    "SELECT 1 FROM recursos WHERE codigo=?", (codigo,)).fetchone():
                datos['codigo'] = _siguiente_codigo_inei(
                    conn, datos.get('indice_inei') or codigo[:2] or '47')
            nuevo = _insertar(conn, 'recursos', datos)
        map_recurso[rid] = nuevo
        return nuevo

    def partida(pid):
        if pid not in map_partida:
            raise ValueError(f"Partida de ejecución ajena o inexistente: {pid}")
        return map_partida[pid]

    for padre, hijos in _DOCUMENTOS:
        documentos = {}
        for r in _filas(conn, padre, origen, 'src'):
            d = comunes(padre, r)
            d['proyecto_id'] = destino
            documentos[r['id']] = _insertar(conn, padre, d)
        for tabla, fk in hijos:
            for r in _filas(conn, tabla, origen, 'src', padre, fk):
                d = comunes(tabla, r)
                d[fk] = documentos[r[fk]]
                if 'partida_id' in d:
                    d['partida_id'] = partida(d['partida_id'])
                if 'recurso_id' in d:
                    d['recurso_id'] = recurso(d['recurso_id'])
                _insertar(conn, tabla, d)

    for tabla in (*_DIRECTAS, 'pie_presupuesto'):
        for r in _filas(conn, tabla, origen, 'src'):
            d = comunes(tabla, r)
            d['proyecto_id'] = destino
            if 'recurso_id' in d:
                d['recurso_id'] = recurso(d['recurso_id'])
            _insertar(conn, tabla, d)
