from decimal import Decimal as D

import pytest

from core.bc3_exporter import (
    Concepto, Componente, Medicion, ErrorExportacionBC3,
    generar_bc3, guardar_bc3,
)
from core.bc3_importer import leer_bc3, detectar_bc3


def modelo():
    conceptos = [
        Concepto('OBRA##','','Obra de prueba',D('35.00')),
        Concepto('CAP#','','Capítulo de albañilería',D('35.00')),
        Concepto('P1','m²','Tabique',D('17.50'),texto='Descripción técnica\nSegunda línea'),
        Concepto('MO1','h','Oficial',D('20'),1),
        Concepto('MAT1','ud','Material',D('7.50'),3),
    ]
    descomp = {
        'OBRA':[Componente('CAP')],
        'CAP':[Componente('P1',cantidad=D('2'))],
        'P1':[Componente('MO1',cantidad=D('.5')),Componente('MAT1')],
    }
    mediciones = [Medicion('CAP','P1',(1,1),D('2'))]
    return conceptos,descomp,mediciones


def test_relectura_presupuesto(tmp_path):
    ruta=tmp_path/'prueba.bc3'
    guardar_bc3(ruta,*modelo())
    raw=ruta.read_bytes()
    assert raw.startswith(b'~V|') and raw.endswith(b'\r\n\x1a')
    assert b'\xb2' in raw
    bc3=leer_bc3(str(ruta))
    assert bc3['version']=='FIEBDC-3/2024'
    assert bc3['divisa']=='EUR'
    assert bc3['raiz']=='OBRA' and 'CAP' in bc3['capitulos']
    assert set(bc3['conceptos'])=={'OBRA','CAP','P1','MO1','MAT1'}
    assert bc3['textos']['P1']=='Descripción técnica\nSegunda línea'
    assert len(bc3['mediciones'])==1
    assert bc3['descomp']['P1'][0][:3]==('MO1',1.0,0.5)
    assert bc3['descomp']['CAP'][0][:3]==('P1',1.0,2.0)


def test_base_sin_mediciones(tmp_path):
    cs=[Concepto('BASE##','','Base de precios',D('5')),
        Concepto('R1','ud','Recurso',D('5'),3)]
    p=tmp_path/'base.bc3'
    guardar_bc3(p,cs,{'BASE':[Componente('R1')]},presupuesto=False)
    m=leer_bc3(str(p))
    assert m['tipo_info']=='1' and not m['mediciones']


@pytest.mark.parametrize('defecto',[
    'precio','referencia','ciclo','duplicado','precision','texto',
    'codificacion','medicion','sin_medicion','posicion',
])
def test_rechaza_perdida_y_conserva_archivo(tmp_path,defecto):
    from dataclasses import replace
    cs,ds,ms=modelo()
    if defecto=='precio':
        cs[2]=replace(cs[2],precio=D('18'))
    elif defecto=='referencia':
        ds['P1']=[Componente('NO_EXISTE')]
    elif defecto=='ciclo':
        ds['MAT1']=[Componente('P1')]
    elif defecto=='duplicado':
        cs.append(cs[-1])
    elif defecto=='precision':
        cs[-1]=replace(cs[-1],precio=D('7.501'))
    elif defecto=='texto':
        cs[-1]=replace(cs[-1],resumen='Material|inválido')
    elif defecto=='codificacion':
        cs[-1]=replace(cs[-1],resumen='Material 漢')
    elif defecto=='medicion':
        ms=[replace(ms[0],total=D('3'))]
    elif defecto=='sin_medicion':
        ms=[]
    elif defecto=='posicion':
        ms=[replace(ms[0],posicion=(2,1))]
    p=tmp_path/'existente.bc3'
    p.write_bytes(b'original')
    with pytest.raises(ErrorExportacionBC3):
        guardar_bc3(p,cs,ds,ms)
    assert p.read_bytes()==b'original'
    assert list(tmp_path.iterdir())==[p]


