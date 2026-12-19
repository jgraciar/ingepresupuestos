# SPDX-License-Identifier: GPL-3.0-or-later
"""Relaciones económicas de partidas IC v16/v17 de presupuestos nativos.

Se preservan las tres estructuras originales, los porcentajes con su
base explícita y las referencias complementarias sin coste. El lector
no transforma referencias de seguridad/medios en recursos con precio.
"""
from dataclasses import dataclass
from decimal import Decimal as D, ROUND_HALF_UP, localcontext, DecimalException
from core.certificacion_nativa_v6 import exigir, numero, centimos, VarianteNoContrastada
from core.contraste_certificacion_v17 import _Cursor

# Correspondencia de tipos constatada en las exportaciones homónimas.
# 0 y 2 no se convierten en materiales; 7/8 se preservan como tipos BC3.
_TIPOS_BC3={0:0,2:0,3:0,7:0,16:1,32:2,48:3,64:4,112:7,128:8}


@dataclass(frozen=True)
class RelacionEconomica:
    hijo: bytes
    tipo: int
    rendimientos: tuple[D,D,D]
    bases_porcentaje: tuple[D,D,D] | None
    registro: bytes


@dataclass(frozen=True)
class ConceptoEconomico:
    clave: bytes
    version: int
    tipo: int
    unidad: bytes
    resumen: bytes
    descripcion: bytes
    precios: tuple[D,D,D]
    identificadores: bytes
    indicadores: bytes
    alias: bytes | None
    etiqueta: bytes | None
    relaciones: tuple[RelacionEconomica,...]
    complementos: tuple[bytes,...]
    valores_precomplementarios: tuple[D,...]
    cola_no_interpretada: bytes
    registro: bytes


