# SPDX-License-Identifier: GPL-3.0-or-later
"""Archivo privado de escenarios financieros y resultados históricos.

No actualiza presupuestos, certificaciones ni comparaciones archivadas.
Los datos y resultados capturados se conservan; una nueva simulación se
guarda como otra versión. Huella de integridad, no firma electrónica.
"""
import json
import hashlib
from dataclasses import dataclass, fields
from datetime import date, datetime, timezone
from decimal import Decimal
from core.database import get_db, get_decimales_ppto
from core.comparar_presupuestos import (ComparacionInvalida, _usuario_archivo,
    _autorizar_proyectos_archivo, _leer_archivo_comparacion)
from core.finanzas_ofertas import Pago, Escenario, ResultadoFinanciero, analizar_finanzas
from core.tesoreria_obra import Flujo, Periodo, analizar_tesoreria
from core.financiacion_obra import LineaCredito, CierreCredito, simular_linea_credito

_TIPOS={t.__name__:t for t in (Pago,Escenario,ResultadoFinanciero,Flujo,Periodo,LineaCredito,CierreCredito)}
_MAX_BYTES=16*1024*1024

@dataclass(frozen=True)
class EscenarioArchivado:
    id: int
    proyecto_id: int
    comparacion_id: int | None
    clase: str
    nombre: str
    version: int
    creada_utc: str
    moneda: str
    entradas: dict
    resultado: object

def _codificar(x):
    if isinstance(x,Decimal) and x.is_finite():
        return {"decimal":str(x)}
    if type(x) is date:
        return {"fecha":x.isoformat()}
    t=type(x)
    if _TIPOS.get(t.__name__) is t:
        return {"tipo":t.__name__,"campos":{f.name:_codificar(getattr(x,f.name)) for f in fields(t)}}
    if t is tuple:
        return [_codificar(y) for y in x]
    if t is dict and all(type(k) is str for k in x):
        return {"mapa":{k:_codificar(v) for k,v in x.items()}}
    if x is None or t in (str,int,bool):
        return x
    raise ComparacionInvalida("Tipo financiero no admitido en el archivo.")

def _decodificar(x):
    if type(x) is list:
        return tuple(_decodificar(y) for y in x)
    if type(x) is dict:
        if set(x)=={"decimal"} and type(x["decimal"]) is str:
            v=Decimal(x["decimal"])
            if v.is_finite():
                return v
        if set(x)=={"fecha"}:
            f=date.fromisoformat(x["fecha"])
            if f.isoformat()==x["fecha"]:
                return f
        if set(x)=={"mapa"} and type(x["mapa"]) is dict:
            return {k:_decodificar(v) for k,v in x["mapa"].items()}
        if set(x)=={"tipo","campos"}:
            t=_TIPOS.get(x["tipo"])
            if t and type(x["campos"]) is dict and set(x["campos"])=={f.name for f in fields(t)}:
                return t(**{k:_decodificar(v) for k,v in x["campos"].items()})
        raise ComparacionInvalida("Formato financiero histórico no reconocido.")
    if x is None or type(x) in (str,int,bool):
        return x
    raise ComparacionInvalida("Dato financiero histórico no válido.")

def _comparacion(conn,identificador,usuario):
    if type(identificador) is not int or identificador<=0:
        raise ComparacionInvalida("Seleccione una comparación archivada.")
    fila=conn.execute("SELECT * FROM comparaciones_archivadas WHERE id=? AND propietario_id=?",
                      (identificador,usuario.id)).fetchone()
    if fila is None:
        raise ComparacionInvalida("Comparación archivada no disponible.")
    return _leer_archivo_comparacion(conn,fila,usuario)

def _nombre(nombre):
    if not isinstance(nombre,str) or not 1<=len(nombre.strip())<=160:
        raise ComparacionInvalida("Indique un nombre de escenario entre 1 y 160 caracteres.")
    return nombre.strip()

def _guardar(conn,usuario,pid,cid,clase,nombre,moneda,entradas,resultado):
    nombre=_nombre(nombre)
    version=conn.execute("""SELECT COALESCE(MAX(version),0)+1 FROM escenarios_financieros
        WHERE propietario_id=? AND proyecto_id=? AND clase=? AND nombre=?""",
        (usuario.id,pid,clase,nombre)).fetchone()[0]
    fecha=datetime.now(timezone.utc).isoformat(timespec="seconds")
    metadatos=dict(propietario_id=usuario.id,proyecto_id=pid,comparacion_id=cid,
        clase=clase,nombre=nombre,version=version,creada_utc=fecha)
    contenido=json.dumps(dict(esquema=1,motor=1,**metadatos,moneda=moneda,
        entradas=_codificar(entradas),resultado=_codificar(resultado)),
        ensure_ascii=False,sort_keys=True,separators=(",",":"),allow_nan=False)
    if len(contenido.encode("utf-8"))>_MAX_BYTES:
        raise ComparacionInvalida("El escenario supera el tamaño máximo de archivo.")
    huella=hashlib.sha256(contenido.encode("utf-8")).hexdigest()
    cur=conn.execute("""INSERT INTO escenarios_financieros
        (propietario_id,proyecto_id,comparacion_id,clase,nombre,version,creada_utc,contenido,huella)
        VALUES (?,?,?,?,?,?,?,?,?)""",(usuario.id,pid,cid,clase,nombre,version,fecha,contenido,huella))
    conn.commit()
    return EscenarioArchivado(cur.lastrowid,pid,cid,clase,nombre,version,fecha,moneda,entradas,resultado)

