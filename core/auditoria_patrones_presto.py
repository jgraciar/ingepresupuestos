# SPDX-License-Identifier: GPL-3.0-or-later
"""Contraste independiente de fechas, clases y cantidades de fase PZH.

Los índices corroboran las identidades físicas. No se convierte ningún
campo de fecha en fecha de certificación ni se suman cantidades repetidas.
"""
from collections import Counter, defaultdict
from datetime import date, timedelta
from decimal import Decimal
from dataclasses import dataclass
import hashlib
import math
import re
import struct
from core.campos_conceptos_modernos import leer_campos_conceptos
from core.importes_certificados_pzh import auditar_conceptos_economicos_pzh
from core.mediciones_pzh import validar_cabecera_pzh
from core.relaciones_pzh import auditar_relaciones_pzh

EPOCA_PZH = date(1979,12,31)
NATURALEZAS = {None:0,4:0,5:0,6:1,7:2,8:3,9:0}


def fecha_pzh(v):
    if v is None or len(v)!=2:
        return None
    n=int.from_bytes(v,'little')
    # 65535 aparece en una obra real; no convertir la marca en año 2159.
    return None if n in (0,65535) else EPOCA_PZH+timedelta(days=n)


def fecha_moderno(v):
    if v is None or not re.fullmatch(rb'[0-9]{8}',v):
        return None
    try:
        return date(int(v[:4]),int(v[4:6]),int(v[6:]))
    except ValueError:
        return None


def _bytes(v):
    return v.encode('cp1252') if isinstance(v,str) else v or b''


def _codigo(v):
    # Solo primaria de BC3. Los alias no se emplean para resolver colisiones.
    return v.split(b'\\',1)[0].rstrip(b'#')


def _bc3(datos):
    if not datos.startswith(b'~V|') or len(datos)>256*1024*1024:
        raise ValueError('BC3 de contraste fuera de alcance.')
    # En BC3 CRLF, un LF aislado dentro del resumen es texto, no otro registro.
    # Montalbán contiene siete conceptos de esta variante.
    lineas=datos.split(b'\r\n') if b'\r\n' in datos else datos.split(b'\n')
    if b'|ANSI|' not in lineas[0]:
        raise ValueError('Codificación BC3 de contraste no corroborada.')
    filas=defaultdict(list)
    for l in lineas:
        if l.startswith(b'~C|'):
            p=l.split(b'|')
            if len(p)<7 or not _codigo(p[1]):
                raise ValueError('Registro BC3 de concepto incompleto.')
            filas[_codigo(p[1])].append(p[2:7])
    return filas


def auditar_conceptos(datos,bc3=None):
    """Compara por código primario único; la concordancia textual es aparte."""
    historico=datos[:4]==bytes(4)
    if historico:
        cs=auditar_conceptos_economicos_pzh(datos)
        filas=[]
        for c in cs:
            campos=dict(c.campos_previos)
            clase=campos.get(2)
            v=campos.get(8)
            filas.append((c.codigo,clase[0] if clase else None,c.unidad,c.resumen,v,fecha_pzh(v)))
    else:
        if struct.unpack_from('<H',datos)[0]!=12:
            raise ValueError('Fecha de concepto moderno fuera de familia 12.')
        filas=[(c.codigo,c.clase,c.unidad,c.resumen,c.campo_9,fecha_moderno(c.campo_9))
               for c in leer_campos_conceptos(datos,incluir_opacos=True)]
    frec=Counter(_codigo(c[0]) for c in filas)
    pares=_bc3(bc3) if bc3 is not None else None
    estados=Counter(); identidades=Counter(); clases=Counter(); estrictas=Counter()
    desviaciones=0
    fechas=[]
    for codigo,clase,u,s,bruto,f in filas:
        if f is not None:
            fechas.append(f)
        elif bruto is not None:
            estados['marca_o_fecha_invalida']+=1
        else:
            estados['ausente_nativo']+=1
        if pares is None:
            continue
        k=_codigo(codigo); candidatos=pares.get(k,())
        if frec[k]!=1 or len(candidatos)>1:
            identidades['ambiguo']+=1; continue
        if not candidatos:
            identidades['sin_bc3']+=1; continue
        unidad,resumen,precio,fb,naturaleza=candidatos[0]
        try:
            textos=(_bytes(u),_bytes(s))==(unidad,resumen)
        except UnicodeEncodeError:
            textos=False
        identidades['codigo_y_textos' if textos else 'solo_codigo']+=1
        if bruto is None and not fb:
            estado='ambas_ausentes'
        elif f is not None and f.strftime('%d%m%y').encode()==fb:
            estado='coincide'
        else:
            estado='diferente_o_no_interpretable'
        estados[estado]+=1
        if textos:
            estrictas[estado]+=1
        clases[f'{clase}/{naturaleza.decode("ascii",errors="backslashreplace")}']+=1
        if clase not in NATURALEZAS or naturaleza!=str(NATURALEZAS[clase]).encode():
            desviaciones+=1
    return {'registros':len(filas),'sha256':hashlib.sha256(datos).hexdigest(),
            'sha256_bc3':hashlib.sha256(bc3).hexdigest() if bc3 is not None else None,
            'fechas_validas':len(fechas),
            'min_fecha':min(fechas).isoformat() if fechas else None,
            'max_fecha':max(fechas).isoformat() if fechas else None,
            'fechas':dict(estados),'identidades':dict(identidades),
            'fechas_codigo_y_textos':dict(estrictas),'clase_naturaleza':dict(clases),
            'clase_naturaleza_desviaciones':desviaciones,
            'importacion_autorizada':False}


