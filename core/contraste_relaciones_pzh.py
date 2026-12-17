# SPDX-License-Identifier: GPL-3.0-or-later
"""Conciliación conservadora de relaciones con códigos truncados.

El orden y las cantidades del grupo completo deben coincidir con el BC3
acompañante. No presupone que cualquier BC3 corresponda a la misma revisión.
Una coincidencia documental no autoriza la importación editable.
"""
from collections import Counter, defaultdict
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation
from core.contraste_identidad_pzh import contrastar_identidades_pzh
from core.auditoria_estructura_pzh import leer_identidades_pzh
from core.relaciones_pzh import leer_relaciones_pzh


@dataclass(frozen=True)
class RelacionContrastada:
    identificador: int
    padre: bytes
    hijo_nativo: bytes
    hijo_contrastado: bytes


@dataclass(frozen=True)
class ContrasteRelaciones:
    sha256_pzh: str
    sha256_bc3: str
    relaciones: tuple[RelacionContrastada, ...]
    pendientes: tuple[int, ...]
    importacion_autorizada: bool = False


def _descomposiciones(bc3):
    grupos = {}
    repetidos = set()
    for linea in bc3.splitlines():
        if not linea.startswith(b"~D|"):
            continue
        p = linea.split(b"|")
        if len(p)<4:
            continue
        padre = p[1].rstrip(b"#")
        if padre in grupos:
            repetidos.add(padre)
        campos = p[2].removesuffix(b"\\").split(b"\\")
        if len(campos)%3:
            grupos[padre] = None
            continue
        filas = []
        try:
            for k,f,q in zip(campos[::3],campos[1::3],campos[2::3]):
                k = k.rstrip(b"#")
                if not k or len(f)>64 or len(q)>64:
                    raise ValueError
                factor, cantidad = Decimal(f.decode("ascii")), Decimal(q.decode("ascii"))
                if not (factor.is_finite() and cantidad.is_finite()
                        and abs(factor)<=10**15 and abs(cantidad)<=10**15):
                    raise ValueError
                # Solo se ha contrastado el caso de factor unitario.
                if factor!=1:
                    raise ValueError
                filas.append((k,cantidad))
        except (ValueError,InvalidOperation):
            grupos[padre] = None
            continue
        grupos[padre] = filas
    for p in repetidos:
        grupos[p] = None
    return grupos


def conciliar_relaciones(conceptos, relaciones, contraste, bc3):
    """Devuelve propuestas por grupos completos, sin modificar los originales."""
    freq = Counter(c.codigo for c in conceptos)
    recuperados = defaultdict(set)
    for c in contraste.identidades:
        if c.codigo_contrastado is not None:
            recuperados[c.codigo_nativo].add(c.codigo_contrastado)
    grupos = defaultdict(list)
    for r in relaciones:
        grupos[r.padre].append(r)
    referencia = _descomposiciones(bc3)
    pendientes = {r.identificador for r in relaciones
                  if freq[r.padre]!=1 or freq[r.hijo]!=1}
    resueltas = []
    for padre, filas in grupos.items():
        if freq[padre]!=1 or not any(freq[r.hijo]>1 for r in filas):
            continue
        externas = referencia.get(padre)
        if externas is None or len(externas)!=len(filas):
            continue
        filas = sorted(filas,key=lambda r:r.orden)
        propuestas = []
        vistos = set()
        for r,(k,q) in zip(filas,externas):
            if r.cantidad_presupuesto is None or r.cantidad_presupuesto!=q:
                break
            if freq[r.hijo]==1:
                if k!=r.hijo:
                    break
            elif (freq[r.hijo]>1 and len(recuperados[r.hijo])==freq[r.hijo]
                  and k in recuperados[r.hijo] and k not in vistos):
                propuestas.append(RelacionContrastada(r.identificador,padre,r.hijo,k))
                vistos.add(k)
            else:
                break
        else:
            resueltas.extend(propuestas)
            pendientes.difference_update(x.identificador for x in propuestas)
    return ContrasteRelaciones(contraste.sha256_pzh,contraste.sha256_bc3,
                               tuple(sorted(resueltas,key=lambda r:r.identificador)),
                               tuple(sorted(pendientes)))


def contrastar_relaciones_pzh(datos,bc3):
    contraste = contrastar_identidades_pzh(datos,bc3)
    return conciliar_relaciones(leer_identidades_pzh(datos),
                                leer_relaciones_pzh(datos),contraste,bc3)
