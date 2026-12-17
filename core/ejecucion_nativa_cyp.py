# SPDX-License-Identifier: GPL-3.0-or-later
"""Consulta de ejecución histórica separada de las valorizaciones activas."""
from decimal import Decimal as D
import json
from core.lector_cyp import FormatoCYPInvalido
from core.importacion_obra_cyp import recuperar_archivo_obra_cyp,leer_preparacion

def tiene_historial_nativo(conn,proyecto_id):
    if not conn.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='proyectos_nativos_cyp'").fetchone():
        return False
    return conn.execute("SELECT 1 FROM proyectos_nativos_cyp WHERE proyecto_id=?",
                        (proyecto_id,)).fetchone() is not None

def consultar_ejecucion_nativa(conn,proyecto_id):
    """Instantánea original: nunca toma precios, nombres o cantidades vivos.

    El ordinal de cabecera no identifica necesariamente un periodo oficial.
    No se suma el acumulado histórico a las valorizaciones activas ni se
    calcula un líquido con porcentajes contractuales no contrastados.
    """
    if not tiene_historial_nativo(conn,proyecto_id):
        return None
    r=conn.execute("SELECT archivo_id,mapa_json FROM proyectos_nativos_cyp WHERE proyecto_id=?",
                   (proyecto_id,)).fetchone()
    p=recuperar_archivo_obra_cyp(conn,r[0])
    m=leer_preparacion(p)
    mapa=json.loads(r[1])
    partidas=[]
    for f in m["economia"]["partidas"]:
        k=f["medicion"]
        if not k:
            continue
        partidas.append(f)
    por_medicion={}
    for f in partidas:
        por_medicion.setdefault(f["medicion"],[]).append(f)
    filas=[]
    sin_asociar=[]
    for cert in m["certificados"]:
        k=cert["medicion"]
        c=m["conceptos"][cert["hijo"]]
        rutas=por_medicion.get(k,[])
        item=".".join(str(i).zfill(3) for i in rutas[0]["ruta"]) if len(rutas)==1 else None
        if item is None:
            sin_asociar.append(k)
        filas.append({"item":item,"codigo":bytes.fromhex(cert["hijo"])[2:].decode("cp1252",errors="replace"),
            "descripcion":bytes.fromhex(c["resumen"]).decode("cp1252",errors="replace"),
            "unidad":bytes.fromhex(c["unidad"]).decode("cp1252",errors="replace"),
            "medicion":k,"cantidad":cert["cantidad"],"precio":cert["precio"],
            "importe":cert["importe"]})
    acumulado=sum((D(x["importe"]) for x in filas),D(0))
    if acumulado!=D(m["acumulado_certificado"]):
        raise FormatoCYPInvalido("Acumulado archivado incoherente.")
    historial=[]
    for h in m.get("detalle_historial",[]):
        historial.append({k:h[k] for k in ("ordinal","acumulado","impuesto_pct")})
    if not historial:
        historial=[{"ordinal":n,"acumulado":v,"impuesto_pct":None}
                   for n,v in m.get("historial_declarado",[])]
    declarado=D(historial[-1]["acumulado"]) if historial else None
    return {"archivo_id":r[0],"huella_origen":p.huella_origen,
            "alcance":mapa.get("alcance","no_especificado"),
            "partidas":filas,"sin_asociar":sin_asociar,
            "acumulado":str(acumulado),"historial":historial,
            "diferencia":str(acumulado-declarado) if declarado is not None else None,
            "avisos":m["avisos"],"integrado_en_valorizaciones":False}
