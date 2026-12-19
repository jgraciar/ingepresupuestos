# SPDX-License-Identifier: GPL-3.0-or-later
"""Comprueba la consulta de certificaciones reales tras trasladar la obra .db."""
import argparse
from collections import Counter
import json
from pathlib import Path
import tempfile
from core import database as d
from core.auditoria_obra_nativa import auditar_estado_nativo
from core.exporter import exportar_proyecto_db
from core.historial_nativo_ic import consultar_historial_nativo
from core.ingepresupuestos_db_importer import importar_proyecto_db_directo
from core.materializacion_nativa_ic import materializar_presupuesto_archivado
from core.persistencia_nativa_ic import archivar_componentes_nativos, archivar_revisiones_nativas
from core.precision_proyecto import PrecisionProyecto
from scripts.comprobar_materializacion_nativa_ic import _originales
from scripts.comprobar_portabilidad_nativa_ic import _componentes, _owner


def _sin_ids(h):
    """Compara todos los datos históricos salvo identificadores locales."""
    return {**h,'proyecto_id':None,'instantanea_id':None,
        'mediciones':tuple({**f,'partida_id':None} for f in h['mediciones']),
        'certificaciones':{**h['certificaciones'],'periodos':None
            if h['certificaciones']['periodos'] is None else tuple(
                {**p,'partidas':tuple({**f,'partida_id':None} for f in p['partidas'])}
                for p in h['certificaciones']['periodos'])}}


