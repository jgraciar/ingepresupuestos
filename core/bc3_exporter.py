# SPDX-License-Identifier: GPL-3.0-or-later
"""Escritura del subconjunto económico FIEBDC-3/2024.

Capa independiente del almacenamiento. No convierte automáticamente
porcentajes, precios múltiples, fórmulas ni datos de ejecución.
Referencia: https://www.fiebdc.es/formato-fiebdc/
"""
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
from pathlib import Path
import os
import re
import tempfile


class ErrorExportacionBC3(ValueError):
    pass


@dataclass(frozen=True)
class Concepto:
    codigo: str
    unidad: str
    resumen: str
    precio: Decimal
    tipo: int = 0
    texto: str = ''


@dataclass(frozen=True)
class Componente:
    codigo: str
    factor: Decimal = Decimal(1)
    cantidad: Decimal = Decimal(1)
    porcentajes: tuple = ()  # códigos de porcentajes que cubren esta línea


@dataclass(frozen=True)
class Medicion:
    padre: str
    hijo: str
    posicion: tuple
    total: Decimal
    lineas: tuple = ()  # (comentario, N, L, A, H, parcial)


def _numero(valor, precision):
    try:
        n = Decimal(str(valor))
        if not n.is_finite() or n.adjusted()>18:
            raise ValueError()
        q = n.quantize(Decimal(1).scaleb(-precision), rounding=ROUND_HALF_UP)
        if q != n:
            raise ErrorExportacionBC3(f'{valor}: excede la precisión de {precision} decimales')
        return format(q, 'f')
    except (InvalidOperation, TypeError, ValueError) as e:
        if isinstance(e, ErrorExportacionBC3):
            raise
        raise ErrorExportacionBC3(f'Número no representable: {valor!r}') from e


def _campo(valor, multil=False):
    if not isinstance(valor,str) or any(c in valor for c in ('|','~','\\')):
        raise ErrorExportacionBC3('Campo con separadores reservados')
    if any(ord(c)<32 and c not in ('\t','\r','\n') for c in valor):
        raise ErrorExportacionBC3('Carácter de control no representable')
    if not multil and ('\r' in valor or '\n' in valor):
        raise ErrorExportacionBC3('Salto de línea en campo simple')
    if valor != valor.strip():
        raise ErrorExportacionBC3('Blancos exteriores no representables sin pérdida')
    return valor.replace('\r\n','\n').replace('\r','\n').replace('\n','\r\n')


def _codigo(c):
    if not isinstance(c,str) or not re.fullmatch(r'[A-Za-z0-9ñÑ.$_%&-]{1,20}#{0,2}',c):
        raise ErrorExportacionBC3(f'Código no admitido: {c!r}')
    return c.rstrip('#')


