# SPDX-License-Identifier: GPL-3.0-or-later
"""Auditoría de obras MEN con contenedor CFB v3, sin importar ni ejecutar.

La variante observada usa tablas fijas de conceptos/relaciones, listas de
huecos y bloques indexados. Los campos opacos, las referencias especiales
y los bloques originales se preservan sin darles una semántica supuesta.
"""
from collections import defaultdict
from dataclasses import dataclass
from decimal import Decimal, ROUND_HALF_UP, localcontext
import math
import struct
from core.contenedor_cfb import leer_cfb, CFBInvalido
from core.compresion_men import descomprimir_men


@dataclass(frozen=True)
class ConceptoMEN:
    id: int
    codigo: bytes
    unidad: bytes
    resumen: bytes
    precio: Decimal
    cantidad_agregada: Decimal
    registro: bytes


@dataclass(frozen=True)
class RelacionMEN:
    id: int
    padre: int
    hijo: int
    codigo_hijo: bytes
    cantidad: Decimal
    referencia_resuelta: bool
    registro: bytes


@dataclass(frozen=True)
class BloqueMEN:
    id: int
    longitud_original: int
    atributos: tuple[int, int, int]
    contenido: bytes

    @property
    def comprimido(self):
        return self.longitud_original != len(self.contenido)


@dataclass(frozen=True)
class LecturaMEN:
    conceptos: tuple[ConceptoMEN, ...]
    relaciones: tuple[RelacionMEN, ...]
    huecos_conceptos: int
    huecos_relaciones: int
    textos: tuple[BloqueMEN, ...]
    bloques_medicion: tuple[BloqueMEN, ...]
    cabecera_opaca: bytes
    importacion_autorizada: bool = False


def _exigir(cond, msg):
    if not cond:
        raise CFBInvalido(msg)


def _cadena(b):
    return b.split(b'\0', 1)[0]


def _decimal(b, i):
    x = struct.unpack_from('<d', b, i)[0]
    _exigir(math.isfinite(x) and abs(x) <= 10**15, 'Magnitud MEN inválida.')
    return Decimal(str(x))


def _tabla(s, nombre, ancho, cabecera, campo_libre):
    b = s.get((nombre,)); c = s.get(('c'+nombre,))
    _exigir(b is not None and c is not None and len(c) == cabecera
            and len(b)%ancho == 0, 'Tabla fija MEN no contrastada.')
    n, w = struct.unpack_from('<2I', c)
    slots = len(b)//ancho
    _exigir(w == ancho and n <= slots <= 1_000_000, 'Tamaño de tabla MEN incoherente.')
    libres = []; vistos = set(); q = struct.unpack_from('<I', c, campo_libre)[0]
    while q:
        _exigir(1 <= q <= slots and q not in vistos, 'Lista de huecos MEN inválida.')
        r = (q-1)*ancho
        _exigir(struct.unpack_from('<I', b, r)[0] == 0, 'Hueco MEN marcado activo.')
        libres.append(q); vistos.add(q)
        q = struct.unpack_from('<I', b, r+4)[0]
    _exigir(n+len(libres) == slots, 'Recuento de huecos MEN incoherente.')
    return b, vistos, n