def guardar_escenario_ofertas(comparacion_id,usuario,nombre,escenarios,fecha_base,tasa_anual):
    _usuario_archivo(usuario,True)
    _nombre(nombre)
    escenarios=tuple(escenarios)
    conn=get_db()
    try:
        conn.execute("BEGIN IMMEDIATE")
        archivo=_comparacion(conn,comparacion_id,usuario)
        resultado=analizar_finanzas(archivo,escenarios,fecha_base,tasa_anual)
        return _guardar(conn,usuario,archivo.proyecto_base_id,archivo.id,"ofertas",nombre,
            archivo.ofertas[0].comparacion.moneda,
            dict(escenarios=escenarios,fecha_base=fecha_base,tasa_anual=tasa_anual),resultado)
    finally:
        conn.close()

def guardar_escenario_tesoreria(pid,usuario,nombre,flujos,fecha_base,saldo_inicial,tasa_anual,
                               decimales=None,linea=None):
    if decimales is None:
        decimales = get_decimales_ppto()
    _usuario_archivo(usuario,True)
    _nombre(nombre)
    if type(pid) is not int or pid<=0:
        raise ComparacionInvalida("Proyecto no válido.")
    flujos=tuple(flujos)
    conn=get_db()
    try:
        conn.execute("BEGIN IMMEDIATE")
        _autorizar_proyectos_archivo(conn,usuario,[pid])
        p=conn.execute("SELECT moneda FROM proyectos WHERE id=?",(pid,)).fetchone()
        if p is None or not p["moneda"]:
            raise ComparacionInvalida("No se conoce la moneda del proyecto.")
        resultado=(analizar_tesoreria(flujos,fecha_base,saldo_inicial,tasa_anual,decimales)
            if linea is None else simular_linea_credito(flujos,fecha_base,saldo_inicial,tasa_anual,linea,decimales))
        return _guardar(conn,usuario,pid,None,"tesoreria",nombre,p["moneda"],
            dict(flujos=flujos,fecha_base=fecha_base,saldo_inicial=saldo_inicial,
                tasa_anual=tasa_anual,decimales=decimales,linea=linea),resultado)
    finally:
        conn.close()

def _autorizar_fila(conn,fila,usuario):
    _autorizar_proyectos_archivo(conn,usuario,[fila["proyecto_id"]])
    if fila["clase"]=="ofertas":
        c=_comparacion(conn,fila["comparacion_id"],usuario)
        if c.proyecto_base_id!=fila["proyecto_id"]:
            raise ComparacionInvalida("Origen de comparación no conciliado.")
    elif fila["clase"]!="tesoreria" or fila["comparacion_id"] is not None:
        raise ComparacionInvalida("Clase de escenario no válida.")

def listar_escenarios(pid,usuario,clase=None):
    _usuario_archivo(usuario)
    if clase not in (None,"ofertas","tesoreria"):
        raise ComparacionInvalida("Clase de escenario no válida.")
    conn=get_db()
    try:
        conn.execute("BEGIN")
        _autorizar_proyectos_archivo(conn,usuario,[pid])
        filas=conn.execute("""SELECT id,proyecto_id,comparacion_id,clase,nombre,version,creada_utc
            FROM escenarios_financieros WHERE propietario_id=? AND proyecto_id=?
            AND (? IS NULL OR clase=?) ORDER BY creada_utc DESC,id DESC""",
            (usuario.id,pid,clase,clase))
        visibles=[]
        for fila in filas:
            try:
                _autorizar_fila(conn,fila,usuario)
            except ComparacionInvalida:
                continue
            visibles.append(dict(fila))
        return tuple(visibles)
    finally:
        conn.close()

def recuperar_escenario(identificador,usuario):
    _usuario_archivo(usuario)
    conn=get_db()
    try:
        conn.execute("BEGIN")
        fila=conn.execute("SELECT * FROM escenarios_financieros WHERE id=? AND propietario_id=?",
            (identificador,usuario.id)).fetchone()
        if fila is None:
            raise ComparacionInvalida("Escenario histórico no disponible para esta sesión.")
        _autorizar_fila(conn,fila,usuario)
        try:
            contenido=fila["contenido"]
            if len(contenido.encode("utf-8"))>_MAX_BYTES or hashlib.sha256(contenido.encode("utf-8")).hexdigest()!=fila["huella"]:
                raise ValueError()
            d=json.loads(contenido)
            if d["esquema"]!=1 or d["motor"]!=1 or any(d[k]!=fila[k] for k in
                ("propietario_id","proyecto_id","comparacion_id","clase","nombre","version","creada_utc")):
                raise ValueError()
            entradas=_decodificar(d["entradas"])
            resultado=_decodificar(d["resultado"])
            if not isinstance(entradas,dict) or not isinstance(d["moneda"],str) or not d["moneda"]:
                raise ValueError()
            if fila["clase"]=="ofertas":
                if set(entradas)!={"escenarios","fecha_base","tasa_anual"} or not isinstance(resultado,tuple) or not resultado or not all(isinstance(r,ResultadoFinanciero) for r in resultado):
                    raise ValueError()
            elif set(entradas)!={"flujos","fecha_base","saldo_inicial","tasa_anual","decimales","linea"} or not isinstance(resultado,dict):
                raise ValueError()
        except (ValueError,TypeError,KeyError,AttributeError,ArithmeticError,RecursionError) as e:
            raise ComparacionInvalida("Escenario histórico dañado o de formato no admitido.") from e
        return EscenarioArchivado(fila["id"],fila["proyecto_id"],fila["comparacion_id"],fila["clase"],
            fila["nombre"],fila["version"],fila["creada_utc"],d["moneda"],entradas,resultado)
    finally:
        conn.close()
