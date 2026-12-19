# SPDX-License-Identifier: GPL-3.0-or-later
"""Metadatos textuales y pies documentales de conceptos IC.

No se atribuye significado contractual a la fecha, los códigos de
procedencia ni los valores enteros de los grupos de parámetros. Sus
bytes originales se mantienen junto a la representación legible.
"""
from dataclasses import dataclass
from datetime import date
import re
from core.certificacion_nativa_v6 import exigir, VarianteNoContrastada
from core.contraste_certificacion_v17 import _Cursor


@dataclass(frozen=True)
class GrupoParametrosIC:
    nombre: str
    nombre_original: bytes
    valores: tuple[int,...]
    registro: bytes


@dataclass(frozen=True)
class DocumentoConceptoIC:
    codigo: bytes
    version: int
    tipo: int
    identificadores: tuple[int,...]
    fecha: date | None
    fecha_original: int
    unidad: str
    resumen: str
    descripcion: str
    referencia_cabecera: str | None
    referencia_1: str | None
    referencia_2: str | None
    nota: str | None
    texto_extension_historica: str | None
    grupos: tuple[GrupoParametrosIC,...]
    estado_pie: str
    pie_original: bytes
    registro: bytes


def _texto(b):
    exigir(b'\0' not in b,'Texto documental IC con nulo no contrastado.')
    try:return b.decode('cp1252')
    except UnicodeError as exc:
        raise VarianteNoContrastada('Texto documental IC no legible en CP1252.') from exc


