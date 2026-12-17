# SPDX-License-Identifier: GPL-3.0-or-later
"""Archivo transaccional de obras históricas recuperadas.

El archivo de revisión no crea partidas editables ni certificaciones activas.
Conserva las fuentes exactas, incluidas zonas no indexadas, y un modelo
consultable independiente del redondeo de la aplicación.
"""
from dataclasses import dataclass, fields, is_dataclass
from decimal import Decimal as D
from collections.abc import Mapping
import gzip
import hashlib
import json
from core.lector_cyp import (leer_base_directa, leer_componentes_desde_dbd,
    FormatoCYPInvalido, MAX_DESCOMPRIMIDO, _descomprimir)
from core.conceptos_obra_cyp import reconstruir_obra
from core.economia_obra_cyp import conciliar_obra
from core.tablas_medicion_cyp import leer_tabla_medicion, auditar_tablas_medicion
from core.certificacion_historica_cyp import leer_medcer
from core.certificacion_medic_cyp import leer_medic_v3, leer_resumen_certificaciones
from core.certificacion_medic_v4_cyp import leer_medic_v4


def _jsonable(x):
    if is_dataclass(x):
        return {f.name:_jsonable(getattr(x,f.name)) for f in fields(x)}
    if isinstance(x,D):
        return str(x)
    if isinstance(x,bytes):
        return x.hex()
    if isinstance(x,Mapping):
        return {k.hex() if isinstance(k,bytes) else str(k):_jsonable(v) for k,v in x.items()}
    if isinstance(x,(tuple,list)):
        return [_jsonable(v) for v in x]
    return x


def _huella(partes):
    h=hashlib.sha256()
    for p in partes:
        h.update(len(p).to_bytes(8,"little"))
        h.update(p)
    return h.hexdigest()


@dataclass(frozen=True)
class PreparacionObraCYP:
    componentes: tuple[bytes,bytes,bytes]
    huella_origen: str
    modelo_gzip: bytes
    huella_modelo: str


def preparar_obra_cyp(dbd,idx,dat):
    """Vista previa inmutable sin escrituras. No requiere abrir la aplicación."""
    base=leer_base_directa(dbd,idx,dat,auditar_huecos=True)
    modelo=reconstruir_obra(base)
    eco=conciliar_obra(base)
    tablas={k:leer_tabla_medicion(r) for k,r in base.registros.items()
            if k.startswith((b"TBLMED",b"TBLME_"))}
    revision=auditar_tablas_medicion(base,decimales=eco["condiciones"].decimales_medicion)
    mediciones={}
    certificados=[]
    for k,(padre,hijo,i) in modelo["referencias_medicion"].items():
        r=base.registros[k]
        if k.startswith(b"MEDCER"):
            m=leer_medcer(r)
            puestos,precio,importe=m.cantidades,m.precio_certificado,m.importe
        elif bytes(r.principal[:4])==b"\xff\xff\x03\x00":
            m=leer_medic_v3(r)
            puestos,precio,importe=m.cantidades,m.precio,m.importe_acumulado
        elif bytes(r.principal[:4])==b"\xff\xff\x04\x00":
            m=leer_medic_v4(r)
            puestos,precio,importe=m.puestos,m.precio,m.importe
        else:
            raise FormatoCYPInvalido("Variante de medición no contrastada.")
        mediciones[k]=m
        if importe is not None:
            certificados.append({"medicion":k,"padre":padre,"hijo":hijo,
                "orden_relacion":i,"cantidad":puestos[-1].cantidad,
                "precio":precio,"importe":importe})
    acumulado=sum((x["importe"] for x in certificados),D(0))
    historial=[]
    detalle_historial=[]
    avisos=[]
    r=base.registros.get(b"DG_DATCERTIF")
    if r is not None:
        try:
            detalle_historial=leer_resumen_certificaciones(r)
            historial=[(x['ordinal'],x['acumulado']) for x in detalle_historial]
        except FormatoCYPInvalido:
            avisos.append("Cabecera de certificación preservada sin interpretación completa.")
    if base.huecos_no_indexados:
        avisos.append("La fuente contiene huecos no indexados.")
    if any(c["diferencia"] for c in eco["capitulos"]):
        avisos.append("Diferencias económicas en capítulos o raíz.")
    if revision["diferencias"] or revision["pendientes"]:
        avisos.append("Mediciones con diferencias o fórmulas pendientes.")
    if historial and acumulado!=historial[-1][1]:
        avisos.append("El acumulado calculado difiere del historial declarado.")
    partes=(dbd,idx,dat)
    huella=_huella(partes)
    datos=_jsonable({"version":1,"huella_origen":huella,"raiz":modelo["raiz"],
        "conceptos":modelo["conceptos"],"referencias_medicion":modelo["referencias_medicion"],
        "economia":eco,"tablas":tablas,"revision_mediciones":revision,
        "mediciones":mediciones,"certificados":certificados,
        "acumulado_certificado":acumulado,"historial_declarado":historial,
        "detalle_historial":detalle_historial,
        "avisos":avisos,"huecos_no_indexados":base.huecos_no_indexados,
        "version_indice":base.version_indice,"registros_fuente":len(base.registros),
        "importacion_autorizada":False})
    bruto=json.dumps(datos,ensure_ascii=True,separators=(",",":"),sort_keys=True).encode("utf-8")
    if len(bruto)>MAX_DESCOMPRIMIDO:
        raise FormatoCYPInvalido("Modelo de revisión superior al límite.")
    return PreparacionObraCYP(partes,huella,gzip.compress(bruto,mtime=0),
                              hashlib.sha256(bruto).hexdigest())


