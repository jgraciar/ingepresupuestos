# SPDX-License-Identifier: GPL-3.0-or-later
"""Preparación y confirmación transaccional de bases nativas V8.

La biblioteca almacena los CU que admite el motor actual. El modelo nativo
completo, incluidos conceptos simples no utilizados, campos originales y
precios declarados, se guarda en la misma transacción, nunca como precios
cero inventados. La vista previa no escribe en la base de datos.
"""
from collections import Counter
from contextlib import contextmanager
from dataclasses import dataclass
from decimal import Decimal as D
import gzip
import hashlib
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from types import MappingProxyType
from zipfile import ZipFile, ZipInfo, ZIP_DEFLATED

from core.lector_cyp import FormatoCYPInvalido
from core.catalogo_v8 import leer_catalogo_v8
from core.conversion_v8_bc3 import convertir_v8
from core.paquete_v8 import modelo_recuperado, _huella

_LIMITE = 256*1024*1024


@contextmanager
def _conjunto(ruta):
    """Admite ZIP o cabecera .pz8 con sus tablas .pt8 contiguas."""
    p=Path(ruta)
    if p.suffix.lower()==".zip":
        yield p
        return
    if p.suffix.lower()!=".pz8" or not p.is_file():
        raise FormatoCYPInvalido("Seleccione una cabecera PZ8 o un ZIP nativo.")
    base=p.stem.casefold()
    archivos=[p]
    for x in p.parent.iterdir():
        if (x.suffix.lower()==".pt8" and len(x.stem)==len(base)+1
                and x.stem[:-1].casefold()==base):
            archivos.append(x)
    if len(archivos)<2 or len(archivos)>27:
        raise FormatoCYPInvalido("Conjunto de tablas contiguas incompleto.")
    nombres=[x.name.casefold() for x in archivos]
    if len(set(nombres))!=len(nombres):
        raise FormatoCYPInvalido("Nombres de tablas ambiguos.")
    total=0
    for x in archivos:
        if not x.is_file() or x.is_symlink():
            raise FormatoCYPInvalido("Tabla nativa no regular.")
        total+=x.stat().st_size
    if total>_LIMITE:
        raise FormatoCYPInvalido("Conjunto nativo superior al límite.")
    with TemporaryDirectory() as d:
        destino=Path(d)/"nativo.zip"
        with ZipFile(destino,"w",compression=ZIP_DEFLATED) as z:
            for x in sorted(archivos,key=lambda x:x.name.casefold()):
                # Nombre y fecha deterministas para una huella estable.
                info=ZipInfo(x.name.casefold())
                info.compress_type=ZIP_DEFLATED
                contenido=x.read_bytes()
                if len(contenido)!=x.stat().st_size:
                    raise FormatoCYPInvalido("Una tabla cambió durante la lectura.")
                z.writestr(info,contenido)
        yield destino


def _ajustes():
    from core.database import (get_decimales_ppto,get_decimales_metrado,
                               get_decimales_cant_acu)
    return (get_decimales_ppto(),get_decimales_metrado(),
            tuple((tipo,get_decimales_cant_acu(tipo)) for tipo in ('MO','MAT','EQ','SC')))


@dataclass(frozen=True)
class PreparacionV8:
    raiz: str
    origen_sha256: str
    bc3: bytes
    modelo_gzip: bytes
    ajustes: tuple
    precios: object
    cambios: tuple
    incidencias: tuple
    conceptos: int
    relaciones: int
    simples_archivados: int
    sin_precio_archivados: int
    cu: int
    modo_precio: str

    @property
    def requiere_confirmacion(self):
        return bool(self.cambios or self.incidencias)


def _decimal(x):
    return D(str(x))


