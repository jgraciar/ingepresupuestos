# SPDX-License-Identifier: GPL-3.0-or-later
"""Diagnóstico reproducible del alcance real de la reexportación BC3.

Se ejecuta en una copia temporal de la BD histórica. Un rechazo explícito
del escritor es un resultado de diagnóstico, NO una validación de la obra.
"""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import shutil
import sys
import tempfile

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))

from core import database as db, config
from core.bc3_importer import leer_bc3, guardar_presupuesto_bc3
from core.bc3_presupuesto import exportar_presupuesto_bc3
from core.bc3_exporter import ErrorExportacionBC3


def foto(pid):
    items, totales=db.calcular_totales(pid)
    conn=db.get_db()
    try:
        principales=[]
        acu=Counter()
        med=Counter()
        for x in items:
            p=x['partida']
            principales.append((p['item'],p['descripcion'],p['unidad'],p['es_titulo'],
                p['nivel'],p['metrado'],p['precio_unitario'],x['total']))
            if p['es_titulo']:
                continue
            filas,_=db.get_acu_items(conn,p['id'])
            for it in filas:
                acu[(p['item'],it['descripcion'],it['tipo'],it['unidad'],
                    it['cantidad'],it['precio'],it['parcial'],it.get('codigo_bc3_origen'))]+=1
            for f in conn.execute(
                'SELECT descripcion,n_estructuras,n_elementos,area,largo,ancho,alto,parcial '
                'FROM metrados_detalle WHERE partida_id=? ORDER BY orden,id',(p['id'],)):
                med[(p['item'],*tuple(f))]+=1
        proy=conn.execute('SELECT moneda,gf_pct,utilidad_pct,igv_pct FROM proyectos WHERE id=?',(pid,)).fetchone()
        return dict(principales=Counter(principales),acu=acu,med=med,
                    pem=db._rn(totales['cd'],2),pie=tuple(proy))
    finally:
        conn.close()


def diferencias(a,b):
    if isinstance(a,Counter):
        return {'solo_origen':sum((a-b).values()),'solo_destino':sum((b-a).values()),
                'ejemplos_origen':list((a-b).items())[:12],
                'ejemplos_destino':list((b-a).items())[:12]}
    return {'origen':a,'destino':b}


def diagnosticar(fuente,esperado):
    meta=leer_bc3(str(fuente))
    out={
        'archivo':fuente.name,
        'sha256':hashlib.sha256(fuente.read_bytes()).hexdigest(),
        'pem_referencia':esperado,
        'pem_raiz_original':meta['conceptos'].get(meta['raiz'],{}).get('precio'),
        'conceptos':len(meta['conceptos']),
        'mediciones':len(meta['mediciones']),
        'ds':meta['decimales_medicion'],
        'dsp':meta['decimales_linea_medicion'],
        'precision_activa':{'importes':2,'mediciones':2,'rendimientos':4},
    }
    pid,_,info=guardar_presupuesto_bc3(str(fuente))
    a=foto(pid)
    out.update(pem_importado=a['pem'], diferencia_importacion=round(a['pem']-esperado,2),
               avisos_importacion=info['bc3_avisos'][:30],
               numero_avisos=len(info['bc3_avisos']),
               cantidades={'filas':sum(a['principales'].values()),'acu':sum(a['acu'].values()),
                          'mediciones':sum(a['med'].values())})
    destino=Path(db.DB_PATH).with_name('reexportado.bc3')
    try:
        # Diagnóstico sin conversiones equivalentes que puedan ocultar pérdidas.
        exportar_presupuesto_bc3(pid,destino)
    except ErrorExportacionBC3 as exc:
        out.update(estado='bloqueado_por_exportador',motivo=str(exc),
                   validado=False)
        assert not destino.exists(),'Un rechazo no puede dejar un archivo parcial'
        return out
    m=leer_bc3(str(destino))
    nuevo,_,_=guardar_presupuesto_bc3(str(destino))
    b=foto(nuevo)
    assert foto(pid)==a,'La exportación o siguiente importación alteró el presupuesto original'
    out.update(pem_exportado=m['conceptos'][m['raiz']]['precio'],pem_reimportado=b['pem'],
               ds_exportado=m['decimales_medicion'],dsp_exportado=m['decimales_linea_medicion'],
               sha256_exportado=hashlib.sha256(destino.read_bytes()).hexdigest())
    out['diferencias']={k:diferencias(a[k],b[k]) for k in a if a[k]!=b[k]}
    concilia=(a['pem']==esperado==out['pem_exportado']==b['pem']
              and not out['diferencias'] and out['ds']==out['ds_exportado']
              and out['dsp']==out['dsp_exportado'])
    out.update(estado='ciclo_conciliado' if concilia else 'ciclo_con_diferencias',validado=concilia)
    return out


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('fuente',type=Path)
    parser.add_argument('pem',type=float)
    parser.add_argument('informe',type=Path)
    args=parser.parse_args()
    with tempfile.TemporaryDirectory(prefix='ipres-bc3-') as directorio:
        ruta=Path(directorio)/'contraste.db'
        shutil.copyfile(Path(__file__).resolve().parents[1]/'presupuestos_seed.db',ruta)
        db.DB_PATH=config.DB_PATH=ruta
        db.init_db()
        db.set_decimales_ppto(2)
        db.set_decimales_metrado(2)
        db.set_decimales_cant_acu(4)
        informe=diagnosticar(args.fuente,args.pem)
    args.informe.parent.mkdir(parents=True,exist_ok=True)
    contenido=json.dumps(informe,ensure_ascii=False,indent=2,allow_nan=False)
    args.informe.write_text(contenido+'\n',encoding='utf-8')
    print(contenido)


if __name__=='__main__':
    main()
