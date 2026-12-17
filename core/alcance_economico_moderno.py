# SPDX-License-Identifier: GPL-3.0-or-later
"""Separa la obra activa del catálogo residual; no autoriza importación."""
from collections import defaultdict, deque
from dataclasses import dataclass
from core.indice_conceptos_moderno import leer_indice_conceptos
from core.campos_conceptos_modernos import leer_campos_conceptos
from core.relaciones_modernas import leer_relaciones_modernas
from core.auditoria_porcentajes_f10 import auditar_grupos


@dataclass(frozen=True)
class AlcanceEconomico:
    raiz: bytes
    activos: tuple[bytes, ...]
    fuera_de_raiz: tuple[bytes, ...]
    referencias_ausentes: tuple[bytes, ...]
    relaciones_incompletas: tuple[int, ...]
    grupos_activos: tuple
    grupos_residuales: tuple
    excluidos_activos: tuple[bytes, ...]
    excluidos_residuales: tuple[bytes, ...]
    importacion_autorizada: bool = False


def separar_alcance(conceptos, relaciones, *, raiz):
    """Raíz explícita; conserva recursos compartidos y no sigue otras raíces.

    Una referencia incompleta se registra aunque el código exista. La visita
    termina incluso con ciclos; no certifica que la jerarquía sea editable.
    """
    mapa = {c.codigo: c for c in conceptos}
    if len(mapa) != len(conceptos) or raiz not in mapa or mapa[raiz].clase is not None or mapa[raiz].precio_0 is None:
        raise ValueError('Raíz económica no contrastada.')
    grupos = defaultdict(list)
    for r in relaciones:
        grupos[r.padre].append(r)
    vistos = set()
    incompletas = []
    cola = deque([raiz])
    while cola:
        k = cola.popleft()
        if k in vistos:
            continue
        vistos.add(k)
        for r in grupos[k]:
            if not r.referencia_completa or r.hijo not in mapa:
                incompletas.append(r.posicion)
            cola.append(r.hijo)
    activos = vistos & mapa.keys()
    auditoria, excluidos = auditar_grupos(conceptos, relaciones)
    return AlcanceEconomico(raiz, tuple(sorted(activos)), tuple(sorted(mapa.keys()-activos)),
        tuple(sorted(vistos-mapa.keys())), tuple(sorted(incompletas)),
        tuple(x for x in auditoria if x.codigo in activos),
        tuple(x for x in auditoria if x.codigo not in activos),
        tuple(x for x in excluidos if x in activos),
        tuple(x for x in excluidos if x not in activos))


def auditar_alcance_moderno(datos, *, raiz):
    indice = leer_indice_conceptos(datos)
    if (indice.familia, indice.revision) not in ((12, 9), (12, 11)):
        raise ValueError('Variante de alcance no contrastada.')
    return separar_alcance(leer_campos_conceptos(datos),
        leer_relaciones_modernas(datos, revision=True), raiz=raiz)
