# SPDX-License-Identifier: GPL-3.0-or-later
"""Contraste de relaciones de capítulos IC v17 y exportación BC3 certificada.

Recibe registros primarios desindexados y un modelo de leer_bc3. No importa,
no asigna a presupuestos anteriores los valores de una exportación final.
"""
from dataclasses import dataclass
from decimal import Decimal as D, ROUND_HALF_UP, localcontext
import re
from core.certificacion_nativa_v6 import (
    VarianteNoContrastada, exigir, numero, centimos, leer_condiciones_v24,
    leer_medicion_v6, leer_resumen_v6,
)


@dataclass(frozen=True)
class RelacionV17:
    hijo: bytes
    factor: D
    cantidad: D
    cantidad_alternativa: D
    medicion: bytes | None
    metadatos: bytes


@dataclass(frozen=True)
class CapituloV17:
    tipo: int
    precio: D
    precio_alternativo: D
    relaciones: tuple[RelacionV17, ...]
    registro: bytes


class _Cursor:
    def __init__(self, b):
        self.b = b
        self.p = 0

    def leer(self, n):
        exigir(0 <= n <= len(self.b)-self.p, 'Registro IC v17 truncado.')
        s = self.b[self.p:self.p+n]
        self.p += n
        return s

    def entero(self, n=4):
        return int.from_bytes(self.leer(n), 'little')

    def texto(self):
        return self.leer(self.entero(2))


def _cabecera(b):
    c = _Cursor(b)
    exigir(c.leer(4) == b'\x11\0\0\0', 'Concepto IC v17 no contrastado.')
    n = c.entero()
    exigir(n <= 100000, 'Identificadores IC v17 fuera de alcance.')
    c.leer(4*n)
    c.texto()  # unidad
    flags = c.leer(7)
    c.texto(); c.texto()  # resumen y descripción
    return c, flags[1]


def leer_capitulo_v17(b, *, variantes_presupuesto=False):
    c, tipo = _cabecera(b)
    exigir(tipo in (3, 7), 'Concepto IC v17 no es capítulo.')
    h = c.leer(52)
    n = int.from_bytes(h[48:52], 'little')
    exigir(n <= 100000 and n <= (len(b)-c.p)//57,
            'Número de relaciones IC v17 no contrastado.')
    rs = []
    tipos = (b'\x29\0',b'\x23\0',b'\x20\0')
    if variantes_presupuesto:
        # Tablas modernas contrastadas también con exportaciones de presupuesto.
        tipos += (b'\x21\0',b'\x22\0',b'\x2b\0')
    for _ in range(n):
        exigir(c.entero(1) == 1, 'Indicador de hijo IC v17 no contrastado.')
        hijo = c.texto()
        exigir(hijo and b'\0' not in hijo, 'Código de hijo IC v17 inválido.')
        fijo = c.leer(53)
        exigir(fijo[2:4] in tipos,
                'Tipo de relación IC v17 no contrastado.')
        factor, q, q_alt = (numero(fijo,i) for i in (6,14,22))
        flag = c.entero(1)
        ref = None
        if flag == 1:
            ref = c.texto()
            exigir(re.fullmatch(rb'MEDIC_[0-9]{8}',ref) and c.leer(2) == bytes(2),
                    'Referencia MEDIC v17 inválida.')
        else:
            exigir(flag == 0, 'Indicador de medición IC v17 no contrastado.')
        extension = 4 if variantes_presupuesto and flag==0 and fijo[2:4] in (b'\x21\0',b'\x22\0',b'\x23\0') else 2
        exigir(c.leer(extension) == bytes(extension), 'Extensión de relación IC v17 no contrastada.')
        rs.append(RelacionV17(b'IC'+hijo,factor,q,q_alt,ref,fijo))
    cola = c.leer(len(b)-c.p)
    exigir(cola == bytes(8) or (len(cola)==20 and cola[:8]==b'\0\0\0\1\1\0\0\0'
            and cola[-4:]==bytes(4)), 'Pie de capítulo IC v17 no contrastado.')
    return CapituloV17(tipo, numero(h,5), numero(h,13), tuple(rs), b)


def _decimal(v):
    exigir(v is not None, 'Valor de contraste ausente.')
    x = D(str(v))
    exigir(x.is_finite() and abs(x) <= D(10)**15, 'Magnitud de contraste inválida.')
    return x


