# SPDX-License-Identifier: GPL-3.0-or-later
"""Presupuesto con capítulos IC v17, partidas IC v16 y referencias MEDCER.

Lectura de la variante histórica contrastada, no conversión ni persistencia.
Las estructuras económicas secundarias se contrastan como hipótesis, no
se etiquetan como venta, estudio, ejecución ni certificación.
"""
from dataclasses import dataclass
from decimal import Decimal as D, ROUND_HALF_UP, localcontext
import re
from core.certificacion_nativa_v6 import exigir, numero, centimos
from core.contraste_certificacion_v17 import _Cursor, _cabecera
from core.contraste_presupuesto_ic17 import _a_centimos
from core.economia_nativa_v24 import leer_economia_v24
from core.vinculos_medicion_ic17 import auditar_vinculos_medicion_ic17

_MEDCER = re.compile(rb'MEDCER[ 0-9]{8}')
# Estructuras completas de pie observadas; no se atribuye semántica
# a sus indicadores o textos.
_PIES = (bytes(8), b'\1\1'+bytes(18),
         b'\1\1'+bytes(14)+b'\1\1'+bytes(8),
         b'\1\1'+bytes(14)+b'\1\1'+bytes(3)+b'\2\0No'+bytes(3))


@dataclass(frozen=True)
class RelacionHistorica:
    hijo: bytes
    factor: D
    cantidad: D
    cantidad_alternativa: D
    cuarto_valor: D
    cantidad_auxiliar: D | None
    medicion: bytes | None
    metadatos: bytes
    extension: bytes


@dataclass(frozen=True)
class CapituloHistorico:
    tipo: int
    precios: tuple[D,D,D]
    relaciones: tuple[RelacionHistorica,...]
    etiqueta_cabecera: bytes | None
    cabecera: bytes
    pie: bytes
    registro: bytes


@dataclass(frozen=True)
class PartidaV16:
    unidad: bytes
    resumen: bytes
    descripcion: bytes
    precios: tuple[D,D,D]
    registro: bytes


def leer_partida_v16(b):
    c=_Cursor(b)
    exigir(c.leer(4)==b'\x10\0\0\0','Versión de partida histórica no contrastada.')
    exigir(c.entero()==0,'Identificadores en partida histórica fuera de alcance.')
    unidad=c.texto()
    exigir(c.leer(7)==bytes.fromhex('00020000060100'),
           'Indicadores de partida IC v16 no contrastados.')
    resumen=c.texto(); descripcion=c.texto()
    h=c.leer(29)
    precios=tuple(numero(h,5+8*i) for i in range(3))
    return PartidaV16(unidad,resumen,descripcion,precios,b)


