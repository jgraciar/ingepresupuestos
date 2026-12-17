# SPDX-License-Identifier: GPL-3.0-or-later
"""Importación confirmada de catálogos históricos en la biblioteca de CU.

El motor de biblioteca calcula los costes efectivos. Los originales, los
precios declarados y las diferencias se guardan en la misma transacción.
Los conceptos simples no utilizados permanecen en la fuente archivada.
"""
from dataclasses import dataclass
from decimal import Decimal as D
import hashlib
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from core.lector_cyp import (leer_base_directa,leer_componentes_desde_dbd,
    FormatoCYPInvalido)
from core.conversion_historica_cyp import convertir_historico
from core.economia_historica_cyp import catalogar_historico
from core.importacion_obra_cyp import _huella


def _ajustes():
    from core.database import (get_decimales_ppto,get_decimales_metrado,
        get_decimales_cant_acu)
    return (get_decimales_ppto(),get_decimales_metrado(),
            tuple((t,get_decimales_cant_acu(t)) for t in ("MO","MAT","EQ","SC")))


@dataclass(frozen=True)
class PreparacionCatalogoCYP:
    componentes: tuple
    huella_origen: str
    raiz: str
    bc3: bytes
    huella_bc3: str
    ajustes: tuple
    conceptos: int
    relaciones: int
    precios: tuple
    incidencias: tuple
    bases_porcentuales: tuple

    @property
    def diferencias(self):
        return tuple(r for r in self.precios if D(r[1])!=D(r[2]) or D(r[1])!=D(r[3]))


def preparar_catalogo_cyp(ruta,*,divisa,codigo_raiz="RAIZ"):
    from core.bc3_importer import leer_bc3,_Calculo
    from core.database import _pu_desde_items
    ajustes=_ajustes()
    partes=leer_componentes_desde_dbd(ruta)
    base=leer_base_directa(*partes)
    conversion=convertir_historico(base,divisa=divisa,codigo_raiz=codigo_raiz)
    conceptos,pendientes=catalogar_historico(base)
    if pendientes:
        raise FormatoCYPInvalido("Conceptos de catálogo pendientes.")
    with TemporaryDirectory() as d:
        p=Path(d)/"catalogo.bc3"
        p.write_bytes(conversion.contenido)
        bc=leer_bc3(str(p))
    calc=_Calculo(bc)
    origen={conversion.codigos[k]:c.precio for k,c in conceptos.items() if c.tipo==2}
    codigos={k for k in bc["descomp"] if k in bc["conceptos"] and calc.es_descompuesto(k)}
    if not codigos or codigos!=set(origen):
        raise FormatoCYPInvalido("El motor no reconoce todas las descomposiciones.")
    precios=tuple((k,str(origen[k]),str(calc.precio_calculado(k)),
                   str(_pu_desde_items(calc.items_acu(k)))) for k in sorted(codigos))
    incidencias=conversion.incidencias
    if ajustes[0]!=2:
        incidencias+=(("","Precisión monetaria de destino distinta de dos decimales."),)
    if _ajustes()!=ajustes:
        raise FormatoCYPInvalido("Cambió la configuración durante la preparación.")
    return PreparacionCatalogoCYP(partes,_huella(partes),conversion.raiz,conversion.contenido,
        hashlib.sha256(conversion.contenido).hexdigest(),ajustes,
        conversion.conceptos,conversion.relaciones,precios,incidencias,conversion.bases_porcentuales)


def importar_catalogo_cyp(p,*,confirmar=False,aceptar_diferencias=False,modo="duplicar"):
    from core.bc3_importer import import_biblioteca_bc3
    if confirmar is not True:
        raise FormatoCYPInvalido("Confirme la vista previa del catálogo.")
    if modo not in ("duplicar","merge","solo_nuevos"):
        raise FormatoCYPInvalido("Modo de biblioteca no reconocido.")
    if (p.diferencias or p.incidencias) and aceptar_diferencias is not True:
        raise FormatoCYPInvalido("Revise y acepte expresamente las diferencias e incidencias.")
    if (_ajustes()!=p.ajustes or _huella(p.componentes)!=p.huella_origen
            or hashlib.sha256(p.bc3).hexdigest()!=p.huella_bc3):
        raise FormatoCYPInvalido("La preparación cambió; vuelva a prepararla.")
    precios={k:D(efectivo) for k,_,_,efectivo in p.precios}
    ids=[]
    def guardar(conn,traza):
        if _ajustes()!=p.ajustes or set(traza)!=set(precios):
            raise FormatoCYPInvalido("El resultado difiere de la vista previa.")
        mapa={}
        for k,(i,estado,coste) in traza.items():
            f=conn.execute("SELECT costo_unitario FROM biblioteca_cu WHERE id=?",(i,)).fetchone()
            if f is None:
                raise FormatoCYPInvalido("CU no persistido.")
            real=D(str(f[0]))
            if estado!="ignorado" and (real!=precios[k] or real!=D(str(coste))):
                raise FormatoCYPInvalido("Precio persistido distinto de la vista previa.")
            mapa[k]=(i,estado,str(real))
        conn.execute("""CREATE TABLE IF NOT EXISTS catalogos_nativos_cyp (
            id INTEGER PRIMARY KEY, huella_origen TEXT NOT NULL, huella_bc3 TEXT NOT NULL,
            raiz TEXT NOT NULL, dbd BLOB NOT NULL, idx BLOB NOT NULL, dat BLOB NOT NULL,
            bc3 BLOB NOT NULL, revision_json TEXT NOT NULL, mapa_cu_json TEXT NOT NULL,
            creado TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP)""")
        revision=json.dumps({"ajustes":p.ajustes,"precios":p.precios,"incidencias":p.incidencias,
            "bases_porcentuales":p.bases_porcentuales,"conceptos":p.conceptos,"relaciones":p.relaciones,
            "modo":modo,"diferencias_aceptadas":aceptar_diferencias is True},ensure_ascii=False)
        cur=conn.execute("""INSERT INTO catalogos_nativos_cyp
            (huella_origen,huella_bc3,raiz,dbd,idx,dat,bc3,revision_json,mapa_cu_json)
            VALUES (?,?,?,?,?,?,?,?,?)""",(p.huella_origen,p.huella_bc3,p.raiz,
            *p.componentes,p.bc3,revision,json.dumps(mapa,ensure_ascii=False)))
        ids.append(cur.lastrowid)
    with TemporaryDirectory() as d:
        ruta=Path(d)/"catalogo.bc3"
        ruta.write_bytes(p.bc3)
        resultado=import_biblioteca_bc3(str(ruta),modo=modo,nombre_base=p.raiz,antes_commit=guardar)
    resultado["id_catalogo_nativo"]=ids[0]
    resultado["n_conceptos_archivados"]=p.conceptos
    resultado["n_diferencias_confirmadas"]=len(p.diferencias)
    return resultado
