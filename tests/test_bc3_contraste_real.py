# SPDX-License-Identifier: GPL-3.0-or-later
"""Contraste de exportación BC3 con documentos oficiales descargados por CI.

No redistribuye los archivos ni cambia el núcleo para forzar coincidencias.
El perfil de medición se importa automáticamente; la configuración general
se mantiene en dos decimales. No certifica todavía informes ni interfaz.
"""
import os
import hashlib
from pathlib import Path
from collections import Counter
import shutil
import pytest

from core import database as db
from core import config
from core.bc3_importer import leer_bc3, guardar_presupuesto_bc3, import_biblioteca_bc3
from core.bc3_presupuesto import exportar_presupuesto_bc3
from core.bc3_biblioteca import exportar_biblioteca_bc3

pytestmark = pytest.mark.skipif(not os.environ.get('BC3_REAL'), reason='Requiere documento oficial BC3_REAL')


@pytest.fixture
def bd(tmp_path, monkeypatch):
    ruta=tmp_path/'contraste.db'
    shutil.copyfile(Path(__file__).resolve().parents[1]/'presupuestos_seed.db',ruta)
    monkeypatch.setattr(db,'DB_PATH',ruta)
    monkeypatch.setattr(config,'DB_PATH',ruta)
    db.init_db()
    monkeypatch.setattr(db,'_DECIMALES_PPTO',2)
    monkeypatch.setattr(db,'_DECIMALES_METRADO',2)
    monkeypatch.setattr(db,'_DECIMALES_CANT_ACU',{'MO':4,'MAT':4,'EQ':4,'SC':4})
    return ruta


def _fuente():
    ruta=Path(os.environ['BC3_REAL'])
    print('Fuente:',ruta.name,'SHA256:',hashlib.sha256(ruta.read_bytes()).hexdigest())
    meta=leer_bc3(str(ruta))
    print('Conceptos:',len(meta['conceptos']),'Descompuestos:',len(meta['descomp']),
          'Mediciones:',len(meta['mediciones']),'DS:',meta['decimales_medicion'],
          'DSP:',meta['decimales_linea_medicion'],'Divisa:',meta['divisa'])
    return ruta,meta


def _foto(pid):
    items,t=db.calcular_totales(pid)
    conn=db.get_db()
    try:
        from core.precision_proyecto import cargar
        perfil=cargar(conn,pid)
        assert perfil is not None
        principales=[]
        ac=Counter()
        med=Counter()
        for x in items:
            p=x['partida']
            principales.append((p['descripcion'],p['unidad'],p['es_titulo'],
                p['nivel'],db._rn(p['metrado'],perfil.mediciones),
                p['precio_unitario'],db._rn(x['total'],2)))
            if p['es_titulo']:
                continue
            filas,_=db.get_acu_items(conn,p['id'])
            for i in filas:
                ac[(p['item'],i['descripcion'],i['tipo'],i['unidad'],i['cantidad'],
                    i['precio'],i['parcial'])]+=1
            for f in conn.execute('SELECT descripcion,n_elementos,largo,ancho,alto,parcial FROM metrados_detalle WHERE partida_id=? ORDER BY orden,id',(p['id'],)):
                med[(p['item'],*tuple(f))]+=1
        return principales,ac,med,db._rn(t['cd'],2)
    finally:
        conn.close()


def _comparar(a,b,etiqueta,errores):
    if a!=b:
        print(etiqueta,': diferencias')
        if isinstance(a,Counter):
            print('Solo origen:',sum((a-b).values()),list((a-b).items())[:12])
            print('Solo destino:',sum((b-a).values()),list((b-a).items())[:12])
        else:
            print('Longitudes:',len(a),len(b))
            print('Primeras diferencias:',[(i,x,y) for i,(x,y) in enumerate(zip(a,b)) if x!=y][:12])
        errores.append(etiqueta)


