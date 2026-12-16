# SPDX-License-Identifier: GPL-3.0-or-later
"""Conversión trazable de catálogos V8 a BC3.

Genera un candidato de intercambio, no un presupuesto medido. Conserva los
precios declarados y todas las líneas en su orden nativo. Una discrepancia
entre el precio declarado y el recalculado bloquea la importación automática.
"""
from collections import defaultdict, deque
from dataclasses import dataclass
from decimal import Decimal as D, ROUND_HALF_UP, localcontext
from pathlib import Path
import re
from tempfile import TemporaryDirectory
from types import MappingProxyType
from core.lector_cyp import FormatoCYPInvalido
from core.conciliacion_v8 import calcular_parcial

_CODIGO = re.compile(rb"[A-Za-z0-9_.%+-]{1,13}")
_REGISTRO = re.compile(r"~[A-Z]\s*\|")
_TIPOS = {4:0,5:0,6:1,7:2,8:3,9:4}


@dataclass(frozen=True)
class ConversionV8:
    contenido: bytes
    conceptos: int
    relaciones: int
    raiz: str
    incidencias: tuple
    # Los precios y bases no se sustituyen por valores del archivo BC3.
    conciliacion: object
    importacion_autorizada: bool
    modo_precio: str = "declarado"


def _numero(valor):
    if not isinstance(valor,D) or not valor.is_finite() or abs(valor)>D("1e15"):
        raise FormatoCYPInvalido("Número no representable.")
    return format(valor,"f")


def _codigo(k):
    if not isinstance(k,bytes) or not _CODIGO.fullmatch(k):
        raise FormatoCYPInvalido("Código de concepto no representable.")
    return k.decode("ascii")


def _campo(s, *, texto=False):
    if not isinstance(s,str) or "\x1a" in s or _REGISTRO.search(s):
        raise FormatoCYPInvalido("Campo no representable sin pérdida.")
    if not texto and any(c in s for c in "|\\\r\n"):
        raise FormatoCYPInvalido("Separador reservado en un campo.")
    if any(ord(c)<32 and not (texto and c in "\t\r\n") for c in s):
        raise FormatoCYPInvalido("Carácter de control no representable.")
    s.encode("cp1252")
    return s


def _normalizar_texto(s):
    return s.replace("\r\n","\n").replace("\r","\n").strip()