@pytest.mark.parametrize('porcentajes',[False,True])
@pytest.mark.parametrize('especial',['ordinaria','factores','acero'])
def test_presupuesto_sqlite_exporta_y_reimporta(tmp_path,monkeypatch,porcentajes,especial):
    from pathlib import Path
    import shutil
    from core import database as db
    from core import config
    from core.bc3_presupuesto import exportar_presupuesto_bc3
    from core.bc3_importer import guardar_presupuesto_bc3

    bd=tmp_path/'prueba.db'
    shutil.copyfile(Path(__file__).resolve().parents[1]/'presupuestos_seed.db',bd)
    monkeypatch.setattr(db,'DB_PATH',bd)
    monkeypatch.setattr(config,'DB_PATH',bd)
    db.init_db()
    dp,dm=db.get_decimales_ppto(),db.get_decimales_metrado()
    dc={t:db.get_decimales_cant_acu(t) for t in ('MO','MAT','EQ','SC')}
    db.set_decimales_ppto(2)
    db.set_decimales_metrado(2)
    db.set_decimales_cant_acu(4)
    try:
        conn=db.get_db()
        try:
            pid=conn.execute("INSERT INTO proyectos(nombre,moneda,gf_pct,utilidad_pct,igv_pct) VALUES ('Obra de prueba','Euros',13,6,21)").lastrowid
            conn.execute("INSERT INTO partidas(proyecto_id,item,descripcion,es_titulo,nivel,especificaciones) VALUES (?,'01','Capítulo',1,1,?)",(pid,'Código BC3: CAP-ALB'))
            p=conn.execute("INSERT INTO partidas(proyecto_id,item,descripcion,unidad,metrado,precio_unitario,nivel,especificaciones) VALUES (?,'01.01','Fábrica de ladrillo','m2',2,17.50,2,?)",(pid,'Código BC3: E07LAD001\n\nDescripción técnica')).lastrowid
            for nombre,tipo,unidad,precio,cantidad in [('Oficial','MO','h',20,.5),('Ladrillo','MAT','ud',7.5,1)]:
                rid=conn.execute("INSERT INTO recursos(descripcion,tipo,unidad,precio) VALUES (?,?,?,?)",(nombre,tipo,unidad,precio)).lastrowid
                conn.execute("INSERT INTO acu_items(partida_id,recurso_id,cantidad,precio,codigo_bc3_origen) VALUES (?,?,?,?,?)",(p,rid,cantidad,precio,{'Oficial':'MO-ORIG','Ladrillo':'MAT-ORIG'}[nombre]))
            if porcentajes:
                for nombre,tipo,unidad,tasa in [('Costes indirectos','SC','%ci',2),('Herramientas','EQ','%mo',10)]:
                    rid=conn.execute('INSERT INTO recursos(descripcion,tipo,unidad,precio) VALUES (?,?,?,0)',(nombre,tipo,unidad)).lastrowid
                    conn.execute('INSERT INTO acu_items(partida_id,recurso_id,cantidad,precio) VALUES (?,?,?,0)',(p,rid,tasa))
                db._recalcular_pu(conn,p)
            if especial=='acero':
                conn.execute("INSERT INTO acero_detalle(partida_id,orden,descripcion,diametro,n_estructuras,n_elementos,n_veces,longitud,kg_ml,parcial) VALUES (?,1,'Barra','12',2,5,2,5.8,.994,115.304)",(p,))
                conn.execute("UPDATE partidas SET metrado=115.30 WHERE id=?",(p,))
            elif especial=='factores':
                conn.execute("INSERT INTO metrados_detalle(partida_id,orden,descripcion,n_estructuras,n_elementos,area,largo,parcial) VALUES (?,1,'Muro norte',2,3,.5,2,6)",(p,))
                conn.execute("UPDATE partidas SET metrado=6 WHERE id=?",(p,))
            else:
                conn.execute("INSERT INTO metrados_detalle(partida_id,orden,descripcion,n_elementos,largo,parcial) VALUES (?,1,'Muro norte',1,2,2)",(p,))
            conn.commit()
        finally:
            conn.close()
        ruta=tmp_path/'obra.bc3'
        if especial!='ordinaria':
            with pytest.raises(ErrorExportacionBC3,match='autorización'):
                exportar_presupuesto_bc3(pid,ruta)
            assert not ruta.exists()
        exportar_presupuesto_bc3(pid,ruta,permitir_mediciones_equivalentes=especial!='ordinaria')
        bc3=leer_bc3(str(ruta))
        esperado=18.85 if porcentajes else 17.50
        metrado={'ordinaria':2,'factores':6,'acero':115.30}[especial]
        total=db.parcial_wysiwyg(metrado,esperado)
        assert bc3['conceptos']['OBRA']['precio']==total
        assert bc3['descomp']['OBRA'][0][0]=='CAP-ALB'
        assert bc3['descomp']['CAP-ALB'][0][0]=='E07LAD001'
        assert bc3['textos']['E07LAD001']=='Código BC3: E07LAD001\n\nDescripción técnica'
        assert {'MO-ORIG','MAT-ORIG'}<=set(bc3['conceptos'])
        assert bc3['k']['gg']==13 and bc3['k']['bi']==6 and bc3['k']['iva']==21
        linea=bc3['mediciones'][0]['lineas'][0]
        if especial=='ordinaria':
            assert linea==['','Muro norte','1.00','2.00','','']
        elif especial=='factores':
            assert 'N. estr.=2' in linea[1] and 'Área=0.5' in linea[1]
            assert linea[2:]==['3.00','2.00','','']
        else:
            assert bc3['decimales_medicion']==2 and bc3['decimales_linea_medicion']==4
            assert 'Diámetro 12' in linea[1] and 'Veces=2' in linea[1]
            assert linea[2:]==['20.0000','5.8000','0.9940','']
        nuevo,_,_=guardar_presupuesto_bc3(str(ruta))
        items,totales=db.calcular_totales(nuevo)
        partidas=[x for x in items if not x['partida']['es_titulo']]
        assert len(partidas)==1 and partidas[0]['partida']['precio_unitario']==esperado
        assert db._rn(partidas[0]['partida']['metrado'],2)==metrado and db._rn(totales['cd'],2)==total
        assert partidas[0]['partida']['especificaciones']=='Código BC3: E07LAD001\n\nDescripción técnica'
        conn=db.get_db()
        try:
            filas,_=db.get_acu_items(conn,partidas[0]['partida']['id'])
            assert {x['codigo_bc3_origen'] for x in filas if not x['unidad'].startswith('%')}=={'MO-ORIG','MAT-ORIG'}
            assert sorted((x['descripcion'],x['tipo'],x['cantidad'],x['precio']) for x in filas if not x['unidad'].startswith('%'))==[
                ('Ladrillo','MAT',1,7.5),('Oficial','MO',.5,20)]
            if porcentajes:
                assert {x['unidad']:x['cantidad'] for x in filas if x['unidad'].startswith('%')}=={'%ci':2,'%mo':10}
                assert {x['unidad']:x['parcial'] for x in filas if x['unidad'].startswith('%')}=={'%ci':.35,'%mo':1.0}
                for x in filas:
                    if x['tipo']=='MO':
                        conn.execute('UPDATE acu_items SET precio=40 WHERE id=?',(x['id'],))
                assert db._recalcular_pu(conn,partidas[0]['partida']['id'])==30.05
                conn.rollback()
            f=conn.execute("SELECT descripcion,n_elementos,largo,parcial FROM metrados_detalle WHERE partida_id=?",(partidas[0]['partida']['id'],)).fetchone()
            if especial=='ordinaria':
                assert tuple(f)==('Muro norte',1,2,2)
            elif especial=='factores':
                assert tuple(f)[1:]==(3,2,6)
            else:
                assert 'Diámetro 12' in f['descripcion']
                assert tuple(f)[1:]==(20,5.8,115.304)
            assert conn.execute("SELECT moneda FROM proyectos WHERE id=?",(nuevo,)).fetchone()[0]=='Euros'
        finally:
            conn.close()
        if especial=='ordinaria' and not porcentajes:
            from PySide6.QtWidgets import QApplication,QFileDialog,QMessageBox
            from views.exportar_view import ExportarView,_ExportWorker
            from models.usuario import Usuario
            app=QApplication.instance() or QApplication([])
            destino=tmp_path/'interfaz.bc3'
            errores=[]
            monkeypatch.setattr('views.aviso_partidas_dialog.confirmar_salida',lambda *a:True)
            monkeypatch.setattr(QMessageBox,'question',lambda *a,**k:QMessageBox.No)
            monkeypatch.setattr(QMessageBox,'information',lambda *a,**k:None)
            monkeypatch.setattr(QMessageBox,'critical',lambda *a,**k:errores.append(a[-1]))
            monkeypatch.setattr(QFileDialog,'getSaveFileName',lambda *a,**k:(str(destino),''))
            monkeypatch.setattr(_ExportWorker,'start',lambda self:self.run())
            vista=ExportarView(usuario=Usuario(id=1,nombre='Prueba',rol='admin'))
            try:
                vista.cmb_proy.setCurrentIndex(vista.cmb_proy.findData(pid))
                assert vista._cards['bc3'].isEnabled()
                vista._cards['bc3'].click()
                assert not destino.exists()
                respuestas=iter([QMessageBox.Yes,QMessageBox.No])
                monkeypatch.setattr(QMessageBox,'question',lambda *a,**k:next(respuestas))
                vista._cards['bc3'].click()
                assert not errores
                assert destino.read_bytes()==ruta.read_bytes()
            finally:
                vista.close()
        original=ruta.read_bytes()
        with pytest.raises(ErrorExportacionBC3,match='base activa'):
            exportar_presupuesto_bc3(pid,bd)
        assert ruta.read_bytes()==original
    finally:
        db.set_decimales_ppto(dp)
        db.set_decimales_metrado(dm)
        for t,n in dc.items():
            db.set_decimales_cant_acu(n,t)


