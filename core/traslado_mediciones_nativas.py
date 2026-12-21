# SPDX-License-Identifier: GPL-3.0-or-later
"""Transporte de planillas nativas en copias selectivas de proyectos SQLite.

Conserva las revisiones completas de los originales referenciados (incluidos
los grupos que no están activos), pero no activa planillas de otros proyectos.
El llamante posee la transacción y ya ha copiado partidas y filas materializadas.
"""
import json
from decimal import Decimal

from core.planilla_nativa_ole import _esquema, _filas_sql, leer_planilla_ole
from core.revision_mediciones_ole import (
    _sha, crear_revision_ole, leer_grupo_revision_ole, obtener_original_ole)


def _origen_revision(src, esquema, rid):
    r = src.execute(f'''SELECT sha256,original,precision
        FROM {esquema}.revisiones_mediciones_ole WHERE id=?''', (rid,)).fetchone()
    if r is None or _sha(r[1]) != r[0]:
        raise ValueError('Original de revisión ausente o alterado.')
    grupos = [tuple(g) for g in src.execute(f'''SELECT relacion,origen_json,actual_json,version
        FROM {esquema}.grupos_revision_mediciones_ole WHERE revision_id=? ORDER BY relacion''',
        (rid,))]
    if not grupos or any(type(g[3]) is not int or g[3] < 0 for g in grupos):
        raise ValueError('Grupos de revisión incoherentes.')
    return tuple(r), grupos


def _copiar_revision(src, dst, esquema, rid):
    (huella, original, precision), grupos = _origen_revision(src, esquema, rid)
    previa = None
    if dst.execute("""SELECT 1 FROM main.sqlite_master
                      WHERE type='table' AND name='revisiones_mediciones_ole'""").fetchone():
        previa = dst.execute('SELECT id FROM main.revisiones_mediciones_ole WHERE sha256=?',
                             (huella,)).fetchone()
    # El motor reconstruye la revisión a partir del binario y verifica su
    # procedencia cuando ya existe. No confiamos únicamente en el JSON.
    nueva = crear_revision_ole(dst, original, confirmar=True)
    rd, iniciales = _origen_revision(dst, 'main', nueva)
    if rd != (huella, original, precision):
        raise ValueError('Precisión o fuente de revisión diferente.')
    if [(g[0], g[1]) for g in grupos] != [(g[0], g[1]) for g in iniciales]:
        raise ValueError('Los grupos no coinciden con el original binario.')
    if previa is not None:
        if previa[0] != nueva or grupos != iniciales:
            raise ValueError('El mismo original tiene una revisión distinta en destino.')
    else:
        dst.executemany('''UPDATE main.grupos_revision_mediciones_ole
            SET actual_json=?,version=? WHERE revision_id=? AND relacion=?''',
            [(g[2], g[3], nueva, g[0]) for g in grupos])
    for relacion, _, _, _ in grupos:
        leer_grupo_revision_ole(dst, nueva, relacion)
    obtener_original_ole(dst, nueva)
    return nueva


def _comprobar_partida(conn, esquema, pid, actual):
    p = conn.execute(f'''SELECT metrado,es_titulo,es_subanalisis,metrado_redondeo
                          FROM {esquema}.partidas WHERE id=?''', (pid,)).fetchone()
    if (p is None or p[1] or p[2] or p[3] != 'fila'
            or Decimal(str(p[0])) != Decimal(actual['total'])):
        raise ValueError('Partida nativa incompatible con sus mediciones.')
    if conn.execute(f'SELECT 1 FROM {esquema}.acero_detalle WHERE partida_id=?',
                    (pid,)).fetchone():
        raise ValueError('Una partida nativa no puede tener detalle de acero.')
    filas = [tuple(r) for r in conn.execute(f'''SELECT id,orden,descripcion,
            n_estructuras,n_elementos,area,largo,ancho,alto,parcial
            FROM {esquema}.metrados_detalle WHERE partida_id=? ORDER BY orden,id''', (pid,))]
    if filas != _filas_sql(actual, [r[0] for r in filas]):
        raise ValueError('Filas materializadas de origen o destino incoherentes.')
    return [r[0] for r in filas]