def preparar_importacion_v8(ruta, *, divisa, modo_precio="recalculado", progreso=None):
    """Calcula el coste efectivo de destino con la configuración activa."""
    from core.bc3_importer import leer_bc3, _Calculo
    from core.database import _pu_desde_items
    if modo_precio not in ("declarado","recalculado"):
        raise FormatoCYPInvalido("Modo de precio desconocido.")
    avisar=progreso or (lambda _:None)
    ajustes=_ajustes()
    avisar("Leyendo y comprobando la estructura nativa…")
    with _conjunto(ruta) as fuente:
        huella=_huella(fuente)
        cat=leer_catalogo_v8(fuente)
        if _huella(fuente)!=huella:
            raise FormatoCYPInvalido("El archivo cambió durante la lectura.")
    eco=cat.economia
    conceptos={**eco.conceptos,**eco.conceptos_sin_precio,
               **getattr(eco,"conceptos_en_revision",{})}
    caps={k for k,c in conceptos.items() if c.tipo==4}
    sin_precio={k for k,c in conceptos.items() if k not in caps and c.precio is None}
    for r in cat.relaciones.relaciones.values():
        if r.padre not in caps and (r.hijo in sin_precio or r.padre in sin_precio):
            raise FormatoCYPInvalido("Una descomposición depende de un precio ausente.")
    avisar("Convirtiendo el catálogo y verificando su relectura…")
    conversion=convertir_v8(cat,divisa=divisa,modo_precio=modo_precio)
    with TemporaryDirectory() as d:
        p=Path(d)/"catalogo.bc3"
        p.write_bytes(conversion.contenido)
        bc=leer_bc3(str(p))
    calc=_Calculo(bc)
    precios={}
    cambios=[]
    incidencias=list(conversion.incidencias)
    if ajustes[0]!=2:
        incidencias.append(("", "La precisión monetaria activa no es de dos decimales."))
    avisar("Calculando los precios efectivos de la biblioteca…")
    for cod in bc["descomp"]:
        if not calc.es_descompuesto(cod) or cod not in bc["conceptos"]:
            continue
        nativo=conceptos[cod.encode("ascii")].precio
        if nativo is None:
            raise FormatoCYPInvalido("Precio declarado ausente en una partida descompuesta.")
        bc3=_decimal(calc.precio_calculado(cod))
        efectivo=_decimal(_pu_desde_items(calc.items_acu(cod)))
        precios[cod]=str(efectivo)
        if nativo!=efectivo or bc3!=efectivo:
            cambios.append((cod,str(nativo),str(bc3),str(efectivo)))
    if not precios:
        raise FormatoCYPInvalido("No se han recuperado precios descompuestos importables.")
    if modo_precio=="declarado" and any(D(a)!=D(c) for _,a,_,c in cambios):
        raise FormatoCYPInvalido("La biblioteca recalcula los precios. No puede conservar "
                               "todos los importes declarados; use el modo de recálculo "
                               "con revisión de diferencias.")
    if _ajustes()!=ajustes:
        raise FormatoCYPInvalido("La configuración de precisión cambió durante la preparación.")
    modelo=modelo_recuperado(cat)
    modelo.update({"divisa":divisa,"modo_precio":modo_precio,
                   "sha256_origen":huella,"sha256_bc3":hashlib.sha256(conversion.contenido).hexdigest(),
                   "diferencias_conversion":dict(conversion.conciliacion)})
    comprimido=gzip.compress(json.dumps(modelo,ensure_ascii=False,
                            separators=(",",":")).encode("utf-8"),mtime=0)
    return PreparacionV8(conversion.raiz,huella,conversion.contenido,comprimido,
                         ajustes,MappingProxyType(precios),tuple(cambios),tuple(incidencias),
                         conversion.conceptos,conversion.relaciones,
                         len(conceptos)-len(caps)-len(precios),len(sin_precio),
                         len(precios),modo_precio)


def resumen_preparacion_v8(p):
    conteo=Counter(m for _,m in p.incidencias)
    return {"conceptos":p.conceptos,"relaciones":p.relaciones,"cu":p.cu,
            "simples_archivados":p.simples_archivados,
            "sin_precio_archivados":p.sin_precio_archivados,
            "cambios":len(p.cambios),"incidencias":len(p.incidencias),
            "tipos_incidencia":dict(conteo)}