def comprobar(indice,artefactos,*,incorporar=False):
    inicial=d.DB_PATH;cuenta=Counter();series=set();archivos={}
    try:
        with tempfile.TemporaryDirectory() as td:
            td=Path(td);a=td/'a.sqlite';b=td/'b.sqlite';p=td/'obra.db'
            d.DB_PATH=a;d.init_db();src=d.get_db()
            d.DB_PATH=b;d.init_db();dst=d.get_db()
            try:
                u=_owner(src,'a@prueba.invalid');src.commit()
                du=_owner(dst,'b@prueba.invalid');dst.commit()
                for fuente,rev,r in _originales(indice,artefactos):
                    if b'DG_DATCERTIF' not in r:continue
                    estado=auditar_estado_nativo(r,decimales=3)
                    cert=estado['certificaciones']
                    n=len(cert['periodos'] or ())
                    # Una sola copia de la obra histórica v5; la serie v6
                    # requiere el contenedor completo y cada revisión.
                    if cert.get('version')==5 and (5 in series or rev is not None):continue
                    if cert.get('version')==6 and rev is None:continue
                    if cert['estado'] not in ('conciliada','sin_periodos'):continue
                    d.DB_PATH=a
                    if rev is None:
                        idx,dat,dbd=_componentes(fuente,artefactos)
                        iid=archivar_componentes_nativos(src,idx,dat,dbd=dbd,origen=fuente,decimales=3)
                    else:
                        if fuente not in archivos:
                            archivos[fuente]=archivar_revisiones_nativas(src,_componentes(fuente,artefactos),
                                                        origen=fuente,decimales=3)
                        iid=archivos[fuente][rev]
                    modo='directo' if estado['presupuesto']['estado']=='indeterminado_ambos' else None
                    z=materializar_presupuesto_archivado(src,iid,propietario_id=u,
                                      precision=PrecisionProyecto(metrado=3,pu=3),escenario_economico=modo)
                    src.commit();pid=z['proyecto_id'];h=consultar_historial_nativo(src,pid)
                    assert len(h['certificaciones']['periodos'])==n
                    cuenta['estados_consultados']+=1
                    if incorporar and n:
                        from core.valorizaciones_nativas_ic import incorporar_certificaciones_nativas
                        src.execute("UPDATE proyectos SET estado='ejecutado' WHERE id=?",(pid,))
                        ids=incorporar_certificaciones_nativas(src,pid,propietario_id=u)
                        assert len(ids)==n
                        src.commit()
                        cuenta['estados_con_certificacion_incorporada']+=1
                    exportar_proyecto_db(pid,str(p))
                    d.DB_PATH=b;nuevo=importar_proyecto_db_directo(str(p),pid,propietario_id=du)
                    otro=consultar_historial_nativo(dst,nuevo)
                    assert _sin_ids(h)==_sin_ids(otro)
                    assert not dst.execute('PRAGMA foreign_key_check').fetchall()
                    vals=dst.execute('SELECT id FROM valorizaciones WHERE proyecto_id=? ORDER BY numero',(nuevo,)).fetchall()
                    assert len(vals)==(n if incorporar else 0)
                    if incorporar and n:
                        from core.valorizacion import get_valorizacion_detalle
                        from decimal import Decimal as D
                        for vid,periodo in zip(vals,otro['certificaciones']['periodos']):
                            filas,res=get_valorizacion_detalle(vid[0],conn=dst,incluir_reajuste=False)
                            assert D(str(res['act_val']))==periodo['incremento_nativo']
                            assert D(str(res['acu_val']))==periodo['acumulado_nativo']
                            por_id={f['id']:f for f in filas}
                            for f in periodo['partidas']:
                                assert D(str(por_id[f['partida_id']]['act_val']))==f['incremento_importe']
                                assert D(str(por_id[f['partida_id']]['acu_val']))==f['importe_acumulado']
                            cuenta['periodos_operativos_conciliados']+=1
                    if incorporar and n:
                        from core.curva_s import curva_s_comparada
                        for base in ('semana','mes','mes_cal'):
                            curva=curva_s_comparada(nuevo,base)
                            periodos=otro['certificaciones']['periodos']
                            assert len(curva['reales'])==len(periodos)
                            for real,periodo in zip(curva['reales'],periodos):
                                assert real['origen_nativo']=='IC'
                                assert real['hasta']==periodo['fecha'].isoformat()
                                assert D(str(real['act_val']))==periodo['incremento_nativo']
                                assert D(str(real['acu_val']))==periodo['acumulado_nativo']
                            total=sum((D(str(f['x_mon'])) for f in curva['filas'] if f['x_mon'] is not None),D(0))
                            assert total==periodos[-1]['acumulado_nativo']
                            assert all(b['x']>a['x'] for a,b in zip(curva['reales'],curva['reales'][1:]))
                            assert all(f['real_bloqueado'] for f in curva['filas'])
                            cuenta['curvas_operativas_conciliadas']+=1
                            cuenta['cortes_curva_conciliados']+=n
                    cuenta['estados_conciliados_tras_traslado']+=1
                    for f in otro['mediciones']:cuenta['puestos_tabla_'+f['estado_vinculo']]+=1
                    final=rev is None or rev==len(archivos[fuente])-1
                    if final:
                        series.add(cert['version'])
                        for periodo in otro['certificaciones']['periodos']:
                            assert periodo['diferencia_incremento']==periodo['diferencia_acumulado']==0
                            cuenta['periodos_distintos']+=1
                            for f in periodo['partidas']:
                                cuenta['lineas_certificacion_'+f['estado_vinculo']]+=1
                                if f['diferencia_incremento_precio_actual']:
                                    cuenta['diferencias_redondeo_conservadas']+=1
                        print(f"{fuente} revisión {rev}: {n} periodos",flush=True)
                cuenta['series_distintas']=len(series)
            finally:src.close();dst.close()
    finally:d.DB_PATH=inicial
    return dict(cuenta)


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--indice',type=Path,required=True)
    p.add_argument('--artefactos',type=Path,required=True)
    p.add_argument('--incorporar',action='store_true')
    a=p.parse_args()
    print(json.dumps(comprobar(a.indice,a.artefactos,incorporar=a.incorporar),indent=2,ensure_ascii=False,sort_keys=True))