def copiar_mediciones_nativas(src, dst, pid_origen, map_partida, *,
                             esquema='main', map_metrado=None):
    """Copia solo vínculos del proyecto y las revisiones de las que dependen.

    En una importación con ATTACH, src y dst son la misma conexión y el
    esquema origen es src. En exportación son conexiones independientes.
    No confirma la transacción ni modifica las revisiones existentes.
    """
    if esquema not in ('main', 'src'):
        raise ValueError('Esquema de traslado no válido.')
    if (src.execute(f"SELECT 1 FROM {esquema}.sqlite_master WHERE type='table' AND name='planillas_nativas_pzh'").fetchone()
        and src.execute(f'SELECT 1 FROM {esquema}.planillas_nativas_pzh n JOIN {esquema}.partidas p ON p.id=n.partida_id WHERE p.proyecto_id=?',(pid_origen,)).fetchone()):
        raise ValueError('Traslado selectivo PZH no implementado; conserve la base SQLite íntegra.')
    if (src.execute(f"SELECT 1 FROM {esquema}.sqlite_master WHERE type='table' AND name='planillas_historicas_bc3'").fetchone()
        and src.execute(f'SELECT 1 FROM {esquema}.planillas_historicas_bc3 n JOIN {esquema}.partidas p ON p.id=n.partida_id WHERE p.proyecto_id=?',(pid_origen,)).fetchone()):
        raise ValueError('Traslado selectivo BC3 histórico no implementado; conserve la base SQLite íntegra.')
    if not src.execute(f'''SELECT 1 FROM {esquema}.sqlite_master
        WHERE type='table' AND name='planillas_nativas_ole' ''').fetchone():
        return 0
    filas = src.execute(f'''SELECT n.partida_id,n.revision_id,n.relacion,
        n.version_origen,n.version,n.precision,n.origen_json,n.actual_json,n.en_edicion
        FROM {esquema}.planillas_nativas_ole n
        JOIN {esquema}.partidas p ON p.id=n.partida_id
        WHERE p.proyecto_id=? ORDER BY n.partida_id''', (pid_origen,)).fetchall()
    if not filas:
        return 0
    revisiones = {}
    _esquema(dst)
    for r in filas:
        pid, rid, relacion, vo, v, prec, origen, actual, edicion = tuple(r)
        if (edicion != 0 or type(v) is not int or v < 0 or type(vo) is not int or vo < 0
                or pid not in map_partida):
            raise ValueError('Planilla en edición, versión o vínculo inválido.')
        if rid not in revisiones:
            revisiones[rid] = _copiar_revision(src, dst, esquema, rid)
        nueva_revision = revisiones[rid]
        g = leer_grupo_revision_ole(dst, nueva_revision, relacion)
        activada = json.loads(origen)
        a = json.loads(actual)
        if (activada['origen'] != g['origen'] or activada['precision'] != prec
                or prec != g['precision'] or vo != activada['version']
                or vo > g['version'] or (vo == g['version'] and activada['actual'] != g['actual'])
                or g['origen']['variante_parametrica']):
            raise ValueError('Instantánea de activación incoherente con la revisión.')
        ids_src = _comprobar_partida(src, esquema, pid, a)
        pid_dst = map_partida[pid]
        ids_dst = _comprobar_partida(dst, 'main', pid_dst, a)
        ids_esperados = ids_src if map_metrado is None else [map_metrado.get(i) for i in ids_src]
        if ids_esperados != ids_dst:
            raise ValueError('El remapeo de filas de medición no coincide.')
        dst.execute('''INSERT INTO main.planillas_nativas_ole
            (partida_id,revision_id,relacion,version_origen,version,precision,
             origen_json,actual_json,en_edicion) VALUES (?,?,?,?,?,?,?,?,0)''',
            (pid_dst,nueva_revision,relacion,vo,v,prec,origen,actual))
        final = leer_planilla_ole(dst,pid_dst)
        if final['ids'] != ids_dst or final['actual'] != a:
            raise ValueError('Planilla trasladada incoherente.')
    return len(filas)
