# SPDX-License-Identifier: GPL-3.0-or-later
"""Contraste dirigido de escritura, reapertura y recálculo de originales IC.

Solo crea una base desechable. La elección de directo para un escenario
indeterminado es una hipótesis explícita de la prueba, nunca del usuario.
"""
import argparse
from collections import Counter
from decimal import Decimal as D, ROUND_HALF_UP
import io
import json
from pathlib import Path
import tempfile
from zipfile import ZipFile
from core import database as d
from core.auditoria_obra_nativa import auditar_estado_nativo
from core.lectura_dbz import leer_dbz, _registros
from core.materializacion_nativa_ic import materializar_presupuesto_archivado
from core.persistencia_nativa_ic import archivar_estado_nativo
from core.precision_proyecto import PrecisionProyecto, leer_precision
from core.proyeccion_presupuesto_nativo_ic import proyectar_presupuesto_nativo


def _originales(indice,artefactos):
    arr=json.loads(indice.read_text(encoding='utf-8'))
    outer=inner=None;prev_base=prev_arc=prev_src=None
    try:
        for s in arr:
            fuente=s['source'].split('#')[0];base,rest=fuente.split('/',1)
            if Path(base).name!=base or base in ('.','..'):raise ValueError('Ruta de artefacto inválida.')
            if base!=prev_base:
                if inner is not None and inner is not outer:inner.close()
                if outer is not None:outer.close()
                outer=ZipFile(artefactos/base);prev_base=base;prev_arc=None;inner=outer
            if '.zip/' in rest:
                arc,n=rest.split('.zip/',1);arc+='.zip'
                if arc!=prev_arc:
                    if inner is not outer:inner.close()
                    inner=ZipFile(io.BytesIO(outer.read(arc)));prev_arc=arc
            else:
                if inner is not outer:inner.close()
                n=rest;inner=outer;prev_arc=None
            revision=None
            if n.lower().endswith('.dbz'):
                if fuente!=prev_src:rev=leer_dbz(inner.read(n)).revisiones
                revision=int(s['source'].rsplit('#',1)[1]);r=rev[revision].registros
            else:
                names={x.casefold():x for x in inner.namelist()}
                r,_=_registros(inner.read(names[(n[:-3]+'idx').casefold()]),
                               inner.read(names[(n[:-3]+'dat').casefold()]))
            prev_src=fuente
            yield fuente,revision,r
    finally:
        if inner is not None and inner is not outer:inner.close()
        if outer is not None:outer.close()


def comprobar(indice,artefactos):
    c=Counter();esperados={}
    inicial=(d.DB_PATH,d.get_decimales_metrado(),d.get_decimales_ppto(),
             {t:d.get_decimales_cant_acu(t) for t in ('MO','MAT','EQ','SC','OTRO')})
    precision=PrecisionProyecto(metrado=3,pu=3)
    try:
        with tempfile.TemporaryDirectory() as td:
            d.DB_PATH=Path(td)/'contraste.sqlite';d.init_db()
            conn=d.get_db()
            try:
                owner=conn.execute("""INSERT INTO usuarios(nombre,email,password_hash)
                         VALUES ('Prueba','prueba@contraste.invalid','sin-autenticacion')""").lastrowid
                conn.commit()
                for fuente,revision,r in _originales(indice,artefactos):
                    c['instantaneas']+=1
                    a=auditar_estado_nativo(r,decimales=3)
                    modo='directo' if a['presupuesto']['estado']=='indeterminado_ambos' else None
                    x=proyectar_presupuesto_nativo(r,a,decimales_metrado=3,decimales_pu=3,
                                                   escenario_economico=modo)
                    if x['estado']!='proyeccion_conciliada':
                        c[x['estado']]+=1
                        if x.get('problemas'):
                            c.update(z['clase'] for z in x['problemas'])
                        continue
                    iid=archivar_estado_nativo(conn,r,origen=fuente,revision=revision,decimales=3)
                    z=materializar_presupuesto_archivado(conn,iid,propietario_id=owner,
                                      precision=precision,escenario_economico=modo)
                    conn.commit()
                    pid=z['proyecto_id'];esperados[pid]=x
                    c['proyectos_creados']+=1
                    for k in ('capitulos','partidas','auxiliares','recursos','lineas_acu'):c[k]+=z[k]
                    if modo:c['escenario_directo_explicito_prueba']+=1
            finally:conn.close()
            # Una conexión distinta, configuración global deliberadamente incompatible.
            d.set_decimales_metrado(2);d.set_decimales_ppto(2);d.set_decimales_cant_acu(2)
            conn=d.get_db()
            try:
                for pid,x in esperados.items():
                    if leer_precision(conn,pid)!=precision:raise AssertionError(('precision perdida',pid))
                    filas,tot=d.calcular_totales(pid,conn)
                    _comprobar(filas,tot,x)
                    c['reaperturas_conciliadas']+=1
                    # Recalcular primero los análisis auxiliares; la propia
                    # aplicación propaga el PU a sus padres.
                    parts=conn.execute("""SELECT DISTINCT p.id, p.es_subanalisis
                        FROM partidas p JOIN acu_items ai ON ai.partida_id=p.id
                        WHERE p.proyecto_id=? ORDER BY p.es_subanalisis DESC,p.id""",(pid,)).fetchall()
                    for part in parts:
                        d._recalcular_pu(conn,part['id'])
                        items,totales=d.get_acu_items(conn,part['id'])
                        otros=[i for i in items if i['tipo']=='OTRO']
                        if otros:
                            if D(str(totales['OTRO']))!=sum(D(str(i['parcial'])) for i in otros):
                                raise AssertionError(('subtotal Otros incorrecto',part['id']))
                            if any(i['indice_inei'] for i in otros):
                                raise AssertionError('Otros no debe tener índice oficial supuesto.')
                            c['lineas_otros_recalculadas']+=len(otros)
                            c['acus_con_otros']+=1
                    filas,tot=d.calcular_totales(pid,conn);_comprobar(filas,tot,x)
                    c['recalculos_conciliados']+=1;c['acu_recalculados']+=len(parts)
                    if d.get_decimales_metrado()!=2 or d.get_decimales_cant_acu('MO')!=2:
                        raise AssertionError('Configuración global contaminada.')
                conn.commit()
                if conn.execute('PRAGMA foreign_key_check').fetchall():
                    raise AssertionError('Claves foráneas incoherentes.')
            finally:conn.close()
    finally:
        path,dm,dp,ac=inicial;d.DB_PATH=path
        d.set_decimales_metrado(dm);d.set_decimales_ppto(dp)
        for t,n in ac.items():d.set_decimales_cant_acu(n,t)
    return dict(c)


def _comprobar(filas,tot,x):
    monto=lambda n:D(str(n)).quantize(D('.01'),rounding=ROUND_HALF_UP)
    if monto(tot['cd'])!=x['total_declarado'] or monto(tot['total'])!=x['total_declarado']:
        raise AssertionError(('total',tot,x['total_declarado']))
    esp={f['item']:f for f in x['partidas']}
    if len(filas)!=len(esp):raise AssertionError('Número de partidas distinto.')
    for f in filas:
        p=f['partida'];o=esp[p['item']]
        if monto(f['total'])!=o['importe'] or D(str(p['precio_unitario']))!=o['precio_unitario']:
            raise AssertionError(('importe/PU',p['item'],f['total'],p['precio_unitario'],o))


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--indice',type=Path,required=True)
    p.add_argument('--artefactos',type=Path,required=True)
    a=p.parse_args()
    print(json.dumps(comprobar(a.indice,a.artefactos),indent=2,ensure_ascii=False,sort_keys=True))