def exportar_revision_v8(p,ruta):
    """Informe completo antes de confirmar; no contiene nombres de archivos."""
    datos={"sha256_origen":p.origen_sha256,"raiz":p.raiz,"modo":p.modo_precio,
           "resumen":resumen_preparacion_v8(p),
           "columnas_cambios":["codigo","declarado","bc3","biblioteca"],
           "cambios":p.cambios,"incidencias":p.incidencias}
    with open(ruta,"x",encoding="utf-8") as f:
        json.dump(datos,f,ensure_ascii=False,indent=2)


def importar_preparacion_v8(p, *, confirmar=False, modo="duplicar", progreso=None):
    """Confirma una vista previa inmutable en la misma transacción de biblioteca.

    El archivo original y el modelo recuperado no se modifican. Se conserva
    una copia comprimida del modelo en SQLite y el mapa código nativo→CU.
    """
    from core.bc3_importer import import_biblioteca_bc3
    if modo not in ("duplicar","merge","solo_nuevos"):
        raise FormatoCYPInvalido("Modo de biblioteca no reconocido.")
    if confirmar is not True:
        raise FormatoCYPInvalido("Confirme la vista previa antes de importar.")
    if _ajustes()!=p.ajustes:
        raise FormatoCYPInvalido("La precisión cambió. Prepare de nuevo el catálogo.")

    def registrar(conn,traza):
        if _ajustes()!=p.ajustes or set(traza)!=set(p.precios):
            raise FormatoCYPInvalido("El resultado difiere de la vista previa.")
        mapa={}
        for codigo,(cu_id,estado,coste) in traza.items():
            fila=conn.execute("SELECT costo_unitario FROM biblioteca_cu WHERE id=?",
                              (cu_id,)).fetchone()
            if fila is None:
                raise FormatoCYPInvalido("Precio de biblioteca no persistido.")
            real=_decimal(fila[0])
            if estado!="ignorado" and (real!=D(p.precios[codigo])
                                       or real!=_decimal(coste)):
                raise FormatoCYPInvalido("El precio persistido difiere de la vista previa: "+codigo)
            mapa[codigo]=(cu_id,estado,str(real))
        # CREATE TABLE con execute (no executescript, que haría commit).
        conn.execute("""CREATE TABLE IF NOT EXISTS importaciones_nativas_v8 (
            id INTEGER PRIMARY KEY AUTOINCREMENT, raiz TEXT NOT NULL,
            sha256_origen TEXT NOT NULL, sha256_bc3 TEXT NOT NULL,
            modo_precio TEXT NOT NULL, modelo_gzip BLOB NOT NULL,
            revision_json TEXT NOT NULL, mapa_cu_json TEXT NOT NULL,
            creado TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP)""")
        revision=json.dumps({"ajustes":p.ajustes,"cambios":p.cambios,
                             "incidencias":p.incidencias,"modo_biblioteca":modo},
                            ensure_ascii=False,separators=(",",":"))
        cur=conn.execute("""INSERT INTO importaciones_nativas_v8
            (raiz,sha256_origen,sha256_bc3,modo_precio,modelo_gzip,revision_json,mapa_cu_json)
            VALUES (?,?,?,?,?,?,?)""",
            (p.raiz,p.origen_sha256,hashlib.sha256(p.bc3).hexdigest(),p.modo_precio,
             p.modelo_gzip,revision,json.dumps(mapa,separators=(",",":"))))
        resultado_id.append(cur.lastrowid)

    resultado_id=[]
    with TemporaryDirectory() as d:
        ruta=Path(d)/"catalogo.bc3"
        ruta.write_bytes(p.bc3)
        r=import_biblioteca_bc3(str(ruta),modo=modo,nombre_base=p.raiz,
                                progreso=progreso,antes_commit=registrar)
    r["id_importacion_nativa"]=resultado_id[0]
    r["n_conceptos_archivados"]=p.conceptos
    r["n_simples_archivados"]=p.simples_archivados
    r["n_sin_precio_archivados"]=p.sin_precio_archivados
    r["n_cambios_confirmados"]=len(p.cambios)
    return r
