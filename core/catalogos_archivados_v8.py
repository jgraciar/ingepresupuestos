# SPDX-License-Identifier: GPL-3.0-or-later
"""Consulta y aprovechamiento de los catálogos nativos V8 archivados.

Los conceptos simples con precio se incorporan a demanda, sin inundar el
catálogo general ni transformar agrupaciones sin precio en recursos.
"""
from contextlib import closing
from decimal import Decimal as D
import gzip
import io
import json
from core.lector_cyp import FormatoCYPInvalido

_MAX_MODELO=256*1024*1024


def _existe(conn):
    return conn.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND "
                        "name='importaciones_nativas_v8'").fetchone() is not None


def listar_catalogos_v8():
    from core.database import get_db
    with closing(get_db()) as conn:
        if not _existe(conn):
            return []
        return [dict(r) for r in conn.execute(
            "SELECT id,raiz,sha256_origen,modo_precio,creado "
            "FROM importaciones_nativas_v8 ORDER BY id DESC")]


def _leer(conn,id_importacion):
    if not _existe(conn):
        raise FormatoCYPInvalido("No hay catálogos nativos archivados.")
    fila=conn.execute("SELECT * FROM importaciones_nativas_v8 WHERE id=?",
                      (id_importacion,)).fetchone()
    if fila is None:
        raise FormatoCYPInvalido("Catálogo archivado inexistente.")
    with gzip.GzipFile(fileobj=io.BytesIO(fila["modelo_gzip"])) as f:
        contenido=f.read(_MAX_MODELO+1)
    if len(contenido)>_MAX_MODELO:
        raise FormatoCYPInvalido("Modelo archivado superior al límite.")
    modelo=json.loads(contenido)
    if modelo["sha256_origen"]!=fila["sha256_origen"]:
        raise FormatoCYPInvalido("Huella de origen incoherente.")
    return modelo,json.loads(fila["mapa_cu_json"]),fila


def cargar_catalogo_v8(id_importacion):
    from core.database import get_db
    with closing(get_db()) as conn:
        modelo,mapa,_=_leer(conn,id_importacion)
    return modelo,mapa


def buscar_conceptos_v8(modelo,mapa, *, texto="",solo_con_precio=False,
                        inicio=0,limite=100):
    if type(inicio) is not int or inicio<0 or type(limite) is not int or not 1<=limite<=500:
        raise FormatoCYPInvalido("Paginación no válida.")
    q=texto.strip().casefold()
    coincidencias=[]
    palabras=set()
    if q:
        from base64 import b64decode
        palabras={p["codigo"] for p in modelo.get("palabras_clave",[])
                  if q in b64decode(p["palabra_base64"]).decode("cp1252").casefold()}
    for codigo,c in modelo["conceptos"].items():
        if solo_con_precio and c["precio"] is None:
            continue
        if q and q not in codigo.casefold() and q not in c["resumen"].casefold() and codigo not in palabras:
            continue
        coincidencias.append(codigo)
    coincidencias.sort()
    filas=[]
    for codigo in coincidencias[inicio:inicio+limite]:
        c=modelo["conceptos"][codigo]
        filas.append({"codigo":codigo,"resumen":c["resumen"],"unidad":c["unidad"],
                      "precio":c["precio"],"tipo":c["tipo"],"estado":c["estado"],
                      "cu_id":mapa.get(codigo,[None])[0]})
    return {"total":len(coincidencias),"filas":filas}


def exportar_catalogo_archivado_v8(id_importacion,destino):
    from core.database import get_db
    with closing(get_db()) as conn:
        modelo,mapa,fila=_leer(conn,id_importacion)
        revision=json.loads(fila["revision_json"])
    with open(destino,"x",encoding="utf-8") as f:
        json.dump({"modelo":modelo,"revision":revision,"mapa_cu":mapa},f,
                  ensure_ascii=False,separators=(",",":"))