def test_porcentajes_relectura_dinamica(tmp_path):
    from dataclasses import replace
    from core.bc3_importer import _Calculo
    cs,ds,ms=modelo()
    cs[0]=replace(cs[0],precio=D('37.70'))
    cs[1]=replace(cs[1],precio=D('37.70'))
    cs[2]=replace(cs[2],precio=D('18.85'))
    cs.extend([Concepto('%CI_1','%','Costes indirectos',D('2')),
               Concepto('%P_2','%','Herramientas',D('10'))])
    ds['P1']=[Componente('MO1',cantidad=D('.5'),porcentajes=('%CI_1','%P_2')),
              Componente('MAT1',porcentajes=('%CI_1',)),
              Componente('%CI_1',cantidad=D('.02')),
              Componente('%P_2',cantidad=D('.1'))]
    p=tmp_path/'porcentajes.bc3'
    guardar_bc3(p,cs,ds,ms)
    calc=_Calculo(leer_bc3(str(p)))
    assert calc.precio_calculado('P1')==18.85
    items=calc.items_acu('P1')
    assert [it['unidad'] for it in items[-2:]]==['%ci','%mo']
    assert [it['cantidad'] for it in items[-2:]]==[2,10]
    # Al cambiar un precio se recalculan ambos porcentajes.
    calc.bc3['conceptos']['MO1']['precio']=40
    nuevo=_Calculo(calc.bc3)
    assert nuevo.precio_calculado('P1')==30.05


