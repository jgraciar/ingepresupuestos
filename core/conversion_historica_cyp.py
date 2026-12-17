# SPDX-License-Identifier: GPL-3.0-or-later
"""Conversión y contraste de bases históricas DBD/IDX/DAT.

Conserva la jerarquía, los precios declarados, las relaciones en su orden
original y la base de cada porcentaje en el modelo auxiliar. No constituye
un importador de obras medidas ni autoriza automáticamente su persistencia.
"""
from collections import defaultdict, deque
from dataclasses import dataclass
from decimal import Decimal as D, ROUND_HALF_UP
import re
from pathlib import Path
from tempfile import TemporaryDirectory
from types import MappingProxyType
from core.lector_cyp import FormatoCYPInvalido
from core.economia_historica_cyp import catalogar_historico, conciliar_historico

_CODIGO=re.compile(rb"[A-Za-z0-9_.%+-]{1,20}")
_REGISTRO=re.compile(r"~[A-Z]\s*\|")
_TIPOS={0:0,2:0,3:0,7:0,16:1,32:2,48:3,64:0}


@dataclass(frozen=True)
class ConversionHistorica:
    contenido: bytes
    conceptos: int
    relaciones: int
    raiz: str
    codigos: object
    incidencias: tuple
    diferencias: object
    bases_porcentuales: tuple
    importacion_autorizada: bool=False


def _numero(n):
    if not isinstance(n,D) or not n.is_finite() or abs(n)>D("1e15"):
        raise FormatoCYPInvalido("Número no representable.")
    return format(n,"f")


def _texto(b, *, multilinea=False):
    try:
        s=b.decode("cp1252")
    except UnicodeError as e:
        raise FormatoCYPInvalido("Texto no representable.") from e
    if "\x1a" in s or _REGISTRO.search(s):
        raise FormatoCYPInvalido("Separador reservado en texto.")
    if not multilinea and any(c in s for c in "|\\\r\n"):
        raise FormatoCYPInvalido("Separador reservado en campo.")
    if any(ord(c)<32 and not (multilinea and c in "\t\r\n") for c in s):
        raise FormatoCYPInvalido("Control no representable.")
    return s


def _normalizar(s):
    return s.replace("\r\n","\n").replace("\r","\n").strip()