def incorporar_simple_v8(id_importacion,codigo,*,confirmar=False):
    """Crea un recurso o un CU de precio directo, con identidad de origen.

    La operación es idempotente por importación/código. No modifica recursos
    existentes por coincidencia de nombre ni inventa descomposiciones.
    """
    from core.database import get_db,_rn,get_decimales_ppto
    from core.bc3_importer import _unidad_insumo
    if confirmar is not True:
        raise FormatoCYPInvalido("Confirme la incorporación del concepto.")
    with closing(get_db()) as conn:
        try:
            modelo,mapa,fila=_leer(conn,id_importacion)
            c=modelo["conceptos"].get(codigo)
            if (not c or c["estado"]!="precio" or c["precio"] is None
                    or c["tipo"] not in (5,6,7,8) or codigo in mapa
                    or any(r["padre"]==codigo for r in modelo["relaciones_ordenadas"])):
                raise FormatoCYPInvalido("Concepto no incorporable como precio simple.")
            precio=D(c["precio"])
            if not precio.is_finite() or abs(precio)>D("1e15"):
                raise FormatoCYPInvalido("Precio fuera de alcance.")
            conn.execute("BEGIN IMMEDIATE")
            conn.execute("""CREATE TABLE IF NOT EXISTS conceptos_simples_v8 (
                importacion_id INTEGER NOT NULL REFERENCES importaciones_nativas_v8(id)
                    ON DELETE CASCADE,
                codigo TEXT NOT NULL, destino TEXT NOT NULL, destino_id INTEGER NOT NULL,
                PRIMARY KEY(importacion_id,codigo))""")
            previo=conn.execute("SELECT destino,destino_id FROM conceptos_simples_v8 "
                                "WHERE importacion_id=? AND codigo=?",
                                (id_importacion,codigo)).fetchone()
            if previo:
                tabla="recursos" if previo[0]=="recurso" else "biblioteca_cu"
                if conn.execute("SELECT 1 FROM "+tabla+" WHERE id=?",(previo[1],)).fetchone():
                    conn.commit()
                    return {"destino":previo[0],"id":previo[1],"existente":True}
                conn.execute("DELETE FROM conceptos_simples_v8 WHERE importacion_id=? AND codigo=?",
                             (id_importacion,codigo))
            resumen=c["resumen"].strip() or codigo
            unidad=c["unidad"].strip()
            if c["tipo"]==5:
                # Precio unitario directo: no hay líneas en el original.
                # La biblioteca admite un CU sin ACU y conserva su precio
                # cuando se inserta como nueva partida.
                coste=_rn(float(precio),get_decimales_ppto())
                texto=modelo["textos_base64"].get(codigo)
                from base64 import b64decode
                desc=b64decode(texto).decode("cp1252") if texto else ""
                cur=conn.execute("""INSERT INTO biblioteca_cu
                    (descripcion,unidad,rendimiento,costo_unitario,grupo,especificaciones,usos)
                    VALUES (?,?,0,?,?,?,0)""",
                    (resumen,unidad,coste,fila["raiz"],desc))
                destino="cu"
            else:
                tipo={6:"MO",7:"EQ",8:"MAT"}[c["tipo"]]
                prefijo={6:"01",7:"03",8:"02"}[c["tipo"]]
                unidad=_unidad_insumo(unidad)
                igual=conn.execute("SELECT id FROM recursos WHERE tipo=? AND descripcion=? "
                                   "AND unidad=? AND precio=? ORDER BY id LIMIT 1",
                                   (tipo,resumen,unidad,float(precio))).fetchone()
                if igual:
                    conn.execute("INSERT INTO conceptos_simples_v8 VALUES (?,?,?,?)",
                                 (id_importacion,codigo,"recurso",igual[0]))
                    conn.commit()
                    return {"destino":"recurso","id":igual[0],"existente":True,
                            "precio_original":str(precio)}
                n=conn.execute("SELECT MAX(CAST(SUBSTR(codigo,3) AS INTEGER)) "
                               "FROM recursos WHERE SUBSTR(codigo,1,2)=? AND LENGTH(codigo)=7",
                               (prefijo,)).fetchone()[0] or 0
                if n>=99999:
                    raise FormatoCYPInvalido("Numeración de recursos agotada.")
                interno=f"{prefijo}{n+1:05d}"
                cur=conn.execute("""INSERT INTO recursos
                    (codigo,descripcion,tipo,unidad,precio,indice_inei)
                    VALUES (?,?,?,?,?,'')""",
                    (interno,resumen,tipo,unidad,float(precio)))
                destino="recurso"
            id_destino=cur.lastrowid
            conn.execute("INSERT INTO conceptos_simples_v8 VALUES (?,?,?,?)",
                         (id_importacion,codigo,destino,id_destino))
            conn.commit()
            return {"destino":destino,"id":id_destino,"existente":False,
                    "precio_original":str(precio)}
        except BaseException:
            conn.rollback()
            raise