@dataclass(frozen=True)
class RegistroFasePZH:
    padre: bytes
    hijo: bytes
    fase: int
    identificador: int
    secundario: int
    campos: tuple
    seleccionado: bool


def auditar_tabla_fases_pzh(datos):
    """Admite la fase de presupuesto sin cantidades observada en auditoría."""
    return _leer_tabla_fases_pzh(datos,auditoria=True)


def leer_tabla_fases_pzh(datos):
    return _leer_tabla_fases_pzh(datos)


def _leer_tabla_fases_pzh(datos,*,auditoria=False):
    """Directorio 1618: valida todos los registros e índices recíprocos.

    Las claves de selección contienen identificadores secundarios y no offsets.
    Se conservan las etiquetas 1,2,3,7,8 sin atribuirles un flujo de ejecución.
    """
    validar_cabecera_pzh(datos)
    if len(datos)<1794 or struct.unpack_from('<I',datos,38)[0]<1794:
        raise ValueError('Directorio extendido no corroborado.')
    n,inicio,fin,idx=struct.unpack_from('<4I',datos,1618)
    selecciones,seleccion_par=struct.unpack_from('<2I',datos,1666)
    siguiente=struct.unpack_from('<I',datos,1710)[0]
    if not (0<n<=1_000_000 and 1794<=inicio<fin<idx<=len(datos)
            and selecciones<=n and seleccion_par in (0,1)
            and idx==fin+33*(n+selecciones)
            and idx+32*(n+seleccion_par)==siguiente<=len(datos)):
        raise ValueError('Límites de tabla de fases incoherentes.')
    registros={}; ids={}; primarios=set(); claves=set(); p=inicio
    while p<fin:
        if p+12>fin or len(registros)>=n:
            raise ValueError('Cabecera de fase truncada.')
        l,a,b=struct.unpack_from('<3I',datos,p); hasta=p+12+l
        if not 29<=l<=65536 or hasta>fin or max(a,b)>=n or a in primarios or b in ids:
            raise ValueError('Identidad de fase incoherente.')
        v=datos[p+12:hasta]; k=v[:29]; fase=k[28]
        padre,hijo=k[:13].rstrip(b' '),k[13:28].rstrip(b' ')
        if not fase or not padre or not hijo or k in claves:
            raise ValueError('Clave de fase incoherente.')
        campos={}; q=29; anterior=0
        while q<len(v):
            t=v[q];q+=1
            ancho=2 if t==1 else 8 if t in (2,3,7,8) else 0
            if not ancho or t<=anterior or q+ancho>len(v):
                raise ValueError('Campo de fase no contrastado.')
            x=struct.unpack_from('<H' if t==1 else '<d',v,q)[0];q+=ancho
            if ancho==8:
                if not math.isfinite(x) or abs(x)>1e15:
                    raise ValueError('Cantidad de fase no finita.')
                x=Decimal(str(x))
            campos[t]=x; anterior=t
        if 7 not in campos and not (auditoria and fase==1 and campos=={1:1}):
            raise ValueError('Campo 7 ausente.')
        registros[p]=(k,padre,hijo,fase,a,b,tuple(campos.items()))
        ids[b]=p;primarios.add(a);claves.add(k);p=hasta
    if len(registros)!=n or p!=fin:
        raise ValueError('Número de registros no corroborado.')
    for base,ancho in ((fin,33),(idx,32)):
        vistos=set()
        for j in range(base,base+ancho*n,ancho):
            e=datos[j:j+ancho]
            ptr=int.from_bytes(e[-4:],'little')
            if ptr not in registros or ptr in vistos or registros[ptr][0][:ancho-4]!=e[:-4]:
                raise ValueError('Índice de fase incoherente.')
            vistos.add(ptr)
    seleccion=set()
    for j in range(fin+33*n,idx,33):
        e=datos[j:j+33]; ptr=ids.get(int.from_bytes(e[-4:],'little'))
        if ptr is None or ptr in seleccion or registros[ptr][0]!=e[:-4]:
            raise ValueError('Selección de fase incoherente.')
        seleccion.add(ptr)
    if seleccion_par:
        e=datos[idx+32*n:siguiente];ptr=ids.get(int.from_bytes(e[-4:],'little'))
        if ptr is None or registros[ptr][0][:28]!=e[:-4]:
            raise ValueError('Selección de pareja incoherente.')
    return tuple(RegistroFasePZH(*v[1:],p in seleccion) for p,v in registros.items())


