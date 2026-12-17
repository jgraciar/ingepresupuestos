# SPDX-License-Identifier: GPL-3.0-or-later
"""Exportación local de un candidato BC3 histórico con trazabilidad.

El paquete incluye los tres componentes originales, sin extraer rutas del
archivo ni modificar la base. No se publica ni importa automáticamente.
"""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
from zipfile import ZipFile, ZIP_DEFLATED
from core.lector_cyp import leer_base_directa, FormatoCYPInvalido, MAX_DESCOMPRIMIDO
from core.economia_historica_cyp import auditar_historico
from core.conversion_historica_cyp import convertir_historico


def preparar_paquete(dbd,destino,*,divisa,codigo_raiz="RAIZ"):
    ruta=Path(dbd)
    destino=Path(destino)
    if ruta.suffix.lower()!=".dbd" or destino.exists():
        raise FormatoCYPInvalido("Seleccione DBD y un destino nuevo.")
    partes={}
    for p in ruta.parent.iterdir():
        ext=p.suffix.lower()
        if p.stem.casefold()!=ruta.stem.casefold() or ext not in (".dbd",".idx",".dat"):
            continue
        if ext in partes or not p.is_file() or p.is_symlink():
            raise FormatoCYPInvalido("Componente ambiguo o no regular.")
        partes[ext]=p
    if set(partes)!={".dbd",".idx",".dat"}:
        raise FormatoCYPInvalido("Base incompleta.")
    tamanos={k:p.stat().st_size for k,p in partes.items()}
    if sum(tamanos.values())>MAX_DESCOMPRIMIDO or tamanos[".dbd"]>1024*1024:
        raise FormatoCYPInvalido("Base superior al límite.")
    contenido={}
    for k,p in partes.items():
        with p.open("rb") as f:
            contenido[k]=f.read(tamanos[k]+1)
        if len(contenido[k])!=tamanos[k]:
            raise FormatoCYPInvalido("Componente modificado durante la lectura.")
    base=leer_base_directa(contenido[".dbd"],contenido[".idx"],contenido[".dat"])
    r=convertir_historico(base,divisa=divisa,codigo_raiz=codigo_raiz)
    informe={"version":1,"divisa":divisa,"raiz":r.raiz,
             "auditoria":auditar_historico(base),
             "conceptos_bc3":r.conceptos,"relaciones_bc3":r.relaciones,
             "sha256_bc3":hashlib.sha256(r.contenido).hexdigest(),
             "sha256_componentes":{k:hashlib.sha256(v).hexdigest() for k,v in contenido.items()},
             "registros_no_concepto":dict(Counter(k[:2].hex() for k in base.registros if not k.startswith(b"IC"))),
             "mapeos_codigo":{k.hex():v for k,v in r.codigos.items()
                              if k[2:]!=v.encode("ascii")},
             "incidencias":r.incidencias,"diferencias":dict(r.diferencias),
             "bases_porcentuales":r.bases_porcentuales,
             "importacion_autorizada":False}
    creado=False
    try:
        with destino.open("xb") as f:
            creado=True
            with ZipFile(f,"w",compression=ZIP_DEFLATED,compresslevel=6) as z:
                z.writestr("catalogo.bc3",r.contenido)
                z.writestr("informe.json",json.dumps(informe,ensure_ascii=False,indent=2))
                for k,v in contenido.items():
                    z.writestr("original/base"+k,v)
    except BaseException:
        if creado:
            destino.unlink(missing_ok=True)
        raise
    return informe


def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("dbd")
    p.add_argument("destino")
    p.add_argument("--divisa",required=True)
    p.add_argument("--codigo-raiz",default="RAIZ")
    a=p.parse_args(argv)
    try:
        informe=preparar_paquete(a.dbd,a.destino,divisa=a.divisa,codigo_raiz=a.codigo_raiz)
    except (OSError,ValueError) as e:
        p.exit(2,"No se pudo preparar el paquete: "+str(e)+"\n")
    print(json.dumps(informe["auditoria"],ensure_ascii=False,indent=2))
    return 0


if __name__=="__main__":
    raise SystemExit(main())
