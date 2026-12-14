# SPDX-License-Identifier: GPL-3.0-or-later
"""Modelo intermedio de revisión de conceptos nativos.

No escribe en el proyecto ni genera un presupuesto. Las familias son
propuestas basadas en los indicadores de origen y requieren confirmación.
"""
from collections import defaultdict, deque
from dataclasses import dataclass
from decimal import Decimal
from types import MappingProxyType
from core.economia_cyp import catalogar_economia, conciliar_economia
from core.lector_cyp import FormatoCYPInvalido


_FAMILIAS = {0: "sin clasificar", 2: "descompuesto", 16: "mano de obra",
             32: "maquinaria y equipo", 48: "material"}


@dataclass(frozen=True)
class RecursoRevision:
    clave: bytes
    codigo: str
    unidad: str
    resumen: str
    descripcion: str
    tipo_origen: int
    familia_propuesta: str
    precio_original: Decimal
    componentes: tuple
    precio_calculado: Decimal | None
    estado: str
    incidencias: tuple[str, ...]


@dataclass(frozen=True)
class RevisionCatalogo:
    conceptos: object
    pendientes_lectura: object
    agrupaciones: tuple
    orden_dependencias: tuple
    bloqueados: tuple


def _texto(datos):
    try:
        texto = datos.decode("cp1252")
    except UnicodeError as e:
        raise FormatoCYPInvalido("Codificación de texto no reconocida.") from e
    if any(ord(c)<32 and c not in "\r\n\t" for c in texto):
        raise FormatoCYPInvalido("Caracteres de control en texto.")
    return texto


def preparar_revision(base, decimales=2):
    """Genera una vista previa conservadora y ordena hijos antes de padres.

    Las discrepancias, dependencias incompletas, ciclos, textos inválidos y
    extensiones no interpretadas se señalan sin inventar precios ni códigos.
    La coincidencia con una regla de redondeo no autoriza la importación.
    """
    conceptos, pendientes, agrupaciones = catalogar_economia(base)
    conciliaciones = {r.clave:r for r in conciliar_economia(conceptos,decimales)}
    filas, problemas = {}, {}
    pendientes = dict(pendientes)
    for k,c in conceptos.items():
        try:
            codigo = _texto(k[2:])
            if not codigo or any(x in codigo for x in "\r\n\t"):
                raise FormatoCYPInvalido("Código de concepto no válido.")
            unidad,resumen,descripcion = map(_texto,(c.unidad,c.resumen,c.descripcion))
        except FormatoCYPInvalido as e:
            pendientes[k]=str(e)
            continue
        r = conciliaciones.get(k)
        estado = r.estado if r else "precio de origen"
        problemas[k] = []
        if r and r.estado!="conciliado":
            problemas[k].append(r.estado)
        if c.tipo==0:
            problemas[k].append("familia sin determinar")
        if c.precio==0:
            problemas[k].append("precio cero: verificar disponibilidad")
        if any(c.resto):
            problemas[k].append("extensión económica no interpretada")
        filas[k] = (codigo,unidad,resumen,descripcion,c,r,estado)
    padres = defaultdict(set)
    grado = {}
    for k,(_,_,_,_,c,_,_) in filas.items():
        hijos = {x.clave for x in c.componentes}
        grado[k] = len(hijos & filas.keys())
        if hijos-filas.keys():
            problemas[k].append("dependencias no disponibles")
        for h in hijos & filas.keys():
            padres[h].add(k)
    cola = deque(sorted(k for k,n in grado.items() if not n))
    orden = []
    while cola:
        k = cola.popleft()
        orden.append(k)
        for p in sorted(padres[k]):
            grado[p]-=1
            if not grado[p]:
                cola.append(p)
    for k,n in grado.items():
        if n:
            problemas[k].append("ciclo o dependencia de un ciclo")
    bloqueados = {k for k,p in problemas.items() if p}
    cola = deque(bloqueados)
    while cola:
        for p in padres[cola.popleft()]:
            if p not in bloqueados:
                problemas[p].append("dependencia con incidencias")
                bloqueados.add(p)
                cola.append(p)
    salida = {}
    for k,(codigo,unidad,resumen,descripcion,c,r,estado) in filas.items():
        salida[k]=RecursoRevision(k,codigo,unidad,resumen,descripcion,c.tipo,
            _FAMILIAS[c.tipo],c.precio,c.componentes,r.calculado if r else None,
            estado,tuple(problemas[k]))
    return RevisionCatalogo(MappingProxyType(salida),MappingProxyType(pendientes),
        agrupaciones,tuple(orden),tuple(sorted(bloqueados)))