def leer_capitulo_historico(b):
    """No reutiliza el parser moderno ni busca hijos por el importe."""
    c,tipo=_cabecera(b)
    exigir(tipo in (3,7),'Tipo de capítulo histórico no contrastado.')
    ini=c.p
    h=c.leer(48)
    precios=tuple(numero(h,5+8*i) for i in range(3))
    etiqueta=None
    exigir(h[44:48] in (bytes(4),b'\1\0\0\0'),
           'Indicador histórico de cabecera no contrastado.')
    if h[44:48]==b'\1\0\0\0':
        exigir(c.leer(2)==b'\0\1','Extensión de cabecera histórica inválida.')
        etiqueta=c.texto()
        exigir(etiqueta in (b'CRL',b'CCS'),'Etiqueta histórica no contrastada.')
    n=c.entero()
    exigir(0<n<=100000 and n<=(len(b)-c.p)//57,'Número de relaciones histórico inválido.')
    cab=b[ini:c.p]
    relaciones=[]
    for _ in range(n):
        exigir(c.entero(1)==1,'Indicador de hijo histórico inválido.')
        hijo=c.texto()
        exigir(hijo and b'\0' not in hijo,'Código de hijo histórico inválido.')
        fijo=c.leer(53)
        exigir(fijo[2:4] in (b'\x21\0',b'\x23\0',b'\x29\0',b'\x2b\0')
               and fijo[4:6]==bytes(2),'Tipo de relación histórica no contrastado.')
        f,q,qa,q4=(numero(fijo,i) for i in (6,14,22,30))
        inicio=c.p
        flag=c.entero(1)
        ref=None; auxiliar=None
        if flag==1:
            exigir(fijo[2:4] in (b'\x21\0',b'\x23\0') and fijo[-1:]==b'\1'
                   and c.leer(3)==bytes(3),'Indicador histórico MEDCER inválido.')
            auxiliar=numero(c.leer(8),0)
            exigir(c.entero(1)==1,'Indicador de referencia histórica inválido.')
            ref=c.texto()
            exigir(_MEDCER.fullmatch(ref) and c.leer(2)==bytes(2),
                   'Referencia histórica MEDCER inválida.')
        else:
            exigir(flag==0 and fijo[-1:]==b'\0' and fijo[2:4] in (b'\x29\0',b'\x2b\0'),
                   'Relación de subcapítulo histórica no contrastada.')
        exigir(c.leer(1)==bytes(1),'Extensión histórica de relación inválida.')
        extension=c.entero(1)
        if extension==1:
            exigir(c.leer(24)==bytes.fromhex('000000000000f03f')+bytes(16),
                   'Valores de extensión histórica no contrastados.')
        else:
            exigir(extension==0 and ref is None,'Indicador de extensión histórica inválido.')
        relaciones.append(RelacionHistorica(b'IC'+hijo,f,q,qa,q4,auxiliar,ref,fijo,b[inicio:c.p]))
    pie=c.leer(len(b)-c.p)
    exigir(pie in _PIES,'Pie de capítulo histórico no contrastado.')
    return CapituloHistorico(tipo,precios,tuple(relaciones),etiqueta,cab,pie,b)


def _red(p):
    x=_a_centimos(p)
    exigir(x is not None,'Precio histórico no contrastado a céntimos.')
    return x


def contrastar_presupuesto_historico(registros):
    """Contrasta las dos estructuras de precio con candidatos económicos.

    Se exige correspondencia completa con los vínculos MEDCER leídos por
    el lector independiente de ventanas, sin inferir asociaciones.
    La segunda estructura usa el mismo porcentaje únicamente como escenario,
    porque los tres porcentajes de coste configurados son iguales.
    """
    with localcontext() as ctx:
        ctx.prec=60
        return _contrastar(registros)


def _contrastar(registros):
    raiz=b'IC\x01'
    exigir(raiz in registros and b'DG_DATOSBDARQ' in registros,
           'Falta raíz histórica o configuración económica.')
    econ=leer_economia_v24(registros[b'DG_DATOSBDARQ'])
    exigir(econ.etiqueta_impuesto in (b'',b'IVA',b'TVA'),
           'Impuesto histórico no contrastado.')
    p0,p1,p2=(x.quantize(D('.000001'),rounding=ROUND_HALF_UP) for x in econ.porcentajes_costes)
    # No se extrapola la segunda estructura a porcentajes diferentes.
    exigir(p0==p1==p2,'Porcentajes de coste históricos distintos no contrastados.')
    refs={k for k in registros if _MEDCER.fullmatch(k)}
    exigir(refs and not any(re.fullmatch(rb'MEDIC_[0-9]{8}',k) for k in registros),
           'Familia de mediciones histórica no inequívoca.')
    a=auditar_vinculos_medicion_ic17({k:(b,b'') for k,b in registros.items()})
    exigir(set(a['vinculadas'])==refs and not a['ambiguas'] and not a['errores']
           and not a['mediciones_ausentes'], 'Vínculos históricos no conciliados.')
    caps={}; partidas={}
    # Inventario de todos los capítulos y partidas presupuestarias. Otros
    # conceptos IC v16 se conservan en origen (recursos/descompuestos).
    for k,b in registros.items():
        if not k.startswith(b'IC'):continue
        if b[:4]==b'\x11\0\0\0':
            c,t=_cabecera(b)
            exigir(t in (3,7),'Tipo IC v17 no contrastado en obra mixta.')
            caps[k]=leer_capitulo_historico(b)
        elif b[:4]==b'\x10\0\0\0':
            c=_Cursor(b);c.leer(4);n=c.entero()
            exigir(n<=100000,'Identificadores IC v16 fuera de alcance.')
            c.leer(4*n);c.texto();flags=c.leer(7)
            if flags[1]==2:partidas[k]=leer_partida_v16(b)
            else:exigir(flags[1] in (16,32,48,64,112,128),
                        'Tipo IC v16 desconocido en obra mixta.')
        else:exigir(False,'Versión IC desconocida en obra mixta.')
    visitados=set(); refs_usadas=set(); partidas_usadas=set(); filas=[]; capitulos=[]
    exigir({k for k,v in caps.items() if v.tipo==7}=={raiz},
           'Raíz histórica no inequívoca.')
    def recorrer(k,pila):
        exigir(k in caps and k not in visitados and k not in pila and len(pila)<64,
               'Capítulo histórico ausente, repetido o cíclico.')
        visitados.add(k)
        cap=caps[k]
        declarado=tuple(_red(x) for x in cap.precios)
        # 0/1: primera estructura, 2/3: segunda. La tercera permanece sin
        # interpretar; en estas muestras es cero en toda la jerarquía.
        exigir(declarado[2]==0,'Tercera estructura histórica no contrastada.')
        sumas=[D(0)]*4
        for r in cap.relaciones:
            exigir(r.factor==1 and r.cantidad==r.cantidad_alternativa,
                   'Factor o cantidades de estructuras históricas no contrastados.')
            if r.hijo in caps:
                exigir(r.medicion is None and r.cantidad==1 and caps[r.hijo].tipo==3,
                       'Relación histórica de subcapítulo inválida.')
                vals=recorrer(r.hijo,pila|{k})
            else:
                exigir(r.hijo in partidas and r.medicion in refs and r.medicion not in refs_usadas,
                       'Partida o referencia histórica ausente/duplicada.')
                v=a['vinculadas'][r.medicion]
                exigir(v.padre==k and v.hijo==r.hijo and v.valores==(
                    r.factor,r.cantidad,r.cantidad_alternativa,r.cuarto_valor),
                    'Ventana de vínculo MEDCER y relación histórica no coinciden.')
                refs_usadas.add(r.medicion);partidas_usadas.add(r.hijo)
                p=partidas[r.hijo]
                pr=tuple(_red(x) for x in p.precios)
                exigir(pr[2]==0,'Tercera estructura de precio histórico no contrastada.')
                q=r.factor*r.cantidad
                unit0=centimos(pr[0]*(1+p0/100));unit1=centimos(pr[1]*(1+p0/100))
                vals=(centimos(q*pr[0]),centimos(q*unit0),centimos(q*pr[1]),centimos(q*unit1))
                filas.append({'padre':k,'partida':r.hijo,'referencia':r.medicion,
                              'factor':r.factor,'rendimiento':r.cantidad,'cantidad':q,
                              'cantidad_alternativa':r.cantidad_alternativa,
                              'cantidad_auxiliar':r.cantidad_auxiliar,
                              'cuarto_valor_relacion':r.cuarto_valor,
                              'contraste_medicion':a['comparaciones'].get(r.medicion),
                              'precios_originales':p.precios,'precio_directo':pr[0],
                              'precio_con_coste_candidato':unit0,
                              'importe_directo':vals[0],'importe_con_coste_candidato':vals[1],
                              'precio_segunda_estructura':pr[1],
                              'precio_segunda_con_coste_candidato':unit1,
                              'importe_segunda_directo':vals[2],'importe_segunda_con_coste_candidato':vals[3]})
            sumas=[x+y for x,y in zip(sumas,vals)]
        capitulos.append({'codigo':k,'precios_originales':cap.precios,'declarado':declarado[0],
                          'directo':sumas[0],'con_coste_candidato':sumas[1],
                          'diferencia_directo':declarado[0]-sumas[0],
                          'diferencia_con_coste_candidato':declarado[0]-sumas[1],
                          'segunda_declarada':declarado[1],'segunda_directo':sumas[2],
                          'segunda_con_coste_candidato':sumas[3],
                          'segunda_diferencia_directo':declarado[1]-sumas[2],
                          'segunda_diferencia_con_coste_candidato':declarado[1]-sumas[3]})
        return sumas
    vals=recorrer(raiz,set())
    exigir(visitados==set(caps) and refs_usadas==refs and partidas_usadas==set(partidas),
           'Capítulos, mediciones o partidas históricas fuera de la jerarquía.')
    def estado(directa,coste):
        cd=all(not c[directa] for c in capitulos); cc=all(not c[coste] for c in capitulos)
        return ('indeterminado_ambos' if cd and cc else 'coincide_con_coste_candidato' if cc
                else 'coincide_directo' if cd else 'diferencia')
    return {'estado':estado('diferencia_directo','diferencia_con_coste_candidato'),
            'estado_segunda_estructura':estado('segunda_diferencia_directo','segunda_diferencia_con_coste_candidato'),
            'total_directo':vals[0],'total_con_coste_candidato':vals[1],
            'total_declarado':capitulos[-1]['declarado'],
            'segunda_total_directo':vals[2],'segunda_total_con_coste_candidato':vals[3],
            'segunda_total_declarado':capitulos[-1]['segunda_declarada'],
            'configuracion':econ,'coste_candidato':p0,'filas':tuple(filas),
            'capitulos':tuple(capitulos),'version_mixta':True,'importacion_autorizada':False}
