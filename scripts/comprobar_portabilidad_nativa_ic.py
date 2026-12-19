# SPDX-License-Identifier: GPL-3.0-or-later
"""Contraste dirigido de exportación/reimportación .db de presupuestos IC."""
import argparse
from collections import Counter
from contextlib import closing
import io
import json
from pathlib import Path
import tempfile
from zipfile import ZipFile
from core import database as d
from core.auditoria_obra_nativa import auditar_estado_nativo
from core.exporter import exportar_proyecto_db
from core.ingepresupuestos_db_importer import importar_proyecto_db_directo
from core.materializacion_nativa_ic import materializar_presupuesto_archivado
from core.persistencia_nativa_ic import archivar_estado_nativo, archivar_componentes_nativos, archivar_revisiones_nativas, releer_estado_nativo
from core.precision_proyecto import PrecisionProyecto, leer_precision
from core.proyeccion_presupuesto_nativo_ic import proyectar_presupuesto_nativo
from scripts.comprobar_materializacion_nativa_ic import _originales, _comprobar


def _componentes(fuente, artefactos):
    base,rest=fuente.split('/',1)
    with ZipFile(artefactos/base) as outer:
        if '.zip/' in rest:
            arc,n=rest.split('.zip/',1)
            with ZipFile(io.BytesIO(outer.read(arc+'.zip'))) as inner:
                return _leer_componentes(inner,n)
        return _leer_componentes(outer,rest)


def _leer_componentes(z,n):
    if n.lower().endswith('.dbz'):
        return z.read(n)
    nombres={x.casefold():x for x in z.namelist()}
    return [z.read(nombres[(n[:-3]+e).casefold()]) for e in ('idx','dat','dbd')]


def _owner(c,email):
    return c.execute("INSERT INTO usuarios(nombre,email,password_hash) VALUES ('Prueba',?,'sin-autenticacion')",(email,)).lastrowid


def comprobar(indice,artefactos):
    cuenta=Counter()
    inicial=(d.DB_PATH,d.get_decimales_metrado(),d.get_decimales_ppto(),
             {t:d.get_decimales_cant_acu(t) for t in ('MO','MAT','EQ','SC','OTRO')})
    precision=PrecisionProyecto(metrado=3,pu=3)
    try:
        with tempfile.TemporaryDirectory() as td:
            td=Path(td);origen=td/'origen.sqlite';destino=td/'destino.sqlite';paquete=td/'portable.db'
            d.DB_PATH=origen;d.init_db()
            with closing(d.get_db()) as src:
                u=_owner(src,'origen@prueba.invalid');src.commit()
            d.DB_PATH=destino;d.init_db()
            with closing(d.get_db()) as dst:
                _owner(dst,'otro@prueba.invalid')
                du=_owner(dst,'destino@prueba.invalid')
                dst.execute("INSERT INTO proyectos(nombre,usuario_id) VALUES ('Anterior',?)",(du,))
                dst.commit()
            d.set_decimales_metrado(2);d.set_decimales_ppto(2);d.set_decimales_cant_acu(2)
            for fuente,revision,r in _originales(indice,artefactos):
                cuenta['instantaneas']+=1
                a=auditar_estado_nativo(r,decimales=3)
                modo='directo' if a['presupuesto']['estado']=='indeterminado_ambos' else None
                x=proyectar_presupuesto_nativo(r,a,decimales_metrado=3,decimales_pu=3,escenario_economico=modo)
                if x['estado']!='proyeccion_conciliada':
                    cuenta[x['estado']]+=1
                    continue
                d.DB_PATH=origen
                src=d.get_db()
                try:
                    if not cuenta['paquetes_componentes_originales'] and fuente.lower().endswith('.dbd'):
                        idx,dat,dbd=_componentes(fuente,artefactos)
                        iid=archivar_componentes_nativos(src,idx,dat,origen=fuente,decimales=3,dbd=dbd)
                        cuenta['paquetes_componentes_originales']+=1
                    elif not cuenta['paquetes_dbz_originales'] and fuente.lower().endswith('.dbz'):
                        iid=archivar_revisiones_nativas(src,_componentes(fuente,artefactos),
                                                        origen=fuente,decimales=3)[revision]
                        cuenta['paquetes_dbz_originales']+=1
                    else:
                        iid=archivar_estado_nativo(src,r,origen=fuente,revision=revision,decimales=3)
                    z=materializar_presupuesto_archivado(src,iid,propietario_id=u,precision=precision,escenario_economico=modo)
                    src.commit();pid=z['proyecto_id'];cuenta['presupuestos']+=1
                    datos=releer_estado_nativo(src,iid)
                    exportar_proyecto_db(pid,str(paquete))
                    cuenta['exportados']+=1
                    d.DB_PATH=destino
                    nuevo=importar_proyecto_db_directo(str(paquete),pid,propietario_id=du)
                    dst=d.get_db()
                    try:
                        assert leer_precision(dst,nuevo)==precision
                        _comprobar(*d.calcular_totales(nuevo,dst),x)
                        prop,di=dst.execute('SELECT propietario_id,instantanea_id FROM nativa_ic_proyectos WHERE proyecto_id=?',(nuevo,)).fetchone()
                        assert prop==du
                        copia=releer_estado_nativo(dst,di)
                        assert copia['registros']==datos['registros'] and copia['fuentes']==datos['fuentes'] and copia['coincide_auditoria_archivada']
                        for tabla in ('nativa_ic_partidas_origen','nativa_ic_recursos_origen'):
                            assert src.execute(f'SELECT COUNT(*) FROM {tabla} WHERE proyecto_id=?',(pid,)).fetchone()[0]==dst.execute(f'SELECT COUNT(*) FROM {tabla} WHERE proyecto_id=?',(nuevo,)).fetchone()[0]
                        cuenta['reimportados_conciliados']+=1
                        parts=dst.execute("""SELECT DISTINCT p.id,p.es_subanalisis FROM partidas p
                            JOIN acu_items ai ON ai.partida_id=p.id WHERE p.proyecto_id=?
                            ORDER BY p.es_subanalisis DESC,p.id""",(nuevo,)).fetchall()
                        for f in parts:d._recalcular_pu(dst,f['id'])
                        _comprobar(*d.calcular_totales(nuevo,dst),x)
                        cuenta['recalculados_conciliados']+=1;cuenta['acu_recalculados']+=len(parts)
                        assert not dst.execute('PRAGMA foreign_key_check').fetchall()
                        dst.commit()
                    finally:dst.close()
                finally:src.close()
    finally:
        path,dm,dp,ac=inicial;d.DB_PATH=path
        d.set_decimales_metrado(dm);d.set_decimales_ppto(dp)
        for t,n in ac.items():d.set_decimales_cant_acu(n,t)
    return dict(cuenta)


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--indice',type=Path,required=True)
    p.add_argument('--artefactos',type=Path,required=True)
    a=p.parse_args()
    print(json.dumps(comprobar(a.indice,a.artefactos),indent=2,ensure_ascii=False,sort_keys=True))
