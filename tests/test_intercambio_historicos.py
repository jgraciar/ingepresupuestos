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


def test_importacion_grupal_y_procedencia(datos,tmp_path):
    import sqlite3
    from core.intercambio_grupo_db import importar_grupo_db
    a,b,c,d,u,v,cap,originales,fila,escenarios=datos
    origen=tmp_path/'origen.db'
    conn=db.get_db()
    try:
        # Cuenta local del receptor: no se obtiene del archivo de intercambio.
        conn.execute("INSERT INTO usuarios (id,nombre,email,password_hash,rol,activo) VALUES (99,'Receptor','receptor@example.invalid','no-utilizable','usuario',1)")
        conn.commit()
        copia=sqlite3.connect(origen)
        try:
            conn.backup(copia)
        finally:
            copia.close()
        antes={r[0] for r in conn.execute('SELECT id FROM proyectos')}
    finally:
        conn.close()
    sha=hashlib.sha256(origen.read_bytes()).hexdigest()
    # Debe revertirse incluso el primer proyecto, no solo el histórico.
    with pytest.raises(C.ComparacionInvalida,match='Falta'):
        importar_grupo_db(origen,[a],u.id,v)
    conn=db.get_db()
    try:
        assert {r[0] for r in conn.execute('SELECT id FROM proyectos')}==antes
        assert conn.execute("SELECT COUNT(*) FROM comparaciones_archivadas").fetchone()[0]==1
        assert conn.execute("SELECT COUNT(*) FROM escenarios_financieros").fetchone()[0]==4
    finally:
        conn.close()
    resultado=importar_grupo_db(origen,[a,b],u.id,v)
    assert set(resultado['proyectos'])=={a,b}
    assert set(resultado['comparaciones'])=={cap.id}
    assert set(resultado['escenarios'])=={x.id for x in originales}
    mapa=resultado['proyectos']
    nueva=C.recuperar_comparacion_archivada(resultado['comparaciones'][cap.id],v)
    assert nueva.proyecto_base_id==mapa[a]
    assert nueva.ofertas[0].proyecto_id==mapa[b]
    assert nueva.ofertas[0].comparacion==cap.ofertas[0].comparacion
    for original in originales:
        copia=F.recuperar_escenario(resultado['escenarios'][original.id],v)
        assert copia.proyecto_id==mapa[a]
        assert copia.version==original.version
        if original.clase=='ofertas':
            assert copia.resultado==tuple(replace(x,oferta_id=mapa[b]) for x in original.resultado)
        else:
            assert copia.resultado==original.resultado
    conn=db.get_db()
    try:
        assert not conn.execute('PRAGMA foreign_key_check').fetchall()
        assert {r[0] for r in conn.execute("SELECT usuario_id FROM proyectos WHERE id IN (?,?)",tuple(mapa.values()))}=={v.id}
        registros=conn.execute('SELECT * FROM procedencia_intercambio_historico').fetchall()
        assert len(registros)==5
        esperados={('comparacion',fila['id']):fila,**{('escenario',f['id']):f for f in escenarios}}
        for r in registros:
            original=json.loads(r['documento_original'])
            assert original==esperados[(r['clase'],r['id_origen'])]
            assert r['huella_archivo']==sha
            assert hashlib.sha256(original['contenido'].encode()).hexdigest()==r['huella_original']
            tabla='comparaciones_archivadas' if r['clase']=='comparacion' else 'escenarios_financieros'
            assert conn.execute(f'SELECT huella FROM {tabla} WHERE id=?',(r['id_destino'],)).fetchone()[0]==r['huella_adaptada']
    finally:
        conn.close()
    assert hashlib.sha256(origen.read_bytes()).hexdigest()==sha


def test_receptor_no_autorizado(datos,tmp_path):
    import sqlite3
    from core.intercambio_grupo_db import importar_grupo_db
    a,b,_,_,u,v,*_=datos
    origen=tmp_path/'origen.db'
    conn=db.get_db()
    try:
        copia=sqlite3.connect(origen)
        try:
            conn.backup(copia)
        finally:
            copia.close()
    finally:
        conn.close()
    with pytest.raises(C.ComparacionInvalida,match='receptor'):
        importar_grupo_db(origen,[a,b],u.id,v)
    with pytest.raises(C.ComparacionInvalida):
        importar_grupo_db(origen,[a,b],u.id,SimpleNamespace(id=1,es_invitado=True,es_admin=False))


