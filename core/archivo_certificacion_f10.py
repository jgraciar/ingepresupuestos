# SPDX-License-Identifier: GPL-3.0-or-later
"""Archivo de revisión de certificaciones 10/2, no periodos activos.
Conserva el binario exacto y los registros interpretados, sin corregirlos.
"""
from dataclasses import dataclass, fields, is_dataclass
from decimal import Decimal
import hashlib
import json
from core.certificacion_moderna_f10 import leer_fechas_f10, leer_relaciones_fase_f10
from core.campos_conceptos_modernos import leer_campos_conceptos
from core.acumulados_mediciones_modernas import leer_acumulados_modernos
from core.auditoria_certificacion_f10 import auditar_fases

_MAX_MODELO = 64 * 1024 * 1024


@dataclass(frozen=True)
class ArchivoCertificacionF10:
    original: bytes
    sha256: str
    modelo_json: bytes
    modelo_sha256: str


def _sha(b):
    return hashlib.sha256(b).hexdigest()


def _codificar(x):
    if is_dataclass(x):
        return {f.name: getattr(x, f.name) for f in fields(x)}
    if isinstance(x, bytes):
        return {'hex': x.hex()}
    if isinstance(x, Decimal):
        return {'decimal': str(x)}
    raise TypeError('Tipo de archivo no previsto.')


def preparar_archivo_f10(datos):
    fechas = leer_fechas_f10(datos)
    relaciones = leer_relaciones_fase_f10(datos)
    conceptos = leer_campos_conceptos(datos)
    mediciones = leer_acumulados_modernos(datos)
    auditoria = auditar_fases(fechas, relaciones, conceptos, mediciones)
    h = _sha(datos)
    modelo = json.dumps({'version': 1, 'formato': '10/2', 'sha256': h,
        'fechas': fechas, 'relaciones_fase': relaciones, 'mediciones': mediciones,
        'auditoria': auditoria, 'importacion_autorizada': False},
        default=_codificar, ensure_ascii=True, sort_keys=True,
        separators=(',', ':'), allow_nan=False).encode('ascii')
    if len(modelo) > _MAX_MODELO:
        raise ValueError('Modelo de certificación superior al límite.')
    return ArchivoCertificacionF10(datos, h, modelo, _sha(modelo))


def preparar_archivo_f10_ampliado(datos, *, raiz):
    """Version 2: raíz explícita y calendario de ambas revisiones 10/0 y 10/2.

    Conserva también calendarios heredados que no tienen relaciones para
    la raíz seleccionada. No crea una certificación a partir de esos campos.
    """
    from core.indice_conceptos_moderno import leer_indice_conceptos
    ind=leer_indice_conceptos(datos)
    if (ind.familia,ind.revision) not in ((10,0),(10,2)) or not isinstance(raiz,bytes) or not raiz:
        raise ValueError('Raíz o variante de fases no contrastada.')
    conceptos=leer_campos_conceptos(datos)
    if sum(c.codigo==raiz and c.clase is None for c in conceptos)!=1:
        raise ValueError('Raíz de presupuesto no contrastada.')
    fechas=leer_fechas_f10(datos,ampliar_f10=True)
    relaciones=leer_relaciones_fase_f10(datos,ampliar_f10=True)
    mediciones=leer_acumulados_modernos(datos)
    audit=auditar_fases(fechas,relaciones,conceptos,mediciones,raiz=(b'###',raiz))
    incidencias=[]
    if audit.total_raiz!=audit.acumulado_concepto_raiz:
        incidencias.append('suma_fases_distinta_acumulado_raiz')
    if any(f.importe_calendario is not None and f.importe_raiz is None for f in audit.fases):
        incidencias.append('calendario_sin_importe_de_raiz')
    h=_sha(datos)
    modelo=json.dumps({'version':2,'formato':f'10/{ind.revision}','raiz':raiz.hex(),'sha256':h,
        'fechas':fechas,'relaciones_fase':relaciones,'mediciones':mediciones,
        'auditoria':audit,'incidencias_globales':incidencias,'importacion_autorizada':False},
        default=_codificar,ensure_ascii=True,sort_keys=True,separators=(',',':'),allow_nan=False).encode('ascii')
    if len(modelo)>_MAX_MODELO:raise ValueError('Modelo de certificación superior al límite.')
    return ArchivoCertificacionF10(datos,h,modelo,_sha(modelo))


def leer_archivo_f10(p):
    if (not isinstance(p.original, bytes) or not isinstance(p.modelo_json, bytes)
            or len(p.modelo_json) > _MAX_MODELO or _sha(p.original) != p.sha256
            or _sha(p.modelo_json) != p.modelo_sha256):
        raise ValueError('Archivo de certificación alterado.')
    m = json.loads(p.modelo_json)
    if (not isinstance(m, dict) or (m.get('version'),m.get('formato')) not in ((1,'10/2'),(2,'10/0'),(2,'10/2'))
            or m.get('sha256') != p.sha256 or m.get('importacion_autorizada') is not False):
        raise ValueError('Modelo de certificación incoherente.')
    if m['version']==2:
        try:
            if not isinstance(m.get('raiz'),str) or not bytes.fromhex(m['raiz']) or len(bytes.fromhex(m['raiz']))>18:
                raise ValueError
        except ValueError as e:raise ValueError('Raíz de archivo incoherente.') from e
    return m


def archivar_certificacion_f10(conn, p, *, confirmar=False):
    if confirmar is not True:
        raise ValueError('Confirme el archivo de revisión.')
    m=leer_archivo_f10(p)
    reconstruido=(preparar_archivo_f10(p.original) if m['version']==1 else
                   preparar_archivo_f10_ampliado(p.original,raiz=bytes.fromhex(m['raiz'])))
    if reconstruido != p:
        raise ValueError('Modelo de certificación no reproducible.')
    conn.execute('SAVEPOINT archivar_certificacion_f10')
    try:
        conn.execute('''CREATE TABLE IF NOT EXISTS archivos_certificacion_f10 (
            id INTEGER PRIMARY KEY, original BLOB NOT NULL, sha256 TEXT NOT NULL,
            modelo_json BLOB NOT NULL, modelo_sha256 TEXT NOT NULL,
            UNIQUE(sha256, modelo_sha256))''')
        conn.execute('''INSERT OR IGNORE INTO archivos_certificacion_f10
            (original,sha256,modelo_json,modelo_sha256) VALUES (?,?,?,?)''',
            (p.original,p.sha256,p.modelo_json,p.modelo_sha256))
        i = conn.execute('''SELECT id FROM archivos_certificacion_f10
            WHERE sha256=? AND modelo_sha256=?''',(p.sha256,p.modelo_sha256)).fetchone()[0]
        if recuperar_certificacion_f10(conn,i) != p:
            raise ValueError('Archivo persistido incoherente.')
        conn.execute('RELEASE archivar_certificacion_f10')
        return i
    except BaseException:
        conn.execute('ROLLBACK TO archivar_certificacion_f10')
        conn.execute('RELEASE archivar_certificacion_f10')
        raise


def recuperar_certificacion_f10(conn, i):
    r = conn.execute('''SELECT original,sha256,modelo_json,modelo_sha256
        FROM archivos_certificacion_f10 WHERE id=?''',(i,)).fetchone()
    if r is None:
        raise ValueError('Archivo de certificación inexistente.')
    p = ArchivoCertificacionF10(*r)
    leer_archivo_f10(p)
    return p
