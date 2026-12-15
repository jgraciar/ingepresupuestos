# SPDX-License-Identifier: GPL-3.0-or-later
"""Pruebas de históricos generados por los motores reales, no documentos ficticios."""
from datetime import date, timedelta
from decimal import Decimal as D
from dataclasses import replace
from types import SimpleNamespace
import hashlib
import json

import pytest

import core.database as db
from core import comparar_presupuestos as C
from core import archivo_financiero as F
from core.finanzas_ofertas import Escenario, Pago
from core.tesoreria_obra import Flujo
from core.financiacion_obra import LineaCredito
from core.intercambio_historicos import preparar_comparacion, preparar_escenario


@pytest.fixture
def datos(tmp_path, monkeypatch):
    monkeypatch.setattr(db, 'DB_PATH', str(tmp_path / 'historicos.db'))
    monkeypatch.setattr(db, '_DECIMALES_PPTO', 2)
    monkeypatch.setattr(db, '_DECIMALES_METRADO', 2)
    db.init_db()
    conn = db.get_db()
    try:
        pids = []
        for n in ('Base', 'Oferta', 'Base nueva', 'Oferta nueva'):
            p = conn.execute("INSERT INTO proyectos (nombre,moneda) VALUES (?, 'Euros')",(n,)).lastrowid
            pids.append(p)
            conn.execute("INSERT INTO partidas (proyecto_id,item,descripcion,unidad,metrado,precio_unitario,nivel,es_titulo) VALUES (?,'01.01','Cable','m',10,?,1,0)",(p,8 if 'Base' in n else 9))
        conn.commit()
    finally:
        conn.close()
    a,b,c,d = pids
    u = SimpleNamespace(es_admin=True,es_invitado=False,id=1)
    v = SimpleNamespace(es_admin=True,es_invitado=False,id=99)
    comparacion = C.comparar_proyectos(a,b,u)
    cap = C.guardar_comparacion_archivada(a,[b],u,'Serie',(comparacion,))
    inicio = date(2026,1,1)
    ofertas = (Escenario(b,(Pago(inicio+timedelta(days=365),comparacion.total_nuevo,'Pago'),)),)
    s1 = F.guardar_escenario_ofertas(cap.id,u,'Financiación',ofertas,inicio,D('.1'))
    s2 = F.guardar_escenario_ofertas(cap.id,u,'Financiación',ofertas,inicio,D('.2'))
    fin = inicio+timedelta(days=10)
    flujos = (Flujo(inicio,'Pago operativo',D(100),'Compra'),Flujo(fin,'Cobro contractual',D(120),'Cobro'))
    t1 = F.guardar_escenario_tesoreria(a,u,'Obra',flujos,inicio,D(0),D(0))
    t2 = F.guardar_escenario_tesoreria(a,u,'Obra',flujos,inicio,D(0),D(0),
                                       linea=LineaCredito(D(100),D('.365'),D(0),fin))
    conn=db.get_db()
    try:
        fila_c=dict(conn.execute('SELECT * FROM comparaciones_archivadas WHERE id=?',(cap.id,)).fetchone())
        filas_f=[dict(conn.execute('SELECT * FROM escenarios_financieros WHERE id=?',(x.id,)).fetchone())
                 for x in (s1,s2,t1,t2)]
    finally:
        conn.close()
    return a,b,c,d,u,v,cap,(s1,s2,t1,t2),fila_c,filas_f


def insertar(conn,tabla,fila):
    cols=list(fila)
    return conn.execute(f"INSERT INTO {tabla} ({','.join(cols)}) VALUES ({','.join('?' for _ in cols)})",
                        tuple(fila.values())).lastrowid


def test_reasignacion_y_lectores_de_produccion(datos):
    a,b,c,d,u,v,cap,originales,fila,escenarios=datos
    mapa={a:c,b:d}
    prep=preparar_comparacion(fila,mapa,v.id)
    assert prep['original']==fila
    assert prep['adaptado']['huella']!=fila['huella']
    conn=db.get_db()
    try:
        nuevo=insertar(conn,'comparaciones_archivadas',prep['adaptado'])
        ids=[]
        for f in escenarios:
            p=preparar_escenario(f,mapa,v.id,{cap.id:(nuevo,a,prep['proyectos_oferta'])})
            assert p['original']==f
            assert p['adaptado']['huella']!=f['huella']
            ids.append(insertar(conn,'escenarios_financieros',p['adaptado']))
        conn.commit()
    finally:
        conn.close()
    actual=C.recuperar_comparacion_archivada(nuevo,v)
    assert actual.proyecto_base_id==c
    o=cap.ofertas[0]
    assert actual.ofertas==(replace(o,proyecto_id=d,
        recursos=replace(o.recursos,proyecto_id=d),
        descompuestos=replace(o.descompuestos,proyecto_id=d)),)
    assert actual.version==cap.version
    for original,identificador in zip(originales,ids):
        recuperado=F.recuperar_escenario(identificador,v)
        assert recuperado.proyecto_id==c
        assert recuperado.version==original.version
        assert recuperado.creada_utc==original.creada_utc
        if original.clase=='ofertas':
            entradas=dict(original.entradas)
            entradas['escenarios']=tuple(replace(x,oferta_id=d) for x in entradas['escenarios'])
            assert recuperado.comparacion_id==nuevo
            assert recuperado.entradas==entradas
            assert recuperado.resultado==tuple(replace(x,oferta_id=d) for x in original.resultado)
        else:
            assert recuperado.comparacion_id is None
            assert recuperado.entradas==original.entradas
            assert recuperado.resultado==original.resultado
        assert F.recuperar_escenario(original.id,u)==original
        with pytest.raises(C.ComparacionInvalida):
            F.recuperar_escenario(identificador,u)
    assert C.recuperar_comparacion_archivada(cap.id,u)==cap


def test_rechazar_huella_y_dependencias(datos):
    a,b,c,d,u,v,cap,_,fila,escenarios=datos
    mapa={a:c,b:d}
    with pytest.raises(C.ComparacionInvalida,match='Huella'):
        preparar_comparacion(dict(fila,contenido=fila['contenido']+' '),mapa,v.id)
    with pytest.raises(C.ComparacionInvalida,match='Falta'):
        preparar_comparacion(fila,{a:c},v.id)
    with pytest.raises(C.ComparacionInvalida,match='comparten'):
        preparar_comparacion(fila,{a:c,b:c},v.id)
    with pytest.raises(C.ComparacionInvalida,match='Metadatos'):
        preparar_comparacion(dict(fila,version=99),mapa,v.id)
    with pytest.raises(C.ComparacionInvalida,match='Falta la comparación'):
        preparar_escenario(escenarios[0],mapa,v.id,{})
    with pytest.raises(C.ComparacionInvalida,match='Base de comparación'):
        preparar_escenario(escenarios[0],mapa,v.id,{cap.id:(100,b,(b,))})
    with pytest.raises(C.ComparacionInvalida,match='discordantes'):
        preparar_escenario(escenarios[0],mapa,v.id,{cap.id:(100,a,(a,))})
    f=dict(escenarios[0])
    x=json.loads(f['contenido'])
    x['motor']=99
    f['contenido']=json.dumps(x,ensure_ascii=False,sort_keys=True,separators=(',',':'))
    f['huella']=hashlib.sha256(f['contenido'].encode()).hexdigest()
    with pytest.raises(C.ComparacionInvalida,match='Motor'):
        preparar_escenario(f,mapa,v.id,{cap.id:(100,a,(b,))})
