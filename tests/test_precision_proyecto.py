# SPDX-License-Identifier: GPL-3.0-or-later
"""Pruebas del aislamiento del núcleo; no certifican todavía toda la UI."""
from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from pathlib import Path
import shutil
import threading
import pytest

from core import database as db
from core import config
from core.precision_proyecto import (
    PrecisionProyecto, actual, contexto, cargar, guardar, desde_configuracion,
)


@pytest.fixture
def datos(tmp_path,monkeypatch):
    ruta=tmp_path/'perfiles.db'
    shutil.copyfile(Path(__file__).resolve().parents[1]/'presupuestos_seed.db',ruta)
    monkeypatch.setattr(db,'DB_PATH',ruta)
    monkeypatch.setattr(config,'DB_PATH',ruta)
    db.init_db()
    monkeypatch.setattr(db,'_DECIMALES_PPTO',2)
    monkeypatch.setattr(db,'_DECIMALES_METRADO',2)
    monkeypatch.setattr(db,'_DECIMALES_CANT_ACU',{'MO':4,'MAT':4,'EQ':4,'SC':4})
    perfiles=(PrecisionProyecto(2,2,2,2,2,2,2,'manual'),
              PrecisionProyecto(2,3,2,4,4,4,4,'bc3'))
    conn=db.get_db()
    try:
        rid=conn.execute("INSERT INTO recursos(descripcion,tipo,unidad,precio) VALUES ('Material precisión','MAT','ud',100)").lastrowid
        ids=[]
        for i,perfil in enumerate((*perfiles,None)):
            pid=conn.execute("INSERT INTO proyectos(nombre,moneda) VALUES (?, 'Euros')",(f'Perfil {i}',)).lastrowid
            part=conn.execute("INSERT INTO partidas(proyecto_id,item,descripcion,unidad,metrado,precio_unitario,nivel) VALUES (?,'01','Partida','ud',1.234,100,1)",(pid,)).lastrowid
            conn.execute("INSERT INTO acu_items(partida_id,recurso_id,cantidad,precio) VALUES (?,?,1.2345,100)",(part,rid))
            if perfil is not None:
                guardar(conn,pid,perfil)
            ids.append((pid,part))
        conn.commit()
    finally:
        conn.close()
    return ids,perfiles


def test_perfil_persistente_y_totales(datos):
    (a,b,legado),perfiles=datos
    conn=db.get_db()
    try:
        assert cargar(conn,a[0])==perfiles[0]
        assert cargar(conn,b[0])==perfiles[1]
        assert cargar(conn,legado[0]) is None
        assert [db._rn(db.calcular_totales(pid,conn)[1]['cd'],2) for pid,_ in (a,b,legado)]==[123,123.4,123]
        assert db.get_decimales_metrado()==2
        for (pid,part),esperado in zip((a,b,legado),(123,123.45,123.45)):
            assert db.get_acu_items(conn,part)[0][0]['parcial']==esperado
            assert db._recalcular_pu(conn,part)==esperado
        conn.commit()
    finally:
        conn.close()
    assert db.get_decimales_metrado()==2 and actual() is None
    # Cambia el ajuste por defecto, no los proyectos con perfil.
    db.set_decimales_metrado(1)
    assert db.calcular_totales(a[0])[1]['cd']==151.29
    assert db.calcular_totales(b[0])[1]['cd']==152.34
    assert db.calcular_totales(legado[0])[1]['cd']==148.14
    conn=db.get_db()
    try:
        assert cargar(conn,b[0])==perfiles[1]
    finally:
        conn.close()


def test_contextos_concurrentes_y_restauracion(datos):
    _,(a,b)=datos
    barrera=threading.Barrier(2)
    def tarea(perfil):
        with contexto(perfil):
            barrera.wait(timeout=10)
            resultado=(db.get_decimales_metrado(),db.get_decimales_cant_acu('MAT'),
                       db.parcial_wysiwyg(1.234,100))
            with pytest.raises(RuntimeError):
                with contexto(None):
                    assert db.get_decimales_metrado()==2
                    raise RuntimeError('prueba')
            assert actual()==perfil
            assert desde_configuracion().mediciones==2
        assert actual() is None
        return resultado
    with ThreadPoolExecutor(max_workers=2) as pool:
        x=pool.submit(tarea,a)
        y=pool.submit(tarea,b)
        assert x.result(timeout=15)==(2,2,123)
        assert y.result(timeout=15)==(3,4,123.4)


@pytest.mark.parametrize('valor',[-1,7,True,2.5,'3'])
def test_rechazar_precision_invalida(valor):
    p=PrecisionProyecto(2,3,2,4,4,4,4,'bc3')
    assert PrecisionProyecto.leer(p.serializar())==p
    with pytest.raises(ValueError):
        replace(p,mediciones=valor)
    with pytest.raises(ValueError):
        PrecisionProyecto.leer('{"version":2}')


def test_importacion_bc3_perfiles_distintos(datos,tmp_path):
    from decimal import Decimal as D
    from core.bc3_exporter import Concepto,Componente,Medicion,guardar_bc3
    from core.bc3_importer import guardar_presupuesto_bc3,leer_bc3
    from core.bc3_presupuesto import exportar_presupuesto_bc3
    originales=[]
    for dm,medicion,importe in [(2,'1.23','123.00'),(3,'1.234','123.40')]:
        cs=[Concepto('OBRA##','','Obra de precisión',D(importe)),
            Concepto('P1','ud','Partida',D('100')),
            Concepto('MAT1','ud','Material BC3',D('100'),3)]
        ds={'OBRA':[Componente('P1',cantidad=D(medicion))],
            'P1':[Componente('MAT1')]}
        ms=[Medicion('OBRA','P1',(1,),D(medicion),
                     (('Zona',D(medicion),None,None,None,D(medicion)),))]
        ruta=tmp_path/f'origen-{dm}.bc3'
        guardar_bc3(ruta,cs,ds,ms,dm=dm,dsp=dm)
        pid,_,info=guardar_presupuesto_bc3(str(ruta))
        originales.append((pid,dm,float(importe)))
        assert db.get_decimales_metrado()==2
        conn=db.get_db()
        try:
            perfil=cargar(conn,pid)
            assert perfil.mediciones==dm and perfil.parciales_medicion==dm
            assert perfil==PrecisionProyecto.leer(info['precision_economica'])
        finally:
            conn.close()
    # Cambiar el valor general después de importar ambos.
    db.set_decimales_metrado(1)
    for pid,dm,importe in originales:
        assert db.calcular_totales(pid)[1]['cd']==importe
        ruta=tmp_path/f'exportado-{dm}.bc3'
        exportar_presupuesto_bc3(pid,ruta)
        assert leer_bc3(str(ruta))['decimales_medicion']==dm
        copia,_,_=guardar_presupuesto_bc3(str(ruta))
        assert db.calcular_totales(copia)[1]['cd']==importe
        assert db.get_decimales_metrado()==1