def generar_bc3(conceptos, descomp, mediciones=(), *, divisa='EUR',
                dp=2, dm=2, dr=4, dsp=None, presupuesto=True, gg=0, bi=0, iva=0,
                permitir_redondeo_mixto=False):
    """Genera bytes ANSI, sin truncar ni redondear silenciosamente.

    El adaptador de almacenamiento debe entregar un modelo coherente.
    Admite mediciones ordinarias de hasta cuatro dimensiones. Las
    expresiones de redondeo mixto requieren autorización explícita: la
    persistencia de su regla por línea todavía no está integrada.
    """
    dsp=dm if dsp is None else dsp
    if any(type(n) is not int or not 0<=n<=6 for n in (dp,dm,dr,dsp)):
        raise ErrorExportacionBC3('Precisión fuera de rango')
    if not re.fullmatch('[A-Z]{3}',divisa):
        raise ErrorExportacionBC3('Divisa no admitida')
    conceptos = tuple(conceptos)
    mediciones = tuple(mediciones)
    # DS es el total de la medición; DSP corresponde al subtotal de cada
    # línea. Una planilla importada puede contener parciales redondeados
    # con criterios diferentes. Solo aceptar los que se puedan reproducir
    # exactamente mediante una expresión FIEBDC, sin ajustar cantidades.
    perfiles = {}
    d_dim = max(dm,dsp)
    for m in mediciones:
        pos = tuple(m.posicion)
        if not pos or any(type(n) is not int or n < 1 for n in pos):
            raise ErrorExportacionBC3('Posición de medición inválida')
        for i,linea in enumerate(m.lineas):
            if len(linea) != 6:
                raise ErrorExportacionBC3(f'{m.hijo}, línea {i+1}: formato de medición inválido')
            comentario,*resto=linea
            dims,parcial=resto[:4],resto[4]
            try:
                valores=[Decimal(str(v)) for v in dims if v is not None]
                if any(not v.is_finite() or v.adjusted() > 18 for v in valores):
                    raise ValueError()
                if any(max(0,-v.normalize().as_tuple().exponent)>6 for v in valores):
                    raise ValueError()
            except (InvalidOperation, ValueError, TypeError) as e:
                raise ErrorExportacionBC3(f'{m.hijo}, línea {i+1}: dimensión no representable') from e
            if not valores:
                continue
            if parcial is None:
                raise ErrorExportacionBC3(f'{m.hijo}, línea {i+1}: falta el parcial')
            try:
                esperado=Decimal(str(parcial))
                if not esperado.is_finite() or esperado.adjusted()>18:
                    raise ValueError()
            except (InvalidOperation, ValueError, TypeError) as e:
                raise ErrorExportacionBC3(f'{m.hijo}, línea {i+1}: parcial no representable') from e
            producto=Decimal(1)
            for v in valores:
                producto*=v
                d_dim=max(d_dim,max(0,-v.normalize().as_tuple().exponent))
            try:
                compatibles=[n for n in range(7) if producto.quantize(
                    Decimal(1).scaleb(-n),rounding=ROUND_HALF_UP)==esperado]
            except InvalidOperation as e:
                raise ErrorExportacionBC3(f'{m.hijo}, línea {i+1}: producto no representable') from e
            if not compatibles:
                raise ErrorExportacionBC3(f'{m.hijo}, línea {i+1} ({comentario}): '
                    f'producto {producto}, parcial registrado {esperado}; ningún redondeo de 0 a 6 decimales concilia')
            perfiles[(pos,i)]=compatibles
            dsp=max(dsp,min(compatibles))
    if d_dim>6:
        raise ErrorExportacionBC3('Dimensiones con más de seis decimales')
    cs = {}
    for c in conceptos:
        k = _codigo(c.codigo)
        if k in cs:
            raise ErrorExportacionBC3('Código duplicado: '+k)
        if type(c.tipo) is not int or c.tipo not in (0,1,2,3):
            raise ErrorExportacionBC3('Naturaleza no admitida')
        cs[k] = c
    raices = [k for k,c in cs.items() if c.codigo.endswith('##')]
    if len(raices)!=1:
        raise ErrorExportacionBC3('Debe existir una sola raíz')
    raiz = raices[0]
    relaciones = {}
    for padre,items in descomp.items():
        p = _codigo(padre)
        if p not in cs or p in relaciones:
            raise ErrorExportacionBC3('Padre inexistente o repetido')
        relaciones[p] = tuple(items)
        for it in relaciones[p]:
            h = _codigo(it.codigo)
            if h not in cs or h == raiz:
                raise ErrorExportacionBC3('Referencia de hijo inválida')
            if cs[h].codigo.endswith('#') and (it.factor!=1 or it.cantidad!=1):
                raise ErrorExportacionBC3('Un capítulo debe tener factor y cantidad uno')
    # Los porcentajes se guardan en tanto por uno. Una tasa de 1,25 %
    # requiere cuatro decimales de rendimiento; 1,23 % también. No
    # escribir seis decimales si ~K anuncia cuatro, ni perder cifras
    # necesarias para una tasa con mayor precisión.
    drs=dr
    for items in relaciones.values():
        for it in items:
            if '%' in it.codigo or '&' in it.codigo:
                n=Decimal(str(it.cantidad))
                if not n.is_finite():
                    raise ErrorExportacionBC3('Rendimiento porcentual no finito')
                drs=max(drs,max(0,-n.normalize().as_tuple().exponent))
    if drs>6:
        raise ErrorExportacionBC3('Rendimiento porcentual con más de seis decimales')
    dfs=max(dr,dm)  # factor de cualquier relación de descomposición
    drc=max(dr,dm)  # rendimiento de presupuestos unitarios
    activos, visitados = set(), set()
    def visitar(p):
        if p in activos:
            raise ErrorExportacionBC3('Descomposición circular')
        if p in visitados:
            return
        activos.add(p)
        for it in relaciones.get(p,()):
            visitar(_codigo(it.codigo))
        activos.remove(p)
        visitados.add(p)
    visitar(raiz)
    if visitados != set(cs):
        raise ErrorExportacionBC3('Conceptos no conectados a la raíz')
    # Comprobar el precio de los padres con redondeo de cada componente.
    q = Decimal(1).scaleb(-dp)
    for p,items in relaciones.items():
        if not items:
            continue
        total = Decimal(0)
        previos = []
        pcts = {it.codigo for it in items if '%' in it.codigo or '&' in it.codigo}
        for it in items:
            if len(set(it.porcentajes)) != len(it.porcentajes) or not set(it.porcentajes)<=pcts:
                raise ErrorExportacionBC3('Referencia de porcentaje inválida: '+p)
        for it in items:
            h = _codigo(it.codigo)
            factor = Decimal(_numero(it.factor,dfs))
            es_pct = h in pcts
            cantidad = Decimal(_numero(it.cantidad,dm if cs[p].codigo.endswith('#') else drs))
            precio = Decimal(_numero(cs[h].precio,dp))
            if es_pct:
                if cs[p].codigo.endswith('#') or cs[h].unidad != '%' or h in relaciones:
                    raise ErrorExportacionBC3('Concepto porcentual inválido: '+h)
                base = sum((importe for anterior,importe in previos if h in anterior.porcentajes),Decimal(0))
                if not any(h in anterior.porcentajes for anterior,_ in previos):
                    raise ErrorExportacionBC3('Porcentaje sin base anterior: '+h)
                if precio != factor*cantidad*100:
                    raise ErrorExportacionBC3('Tasa porcentual discordante: '+h)
                importe = (base*factor*cantidad).quantize(q,rounding=ROUND_HALF_UP)
            else:
                importe = (factor*cantidad*precio).quantize(q,rounding=ROUND_HALF_UP)
            previos.append((it,importe))
            total += importe
        for n,(it,_) in enumerate(previos):
            if any(not any(j.codigo==pct for j,_ in previos[n+1:]) for pct in it.porcentajes):
                raise ErrorExportacionBC3('El porcentaje debe seguir a su base: '+p)
        if total != Decimal(_numero(cs[p].precio,dp)):
            raise ErrorExportacionBC3('Precio y descomposición discordantes: '+p)
    def sub(v):
        return '\\'.join(map(str,v))+'\\'
    regs = []
    def reg(tipo,*campos):
        regs.append('~'+tipo+'|'+'|'.join(campos)+'|')
    reg('V','IngePresupuestos','FIEBDC-3/2024','IngePresupuestos','','ANSI','',
        '2' if presupuesto else '1')
    reg('K',sub([d_dim,d_dim,dm,max(dfs,drs,drc),dp,dp,dp,dp,divisa]),
        sub([0,_numero(gg,6),_numero(bi,6),0,_numero(iva,6)]),sub([drc,dp,'',dfs,drs,'',dp,dp,dp,d_dim,d_dim,dm,dsp,dp,divisa]))
    for k,c in cs.items():
        try:
            reg('C',c.codigo,_campo(c.unidad),_campo(c.resumen),_numero(c.precio,dp),'',str(c.tipo))
        except ErrorExportacionBC3 as e:
            raise ErrorExportacionBC3(f'{k}: registro C ({c.resumen[:80]}): {e}') from e
        if c.texto:
            try:
                reg('T',k,_campo(c.texto,True))
            except ErrorExportacionBC3 as e:
                raise ErrorExportacionBC3(f'{k}: registro T ({c.resumen[:80]}): {e}') from e
    for p,items in relaciones.items():
        if not items:
            continue
        campos = []
        completos = []
        for it in items:
            h = _codigo(it.codigo)
            linea = (h,_numero(it.factor,dfs),
                     _numero(it.cantidad,dm if cs[p].codigo.endswith('#') else drs))
            campos.extend(linea)
            completos.extend((*linea,';'.join(it.porcentajes)))
        if any(it.porcentajes for it in items):
            reg('D',p,sub(campos),sub(completos))
        else:
            reg('D',p,sub(campos))
    if presupuesto and not mediciones:
        raise ErrorExportacionBC3('El presupuesto requiere registros de medición')
    if not presupuesto and mediciones:
        raise ErrorExportacionBC3('Una base de precios no incluye mediciones')
    usados = set()
    for m in mediciones:
        p,h = _codigo(m.padre),_codigo(m.hijo)
        pos = tuple(m.posicion)
        if not pos or any(type(n) is not int or n<1 for n in pos):
            raise ErrorExportacionBC3('Posición de medición inválida')
        actual = raiz
        for n in pos[:-1]:
            hijos = relaciones.get(actual,())
            if n>len(hijos):
                raise ErrorExportacionBC3('Ruta de medición inválida')
            actual = _codigo(hijos[n-1].codigo)
        hijos = relaciones.get(actual,())
        if actual!=p or pos[-1]>len(hijos) or _codigo(hijos[pos[-1]-1].codigo)!=h:
            raise ErrorExportacionBC3('Medición sin relación correspondiente')
        it = hijos[pos[-1]-1]
        if pos in usados or not cs[p].codigo.endswith('#') or cs[h].codigo.endswith('#'):
            raise ErrorExportacionBC3('Medición duplicada o ajena a una partida')
        usados.add(pos)
        if Decimal(_numero(m.total,dm)) != Decimal(str(it.factor))*Decimal(str(it.cantidad)):
            raise ErrorExportacionBC3('Medición y rendimiento discordantes')
        campos = [p+'\\'+h,sub(pos),_numero(m.total,dm)]
        if m.lineas:
            detalle = []
            suma = Decimal(0)
            formulas=any(dsp not in perfiles.get((pos,i),[dsp])
                         for i in range(len(m.lineas)))
            if formulas and not permitir_redondeo_mixto:
                raise ErrorExportacionBC3('Redondeo mixto por línea requiere autorización explícita: '+h)
            for i,(comentario,n,l,a,altura,parcial) in enumerate(m.lineas):
                dims = [n,l,a,altura]
                valores = [Decimal(_numero(x,d_dim)) for x in dims if x is not None]
                if valores:
                    compatibles=perfiles[(pos,i)]
                    precision=dsp if dsp in compatibles else max(compatibles)
                    producto = Decimal(1)
                    for x in valores:
                        producto *= x
                    producto = producto.quantize(Decimal(1).scaleb(-precision),rounding=ROUND_HALF_UP)
                    if producto != Decimal(_numero(parcial,dsp)):
                        raise ErrorExportacionBC3('Parcial de medición discordante: '+h)
                    suma += producto
                elif parcial not in (0,None):
                    raise ErrorExportacionBC3('Medición sin dimensiones: '+h)
                dimensiones=['' if x is None else _numero(x,d_dim) for x in dims]
                if formulas and valores:
                    # La expresión tipo 3 sustituye al comentario. Una
                    # línea de texto sin dimensiones conserva ese comentario
                    # y permite recuperarlo en la propia aplicación.
                    detalle.extend(['','IP-COMENTARIO: '+_campo(comentario),'','','',''])
                    variables='*'.join(v for v,x in zip('abcd',dims) if x is not None)
                    detalle.extend(['3',f'ROUND({variables}, {precision})',*dimensiones])
                else:
                    detalle.extend(['',_campo(comentario),*dimensiones])
            if suma.quantize(Decimal(1).scaleb(-dm),rounding=ROUND_HALF_UP) != Decimal(_numero(m.total,dm)):
                raise ErrorExportacionBC3('Desglose y medición total discordantes: '+h)
            campos.append(sub(detalle))
        reg('M',*campos)
    if presupuesto:
        def exigir(p,ruta):
            for i,it in enumerate(relaciones.get(p,()),1):
                h=_codigo(it.codigo)
                pos=ruta+(i,)
                if cs[h].codigo.endswith('#'):
                    exigir(h,pos)
                elif pos not in usados:
                    raise ErrorExportacionBC3('Partida sin medición: '+h)
        exigir(raiz,())
    try:
        return ('\r\n'.join(regs)+'\r\n\x1a').encode('cp1252','strict')
    except UnicodeEncodeError as e:
        raise ErrorExportacionBC3('Texto incompatible con ANSI; no se ha sustituido ningún carácter') from e


def guardar_bc3(destino,*args,**kwargs):
    """Escribe atómicamente después de validar el modelo completo."""
    datos = generar_bc3(*args,**kwargs)
    destino=Path(destino)
    fd,tmp=tempfile.mkstemp(prefix='.bc3-',suffix='.tmp',dir=destino.parent)
    try:
        with os.fdopen(fd,'wb') as f:
            f.write(datos)
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp,destino)
    finally:
        if os.path.exists(tmp):
            os.unlink(tmp)
    return destino