def test_attach_solo_lectura_uri(datos,tmp_path):
    import sqlite3
    # Espacios, caracteres no ASCII y delimitadores URI deben escaparse
    # correctamente en Windows y Linux.
    origen=tmp_path/'origen con medición #1%.db'
    conn=db.get_db()
    try:
        copia=sqlite3.connect(origen)
        try:
            conn.backup(copia)
        finally:
            copia.close()
    finally:
        conn.close()
    sha=hashlib.sha256(origen.read_bytes()).hexdigest()
    conn=db.get_db(uri=True)
    try:
        conn.execute("ATTACH DATABASE ? AS src",(origen.resolve().as_uri()+'?mode=ro',))
        assert conn.execute("SELECT COUNT(*) FROM src.proyectos").fetchone()[0]==4
        with pytest.raises(sqlite3.OperationalError,match='readonly'):
            conn.execute("UPDATE src.proyectos SET nombre='No permitido'")
        conn.rollback()
        conn.execute("DETACH DATABASE src")
    finally:
        conn.close()
    assert hashlib.sha256(origen.read_bytes()).hexdigest()==sha


def test_exportacion_grupal_y_reimportacion(datos,tmp_path):
    import sqlite3
    from core.intercambio_grupo_db import exportar_grupo_db, importar_grupo_db
    from core.exporter import exportar_proyecto_db
    a,b,c,d,u,v,cap,originales,fila,escenarios=datos
    conn=db.get_db()
    try:
        for ident,rol in ((u.id,'admin'),(v.id,'usuario')):
            conn.execute("INSERT INTO usuarios (id,nombre,email,password_hash,rol,activo) VALUES (?,?,?,?,?,1)",
                         (ident,f'Cuenta {ident}',f'{ident}@example.invalid','NO EXPORTAR',rol))
        conn.execute("UPDATE proyectos SET usuario_id=? WHERE id=?",(v.id,c))
        conn.commit()
    finally:
        conn.close()
    # Histórico privado de otro usuario, referido a proyectos compartidos.
    otra=C.guardar_comparacion_archivada(a,[b],v,'Privado',(C.comparar_proyectos(a,b,v),))
    salida=tmp_path/'grupo.db'
    assert exportar_grupo_db([a,b],str(salida),u)==str(salida)
    sha=hashlib.sha256(salida.read_bytes()).hexdigest()
    conn=sqlite3.connect(salida)
    conn.row_factory=sqlite3.Row
    try:
        assert {r[0] for r in conn.execute('SELECT id FROM proyectos')}=={a,b}
        assert not conn.execute('SELECT 1 FROM usuarios').fetchone()
        assert {r[0] for r in conn.execute('SELECT usuario_id FROM proyectos')}=={None}
        assert [dict(r) for r in conn.execute('SELECT * FROM comparaciones_archivadas')]==[fila]
        assert [dict(r) for r in conn.execute('SELECT * FROM escenarios_financieros ORDER BY id')]==escenarios
        assert tuple(conn.execute('SELECT * FROM intercambio_grupo').fetchone())==(1,u.id)
        assert not conn.execute('PRAGMA foreign_key_check').fetchall()
        assert conn.execute('PRAGMA integrity_check').fetchone()[0]=='ok'
    finally:
        conn.close()
    with pytest.raises(C.ComparacionInvalida,match='Falta'):
        exportar_grupo_db([a],str(salida),u)
    assert hashlib.sha256(salida.read_bytes()).hexdigest()==sha
    # Una sesión sin privilegios no puede exportar un proyecto ajeno.
    with pytest.raises(C.ComparacionInvalida):
        exportar_grupo_db([c],str(salida),SimpleNamespace(id=u.id,es_admin=False,es_invitado=False))
    assert hashlib.sha256(salida.read_bytes()).hexdigest()==sha
    resultado=importar_grupo_db(salida,[a,b],u.id,v)
    mapa=resultado['proyectos']
    assert set(resultado['comparaciones'])=={cap.id}
    assert set(resultado['escenarios'])=={x.id for x in originales}
    for original in originales:
        copia=F.recuperar_escenario(resultado['escenarios'][original.id],v)
        assert copia.proyecto_id==mapa[a]
        assert copia.resultado==(tuple(replace(x,oferta_id=mapa[b]) for x in original.resultado)
                                 if original.clase=='ofertas' else original.resultado)
    assert hashlib.sha256(salida.read_bytes()).hexdigest()==sha
    individual=tmp_path/'individual.db'
    exportar_proyecto_db(a,str(individual))
    conn=sqlite3.connect(individual)
    try:
        assert not conn.execute('SELECT 1 FROM comparaciones_archivadas').fetchone()
        assert not conn.execute('SELECT 1 FROM escenarios_financieros').fetchone()
        assert not conn.execute('SELECT 1 FROM usuarios').fetchone()
    finally:
        conn.close()