def contrastar_certificacion_v17(registros, bc3):
    """Compara la última certificación declarada, sin inferir otras versiones."""
    exigir(b'DG_DATCERTIF' in registros and b'DG_DATOSBDARQ' in registros,
            'No existe cabecera de certificación o condiciones.')
    periodos = leer_resumen_v6(registros[b'DG_DATCERTIF'])
    exigir(periodos, 'No hay periodos certificados.')
    econ = registros[b'DG_DATOSBDARQ']
    condiciones = leer_condiciones_v24(econ)
    ci = numero(econ,43)  # contrastado con ~K y los precios de esta exportación
    exigir(0 <= ci <= 100, 'Indirectos fuera de alcance.')
    caps = {}
    for k,b in registros.items():
        if k.startswith(b'IC'):
            c,t = _cabecera(b)
            if t in (3,7):caps[k] = leer_capitulo_v17(b)
    raices = [k for k,c in caps.items() if c.tipo==7]
    exigir(len(raices)==1 and bc3['raiz'], 'Raíz no inequívoca.')
    raiz = raices[0]
    # No se admite deducir código por posición ni una coincidencia de importe.
    def codigo(k):
        return bc3['raiz'] if k==raiz else k[2:].decode('cp1252')
    d = bc3['descomp']; cs = bc3['conceptos']; origen = bc3['k_origen']
    pp = {'ci':ci,'gg':condiciones.gastos_generales,'bi':condiciones.beneficio_industrial,
          'iva':condiciones.impuesto}
    dif_pct = {x:None if origen[x]['valor'] is None else _decimal(origen[x]['valor'])-v
               for x,v in pp.items()}
    prec = bc3['decimales_medicion']
    exigir(isinstance(prec,int) and 0 <= prec <= 6, 'Precisión BC3 no válida.')
    def qred(v):return v.quantize(D(1).scaleb(-prec),rounding=ROUND_HALF_UP)
    referencias = set()
    filas = []; capitulos = []; visitados = set()
    def recorrer(clave,pila):
        exigir(clave in caps and clave not in pila and clave not in visitados
                and len(pila)<64, 'Jerarquía de capítulos no inequívoca.')
        visitados.add(clave)
        cap = caps[clave]; p = codigo(clave)
        exigir(p in cs and p in d, 'Capítulo BC3 ausente.')
        relaciones = d[p]
        exigir([codigo(r.hijo) for r in cap.relaciones] == [r[0] for r in relaciones],
                'Relaciones BC3 no coinciden en código y orden.')
        subtotal = D(0)
        for nr, br in zip(cap.relaciones, relaciones):
            exigir(nr.hijo in registros, 'Hijo nativo ausente.')
            h = codigo(nr.hijo)
            exigir(nr.factor==1 and _decimal(br[1])==1, 'Factor no contrastado.')
            if nr.hijo in caps:
                exigir(nr.medicion is None and nr.cantidad==1 and _decimal(br[2])==1,
                        'Cantidad o medición de capítulo no contrastada.')
                subtotal += recorrer(nr.hijo,pila|{clave})
                continue
            exigir(nr.medicion in registros and nr.medicion not in referencias
                    and h in cs, 'Referencia de medición ausente o ambigua.')
            referencias.add(nr.medicion)
            m = leer_medicion_v6(registros[nr.medicion])
            exigir(m.importe is not None, 'Partida sin certificación; exportación final no contrastada.')
            qb = _decimal(br[2])
            pbc = _decimal(cs[h]['precio'])
            pb = centimos(pbc*(1+ci/100))
            bm = [x for x in bc3['mediciones'] if x['padre']==p and x['hijo']==h]
            exigir(len(bm)<=1, 'Medición BC3 ambigua.')
            qm = None if not bm or bm[0]['total'] is None else _decimal(bm[0]['total'])
            imp = centimos(qb*pb)
            subtotal += imp
            filas.append({'padre':p,'codigo':h,'referencia':nr.medicion,
                          'cantidad_nativa':nr.cantidad,'cantidad_alternativa':nr.cantidad_alternativa,
                          'cantidad_medicion':m.puestos[-1].cantidad,'cantidad_bc3':qb,
                          'cantidad_bc3_m':qm,'precio_nativo':m.precio,'precio_bc3_directo':pbc,
                          'precio_bc3_con_indirectos':pb,'importe_nativo':m.importe,'importe_bc3':imp,
                          'diferencia_cantidad_ic':qred(nr.cantidad)-qred(qb),
                          'diferencia_cantidad_medic':qred(m.puestos[-1].cantidad)-qred(qb),
                          'diferencia_cantidad_m':None if qm is None else qred(qm)-qred(qb),
                          'diferencia_precio':m.precio-pb,'diferencia_importe':m.importe-imp})
        declarado_bc3 = _decimal(cs[p]['precio'])
        capitulos.append({'codigo':p,'nativo':cap.precio,'bc3':declarado_bc3,
                          'calculado':subtotal,'diferencia_nativo':centimos(cap.precio)-subtotal,
                          'diferencia_bc3':centimos(declarado_bc3)-subtotal})
        return subtotal
    with localcontext() as ctx:
        ctx.prec=60
        total=recorrer(raiz,set())
    exigir(referencias=={k for k in registros if k.startswith(b'MEDIC_')} and visitados==set(caps),
            'Capítulos o mediciones quedan sin asociación.')
    return {'filas':tuple(filas),'capitulos':tuple(capitulos),'total':total,
            'total_declarado':periodos[-1].acumulado,'diferencia_total':total-periodos[-1].acumulado,
            'porcentajes_nativos':pp,'diferencias_porcentajes':dif_pct,
            'diferencias_porcentajes_6d':{x:None if v is None else v.quantize(D('.000001'),rounding=ROUND_HALF_UP)
                                         for x,v in dif_pct.items()},
            'importacion_autorizada':False}