def auditar_fases_pzh(datos):
    xs=leer_tabla_fases_pzh(datos)
    relaciones=defaultdict(list)
    for r in auditar_relaciones_pzh(datos):
        relaciones[r.relacion.padre,r.relacion.hijo].append(r.relacion)
    conteo=Counter(); valores=defaultdict(set); fases=Counter()
    for x in xs:
        k=x.padre,x.hijo; rs=relaciones[k]
        campos=dict(x.campos); fases[x.fase]+=1;valores[k].add(campos[7])
        if len(rs)!=1:
            conteo['relacion_ausente_o_ambigua']+=1
            continue
        conteo['relacion_unica']+=1
        for t,rt in ((2,14),(3,15),(7,14),(8,15)):
            if t in campos:
                conteo[f'{t}_vs_{rt}_'+('igual' if campos[t]==rs[0].campos.get(rt) else 'distinto')]+=1
    return {'registros':len(xs),'parejas':len(valores),'por_fase':dict(sorted(fases.items())),
            'parejas_con_campo7_variable':sum(len(v)>1 for v in valores.values()),
            'seleccionados':sum(x.seleccionado for x in xs), 'contraste':dict(conteo),
            'importacion_autorizada':False}


def auditar_roles_clase5_pzh(datos):
    """No infiere naturaleza económica de un concepto por su posición."""
    cs=auditar_conceptos_economicos_pzh(datos)
    clases={c.codigo:dict(c.campos_previos).get(2) for c in cs}
    frec=Counter(c.codigo for c in cs)
    padres=defaultdict(set); hijos=defaultdict(set)
    for x in auditar_relaciones_pzh(datos):
        r=x.relacion
        padres[r.hijo].add(r.padre)
        hijos[r.padre].add(r.hijo)
    roles=Counter()
    for c in cs:
        if dict(c.campos_previos).get(2)!=b'\x05':
            continue
        if frec[c.codigo]!=1 or any(frec[k]!=1 for k in padres[c.codigo]|hijos[c.codigo]):
            roles['identidad_o_enlace_ambiguo']+=1; continue
        clases_padres={clases[p] for p in padres[c.codigo]}
        tipo='descompuesto' if hijos[c.codigo] else 'hoja'
        uso=('capitulo_y_clase5' if {b'\x04',b'\x05'}<=clases_padres else
             'capitulo' if b'\x04' in clases_padres else
             'clase5' if b'\x05' in clases_padres else
             'otro' if padres[c.codigo] else 'sin_padre')
        roles[f'{tipo}_{uso}']+=1
    return dict(roles)