def test_reexportaciones_y_cadena_de_procedencia(datos,tmp_path):
    import sqlite3
    from core.intercambio_grupo_db import exportar_grupo_db, importar_grupo_db
    a,b,_,_,u,v,cap,originales,fila,escenarios=datos
    w=SimpleNamespace(id=100,es_admin=False,es_invitado=False)
    conn=db.get_db()
    try:
        for ident,rol in ((u.id,'admin'),(v.id,'usuario'),(w.id,'usuario')):
            conn.execute("INSERT INTO usuarios (id,nombre,email,password_hash,rol,activo) VALUES (?,?,?,?,?,1)",
                         (ident,f'Cuenta {ident}',f'{ident}@example.invalid','NO EXPORTAR',rol))
        conn.commit()
    finally:
        conn.close()
    # Tres propietarios y nuevas identidades locales en cada salto.
    primero=tmp_path/'primero.db'
    segundo=tmp_path/'segundo.db'
    tercero=tmp_path/'tercero.db'
    exportar_grupo_db([a,b],primero,u)
    sha1=hashlib.sha256(primero.read_bytes()).hexdigest()
    r1=importar_grupo_db(primero,[a,b],u.id,v)
    ids1=list(r1['proyectos'].values())
    exportar_grupo_db(ids1,segundo,v)
    sha2=hashlib.sha256(segundo.read_bytes()).hexdigest()
    r2=importar_grupo_db(segundo,ids1,v.id,w)
    ids2=list(r2['proyectos'].values())
    exportar_grupo_db(ids2,tercero,w)
    esperados={('comparacion',fila['id']):fila,
               **{('escenario',f['id']):f for f in escenarios}}
    conn=sqlite3.connect(tercero)
    conn.row_factory=sqlite3.Row
    try:
        assert not conn.execute('SELECT 1 FROM usuarios').fetchone()
        anteriores=conn.execute('SELECT * FROM procedencia_intercambio_antecedentes').fetchall()
        recientes=conn.execute('SELECT * FROM procedencia_intercambio_historico').fetchall()
        assert len(anteriores)==len(recientes)==5
        for salto in anteriores:
            reciente=next(r for r in recientes if r['clase']==salto['clase'] and r['id_destino']==salto['id_destino'])
            assert salto['orden']==1
            assert salto['huella_archivo']==sha1 and reciente['huella_archivo']==sha2
            assert json.loads(salto['documento_original'])==esperados[(salto['clase'],salto['id_origen'])]
            assert salto['huella_adaptada']==reciente['huella_original']
            tabla='comparaciones_archivadas' if salto['clase']=='comparacion' else 'escenarios_financieros'
            assert conn.execute(f'SELECT huella FROM {tabla} WHERE id=?',(salto['id_destino'],)).fetchone()[0]==reciente['huella_adaptada']
        # Manipulación de una huella anterior, sin tocar el histórico vigente.
        conn.execute("UPDATE procedencia_intercambio_antecedentes SET huella_adaptada=? WHERE clase='comparacion'",('0'*64,))
        conn.commit()
    finally:
        conn.close()
    for original in originales:
        x=F.recuperar_escenario(r2['escenarios'][r1['escenarios'][original.id]],w)
        oferta=r2['proyectos'][r1['proyectos'][b]]
        assert x.resultado==(tuple(replace(y,oferta_id=oferta) for y in original.resultado)
                              if original.clase=='ofertas' else original.resultado)
    conn=db.get_db()
    try:
        tablas=('proyectos','comparaciones_archivadas','escenarios_financieros',
                'procedencia_intercambio_historico','procedencia_intercambio_antecedentes')
        antes={t:conn.execute(f'SELECT COUNT(*) FROM {t}').fetchone()[0] for t in tablas}
    finally:
        conn.close()
    with pytest.raises(C.ComparacionInvalida,match='procedencia dañada'):
        importar_grupo_db(tercero,ids2,w.id,u)
    conn=db.get_db()
    try:
        assert antes=={t:conn.execute(f'SELECT COUNT(*) FROM {t}').fetchone()[0] for t in tablas}
    finally:
        conn.close()
    assert hashlib.sha256(primero.read_bytes()).hexdigest()==sha1
    assert hashlib.sha256(segundo.read_bytes()).hexdigest()==sha2