def test_biblioteca_seleccion_precio_de_uso_y_reimportacion(tmp_path,monkeypatch):
    from pathlib import Path
    import shutil
    from core import database as db
    from core import config
    from core.bc3_biblioteca import exportar_biblioteca_bc3
    from core.bc3_importer import import_biblioteca_bc3,detectar_bc3
    bd=tmp_path/'biblioteca.db'
    shutil.copyfile(Path(__file__).resolve().parents[1]/'presupuestos_seed.db',bd)
    monkeypatch.setattr(db,'DB_PATH',bd)
    monkeypatch.setattr(config,'DB_PATH',bd)
    db.init_db()
    dp=db.get_decimales_ppto()
    dc={t:db.get_decimales_cant_acu(t) for t in ('MO','MAT','EQ','SC')}
    db.set_decimales_ppto(2)
    db.set_decimales_cant_acu(4)
    try:
        conn=db.get_db()
        try:
            # Un recurso compartido con precios particulares diferentes.
            rid=conn.execute("INSERT INTO recursos(descripcion,tipo,unidad,precio) VALUES ('Material prueba exportacion','MAT','ud',99)").lastrowid
            pct=conn.execute("INSERT INTO recursos(descripcion,tipo,unidad,precio) VALUES ('Varios prueba exportacion','EQ','%mt',0)").lastrowid
            for nombre,grupo,precio,cu in [('Unidad A','Grupo prueba A',10,10.5),('Unidad B','Grupo prueba B',20,21),('No seleccionado','Grupo fuera',30,30)]:
                cid=conn.execute('INSERT INTO biblioteca_cu(descripcion,unidad,grupo,costo_unitario,especificaciones) VALUES (?,?,?,?,?)',(nombre,'' if nombre=='Unidad A' else 'ud',grupo,cu,'Texto de prueba')).lastrowid
                conn.execute('INSERT INTO biblioteca_acu_items(cu_id,recurso_id,cantidad,precio,codigo_bc3_origen) VALUES (?,?,1,?,?)',(cid,rid,precio,'MAT-COMUN'))
                if nombre!='No seleccionado':
                    conn.execute('INSERT INTO biblioteca_acu_items(cu_id,recurso_id,cantidad,precio) VALUES (?,?,5,0)',(cid,pct))
            conn.commit()
        finally:
            conn.close()
        ruta=tmp_path/'biblioteca.bc3'
        exportar_biblioteca_bc3(ruta,divisa='EUR',grupos=['Grupo prueba A','Grupo prueba B'])
        assert detectar_bc3(str(ruta))['tipo']=='base'
        b=leer_bc3(str(ruta))
        assert not b['mediciones']
        assert b['divisa']=='EUR'
        assert {c['precio'] for c in b['conceptos'].values() if c['resumen']=='Material prueba exportacion'}=={10,20}
        assert 'MAT-COMUN' in b['conceptos']
        from core.bc3_codigos import origen_recurso
        assert {origen_recurso(b,k) for k,c in b['conceptos'].items() if c['resumen']=='Material prueba exportacion'}=={'MAT-COMUN'}
        assert not any(c['resumen']=='No seleccionado' for c in b['conceptos'].values())
        assert next(c for c in b['conceptos'].values() if c['resumen']=='Unidad A')['unidad']==''
        r=import_biblioteca_bc3(str(ruta),modo='duplicar',nombre_base='REIMPORTADA')
        assert r['n_creados']==2 and r['n_cuadran']==2 and not r['descuadres']
        conn=db.get_db()
        try:
            filas=conn.execute("SELECT id,descripcion,unidad,costo_unitario,grupo FROM biblioteca_cu WHERE grupo LIKE 'REIMPORTADA%' ORDER BY descripcion").fetchall()
            assert [(f['descripcion'],f['unidad'],f['costo_unitario'],f['grupo']) for f in filas]==[
                ('Unidad A','',10.5,'REIMPORTADA · Grupo prueba A'),
                ('Unidad B','ud',21,'REIMPORTADA · Grupo prueba B')]
            for f,precio in zip(filas,(10,20)):
                ins=conn.execute("SELECT r.unidad,i.precio,i.cantidad FROM biblioteca_acu_items i JOIN recursos r ON r.id=i.recurso_id WHERE i.cu_id=? ORDER BY r.unidad",(f['id'],)).fetchall()
                assert [tuple(x) for x in ins]==[('%mt',0,5),('ud',precio,1)]
                assert conn.execute("SELECT i.codigo_bc3_origen FROM biblioteca_acu_items i JOIN recursos r ON r.id=i.recurso_id WHERE i.cu_id=? AND r.unidad='ud'",(f['id'],)).fetchone()[0]=='MAT-COMUN'
        finally:
            conn.close()
        from PySide6.QtWidgets import QApplication,QFileDialog,QMessageBox,QInputDialog
        from views.biblioteca_view import BibliotecaView
        from views.exportar_view import _ExportWorker
        app=QApplication.instance() or QApplication([])
        destino=tmp_path/'interfaz biblioteca.bc3'
        errores=[]
        monkeypatch.setattr(QInputDialog,'getItem',lambda *a,**k:('EUR',True))
        monkeypatch.setattr(QMessageBox,'question',lambda *a,**k:QMessageBox.No)
        monkeypatch.setattr(QMessageBox,'information',lambda *a,**k:None)
        monkeypatch.setattr(QMessageBox,'critical',lambda *a,**k:errores.append(a[-1]))
        monkeypatch.setattr(QFileDialog,'getSaveFileName',lambda *a,**k:(str(destino),''))
        def ejecutar(worker):
            worker.run()
            worker.finished.emit()
        monkeypatch.setattr(_ExportWorker,'start',ejecutar)
        vista=BibliotecaView()
        try:
            vista.cmb_grupo.setCurrentIndex(vista.cmb_grupo.findData('Grupo prueba A'))
            vista.btn_export_bc3.click()
            assert not destino.exists()
            monkeypatch.setattr(QMessageBox,'question',lambda *a,**k:QMessageBox.Yes)
            vista.btn_export_bc3.click()
            assert not errores and vista.btn_export_bc3.isEnabled()
            b=leer_bc3(str(destino))
            assert b['divisa']=='EUR'
            assert {c['resumen'] for c in b['conceptos'].values() if c['resumen'].startswith('Unidad ')}=={'Unidad A'}
        finally:
            vista.close()
        original=ruta.read_bytes()
        with pytest.raises(ErrorExportacionBC3,match='Grupo'):
            exportar_biblioteca_bc3(ruta,divisa='EUR',grupos=['Grupo prueba A','INEXISTENTE'])
        assert ruta.read_bytes()==original
    finally:
        db.set_decimales_ppto(dp)
        for t,n in dc.items():
            db.set_decimales_cant_acu(n,t)


