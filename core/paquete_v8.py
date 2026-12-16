# SPDX-License-Identifier: GPL-3.0-or-later
"""Paquete trazable de intercambio V8: BC3 y modelo nativo recuperado.

No modifica la base de datos de la aplicación. La comparación BC3 se usa
solo como prueba independiente: nunca sustituye valores del archivo nativo.
"""
import argparse
from base64 import b64encode
import hashlib
import json
from decimal import Decimal as D, ROUND_HALF_UP
from pathlib import Path
from tempfile import NamedTemporaryFile
from zipfile import ZipFile, ZIP_DEFLATED

from core.catalogo_v8 import leer_catalogo_v8
from core.conversion_v8_bc3 import convertir_v8
from core.lector_cyp import FormatoCYPInvalido


def _huella(ruta):
    h=hashlib.sha256()
    with open(ruta,"rb") as f:
        for bloque in iter(lambda:f.read(1024*1024),b""):
            h.update(bloque)
    return h.hexdigest()


def contrastar_referencia(conversion,ruta):
    """Contrasta las discrepancias con una exportación BC3 externa."""
    from core.bc3_importer import leer_bc3
    ref=leer_bc3(str(ruta))["conceptos"]
    confirmados=[]
    pendientes={}
    for codigo,(original,recalculado,diferencia) in conversion.conciliacion.items():
        p=ref.get(codigo)
        if p is None:
            pendientes[codigo]="Sin concepto de referencia."
            continue
        importe=D(str(p["precio"])).quantize(D(".01"),rounding=ROUND_HALF_UP)
        if importe==D(recalculado).quantize(D(".01"),rounding=ROUND_HALF_UP):
            confirmados.append(codigo)
        else:
            pendientes[codigo]=str(importe)
    return {"sha256":_huella(ruta),"coinciden_recalculo":sorted(confirmados),
            "pendientes":pendientes}


def _b64(b):
    return b64encode(b).decode("ascii")


def _str(v):
    return None if v is None else str(v)


def modelo_recuperado(catalogo):
    eco=catalogo.economia
    grupos=(("precio",eco.conceptos),("sin_precio",eco.conceptos_sin_precio),
            ("revision",getattr(eco,"conceptos_en_revision",{})))
    conceptos={}
    for estado,cs in grupos:
        for k,c in cs.items():
            conceptos[k.decode("ascii")]={"estado":estado,"unidad":c.unidad,
                "resumen":c.resumen,"precio":_str(c.precio),"divisa":c.divisa,
                "indicador":c.indicador,"tipo":c.tipo,
                "campos_adicionales_base64":_b64(c.campos_adicionales)}
    relaciones=[]
    for padre,claves in sorted(catalogo.orden.ordenes.items()):
        for k in claves:
            r=catalogo.relaciones.relaciones[k]
            relaciones.append({"padre":r.padre.decode("ascii"),
                "hijo":r.hijo.decode("ascii"),"ocurrencia_base64":_b64(r.ocurrencia),
                "clase":r.clase,"valor_explicito":_str(r.valor_explicito),
                "campos_adicionales_base64":_b64(r.bytes_adicionales)})
    return {"conceptos":conceptos,"relaciones_ordenadas":relaciones,
            "textos_base64":{k.decode("ascii"):_b64(v) for k,v in catalogo.textos.textos.items()},
            "indicadores_pendientes":dict(eco.indicadores_pendientes),
            "conceptos_pendientes":{k.decode("ascii"):v for k,v in eco.pendientes.items()},
            "directorios":dict(catalogo.directorios or {}),
            "palabras_clave":[{"codigo":k.decode("ascii"),"palabra_base64":_b64(w),
                               "indicador":v} for (k,w),v in
                              sorted((getattr(catalogo,"palabras",None) or {}).items())]}


def preparar_paquete(origen,destino,*,divisa,modo_precio="declarado",referencia=None):
    """Genera un ZIP nuevo, sin sobrescribir ni modificar la fuente.

    Incluye el BC3, el modelo recuperado con los textos y campos originales,
    y un informe de divergencias. La marca de autorización no implica que
    se haya importado nada en la aplicación.
    """
    origen,destino=Path(origen),Path(destino)
    if origen.resolve()==destino.resolve() or destino.exists():
        raise FormatoCYPInvalido("El destino debe ser un archivo nuevo.")
    huella=_huella(origen)
    catalogo=leer_catalogo_v8(origen)
    conversion=convertir_v8(catalogo,divisa=divisa,modo_precio=modo_precio)
    if _huella(origen)!=huella:
        raise FormatoCYPInvalido("El archivo de origen cambió durante la lectura.")
    informe={"version_modelo":1,"sha256_origen":huella,"raiz":conversion.raiz,
            "modo_precio":conversion.modo_precio,"conceptos":conversion.conceptos,
            "relaciones":conversion.relaciones,"incidencias":conversion.incidencias,
            "diferencias":dict(conversion.conciliacion),
            "importacion_autorizada":conversion.importacion_autorizada,
            "sha256_bc3":hashlib.sha256(conversion.contenido).hexdigest(),
            "auditoria":dict(catalogo.incidencias)}
    if referencia is not None:
        informe["contraste_bc3"]=contrastar_referencia(conversion,referencia)
    modelo=modelo_recuperado(catalogo)
    # Primero se escribe un temporal en el mismo directorio; el destino
    # final se abre en modo exclusivo para no sobrescribir un archivo.
    import os
    from shutil import copyfileobj
    tmp=None
    creado=False
    try:
        with NamedTemporaryFile(dir=destino.parent,suffix=".zip",delete=False) as t:
            tmp=Path(t.name)
        with ZipFile(tmp,"w",compression=ZIP_DEFLATED,compresslevel=6) as z:
            z.writestr("catalogo.bc3",conversion.contenido)
            z.writestr("informe.json",json.dumps(informe,ensure_ascii=False,indent=2))
            z.writestr("modelo_recuperado.json",json.dumps(modelo,ensure_ascii=False,
                                                        separators=(",",":")))
        with open(tmp,"rb") as entrada, open(destino,"xb") as salida:
            creado=True
            copyfileobj(entrada,salida)
    except BaseException:
        if creado:
            destino.unlink(missing_ok=True)
        raise
    finally:
        if tmp is not None:
            tmp.unlink(missing_ok=True)
    return informe


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("origen")
    parser.add_argument("destino")
    parser.add_argument("--divisa",required=True)
    parser.add_argument("--recalcular",action="store_true")
    parser.add_argument("--referencia")
    args=parser.parse_args(argv)
    try:
        informe=preparar_paquete(args.origen,args.destino,divisa=args.divisa,
            modo_precio="recalculado" if args.recalcular else "declarado",
            referencia=args.referencia)
    except (OSError,ValueError) as e:
        parser.exit(2,"No se pudo preparar el paquete: "+str(e)+"\n")
    print(json.dumps(informe,ensure_ascii=False,indent=2))
    return 0 if informe["importacion_autorizada"] else 3


if __name__=="__main__":
    raise SystemExit(main())
