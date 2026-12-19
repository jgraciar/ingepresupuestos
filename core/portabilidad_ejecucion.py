# SPDX-License-Identifier: GPL-3.0-or-later
"""Copia fiel de los datos de ejecución de un proyecto entre bases SQLite.

No invoca las acciones de cierre o sincronización: ello modificaría el
histórico. Los identificadores locales se reasignan por correspondencia
explícita. Las tablas ausentes de versiones antiguas se omiten, no se
fabrican metrajes, recursos o precios que no existan en origen.
"""
import hashlib


def verificar_certificacion_archivada(contenido, huella):
    """La API del complemento firma el JSON UTF-8 exacto."""
    if not isinstance(contenido,str) or hashlib.sha256(contenido.encode('utf-8')).hexdigest()!=huella:
        raise ValueError('Certificación de complemento archivada alterada o incompleta.')


# Orden topológico de cabeceras y líneas. Los ID de cada cabecera son locales.
_CABECERAS = ('valorizaciones', 'parte_diario', 'requerimientos')
_HIJAS = (
    ('valorizacion_detalle', 'valorizaciones', 'valorizacion_id', True, False),
    ('nativa_ic_evidencias_economicas', 'valorizaciones', 'valorizacion_id', False, False),
    ('parte_diario_metrado', 'parte_diario', 'parte_id', True, False),
    ('parte_diario_metrado_detalle', 'parte_diario', 'parte_id', True, False),
    ('parte_diario_recurso', 'parte_diario', 'parte_id', False, True),
    ('requerimiento_detalle', 'requerimientos', 'requerimiento_id', False, True),
)
_DIRECTAS = (('almacen_ingreso', True), ('curva_reprogramada', False))


def _esquema(esquema):
    if esquema not in ('main', 'src'):
        raise ValueError('Esquema de ejecución no admitido.')
    return esquema


def _existe(conn, tabla, esquema):
    return conn.execute(
        f"SELECT 1 FROM {esquema}.sqlite_master WHERE type='table' AND name=?",
        (tabla,)).fetchone() is not None


def _filas(conn, tabla, pid, esquema, cabecera=None, fk=None):
    if not _existe(conn, tabla, esquema):
        return []
    if cabecera is not None:
        if not _existe(conn, cabecera, esquema):
            raise ValueError(f'La tabla {tabla} carece de su cabecera {cabecera}.')
        sql = (f"SELECT t.* FROM {esquema}.{tabla} t JOIN {esquema}.{cabecera} c "
               f"ON c.id=t.{fk} WHERE c.proyecto_id=? ORDER BY t.id")
    else:
        sql = f"SELECT * FROM {esquema}.{tabla} WHERE proyecto_id=? ORDER BY id"
    return conn.execute(sql, (pid,)).fetchall()


def recursos_de_ejecucion(conn, pid, *, esquema='main'):
    """Incluye recursos históricos sin ACU y de almacenaje/requerimientos."""
    es = _esquema(esquema)
    ids = set()
    for t, cab, fk, _, recurso in _HIJAS:
        if recurso:
            ids.update(r['recurso_id'] for r in _filas(conn,t,pid,es,cab,fk)
                       if r['recurso_id'] is not None)
    for t, recurso in _DIRECTAS:
        if recurso:
            ids.update(r['recurso_id'] for r in _filas(conn,t,pid,es)
                       if r['recurso_id'] is not None)
    return ids


def copiar_ejecucion(conn_src, conn_dst, pid_src, pid_dst, *, map_partida,
                    map_recurso, esquema='main', conservar_ids=False):
    """Copia cabeceras, detalles, planillas diarias y recursos de ejecución.

    Las transacciones pertenecen al llamador. Se rechazan vínculos ajenos
    al proyecto y precios de cierre ausentes para importes no nulos, en
    lugar de convertirlos silenciosamente en relaciones vigentes.
    """
    es = _esquema(esquema)
    mapas = {}
    cuenta = {}

    def id_mapeado(mapa, antiguo, nombre, *, opcional=False):
        if antiguo is None and opcional:
            return None
        if antiguo not in mapa:
            raise ValueError(f'Referencia de ejecución sin correspondencia: {nombre}.')
        return mapa[antiguo]

    def insertar(tabla, fila, cambios):
        datos = dict(fila)
        anterior = datos['id']
        if not conservar_ids:
            del datos['id']
        datos.update(cambios)
        # Una versión receptora que no entiende un campo no puede prometer
        # conservarlo. La fila entera se valida antes de confirmar la copia.
        columnas = {r[1] for r in conn_dst.execute(f'PRAGMA table_info({tabla})')}
        if not set(datos) <= columnas:
            raise ValueError(f'Esquema de ejecución no compatible: {tabla}.')
        cur = conn_dst.execute(
            f"INSERT INTO {tabla} ({','.join(datos)}) VALUES ({','.join('?' for _ in datos)})",
            tuple(datos.values()))
        nuevo = anterior if conservar_ids else cur.lastrowid
        real = conn_dst.execute(
            f"SELECT {','.join(datos)} FROM {tabla} WHERE id=?", (nuevo,)).fetchone()
        if real is None or tuple(real) != tuple(datos.values()):
            raise ValueError(f'La copia de ejecución difiere del original: {tabla}.')
        cuenta[tabla] = cuenta.get(tabla,0)+1
        return nuevo

    cerradas = set()
    for tabla in _CABECERAS:
        mapa = mapas[tabla] = {}
        for r in _filas(conn_src,tabla,pid_src,es):
            mapa[r['id']] = insertar(tabla,r,{'proyecto_id':pid_dst})
            if tabla == 'valorizaciones' and r['estado'] == 'cerrada':
                cerradas.add(r['id'])
    for tabla, cab, fk, partida, recurso in _HIJAS:
        for r in _filas(conn_src,tabla,pid_src,es,cab,fk):
            cambios = {fk:id_mapeado(mapas[cab],r[fk],fk)}
            if partida:
                cambios['partida_id'] = id_mapeado(map_partida,r['partida_id'],'partida_id')
            if recurso:
                cambios['recurso_id'] = id_mapeado(map_recurso,r['recurso_id'],'recurso_id',opcional=True)
            if (tabla == 'valorizacion_detalle' and r[fk] in cerradas
                    and r['metrado_periodo'] and ('pu_cerrado' not in r.keys() or r['pu_cerrado'] is None)):
                raise ValueError('Valorización cerrada sin precio histórico: no se puede reconstruir el precio de cierre.')
            insertar(tabla,r,cambios)
    for tabla, recurso in _DIRECTAS:
        for r in _filas(conn_src,tabla,pid_src,es):
            cambios = {'proyecto_id':pid_dst}
            if recurso:
                cambios['recurso_id'] = id_mapeado(map_recurso,r['recurso_id'],'recurso_id',opcional=True)
            insertar(tabla,r,cambios)
    return cuenta