def test_naturalezas_subcontrata_y_auxiliar(tmp_path):
    from core.bc3_importer import _Calculo
    cs=[Concepto('OBRA##','','Obra',D('25')),
        Concepto('P1','ud','Partida',D('25')),
        Concepto('SC_1','ud','Servicio externo',D('10'),0),
        Concepto('A3_1','m3','Auxiliar de materiales',D('15'),3),
        Concepto('R1','kg','Material',D('5'),3)]
    ds={'OBRA':[Componente('P1')],
        'P1':[Componente('SC_1'),Componente('A3_1')],
        'A3_1':[Componente('R1',cantidad=D('3'))]}
    ruta=tmp_path/'naturalezas.bc3'
    guardar_bc3(ruta,cs,ds,[Medicion('OBRA','P1',(1,),D('1'))])
    calc=_Calculo(leer_bc3(str(ruta)))
    assert calc.precio_calculado('P1')==25
    assert [(i['tipo'],i['precio']) for i in calc.items_acu('P1')]==[('SC',10),('MAT',15)]
    # La convención de códigos propia no modifica importaciones de terceros.
    calc.bc3['programa']='Otro productor'
    assert calc.tipo_de('SC_1')=='MAT'


def test_mediciones_redondeo_mixto_sin_alterar_dimensiones(tmp_path):
    from core.bc3_importer import _filas_medicion_propia, evaluar_expresion
    cs=[Concepto('OBRA##','','Obra',D('19.99')),
        Concepto('P1','m2','Partida',D('10'))]
    ds={'OBRA':[Componente('P1',cantidad=D('1.999'))]}
    ms=[Medicion('OBRA','P1',(1,),D('1.999'),(
        ('Primera zona',3,D('.333'),None,None,D('.999')),
        ('Segunda zona',3,D('.334'),None,None,D('1.00')),
    ))]
    ruta=tmp_path/'redondeos.bc3'
    guardar_bc3(ruta,cs,ds,ms,dm=3,dsp=3)
    b=leer_bc3(str(ruta))
    assert b['decimales_medicion']==3 and b['decimales_linea_medicion']==3
    ln=b['mediciones'][0]['lineas']
    assert [x[1] for x in ln if x[0]=='3']==['ROUND(a*b, 3)','ROUND(a*b, 2)']
    assert evaluar_expresion('ROUND(a*b, 2)',{'a':3,'b':.334})==1
    assert _filas_medicion_propia(ln,3)==[
        dict(descripcion='Primera zona',n_elementos=3,largo=.333,ancho=None,alto=None,parcial=.999),
        dict(descripcion='Segunda zona',n_elementos=3,largo=.334,ancho=None,alto=None,parcial=1),
    ]
    from dataclasses import replace
    ms=[replace(ms[0],lineas=(('No concilia',3,D('.333'),None,None,D('.998')),))]
    original=ruta.read_bytes()
    with pytest.raises(ErrorExportacionBC3,match='ningún redondeo'):
        guardar_bc3(ruta,cs,ds,ms,dm=3,dsp=3)
    assert ruta.read_bytes()==original


