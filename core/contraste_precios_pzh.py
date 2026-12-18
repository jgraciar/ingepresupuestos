# SPDX-License-Identifier: GPL-3.0-or-later
"""Contraste por identidad física, incluyendo códigos truncados de PZH.

No cambia el código nativo ni completa precios o cantidades ausentes. Los
resultados son evidencia documental, no una autorización de importación.
"""
from collections import Counter, defaultdict
from dataclasses import dataclass
from decimal import Decimal as D, InvalidOperation
import hashlib
from core.lector_cyp import FormatoCYPInvalido
from core.importes_certificados_pzh import leer_conceptos_economicos_pzh
from core.relaciones_pzh import leer_relaciones_pzh
from core.contraste_relaciones_pzh import _descomposiciones, contrastar_relaciones_pzh


@dataclass(frozen=True)
class PrecioContrastado:
    identificador: int
    codigo_nativo: bytes
    codigo_bc3: bytes | None
    precio_nativo: D | None
    precio_bc3: D | None
    estado: str


@dataclass(frozen=True)
class ContrastePreciosPZH:
    sha256_pzh: str
    sha256_bc3: str
    conceptos: tuple[PrecioContrastado, ...]
    importacion_autorizada: bool = False


def _conceptos_bc3(bc3):
    if (not isinstance(bc3, bytes) or len(bc3)>256*1024*1024
            or not bc3.lstrip(b'\xef\xbb\xbf \r\n').startswith(b'~V|')):
        raise FormatoCYPInvalido('BC3 de contraste fuera de alcance.')
    cs={}
    for linea in bc3.splitlines():
        if not linea.startswith(b'~C|'):continue
        p=linea.split(b'|')
        if len(p)<5 or not p[1] or b'\\' in p[1]:
            raise FormatoCYPInvalido('Concepto BC3 no contrastado.')
        k=p[1].rstrip(b'#')
        if not k or k in cs:raise FormatoCYPInvalido('Código BC3 duplicado.')
        try:
            if len(p[4])>64:raise ValueError
            v=D(p[4].decode('ascii')) if p[4] else None
            if v is not None and (not v.is_finite() or abs(v)>10**15):raise ValueError
        except (InvalidOperation,ValueError) as e:
            raise FormatoCYPInvalido('Precio BC3 no contrastado.') from e
        cs[k]=(p[2],p[3],v)
    if not cs:raise FormatoCYPInvalido('BC3 sin conceptos.')
    return cs


def contrastar_precios_pzh(datos,bc3):
    cs=_conceptos_bc3(bc3)
    por_prefijo=defaultdict(list)
    for k in cs:por_prefijo[k[:13]].append(k)
    candidatos=[]
    for c in leer_conceptos_economicos_pzh(datos):
        ks=por_prefijo[c.codigo]
        ks=[x for x in ks if cs[x][:2]==(c.unidad or b'',c.resumen or b'')]
        k=ks[0] if len(ks)==1 else None
        candidatos.append((c,k))
    usos=Counter(k for _,k in candidatos if k is not None)
    resultado=[]
    for c,k in candidatos:
        if k is None or usos[k]!=1:
            k=None;p=None;estado='identidad_no_conciliada'
        else:
            p=cs[k][2]
            if c.precio is None:
                estado='ausente_frente_a_cero' if p==0 else 'ausente_en_ambos' if p is None else 'discrepancia'
            elif p is not None and abs(c.precio-p)<=D('0.0000000001'):
                # El contraste admite la precisión textual de la exportación,
                # sin confundirla con el redondeo monetario a céntimos.
                estado='conciliado'
            else:estado='discrepancia'
        resultado.append(PrecioContrastado(c.identificador,c.codigo,k,c.precio,p,estado))
    return ContrastePreciosPZH(hashlib.sha256(datos).hexdigest(),
        hashlib.sha256(bc3).hexdigest(),tuple(resultado))


def auditar_relaciones_economicas_pzh(datos,bc3):
    """Compara grupos completos sin usar el orden BC3 como orden nativo.

    La resolución de colisiones requiere el contraste estricto preexistente.
    Si el grupo no es unívoco, se registra como no conciliado en su totalidad.
    """
    precios=contrastar_precios_pzh(datos,bc3)
    codigos=defaultdict(list)
    for c in precios.conceptos:
        codigos[c.codigo_nativo].append(c.codigo_bc3)
    unicos={k:v[0] for k,v in codigos.items() if len(v)==1 and v[0] is not None}
    colisiones={x.identificador:x.hijo_contrastado for x in contrastar_relaciones_pzh(datos,bc3).relaciones}
    fuente=defaultdict(list)
    for r in leer_relaciones_pzh(datos):fuente[r.padre].append(r)
    ref=_descomposiciones(bc3)
    estados=Counter(); discrepancias=[];orden_distinto=[]
    for k,rs in fuente.items():
        rr=ref.get(unicos.get(k))
        filas=[(r,colisiones.get(r.identificador,unicos.get(r.hijo))) for r in sorted(rs,key=lambda x:x.orden)]
        ks=[h for _,h in filas]
        if rr is None or len(rr)!=len(filas) or None in ks or len(set(ks))!=len(ks) or set(ks)!={h for h,_ in rr} or len({h for h,_ in rr})!=len(rr):
            estados['grupo_no_conciliado']+=len(rs);continue
        if ks!=[h for h,_ in rr]:orden_distinto.append(k)
        cantidades=dict(rr)
        for r,h in filas:
            q=r.cantidad_presupuesto;p=cantidades[h]
            if q==p:estados['conciliado']+=1
            elif q is None and p==0:estados['ausente_frente_a_cero']+=1
            else:
                estados['discrepancia']+=1
                discrepancias.append((r.identificador,k,r.hijo,h,q,p))
    return {'grupos':len(fuente),'relaciones':sum(map(len,fuente.values())),
        'estados':dict(estados),'grupos_orden_distinto':tuple(orden_distinto),
        'discrepancias':tuple(discrepancias),'importacion_autorizada':False}