def convertir_v8(catalogo, *, divisa, decimales=2, modo_precio="declarado"):
    """Genera y relee el BC3 en memoria temporal, con informe de diferencias.

    Solo acepta un catálogo estructuralmente íntegro. Los conceptos recuperados
    en revisión se conservan, pero impiden autorizar la importación. Los
    capítulos representan una clasificación de catálogo (cantidad 0), no
    mediciones ni certificaciones. La tasa de un porcentaje se conserva como
    rendimiento; la base original se compara con el recálculo de destino.
    """
    from core.bc3_importer import leer_bc3, _Calculo
    if not isinstance(divisa,str) or not re.fullmatch(r"[A-Z]{3}",divisa):
        raise FormatoCYPInvalido("Indique una divisa ISO de tres letras.")
    if decimales != 2:
        raise FormatoCYPInvalido("El motor BC3 actual calcula con dos decimales.")
    if modo_precio not in ("declarado","recalculado"):
        raise FormatoCYPInvalido("Modo de precio no reconocido.")
    eco = catalogo.economia
    revision = dict(getattr(eco,"conceptos_en_revision",{}))
    conceptos = {**eco.conceptos,**eco.conceptos_sin_precio,**revision}
    relaciones = catalogo.relaciones.relaciones
    textos = catalogo.textos.textos
    orden = catalogo.orden
    if (set(eco.pendientes)-revision.keys() or catalogo.relaciones.pendientes
            or catalogo.textos.pendientes or orden is None or orden.pendientes):
        raise FormatoCYPInvalido("Quedan registros estructurales sin recuperar.")
    if not conceptos or textos.keys()-conceptos.keys():
        raise FormatoCYPInvalido("Textos o conceptos incompletos.")
    lineas_ordenadas = {}
    por_padre = defaultdict(set)
    hijos_capitulo = set()
    for k,r in relaciones.items():
        if k != (r.padre,r.hijo,r.ocurrencia) or r.padre not in conceptos or r.hijo not in conceptos:
            raise FormatoCYPInvalido("Identidad o dependencia de relación no válida.")
        por_padre[r.padre].add(k)
        if r.clase in ("jerarquia","jerarquia_con_valor"):
            if conceptos[r.padre].tipo != 4:
                raise FormatoCYPInvalido("Jerarquía fuera de capítulo.")
            hijos_capitulo.add(r.hijo)
    for padre in por_padre.keys() | orden.ordenes.keys():
        sec = orden.ordenes.get(padre,())
        if len(sec)!=len(set(sec)) or set(sec)!=por_padre.get(padre,set()):
            raise FormatoCYPInvalido("Orden de líneas incompleto o duplicado.")
        if sec:
            lineas_ordenadas[padre] = [relaciones[k] for k in sec]
    capitulos = {k for k,c in conceptos.items() if c.tipo==4}
    raices = capitulos-hijos_capitulo
    if len(raices)!=1:
        raise FormatoCYPInvalido("No se identifica una única raíz de catálogo.")
    raiz = next(iter(raices))
    # No se acepta un ciclo que el lector BC3 pudiera cortar silenciosamente.
    grado = {k:0 for k in conceptos}
    padres = defaultdict(set)
    for p,ls in lineas_ordenadas.items():
        hs = {r.hijo for r in ls}
        grado[p] = len(hs)
        for h in hs:
            padres[h].add(p)
    cola = deque(k for k,n in grado.items() if not n)
    procesados = 0
    while cola:
        k = cola.popleft()
        procesados += 1
        for p in padres[k]:
            grado[p]-=1
            if not grado[p]:
                cola.append(p)
    if procesados!=len(conceptos):
        raise FormatoCYPInvalido("Ciclo de dependencias en el catálogo.")
    codigos = {k:_codigo(k) for k in conceptos}
    if len({s.casefold() for s in codigos.values()})!=len(codigos):
        raise FormatoCYPInvalido("Códigos ambiguos por mayúsculas/minúsculas.")
    def marcado(k):
        return codigos[k]+("##" if k==raiz else "#" if k in capitulos else "")
    incidencias = [(codigos[k],"Indicador nativo pendiente de confirmar.") for k in sorted(revision)]
    lineas = ["~V|IngePresupuestos|FIEBDC-3/2016|IngePresupuestos||ANSI||1|",
              "~K|\\2\\3\\3\\2\\2\\2\\2\\"+divisa+"|||"]
    esperado = {}
    tipos = {}
    textos_esperados = {}
    posiciones_c = {}
    for k,c in sorted(conceptos.items()):
        if c.tipo not in _TIPOS:
            raise FormatoCYPInvalido("Tipo de concepto no contrastado: "+codigos[k])
        if c.divisa and c.divisa.upper()!=divisa:
            incidencias.append((codigos[k],"Divisa de origen diferente de la elegida."))
        tipo = _TIPOS[c.tipo]
        if k in lineas_ordenadas and k not in capitulos:
            tipo = 0
        if c.precio is None:
            precio = ""
            if k not in capitulos:
                incidencias.append((codigos[k],"Precio no explícito; BC3 lo relee como cero."))
                if c.tipo!=9:
                    tipo=0
        else:
            precio = _numero(c.precio)
        unidad,resumen = _campo(c.unidad),_campo(c.resumen)
        if resumen!=resumen.strip() or unidad!=unidad.strip():
            incidencias.append((codigos[k],"El lector BC3 normaliza espacios del concepto."))
        if not resumen.strip():
            incidencias.append((codigos[k],"Resumen ausente; el lector BC3 utiliza el código."))
        if len(resumen)>64:
            incidencias.append((codigos[k],"Resumen superior a 64 caracteres; conservado íntegro."))
        tipos[k]=tipo
        posiciones_c[codigos[k]]=len(lineas)
        lineas.append(f"~C|{marcado(k)}|{unidad}|{resumen}|{precio}||{tipo}|")
        if k in textos:
            try:
                descripcion=_campo(textos[k].decode("cp1252"),texto=True)
            except UnicodeError as e:
                raise FormatoCYPInvalido("Texto no representable.") from e
            if _normalizar_texto(descripcion)!=descripcion:
                incidencias.append((codigos[k],"El lector BC3 normaliza saltos o espacios del texto."))
            lineas.append(f"~T|{marcado(k)}|{descripcion}|")
            textos_esperados[k]=_normalizar_texto(descripcion)
    for padre,rs in sorted(lineas_ordenadas.items()):
        partes=[]
        modelo=[]
        for r in rs:
            h=r.hijo
            if r.clase in ("jerarquia","jerarquia_con_valor"):
                cantidad=D(0)
            elif r.clase in ("porcentaje_pendiente","porcentaje_sin_base"):
                c=conceptos[h]
                if c.tipo!=9 or c.unidad!="%" or c.precio is None:
                    raise FormatoCYPInvalido("Tasa porcentual no recuperada.")
                cantidad=c.precio/D(100)
                if r.clase=="porcentaje_sin_base":
                    incidencias.append((codigos[padre],"Porcentaje sin base explícita: "+codigos[h]))
            elif r.clase=="rendimiento" and not r.bytes_adicionales:
                cantidad=r.valor_explicito
            else:
                raise FormatoCYPInvalido("Relación económica no representable.")
            partes.extend((marcado(h),"1",_numero(cantidad)))
            modelo.append((codigos[h],cantidad,r))
        esperado[padre]=modelo
        lineas.append("~D|"+marcado(padre)+"|"+"\\".join(partes)+"\\|")
    contenido=("\r\n".join(lineas)+"\r\n").encode("cp1252")
    with TemporaryDirectory() as d:
        ruta=Path(d)/"catalogo.bc3"
        ruta.write_bytes(contenido)
        bc=leer_bc3(str(ruta))
    if (set(bc["conceptos"])!=set(codigos.values()) or bc["raiz"]!=codigos[raiz]
            or bc["capitulos"]!={codigos[k] for k in capitulos}
            or set(bc["descomp"])!={codigos[k] for k in esperado}
            or bc["mediciones"] or bc["divisa"]!=divisa):
        raise FormatoCYPInvalido("La relectura BC3 modifica la estructura.")
    def igual_decimal(x,y):
        return abs(x-y)<=max(D("1e-10"),abs(y)*D("1e-14"))
    for k,c in conceptos.items():
        b=bc["conceptos"][codigos[k]]
        p=c.precio if c.precio is not None else D(0)
        if (b["unidad"]!=c.unidad.strip() or b["resumen"]!=(c.resumen.strip() or codigos[k])
                or b["tipo"]!=tipos[k] or not igual_decimal(D(str(b["precio"])),p)):
            raise FormatoCYPInvalido("La relectura modifica un concepto: "+codigos[k])
    if bc["textos"]!={codigos[k]:t for k,t in textos_esperados.items() if t}:
        raise FormatoCYPInvalido("La relectura modifica descripciones.")
    calc=_Calculo(bc)
    diferencias={}
    for padre,modelo in esperado.items():
        reales=bc["descomp"][codigos[padre]]
        if len(reales)!=len(modelo):
            raise FormatoCYPInvalido("La relectura pierde líneas de descomposición.")
        for (h,cant,_),(h2,f,q,_) in zip(modelo,reales):
            if h!=h2 or f!=1 or not igual_decimal(D(str(q)),cant):
                raise FormatoCYPInvalido("La relectura altera el orden o un rendimiento.")
        if padre in capitulos:
            continue
        p=conceptos[padre].precio
        if p is None:
            continue
        recalculado=D(str(calc.precio_calculado(codigos[padre])))
        diferencia=recalculado-p.quantize(D(".01"),rounding=ROUND_HALF_UP)
        if diferencia:
            diferencias[codigos[padre]]=(str(p),str(recalculado),str(diferencia))
        for (_,_,r),(_,_,importe,_) in zip(modelo,calc.importes(codigos[padre])):
            if r.clase=="porcentaje_pendiente":
                parcial=calcular_parcial(r,conceptos[r.hijo])
                if D(str(importe))!=parcial.importe_redondeado:
                    incidencias.append((codigos[padre],"Base porcentual recalculada diferente: "+codigos[r.hijo]))
    if modo_precio=="recalculado" and diferencias:
        for codigo, (_,nuevo,_) in diferencias.items():
            pos=posiciones_c[codigo]
            campos=lineas[pos].split("|")
            campos[4]=_numero(D(nuevo))
            lineas[pos]="|".join(campos)
        contenido=("\r\n".join(lineas)+"\r\n").encode("cp1252")
        with TemporaryDirectory() as d:
            ruta=Path(d)/"catalogo.bc3"
            ruta.write_bytes(contenido)
            nuevo_bc=leer_bc3(str(ruta))
        if (nuevo_bc["descomp"]!=bc["descomp"] or nuevo_bc["textos"]!=bc["textos"]
                or nuevo_bc["capitulos"]!=bc["capitulos"]):
            raise FormatoCYPInvalido("El recálculo altera la estructura del catálogo.")
        for codigo, anterior in bc["conceptos"].items():
            esperado_c=dict(anterior)
            if codigo in diferencias:
                esperado_c["precio"]=float(diferencias[codigo][1])
            if nuevo_bc["conceptos"].get(codigo)!=esperado_c:
                raise FormatoCYPInvalido("El recálculo altera campos distintos del precio.")
    return ConversionV8(contenido,len(conceptos),len(relaciones),codigos[raiz],
                        tuple(incidencias),MappingProxyType(diferencias),
                        not incidencias and (not diferencias or modo_precio=="recalculado"),
                        modo_precio)
