# SPDX-License-Identifier: GPL-3.0-or-later
"""Preparación inmutable de la información de obra PZH contrastada.

El modelo contiene precios, mediciones y certificaciones. Aún no representa
la jerarquía completa de capítulos ni los análisis de precios del formato:
no se autoriza convertirlo en un presupuesto editable.
"""
from dataclasses import dataclass
import gzip
import hashlib
import json
from core.lector_cyp import FormatoCYPInvalido, MAX_DESCOMPRIMIDO, _descomprimir
from core.importacion_obra_cyp import _jsonable
from core.mediciones_pzh import leer_mediciones_pzh, leer_certificaciones_pzh
from core.importes_certificados_pzh import leer_precios_pzh, resumir_certificaciones

@dataclass(frozen=True)
class PreparacionPZH:
    original: bytes
    sha256: str
    modelo_gzip: bytes
    modelo_sha256: str
    decimales_parcial: int | None

def preparar_pzh(datos,*,decimales_parcial=None):
    precios=leer_precios_pzh(datos)
    mediciones=leer_mediciones_pzh(datos)
    certificaciones=leer_certificaciones_pzh(datos)
    resumen=resumir_certificaciones(certificaciones,precios,
                                    decimales_parcial=decimales_parcial)
    for m in (*mediciones,*certificaciones):
        if m.padre not in precios or m.hijo not in precios:
            raise FormatoCYPInvalido("Relación de medición con concepto ausente.")
    h=hashlib.sha256(datos).hexdigest()
    modelo=_jsonable({"version":1,"sha256":h,"precios":precios,
        "mediciones":mediciones,"certificaciones":certificaciones,
        "resumen_certificaciones":resumen,"decimales_parcial":decimales_parcial,
        "importacion_autorizada":False})
    bruto=json.dumps(modelo,sort_keys=True,separators=(",",":"),ensure_ascii=True).encode()
    if len(bruto)>MAX_DESCOMPRIMIDO:
        raise FormatoCYPInvalido("Modelo PZH superior al límite.")
    return PreparacionPZH(datos,h,gzip.compress(bruto,mtime=0),
                           hashlib.sha256(bruto).hexdigest(),decimales_parcial)

def leer_preparacion_pzh(p):
    bruto=_descomprimir(p.modelo_gzip,MAX_DESCOMPRIMIDO)
    if (hashlib.sha256(p.original).hexdigest()!=p.sha256
            or hashlib.sha256(bruto).hexdigest()!=p.modelo_sha256):
        raise FormatoCYPInvalido("Archivo PZH alterado.")
    m=json.loads(bruto)
    if (m.get("version")!=1 or m.get("sha256")!=p.sha256
            or m.get("decimales_parcial")!=p.decimales_parcial
            or m.get("importacion_autorizada") is not False):
        raise FormatoCYPInvalido("Modelo PZH incoherente.")
    return m

def archivar_pzh(conn,p,*,confirmar=False):
    if confirmar is not True:
        raise FormatoCYPInvalido("Confirme el archivo de revisión PZH.")
    leer_preparacion_pzh(p)
    if preparar_pzh(p.original,decimales_parcial=p.decimales_parcial)!=p:
        raise FormatoCYPInvalido("Modelo PZH no reproducible.")
    conn.execute("SAVEPOINT archivar_pzh")
    try:
        conn.execute("""CREATE TABLE IF NOT EXISTS archivos_obra_pzh (
            id INTEGER PRIMARY KEY,
            original BLOB NOT NULL,
            sha256 TEXT NOT NULL,
            modelo_gzip BLOB NOT NULL,
            modelo_sha256 TEXT NOT NULL,
            decimales_parcial INTEGER,
            UNIQUE(sha256,modelo_sha256))""")
        conn.execute("""INSERT OR IGNORE INTO archivos_obra_pzh
            (original,sha256,modelo_gzip,modelo_sha256,decimales_parcial)
            VALUES (?,?,?,?,?)""",(p.original,p.sha256,p.modelo_gzip,
                                    p.modelo_sha256,p.decimales_parcial))
        i=conn.execute("SELECT id FROM archivos_obra_pzh WHERE sha256=? AND modelo_sha256=?",
                       (p.sha256,p.modelo_sha256)).fetchone()[0]
        if recuperar_pzh(conn,i)!=p:
            raise FormatoCYPInvalido("Archivo PZH persistido incoherente.")
        conn.execute("RELEASE archivar_pzh")
        return i
    except BaseException:
        conn.execute("ROLLBACK TO archivar_pzh")
        conn.execute("RELEASE archivar_pzh")
        raise

def recuperar_pzh(conn,i):
    r=conn.execute("""SELECT original,sha256,modelo_gzip,modelo_sha256,decimales_parcial
                     FROM archivos_obra_pzh WHERE id=?""",(i,)).fetchone()
    if r is None:
        raise FormatoCYPInvalido("Archivo PZH inexistente.")
    p=PreparacionPZH(*r)
    leer_preparacion_pzh(p)
    return p