def convertir_historico(base, *, divisa, codigo_raiz="RAIZ"):
    from core.bc3_importer import leer_bc3, _Calculo
    if not isinstance(divisa,str) or not re.fullmatch(r"[A-Z]{3}",divisa):
        raise FormatoCYPInvalido("Indique una divisa ISO de tres letras.")
    if not isinstance(codigo_raiz,str) or not re.fullmatch(r"[A-Za-z0-9_.-]{1,20}",codigo_raiz):
        raise FormatoCYPInvalido("Código de raíz no válido.")
    conceptos,pendientes=catalogar_historico(base)
    if pendientes or not conceptos:
        raise FormatoCYPInvalido("Conceptos sin recuperar.")
    raices=[k for k,c in conceptos.items() if c.tipo==7]
    if len(raices)!=1:
        raise FormatoCYPInvalido("Raíz histórica no inequívoca.")
    raiz=raices[0]
    caps={k for k,c in conceptos.items() if c.tipo in (3,7)}
    codigos={}
    for k,c in conceptos.items():
        bruto=k[2:]
        if k==raiz and bruto==b"\x01":
            codigo=codigo_raiz
        elif _CODIGO.fullmatch(bruto):
            codigo=bruto.decode("ascii")
        else:
            raise FormatoCYPInvalido("Código no representable.")
        if ("%" in codigo)!=(c.tipo==64):
            raise FormatoCYPInvalido("Tipo porcentual incoherente.")
        codigos[k]=codigo
    if len({s.casefold() for s in codigos.values()})!=len(codigos):
        raise FormatoCYPInvalido("Códigos ambiguos.")
    padres=defaultdict(set)
    grado={}
    for k,c in conceptos.items():
        hs={r.clave for r in c.relaciones}
        if hs-conceptos.keys() or k in hs or raiz in hs:
            raise FormatoCYPInvalido("Dependencia histórica inválida.")
        grado[k]=len(hs)
        for h in hs:
            padres[h].add(k)
    cola=deque(k for k,n in grado.items() if not n)
    procesados=0
    while cola:
        k=cola.popleft()
        procesados+=1
        for p in padres[k]:
            grado[p]-=1
            if grado[p]==0:
                cola.append(p)
    if procesados!=len(conceptos):
        raise FormatoCYPInvalido("Ciclo de dependencias.")
    def marcado(k):
        return codigos[k]+("##" if k==raiz else "#" if k in caps else "")
    lineas=["~V|IngePresupuestos|FIEBDC-3/2016|IngePresupuestos||ANSI||1|",
            "~K|\\2\\3\\3\\2\\2\\2\\2\\"+divisa+"|||"]
    incidencias=[]
    esperados={}
    textos={}
    descomp={}
    bases=[]
    for k,c in sorted(conceptos.items()):
        unidad,resumen=_texto(c.unidad),_texto(c.resumen)
        descripcion=_texto(c.descripcion,multilinea=True)
        if unidad!=unidad.strip() or resumen!=resumen.strip():
            incidencias.append((codigos[k],"Normalización de espacios."))
        if not resumen.strip():
            incidencias.append((codigos[k],"Resumen ausente."))
        if len(resumen)>64:
            incidencias.append((codigos[k],"Resumen largo conservado íntegro."))
        if c.tipo==0 and c.precio==0:
            incidencias.append((codigos[k],"Concepto sin precio positivo; revisar uso."))
        tipo=_TIPOS[c.tipo]
        lineas.append(f"~C|{marcado(k)}|{unidad}|{resumen}|{_numero(c.precio)}||{tipo}|")
        esperados[codigos[k]]=(unidad.strip(),resumen.strip() or codigos[k],c.precio,tipo)
        if descripcion:
            lineas.append(f"~T|{marcado(k)}|{descripcion}|")
            if _normalizar(descripcion):
                textos[codigos[k]]=_normalizar(descripcion)
        if not c.relaciones:
            continue
        partes=[]
        modelo=[]
        for i,r in enumerate(c.relaciones):
            h=conceptos[r.clave]
            if k in caps:
                if r.valor!=0 or r.factor not in (0,1):
                    raise FormatoCYPInvalido("Jerarquía con cantidades no interpretadas.")
                cantidad=D(0)
            elif c.tipo==2:
                if h.tipo==64:
                    bases.append((codigos[k],i,codigos[r.clave],str(r.valor),str(r.factor)))
                elif r.factor!=1 or h.tipo in (3,7):
                    raise FormatoCYPInvalido("Factor económico no interpretado.")
                cantidad=r.valor
            else:
                raise FormatoCYPInvalido("Relación fuera de jerarquía o descomposición.")
            partes.extend((marcado(r.clave),"1",_numero(cantidad)))
            modelo.append((codigos[r.clave],cantidad))
        descomp[codigos[k]]=modelo
        lineas.append("~D|"+marcado(k)+"|"+"\\".join(partes)+"\\|")
    contenido=("\r\n".join(lineas)+"\r\n").encode("cp1252")
    with TemporaryDirectory() as d:
        ruta=Path(d)/"catalogo.bc3"
        ruta.write_bytes(contenido)
        bc=leer_bc3(str(ruta))
    if (bc["raiz"]!=codigos[raiz] or bc["capitulos"]!={codigos[k] for k in caps}
            or set(bc["conceptos"])!=set(esperados) or set(bc["descomp"])!=set(descomp)
            or bc["mediciones"] or bc["divisa"]!=divisa or bc["textos"]!=textos):
        raise FormatoCYPInvalido("La relectura BC3 altera la estructura o los textos.")
    def igual(a,b):
        return abs(D(str(a))-b)<=max(D("1e-10"),abs(b)*D("1e-14"))
    for k,(u,s,p,t) in esperados.items():
        c=bc["conceptos"][k]
        if (c["unidad"],c["resumen"],c["tipo"])!=(u,s,t) or not igual(c["precio"],p):
            raise FormatoCYPInvalido("La relectura BC3 altera un concepto.")
    for p,ls in descomp.items():
        rr=bc["descomp"][p]
        if len(rr)!=len(ls):
            raise FormatoCYPInvalido("La relectura BC3 pierde líneas.")
        for (h,q),(h2,f,r,extra) in zip(ls,rr):
            if h!=h2 or f!=1 or extra or not igual(r,q):
                raise FormatoCYPInvalido("La relectura BC3 altera rendimientos u orden.")
    calc=_Calculo(bc)
    diferencias={}
    parciales_porcentuales={}
    for k,c in conceptos.items():
        if c.tipo!=2:
            continue
        codigo=codigos[k]
        efectivo=D(str(calc.precio_calculado(codigo)))
        if efectivo!=c.precio:
            diferencias[codigo]=(str(c.precio),str(efectivo),str(efectivo-c.precio))
        for i,(_,_,importe,es_pct) in enumerate(calc.importes(codigo)):
            if es_pct:
                parciales_porcentuales[codigo,i]=D(str(importe))
    for padre,i,h,rend,base_pct in bases:
        bruto=D(base_pct)
        monetario=bruto.quantize(D(".01"),rounding=ROUND_HALF_UP)
        if abs(monetario-bruto)>max(D("1e-8"),abs(bruto)*D("1e-12")):
            incidencias.append((padre,"Precisión de base porcentual no contrastada: "+h))
            continue
        original=(D(rend)*monetario).quantize(D(".01"),rounding=ROUND_HALF_UP)
        if parciales_porcentuales.get((padre,i))!=original:
            incidencias.append((padre,"Parcial porcentual recalculado distinto: "+h))
    return ConversionHistorica(contenido,len(conceptos),sum(map(len,descomp.values())),
        codigos[raiz],MappingProxyType(codigos),tuple(incidencias),
        MappingProxyType(diferencias),tuple(bases))
