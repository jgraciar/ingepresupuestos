#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Contraste local de obras nativas con el motor real y SQLite temporal.

Ejemplo:
  python scripts/validar_obras_nativas.py --aceptar-recuperacion-indexada obra1.dbd obra2.dbd

No transmite archivos, no utiliza la base de trabajo del usuario, y nunca
escribe en los originales. Devuelve 1 si alguna importación no es exacta
o falla, y documenta el motivo de cada fallo.
"""
import argparse
from contextlib import closing
from decimal import Decimal
import json
import os
from pathlib import Path
import sys
import tempfile

ROOT=Path(__file__).resolve().parent.parent
sys.path.insert(0,str(ROOT))

def validar(ruta,aceptar):
    from core import database as db
    from core.importacion_obra_cyp import (preparar_archivo_obra_cyp,
        leer_preparacion,recuperar_archivo_obra_cyp)
    from core.proyecto_obra_cyp import importar_proyecto_cyp
    from core.ejecucion_nativa_cyp import consultar_ejecucion_nativa
    from core.lector_cyp import leer_componentes_desde_dbd
    resultado={"archivo":ruta.name,"estado":"fallo"}
    try:
        p=preparar_archivo_obra_cyp(ruta)
        m=leer_preparacion(p)
        eco=m["economia"]
        resultado.update({"sha256":p.huella_origen,"pem_declarado":eco["declarado"],
            "pem_recalculado":eco["calculado"],"capitulos":len(eco["capitulos"])-1,
            "partidas":len(eco["partidas"]),"certificado":m["acumulado_certificado"],
            "bytes_no_indexados":sum(b-a for a,b in m["huecos_no_indexados"])})
        if any(Decimal(x["diferencia"]) for x in eco["capitulos"]):
            raise ValueError("Hay capítulos no conciliados.")
        with tempfile.TemporaryDirectory(prefix="obra-nativa-") as tmp:
            db.DB_PATH=Path(tmp)/"prueba.sqlite"
            db.init_db()
            dm=eco["condiciones"]["decimales_medicion"]
            db.set_config("decimales_metrado",str(dm))
            db.set_decimales_metrado(dm)
            db.set_config("decimales_ppto","2")
            db.set_decimales_ppto(2)
            with closing(db.get_db()) as c,c:
                r=importar_proyecto_cyp(c,p,confirmar=True,moneda="Euros",
                    aceptar_recuperacion_indexada=aceptar)
                pid=r["proyecto_id"]
            # Reabrir la base y comprobar la persistencia, no sólo la vista previa.
            with closing(db.get_db()) as c:
                filas,tot=db.calcular_totales(pid,conn=c)
                if Decimal(str(tot["cd"]))!=Decimal(eco["declarado"]):
                    raise ValueError("PEM de destino distinto del original.")
                orig=recuperar_archivo_obra_cyp(c,r["archivo_id"])
                if orig.componentes!=leer_componentes_desde_dbd(ruta) or orig!=p:
                    raise ValueError("La fuente archivada no coincide byte a byte.")
                h=consultar_ejecucion_nativa(c,pid)
                if Decimal(h["acumulado"])!=Decimal(m["acumulado_certificado"]):
                    raise ValueError("El historial no coincide.")
                if c.execute("SELECT COUNT(*) FROM valorizaciones WHERE proyecto_id=?",(pid,)).fetchone()[0]:
                    raise ValueError("Se crearon períodos ficticios.")
                resultado.update({"estado":"superado","pem_persistido":str(tot["cd"]),
                    "filas_persistidas":len(filas),"alcance":r["alcance"],
                    "auxiliares":r["auxiliares"],"mediciones_editables":r["mediciones_editables"],
                    "certificaciones_archivadas":r["certificaciones_archivadas"]})
    except Exception as e:
        resultado["error"]=f"{type(e).__name__}: {e}"
    return resultado

def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument("obras",nargs="+",type=Path)
    ap.add_argument("--aceptar-recuperacion-indexada",action="store_true")
    ap.add_argument("--informe",type=Path,help="Informe local JSON; contiene datos de las obras.")
    args=ap.parse_args()
    # Antes de importar cualquier módulo del núcleo, aislar también la semilla
    # y configuración de la aplicación.
    with tempfile.TemporaryDirectory(prefix="auditoria-nativa-") as tmp:
        os.environ["XDG_DATA_HOME"]=tmp
        os.environ["APPDATA"]=tmp
        os.environ["QT_QPA_PLATFORM"]="offscreen"
        from core import database as db
        db.al_guardar=None
        resultados=[]
        for obra in args.obras:
            r=validar(obra,args.aceptar_recuperacion_indexada)
            resultados.append(r)
            print(json.dumps(r,ensure_ascii=False),flush=True)
        if args.informe:
            args.informe.write_text(json.dumps(resultados,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
        return int(any(r["estado"]!="superado" for r in resultados))

if __name__=="__main__":
    raise SystemExit(main())