def test_presupuesto_real(bd,tmp_path,monkeypatch):
    ruta,meta=_fuente()
    from core.precision_proyecto import cargar
    assert db.get_decimales_metrado()==2
    pid,_,info=guardar_presupuesto_bc3(str(ruta))
    assert db.get_decimales_metrado()==2
    conn=db.get_db()
    try:
        perfil=cargar(conn,pid)
        assert perfil.mediciones==meta['decimales_medicion']
        assert perfil.parciales_medicion==meta['decimales_linea_medicion']
        assert perfil.procedencia=='bc3'
        print('Perfil persistido:',perfil.serializar())
    finally:
        conn.close()
    a=_foto(pid)
    esperado=float(os.environ['PEM_OFICIAL'])
    print('PEM oficial:',esperado,'PEM importado:',a[3])
    print('Partidas y títulos:',len(a[0]),'ACU:',sum(a[1].values()),'Líneas medición:',sum(a[2].values()))
    print('Naturalezas de ACU:',dict(Counter({t:sum(n for k,n in a[1].items() if k[2]==t) for t in {k[2] for k in a[1]}})))
    print('Advertencias de importación:',info['bc3_avisos'][:20])
    assert a[3]==esperado
    destino=tmp_path/'reexportado.bc3'
    exportar_presupuesto_bc3(pid,destino,permitir_mediciones_equivalentes=True)
    bmeta=leer_bc3(str(destino))
    assert bmeta['decimales_medicion']==meta['decimales_medicion']
    print('Precisión exportada DS:',bmeta['decimales_medicion'],
          'DSP:',bmeta['decimales_linea_medicion'],
          'Líneas con expresión:',sum(ln[0]=='3' for m in bmeta['mediciones'] for ln in m['lineas']))

    assert bmeta['conceptos'][bmeta['raiz']]['precio']==esperado
    print('SHA256 exportación:',hashlib.sha256(destino.read_bytes()).hexdigest())
    nuevo,_,_=guardar_presupuesto_bc3(str(destino))
    assert db.get_decimales_metrado()==2
    b=_foto(nuevo)
    assert _foto(pid)==a
    print('PEM reimportado:',b[3])
    errores=[]
    _comparar(a[0],b[0],'Partidas, jerarquía, mediciones y precios',errores)
    _comparar(a[1],b[1],'Recursos y ACU',errores)
    _comparar(a[2],b[2],'Detalle de mediciones',errores)
    assert b[3]==esperado
    assert not errores,errores


def _biblioteca(prefijo):
    conn=db.get_db()
    try:
        cus=Counter()
        ins=Counter()
        grupos=set()
        for c in conn.execute('SELECT id,descripcion,unidad,costo_unitario,grupo FROM biblioteca_cu WHERE grupo=? OR grupo LIKE ? ORDER BY id',(prefijo,prefijo+' · %')):
            grupo=c['grupo']
            grupos.add(grupo)
            sufijo=grupo.removeprefix(prefijo+' · ') if grupo!=prefijo else ''
            clave=(sufijo,c['descripcion'],c['unidad'],c['costo_unitario'])
            cus[clave]+=1
            for r in conn.execute('SELECT r.descripcion,r.tipo,r.unidad,i.cantidad,COALESCE(i.precio,r.precio,0) FROM biblioteca_acu_items i JOIN recursos r ON r.id=i.recurso_id WHERE i.cu_id=?',(c['id'],)):
                ins[(*clave,*tuple(r))]+=1
        return cus,ins,grupos
    finally:
        conn.close()


def test_biblioteca_real(bd,tmp_path):
    ruta,meta=_fuente()
    r=import_biblioteca_bc3(str(ruta),modo='duplicar',nombre_base='CONTRASTE_ORIGEN')
    a=_biblioteca('CONTRASTE_ORIGEN')
    print('CU importados:',r['n_creados'],'Conciliados:',r['n_cuadran'],'Descuadres:',len(r['descuadres']))
    print('Primeros descuadres:',r['descuadres'][:20])
    assert r['n_creados']>=1000
    destino=tmp_path/'biblioteca.bc3'
    exportar_biblioteca_bc3(destino,divisa=meta['divisa'],grupos=sorted(a[2]))
    bmeta=leer_bc3(str(destino))
    assert not bmeta['mediciones']
    print('Conceptos exportados:',len(bmeta['conceptos']),'SHA256:',hashlib.sha256(destino.read_bytes()).hexdigest())
    s=import_biblioteca_bc3(str(destino),modo='duplicar',nombre_base='CONTRASTE_DESTINO')
    # El exportador usa como capítulo el grupo completo de origen, que
    # el importador antepone al nuevo nombre de base.
    b=_biblioteca('CONTRASTE_DESTINO')
    def normalizar(c):
        return Counter({(k[0].removeprefix('CONTRASTE_ORIGEN · ') if k[0]!='CONTRASTE_ORIGEN' else '',*k[1:]):v for k,v in c.items()})
    errores=[]
    _comparar(a[0],normalizar(b[0]),'Precios unitarios y grupos',errores)
    _comparar(a[1],normalizar(b[1]),'Descompuestos y precios de uso',errores)
    assert s['n_creados']==r['n_creados']
    assert s['n_cuadran']==s['n_creados'],s['descuadres'][:20]
    assert not errores,errores
    assert not r['descuadres'],'El importador original ya presentaba diferencias respecto a la base oficial'
