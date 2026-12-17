# SPDX-License-Identifier: GPL-3.0-or-later
"""Saldo inicial de ejecución confirmado, independiente de períodos vivos."""
from datetime import date
from decimal import Decimal as D
import hashlib
import json
from core.lector_cyp import FormatoCYPInvalido
from core.ejecucion_nativa_cyp import consultar_ejecucion_nativa

def _fecha(s):
    try:
        if not isinstance(s,str) or date.fromisoformat(s).isoformat()!=s:
            raise ValueError()
    except (ValueError,TypeError):
        raise FormatoCYPInvalido("Fecha de corte o período no válida.") from None
    return s

def _serial(d):
    return json.dumps(d,sort_keys=True,separators=(",",":"),ensure_ascii=True)

def _huella(s):
    return hashlib.sha256(s.encode("utf-8")).hexdigest()

def leer_saldo_inicial(conn,proyecto_id):
    if not conn.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='saldos_iniciales_cyp'").fetchone():
        return None
    r=conn.execute("SELECT contenido,huella FROM saldos_iniciales_cyp WHERE proyecto_id=?",
                   (proyecto_id,)).fetchone()
    if r is None:
        return None
    if _huella(r[0])!=r[1]:
        raise FormatoCYPInvalido("Saldo inicial alterado.")
    d=json.loads(r[0])
    if d["proyecto_id"]!=proyecto_id:
        raise FormatoCYPInvalido("Saldo inicial de otro proyecto.")
    _fecha(d["fecha_corte"])
    ids={f[0] for f in conn.execute(
        "SELECT id FROM partidas_ppto WHERE proyecto_id=? AND es_titulo=0",(proyecto_id,))}
    if any(int(k) not in ids for k in d["partidas"]):
        raise FormatoCYPInvalido("Una partida certificada ya no existe en el presupuesto.")
    if sum((D(x["importe"]) for x in d["partidas"].values()),D(0))!=D(d["acumulado"]):
        raise FormatoCYPInvalido("Saldo inicial incoherente.")
    return d

def activar_saldo_inicial(conn,proyecto_id,*,fecha_corte,ultima_certificacion,confirmar=False):
    """Sólo antes de nuevos períodos y con acumulado conciliado.
    Fecha y número se confirman documentalmente, no se infieren del ordinal.
    """
    if confirmar is not True:
        raise FormatoCYPInvalido("Confirme el saldo histórico y la fecha de corte.")
    _fecha(fecha_corte)
    if type(ultima_certificacion) is not int or not 1<=ultima_certificacion<=1000000:
        raise FormatoCYPInvalido("Número de última certificación no válido.")
    conn.execute("SAVEPOINT activar_saldo_cyp")
    try:
        if leer_saldo_inicial(conn,proyecto_id) is not None:
            raise FormatoCYPInvalido("Ya existe un saldo inicial confirmado.")
        if conn.execute("SELECT 1 FROM valorizaciones WHERE proyecto_id=?",(proyecto_id,)).fetchone():
            raise FormatoCYPInvalido("Ya existen valorizaciones activas: no se puede añadir un saldo inicial.")
        datos=consultar_ejecucion_nativa(conn,proyecto_id)
        if (not datos or not datos["partidas"] or datos["sin_asociar"]
                or datos["diferencia"] is None or D(datos["diferencia"])!=0):
            raise FormatoCYPInvalido("El acumulado histórico no está íntegramente conciliado.")
        if datos["alcance"]!="presupuesto_indexado":
            raise FormatoCYPInvalido("La recuperación parcial no autoriza activar el saldo histórico.")
        r=conn.execute("SELECT mapa_json FROM proyectos_nativos_cyp WHERE proyecto_id=?",(proyecto_id,)).fetchone()
        mapa=json.loads(r[0])["partidas"]
        partes={}
        for f in datos["partidas"]:
            enlace=mapa.get(f["item"])
            if not enlace:
                raise FormatoCYPInvalido("Partida histórica sin correspondencia de importación.")
            pid,codigo=enlace
            if (bytes.fromhex(codigo)[2:].decode("cp1252")!=f["codigo"]
                    or str(pid) in partes):
                raise FormatoCYPInvalido("Correspondencia histórica ambigua.")
            fila=conn.execute("SELECT unidad FROM partidas_ppto WHERE id=? AND proyecto_id=? AND es_titulo=0",
                              (pid,proyecto_id)).fetchone()
            if fila is None or (fila[0] or "").strip()!=f["unidad"].strip():
                raise FormatoCYPInvalido("Partida o unidad histórica no disponible.")
            partes[str(pid)]={k:f[k] for k in ("cantidad","precio","importe","medicion","codigo")}
        d={"version":1,"proyecto_id":proyecto_id,"archivo_id":datos["archivo_id"],
           "huella_origen":datos["huella_origen"],"fecha_corte":fecha_corte,
           "ultima_certificacion":ultima_certificacion,"acumulado":datos["acumulado"],"partidas":partes}
        s=_serial(d)
        conn.execute("""CREATE TABLE IF NOT EXISTS saldos_iniciales_cyp (
            proyecto_id INTEGER PRIMARY KEY REFERENCES proyectos(id) ON DELETE CASCADE,
            contenido TEXT NOT NULL, huella TEXT NOT NULL)""")
        conn.execute("INSERT INTO saldos_iniciales_cyp VALUES (?,?,?)",(proyecto_id,s,_huella(s)))
        if leer_saldo_inicial(conn,proyecto_id)!=d:
            raise FormatoCYPInvalido("Saldo inicial persistido incoherente.")
        conn.execute("RELEASE activar_saldo_cyp")
        return d
    except BaseException:
        conn.execute("ROLLBACK TO activar_saldo_cyp")
        conn.execute("RELEASE activar_saldo_cyp")
        raise

def validar_periodo_posterior(conn,proyecto_id,desde,hasta):
    d=leer_saldo_inicial(conn,proyecto_id)
    if d is not None:
        _fecha(desde)
        _fecha(hasta)
        if desde<=d["fecha_corte"] or hasta<desde:
            raise FormatoCYPInvalido("El período debe ser posterior al corte histórico.")
    return d