def preparar_archivo_obra_cyp(ruta):
    return preparar_obra_cyp(*leer_componentes_desde_dbd(ruta))


def leer_preparacion(p):
    if _huella(p.componentes)!=p.huella_origen:
        raise FormatoCYPInvalido("Huella de fuente incoherente.")
    bruto=_descomprimir(p.modelo_gzip,MAX_DESCOMPRIMIDO)
    if hashlib.sha256(bruto).hexdigest()!=p.huella_modelo:
        raise FormatoCYPInvalido("Huella del modelo incoherente.")
    datos=json.loads(bruto)
    if (datos.get("version")!=1 or datos.get("huella_origen")!=p.huella_origen
            or datos.get("importacion_autorizada") is not False):
        raise FormatoCYPInvalido("Modelo de revisión incoherente.")
    return datos


def guardar_archivo_obra_cyp(conn,p,*,confirmar=False):
    """Guarda el original y modelo juntos. Idempotente por huella y versión.

    Usa un savepoint para no confirmar ni deshacer cambios ajenos del llamante.
    Sin transacción exterior, la liberación confirma exclusivamente el archivo.
    """
    if confirmar is not True:
        raise FormatoCYPInvalido("Confirme el archivo de revisión.")
    leer_preparacion(p)
    conn.execute("SAVEPOINT archivar_obra_cyp")
    try:
        conn.execute("""CREATE TABLE IF NOT EXISTS archivos_obra_cyp (
            id INTEGER PRIMARY KEY,
            huella_origen TEXT NOT NULL, huella_modelo TEXT NOT NULL,
            dbd BLOB NOT NULL, idx BLOB NOT NULL, dat BLOB NOT NULL,
            modelo_gzip BLOB NOT NULL, creado TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
            UNIQUE(huella_origen,huella_modelo))""")
        fila=conn.execute("""SELECT id FROM archivos_obra_cyp
            WHERE huella_origen=? AND huella_modelo=?""",
            (p.huella_origen,p.huella_modelo)).fetchone()
        if fila is None:
            cur=conn.execute("""INSERT INTO archivos_obra_cyp
                (huella_origen,huella_modelo,dbd,idx,dat,modelo_gzip)
                VALUES (?,?,?,?,?,?)""",
                (p.huella_origen,p.huella_modelo,*p.componentes,p.modelo_gzip))
            archivo_id=cur.lastrowid
        else:
            archivo_id=fila[0]
        recuperado=recuperar_archivo_obra_cyp(conn,archivo_id)
        if recuperado!=p:
            raise FormatoCYPInvalido("El archivo persistido difiere del preparado.")
        conn.execute("RELEASE archivar_obra_cyp")
        return archivo_id
    except BaseException:
        conn.execute("ROLLBACK TO archivar_obra_cyp")
        conn.execute("RELEASE archivar_obra_cyp")
        raise


def recuperar_archivo_obra_cyp(conn,archivo_id):
    r=conn.execute("""SELECT dbd,idx,dat,huella_origen,modelo_gzip,huella_modelo
        FROM archivos_obra_cyp WHERE id=?""",(archivo_id,)).fetchone()
    if r is None:
        raise FormatoCYPInvalido("Archivo de revisión inexistente.")
    p=PreparacionObraCYP((r[0],r[1],r[2]),r[3],r[4],r[5])
    leer_preparacion(p)
    return p
