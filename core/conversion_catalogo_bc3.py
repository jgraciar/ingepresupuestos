# SPDX-License-Identifier: GPL-3.0-or-later
"""Conversión experimental de un catálogo revisado a FIEBDC-3.

No altera el proyecto, no inventa mediciones ni convierte agrupaciones en
partidas. Requiere selección explícita y confirmación de tipos de recurso.
"""
from dataclasses import dataclass
from decimal import Decimal as D, ROUND_HALF_UP, localcontext
import re
from core.lector_cyp import FormatoCYPInvalido

_CODIGO = re.compile(r"[A-Za-z0-9_.-]{1,20}\Z")
_TIPOS = {16: 1, 32: 2, 48: 3}
_Q = D(".01")


@dataclass(frozen=True)
class ConversionBC3:
    contenido: bytes
    incluidos: tuple[bytes, ...]
    excluidos: tuple[bytes, ...]
    agrupaciones_no_exportadas: tuple[bytes, ...]
    pendientes_lectura: tuple[bytes, ...]
    resumenes_adaptados: tuple[bytes, ...]


def _campo(texto, *, multilinea=False):
    if not isinstance(texto, str) or any(c in texto for c in "|\\~\x1a"):
        raise FormatoCYPInvalido("Texto con separadores incompatibles con la exportación.")
    if any(ord(c)<32 and not (multilinea and c in "\r\n") for c in texto):
        raise FormatoCYPInvalido("Caracteres de control incompatibles con la exportación.")
    if texto != texto.strip():
        raise FormatoCYPInvalido("El campo perdería espacios al volver a leerse.")
    try:
        texto.encode("cp1252")
    except UnicodeError as e:
        raise FormatoCYPInvalido("Texto no representable en ANSI.") from e
    return texto


def _numero(x):
    if not isinstance(x,D) or not x.is_finite() or abs(x)>D("1e15"):
        raise FormatoCYPInvalido("Número fuera del alcance de exportación.")
    return format(x,"f")


def convertir_catalogo_bc3(revision, seleccion, *, divisa, tipos_confirmados,
                          adaptar_resumenes=False):
    """Exporta solo la selección y sus dependencias, sin excluirlas en silencio.

    El mapa de tipos debe confirmar explícitamente la equivalencia del formato
    de origen con los tipos de recursos BC3. Se comprueba también el cálculo
    por parciales monetarios a dos decimales que emplea el importador actual.
    El resultado contiene el inventario de conceptos no exportados. Si se
    autoriza adaptar los resúmenes, el original completo se añade a ~T y
    se registra la adaptación; no se modifican las descripciones originales.
    """
    if not isinstance(divisa,str) or not re.fullmatch(r"[A-Z]{3}",divisa):
        raise FormatoCYPInvalido("Indique una divisa ISO de tres letras.")
    seleccion = tuple(seleccion)
    if not seleccion:
        raise FormatoCYPInvalido("Seleccione al menos un concepto.")
    if any(type(k) is not bytes for k in seleccion):
        raise FormatoCYPInvalido("Identificador de concepto no válido.")
    conceptos = revision.conceptos
    bloqueados = set(revision.bloqueados)
    incluidos = set()
    pila = list(seleccion)
    while pila:
        k = pila.pop()
        if k in incluidos:
            continue
        if k not in conceptos or k in bloqueados:
            raise FormatoCYPInvalido("Selección o dependencia con incidencias: "+repr(k))
        incluidos.add(k)
        pila.extend(c.clave for c in conceptos[k].componentes)
    orden = tuple(k for k in revision.orden_dependencias if k in incluidos)
    if len(orden)!=len(incluidos) or set(orden)!=incluidos:
        raise FormatoCYPInvalido("Dependencias no ordenables.")
    lineas = ["~V|IngePresupuestos|FIEBDC-3/2016|IngePresupuestos||ANSI||1|",
              "~K||0\\0\\0\\0\\0|"+divisa+"|"]
    codigos = set()
    precios = {}
    adaptados = []
    with localcontext() as ctx:
        ctx.prec = 60
        for k in orden:
            c = conceptos[k]
            if not _CODIGO.fullmatch(c.codigo) or c.codigo.casefold() in codigos:
                raise FormatoCYPInvalido("Código incompatible o duplicado: "+repr(c.codigo))
            codigos.add(c.codigo.casefold())
            unidad, resumen = _campo(c.unidad), _campo(c.resumen)
            if not resumen:
                raise FormatoCYPInvalido("Resumen vacío.")
            descripcion = _campo(c.descripcion,multilinea=True)
            if len(resumen)>64:
                if not adaptar_resumenes:
                    raise FormatoCYPInvalido("Resumen superior a 64 caracteres.")
                descripcion = "Resumen original: "+resumen+("\n\n"+descripcion if descripcion else "")
                resumen = resumen[:61].rstrip()+"..."
                adaptados.append(k)
            precio = c.precio_original
            p = _numero(precio)
            if precio<=0:
                raise FormatoCYPInvalido("Precio no positivo pendiente de revisión.")
            if c.componentes:
                if c.tipo_origen!=2:
                    raise FormatoCYPInvalido("Tipo de partida descompuesta no reconocido.")
                tipo=0
                parcial=D(0)
                partes=[]
                for x in c.componentes:
                    if x.clave not in precios:
                        raise FormatoCYPInvalido("Dependencia no conciliada.")
                    ren=_numero(x.coeficiente)
                    if x.coeficiente<=0:
                        raise FormatoCYPInvalido("Coeficiente no positivo pendiente de revisión.")
                    parcial+=(precios[x.clave]*x.coeficiente).quantize(_Q,rounding=ROUND_HALF_UP)
                    partes.extend((conceptos[x.clave].codigo,"1",ren))
                if parcial!=precio:
                    raise FormatoCYPInvalido("La regla monetaria de destino modifica el precio: "+c.codigo)
            else:
                tipo=_TIPOS.get(c.tipo_origen)
                if tipo is None or tipos_confirmados.get(c.tipo_origen)!=tipo:
                    raise FormatoCYPInvalido("Familia de recurso no confirmada.")
            precios[k]=precio
            lineas.append(f"~C|{c.codigo}|{unidad}|{resumen}|{p}||{tipo}|")
            if descripcion:
                lineas.append(f"~T|{c.codigo}|{descripcion}|")
            if c.componentes:
                lineas.append("~D|"+c.codigo+"|"+"\\".join(partes)+"\\|")
    return ConversionBC3(("\r\n".join(lineas)+"\r\n").encode("cp1252"),
        orden,tuple(sorted(set(conceptos)-incluidos)),
        tuple(sorted(revision.agrupaciones)),tuple(sorted(revision.pendientes_lectura)),
        tuple(adaptados))