def _bloques(s, nombre):
    b = s.get((nombre,)); i = s.get(('i'+nombre,)); j = s.get(('j'+nombre,))
    if b is None:
        _exigir(i is None and j is None, 'Índice de bloques sin tabla MEN.')
        return ()
    _exigir((i is None) != (j is None) and len(b) >= 32,
            'Índice de bloques MEN ausente o ambiguo.')
    magic = (123456789, 987654321)
    _exigir(struct.unpack_from('<2I', b) == magic, 'Cabecera de bloques MEN no contrastada.')
    if i is not None:
        _exigir(len(i)%4 == 0, 'Índice directo MEN truncado.')
        pares = ((q//4+1, struct.unpack_from('<I', i, q)[0]) for q in range(0,len(i),4))
    else:
        _exigir(len(j)%8 == 0, 'Índice disperso MEN truncado.')
        pares = struct.iter_unpack('<2I', j)
    intervalos = []; ids = set(); resultado = []
    for id_, off in pares:
        if not off:
            _exigir(i is not None, 'Puntero nulo en índice disperso MEN.')
            continue
        _exigir(id_ > 0 and id_ not in ids and 32 <= off <= len(b)-32 and off%32 == 0,
                'Referencia de bloque MEN inválida.')
        a, c, u, ident, original, guardado, v, w = struct.unpack_from('<8I', b, off)
        fin = off+32+guardado
        _exigir((a,c) == magic and ident == id_ and fin <= len(b)
                and original <= 128*1024*1024, 'Longitud o identidad de bloque MEN inválida.')
        intervalos.append((off,fin)); ids.add(id_)
        resultado.append(BloqueMEN(id_,original,(u,v,w),b[off+32:fin]))
    intervalos.sort()
    _exigir(all(z <= a for (_,z),(a,_) in zip(intervalos,intervalos[1:])),
            'Bloques MEN solapados.')
    return tuple(resultado)


def leer_men(datos):
    """Recupera originales y verifica identidad, huecos e índice de hijos.

    La decodificación del contenido se realiza por separado.
    Las referencias de concepto especiales se devuelven marcadas como no
    resueltas; nunca se sustituyen por un concepto inventado.
    """
    s = leer_cfb(datos)
    c, lc, nc = _tabla(s,'30000',148,20,12)
    r, lr, nr = _tabla(s,'20000',100,16,8)
    i = s.get(('i30000',)); cab = s.get(('50000','GENCAB'))
    _exigir(i is not None and len(i)==20*nc and cab is not None
            and struct.unpack_from('<I',s[('c30000',)],8)[0]==16,
            'Índice de conceptos MEN no contrastado.')
    cs = {}; codigos = set()
    for q in range(0,len(i),20):
        id_ = struct.unpack_from('<I',i,q)[0]; k = _cadena(i[q+4:q+20])
        _exigir(1 <= id_ <= len(c)//148 and id_ not in lc and id_ not in cs
                and k and k not in codigos, 'Identidad de concepto MEN inválida.')
        b = c[(id_-1)*148:id_*148]
        _exigir(k == _cadena(b[4:20]) and struct.unpack_from('<I',b)[0]!=0,
                'Código o estado de concepto MEN no corroborado.')
        cs[id_] = ConceptoMEN(id_,k,_cadena(b[20:25]),_cadena(b[25:71]),
                              _decimal(b,124),_decimal(b,132),b)
        codigos.add(k)
    rs = {}; por_padre = defaultdict(list)
    for id_ in range(1,len(r)//100+1):
        if id_ in lr:
            continue
        b = r[(id_-1)*100:id_*100]; estado, padre, hijo = struct.unpack_from('<3I',b);k = _cadena(b[12:28])
        _exigir(estado != 0 and padre in cs and k, 'Relación MEN sin padre o clave.')
        resuelta = hijo in cs and cs[hijo].codigo == k
        rs[id_] = RelacionMEN(id_,padre,hijo,k,_decimal(b,44),resuelta,b)
        por_padre[padre].append(id_)
    _exigir(len(rs)==nr, 'Recuento de relaciones MEN incoherente.')
    # El orden lógico está en el índice de relaciones salientes, no en la
    # posición física. Se comprueba como multiconjunto y se conserva su orden.
    orden = []; grupos = set()
    for bloque in _bloques(s,'40006'):
        _exigir(not bloque.comprimido and len(bloque.contenido)%4==0
                and bloque.id in por_padre and bloque.id not in grupos,
                'Lista de hijos MEN no contrastada.')
        ids = tuple(x[0] for x in struct.iter_unpack('<I',bloque.contenido))
        _exigir(sorted(ids)==sorted(por_padre[bloque.id]),
                'Índice de relaciones salientes MEN incoherente.')
        orden.extend(ids); grupos.add(bloque.id)
    _exigir(grupos==set(por_padre) and len(orden)==len(rs), 'Índice de hijos MEN incompleto.')
    textos = _bloques(s,'40000'); mediciones = _bloques(s,'41000')
    _exigir(all(b.id in cs for b in textos) and all(b.id in rs for b in mediciones),
            'Bloque MEN asociado a registro inactivo.')
    return LecturaMEN(tuple(cs.values()),tuple(rs[i] for i in orden),len(lc),len(lr),
                      textos,mediciones,cab)


def contenido_men(bloque):
    """Devuelve el contenido lógico sin modificar el bloque original."""
    if bloque.comprimido:
        return descomprimir_men(bloque.contenido, bloque.longitud_original)
    return bloque.contenido


def texto_men(bloque):
    """Texto simple, también comprimido, en página de códigos 1252."""
    try:
        b = contenido_men(bloque)
        if any(x<32 and x not in (9,10,13) for x in b):
            return None
        return b.decode('cp1252')
    except (UnicodeDecodeError, CFBInvalido):
        return None


def contrastar_precios(lectura):
    """Hipótesis de suma de parciales a céntimos; nunca altera los valores."""
    cs = {c.id:c for c in lectura.conceptos}; gs = defaultdict(list)
    for r in lectura.relaciones:gs[r.padre].append(r)
    def r2(v):return v.quantize(Decimal('.01'),rounding=ROUND_HALF_UP)
    out = []
    with localcontext() as ctx:
        ctx.prec=64
        for padre,rs in gs.items():
            c=cs[padre]
            valor = (sum((r2(cs[r.hijo].precio*r.cantidad) for r in rs),Decimal(0))
                     if all(r.referencia_resuelta for r in rs) else None)
            out.append((c.codigo,r2(c.precio),valor))
    return tuple(out)