def test_precision_declarada_en_registro_k(tmp_path):
    """Verificar el archivo bruto, sin depender del lector BC3 propio.
    FIEBDC-3/2024, registro K y esquema de precisiones (págs. 5-7)."""
    cs=[Concepto('OBRA##','','Obra',D('10.13')),
        Concepto('P1','ud','Partida',D('10.13')),
        Concepto('MAT1','ud','Material',D('10'),3),
        Concepto('%P_1','%','Medios auxiliares',D('1.25'))]
    ds={'OBRA':[Componente('P1')],
        'P1':[Componente('MAT1',porcentajes=('%P_1',)),
              Componente('%P_1',cantidad=D('.0125'))]}
    ms=[Medicion('OBRA','P1',(1,),D('1'),(('Zona',1,None,None,None,1),))]
    for dr in (3,4,6):
        ruta=tmp_path/f'precision-{dr}.bc3'
        guardar_bc3(ruta,cs,ds,ms,dm=3,dr=dr)
        registros=[x.strip().split('|') for x in ruta.read_bytes().decode('cp1252').split('~') if x.strip()]
        k=next(x for x in registros if x[0]=='K')
        corto=k[1].split('\\')
        largo=k[3].split('\\')
        assert int(largo[4])==max(dr,4)
        assert int(corto[3])>=int(largo[4])
        assert int(largo[11])==3
        for reg in registros:
            if reg[0]=='D':
                es_acu=reg[1]=='P1'
                for campo,paso in [(reg[2],3)]+([(reg[3],4)] if len(reg)>4 and reg[3] else []):
                    valores=campo.rstrip('\\').split('\\')
                    for i in range(0,len(valores),paso):
                        assert len(valores[i+1].partition('.')[2])<=int(largo[3])
                        assert len(valores[i+2].partition('.')[2])<=int(largo[4] if es_acu else largo[11])
            if reg[0]=='M':
                assert len(reg[3].partition('.')[2])<=int(largo[11])
                valores=reg[4].rstrip('\\').split('\\')
                for i,v in enumerate(valores):
                    if v and i%6 in (2,3,4,5):
                        assert len(v.partition('.')[2])<=int(largo[9] if i%6==2 else largo[10])
        assert leer_bc3(str(ruta))['conceptos']['OBRA']['precio']==10.13


