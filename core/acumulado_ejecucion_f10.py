# SPDX-License-Identifier: GPL-3.0-or-later
"""Acumulado de ejecución conciliado, independiente del calendario de fases.

La variante histórica permite contrastar cantidades de índice 1 valoradas
al precio presupuestado de índice 0. No asigna fechas, períodos ni precios
históricos sin evidencia; no activa el saldo de forma automática.
"""
from collections import defaultdict
from dataclasses import dataclass
from decimal import Decimal as D, localcontext
from core.proyeccion_derribo_moderno import red
from core.proyeccion_revision_9_2 import proyectar_lectura_f10
from core.campos_conceptos_modernos import leer_campos_conceptos


@dataclass(frozen=True)
class PartidaAcumuladaF10:
    ruta: tuple[int,...]
    padre: bytes
    codigo: bytes
    cantidad: D
    precio_presupuestado: D
    importe: D
    precio_indice_1: D | None


@dataclass(frozen=True)
class AcumuladoF10:
    declarado: D | None
    calculado: D | None
    partidas: tuple[PartidaAcumuladaF10,...]
    capitulos: tuple[tuple[tuple[int,...],bytes,D | None,D],...]
    saldo_activado: bool=False


def conciliar_acumulado_f10(j,conceptos):
    if (j.familia,j.revision) not in ((10,0),(10,2)):
        raise ValueError('Variante histórica no contrastada.')
    p=j.presupuesto;cs={c.codigo:c for c in conceptos}
    if len(cs)!=len(conceptos) or p.raiz not in cs or len(p.filas)!=len(j.relaciones):
        raise ValueError('Correspondencia de conceptos o relaciones incoherente.')
    partes=[];subs=defaultdict(D);capitulos=[]
    with localcontext() as ctx:
        ctx.prec=64
        for f,r in zip(p.filas,j.relaciones):
            if (f.ruta,f.padre,f.codigo)!=(r.ruta,r.padre,r.hijo):raise ValueError('Traza de ejecución incoherente.')
            if f.titulo:continue
            v=dict(r.valores);q=v.get(1)
            if q is None:continue
            if f.precio_nativo is None or q!=red(q,3):raise ValueError('Precio o precisión de cantidad de ejecución no contrastados.')
            precio=f.precio_proyectado;importe=red(q*precio,2)
            partes.append(PartidaAcumuladaF10(f.ruta,f.padre,f.codigo,q,precio,importe,cs[f.codigo].precio_1))
            for i in range(len(f.ruta)):subs[f.ruta[:i]]+=importe
        for f in p.filas:
            if not f.titulo:continue
            observado=cs[f.codigo].precio_1;calculado=subs[f.ruta]
            if red(observado or D(0),2)!=calculado or (observado is None and calculado!=0):
                raise ValueError('Acumulado de capítulo no conciliado.')
            if observado is not None or calculado:capitulos.append((f.ruta,f.codigo,observado,calculado))
        declarado=cs[p.raiz].precio_1;calculado=subs[()]
        if red(declarado or D(0),2)!=calculado or (declarado is None and partes):
            raise ValueError('Acumulado de raíz no conciliado.')
        return AcumuladoF10(declarado,None if declarado is None else calculado,tuple(partes),tuple(capitulos))


def leer_acumulado_f10(datos,*,raiz):
    return conciliar_acumulado_f10(proyectar_lectura_f10(datos,raiz=raiz),leer_campos_conceptos(datos))


def activar_saldo_inicial_f10(conn,proyecto_id,*,fecha_corte,ultima_certificacion,confirmar=False):
    """Activar únicamente tras confirmar fecha y último número documentalmente.

    Se usa el mecanismo existente de saldo inicial, no se crean períodos
    retroactivos. Se recalcula el saldo desde la fuente y se verifica su mapa.
    """
    from core.saldo_inicial_cyp import _fecha,_serial,_huella,leer_saldo_inicial
    from core.proyecto_moderno_simple import recuperar_fuente_moderno
    from core.proyecto_moderno_9_2 import _jsonable
    from dataclasses import asdict
    import hashlib
    if confirmar is not True:raise ValueError('Confirme el corte histórico y el saldo conciliado.')
    _fecha(fecha_corte)
    if type(ultima_certificacion) is not int or not 1<=ultima_certificacion<=1000000:
        raise ValueError('Número de última certificación no válido.')
    datos,m=recuperar_fuente_moderno(conn,proyecto_id)
    if m.get('formato_origen')!='F10' or not m.get('acumulado_obra'):
        raise ValueError('No existe una lectura de acumulado contrastada.')
    a=leer_acumulado_f10(datos,raiz=bytes.fromhex(m['raiz']))
    if a.calculado is None or not a.partidas or _jsonable(asdict(a))!=m['acumulado_obra']:
        raise ValueError('Acumulado de origen inexistente o alterado.')
    conn.execute('SAVEPOINT saldo_f10')
    try:
        if leer_saldo_inicial(conn,proyecto_id) is not None or conn.execute('SELECT 1 FROM valorizaciones WHERE proyecto_id=?',(proyecto_id,)).fetchone():
            raise ValueError('Ya existe saldo o períodos activos.')
        traza={tuple(x['ruta']):x for x in m['partidas']}
        if len(traza)!=len(m['partidas']):raise ValueError('Mapa de partidas ambiguo.')
        partes={}
        conceptos={c.codigo:c for c in leer_campos_conceptos(datos)}
        for p in a.partidas:
            x=traza.get(p.ruta)
            if x is None or x['codigo']!=p.codigo.hex() or x['padre']!=p.padre.hex() or str(x['id']) in partes:
                raise ValueError('Partida histórica sin correspondencia.')
            r=conn.execute('SELECT id,unidad FROM partidas_ppto WHERE id=? AND proyecto_id=? AND es_titulo=0',(x['id'],proyecto_id)).fetchone()
            if r is None:raise ValueError('Partida histórica inexistente.')
            c=conceptos[p.codigo]
            unidad=c.unidad.decode('cp1252') if isinstance(c.unidad,bytes) else c.unidad or ''
            if (r['unidad'] or '')!=unidad:raise ValueError('Unidad de partida histórica modificada.')
            partes[str(x['id'])]={'cantidad':str(p.cantidad),'precio':str(p.precio_presupuestado),'importe':str(p.importe),
                'medicion':None,'codigo':p.codigo.decode('cp1252')}
        d={'version':1,'proyecto_id':proyecto_id,'archivo_id':m['fases_archivadas']['archivo_f10_id'],
           'huella_origen':hashlib.sha256(datos).hexdigest(),'fecha_corte':fecha_corte,'ultima_certificacion':ultima_certificacion,
           'acumulado':str(a.calculado),'partidas':partes,'origen':'F10'}
        s=_serial(d)
        conn.execute('''CREATE TABLE IF NOT EXISTS saldos_iniciales_cyp (
            proyecto_id INTEGER PRIMARY KEY REFERENCES proyectos(id) ON DELETE CASCADE,
            contenido TEXT NOT NULL, huella TEXT NOT NULL)''')
        conn.execute('INSERT INTO saldos_iniciales_cyp VALUES (?,?,?)',(proyecto_id,s,_huella(s)))
        if leer_saldo_inicial(conn,proyecto_id)!=d:raise ValueError('Saldo persistido incoherente.')
        conn.execute('RELEASE saldo_f10');return d
    except BaseException:
        conn.execute('ROLLBACK TO saldo_f10');conn.execute('RELEASE saldo_f10');raise