def test_interfaz_exportar_e_importar_grupo(datos,tmp_path,monkeypatch):
    from PySide6.QtWidgets import QApplication,QDialog,QFileDialog,QMessageBox
    from views.exportar_view import ExportarView,_ExportWorker
    from views.importar_view import ImportarView,_ImportWorker,_SelectPptoDialog
    from core.intercambio_grupo_db import leer_grupo_db,importar_grupo_db
    from core.exporter import exportar_proyecto_db
    from models.usuario import Usuario

    app=QApplication.instance() or QApplication([])
    a,b,c,d,u,v,cap,originales,fila,escenarios=datos
    origen=Usuario(id=u.id,nombre='Origen',rol='admin')
    receptor=Usuario(id=v.id,nombre='Receptor',rol='usuario')
    conn=db.get_db()
    try:
        for cuenta in (origen,receptor):
            conn.execute("INSERT INTO usuarios (id,nombre,email,password_hash,rol,activo) VALUES (?,?,?,?,?,1)",
                         (cuenta.id,cuenta.nombre,f'{cuenta.id}@example.invalid','NO EXPORTAR',cuenta.rol))
        conn.execute("UPDATE proyectos SET usuario_id=? WHERE id=?",(origen.id,c))
        conn.commit()
    finally:
        conn.close()
    archivo=tmp_path/'intercambio interfaz.db'
    # Respuestas a diálogos controladas; los workers ejecutan su código real.
    def seleccionar(dlg):
        dlg.ids_seleccionados=[a,b]
        return QDialog.Accepted
    monkeypatch.setattr(_SelectPptoDialog,'exec',seleccionar)
    monkeypatch.setattr(QFileDialog,'getSaveFileName',lambda *args,**kwargs:(str(archivo),'SQLite (*.db)'))
    monkeypatch.setattr(_ExportWorker,'start',lambda self:self.run())
    monkeypatch.setattr(_ImportWorker,'start',lambda self:self.run())
    monkeypatch.setattr(QMessageBox,'information',lambda *args,**kwargs:None)
    resultados=[]
    errores=[]
    monkeypatch.setattr(ImportarView,'_on_ok_multi',lambda self,pids,resumen:resultados.append((pids,resumen)))
    monkeypatch.setattr(ImportarView,'_on_fail',lambda self,msg:errores.append(msg))
    exportacion=ExportarView(usuario=origen)
    try:
        assert exportacion.btn_grupo.isEnabled()
        exportacion.btn_grupo.click()
        assert archivo.is_file()
        paquete=leer_grupo_db(archivo)
        assert paquete['propietario_origen']==origen.id
        assert {p[0] for p in paquete['proyectos']}=={a,b}
        assert paquete['comparaciones']==1 and paquete['escenarios']==4
    finally:
        exportacion.close()
    # La vista con cuenta normal excluye los proyectos ajenos.
    vista=ExportarView(usuario=receptor)
    try:
        assert c not in {vista.cmb_proy.itemData(n) for n in range(vista.cmb_proy.count())}
    finally:
        vista.close()
    individual=tmp_path/'individual.db'
    exportar_proyecto_db(a,str(individual))
    assert leer_grupo_db(individual) is None
    with pytest.raises(C.ComparacionInvalida,match='todos los proyectos'):
        importar_grupo_db(archivo,[a],origen.id,receptor)
    with pytest.raises(C.ComparacionInvalida,match='Propietario'):
        importar_grupo_db(archivo,[a,b],receptor.id,receptor)
    importacion=ImportarView(usuario=receptor)
    try:
        importacion._aplicar_formato('ingepresupuestos_db')
        importacion._archivos={'db':str(archivo)}
        monkeypatch.setattr(QMessageBox,'exec',lambda self:QMessageBox.Cancel)
        importacion._iniciar_importacion()
        assert not resultados and importacion._worker is None
        monkeypatch.setattr(QMessageBox,'exec',lambda self:QMessageBox.Ok)
        importacion._iniciar_importacion()
        assert not errores
        assert len(resultados)==1 and len(resultados[0][0])==2
        assert '1 comparaciones' in resultados[0][1] and '4 escenarios' in resultados[0][1]
        conn=db.get_db()
        try:
            assert {r[0] for r in conn.execute('SELECT usuario_id FROM proyectos WHERE id IN (?,?)',tuple(resultados[0][0]))}=={receptor.id}
        finally:
            conn.close()
    finally:
        importacion.close()
