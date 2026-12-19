# SPDX-License-Identifier: GPL-3.0-or-later
"""Lectura estructural conservadora de tablas de medición TBLMED/TBLME.

Versiones 4, 5 y 11 de los registros originales. Conserva dimensiones
ausentes, identificadores, textos, fórmulas y metadatos de enlace. No
ejecuta código de fórmulas ni presupone que una fila de subtotal deba sumarse.
"""
from dataclasses import dataclass
from decimal import Decimal as D, ROUND_HALF_UP, localcontext
import struct
import re
from core.certificacion_nativa_v6 import exigir, numero, VarianteNoContrastada

_TABLA = rb'TBLME(?:D[ 0-9]{8}|_[0-9]{8})'
_REF = rb'RFLMED[0-9]{8}'


class _Cursor:
    def __init__(self, b, p=0):
        self.b, self.p = b, p

    def tomar(self, n):
        exigir(0 <= n <= len(self.b)-self.p, 'Registro TBLME truncado.')
        b=self.b[self.p:self.p+n];self.p+=n
        return b

    def u(self, n=1):
        return int.from_bytes(self.tomar(n),'little')

    def cadena(self):
        return self.tomar(self.u(2))

    def decimal(self):
        v=numero(self.b,self.p);self.tomar(8)
        return v


@dataclass(frozen=True)
class LineaTBLME:
    tipo: int
    mascara: int | None
    dimensiones: tuple[D | None, ...]
    identificadores: tuple[int,...]
    texto: bytes
    comentario: bytes
    referencia: bytes | None
    extension: int | None
    enlace: bytes
    metadatos: bytes
    inicio_seccion: bool
    registro: bytes


@dataclass(frozen=True)
class TablaTBLME:
    version: int
    indicador: int
    cabeceras: tuple[tuple[bytes,D],...]
    filas: tuple[LineaTBLME,...]
    registro: bytes
    importacion_autorizada: bool = False


def _dimensiones(c):
    n=c.u();m=c.u(2)
    exigir(1<=n<=4 and (m&15).bit_count()==n,
           'Número de dimensiones o máscara TBLME incoherente.')
    valores=tuple(c.decimal() if m&(1<<i) else None for i in range(4))
    ids=tuple(c.u(4) for _ in range(n))
    return m,valores,ids


def _fila(b,p,v,numerica,seccion):
    c=_Cursor(b,p)
    t=c.u();mask=None;dim=(None,)*4;ids=();ref=None;meta=b'';link=b''
    if t in (0,1,3,5):
        if numerica:
            mask,dim,ids=_dimensiones(c)
        texto=c.cadena();comentario=c.cadena()
    elif t in (2,4,9,10):
        if t==2 and numerica:
            mask,dim,ids=_dimensiones(c)
        else:
            pre=c.tomar(3)
            exigir(pre==bytes(3) or (t==9 and pre==b'\0\0\x80'),
                   'Indicador de fila TBLME no contrastado.')
            meta+=pre
        texto=c.cadena();comentario=c.cadena()
        if t==4:
            exigir(re.fullmatch(_TABLA,texto), 'Referencia TBLME inválida.')
            ref=texto
    elif t==6:
        ref=c.cadena()
        exigir(re.fullmatch(_REF,ref),'Referencia RFLMED inválida.')
        return c.p,LineaTBLME(t,mask,dim,ids,ref,b'',ref,None,b'',b'',
                            seccion,b[p:c.p])
    else:
        raise VarianteNoContrastada('Tipo de fila TBLME no contrastado.')
    ext=c.u(2)
    if ext==2000 and v==11:
        link=c.cadena()
        if t in (1,9) or (t==3 and mask is None):
            meta+=c.tomar(2)
        elif t==10:
            meta+=c.tomar(1)
    elif ext==2 and v==5:
        link=c.cadena();meta+=c.tomar(4)
    else:
        exigir(ext==0 or (v==5 and ext==3),'Extensión TBLME no contrastada.')
    if v>=5:
        exigir(c.tomar(2 if v==11 else 1)==(b'\xff\0' if v==11 else b'\xff'),
               'Terminación de fila TBLME inválida.')
    return c.p,LineaTBLME(t,mask,dim,ids,texto,comentario,ref,ext,link,meta,
                         seccion,b[p:c.p])