def leer_concepto_economico_ic(clave,b):
    exigir(isinstance(clave,bytes) and clave.startswith(b'IC') and len(clave)>2,
           'Clave económica IC inválida.')
    c=_Cursor(b);v=c.entero()
    exigir(v in (16,17),'Versión económica IC no contrastada.')
    n=c.entero();exigir(n<=100000,'Identificadores IC económicos fuera de alcance.')
    ids=c.leer(4*n);u=c.texto();fl=c.leer(7);t=fl[1];res=c.texto();desc=c.texto()
    exigir(t in _TIPOS_BC3,'Tipo económico IC no contrastado.')
    ini=c.p;precios=tuple(numero(b,ini+5+8*i) for i in range(3))
    alias=None;etiqueta=None;rs=[];comps=[];previos=[]
    if t==2:
        h=c.leer(34)
        exigir(h[29]==0,'Cabecera de partida económica no contrastada.')
        # El entero anterior al alias no es el contador de relaciones
        # universal: difiere de éste en 16 partidas de las muestras.
        alias=c.texto();opt=c.entero()
        if opt==1:
            exigir(v==17 and c.leer(2)==b'\0\1','Extensión de cabecera económica inválida.')
            etiqueta=c.texto()
            exigir(etiqueta in (b'FSC',b'FLN',b'FCO'),'Etiqueta económica no contrastada.')
        else:exigir(opt==0,'Indicador de cabecera económica desconocido.')
        n=c.entero()
        ancho=43 if v==17 else 42
        exigir(0<n<=100000 and n<=(len(b)-c.p)//(ancho+4),'Número de líneas económicas inválido.')
        for _ in range(n):
            pos=c.p
            exigir(c.entero(1)==(1 if v==17 else 0),'Indicador de línea económica inválido.')
            hijo=c.texto()
            exigir(hijo and b'\0' not in hijo,'Código de hijo económico inválido.')
            f=c.leer(ancho);rt=int.from_bytes(f[2:4],'little')
            exigir(rt in (0,2,3,64) and f[28:-1]==bytes(ancho-29),
                   'Metadatos de línea económica no contrastados.')
            if rt==3:
                exigir(v==17 and f[:2] in (b'\3\0',b'\4\0'),
                       'Indicador de relación de auxiliar no contrastado.')
            else:exigir(f[:2]==bytes(2),'Indicador de línea económica no contrastado.')
            q=tuple(numero(f,j) for j in (4,12,20));bases=None
            if rt==64:
                exigir(f[-1]==1,'Base porcentual explícita ausente.')
                bas=c.leer(24);bases=tuple(numero(bas,j) for j in (0,8,16))
            else:exigir(f[-1]==0,'Extensión económica desconocida.')
            rs.append(RelacionEconomica(b'IC'+hijo,rt,q,bases,b[pos:c.p]))
        # Inicio de pie, anterior a las referencias de medios/complementos.
        # El resto del pie contiene bloques documentales no interpretados.
        if v==16:
            exigir(c.leer(17)==b'\1\1'+bytes(15),'Inicio de pie IC v16 no contrastado.')
        else:
            exigir(c.leer(3)==bytes(3),'Inicio de pie IC v17 no contrastado.')
            opt=c.entero(1)
            if opt==1:
                n=c.entero();exigir(0<n<=100,'Número de valores previos inválido.')
                previos=[numero(c.leer(8),0) for _ in range(n)]
            else:exigir(opt==0,'Indicador de valor previo no contrastado.')
            exigir(c.leer(1)==bytes(1),'Extensión previa a complementos inválida.')
        flag=c.entero(1)
        if flag==1:
            n=c.entero();exigir(0<n<=1000,'Número de complementos inválido.')
            for _ in range(n):
                ch=c.texto()
                exigir(ch.startswith((b'op',b'au')) and b'\0' not in ch,
                       'Código complementario no contrastado.')
                comps.append(b'IC'+ch)
            exigir(len(set(comps))==len(comps),'Referencias complementarias duplicadas.')
        else:exigir(flag==0,'Indicador de complementos desconocido.')
        exigir(len(b)-c.p>=2,'Pie documental IC truncado.')
    cola=b[c.p:]
    return ConceptoEconomico(clave,v,t,u,res,desc,precios,ids,fl,alias,etiqueta,
                             tuple(rs),tuple(comps),tuple(previos),cola,b)


def _decimal(v):
    try:x=D(str(v))
    except (ValueError,TypeError,DecimalException) as exc:
        raise VarianteNoContrastada('Número BC3 de descompuesto inválido.') from exc
    exigir(x.is_finite() and abs(x)<=10**15,'Número BC3 fuera de alcance.')
    return x


def contrastar_descompuestos_obra(registros, *, presupuesto, bc3=None):
    """Contrasta las partidas con el presupuesto ya leído, sin persistir.

    Las tres cantidades de cada relación se calculan independientemente.
    La primera estructura puede conciliarse aunque una alternativa tenga
    cantidad cero y precio almacenado. No se inventan los datos ausentes.
    """
    with localcontext() as ctx:
        ctx.prec=60
        return _contrastar(registros,presupuesto,bc3)


def _contrastar(registros,presupuesto,bc3):
    exigir(isinstance(presupuesto,dict) and presupuesto.get('filas') and presupuesto.get('capitulos'),
           'Se requiere una jerarquía presupuestaria previamente leída.')
    conceptos={k:leer_concepto_economico_ic(k,b) for k,b in registros.items() if k.startswith(b'IC')}
    raiz=b'IC\x01'
    exigir({k for k,c in conceptos.items() if c.tipo==7}=={raiz},'Raíz económica no inequívoca.')
    partes={x['partida'] for x in presupuesto['filas']}
    caps={x['codigo'] for x in presupuesto['capitulos']}
    exigir(caps=={k for k,c in conceptos.items() if c.tipo in (3,7)}
           and all(k in conceptos and conceptos[k].tipo in (0,2) for k in partes),
           'Jerarquía presupuestaria e inventario económico no coinciden.')
    # Se admite reutilización de recursos y auxiliares entre partidas.
    usados=set();activos=set();descompuestos={};diferencias=[];diferencias_bases=[]
    def recorrer(k,prof):
        exigir(k in conceptos and k not in activos and prof<64,
               'Hijo económico ausente, cíclico o demasiado profundo.')
        if k in usados:return
        usados.add(k);activos.add(k)
        c=conceptos[k]
        if c.tipo==2:
            sumas=[D(0)]*3;brutas=[D(0)]*3;filas=[]
            for rel in c.relaciones:
                exigir(rel.hijo in conceptos,'Hijo de descompuesto ausente.')
                h=conceptos[rel.hijo]
                exigir(h.tipo not in (3,7,112,128),'Tipo de hijo económico no contrastado.')
                recorrer(rel.hijo,prof+1)
                if rel.bases_porcentaje is not None:
                    exigir(h.tipo==64 and h.unidad==b'%' and h.precios==(0,0,0),
                           'Recurso de porcentaje no contrastado.')
                    pr=rel.bases_porcentaje
                    dif_bases=tuple(pr[j]-sumas[j] for j in range(3))
                    # En una estructura sin rendimiento no se generaliza
                    # el significado de su base almacenada.
                    for j in range(3):
                        if rel.rendimientos[j]!=0 and dif_bases[j]:
                            diferencias_bases.append((k,rel.hijo,j,dif_bases[j]))
                else:
                    exigir(h.tipo!=64,'Porcentaje sin base explícita.')
                    pr=h.precios;dif_bases=None
                importes=tuple(rel.rendimientos[j]*pr[j] for j in range(3))
                red=tuple(centimos(x) for x in importes)
                brutas=[x+y for x,y in zip(brutas,importes)]
                sumas=[x+y for x,y in zip(sumas,red)]
                filas.append({'hijo':rel.hijo,'tipo_relacion':rel.tipo,'tipo_concepto':h.tipo,
                              'rendimientos_originales':rel.rendimientos,'precios_originales':h.precios,
                              'bases_porcentaje':rel.bases_porcentaje,'diferencias_bases_previas':dif_bases,
                              'importes':red})
            for h in c.complementos:
                exigir(h in conceptos and conceptos[h].tipo in (112,128)
                       and conceptos[h].precios==(0,0,0),'Complemento de coste no contrastado.')
                recorrer(h,prof+1)
            dif=tuple(c.precios[j]-sumas[j] for j in range(3))
            dif_final=tuple(c.precios[j]-centimos(brutas[j]) for j in range(3))
            if dif[0]:diferencias.append(k)
            estados=[]
            for j in range(3):
                tiene_rendimiento=any(r.rendimientos[j]!=0 for r in c.relaciones)
                if not tiene_rendimiento:
                    estado='precio_sin_rendimientos' if c.precios[j]!=0 else 'sin_magnitud'
                else:
                    estado='diferencia' if dif[j] or any(x[0]==k and x[2]==j for x in diferencias_bases) else 'conciliado'
                estados.append(estado)
            descompuestos[k]={'estado_estructuras':tuple(estados),'precios_originales':c.precios,'calculados_por_linea':tuple(sumas),
                              'calculados_redondeo_final':tuple(centimos(x) for x in brutas),
                              'diferencias':dif,'diferencias_redondeo_final':dif_final,
                              'filas':tuple(filas),'complementos':c.complementos}
        activos.remove(k)
    for k in sorted(partes):recorrer(k,0)
    # Conservar también los descompuestos que no estén en el árbol de
    # partidas; nunca perder sus códigos por no haberlos utilizado.
    no_usados=tuple(sorted(set(conceptos)-usados-caps))
    for k,c in conceptos.items():
        if c.tipo==2 and k not in usados:recorrer(k,0)
    tipos={}
    for c in conceptos.values():tipos[c.tipo]=tipos.get(c.tipo,0)+1
    resultado={'estado':'diferencia' if diferencias or any(x[2]==0 for x in diferencias_bases)
               else 'conciliado_principal','conceptos':conceptos,'conteo_tipos':tipos,
               'descompuestos':descompuestos,'diferencias_principal':tuple(sorted(diferencias)),
               'diferencias_bases':tuple(diferencias_bases),'no_usados_en_presupuesto':no_usados,
               'importacion_autorizada':False}
    if bc3 is not None:resultado['contraste_bc3']=_contrastar_bc3(conceptos,bc3)
    return resultado


def _contrastar_bc3(conceptos,bc3):
    exigir(isinstance(bc3,dict) and isinstance(bc3.get('conceptos'),dict)
           and isinstance(bc3.get('descomp'),dict) and isinstance(bc3.get('raiz'),str),
           'Modelo BC3 económico incompleto.')
    def codigo(k):
        try:return bc3['raiz'] if k==b'IC\x01' else k[2:].decode('cp1252')
        except UnicodeError as exc:
            raise VarianteNoContrastada('Código económico IC no representable.') from exc
    dif=[];ausentes=[];nconceptos=0;nlineas=0;ncomplementos=0
    for k,c in conceptos.items():
        p=codigo(k);b=bc3['conceptos'].get(p)
        if b is None:ausentes.append(p);continue
        nconceptos+=1
        exigir(isinstance(b,dict),'Concepto BC3 económico inválido.')
        if 'precio' not in b:
            dif.append((p,'precio_ausente_bc3'))
        elif _decimal(b['precio'])!=c.precios[0]:
            # Se tolera únicamente la diferencia a seis decimales (residuo
            # de representación en las muestras), no una diferencia de céntimos.
            if (_decimal(b['precio'])-c.precios[0]).quantize(D('.000001'),rounding=ROUND_HALF_UP):
                dif.append((p,'precio',c.precios[0],_decimal(b['precio'])))
        if b.get('tipo')!=_TIPOS_BC3[c.tipo]:
            dif.append((p,'tipo',c.tipo,b.get('tipo')))
        if c.tipo!=2:continue
        esperado=[codigo(r.hijo) for r in c.relaciones]+[codigo(h) for h in c.complementos]
        br=bc3['descomp'].get(p,())
        if esperado!=[r[0] for r in br]:
            dif.append((p,'relaciones',tuple(esperado),tuple(r[0] for r in br)))
            continue
        for rel,r in zip(c.relaciones,br):
            nlineas+=1
            q=_decimal(r[1])*_decimal(r[2])
            if (q-rel.rendimientos[0]).quantize(D('.000001'),rounding=ROUND_HALF_UP):
                dif.append((p,'rendimiento',codigo(rel.hijo),rel.rendimientos[0],q))
        for h,r in zip(c.complementos,br[len(c.relaciones):]):
            ncomplementos+=1
            q=_decimal(r[1])*_decimal(r[2])
            if q!=1:
                dif.append((p,'cantidad_complemento_bc3',codigo(h),q))
    ajenos=tuple(sorted(set(bc3['conceptos'])-{codigo(k) for k in conceptos}))
    return {'conceptos_comparados':nconceptos,'lineas_economicas_comparadas':nlineas,
            'complementos_comparados':ncomplementos,'ausentes_bc3':tuple(sorted(ausentes)),
            'conceptos_solo_bc3':ajenos,'diferencias':tuple(dif),'importacion_autorizada':False}