def _fecha(n):
    if n==0:return None
    try:return date(1900+n//10000,n//100%100,n%100)
    except ValueError as exc:
        raise VarianteNoContrastada('Fecha de concepto IC inválida.') from exc


def _pie_recurso(b,v):
    """El prefijo de 34 bytes incluye precio y cinco bytes nulos."""
    c=_Cursor(b)
    c.leer(29);exigir(c.leer(5)==bytes(5),'Prefijo de recurso documental no contrastado.')
    alias=_texto(c.texto()) or None
    ref=None;nota=None;texto_extension=None
    if v==16:
        resto=b[c.p:]
        if resto==bytes(15):estado='leido'
        elif resto==bytes(12)+b'\1\1\0\0\0\2\0Si\0\0':
            # Solo se conserva la cadena final de esta extensión observada;
            # no se conoce su campo ni equivale a un valor booleano.
            texto_extension=_texto(resto[19:21])
            estado='extension_historica_preservada'
        else:raise VarianteNoContrastada('Pie de recurso IC v16 no contrastado.')
    else:
        exigir(c.leer(9)==bytes(9),'Prefijo de nota de recurso IC no contrastado.')
        nota=_texto(c.texto()) or None
        exigir(c.leer(3)==bytes(3),'Extensión de nota de recurso IC no contrastada.')
        flag=c.entero(1)
        exigir(flag in (0,1),'Indicador de referencia de recurso IC no contrastado.')
        if flag:
            ref=_texto(c.texto());exigir(bool(ref),'Referencia documental vacía.')
        exigir(c.leer(1)==b'\0' and c.p==len(b),'Pie de recurso IC no contrastado.')
        estado='leido'
    return alias,ref,nota,texto_extension,estado


def _pie_partida(b,v):
    if v==17 and b==bytes(2):return None,None,()
    c=_Cursor(b)
    exigir(c.entero(1)==1,'Indicador documental de partida no contrastado.')
    if v==16:exigir(c.entero(1)==0,'Indicador documental IC v16 no contrastado.')
    r1=_texto(c.texto());r2=None
    exigir(bool(r1),'Referencia de partida documental vacía.')
    if v==17:
        exigir(c.leer(2)==b'\1\1','Indicador de segunda referencia documental no contrastado.')
        r2=_texto(c.texto());exigir(bool(r2),'Segunda referencia documental vacía.')
    exigir(c.leer(6)==b'\1'+bytes(5),'Prefijo de grupos de parámetros IC no contrastado.')
    n=c.entero()
    exigir(0<n<=1000 and n<=(len(b)-c.p)//9,'Número de grupos documentales IC inválido.')
    grupos=[]
    for _ in range(n):
        pos=c.p
        exigir(c.entero(1)==0,'Indicador de grupo documental no contrastado.')
        nombre=c.texto()
        exigir(bool(nombre),'Grupo documental sin nombre.')
        t=_texto(nombre)
        exigir(c.entero(1)==0,'Indicador de parámetros documentales no contrastado.')
        m=c.entero()
        exigir(0<m<=100000 and m<=(len(b)-c.p)//4,'Número de parámetros IC inválido.')
        valores=tuple(c.entero() for _ in range(m))
        grupos.append(GrupoParametrosIC(t,nombre,valores,b[pos:c.p]))
    exigir(c.leer(len(b)-c.p)==(b'' if v==16 else bytes(5)),
           'Final de grupos documentales IC no contrastado.')
    return r1,r2,tuple(grupos)


def leer_documento_concepto_ic(codigo, concepto, *, es_catalogo=False):
    """Lee la documentación de un concepto que ya ha pasado su lector IC."""
    b=concepto.registro;c=_Cursor(b);v=c.entero()
    exigir(v in (16,17),'Versión documental IC no contrastada.')
    n=c.entero()
    exigir(n<=100000,'Identificadores documentales IC fuera de alcance.')
    ids=tuple(c.entero() for _ in range(n))
    u=_texto(c.texto());f=c.leer(7);t=f[1]
    exigir(t==concepto.tipo,'Tipo documental y concepto IC distintos.')
    rs=_texto(c.texto());ds=_texto(c.texto())
    ini=c.p;codigo_fecha=c.entero()
    exigir(c.entero(1)==0,'Indicador de fecha IC no contrastado.')
    fecha=_fecha(codigo_fecha)
    alias=r1=r2=nota=texto_extension=None;grupos=();pie=b'';estado='sin_pie_documental_leido'
    if t not in (2,3,7):
        pie=b[ini:]
        alias,r1,nota,texto_extension,estado=_pie_recurso(pie,v)
    elif not es_catalogo and t==2:
        alias=_texto(concepto.alias or b'') or None
        pie=concepto.cola_no_interpretada
        r1,r2,grupos=_pie_partida(pie,v)
        estado='leido'
    # Para capítulos y descompuestos de catálogo se lee la cabecera
    # textual, no se reinterpreta el pie de su lector estructural.
    return DocumentoConceptoIC(codigo,v,t,ids,fecha,codigo_fecha,u,rs,ds,
                               alias,r1,r2,nota,texto_extension,grupos,estado,pie,b)


def _comparar_bc3(documentos,bc3):
    exigir(isinstance(bc3,dict) and isinstance(bc3.get('conceptos'),dict)
           and isinstance(bc3.get('textos'),dict) and isinstance(bc3.get('raiz'),str),
           'Modelo BC3 documental incompleto.')
    comparados=0;fechas=0;sin_fecha=0;dif=[];ausentes=[]
    def norm(s):
        return re.sub(r'\s+',' ',s).strip()
    for k,d in documentos.items():
        cod=bc3['raiz'] if k==b'IC\x01' else _texto(k[2:])
        e=bc3['conceptos'].get(cod)
        if e is None:ausentes.append(cod);continue
        comparados+=1
        for campo,v,otro in (('unidad',d.unidad,e.get('unidad')),
                             ('resumen',d.resumen,e.get('resumen')),
                             ('descripcion',d.descripcion,bc3['textos'].get(cod,''))):
            if not isinstance(otro,str) or norm(v)!=norm(otro):
                dif.append((cod,campo,v,otro))
        otro=e.get('fecha')
        if d.fecha is None and otro=='':sin_fecha+=1
        elif d.fecha is not None and d.fecha.strftime('%d%m%y')==otro:fechas+=1
        else:dif.append((cod,'fecha',d.fecha,otro))
    return {'conceptos_comparados':comparados,'fechas_coincidentes':fechas,
            'ambos_sin_fecha':sin_fecha,'ausentes_bc3':tuple(sorted(ausentes)),
            'diferencias':tuple(dif),'importacion_autorizada':False}


def auditar_documentos_conceptos_ic(*, descompuestos, catalogo, bc3=None):
    """Los errores documentales no eliminan la lectura económica previa."""
    es_catalogo=bool(catalogo.get('conceptos'))
    conceptos=(catalogo if es_catalogo else descompuestos).get('conceptos')
    if not conceptos:return {'estado':'sin_conceptos','importacion_autorizada':False}
    docs={};pendientes={}
    for k,c in conceptos.items():
        try:docs[k]=leer_documento_concepto_ic(k,c,es_catalogo=es_catalogo)
        except VarianteNoContrastada as exc:
            pendientes[k]={'motivo':str(exc),'registro':c.registro}
    res={'estado':'pendiente' if pendientes else 'leido',
         'documentos':docs,'pendientes':pendientes,'total':len(conceptos),
         'fechas':sum(d.fecha is not None for d in docs.values()),
         'referencias_cabecera':sum(d.referencia_cabecera is not None for d in docs.values()),
         'referencias_1':sum(d.referencia_1 is not None for d in docs.values()),
         'referencias_2':sum(d.referencia_2 is not None for d in docs.values()),
         'notas':sum(d.nota is not None for d in docs.values()),
         'extensiones_historicas':sum(d.texto_extension_historica is not None for d in docs.values()),
         'grupos':sum(len(d.grupos) for d in docs.values()),
         'valores_grupos':sum(len(g.valores) for d in docs.values() for g in d.grupos),
         'importacion_autorizada':False}
    if bc3 is not None and not es_catalogo:
        try:res['contraste_bc3']=_comparar_bc3(docs,bc3)
        except VarianteNoContrastada as exc:
            res['contraste_bc3']={'estado':'pendiente','motivo':str(exc)}
    return res