def leer_tblme(b: bytes):
    exigir(isinstance(b,bytes) and 14<=len(b)<=32*1024*1024,
           'Tamaño de tabla TBLME inválido.')
    c=_Cursor(b)
    exigir(c.tomar(2)==b'\xff\xff','Firma TBLME no contrastada.')
    v=c.u(2);exigir(v in (4,5,11),'Versión TBLME no contrastada.')
    indicador=c.u(2);n=c.u(4)
    exigir(n<=10000 and n<=(len(b)-c.p)//10,'Número de cabeceras TBLME inválido.')
    refs=tuple((c.cadena(),c.decimal()) for _ in range(n))
    nr=c.u(4)
    exigir(0<nr<=100000,'Número de filas TBLME inválido.')
    p=c.p;filas=[]
    for j in range(nr):
        seccion=b[p:p+3]==b'\x01\0\0'
        if seccion:
            exigir(j==0 or filas[-1].tipo==2,'Inicio de sección TBLME inesperado.')
            p+=3
        elif j==0:
            exigir(nr==1 and b[p:p+1]==b'\x04','Preámbulo TBLME no contrastado.')
        exigir(p<len(b),'Fila TBLME truncada.')
        # Los formatos 0/3/5 admiten tanto textos como valores. Solo se
        # acepta una interpretación que consuma toda la fila con final válido.
        candidatos=[]
        for numerica in ((True,False) if b[p] in (0,2,3,5) else (False,)):
            try:
                candidatos.append(_fila(b,p,v,numerica,seccion))
            except VarianteNoContrastada:
                pass
        exigir(len(candidatos)==1,'Fila TBLME no contrastada o ambigua.')
        p,f=candidatos[0];filas.append(f)
    exigir(p==len(b),'Datos finales TBLME no contrastados.')
    return TablaTBLME(v,indicador,refs,tuple(filas),b)


def leer_rflmed_v11(b: bytes):
    """Registro de línea compartida de la variante histórica observada."""
    exigir(isinstance(b,bytes) and len(b)>=4,'RFLMED truncado.')
    c=_Cursor(b)
    exigir(c.u(2)==11,'Versión RFLMED no contrastada.')
    m,dim,ids=_dimensiones(c)
    texto=c.cadena();comentario=c.cadena()
    exigir(c.tomar(2)==bytes(2) and c.tomar(2)==b'\xff\0' and c.p==len(b),
           'Final RFLMED no contrastado.')
    return LineaTBLME(0,m,dim,ids,texto,comentario,None,0,b'',b'',False,b)


def leer_enlaces_tblme(b: bytes):
    """Dos listas de claves, preservadas en su orden sin inferir dirección."""
    c=_Cursor(b);listas=[]
    for _ in range(2):
        exigir(c.tomar(5)==b'\xff\xff\xff\xff\0','Cabecera de enlaces no contrastada.')
        n=c.u(4)
        exigir(n<=100000 and n<=(len(b)-c.p)//15,'Número de enlaces inválido.')
        claves=[]
        for _ in range(n):
            key=c.tomar(c.u())
            exigir(re.fullmatch(_TABLA,key) or re.fullmatch(_REF,key),'Clave enlazada inválida.')
            claves.append(key)
        exigir(len(claves)==len(set(claves)),'Clave enlazada duplicada.')
        listas.append(tuple(claves))
    exigir(c.p==len(b),'Datos finales de enlaces no contrastados.')
    return tuple(listas)


def calcular_tblme(tabla, tablas, compartidas, *, decimales, limite=100000):
    """Suma líneas redondeadas, resuelve referencias y coeficiente final.

    Una fórmula, subtotal con dimensiones o máscara no contrastados
    producen un error explícito, nunca una cantidad aproximada. La
    precisión debe proceder del proyecto o del contraste, no de esta
    función por defecto cuando se traslade al modelo económico.
    """
    from core.mediciones_men import _formula
    from core.contenedor_cfb import CFBInvalido
    exigir(type(decimales) is int and 0<=decimales<=6,'Precisión TBLME inválida.')
    exigir(type(limite) is int and 0<limite<=1000000,'Límite TBLME inválido.')
    q=D(1).scaleb(-decimales); cache={}; activos=set(); visitadas=0
    def red(v):
        exigir(v.is_finite() and abs(v)<=D(10)**24,'Resultado TBLME fuera de alcance.')
        return v.quantize(q,rounding=ROUND_HALF_UP)
    def producto(f):
        exigir(f.mascara is not None and f.mascara&~0x820f==0,
               'Máscara de cálculo TBLME no contrastada.')
        v=D(1)
        for x in f.dimensiones:
            if x is not None: v*=x
        return red(v)
    def formula(f):
        exigir(f.mascara is not None and f.mascara&~0x820f==0,
               "Máscara de fórmula TBLME no contrastada.")
        expr, sep, _=f.texto.partition(b'\t')
        exigir(sep==b'\t','Fórmula de fila TBLME no contrastada.')
        if not expr:
            return producto(f)
        exigir(re.fullmatch(rb"[A-Da-d0-9+*/(). \-]+",expr) and b"**" not in expr,
               "Expresión TBLME no contrastada.")
        try:
            return red(_formula(expr.lower(), f.dimensiones))
        except CFBInvalido as exc:
            raise VarianteNoContrastada('Fórmula TBLME no contrastada.') from exc
    def calcular(t,clave=None):
        nonlocal visitadas
        if clave in cache:return cache[clave]
        exigir(clave not in activos and len(activos)<64,'Ciclo o profundidad TBLME inválida.')
        activos.add(clave)
        total=D(0)
        for i,f in enumerate(t.filas):
            visitadas+=1
            exigir(visitadas<=limite,'Demasiadas filas TBLME enlazadas.')
            if f.tipo==0 and f.mascara is not None:
                total+=producto(f)
            elif f.tipo==5 and f.mascara is not None:
                total+=formula(f)
            elif f.tipo==4:
                exigir(f.referencia in tablas,'Tabla TBLME enlazada ausente.')
                total+=calcular(tablas[f.referencia],f.referencia)
            elif f.tipo==6:
                exigir(f.referencia in compartidas,'Línea compartida ausente.')
                total+=producto(compartidas[f.referencia])
            elif f.tipo==3 and f.mascara is not None:
                exigir(i==len(t.filas)-1 and f.mascara==1,
                       'Coeficiente TBLME no contrastado.')
                total=red(total*f.dimensiones[0])
            elif f.mascara is not None or f.tipo==5:
                raise VarianteNoContrastada('Subtotal u operación TBLME no contrastada.')
        activos.remove(clave)
        total=red(total)
        if clave is not None:cache[clave]=total
        return total
    with localcontext() as ctx:
        ctx.prec=60
        return calcular(tabla)


def auditar_tablas_medicion(registros, *, decimales):
    """Contrasta las referencias de cada puesto MEDIC/MEDCER con su tabla.

    Recibe el mapa binario desindexado de pares (primario, secundario).
    Los estados y las discrepancias se devuelven sin sustituir el valor
    nativo; las configuraciones MEDIC_*_CFG no son registros de medición.
    """
    from core.certificacion_nativa_v6 import leer_medicion_v6
    from core.certificacion_historica_mixta import leer_medcer_mixto
    exigir(type(decimales) is int and 0<=decimales<=6,'Precisión TBLME inválida.')
    tablas={};compartidas={};enlaces={};errores={};puestos=[];configuraciones=[]
    for k,(b,c) in registros.items():
        if re.fullmatch(_TABLA,k) or re.fullmatch(_REF,k):
            try:
                if re.fullmatch(_TABLA,k):tablas[k]=leer_tblme(bytes(b))
                else:compartidas[k]=leer_rflmed_v11(bytes(b))
                if c:
                    es=leer_enlaces_tblme(bytes(c));enlaces[k]=es
                    exigir(all(x in registros for l in es for x in l),
                           'Clave secundaria enlazada ausente.')
            except VarianteNoContrastada as exc:
                errores[k]=str(exc)
        elif re.fullmatch(rb'MEDIC_[0-9]{8}_CFG',k):
            configuraciones.append(k)
    for k,(b,_) in registros.items():
        if not (re.fullmatch(rb'MEDIC_[0-9]{8}',k) or re.fullmatch(rb'MEDCER[ 0-9]{8}',k)):
            continue
        try:
            m=(leer_medicion_v6(bytes(b)) if k.startswith(b'MEDIC_')
               else leer_medcer_mixto(bytes(b)))
        except VarianteNoContrastada as exc:
            errores[k]=str(exc);continue
        for i,p in enumerate(m.puestos):
            if p is None or p.tabla is None:continue
            fila={'medicion':k,'puesto':i,'tabla':p.tabla,'cantidad_nativa':p.cantidad}
            try:
                exigir(p.tabla in tablas,'Tabla de medición ausente o no contrastada.')
                v=calcular_tblme(tablas[p.tabla],tablas,compartidas,decimales=decimales)
                with localcontext() as ctx:
                    ctx.prec=60
                    dif=v-p.cantidad.quantize(D(1).scaleb(-decimales),rounding=ROUND_HALF_UP)
                fila.update(cantidad_calculada=v,diferencia=dif,
                            estado='conciliada' if dif==0 else 'diferencia')
            except VarianteNoContrastada as exc:
                fila.update(estado='pendiente',motivo=str(exc))
            puestos.append(fila)
    from core.subtotal_bim_tblme import contrastar_subtotales_bim
    contrastar_subtotales_bim(puestos,tablas,errores,decimales=decimales)
    return {'tablas':tablas,'compartidas':compartidas,'enlaces':enlaces,'errores':errores,
            'puestos':tuple(puestos),'configuraciones_medicion':tuple(configuraciones),
            'importacion_autorizada':False}