def test_asignador_codigos_no_fusiona_apariciones():
    from core.bc3_codigos import CodigosBC3, codigo_origen
    assert codigo_origen('Código BC3: E01#\n\nTexto')=='E01'
    c=CodigosBC3(['E01','E02','E02','E03','e03','R1','SC_1'],reservados=['OBRA'])
    assert c.asignar('E01','P1')=='E01'
    assert c.asignar('E02','P2')=='P2'
    assert c.asignar('E02','P3')=='P3'
    assert c.asignar('E03','P4')=='P4'
    assert c.asignar('e03','P5')=='P5'
    assert c.asignar(None,'R1')=='R1_1'
    assert c.asignar('R1','P6')=='R1'
    assert c.asignar('SC_1','P7')=='P7'
    assert c.asignar(None,'OBRA')=='OBRA_1'


def test_procedencia_bc3_en_copias_y_sqlite(tmp_path,monkeypatch):
    from pathlib import Path
    import shutil
    from core import database as db, config, subpartidas
    from core.partidas_ops import insertar_desde_biblioteca
    from core.catalogos_json import exportar_biblioteca_json, importar_biblioteca_json
    from core.exporter import exportar_proyecto_db
    from core.ingepresupuestos_db_importer import importar_proyecto_db_directo
    from PySide6.QtWidgets import QApplication
    from views.biblioteca_view import BibliotecaView
    bd=tmp_path/'copias.db'
    shutil.copyfile(Path(__file__).resolve().parents[1]/'presupuestos_seed.db',bd)
    monkeypatch.setattr(db,'DB_PATH',bd)
    monkeypatch.setattr(config,'DB_PATH',bd)
    db.init_db()
    conn=db.get_db()
    try:
        pid=conn.execute("INSERT INTO proyectos(nombre,moneda) VALUES ('Copias de prueba','Euros')").lastrowid
        rid=conn.execute("INSERT INTO recursos(codigo,descripcion,tipo,unidad,precio) VALUES ('0298765','Material copias BC3','MAT','ud',99)").lastrowid
        cu=conn.execute("INSERT INTO biblioteca_cu(descripcion,unidad,grupo,costo_unitario,especificaciones) VALUES ('CU copias BC3','ud','Pruebas procedencia',15,'Código BC3: CU-ORIG')").lastrowid
        conn.execute("INSERT INTO biblioteca_acu_items(cu_id,recurso_id,cantidad,precio,codigo_bc3_origen) VALUES (?,?,1,15,'MAT-ORIG')",(cu,rid))
        p=insertar_desde_biblioteca(conn,pid,cu,'01',None)
        assert conn.execute("SELECT especificaciones FROM partidas WHERE id=?",(p,)).fetchone()[0]=='Código BC3: CU-ORIG'
        assert conn.execute("SELECT precio,codigo_bc3_origen FROM acu_items WHERE partida_id=?",(p,)).fetchone()[:]==(15,'MAT-ORIG')
        aux=subpartidas.crear_desde_partida(conn,pid,p)
        assert conn.execute("SELECT codigo_bc3_origen FROM acu_items WHERE partida_id=?",(aux,)).fetchone()[0]=='MAT-ORIG'
        subpartidas.enlazar(conn,p,aux,1,codigo_bc3_origen='AUX-ORIG')
        db._recalcular_pu(conn,p)
        conn.commit()
    finally:
        conn.close()
    json_path=tmp_path/'biblioteca.json'
    assert exportar_biblioteca_json(str(json_path),[cu])==1
    assert importar_biblioteca_json(str(json_path),modo='duplicar')['n_creados']==1
    app=QApplication.instance() or QApplication([])
    vista=BibliotecaView()
    try:
        vista._duplicar_id(cu)
    finally:
        vista.close()
    conn=db.get_db()
    try:
        filas=conn.execute("SELECT i.precio,i.codigo_bc3_origen FROM biblioteca_acu_items i JOIN biblioteca_cu c ON c.id=i.cu_id WHERE c.grupo='Pruebas procedencia'").fetchall()
        assert len(filas)==3 and all(tuple(f)==(15,'MAT-ORIG') for f in filas)
    finally:
        conn.close()
    destino=tmp_path/'transferencia.db'
    exportar_proyecto_db(pid,str(destino))
    nuevo=importar_proyecto_db_directo(str(destino),pid)
    conn=db.get_db()
    try:
        def foto(proyecto):
            return sorted(tuple(f) for f in conn.execute(
                "SELECT p.item,i.codigo_bc3_origen,i.precio,i.cantidad FROM acu_items i JOIN partidas p ON p.id=i.partida_id WHERE p.proyecto_id=?",(proyecto,)))
        assert foto(pid)==foto(nuevo)
        assert conn.execute('PRAGMA foreign_key_check').fetchall()==[]
    finally:
        conn.close()
