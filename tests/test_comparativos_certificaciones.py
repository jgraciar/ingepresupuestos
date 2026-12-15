# SPDX-License-Identifier: GPL-3.0-or-later
"""Regresión de comparativos y certificaciones económicas."""
from decimal import Decimal as D
from types import SimpleNamespace
import pytest
import core.database as db
from core import valorizacion as V
from core import comparar_presupuestos as C
from core import certificacion_economica as E


@pytest.fixture
def obra(tmp_path, monkeypatch):
    monkeypatch.setattr(db, "DB_PATH", str(tmp_path / "obra.db"))
    monkeypatch.setattr(db, "_DECIMALES_PPTO", 2)
    monkeypatch.setattr(db, "_DECIMALES_METRADO", 2)
    db.init_db()
    conn = db.get_db()
    try:
        # Usuarios no persistidos: únicamente la autorización de lectura.
        admin = SimpleNamespace(es_admin=True, es_invitado=False, id=1)
        pids = []
        for nombre in ("Base", "Oferta"):
            pids.append(conn.execute("INSERT INTO proyectos (nombre, moneda, estado, gf_pct, utilidad_pct, igv_pct) VALUES (?, 'Euros', 'ejecutado', 13, 6, 21)", (nombre,)).lastrowid)
        a,b = pids
        def add(pid, item, desc, und, q, pu, title=0):
            return conn.execute("INSERT INTO partidas (proyecto_id,item,descripcion,unidad,metrado,precio_unitario,nivel,es_titulo) VALUES (?,?,?,?,?,?,?,?)",
                                (pid,item,desc,und,q,pu,1 if title else 2,title)).lastrowid
        for pid in pids:
            add(pid,"01","Instalaciones","",0,0,1)
        pa=add(a,"01.01","Cable","m",10,8)
        add(a,"01.02","Equipo","ud",1,15)
        add(b,"01.01","Cable","m",12,9)
        add(b,"01.03","Tubo","m",2,3)
        conn.commit()
        yield a,b,pa,admin
    finally:
        conn.close()


def test_comparacion_reconcilia_y_no_modifica(obra):
    a,b,_,u=obra
    c=C.comparar_proyectos(a,b,u)
    assert (c.pem_base,c.pem_nuevo,c.diferencia)==(D(95),D(114),D(19))
    f={x.estado:x for x in c.filas}
    assert f["Modificada"].importe==28
    assert (f["Modificada"].efecto_medicion,f["Modificada"].efecto_precio)==(16,12)
    assert f["Baja"].importe==-15 and f["Alta"].importe==6
    assert sum(x.importe for x in c.filas)==c.diferencia
    assert C.comparar_proyectos(a,b,u)==c
    assert c.total_nuevo-c.total_base==c.diferencia_total


def test_comparacion_otra_moneda_y_mismo_proyecto(obra):
    a,b,_,u=obra
    with pytest.raises(C.ComparacionInvalida):
        C.comparar_proyectos(a,a,u)
    conn=db.get_db()
    try:
        conn.execute("UPDATE proyectos SET moneda='Soles' WHERE id=?",(b,))
        conn.commit()
    finally:
        conn.close()
    with pytest.raises(C.ComparacionInvalida,match="monedas"):
        C.comparar_proyectos(a,b,u)


def test_codigos_ambiguos_y_descripcion():
    x=C.PartidaComparada("","01","m","Cable",D(2),D(3),D(6))
    y=C.PartidaComparada("","01","m","Tubo",D(3),D(3),D(9))
    f=C.comparar_partidas([x],[y],2)[0]
    assert f.estado=="Revisar descripción" and f.importe==3
    assert f.efecto_medicion is None and f.efecto_precio is None
    with pytest.raises(C.ComparacionInvalida,match="ambiguo"):
        C.comparar_partidas([x,x],[y],2)


def test_unidades_distintas_no_se_emparejan():
    a=C.PartidaComparada("","01","m","Cable",D(2),D(3),D(6))
    b=C.PartidaComparada("","01","ud","Cable",D(1),D(7),D(7))
    filas=C.comparar_partidas([a],[b],2)
    assert {f.estado for f in filas}=={"Alta","Baja"}
    assert sum(f.importe for f in filas)==1


def test_certificacion_calculo_redondeo():
    x=E.calcular_importes("100",E.Condiciones(13,6,"0.9",21))
    assert x.gastos_generales==13 and x.beneficio_industrial==6
    assert x.antes_adjudicacion==119 and x.ajuste_adjudicacion==D("-11.90")
    assert x.base_imponible==D("107.10") and x.iva==D("22.49") and x.total==D("129.59")
    assert E.calcular_importes("-100",E.Condiciones(13,6,"0.9",21)).total==-x.total
    for v in ("NaN","Infinity","", "-1"):
        with pytest.raises(E.CertificacionInvalida):
            E.Condiciones(v,6,1,21)


def test_certificacion_periodos_con_precio_congelado(obra):
    a,b,pa,u=obra
    v1=V.crear_valorizacion(a,"2026-01-01","2026-01-31")
    assert V.set_metrado_ejecutado(v1,pa,4)
    V.cerrar_valorizacion(v1)
    conn=db.get_db()
    try:
        conn.execute("UPDATE partidas SET precio_unitario=10 WHERE id=?",(pa,))
        conn.commit()
    finally:
        conn.close()
    v2=V.crear_valorizacion(a,"2026-02-01","2026-02-28")
    assert V.set_metrado_ejecutado(v2,pa,3)
    condiciones=E.Condiciones(13,6,"0.9",21)
    with pytest.raises(E.CertificacionInvalida):
        E.simular_periodo(a,v2,u,condiciones)
    c=E.simular_periodo(a,v2,u,condiciones,precios_proyecto_confirmados=True)
    assert c.anterior.ejecucion==32 and c.periodo.ejecucion==30
    assert c.origen.ejecucion==62
    assert c.origen.total==c.anterior.total+c.periodo.total
    assert any("abierto" in aviso for aviso in c.avisos)
    with pytest.raises(E.CertificacionInvalida):
        E.simular_periodo(b,v2,u,condiciones,precios_proyecto_confirmados=True)
    assert V.get_valorizacion(v2)["estado"]=="abierta"


def test_interfaz_comparador(obra):
    from PySide6.QtWidgets import QApplication
    from views.comparar_presupuestos_dialog import CompararPresupuestosDialog
    app=QApplication.instance() or QApplication([])
    a,b,_,u=obra
    dlg=CompararPresupuestosDialog(a,u)
    try:
        dlg.selector.setCurrentIndex(dlg.selector.findData(b))
        dlg.comparar()
        assert dlg.resultado.diferencia==19
        assert dlg.tabla.rowCount()==3
        assert not dlg.tabla.item(0,0).text()==""
    finally:
        dlg.close()


def test_interfaz_certificacion(obra):
    from PySide6.QtWidgets import QApplication
    from views.certificacion_economica_dialog import CertificacionEconomicaDialog
    app=QApplication.instance() or QApplication([])
    a,_,pa,u=obra
    vid=V.crear_valorizacion(a,"2026-03-01","2026-03-31")
    assert V.set_metrado_ejecutado(vid,pa,5)
    dlg=CertificacionEconomicaDialog(a,vid,u)
    try:
        for campo,valor in zip(dlg.campos,("13","6","0,9","21")):
            campo.setText(valor)
        dlg.confirmar.setChecked(True)
        dlg.calcular()
        assert dlg.resultado.periodo.ejecucion==40
        assert dlg.tabla.rowCount()==8
    finally:
        dlg.close()


def test_correspondencia_manual_reconcilia_y_rechaza_conflictos():
    a=C.PartidaComparada("Instalación","01","m","Cable 6 mm²",D(10),D(8),D(80),False)
    b=C.PartidaComparada("Electricidad","E04","m","Conductor 6 mm²",D(12),D(9),D(108),False)
    c=C.PartidaComparada("","02","ud","Equipo",D(1),D(15),D(15))
    d=C.PartidaComparada("","03","ud","Equipo",D(1),D(16),D(16))
    filas=C.comparar_partidas([a,c],[b,d],2,[(a.clave,b.clave)])
    manual=next(f for f in filas if f.manual)
    assert manual.base==a and manual.nueva==b
    assert manual.estado=="Correspondencia manual"
    assert (manual.importe,manual.efecto_medicion,manual.efecto_precio)==(28,16,12)
    assert sum(f.importe for f in filas)==29
    for pares in ([(a.clave,b.clave),(a.clave,b.clave)],[(a.clave,d.clave)],
                  [(b.clave,a.clave)],[(a.clave,("inexistente",)*4)]):
        with pytest.raises(C.ComparacionInvalida):
            C.comparar_partidas([a,c],[b,d],2,pares)
    with pytest.raises(C.ComparacionInvalida):
        C.comparar_partidas([a,c],[a,b,d],2,[(a.clave,b.clave)])
    assert {f.estado for f in C.comparar_partidas([a],[b],2)}=={"Alta","Baja"}


def test_correspondencia_manual_proyectos_y_vista(obra):
    from PySide6.QtWidgets import QApplication
    from views.comparar_presupuestos_dialog import CompararPresupuestosDialog
    app=QApplication.instance() or QApplication([])
    a,b,_,u=obra
    conn=db.get_db()
    try:
        conn.execute("UPDATE partidas SET item='E04',descripcion='Conductor equivalente' WHERE proyecto_id=? AND item='01.01'",(b,))
        conn.commit()
        antes=[tuple(r) for r in conn.execute("SELECT id,item,descripcion,metrado,precio_unitario FROM partidas ORDER BY id")]
    finally:
        conn.close()
    dlg=CompararPresupuestosDialog(a,u)
    try:
        dlg.selector.setCurrentIndex(dlg.selector.findData(b))
        dlg.comparar()
        assert dlg.tabla.rowCount()==4
        assert dlg.vincular.isEnabled()
        x=next(f.base for f in dlg.resultado.filas if f.base and f.base.codigo=="01.01")
        y=next(f.nueva for f in dlg.resultado.filas if f.nueva and f.nueva.codigo=="E04")
        dlg._aplicar_correspondencias([(x.clave,y.clave)])
        assert dlg.resultado.diferencia==19
        assert dlg.tabla.rowCount()==3
        assert dlg.desvincular.isEnabled()
        assert any(dlg.tabla.item(r,15).text()=="01.01" and dlg.tabla.item(r,1).text()=="E04"
                   for r in range(dlg.tabla.rowCount()))
        dlg.comparar()
        assert any(f.manual for f in dlg.resultado.filas)
        dlg._aplicar_correspondencias([])
        assert dlg.tabla.rowCount()==4
        assert not dlg.desvincular.isEnabled()
    finally:
        dlg.close()
    conn=db.get_db()
    try:
        assert antes==[tuple(r) for r in conn.execute("SELECT id,item,descripcion,metrado,precio_unitario FROM partidas ORDER BY id")]
    finally:
        conn.close()


def _tercera_oferta(b):
    conn=db.get_db()
    try:
        c=conn.execute("INSERT INTO proyectos (nombre, moneda, estado, gf_pct, utilidad_pct, igv_pct) VALUES ('Oferta 2','Euros','ejecutado',13,6,21)").lastrowid
        for item,desc,ud,q,pu in (("01.01","Cable","m",10,0),
            ("01.02","Equipo","ud",1,16),("01.03","Otro tubo","m",2,4)):
            conn.execute("INSERT INTO partidas (proyecto_id,item,descripcion,unidad,metrado,precio_unitario,nivel,es_titulo) VALUES (?,?,?,?,?,?,2,0)",
                         (c,item,desc,ud,q,pu))
        conn.commit()
        return c
    finally:
        conn.close()


def test_matriz_ofertas_cero_bajas_y_adicionales(obra):
    a,b,_,u=obra
    c=_tercera_oferta(b)
    r=C.comparar_ofertas(a,[b,c],u)
    assert r.pem_base==D(95)
    assert [o.comparacion.pem_nuevo for o in r.ofertas]==[D(114),D(24)]
    assert [o.comparacion.diferencia for o in r.ofertas]==[D(19),D(-71)]
    assert len(r.filas)==4
    cable=next(f for f in r.filas if f.es_base and f.referencia.codigo=="01.01")
    equipo=next(f for f in r.filas if f.es_base and f.referencia.codigo=="01.02")
    assert cable.diferencias[1].nueva.importe==0
    assert cable.diferencias[1].estado=="Modificada"
    assert equipo.diferencias[0].estado=="Baja" and equipo.diferencias[0].nueva is None
    extras=[f for f in r.filas if not f.es_base]
    assert len(extras)==2  # Mismo código, descripción diferente: no se fusiona.
    assert all(sum(x is None for x in f.diferencias)==1 for f in extras)
    for i,o in enumerate(r.ofertas):
        assert sum(f.diferencias[i].importe for f in r.filas if f.diferencias[i] is not None)==o.comparacion.diferencia
    assert C.comparar_ofertas(a,[b,c],u)==r


def test_matriz_ofertas_validacion_y_correspondencia(obra):
    a,b,_,u=obra
    c=_tercera_oferta(b)
    for ids in ([b],[b,b],[a,b],[b,True],list(range(100,121))):
        with pytest.raises(C.ComparacionInvalida):
            C.comparar_ofertas(a,ids,u)
    with pytest.raises(C.ComparacionInvalida):
        C.comparar_ofertas(a,[b,c],u,{999:[]})
    conn=db.get_db()
    try:
        conn.execute("UPDATE partidas SET item='E04' WHERE proyecto_id=? AND item='01.01'",(b,))
        conn.commit()
    finally:
        conn.close()
    r=C.comparar_ofertas(a,[b,c],u)
    baja=next(f.base for f in r.ofertas[0].comparacion.filas if f.estado=="Baja" and f.base.codigo=="01.01")
    alta=next(f.nueva for f in r.ofertas[0].comparacion.filas if f.estado=="Alta" and f.nueva.codigo=="E04")
    r=C.comparar_ofertas(a,[b,c],u,{b:[(baja.clave,alta.clave)]})
    assert next(f for f in r.filas if f.es_base and f.referencia.codigo=="01.01").diferencias[0].manual
    assert r.ofertas[0].comparacion.diferencia==19
    conn=db.get_db()
    try:
        conn.execute("UPDATE proyectos SET moneda='Soles' WHERE id=?",(c,))
        conn.commit()
    finally:
        conn.close()
    with pytest.raises(C.ComparacionInvalida,match="monedas"):
        C.comparar_ofertas(a,[b,c],u)


def test_dialogo_matriz_ofertas(obra):
    from PySide6.QtWidgets import QApplication
    from PySide6.QtCore import Qt
    from views.comparar_presupuestos_dialog import CompararOfertasDialog
    app=QApplication.instance() or QApplication([])
    a,b,_,u=obra
    c=_tercera_oferta(b)
    dlg=CompararOfertasDialog(a,u)
    try:
        assert not dlg.btn.isEnabled()
        for i in range(dlg.selector.count()):
            dlg.selector.item(i).setCheckState(Qt.CheckState.Checked)
        assert dlg.btn.isEnabled()
        dlg.comparar()
        assert dlg.resultado is not None
        assert dlg.totales.rowCount()==3
        assert dlg.tabla.rowCount()==4
        assert dlg.tabla.columnCount()==21
        assert any(dlg.tabla.item(i,j).text()=="No incluida" for i in range(4) for j in (13,20))
        dlg.selector.item(0).setCheckState(Qt.CheckState.Unchecked)
        assert dlg.resultado is None and dlg.tabla.rowCount()==0 and not dlg.btn.isEnabled()
    finally:
        dlg.close()


def test_homogeneizacion_mediciones_omisiones_y_puente(obra):
    a,b,_,u=obra
    c=C.comparar_proyectos(a,b,u)
    r=C.homogeneizar_oferta(c)
    assert r.coste_homogeneizado is None
    assert (r.subtotal_valorado,r.base_cubierta,r.base_pendiente)==(D(90),D(80),D(15))
    assert (r.adicionales,r.ajustes_medicion,r.pendientes)==(D(6),D(-18),1)
    baja=next(f.base for f in c.filas if f.estado=="Baja")
    ajuste=C.AjusteAlcance(baja.clave,"estimar_omision","Presupuesto de contraste",D(20))
    r=C.homogeneizar_oferta(c,[ajuste])
    assert r.coste_homogeneizado==D(110)
    assert r.estimaciones==1 and r.pendientes==0
    assert r.base_cubierta==c.pem_base
    assert c.pem_nuevo-r.adicionales-r.importe_pendiente_original+r.ajustes_medicion+r.ajustes_omisiones==D(110)
    assert next(f for f in r.filas if f.base==baja).referencia=="Presupuesto de contraste"
    for cambios in ([ajuste,ajuste],
        [C.AjusteAlcance(baja.clave,"estimar_omision","",D(20))],
        [C.AjusteAlcance(baja.clave,"estimar_omision","Doc",D(-1))],
        [C.AjusteAlcance(baja.clave,"estimar_omision","Doc",D("NaN"))],
        [C.AjusteAlcance(baja.clave,"confirmar_equivalencia","Doc")]):
        with pytest.raises(C.ComparacionInvalida):
            C.homogeneizar_oferta(c,cambios)
    assert C.comparar_proyectos(a,b,u)==c


def test_homogeneizacion_equivalencia_y_precio_cero(obra):
    a,b,_,u=obra
    otro=_tercera_oferta(b)
    conn=db.get_db()
    try:
        conn.execute("UPDATE partidas SET descripcion='Cable alternativo' WHERE proyecto_id=? AND item='01.01'",(b,))
        conn.commit()
    finally:
        conn.close()
    matriz=C.comparar_ofertas(a,[b,otro],u)
    r,s=C.homogeneizar_ofertas(matriz)
    assert r.pendientes==2 and r.importe_pendiente_original==108 and r.subtotal_valorado==0
    assert s.coste_homogeneizado==16 and s.estimaciones==0
    p=next(f.base for f in r.comparacion.filas if f.estado=="Revisar descripción")
    baja=next(f.base for f in r.comparacion.filas if f.estado=="Baja")
    ajustes={b:[C.AjusteAlcance(p.clave,"confirmar_equivalencia","Ficha técnica"),
                C.AjusteAlcance(baja.clave,"estimar_omision","Oferta complementaria",D(20))]}
    r,s=C.homogeneizar_ofertas(matriz,ajustes)
    assert r.coste_homogeneizado==110 and s.coste_homogeneizado==16
    assert r.importe_pendiente_original==0
    with pytest.raises(C.ComparacionInvalida):
        C.homogeneizar_ofertas(matriz,{999:[]})


def test_dialogo_homogeneizacion(obra):
    from PySide6.QtWidgets import QApplication
    from views.comparar_presupuestos_dialog import HomogeneizarOfertasDialog
    app=QApplication.instance() or QApplication([])
    a,b,_,u=obra
    c=C.comparar_proyectos(a,b,u)
    dlg=HomogeneizarOfertasDialog((c,))
    try:
        assert dlg.resumen.rowCount()==1 and dlg.tabla.rowCount()==2
        assert dlg.resumen.item(0,7).text()=="—"
        baja=next(f.base for f in c.filas if f.estado=="Baja")
        dlg.aplicar_ajuste(0,C.AjusteAlcance(baja.clave,"estimar_omision","Doc",D(20)))
        assert dlg.resumen.item(0,7).text()=="110.00"
        assert dlg.quitar.isEnabled()
        assert dlg.resultados[0].estimaciones==1
    finally:
        dlg.close()


def test_capitulos_jerarquia_real_y_traslado(obra):
    a,b,_,u=obra
    conn=db.get_db()
    try:
        # El equipo queda directamente bajo 01; el cable pasa a un subcapítulo.
        for pid in (a,b):
            conn.execute("INSERT INTO partidas (proyecto_id,item,descripcion,nivel,es_titulo) VALUES (?, '01.10','Cableado',2,1)",(pid,))
        conn.execute("UPDATE partidas SET item='01.10.01',nivel=3 WHERE proyecto_id=? AND item='01.01'",(a,))
        conn.execute("INSERT INTO partidas (proyecto_id,item,descripcion,nivel,es_titulo) VALUES (?, '02','Electricidad',1,1)",(b,))
        conn.execute("UPDATE partidas SET item='02.01' WHERE proyecto_id=? AND item='01.01'",(b,))
        conn.commit()
    finally:
        conn.close()
    c=C.comparar_proyectos(a,b,u)
    x=next(f.base for f in c.filas if f.base and f.base.codigo=="01.10.01")
    y=next(f.nueva for f in c.filas if f.nueva and f.nueva.codigo=="02.01")
    assert x.capitulos==(("01","Instalaciones"),("01.10","Cableado"))
    c=C.comparar_proyectos(a,b,u,[(x.clave,y.clave)])
    r=C.comparar_capitulos(c)
    raiz=next(t for t in r if t.nivel==0)
    assert (raiz.base,raiz.oferta,raiz.diferencia)==(D(95),D(114),D(19))
    sub=next(t for t in r if t.nivel==2)
    assert (sub.base,sub.oferta,sub.efecto_medicion,sub.efecto_precio)==(D(80),D(108),D(16),D(12))
    assert sub.manuales==1
    assert len(sub.detalle)==1
    orig=C.comparar_capitulos(c,"original")
    sub=next(t for t in orig if t.nivel==2)
    assert (sub.base,sub.oferta,sub.otras_diferencias)==(D(80),D(0),D(-80))
    destino=next(t for t in orig if t.nombre.startswith("02 —"))
    assert (destino.base,destino.oferta,destino.otras_diferencias)==(D(0),D(108),D(108))
    assert destino.porcentaje is None
    assert all(t.efecto_medicion+t.efecto_precio+t.otras_diferencias==t.diferencia for t in orig)
    with pytest.raises(C.ComparacionInvalida):
        C.comparar_capitulos(c,"desconocido")


def test_capitulos_subpresupuestos_y_sin_titulo():
    a=C.PartidaComparada("A","01.01","m","Cable",D(2),D(3),D(6),False)
    b=C.PartidaComparada("B","01.01","m","Cable",D(2),D(4),D(8),False,(("01","Obra"),))
    filas=C.comparar_partidas([a],[b],2,[(a.clave,b.clave)])
    c=C.Comparacion("A","B","Euros",2,filas,D(6),D(8),D(6),D(8))
    ref=C.comparar_capitulos(c)
    assert len(ref)==2 and ref[-1].nombre=="Sin capítulo"
    assert ref[0].diferencia==2
    orig=C.comparar_capitulos(c,"original")
    assert sum(t.diferencia for t in orig if t.nivel==0)==2
    assert len([t for t in orig if t.nivel==0])==2


def test_dialogo_capitulos_ofertas(obra):
    from PySide6.QtWidgets import QApplication
    from views.comparar_presupuestos_dialog import CompararCapitulosDialog
    app=QApplication.instance() or QApplication([])
    a,b,_,u=obra
    c=_tercera_oferta(b)
    r=C.comparar_ofertas(a,[b,c],u)
    dlg=CompararCapitulosDialog(tuple(o.comparacion for o in r.ofertas))
    try:
        assert dlg.arbol.topLevelItemCount()==1
        assert dlg.arbol.columnCount()==14
        assert dlg.tabla.rowCount()==3
        raiz=dlg.arbol.topLevelItem(0)
        assert raiz.text(1)=="95.00" and raiz.text(2)=="114.00"
        dlg.selector.setCurrentIndex(1)
        assert dlg.tabla.rowCount()==3
        dlg.modo.setCurrentIndex(1)
        assert dlg.resultados[0][0].diferencia==19
    finally:
        dlg.close()


def _recursos_comparativos_prueba(a,b):
    conn=db.get_db()
    try:
        rid=conn.execute("INSERT INTO recursos (codigo,descripcion,tipo,unidad,precio) VALUES ('MAT-01','Conductor','MAT','m',4)").lastrowid
        for pid,precio in ((a,4),(b,4.5)):
            partida=conn.execute("SELECT id FROM partidas WHERE proyecto_id=? AND item='01.01'",(pid,)).fetchone()["id"]
            conn.execute("INSERT INTO acu_items (partida_id,recurso_id,cantidad,precio) VALUES (?,?,2,?)",(partida,rid,precio))
        conn.commit()
        return rid
    finally:
        conn.close()


def test_recursos_comparacion_reparto_y_coste_sin_desglose(obra):
    a,b,_,u=obra
    _recursos_comparativos_prueba(a,b)
    (r,)=C.comparar_recursos_proyectos(a,[b],u)
    assert (r.cd_base,r.cd_oferta)==(D(95),D(114))
    f=next(f for f in r.filas if f.base.tipo=="MAT")
    assert (f.base.cantidad,f.oferta.cantidad)==(D(20),D(24))
    assert (f.base.importe,f.oferta.importe)==(D(80),D(108))
    assert (f.base.coste_unitario_atribuido,f.oferta.coste_unitario_atribuido)==(D(4),D("4.5"))
    assert (f.diferencia,f.efecto_cantidad,f.efecto_coste_unitario)==(D(28),D(16),D(12))
    sin=next(f for f in r.filas if f.estado=="Sin desglose")
    assert (sin.base.importe,sin.oferta.importe,sin.diferencia)==(D(15),D(6),D(-9))
    assert sin.efecto_cantidad is None and sin.efecto_coste_unitario is None
    assert sum(f.diferencia for f in r.filas)==D(19)
    assert C.comparar_recursos_proyectos(a,[b],u)==(r,)


def test_recursos_comparacion_porcentajes_y_altas():
    k=("EQ","%mo",("codigo","herr"),"herramientas")
    a=C.RecursoComparado(k,"HERR","Herramientas","EQ","%MO",None,D(4))
    b=C.RecursoComparado(k,"HERR","Herramientas","EQ","%MO",None,D(5))
    k2=("SC","ud",("codigo","sc1"),"montaje")
    c=C.RecursoComparado(k2,"SC1","Montaje","SC","ud",D(2),D(40))
    filas=C._comparar_recursos({k:a},{k:b,k2:c},2)
    assert filas[0].diferencia==1 and filas[0].efecto_cantidad is None
    assert filas[1].estado=="Alta" and filas[1].diferencia==40
    assert a.coste_unitario_atribuido is None


def test_recursos_multiples_y_dialogo(obra):
    from PySide6.QtWidgets import QApplication
    from views.comparar_presupuestos_dialog import CompararRecursosDialog
    app=QApplication.instance() or QApplication([])
    a,b,_,u=obra
    _recursos_comparativos_prueba(a,b)
    c=_tercera_oferta(b)
    r=C.comparar_recursos_proyectos(a,[b,c],u)
    assert len(r)==2 and r[1].cd_oferta==24
    assert sum(f.diferencia for f in r[1].filas)==-71
    dlg=CompararRecursosDialog(r)
    try:
        assert dlg.resumen.rowCount()==3
        assert dlg.resumen.columnCount()==7
        assert dlg.resumen.item(2,3).text()=="19.00"
        assert dlg.resumen.item(2,6).text()=="-71.00"
        assert dlg.tabla.rowCount()==2
        dlg.tipo.setCurrentIndex(dlg.tipo.findData("MAT"))
        assert dlg.tabla.rowCount()==1
        dlg.selector.setCurrentIndex(1)
        assert dlg.tabla.item(0,13).text()=="Baja"
    finally:
        dlg.close()
    for ids in ([],[a],[b,b]):
        with pytest.raises(C.ComparacionInvalida):
            C.comparar_recursos_proyectos(a,ids,u)
    conn=db.get_db()
    try:
        conn.execute("UPDATE proyectos SET moneda='Soles' WHERE id=?",(c,))
        conn.commit()
    finally:
        conn.close()
    with pytest.raises(C.ComparacionInvalida,match="monedas"):
        C.comparar_recursos_proyectos(a,[b,c],u)


def test_descompuestos_pu_rendimiento_y_residuo(obra):
    a,b,_,u=obra
    _recursos_comparativos_prueba(a,b)
    conn=db.get_db()
    try:
        conn.execute("UPDATE partidas SET rendimiento=2 WHERE proyecto_id=? AND item='01.01'",(a,))
        conn.execute("UPDATE partidas SET rendimiento=3, precio_unitario=10 WHERE proyecto_id=? AND item='01.01'",(b,))
        conn.commit()
    finally:
        conn.close()
    (r,)=C.comparar_descompuestos_proyectos(a,[b],u)
    f=next(f for f in r.filas if f.base and f.oferta)
    assert (f.base.rendimiento,f.oferta.rendimiento)==(D(2),D(3))
    assert (f.base.suma_analisis,f.oferta.suma_analisis)==(D(8),D(9))
    assert (f.diferencia_pu,f.diferencia_analisis,f.diferencia_residuo)==(D(2),D(1),D(1))
    (l,)=f.lineas
    assert (l.diferencia,l.efecto_consumo,l.efecto_precio)==(D(1),D(0),D(1))
    assert l.base[0].cantidad_neta==l.base[0].cantidad_efectiva==2
    assert l.oferta[0].precio==D("4.5")
    assert all(x.diferencia_pu is None for x in r.filas if not (x.base and x.oferta))
    assert C.comparar_descompuestos_proyectos(a,[b],u)==(r,)


def test_descompuestos_consumo_desperdicio_porcentajes_y_repeticiones():
    from dataclasses import replace
    k=(False,"MAT","m",("codigo","c"),"cable")
    a=C.LineaDescompuesto(k,"C","Cable","MAT","m",D(0),D(2),D(2),D(0),D(4),D(8),False)
    b=replace(a,cantidad_efectiva=D("2.2"),desperdicio=D(10),precio=D(5),parcial=D(11))
    (f,)=C._comparar_lineas_descompuesto((a,),(b,),2)
    assert (f.diferencia,f.efecto_consumo,f.efecto_precio)==(D(3),D(".8"),D("2.2"))
    (f,)=C._comparar_lineas_descompuesto((a,a),(b,),2)
    assert f.estado=="Varias líneas; revisar" and f.diferencia==-5 and f.efecto_consumo is None
    pct=replace(a,unidad="%MO",clave=(False,"EQ","%mo",("codigo","h"),"herramientas"))
    (f,)=C._comparar_lineas_descompuesto((pct,),(replace(pct,parcial=D(9)),),2)
    assert f.diferencia==1 and f.efecto_precio is None


def test_descompuestos_multiples_vinculo_y_dialogo(obra):
    from PySide6.QtWidgets import QApplication
    from views.comparar_presupuestos_dialog import CompararDescompuestosDialog
    app=QApplication.instance() or QApplication([])
    a,b,_,u=obra
    _recursos_comparativos_prueba(a,b)
    c=_tercera_oferta(b)
    conn=db.get_db()
    try:
        conn.execute("UPDATE partidas SET item='E04',descripcion='Conductor equivalente' WHERE proyecto_id=? AND item='01.01'",(b,))
        conn.commit()
    finally:
        conn.close()
    base=C.comparar_proyectos(a,b,u)
    x=next(f.base for f in base.filas if f.base and f.base.codigo=="01.01")
    y=next(f.nueva for f in base.filas if f.nueva and f.nueva.codigo=="E04")
    resultados=C.comparar_descompuestos_proyectos(a,[b,c],u,{b:[(x.clave,y.clave)]})
    assert len(resultados)==2
    f=next(f for f in resultados[0].filas if f.base and f.oferta)
    assert f.estado_partida=="Correspondencia manual" and f.diferencia_pu==1
    dlg=CompararDescompuestosDialog(resultados)
    try:
        assert dlg.resumen.rowCount()==3
        i=next(i for i,f in enumerate(dlg.visibles) if f.base and f.oferta)
        dlg.resumen.setCurrentCell(i,0)
        assert dlg.tabla.rowCount()==1 and dlg.detalle_bruto.rowCount()==2
        dlg.selector.setCurrentIndex(1)
        assert len(dlg.visibles)==3
    finally:
        dlg.close()
    with pytest.raises(C.ComparacionInvalida):
        C.comparar_descompuestos_proyectos(a,[b],u,{c:[]})


def test_archivo_comparativo_versiones_inmutables(obra):
    a,b,_,u=obra
    _recursos_comparativos_prueba(a,b)
    c=C.comparar_proyectos(a,b,u)
    baja=next(f.base for f in c.filas if f.estado=="Baja")
    ajuste=C.AjusteAlcance(baja.clave,"estimar_omision","Oferta complementaria",D(20))
    v1=C.guardar_comparacion_archivada(a,[b],u,"Contratación eléctrica",(c,),{b:[ajuste]})
    assert v1.version==1
    assert C.recuperar_comparacion_archivada(v1.id,u)==v1
    assert v1.ofertas[0].homogeneizacion.coste_homogeneizado==110
    assert v1.ofertas[0].recursos.cd_oferta==114
    conn=db.get_db()
    try:
        conn.execute("UPDATE partidas SET precio_unitario=10 WHERE proyecto_id=? AND item='01.01'",(b,))
        conn.commit()
    finally:
        conn.close()
    with pytest.raises(C.ComparacionInvalida,match="cambiado"):
        C.guardar_comparacion_archivada(a,[b],u,"Contratación eléctrica",(c,))
    nuevo=C.comparar_proyectos(a,b,u)
    v2=C.guardar_comparacion_archivada(a,[b],u,"Contratación eléctrica",(nuevo,))
    assert v2.version==2 and v2.id!=v1.id
    assert v2.ofertas[0].comparacion.pem_nuevo==126
    assert C.recuperar_comparacion_archivada(v1.id,u)==v1
    assert [r["version"] for r in C.listar_comparaciones_archivadas(a,u)]==[2,1]
    assert v1.ofertas[0].descompuestos.filas!=v2.ofertas[0].descompuestos.filas
    assert C.recuperar_comparacion_archivada(v2.id,u)==v2


def test_archivo_comparativo_permisos_y_huella(obra):
    a,b,_,u=obra
    c=C.comparar_proyectos(a,b,u)
    v=C.guardar_comparacion_archivada(a,[b],u,"Serie",(c,))
    otro=SimpleNamespace(es_admin=True,es_invitado=False,id=99)
    invitado=SimpleNamespace(es_admin=False,es_invitado=True,id=1)
    assert not C.listar_comparaciones_archivadas(a,otro)
    with pytest.raises(C.ComparacionInvalida):
        C.recuperar_comparacion_archivada(v.id,otro)
    with pytest.raises(C.ComparacionInvalida):
        C.guardar_comparacion_archivada(a,[b],invitado,"Serie",(c,))
    conn=db.get_db()
    try:
        conn.execute("UPDATE comparaciones_archivadas SET contenido=contenido||' ' WHERE id=?",(v.id,))
        conn.commit()
    finally:
        conn.close()
    with pytest.raises(C.ComparacionInvalida,match="dañada"):
        C.recuperar_comparacion_archivada(v.id,u)


def test_archivo_comparativo_multiple_y_vista(obra):
    from PySide6.QtWidgets import QApplication
    from views.comparar_presupuestos_dialog import ComparacionHistoricaDialog, HomogeneizarOfertasDialog, VersionesComparativasDialog
    app=QApplication.instance() or QApplication([])
    a,b,_,u=obra
    c=_tercera_oferta(b)
    matriz=C.comparar_ofertas(a,[b,c],u)
    comparaciones=tuple(o.comparacion for o in matriz.ofertas)
    v=C.guardar_comparacion_archivada(a,[b,c],u,"Matriz",comparaciones)
    assert C.recuperar_comparacion_archivada(v.id,u)==v
    dlg=ComparacionHistoricaDialog(v)
    try:
        assert dlg.tabla.rowCount()==3
        dlg.selector.setCurrentIndex(1)
        assert dlg.tabla.rowCount()==3
        assert "24.00" in dlg.resumen.text()
    finally:
        dlg.close()
    dlg=HomogeneizarOfertasDialog(comparaciones,historicos=tuple(o.homogeneizacion for o in v.ofertas))
    try:
        assert not dlg.editar.isEnabled() and not dlg.quitar.isEnabled()
        assert dlg.resultados==tuple(o.homogeneizacion for o in v.ofertas)
    finally:
        dlg.close()
    dlg=VersionesComparativasDialog(a,u)
    try:
        assert dlg.lista.count()==1
    finally:
        dlg.close()


def test_exportacion_comparativos_vigente_e_historica(obra,tmp_path):
    from PySide6.QtWidgets import QApplication
    from openpyxl import load_workbook
    from core import reportes_comparativos as R
    app=QApplication.instance() or QApplication([])
    a,b,_,u=obra
    _recursos_comparativos_prueba(a,b)
    c=C.comparar_proyectos(a,b,u)
    baja=next(f.base for f in c.filas if f.estado=="Baja")
    ajuste=C.AjusteAlcance(baja.clave,"estimar_omision","=Referencia técnica",D(20))
    vigente=C.capturar_comparacion_vigente(a,[b],u,(c,),{b:[ajuste]})
    assert vigente.version==0 and vigente.id==0
    assert C.listar_comparaciones_archivadas(a,u)==()
    assert vigente.ofertas[0].homogeneizacion.coste_homogeneizado==110
    historico=C.guardar_comparacion_archivada(a,[b],u,"Contratación",(c,),{b:[ajuste]})
    conn=db.get_db()
    try:
        conn.execute("UPDATE partidas SET precio_unitario=100 WHERE proyecto_id=? AND item='01.01'",(b,))
        conn.execute("UPDATE proyectos SET nombre='Base modificada' WHERE id=?",(a,))
        conn.commit()
    finally:
        conn.close()
    with pytest.raises(C.ComparacionInvalida,match="cambiado"):
        C.capturar_comparacion_vigente(a,[b],u,(c,))
    recuperado=C.recuperar_comparacion_archivada(historico.id,u)
    assert recuperado==historico
    for clave in R.INFORMES:
        doc=R.documento_comparativo(recuperado,clave)
        assert doc.horizontal and doc.bloques
        ruta=tmp_path/(clave+".xlsx")
        R.exportar_comparacion(recuperado,ruta,clave)
        wb=load_workbook(ruta)
        try:
            valores=[(cel.value,cel.data_type) for fila in wb.active for cel in fila if cel.value is not None]
            assert ("Base","s") in valores and not any(v=="Base modificada" for v,t in valores)
            assert all(t!="f" for v,t in valores)
            if clave in ("alcance","completo","diferencias"):
                assert ("=Referencia técnica","s") in valores
                assert (110,"n") in valores
            if clave in ("resumen","completo","diferencias"):
                assert (114,"n") in valores and (19,"n") in valores
        finally:
            wb.close()
    for clave in ("resumen","completo"):
        ruta=tmp_path/(clave+".pdf")
        R.exportar_comparacion(recuperado,ruta,clave)
        assert ruta.read_bytes().startswith(b"%PDF-")
        assert ruta.stat().st_size>1000
    assert len(C.listar_comparaciones_archivadas(a,u))==1
    with pytest.raises(C.ComparacionInvalida):
        R.documento_comparativo(recuperado,"inexistente")


def test_exportacion_comparativos_multiples_y_botones(obra,tmp_path):
    from PySide6.QtWidgets import QApplication
    from PySide6.QtCore import Qt
    from views.comparar_presupuestos_dialog import CompararPresupuestosDialog,CompararOfertasDialog
    from core import reportes_comparativos as R
    from openpyxl import load_workbook
    app=QApplication.instance() or QApplication([])
    a,b,_,u=obra
    c=_tercera_oferta(b)
    dlg=CompararPresupuestosDialog(a,u)
    try:
        assert not dlg.exportar.isEnabled()
        dlg.selector.setCurrentIndex(dlg.selector.findData(b))
        dlg.comparar()
        assert dlg.exportar.isEnabled()
    finally:
        dlg.close()
    dlg=CompararOfertasDialog(a,u)
    try:
        for i in range(dlg.selector.count()):
            dlg.selector.item(i).setCheckState(Qt.CheckState.Checked)
        dlg.comparar()
        assert dlg.exportar.isEnabled()
        r=dlg.resultado
        cap=C.capturar_comparacion_vigente(a,[o.proyecto_id for o in r.ofertas],u,
                                           tuple(o.comparacion for o in r.ofertas))
        ruta=tmp_path/"ofertas.xlsx"
        R.exportar_comparacion(cap,ruta,"resumen")
        wb=load_workbook(ruta)
        try:
            assert {114,24,19,-71}<={v for fila in wb.active.values for v in fila if isinstance(v,(int,float))}
        finally:
            wb.close()
        dlg.selector.item(0).setCheckState(Qt.CheckState.Unchecked)
        assert not dlg.exportar.isEnabled()
    finally:
        dlg.close()


def _recalcular_calc(ruta,tmp_path):
    import os,shutil,subprocess
    from openpyxl import load_workbook
    if os.environ.get("VALIDAR_EXCEL")=="1":
        # Solo en sesión interactiva de Windows con Excel de escritorio
        # instalado y activado. No simular el motor de cálculo de Microsoft.
        import sys
        assert sys.platform=="win32", "Se necesita Windows con Microsoft Excel."
        import win32com.client
        salida=tmp_path/("excel-"+ruta.stem)
        salida.mkdir()
        destino=salida/ruta.name
        excel=win32com.client.DispatchEx("Excel.Application")
        libro=None
        try:
            excel.Visible=False
            excel.DisplayAlerts=False
            excel.AutomationSecurity=3
            print("Microsoft Excel",excel.Version,"build",excel.Build)
            libro=excel.Workbooks.Open(str(ruta.resolve()),UpdateLinks=0,ReadOnly=True)
            excel.Calculation=-4105
            excel.CalculateFullRebuild()
            assert excel.CalculationState==0
            libro.SaveAs(str(destino.resolve()),FileFormat=51)
        finally:
            if libro is not None:
                libro.Close(False)
            excel.Quit()
        assert destino.exists()
        return load_workbook(destino,data_only=True)
    # El ejecutable de consola en Windows espera al proceso de conversión.
    # No añadir el directorio de LibreOffice a PATH: incluye otro Python.
    exe=os.environ.get("CALC_EJECUTABLE") or shutil.which("soffice.com") or shutil.which("libreoffice") or shutil.which("soffice")
    if not exe:
        if os.environ.get("VALIDAR_CALC")=="1":
            pytest.fail("No se encuentra LibreOffice Calc")
        pytest.skip("LibreOffice Calc no instalado")
    # Aislar el perfil y acortar las rutas en Windows. El lanzador puede
    # terminar antes que soffice.bin: comprobar el resultado, no solo el código.
    import tempfile,time,zipfile
    from pathlib import Path
    with tempfile.TemporaryDirectory(prefix="calc-",dir=os.environ.get("CALC_TEMP")) as temporal:
        raiz=Path(temporal)
        entrada=raiz/"entrada.xlsx"
        salida=raiz/"salida"
        salida.mkdir()
        shutil.copyfile(ruta,entrada)
        perfil=(raiz/"perfil").resolve().as_uri()
        comando=[exe,"-env:UserInstallation="+perfil,"--headless","--nologo",
                 "--nodefault","--nofirststartwizard","--norestore",
                 "--convert-to","xlsx:Calc MS Excel 2007 XML",
                 "--outdir",str(salida),str(entrada)]
        proc=subprocess.run(comando,capture_output=True,text=True,timeout=120)
        destino=salida/entrada.name
        assert proc.returncode==0, f"Calc: {proc.returncode} {proc.stdout} {proc.stderr}"
        limite=time.monotonic()+120
        ultimo=""
        while time.monotonic()<limite:
            if destino.is_file():
                try:
                    with zipfile.ZipFile(destino) as z:
                        assert "xl/workbook.xml" in z.namelist()
                        assert z.testzip() is None
                    return load_workbook(destino,data_only=True)
                except (OSError,zipfile.BadZipFile,PermissionError,AssertionError) as e:
                    ultimo=repr(e)
            time.sleep(.25)
        raise AssertionError(f"Calc no generó un XLSX íntegro: {comando!r}; "
                             f"stdout={proc.stdout!r}; stderr={proc.stderr!r}; "
                             f"salida={list(salida.iterdir())!r}; último error={ultimo}")


def test_excel_dinamico_estructura_y_fuentes(obra,tmp_path):
    from openpyxl import load_workbook
    from core.excel_comparativos import exportar_excel_dinamico
    a,b,_,u=obra
    _recursos_comparativos_prueba(a,b)
    c=C.comparar_proyectos(a,b,u)
    baja=next(f.base for f in c.filas if f.estado=="Baja")
    ajuste=C.AjusteAlcance(baja.clave,"estimar_omision","=Referencia técnica",D(20))
    v=C.guardar_comparacion_archivada(a,[b],u,"Comparación",(c,),{b:[ajuste]})
    assert v.ofertas[0].pie_base and v.ofertas[0].pie_oferta
    assert C.recuperar_comparacion_archivada(v.id,u)==v
    ruta=tmp_path/"simulacion.xlsx"
    exportar_excel_dinamico(v,ruta)
    wb=load_workbook(ruta)
    try:
        assert {"Resumen","Partidas","Homogeneización","Capítulos","Materiales","Mano de obra",
                "Maquinaria","Subcontratas","Descompuestos","Parámetros económicos",
                "Datos partidas","Comprobaciones","Recursos originales"}<=set(wb.sheetnames)
        assert wb.calculation.fullCalcOnLoad and wb.calculation.calcMode=="auto"
        assert wb["Asignaciones"].sheet_state=="hidden"
        assert wb.active.title=="Inicio"
        assert wb.security.lockStructure
        assert all(ws.protection.sheet and not ws.protection.autoFilter and ws.protection.sort for ws in wb)
        assert not wb["Datos partidas"]["H4"].protection.locked
        assert not wb["Datos partidas"]["L4"].protection.locked
        assert wb["Datos partidas"]["N4"].protection.locked
        assert wb["Descompuestos"]["N4"].protection.locked
        assert wb["Resumen"]["N4"].protection.locked
        assert all(cell.protection.locked for ws in wb for row in ws for cell in row if cell.data_type=="f")
        assert any(cell.hyperlink and cell.hyperlink.location=="'Resumen'!A1"
                   and cell.hyperlink.target is None for cell in wb["Inicio"]["B"])
        assert wb["Resumen"]["A1"].hyperlink.location=="'Inicio'!A1"
        assert len(wb["Resumen"].conditional_formatting)>0
        assert len(wb["Comprobaciones"].conditional_formatting)>0
        assert wb["Resumen"]["N4"].data_type=="f"
        assert wb["Datos partidas"]["H4"].data_type=="n"
        assert wb["Datos partidas"]["N4"].data_type=="f"
        assert wb["Descompuestos"]["N4"].data_type=="f"
        assert any(c.value=="=Referencia técnica" and c.data_type=="s" for row in wb["Homogeneización"] for c in row)
        assert not wb._external_links
        assert all("#REF!" not in str(c.value) for ws in wb for row in ws for c in row if c.data_type=="f")
    finally:
        wb.close()
    assert C.comparar_proyectos(a,b,u)==c


def test_excel_dinamico_recalculo_calc(obra,tmp_path):
    from openpyxl import load_workbook
    from core.excel_comparativos import exportar_excel_dinamico
    a,b,_,u=obra
    _recursos_comparativos_prueba(a,b)
    c=C.comparar_proyectos(a,b,u)
    baja=next(f.base for f in c.filas if f.estado=="Baja")
    ajuste=C.AjusteAlcance(baja.clave,"estimar_omision","Presupuesto de contraste",D(20))
    cap=C.capturar_comparacion_vigente(a,[b],u,(c,),{b:[ajuste]})
    ruta=tmp_path/"inicial.xlsx"
    exportar_excel_dinamico(cap,ruta)
    wb=_recalcular_calc(ruta,tmp_path)
    try:
        s=wb["Resumen"]
        assert [s[x].value for x in ("D4","E4","F4","N4","O4","P4")]==[95,114,19,110,0,1]
        assert [s[x].value for x in ("R4","S4","T4")]==["OK",0,"Con estimaciones"]
        assert s["J4"].value==pytest.approx(float(c.total_base))
        assert s["K4"].value==pytest.approx(float(c.total_nuevo))
        assert all(row[2]==pytest.approx(0) for row in list(wb["Comprobaciones"].values)[3:])
        assert all(c.data_type!="e" for ws in wb for row in ws for c in row)
    finally:
        wb.close()
    wb=load_workbook(ruta)
    datos=wb["Datos partidas"]
    r=next(i for i in range(4,datos.max_row+1) if datos.cell(i,2).value==a and datos.cell(i,5).value=="01.01")
    datos.cell(r,8,11)
    acu=wb["Descompuestos"]
    r=next(i for i in range(4,acu.max_row+1) if acu.cell(i,2).value==b and acu.cell(i,4).value=="MAT-01")
    acu.cell(r,11,5)
    mod=tmp_path/"modificado.xlsx"
    wb.save(mod)
    wb.close()
    wb=_recalcular_calc(mod,tmp_path)
    try:
        s=wb["Resumen"]
        assert [s[x].value for x in ("D4","E4","F4","N4")]==[103,126,23,130]
        assert s["R4"].value=="OK"
        assert s["S4"].value>0
        assert s["T4"].value=="Con estimaciones"
        assert any(row[4]=="Modificado" for row in list(wb["Comprobaciones"].values)[3:])
        assert s["K4"].value==pytest.approx(181.43)
        controles=list(wb["Comprobaciones"].values)[3:]
        assert all(row[2]==pytest.approx(0) for row in controles if not row[1].startswith("Variación"))
        assert all(c.data_type!="e" for ws in wb for row in ws for c in row)
        assert wb["Materiales"]["H4"].value==120
    finally:
        wb.close()
    assert C.comparar_proyectos(a,b,u)==c


def test_excel_dinamico_pie_personalizado_y_omisiones_calc(obra,tmp_path):
    from core.excel_comparativos import exportar_excel_dinamico
    a,b,_,u=obra
    conn=db.get_db()
    try:
        reglas=[("GG","Fijo",0,"rubro"),("UTIL","Beneficio",10,"pct_cd"),
                ("SUB","Subtotal",0,"subtotal"),("IGV","IVA utilidad",21,"pct_util"),
                ("RET","Descuento",-5,"pct_sub")]
        for i,(codigo,nombre,pct,tipo) in enumerate(reglas):
            conn.execute("INSERT INTO pie_rubros (proyecto_id,codigo,nombre,pct,activo,orden,tipo) VALUES (?,?,?,?,1,?,?)",
                         (b,codigo,nombre,pct,i,tipo))
        conn.execute("INSERT INTO gastos_generales (proyecto_id,rubro,tipo,precio) VALUES (?,'GG','manual',7)",(b,))
        conn.commit()
    finally:
        conn.close()
    c=C.comparar_proyectos(a,b,u)
    cap=C.capturar_comparacion_vigente(a,[b],u,(c,))
    assert cap.ofertas[0].pie_oferta[0][0]=="fijo"
    ruta=tmp_path/"pie-personalizado.xlsx"
    exportar_excel_dinamico(cap,ruta)
    wb=_recalcular_calc(ruta,tmp_path)
    try:
        s=wb["Resumen"]
        assert s["K4"].value==pytest.approx(float(c.total_nuevo))
        assert s["M4"].value==90
        assert s["N4"].value in (None,"")
        assert s["O4"].value==1
        assert all(c.data_type!="e" for ws in wb for row in ws for c in row)
    finally:
        wb.close()


def test_excel_dinamico_porcentajes_encadenados_calc(obra,tmp_path):
    from openpyxl import load_workbook
    from core.excel_comparativos import exportar_excel_dinamico
    a,b,_,u=obra
    _recursos_comparativos_prueba(a,b)
    conn=db.get_db()
    try:
        partida=conn.execute("SELECT id FROM partidas WHERE proyecto_id=? AND item='01.01'",(b,)).fetchone()["id"]
        for codigo,unidad,pct in (("CI","%CI",10),("PREV","%PREV",5)):
            rid=conn.execute("INSERT INTO recursos (codigo,descripcion,tipo,unidad,precio) VALUES (?,?, 'EQ',?,0)",
                (codigo,codigo,unidad)).lastrowid
            conn.execute("INSERT INTO acu_items (partida_id,recurso_id,cantidad,precio) VALUES (?,?,?,0)",(partida,rid,pct))
        conn.execute("UPDATE partidas SET precio_unitario=10.4 WHERE id=?",(partida,))
        conn.commit()
    finally:
        conn.close()
    c=C.comparar_proyectos(a,b,u)
    cap=C.capturar_comparacion_vigente(a,[b],u,(c,))
    ruta=tmp_path/"encadenados.xlsx"
    exportar_excel_dinamico(cap,ruta)
    wb=_recalcular_calc(ruta,tmp_path)
    try:
        assert wb["Resumen"]["E4"].value==pytest.approx(float(c.pem_nuevo))
        assert all(row[2]==pytest.approx(0) for row in list(wb["Comprobaciones"].values)[3:])
    finally:
        wb.close()
    wb=load_workbook(ruta)
    acu=wb["Descompuestos"]
    r=next(i for i in range(4,acu.max_row+1) if acu.cell(i,2).value==b and acu.cell(i,4).value=="MAT-01")
    acu.cell(r,11,5)
    mod=tmp_path/"encadenados-mod.xlsx"
    wb.save(mod)
    wb.close()
    wb=_recalcular_calc(mod,tmp_path)
    try:
        assert wb["Resumen"]["E4"].value==pytest.approx(144.6)
        assert all(c.data_type!="e" for ws in wb for row in ws for c in row)
    finally:
        wb.close()


def test_excel_dinamico_cuadrilla_jornada_rendimiento_calc(obra,tmp_path):
    from openpyxl import load_workbook
    from core.excel_comparativos import exportar_excel_dinamico
    a,b,_,u=obra
    conn=db.get_db()
    try:
        conn.execute("UPDATE proyectos SET jornada_laboral=7 WHERE id=?",(b,))
        partida=conn.execute("SELECT id FROM partidas WHERE proyecto_id=? AND item='01.01'",(b,)).fetchone()["id"]
        conn.execute("UPDATE partidas SET rendimiento=14,precio_unitario=9 WHERE id=?",(partida,))
        for codigo,tipo,unidad,cuad,cant,precio in (
                ("MO01","MO","hora",2,1,6),("EQ01","EQ","día",14,1,3)):
            rid=conn.execute("INSERT INTO recursos (codigo,descripcion,tipo,unidad,precio) VALUES (?,?,?,?,?)",
                             (codigo,codigo,tipo,unidad,precio)).lastrowid
            conn.execute("INSERT INTO acu_items (partida_id,recurso_id,cuadrilla,cantidad,precio) VALUES (?,?,?,?,?)",
                         (partida,rid,cuad,cant,precio))
        conn.commit()
    finally:
        conn.close()
    c=C.comparar_proyectos(a,b,u)
    cap=C.capturar_comparacion_vigente(a,[b],u,(c,))
    assert cap.ofertas[0].jornada_oferta==7
    ruta=tmp_path/"rendimiento.xlsx"
    exportar_excel_dinamico(cap,ruta)
    wb=_recalcular_calc(ruta,tmp_path)
    try:
        assert wb["Resumen"]["E4"].value==114
        assert all(row[2]==pytest.approx(0) for row in list(wb["Comprobaciones"].values)[3:])
    finally:
        wb.close()
    wb=load_workbook(ruta)
    datos=wb["Datos partidas"]
    r=next(i for i in range(4,datos.max_row+1) if datos.cell(i,2).value==b and datos.cell(i,5).value=="01.01")
    datos.cell(r,18,28)
    jornadas=wb["Jornadas"]
    j=next(i for i in range(4,jornadas.max_row+1) if jornadas.cell(i,1).value==b)
    jornadas.cell(j,3,8)
    acu=wb["Descompuestos"]
    mo=next(i for i in range(4,acu.max_row+1) if acu.cell(i,4).value=="MO01")
    eq=next(i for i in range(4,acu.max_row+1) if acu.cell(i,4).value=="EQ01")
    acu.cell(mo,8,7)
    mod=tmp_path/"rendimiento-mod.xlsx"
    wb.save(mod)
    wb.close()
    wb=_recalcular_calc(mod,tmp_path)
    try:
        assert wb["Descompuestos"].cell(mo,25).value==2
        assert wb["Descompuestos"].cell(eq,25).value==0.5
        assert wb["Resumen"]["E4"].value==168
        assert all(row[2]==pytest.approx(0) for row in list(wb["Comprobaciones"].values)[3:]
                   if not row[1].startswith("Variación"))
        assert all(c.data_type!="e" for ws in wb for row in ws for c in row)
    finally:
        wb.close()


def test_excel_dinamico_espana_cd_ci_pem_y_regimen_calc(obra,tmp_path):
    from openpyxl import load_workbook
    from core.excel_comparativos import exportar_excel_dinamico
    a,b,_,u=obra
    _recursos_comparativos_prueba(a,b)
    conn=db.get_db()
    try:
        partida=conn.execute("SELECT id FROM partidas WHERE proyecto_id=? AND item='01.01'",(a,)).fetchone()["id"]
        rid=conn.execute("INSERT INTO recursos (codigo,descripcion,tipo,unidad,precio) VALUES ('CI-01','Indirectos','EQ','%CI',0)").lastrowid
        conn.execute("INSERT INTO acu_items (partida_id,recurso_id,cantidad,precio) VALUES (?,?,10,0)",(partida,rid))
        conn.execute("UPDATE partidas SET precio_unitario=8.8 WHERE id=?",(partida,))
        oferta=conn.execute("SELECT id FROM partidas WHERE proyecto_id=? AND item='01.01'",(b,)).fetchone()["id"]
        rid=conn.execute("INSERT INTO recursos (codigo,descripcion,tipo,unidad,precio) VALUES ('MO-01','Oficial','MO','hora',3)").lastrowid
        conn.execute("INSERT INTO acu_items (partida_id,recurso_id,cantidad,precio) VALUES (?,?,1,3)",(oferta,rid))
        conn.execute("UPDATE partidas SET precio_unitario=12 WHERE id=?",(oferta,))
        conn.commit()
    finally:
        conn.close()
    c=C.comparar_proyectos(a,b,u)
    cap=C.capturar_comparacion_vigente(a,[b],u,(c,))
    ruta=tmp_path/"espana-inicial.xlsx"
    exportar_excel_dinamico(cap,ruta)
    wb=_recalcular_calc(ruta,tmp_path)
    try:
        f=wb["España - presupuesto"]
        assert f["D4"].value=="Sin definir"
        assert f["M4"].value==103
        assert f["Q4"].value==2
        assert f["R4"].value in (None,"")
        assert f["AG4"].value in (None,"")
        assert all(c.data_type!="e" for ws in wb for row in ws for c in row)
    finally:
        wb.close()
    wb=load_workbook(ruta)
    f=wb["España - presupuesto"]
    for k,v in {"D4":"Pública art. 131","E4":"PCAP y régimen estatal", "F4":10,
                "G4":"Anexo justificación de indirectos","K4":"Tipo general aplicable",
                "L4":"Sí","AC4":"Estudio de mercado","AD4":"Anexo salarial","AE4":"Proyecto de obra",
                "D5":"Privada","H5":9,"I5":4,"K5":"Fiscalidad aplicable"}.items():
        f[k]=v
    clas=wb["España - costes"]
    for r in range(4,clas.max_row+1):
        if clas.cell(r,4).value=="CI-01":
            clas.cell(r,8,"Indirecto")
            clas.cell(r,10,"Anexo CI")
        if clas.cell(r,3).value=="01.02" and clas.cell(r,1).value==a:
            clas.cell(r,8,"Directo")
            clas.cell(r,10,"Precio documentado sin descomposición")
        if clas.cell(r,3).value=="01.03" and clas.cell(r,1).value==b:
            clas.cell(r,8,"Directo")
            clas.cell(r,10,"Precio documentado")
    ci=wb["España - indirectos"]
    for r in range(4,ci.max_row+1):
        if ci.cell(r,1).value==a and ci.cell(r,3).value=="01.02":
            ci.cell(r,16,"Partida propia")
            ci.cell(r,17,"Anexo: gasto indirecto valorado en partida propia; supuesto de prueba")
    mo=wb["España - mano de obra"]
    assert mo["C4"].value=="MO-01"
    mo["G4"]="Convenio de prueba"
    mo["H4"]="Oficial"
    mo["J4"]=4
    mo["K4"]="Coste horario comparable de prueba"
    mod=tmp_path/"espana-clasificada.xlsx"
    wb.save(mod)
    wb.close()
    wb=_recalcular_calc(mod,tmp_path)
    try:
        f=wb["España - presupuesto"]
        assert [f[x].value for x in ("M4","N4","O4","P4","Q4","R4")]==[103,95,8,0,0,103]
        assert [f[x].value for x in ("S4","T4","U4","V4","W4","AG4")]==pytest.approx(
            [13.39,6.18,122.57,25.74,148.31,148.31])
        assert f["AA4"].value=="Contraste CI OK"
        assert f["AB4"].value=="Contraste porcentajes OK"
        assert f["Y4"].value==pytest.approx(0)
        assert f["AB5"].value=="No aplicado automáticamente"
        assert f["AG5"].value in (None,"")
        assert wb["España - mano de obra"]["L4"].value==-1
        assert wb["España - mano de obra"]["M4"].value=="Revisar: inferior a referencia"
        assert all(c.data_type!="e" for ws in wb for row in ws for c in row)
    finally:
        wb.close()


def test_catalogo_minimos_construccion():
    from core.salarios_espana import minimos_construccion
    filas=minimos_construccion()
    assert len(filas)==55 and len({f[0] for f in filas})==55
    por_id={f[0]:f for f in filas}
    assert por_id["2026-XII"][4]==D("20298.22")
    assert por_id["2026-II"][4]==D("23556.82")
    assert por_id["2022-XII"][4]==D("17919.57")
    assert all(f[1]=="99005585011900" and "BOE-A-2025-25234" in f[6] for f in filas)
    assert "2027-XII" not in por_id


def test_excel_dinamico_coste_salarial_anual_calc(obra,tmp_path):
    from openpyxl import load_workbook
    from core.excel_comparativos import exportar_excel_dinamico
    a,b,_,u=obra
    conn=db.get_db()
    try:
        partida=conn.execute("SELECT id FROM partidas WHERE proyecto_id=? AND item='01.01'",(b,)).fetchone()["id"]
        rid=conn.execute("INSERT INTO recursos (codigo,descripcion,tipo,unidad,precio) VALUES ('MO-01','Oficial','MO','hora',18)").lastrowid
        conn.execute("INSERT INTO acu_items (partida_id,recurso_id,cantidad,precio) VALUES (?,?,0.5,18)",(partida,rid))
        conn.commit()
    finally:
        conn.close()
    c=C.comparar_proyectos(a,b,u)
    cap=C.capturar_comparacion_vigente(a,[b],u,(c,))
    ruta=tmp_path/"salarios.xlsx"
    exportar_excel_dinamico(cap,ruta)
    wb=load_workbook(ruta)
    try:
        ws=wb["España - coste horario"]
        # Importes y referencias inventados SOLO como caso matemático,
        # no como tablas oficiales ni tipos legales de cotización.
        for k,v in {"D4":"Provincia de prueba","E4":"Convenio de prueba","F4":"Nivel XII",
                    "G4":2026,"H4":"Tabla territorial de prueba","I4":"2026-XII",
                    "J4":21000,"K4":1000,"O4":6000,"P4":300,"Q4":200,
                    "R4":"Cálculo empresarial de prueba","S4":1736,"V4":"Sí"}.items():
            ws[k]=v
        wb["España - mano de obra"]["N4"]="Anual"
        mod=tmp_path/"salarios-documentados.xlsx"
        wb.save(mod)
    finally:
        wb.close()
    wb=_recalcular_calc(mod,tmp_path)
    try:
        ws=wb["España - coste horario"]
        assert ws["L4"].value==22000
        assert ws["M4"].value==pytest.approx(20298.22)
        assert ws["T4"].value==28500
        assert ws["U4"].value==pytest.approx(28500/1736)
        assert ws["W4"].value=="Referencia documentada"
        assert wb["España - mano de obra"]["L4"].value==pytest.approx(18-28500/1736)
        assert all(c.data_type!="e" for ws in wb for row in ws for c in row)
    finally:
        wb.close()
    wb=load_workbook(mod)
    try:
        wb["España - coste horario"]["G4"]=2027
        invalido=tmp_path/"salarios-no-vigentes.xlsx"
        wb.save(invalido)
    finally:
        wb.close()
    wb=_recalcular_calc(invalido,tmp_path)
    try:
        assert wb["España - coste horario"]["W4"].value=="Pendiente / revisar"
        assert wb["España - mano de obra"]["M4"].value=="Pendiente"
        assert wb["España - presupuesto"]["AI5"].value==1
    finally:
        wb.close()


def test_excel_dinamico_landaben_resumen_oficial(obra,tmp_path):
    """Caso de contraste del resumen publicado, no importación íntegra del BC3.
    Gobierno de Navarra, documento 4, diciembre 2024, apdos. 4.3.3 y 4.3.4.
    Expediente 8388_0005-CP01-2025-000024.
    """
    from core.excel_comparativos import exportar_excel_dinamico
    from openpyxl import load_workbook
    a,b,_,u=obra
    capitulos=(
        ("01","Movimiento de tierras","541711.90"),
        ("02","Drenaje","137418.18"),
        ("03","Estructuras","4005888.50"),
        ("06","Actuaciones preventivas y correctoras","238640.26"),
        ("08","Reposición de servicios afectados","385139.96"),
        ("09","Reposición de servidumbres","436071.13"),
        ("10","Obras complementarias","159312.58"),
        ("11","Seguridad y salud","54898.93"),
    )
    conn=db.get_db()
    try:
        conn.execute("DELETE FROM partidas WHERE proyecto_id IN (?,?)",(a,b))
        for pid,nombre in ((a,"Landaben: resumen oficial"),(b,"Landaben: escenario sin modificaciones")):
            conn.execute("UPDATE proyectos SET nombre=?,gf_pct=10,utilidad_pct=6,igv_pct=21 WHERE id=?",(nombre,pid))
            for cod,desc,valor in capitulos:
                conn.execute("INSERT INTO partidas (proyecto_id,item,descripcion,nivel,es_titulo) VALUES (?,?,?,1,1)",(pid,cod,desc))
                conn.execute("INSERT INTO partidas (proyecto_id,item,descripcion,unidad,metrado,precio_unitario,nivel,es_titulo) VALUES (?,?,?,'ud',1,?,2,0)",
                             (pid,cod+".01","Agregado de capítulo (no partida real)",float(D(valor))))
        conn.commit()
    finally:
        conn.close()
    c=C.comparar_proyectos(a,b,u)
    assert c.pem_base==c.pem_nuevo==D("5959081.44")
    assert c.total_base==c.total_nuevo==D("8364166.71")
    cap=C.capturar_comparacion_vigente(a,[b],u,(c,))
    ruta=tmp_path/"landaben-resumen.xlsx"
    exportar_excel_dinamico(cap,ruta)
    wb=load_workbook(ruta)
    try:
        f=wb["España - presupuesto"]
        f["D4"]="Pública otro régimen"
        f["E4"]="Expediente foral 8388_0005-CP01-2025-000024; verificar régimen aplicable"
        assert f["H4"].value==10
        assert f["I4"].value==6
        assert f["J4"].value==21
        wb.save(ruta)
    finally:
        wb.close()
    wb=_recalcular_calc(ruta,tmp_path)
    try:
        s=wb["Resumen"]
        assert [s[x].value for x in ("D4","E4","F4","J4","K4","L4")]==pytest.approx(
            [5959081.44,5959081.44,0,8364166.71,8364166.71,0])
        f=wb["España - presupuesto"]
        assert f["AB4"].value=="No aplicado automáticamente"
        assert f["R4"].value in (None,"") # No inventar desglose de CD/CI.
        assert f["AG4"].value in (None,"")
        assert all(row[2]==pytest.approx(0) for row in list(wb["Comprobaciones"].values)[3:])
        assert all(c.data_type!="e" for ws in wb for row in ws for c in row)
    finally:
        wb.close()


def test_excel_dinamico_landaben_bc3_integro(obra,tmp_path,monkeypatch):
    """Prueba optativa con el fichero original, sin descargar datos en cada CI."""
    import os
    from pathlib import Path
    from core.bc3_importer import leer_bc3, guardar_presupuesto_bc3
    from core.excel_comparativos import exportar_excel_dinamico
    origen=os.environ.get("LANDABEN_BC3")
    if not origen:
        pytest.skip("Indicar LANDABEN_BC3 con el archivo oficial PC-1 PRESUPUESTO_rev 2.bc3")
    ruta=Path(origen)
    assert ruta.is_file(), "No se encuentra el BC3 oficial"
    # Reproducir la precisión declarada en el fichero, sin modificar la
    # configuración persistente ni el importe de contraste independiente.
    meta=leer_bc3(str(ruta))
    dm=meta["decimales_medicion"]
    assert dm==3, "Precisión distinta de la del BC3 oficial contrastado."
    monkeypatch.setattr(db,"_DECIMALES_METRADO",dm)
    _,_,_,u=obra
    a,_,_=guardar_presupuesto_bc3(str(ruta))
    b,_,_=guardar_presupuesto_bc3(str(ruta))
    assert a!=b
    conn=db.get_db()
    try:
        n=conn.execute("SELECT COUNT(*) FROM partidas WHERE proyecto_id=? AND es_titulo=0",(a,)).fetchone()[0]
        assert n>=100, "El fichero no contiene un presupuesto suficientemente detallado"
        # El pie de la licitación se toma del documento oficial, no de los
        # valores por defecto del importador. Se comprueba aparte el PEM.
        for pid in (a,b):
            conn.execute("DELETE FROM pie_rubros WHERE proyecto_id=?",(pid,))
            conn.execute("UPDATE proyectos SET moneda='Euros',gf_pct=10,utilidad_pct=6,igv_pct=21 WHERE id=?",(pid,))
        conn.commit()
    finally:
        conn.close()
    c=C.comparar_proyectos(a,b,u)
    assert c.pem_base==c.pem_nuevo==D("5959081.44")
    assert c.total_base==c.total_nuevo==D("8364166.71")
    assert c.diferencia==0
    oficiales={"01":D("541711.90"),"02":D("137418.18"),"03":D("4005888.50"),
               "06":D("238640.26"),"08":D("385139.96"),"09":D("436071.13"),
               "10":D("159312.58"),"11":D("54898.93")}
    capitulos={}
    for f in c.filas:
        k=f.base.codigo.split(".")[0]
        capitulos[k]=capitulos.get(k,D(0))+f.base.importe
    assert capitulos==oficiales
    cap=C.capturar_comparacion_vigente(a,[b],u,(c,))
    destino=tmp_path/"landaben-integro.xlsx"
    exportar_excel_dinamico(cap,destino)
    wb=_recalcular_calc(destino,tmp_path)
    try:
        assert wb["Resumen"]["D4"].value==pytest.approx(5959081.44)
        assert wb["Resumen"]["E4"].value==pytest.approx(5959081.44)
        assert wb["Resumen"]["J4"].value==pytest.approx(8364166.71)
        assert wb["Resumen"]["K4"].value==pytest.approx(8364166.71)
        assert all(row[2]==pytest.approx(0) for row in list(wb["Comprobaciones"].values)[3:])
        assert all(c.data_type!="e" for ws in wb for row in ws for c in row)
    finally:
        wb.close()


def test_excel_dinamico_alicante_bc3_integro(obra,tmp_path,monkeypatch):
    """Exp. municipal 45/19. Contraste estricto frente al PDF firmado de junio 2016.
    Dos copias del BC3 y una oferta de ensayo, no ofertas reales.
    """
    import os,hashlib
    from pathlib import Path
    from openpyxl import load_workbook
    from core.bc3_importer import leer_bc3, guardar_presupuesto_bc3
    from core.excel_comparativos import exportar_excel_dinamico
    origen=os.environ.get("ALICANTE_BC3")
    if not origen:
        pytest.skip("Indicar ALICANTE_BC3 con el ZIP/BC3 original de la licitación 45/19")
    ruta=Path(origen)
    assert ruta.is_file()
    print("SHA256 del fichero de entrada:",hashlib.sha256(ruta.read_bytes()).hexdigest())
    meta=leer_bc3(str(ruta))
    dm=meta["decimales_medicion"]
    assert isinstance(dm,int) and 0<=dm<=6
    monkeypatch.setattr(db,"_DECIMALES_METRADO",dm)
    _,_,_,u=obra
    a,ra,ia=guardar_presupuesto_bc3(str(ruta))
    b,rb,ib=guardar_presupuesto_bc3(str(ruta))
    print("Importación A:",ra)
    print("Importación B:",rb)
    conn=db.get_db()
    try:
        # Se reproduce el pie oficial sin alterar mediciones ni precios importados.
        for pid in (a,b):
            conn.execute("DELETE FROM pie_rubros WHERE proyecto_id=?",(pid,))
            conn.execute("UPDATE proyectos SET moneda='Euros',gf_pct=13,utilidad_pct=6,igv_pct=21 WHERE id=?",(pid,))
        n=conn.execute("SELECT COUNT(*) FROM partidas WHERE proyecto_id=? AND es_titulo=0",(a,)).fetchone()[0]
        n_acu=conn.execute("SELECT COUNT(*) FROM acu_items ai JOIN partidas p ON p.id=ai.partida_id WHERE p.proyecto_id=?",(a,)).fetchone()[0]
        assert n>=50 and n_acu>=100, (n,n_acu)
        conn.commit()
    finally:
        conn.close()
    c=C.comparar_proyectos(a,b,u)
    print("Mediciones:",dm,"Partidas:",n,"Líneas ACU:",n_acu,
          "PEM importado:",c.pem_base,"PEM oficial: 697444.60",
          "Desviación:",c.pem_base-D("697444.60"),
          "PBL importado:",c.total_base,"PBL oficial: 1004250.49")
    # Primero verificar identidad y recálculo del dato importado; después
    # contrastar el PDF firmado. Así una discrepancia documental no oculta
    # un problema del motor de simulación.
    assert c.pem_base==c.pem_nuevo and c.total_base==c.total_nuevo and c.diferencia==0
    cap=C.capturar_comparacion_vigente(a,[b],u,(c,))
    destino=tmp_path/"alicante-bc3.xlsx"
    exportar_excel_dinamico(cap,destino)
    wb=_recalcular_calc(destino,tmp_path)
    try:
        s=wb["Resumen"]
        assert [s[x].value for x in ("D4","E4","F4","J4","K4","L4")]==pytest.approx(
            [float(c.pem_base),float(c.pem_base),0,float(c.total_base),float(c.total_base),0], rel=0, abs=0.0049)
        assert all(row[2]==pytest.approx(0) for row in list(wb["Comprobaciones"].values)[3:])
        assert all(c.data_type!="e" for ws in wb for row in ws for c in row)
    finally:
        wb.close()
    # Cambiar una medición en la copia ofertada. El resultado esperado
    # se obtiene del núcleo, no de la fórmula de Excel.
    conn=db.get_db()
    try:
        elegible=next(f.nueva for f in c.filas if f.nueva and f.nueva.principal
                      and f.nueva.precio>0 and f.nueva.medicion>0)
        p=conn.execute("SELECT id,item,metrado FROM partidas WHERE proyecto_id=? AND es_titulo=0 AND sub_presupuesto_id IS NULL AND item=?",
                       (b,elegible.codigo)).fetchone()
        assert p is not None
        nueva=p["metrado"]+1
        conn.execute("UPDATE partidas SET metrado=? WHERE id=?",(nueva,p["id"]))
        conn.commit()
    finally:
        conn.close()
    mod=C.comparar_proyectos(a,b,u)
    wb=load_workbook(destino)
    try:
        datos=wb["Datos partidas"]
        filas=[r for r in range(4,datos.max_row+1)
               if datos.cell(r,2).value==b and datos.cell(r,5).value==p["item"]]
        assert len(filas)==1
        datos.cell(filas[0],8,nueva)
        destino2=tmp_path/"alicante-modificado.xlsx"
        wb.save(destino2)
    finally:
        wb.close()
    wb=_recalcular_calc(destino2,tmp_path)
    try:
        s=wb["Resumen"]
        assert s["D4"].value==pytest.approx(float(c.pem_base),rel=0,abs=0.0049)
        assert s["E4"].value==pytest.approx(float(mod.pem_nuevo),rel=0,abs=0.0049)
        assert s["K4"].value==pytest.approx(float(mod.total_nuevo),rel=0,abs=0.0049)
        assert all(row[2]==pytest.approx(0) for row in list(wb["Comprobaciones"].values)[3:]
                   if not row[1].startswith("Variación"))
        assert all(c.data_type!="e" for ws in wb for row in ws for c in row)
    finally:
        wb.close()
    assert c.pem_base==D("697444.60"),"El BC3 importado no concilia con el PEM firmado"
    assert c.total_base==D("1004250.49"),"El pie importado no concilia con el PBL firmado"


def test_excel_dinamico_alicante_multiple_archivo(obra,tmp_path,monkeypatch):
    """Prueba de integración: 3 copias del BC3, dos escenarios ficticios,
    archivo inmutable, informe estático y simulación multi-oferta."""
    import os,shutil,json
    from pathlib import Path
    from openpyxl import load_workbook
    from PySide6.QtWidgets import QApplication
    from core.bc3_importer import leer_bc3,guardar_presupuesto_bc3
    from core.excel_comparativos import exportar_excel_dinamico
    from core.reportes_comparativos import exportar_comparacion
    origen=os.environ.get("ALICANTE_BC3")
    if not origen:
        pytest.skip("Indicar ALICANTE_BC3 con el fichero oficial")
    import pypdfium2 as pdfium
    app=QApplication.instance() or QApplication([])
    monkeypatch.setattr(db,"_DECIMALES_METRADO",leer_bc3(origen)["decimales_medicion"])
    _,_,_,u=obra
    a,b,c=(guardar_presupuesto_bc3(origen)[0] for _ in range(3))
    nombres=("Alicante — referencia","Escenario A — medición","Escenario B — precio")
    conn=db.get_db()
    try:
        for pid,nombre in zip((a,b,c),nombres):
            conn.execute("DELETE FROM pie_rubros WHERE proyecto_id=?",(pid,))
            conn.execute("UPDATE proyectos SET nombre=?,moneda='Euros',gf_pct=13,utilidad_pct=6,igv_pct=21 WHERE id=?",(nombre,pid))
        conn.commit()
    finally:
        conn.close()
    original=C.comparar_proyectos(a,b,u)
    assert original.pem_base==D("697444.60")
    elegibles=[f.base for f in original.filas if f.base and f.base.principal and
               f.base.precio>0 and f.base.medicion>0]
    assert len(elegibles)>=2
    p,q=elegibles[:2]
    conn=db.get_db()
    try:
        for pid,col,valor,partida in ((b,"metrado",p.medicion+D(1),p),
                                      (c,"precio_unitario",q.precio+D("0.25"),q)):
            assert col in ("metrado","precio_unitario")
            cur=conn.execute(f"UPDATE partidas SET {col}=? WHERE proyecto_id=? AND item=? AND sub_presupuesto_id IS NULL AND es_titulo=0",
                             (float(valor),pid,partida.codigo))
            assert cur.rowcount==1
        conn.commit()
    finally:
        conn.close()
    matriz=C.comparar_ofertas(a,[b,c],u)
    cps=tuple(o.comparacion for o in matriz.ofertas)
    assert cps==tuple(C.comparar_proyectos(a,pid,u) for pid in (b,c))
    assert all(x.pem_base==D("697444.60") and x.diferencia>0 for x in cps)
    archivo=C.guardar_comparacion_archivada(a,[b,c],u,"Alicante — contraste integrado",cps)
    assert archivo.version==1
    conn=db.get_db()
    try:
        conn.execute("UPDATE proyectos SET nombre='Referencia modificada después de archivar' WHERE id=?",(a,))
        cur=conn.execute("UPDATE partidas SET metrado=? WHERE proyecto_id=? AND item=? AND sub_presupuesto_id IS NULL AND es_titulo=0",
                         (float(p.medicion+D(2)),a,p.codigo))
        assert cur.rowcount==1
        conn.commit()
    finally:
        conn.close()
    nuevos=tuple(C.comparar_proyectos(a,pid,u) for pid in (b,c))
    recuperado=C.recuperar_comparacion_archivada(archivo.id,u)
    assert recuperado==archivo
    with pytest.raises(C.ComparacionInvalida,match="cambiado"):
        C.capturar_comparacion_vigente(a,[b,c],u,cps)
    salida=tmp_path/"informes"
    salida.mkdir()
    dinamico=salida/"Alicante-simulacion-archivada.xlsx"
    exportar_excel_dinamico(recuperado,dinamico)
    def comprobar(wb,esperados):
        s=wb["Resumen"]
        for r,cp in enumerate(esperados,4):
            assert [s.cell(r,j).value for j in (4,5,6,10,11,12)]==pytest.approx(
                [float(cp.pem_base),float(cp.pem_nuevo),float(cp.diferencia),
                 float(cp.total_base),float(cp.total_nuevo),float(cp.diferencia_total)],rel=0,abs=0.0049)
        assert all(row[2]==pytest.approx(0,rel=0,abs=0.0049)
                   for row in list(wb["Comprobaciones"].values)[3:]
                   if not row[1].startswith("Variación"))
        assert all(cel.data_type!="e" for ws in wb for row in ws for cel in row)
    wb=_recalcular_calc(dinamico,tmp_path)
    try:
        comprobar(wb,cps)
    finally:
        wb.close()
    wb=load_workbook(dinamico)
    try:
        datos=wb["Datos partidas"]
        filas=[r for r in range(4,datos.max_row+1)
               if datos.cell(r,2).value==a and datos.cell(r,5).value==p.codigo]
        assert len(filas)==1
        datos.cell(filas[0],8,float(p.medicion+D(2)))
        escenario=salida/"Alicante-base-modificada.xlsx"
        wb.save(escenario)
    finally:
        wb.close()
    wb=_recalcular_calc(escenario,tmp_path)
    try:
        comprobar(wb,nuevos)
    finally:
        wb.close()
    # Exportar informes completos de la versión conservada, no del vivo.
    pdf=salida/"Alicante-informe-completo.pdf"
    estatico=salida/"Alicante-informe-completo.xlsx"
    breve=salida/"Alicante-diferencias.pdf"
    breve_xlsx=salida/"Alicante-diferencias.xlsx"
    exportar_comparacion(recuperado,pdf,"completo")
    exportar_comparacion(recuperado,estatico,"completo")
    exportar_comparacion(recuperado,breve,"diferencias")
    exportar_comparacion(recuperado,breve_xlsx,"diferencias")
    wb=load_workbook(estatico,read_only=True)
    try:
        valores=[cel.value for row in wb.active for cel in row if cel.value is not None]
        assert nombres[0] in valores and "Referencia modificada después de archivar" not in valores
        assert all(cel.data_type!="f" for row in wb.active for cel in row)
    finally:
        wb.close()
    doc=pdfium.PdfDocument(str(pdf))
    try:
        paginas=len(doc)
        assert paginas>1
        texto=[]
        for i in range(paginas):
            pagina=doc[i]
            try:
                assert pagina.get_width()>pagina.get_height()
                tp=pagina.get_textpage()
                try:
                    t=tp.get_text_range()
                    assert t.strip(),f"Página vacía: {i+1}"
                    texto.append(t)
                finally:
                    tp.close()
                if i in (0,paginas//2,paginas-1):
                    bitmap=pagina.render(scale=1.2)
                    try:
                        bitmap.to_pil().save(salida/f"PDF-pagina-{i+1:04}.png")
                    finally:
                        bitmap.close()
            finally:
                pagina.close()
        assert "Referencia modificada después de archivar" not in "\n".join(texto)
    finally:
        doc.close()
    compacto=pdfium.PdfDocument(str(breve))
    try:
        paginas_breve=len(compacto)
        assert 1<paginas_breve<paginas/3,(paginas_breve,paginas)
        for i in range(paginas_breve):
            pagina=compacto[i]
            try:
                tp=pagina.get_textpage()
                try:
                    assert tp.get_text_range().strip()
                finally:
                    tp.close()
                if i in (0,paginas_breve//2,paginas_breve-1):
                    bitmap=pagina.render(scale=1.2)
                    try:
                        bitmap.to_pil().save(salida/f"Diferencias-pagina-{i+1:04}.png")
                    finally:
                        bitmap.close()
            finally:
                pagina.close()
    finally:
        compacto.close()
    wb=load_workbook(breve_xlsx,read_only=True)
    try:
        valores=[cel.value for row in wb.active for cel in row if cel.value is not None]
        assert nombres[0] in valores
        assert "Referencia modificada después de archivar" not in valores
        assert any("Filas sin cambio ni alerta omitidas:" in str(x) for x in valores)
        assert all(cel.data_type!="f" for row in wb.active for cel in row)
    finally:
        wb.close()
    evidencia={"partidas_referencia":len(original.filas),"paginas_pdf":paginas,
               "paginas_diferencias":paginas_breve,
               "comparacion_archivada":[{"nombre":x.nombre_nuevo,"pem":str(x.pem_nuevo),
               "total":str(x.total_nuevo),"diferencia":str(x.diferencia)} for x in cps],
               "base_modificada":[{"nombre":x.nombre_nuevo,"pem_base":str(x.pem_base),
               "diferencia":str(x.diferencia)} for x in nuevos],
               "naturaleza":"Escenarios ficticios sobre el BC3 oficial; no ofertas reales."}
    (salida/"contraste-multiple.json").write_text(json.dumps(evidencia,ensure_ascii=False,indent=2),encoding="utf-8")
    print("Contraste múltiple:",json.dumps(evidencia,ensure_ascii=False))
    if os.environ.get("COMPARATIVOS_EVIDENCIA"):
        shutil.copytree(salida,Path(os.environ["COMPARATIVOS_EVIDENCIA"])/"informes-multiples",dirs_exist_ok=True)


def test_informe_diferencias_conserva_alertas_sin_variacion(obra,tmp_path):
    from PySide6.QtWidgets import QApplication
    from openpyxl import load_workbook
    from core import reportes_comparativos as R
    app=QApplication.instance() or QApplication([])
    a,b,_,u=obra
    conn=db.get_db()
    try:
        conn.execute("UPDATE partidas SET metrado=20,precio_unitario=4 WHERE proyecto_id=? AND item='01.01'",(b,))
        conn.execute("UPDATE partidas SET precio_unitario=0 WHERE proyecto_id=? AND item='01.03'",(b,))
        for pid,cod,desc,med,pu in (
            (b,"01.02","Equipo",1,15),(a,"01.04","Omisión a cero",1,0),
            (a,"01.05","Descripción inicial",1,0),(b,"01.05","Descripción discrepante",1,0),
            (a,"01.06","Unidad sin cambios",1,0),(b,"01.06","Unidad sin cambios",1,0)):
            conn.execute("INSERT INTO partidas (proyecto_id,item,descripcion,unidad,metrado,precio_unitario,nivel,es_titulo) VALUES (?,?,?,'ud',?,?,2,0)",
                         (pid,cod,desc,med,pu))
        conn.execute("UPDATE proyectos SET gf_pct=10 WHERE id=?",(b,))
        conn.commit()
    finally:
        conn.close()
    c=C.comparar_proyectos(a,b,u)
    assert c.diferencia==0
    assert c.diferencia_total!=0
    assert any(f.estado=="Modificada" and f.importe==0 and f.efecto_medicion and f.efecto_precio for f in c.filas)
    cap=C.capturar_comparacion_vigente(a,[b],u,(c,))
    ruta=tmp_path/"diferencias.xlsx"
    R.exportar_comparacion(cap,ruta,"diferencias")
    wb=load_workbook(ruta,read_only=True)
    try:
        valores=[cel.value for row in wb.active for cel in row if cel.value is not None]
        assert "Omisión a cero" in valores
        assert "Descripción discrepante" in valores
        assert "Descripción inicial" in valores
        assert "Modificada" in valores
        assert "Alta" in valores and "Baja" in valores
        assert "Diferencias en reglas del pie de presupuesto" in valores
        assert "Unidad sin cambios" not in valores
        assert not any(isinstance(v,str) and v.endswith("01.06") for v in valores)
        assert any("Filas sin cambio ni alerta omitidas:" in str(v) for v in valores)
    finally:
        wb.close()


def test_estadistica_ofertas_cobertura_y_cero(obra,tmp_path):
    from core.estadistica_ofertas import analizar_ofertas, describir
    from core import reportes_comparativos as R
    from openpyxl import load_workbook
    a,b,_,u=obra
    c=_tercera_oferta(b)
    cb,cc=(C.comparar_proyectos(a,x,u) for x in (b,c))
    baja=next(f.base for f in cb.filas if f.estado=="Baja")
    ajuste=C.AjusteAlcance(baja.clave,"estimar_omision","Estimación",D(1))
    cap=C.capturar_comparacion_vigente(a,[b,c],u,(cb,cc),{b:[ajuste]})
    s=analizar_ofertas(cap)
    assert s["series"][0][1]==describir((D(114),D(24)))
    assert s["series"][0][1].media==69
    assert s["series"][0][1].desviacion==45
    assert s["series"][2][1]==describir((D(16),))
    assert s["excluidas"]==((b,"Estimaciones"),)
    assert s["minimo"]==16 and s["faltan"]==0
    assert [x[1].minimo for x in s["detalle"]]==[0,16]
    assert describir(()).media is None
    assert describir((D(0),)).desviacion==0
    incompleta=C.capturar_comparacion_vigente(a,[b],u,(cb,))
    assert analizar_ofertas(incompleta)["minimo"] is None
    for ext in ("pdf","xlsx"):
        ruta=tmp_path/("estadistica."+ext)
        R.exportar_comparacion(cap,ruta,"estadistica")
        assert ruta.stat().st_size>1000
        if ext=="xlsx":
            wb=load_workbook(ruta)
            assert any(row[:2]==("Mínimo teórico completo",16) for row in wb.active.values)
            wb.close()
    assert C.comparar_proyectos(a,b,u)==cb


def test_estadistica_excel_dinamico_calc(obra,tmp_path):
    from core.excel_comparativos import exportar_excel_dinamico
    from openpyxl import load_workbook
    a,b,_,u=obra
    c=_tercera_oferta(b)
    cb,cc=(C.comparar_proyectos(a,x,u) for x in (b,c))
    baja=next(f.base for f in cb.filas if f.estado=="Baja")
    ajuste=C.AjusteAlcance(baja.clave,"estimar_omision","Estimación",D(1))
    cap=C.capturar_comparacion_vigente(a,[b,c],u,(cb,cc),{b:[ajuste]})
    ruta=tmp_path/"estadistica-dinamica.xlsx"
    exportar_excel_dinamico(cap,ruta)
    wb=_recalcular_calc(ruta,tmp_path)
    try:
        s=wb["Estadística ofertas"]
        assert [s.cell(4,j).value for j in range(2,7)]==[2,24,114,69,45]
        assert [s.cell(8,j).value for j in range(2,7)]==[1,16,16,16,0]
        assert [s[x].value for x in ("B10","B11","B12")]==[1,0,16]
        assert all(cell.data_type!="e" for ws in wb for row in ws for cell in row)
    finally:
        wb.close()
    wb=load_workbook(ruta)
    datos=wb["Datos partidas"]
    fila=next(j for j in range(4,datos.max_row+1)
              if datos.cell(j,2).value==c and datos.cell(j,5).value=="01.02")
    datos.cell(fila,12,30)
    mod=tmp_path/"estadistica-modificada.xlsx"
    wb.save(mod)
    wb.close()
    wb=_recalcular_calc(mod,tmp_path)
    try:
        s=wb["Estadística ofertas"]
        assert s["B12"].value==30
        assert s["C8"].value==30
        assert all(cell.data_type!="e" for ws in wb for row in ws for cell in row)
    finally:
        wb.close()


def test_finanzas_ofertas_calendario_explicito(obra,tmp_path):
    from datetime import date,timedelta
    from core.finanzas_ofertas import Pago,Escenario,analizar_finanzas
    from core.reportes_financieros import exportar_financiero
    from openpyxl import load_workbook
    import pypdfium2 as pdfium
    a,b,_,u=obra
    c=C.comparar_proyectos(a,b,u)
    cap=C.capturar_comparacion_vigente(a,[b],u,(c,))
    inicio=date(2026,1,1)
    total=c.total_nuevo
    pagos=(Pago(inicio+timedelta(days=365),total,"Liquidación contractual"),
           Pago(inicio,D("11.00"),"Comisión documentada",True))
    escenarios=(Escenario(b,pagos),)
    r=analizar_finanzas(cap,escenarios,inicio,D(".10"))[0]
    assert r.total_oferta==total
    assert r.adicionales==D(11)
    assert r.total_nominal==total+D(11)
    assert r.valor_actual==(total/D("1.10")+D(11)).quantize(D(".01"))
    assert r.diferencia_temporal==r.total_nominal-r.valor_actual
    assert r.desembolso_maximo_diario==total
    assert r.pagos[0][1]==0 and r.pagos[1][1]==365
    assert analizar_finanzas(cap,escenarios,inicio,D(0))[0].valor_actual==r.total_nominal
    assert analizar_finanzas(cap,escenarios,inicio,D("-.10"))[0].valor_actual>r.total_nominal
    for ext in ("pdf","xlsx"):
        ruta=tmp_path/("financiero."+ext)
        exportar_financiero(cap,escenarios,inicio,D(".10"),ruta)
        assert ruta.stat().st_size>100
        if ext=="pdf":
            pdf=pdfium.PdfDocument(str(ruta))
            try:
                texto=" ".join(pdf[i].get_textpage().get_text_range() for i in range(len(pdf)))
                assert "Comisión documentada" in texto and "Valor actual" in texto
            finally:
                pdf.close()
        else:
            wb=load_workbook(ruta,data_only=True)
            try:
                vals=[x for ws in wb for row in ws.values for x in row]
                assert "Comisión documentada" in vals
                assert float(r.valor_actual) in vals
            finally:
                wb.close()
    assert C.comparar_proyectos(a,b,u)==c


def test_finanzas_rechaza_calendarios_incompletos_y_parametros(obra):
    from datetime import date,timedelta
    from core.finanzas_ofertas import Pago,Escenario,analizar_finanzas
    a,b,_,u=obra
    c=C.comparar_proyectos(a,b,u)
    cap=C.capturar_comparacion_vigente(a,[b],u,(c,))
    inicio=date(2026,1,1)
    total=c.total_nuevo
    correcto=Escenario(b,(Pago(inicio,total,"Pago"),))
    for escenarios in (
        (), (correcto,correcto),
        (Escenario(a,correcto.pagos),),
        (Escenario(b,(Pago(inicio,total+D(".01"),"Descuadre"),)),),
        (Escenario(b,(Pago(inicio-timedelta(days=1),total,"Anterior"),)),),
        (Escenario(b,(Pago(inicio,total,""),)),),
        (Escenario(b,(Pago(inicio,total+D(".001"),"Precisión"),)),),
        (Escenario(b,(Pago(inicio,total,"Solo extras",True),)),),
        (Escenario(b,(Pago(inicio,D("NaN"),"Inválido"),)),),
    ):
        with pytest.raises(C.ComparacionInvalida):
            analizar_finanzas(cap,escenarios,inicio,D(".05"))
    for tasa in (D("-1"),D("NaN"),.05,D("11")):
        with pytest.raises(C.ComparacionInvalida):
            analizar_finanzas(cap,(correcto,),inicio,tasa)


def test_archivo_financiero_ofertas_versiones_y_permisos(obra):
    from datetime import date,timedelta
    from core.finanzas_ofertas import Pago,Escenario
    from core.archivo_financiero import guardar_escenario_ofertas,listar_escenarios,recuperar_escenario
    a,b,_,u=obra
    c=C.comparar_proyectos(a,b,u)
    cap=C.guardar_comparacion_archivada(a,[b],u,"Serie",(c,))
    inicio=date(2026,1,1)
    escenarios=(Escenario(b,(Pago(inicio+timedelta(days=365),c.total_nuevo,"Pago"),)),)
    v1=guardar_escenario_ofertas(cap.id,u,"Financiación",escenarios,inicio,D(".1"))
    v2=guardar_escenario_ofertas(cap.id,u,"Financiación",escenarios,inicio,D(".2"))
    assert v1.version==1 and v2.version==2
    assert v1.resultado[0].valor_actual>v2.resultado[0].valor_actual
    assert recuperar_escenario(v1.id,u)==v1
    assert recuperar_escenario(v2.id,u)==v2
    assert [r["version"] for r in listar_escenarios(a,u,"ofertas")]==[2,1]
    otro=SimpleNamespace(es_admin=True,es_invitado=False,id=99)
    invitado=SimpleNamespace(es_admin=False,es_invitado=True,id=1)
    assert not listar_escenarios(a,otro)
    with pytest.raises(C.ComparacionInvalida):
        recuperar_escenario(v1.id,otro)
    with pytest.raises(C.ComparacionInvalida):
        guardar_escenario_ofertas(cap.id,otro,"Ajeno",escenarios,inicio,D(0))
    with pytest.raises(C.ComparacionInvalida):
        guardar_escenario_ofertas(cap.id,invitado,"Invitado",escenarios,inicio,D(0))
    conn=db.get_db()
    try:
        conn.execute("UPDATE partidas SET precio_unitario=20 WHERE proyecto_id=? AND item='01.01'",(b,))
        conn.commit()
    finally:
        conn.close()
    assert recuperar_escenario(v1.id,u)==v1
    assert C.recuperar_comparacion_archivada(cap.id,u)==cap
    assert C.comparar_proyectos(a,b,u)!=c


def test_archivo_tesoreria_credito_integridad_y_resultados(obra):
    from datetime import date,timedelta
    from core.tesoreria_obra import Flujo
    from core.financiacion_obra import LineaCredito
    from core.archivo_financiero import guardar_escenario_tesoreria,listar_escenarios,recuperar_escenario
    a,b,_,u=obra
    c=C.comparar_proyectos(a,b,u)
    inicio=date(2026,1,1)
    fin=inicio+timedelta(days=10)
    movimientos=(Flujo(inicio,"Pago operativo",D(100),"Compra"),
                 Flujo(fin,"Cobro contractual",D(120),"Cobro"))
    linea=LineaCredito(D(100),D(".365"),D(0),fin)
    v1=guardar_escenario_tesoreria(a,u,"Obra",movimientos,inicio,D(0),D(0))
    v2=guardar_escenario_tesoreria(a,u,"Obra",movimientos,inicio,D(0),D(0),linea=linea)
    assert v1.moneda=="Euros" and v1.resultado["saldo_final"]==20
    assert v2.resultado["resultado"]["saldo_final"]==19
    assert recuperar_escenario(v1.id,u)==v1
    assert recuperar_escenario(v2.id,u)==v2
    assert [r["version"] for r in listar_escenarios(a,u,"tesoreria")]==[2,1]
    assert not listar_escenarios(a,u,"ofertas")
    assert C.comparar_proyectos(a,b,u)==c
    conn=db.get_db()
    try:
        conn.execute("UPDATE escenarios_financieros SET contenido=contenido||' ' WHERE id=?",(v1.id,))
        conn.commit()
    finally:
        conn.close()
    with pytest.raises(C.ComparacionInvalida,match="dañado"):
        recuperar_escenario(v1.id,u)
    assert recuperar_escenario(v2.id,u)==v2


def test_dialogo_financiero_tesoreria_y_consulta(obra):
    from PySide6.QtWidgets import QApplication,QTableWidgetItem
    from views.escenarios_financieros_dialog import EditorFinancieroDialog,EscenariosFinancierosDialog
    app=QApplication.instance() or QApplication([])
    a,b,_,u=obra
    dlg=EditorFinancieroDialog(a,u,"tesoreria")
    dlg.inicio.setText("2026-01-01")
    dlg.nombre.setText("Escenario UI")
    dlg.mov.item(0,0).setText("2026-01-01")
    dlg.mov.cellWidget(0,1).setCurrentIndex(2)
    dlg.mov.item(0,2).setText("100")
    dlg.mov.item(0,3).setText("Compra")
    dlg.agregar()
    dlg.mov.item(1,0).setText("2027-01-01")
    dlg.mov.cellWidget(1,1).setCurrentIndex(0)
    dlg.mov.item(1,2).setText("120")
    dlg.mov.item(1,3).setText("Cobro")
    assert dlg.calcular()["saldo_final"]==20
    from core.sensibilidad_financiera import HipotesisTesoreria
    filas=dlg.calcular_sensibilidad((HipotesisTesoreria("Coste",variacion_costes=D(".1")),))
    assert filas[1]["saldo_final"]==10
    assert dlg.resultados.rowCount()==2
    assert dlg.mov.item(0,2).text()=="100"
    v=dlg.guardar()
    assert v.version==1
    historico=EscenariosFinancierosDialog(a,u)
    assert historico.consultar()==v
    assert historico.tabla.rowCount()==13
    dlg.mov.item(1,2).setText("NaN")
    assert dlg.calcular() is None and dlg.resultados.rowCount()==0
    dlg.close()
    historico.close()


def test_dialogo_financiero_ofertas(obra):
    from PySide6.QtWidgets import QApplication
    from views.escenarios_financieros_dialog import EditorFinancieroDialog
    app=QApplication.instance() or QApplication([])
    a,b,_,u=obra
    c=C.comparar_proyectos(a,b,u)
    cap=C.guardar_comparacion_archivada(a,[b],u,"Serie UI",(c,))
    dlg=EditorFinancieroDialog(a,u,"ofertas",cap)
    dlg.nombre.setText("Ofertas UI")
    dlg.inicio.setText("2026-01-01")
    dlg.mov.item(0,1).setText("2026-01-01")
    dlg.mov.item(0,3).setText(str(c.total_nuevo))
    dlg.mov.item(0,4).setText("Pago completo")
    assert dlg.calcular()[0].valor_actual==c.total_nuevo
    filas=dlg.calcular_sensibilidad((D(0),D(".1")))
    assert len(filas)==2 and all(r["valor_actual"]==c.total_nuevo for r in filas)
    assert dlg.resultados.rowCount()==2
    assert dlg.guardar().comparacion_id==cap.id
    dlg.close()


def test_sensibilidad_ofertas_tasas_y_conciliacion(obra):
    from datetime import date,timedelta
    from core.finanzas_ofertas import Pago,Escenario
    from core.sensibilidad_financiera import sensibilidad_ofertas
    a,b,_,u=obra
    c=C.comparar_proyectos(a,b,u)
    cap=C.capturar_comparacion_vigente(a,[b],u,(c,))
    inicio=date(2026,1,1)
    escenarios=(Escenario(b,(Pago(inicio+timedelta(days=365),c.total_nuevo,"Pago"),)),)
    filas=sensibilidad_ofertas(cap,escenarios,inicio,(D(0),D(".1")))
    assert filas[0]["valor_actual"]==c.total_nuevo
    assert filas[1]["valor_actual"]==(c.total_nuevo/D("1.1")).quantize(D(".01"))
    assert all(f["menor_coste"] and f["diferencia_minimo"]==0 for f in filas)
    for tasas in ((),(D(0),D(0)),(D("NaN"),)):
        with pytest.raises(C.ComparacionInvalida):
            sensibilidad_ofertas(cap,escenarios,inicio,tasas)
    assert C.comparar_proyectos(a,b,u)==c


def test_diagnostico_landaben_precision_y_capitulos(obra,monkeypatch):
    """Diagnóstico sin modificar el importador ni las referencias oficiales."""
    import os
    from core.bc3_importer import leer_bc3, import_bc3_presupuesto, guardar_presupuesto_bc3
    ruta=os.environ.get("LANDABEN_BC3")
    if not ruta:
        pytest.skip("Indicar LANDABEN_BC3 con el archivo oficial de la licitación")
    meta=leer_bc3(ruta)
    dm=meta["decimales_medicion"]
    print("Precisión declarada:",dm,"Precisión parcial de medición:",meta["decimales_linea_medicion"])
    assert isinstance(dm,int) and 0<=dm<=6
    oficiales={"01":D("541711.90"),"02":D("137418.18"),"03":D("4005888.50"),
               "06":D("238640.26"),"08":D("385139.96"),"09":D("436071.13"),
               "10":D("159312.58"),"11":D("54898.93")}
    for precision in sorted({2,dm}):
        monkeypatch.setattr(db,"_DECIMALES_METRADO",precision)
        info,partidas,acus,recursos,metrados=import_bc3_presupuesto(ruta)
        pre={}
        for p in partidas:
            if not p["es_titulo"]:
                cap=p["item"].split(".")[0]
                pre[cap]=pre.get(cap,D(0))+D(str(db.parcial_wysiwyg(p["metrado"],p["precio_unitario"])))
        pid,_,_=guardar_presupuesto_bc3(ruta)
        items,tot=db.calcular_totales(pid)
        post={}
        diferencias=[]
        antes={p["item"]:p for p in partidas if not p["es_titulo"]}
        for row in items:
            p=row["partida"]
            if p["es_titulo"]:
                continue
            cap=p["item"].split(".")[0]
            post[cap]=post.get(cap,D(0))+D(str(row["total"]))
            anterior=antes.get(p["item"])
            if anterior:
                previo=D(str(db.parcial_wysiwyg(anterior["metrado"],anterior["precio_unitario"])))
                dif=D(str(row["total"]))-previo
                if dif:
                    diferencias.append((p["item"],str(dif),anterior["metrado"],p["metrado"],anterior["precio_unitario"],p["precio_unitario"]))
        print("Precisión activa:",precision,"Raíz:",info["bc3_precio_raiz"],"Antes:",sum(pre.values()),"Después:",sum(post.values()))
        print("Capítulos (numeración importada, antes, después):",sorted((k,str(pre.get(k,0)),str(v)) for k,v in post.items()))
        print("Capítulos oficiales:",sorted((k,str(v)) for k,v in oficiales.items()))
        print("Cambios durante guardado:",diferencias[:50],"Total:",len(diferencias))
        print("Advertencias:",len(info["bc3_avisos"]))
        assert sum(post.values())==D(str(db._rn(tot["cd"],2)))
        assert pre==post
        if precision==dm:
            assert dm==3
            assert post==oficiales
            assert sum(post.values())==D("5959081.44")


def test_catalogo_salarial_territorial_alicante():
    from core.salarios_territoriales import referencias_territoriales
    filas=referencias_territoriales()
    assert len(filas)==363
    assert sum(r[1]=="Huelva" for r in filas)==32
    assert sum(r[1]=="Almería" for r in filas)==36
    assert sum(r[1]=="Cádiz" for r in filas)==11
    assert sum(r[1]=="Córdoba" for r in filas)==28
    assert sum(r[1]=="Jaén" for r in filas)==32
    assert sum(r[1]=="Málaga" for r in filas)==42
    assert sum(r[1]=="Granada" for r in filas)==22
    assert sum(r[1]=="Sevilla" for r in filas)==54
    assert sum(r[1]=="Murcia" for r in filas)==34
    assert sum(r[1]=="Castellón" for r in filas)==22
    assert sum(r[1]=="Alicante" for r in filas)==28
    assert sum(r[1]=="Valencia" for r in filas)==22
    por_id={r[0]:r for r in filas}
    assert len(por_id)==len(filas)
    a=por_id["03-2026-Diario-V"]
    b=por_id["03-2026-Mensual-V"]
    assert a[2]=="03000795011982"
    assert a[5]==D("48.02") and a[11]==D("27366.43") and a[12]==D("562.95")
    assert b[5]==D("1681.89") and b[11]==D("30757.95")
    assert a[13]==b[13]==1736
    assert por_id["03-2025-Diario-XII"][11]==D("23261.94")
    assert all(r[13] is None for r in filas if r[3]==2025)
    assert all(r[15].endswith("2025_009075.pdf") for r in filas if r[1]=="Alicante")
    v=por_id["46-2026-Diario-VI"]
    assert v[2]=="46000035011982" and v[5]==D("36.35")
    assert v[6] is None and v[8] is None and v[11] is None and v[12] is None
    assert v[13]==1736 and v[17]==D("21.92") and v[18]==D("24.88")
    assert por_id["46-2025-Mensual-II"][10]==D("2776.48")
    c=por_id["12-2026-Diario-II"]
    assert c[2]=="12000525011973" and c[5]==D("57.11")
    assert c[11]==D("33462.87") and c[12]==D("725.14")
    assert c[8] is None and c[13]==1736
    assert c[17]==D("7.06") and c[18]==D("30.16")
    assert por_id["12-2025-Diario-XII"][11]==D("19795.82")
    assert por_id["12-2026-Diario-XII"][12]==D("438.17")
    m=por_id["30-2026-Diario-VIII.b"]
    assert m[2]=="30000345011981" and m[5]==D("40.50")
    assert m[11]==D("24377.22") and m[12]==D("512.71")
    assert m[13] is None and m[19]==D("4.41") and m[20]==D("17.22")
    assert por_id["30-2025-Diario-VIII.b"][12]==D("453.83")
    assert por_id["30-2026-Mensual-VI.b-adm"][12]==D("588.57")
    assert por_id["30-2026-Mensual-VI.b-prog"][12]==D("588.30")
    mixto=por_id["30-2026-Mixto-IX.b"]
    assert mixto[5] is None and mixto[21]==D("1206.89")
    se=por_id["41-2026-Diario-D10"]
    assert se[2]=="41000915011982" and se[5]==D("42.30")
    assert se[6]==D("20.60") and se[10]==D("1988.98")
    assert se[9] is None and se[11] is None and se[12] is None
    assert se[13]==1736 and se[22]==D("6.69")
    assert "BOP-SE-2026-035033" in se[23] and se[25]=="Construcción y obras públicas"
    assert por_id["41-2025-Mensual-M08"][5]==D("1731.37")
    assert por_id["41-2026-Diario-D06"][9]==D("20.59")
    gr=por_id["18-2026-Diario-VIII"]
    assert gr[2]=="18000115011982" and gr[5]==D("49.54")
    assert gr[9]==D("19.54") and gr[11]==D("26867.56") and gr[12]==D("552.77")
    assert gr[13]==1736 and gr[22]==D("6.40")
    assert por_id["18-2025-Mensual-II"][11]==D("34029.94")
    assert por_id["18-2026-Mensual-II"][12]==D("730.78")
    assert "BOP-GRA-2026-018002" in gr[23]
    ma=por_id["29-2026-Diario-VIII"]
    assert ma[2]=="29000095011982" and ma[5]==D("44.45")
    assert ma[7]==D("8.86") and ma[17]==D("7.48")
    assert ma[9]==D("16.44") and ma[10]==D("2187.70")
    assert ma[11] is None and ma[12]==D("501.82") and ma[13]==1736
    assert por_id["29-2025-Mensual-II"][12]==D("592.80")
    assert por_id["29-2026-Mensual-VIII"][5]==D("1358.79")
    assert por_id["29-2026-Diario-JE-VIII"][12]==D("506.21")
    assert por_id["29-2026-Diario-JE-VIII"][9] is None
    al=por_id["04-2026-Diario-VIII"]
    assert al[5]==D("38.94") and al[6]==D("21.07") and al[7]==D("7.27")
    assert al[10]==D("1711.42") and al[12]==D("492.50")
    ca=por_id["11-2025-Diario-VIII"]
    assert ca[5]==D("44.43") and ca[6]==D("7.01") and ca[22]==D("6.94")
    assert ca[9]==D("17.18") and ca[10]==D("2076.38") and ca[12]==D("452.48")
    assert all(r[3]==2025 for r in filas if r[1]=="Cádiz")
    co=por_id["14-2026-Diario-VIII"]
    assert co[5]==D("42.87") and co[17]==D("26.68") and co[10]==D("2205.28")
    assert co[12] is None and co[13]==1736
    assert "base 0.93; actividad 0.58" in co[24] and "47.85" in co[24]
    ja=por_id["23-2026-Diario-VIII"]
    assert ja[5]==D("38.30") and ja[6]==D("11.89") and ja[7]==D("5.99")
    assert ja[10]==D("1942.64") and ja[12]==D("272.08")
    assert ja[13]==al[13]==1736
    assert all(r[11] is None for r in filas if r[1] in ("Almería","Cádiz","Córdoba","Jaén","Huelva"))
    hu=por_id["21-2026-Diario-VIII"]
    assert hu[5]==D("42.55") and hu[6]==D("21.05") and hu[22]==D("7.43")
    assert hu[10]==D("1936.34") and hu[12]==D("537.95") and hu[20]==D("19.17")
    assert por_id["21-2025-Mensual-II"][12]==D("620.44")
    assert "23/03/2026" in hu[23] and "recopilación" in hu[24]
    assert all(len(r)==26 for r in filas)


def test_excel_dinamico_tabla_territorial_calc(obra,tmp_path):
    from openpyxl import load_workbook
    from core.excel_comparativos import exportar_excel_dinamico
    a,b,_,u=obra
    conn=db.get_db()
    try:
        partida=conn.execute("SELECT id FROM partidas WHERE proyecto_id=? AND item='01.01'",(b,)).fetchone()["id"]
        rid=conn.execute("INSERT INTO recursos (codigo,descripcion,tipo,unidad,precio) VALUES ('MO-T','Oficial','MO','hora',25)").lastrowid
        conn.execute("INSERT INTO acu_items (partida_id,recurso_id,cantidad,precio) VALUES (?,?,0.5,25)",(partida,rid))
        conn.commit()
    finally:
        conn.close()
    c=C.comparar_proyectos(a,b,u)
    cap=C.capturar_comparacion_vigente(a,[b],u,(c,))
    ruta=tmp_path/"territorial.xlsx"
    exportar_excel_dinamico(cap,ruta)
    wb=load_workbook(ruta)
    try:
        ws=wb["España - coste horario"]
        cat=wb["España - tablas territoriales"]
        assert cat.max_row==366
        assert cat["C4"].value=="03000795011982"
        assert not ws["Y4"].protection.locked
        assert ws["Z4"].protection.locked
        for k,v in {"D4":"Alicante","E4":"03000795011982","F4":"Nivel V / Diario",
                    "G4":2026,"H4":"BOP 238/2025","J4":27000,"K4":1000,
                    "O4":7000,"P4":562.95,"Q4":0,"R4":"Caso de prueba",
                    "S4":1736,"V4":"Sí","Y4":"03-2026-Diario-V"}.items():
            ws[k]=v
        wb["España - mano de obra"]["N4"]="Anual"
        mod=tmp_path/"territorial-documentado.xlsx"
        wb.save(mod)
        ws["G4"]=2025
        invalido=tmp_path/"territorial-ejercicio-distinto.xlsx"
        wb.save(invalido)
        for k,v in {"D4":"Valencia","E4":"46000035011982","F4":"Nivel VI / Diario",
                    "G4":2026,"H4":"BOPV-2025/14434","Y4":"46-2026-Diario-VI"}.items():
            ws[k]=v
        parcial=tmp_path/"territorial-sin-computo-anual.xlsx"
        wb.save(parcial)
        for k,v in {"D4":"Castellón","E4":"12000525011973","F4":"Nivel VI / Diario",
                    "G4":2026,"H4":"BOP 2/2026, anuncio 05992-2025",
                    "Y4":"12-2026-Diario-VI","P4":524.26}.items():
            ws[k]=v
        castellon=tmp_path/"territorial-castellon.xlsx"
        wb.save(castellon)
        for k,v in {"D4":"Murcia","E4":"30000345011981","F4":"Nivel VIII.b / Diario",
                    "G4":2026,"H4":"BORM 135/2026, anuncio 2844",
                    "Y4":"30-2026-Diario-VIII.b","P4":512.71}.items():
            ws[k]=v
        murcia=tmp_path/"territorial-murcia.xlsx"
        wb.save(murcia)
        for k,v in {"D4":"Sevilla","E4":"41000915011982",
                    "F4":"Oficial de 1ª / auxiliar administrativo de obras / patrón de puerto / maquinista de 1ª / Diario",
                    "G4":2026,"H4":"BOP-SE-2026-035033",
                    "Y4":"41-2026-Diario-D10"}.items():
            ws[k]=v
        sevilla=tmp_path/"territorial-sevilla.xlsx"
        wb.save(sevilla)
        for k,v in {"D4":"Granada","E4":"18000115011982",
                    "F4":"Nivel VIII / Diario","G4":2026,"H4":"BOP-GRA-2026-018002",
                    "Y4":"18-2026-Diario-VIII","P4":552.77}.items():
            ws[k]=v
        granada=tmp_path/"territorial-granada.xlsx"
        wb.save(granada)
        for k,v in {"D4":"Málaga","E4":"29000095011982",
                    "F4":"Nivel VIII / Diario","G4":2026,"H4":"BOP 27 y 130/2026",
                    "Y4":"29-2026-Diario-VIII","P4":501.82}.items():
            ws[k]=v
        malaga=tmp_path/"territorial-malaga.xlsx"
        wb.save(malaga)
    finally:
        wb.close()
    wb=_recalcular_calc(mod,tmp_path)
    try:
        ws=wb["España - coste horario"]
        assert ws["Z4"].value==pytest.approx(27366.43)
        assert ws["AA4"].value==pytest.approx(562.95)
        assert ws["AB4"].value==1736
        assert ws["AC4"].value=="Contraste aritmético OK"
        assert ws["W4"].value=="Referencia documentada"
        assert ws["U4"].value==pytest.approx(35562.95/1736)
        assert all(cell.data_type!="e" for w in wb for row in w for cell in row)
    finally:
        wb.close()
    wb=_recalcular_calc(invalido,tmp_path)
    try:
        ws=wb["España - coste horario"]
        assert ws["AC4"].value=="Pendiente / revisar"
        assert ws["W4"].value=="Pendiente / revisar"
        assert wb["España - mano de obra"]["M4"].value=="Pendiente"
    finally:
        wb.close()

    wb=_recalcular_calc(parcial,tmp_path)
    try:
        ws=wb["España - coste horario"]
        assert ws["Z4"].value in (None,"")
        assert ws["AA4"].value in (None,"")
        assert ws["AB4"].value==1736
        assert ws["AC4"].value=="Pendiente / revisar"
        assert ws["W4"].value=="Pendiente / revisar"
        assert wb["España - mano de obra"]["M4"].value=="Pendiente"
    finally:
        wb.close()

    wb=_recalcular_calc(castellon,tmp_path)
    try:
        ws=wb["España - coste horario"]
        assert ws["Z4"].value==pytest.approx(24311.98)
        assert ws["AA4"].value==pytest.approx(524.26)
        assert ws["AB4"].value==1736
        assert ws["AC4"].value=="Contraste aritmético OK"
        assert ws["W4"].value=="Referencia documentada"
        assert ws["U4"].value==pytest.approx(35524.26/1736)
        assert all(cell.data_type!="e" for w in wb for row in w for cell in row)
    finally:
        wb.close()

    wb=_recalcular_calc(murcia,tmp_path)
    try:
        ws=wb["España - coste horario"]
        assert ws["Z4"].value==pytest.approx(24377.22)
        assert ws["AA4"].value==pytest.approx(512.71)
        assert ws["AB4"].value in (None,"")
        assert ws["AC4"].value=="Contraste aritmético OK"
        assert ws["W4"].value=="Referencia documentada"
        assert ws["U4"].value==pytest.approx(35512.71/1736)
        assert all(cell.data_type!="e" for w in wb for row in w for cell in row)
    finally:
        wb.close()

    wb=_recalcular_calc(sevilla,tmp_path)
    try:
        ws=wb["España - coste horario"]
        assert ws["Z4"].value in (None,"")
        assert ws["AA4"].value in (None,"")
        assert ws["AB4"].value==1736
        assert ws["AC4"].value=="Pendiente / revisar"
        assert ws["W4"].value=="Pendiente / revisar"
        assert wb["España - mano de obra"]["M4"].value=="Pendiente"
    finally:
        wb.close()


    wb=_recalcular_calc(granada,tmp_path)
    try:
        ws=wb["España - coste horario"]
        assert ws["Z4"].value==pytest.approx(26867.56)
        assert ws["AA4"].value==pytest.approx(552.77)
        assert ws["AB4"].value==1736
        assert ws["AC4"].value=="Contraste aritmético OK"
        assert ws["W4"].value=="Referencia documentada"
        assert ws["U4"].value==pytest.approx(35552.77/1736)
        assert all(cell.data_type!="e" for w in wb for row in w for cell in row)
    finally:
        wb.close()


    wb=_recalcular_calc(malaga,tmp_path)
    try:
        ws=wb["España - coste horario"]
        assert ws["Z4"].value in (None,"")
        assert ws["AA4"].value==pytest.approx(501.82)
        assert ws["AB4"].value==1736
        assert ws["AC4"].value=="Pendiente / revisar"
        assert ws["W4"].value=="Pendiente / revisar"
        assert wb["España - mano de obra"]["M4"].value=="Pendiente"
        assert all(cell.data_type!="e" for w in wb for row in w for cell in row)
    finally:
        wb.close()


def test_catalogo_salarial_json_validacion_y_ampliacion(tmp_path,monkeypatch):
    from copy import deepcopy
    from pathlib import Path
    import json
    from core import config
    from core.catalogo_salarial_datos import (
        leer_catalogo_salarial, combinar_catalogos_salariales, CatalogoSalarialInvalido)
    from core.salarios_territoriales import referencias_territoriales
    # Caso sintético. No representa un convenio publicado.
    datos={"esquema":1,"provincia":"Provincia de prueba","codigo_provincia":"41",
           "convenio":"41000915011982","sector":"Sector de prueba",
           "publicacion":"2026-12-01","fuente":"https://example.org/tabla",
           "referencia":"Caso sintético","notas":"No es una tabla oficial.",
           "filas":[{"id":"41-2027-Prueba-A","ejercicio":2027,
                    "categoria":"Categoría de prueba / Mensual","base":"1000.00","nota":"Nota individual de prueba."}]}
    local=tmp_path/"salarios_territoriales"
    local.mkdir()
    archivo=local/"prueba.json"
    def escribir(obj):
        archivo.write_text(json.dumps(obj,ensure_ascii=False),encoding="utf-8")
    escribir(datos)
    filas=leer_catalogo_salarial(archivo)
    assert len(filas)==1 and len(filas[0])==26
    assert filas[0][5]==D("1000.00") and filas[0][11] is None
    assert filas[0][25]=="Sector de prueba"
    assert "Nota individual de prueba." in filas[0][24]
    with pytest.raises(CatalogoSalarialInvalido,match="ya existente"):
        combinar_catalogos_salariales(filas,local)
    monkeypatch.setattr(config,"USER_DATA_DIR",tmp_path)
    ampliado=referencias_territoriales()
    assert len(ampliado)==364 and ampliado[-1]==filas[0]
    for cambios in ({"base":"NaN"},{"base":123.45},{"base":"-1"},
                    {"horas":1736},{"id":"41-2027-*"},{"ejercicio":True},
                    {"campo_desconocido":1}):
        invalido=deepcopy(datos)
        invalido["filas"][0].update(cambios)
        escribir(invalido)
        with pytest.raises(CatalogoSalarialInvalido):
            leer_catalogo_salarial(archivo)
    invalido=deepcopy(datos)
    invalido["filas"]*=2
    escribir(invalido)
    with pytest.raises(CatalogoSalarialInvalido,match="duplicado"):
        leer_catalogo_salarial(archivo)
    invalido=deepcopy(datos)
    invalido["fuente"]="http://example.org/no-seguro"
    escribir(invalido)
    with pytest.raises(CatalogoSalarialInvalido):
        leer_catalogo_salarial(archivo)
    archivo.write_text('{"esquema":1,"esquema":1}',encoding="utf-8")
    with pytest.raises(CatalogoSalarialInvalido,match="Clave JSON repetida"):
        leer_catalogo_salarial(archivo)
    archivo.unlink()
    assert len(referencias_territoriales())==363


def test_excel_salarial_sustitucion_excluye_anterior(obra,tmp_path,monkeypatch):
    from datetime import date
    import json
    from openpyxl import load_workbook
    from core import config
    from core.excel_comparativos import exportar_excel_dinamico
    from core.salarios_territoriales import catalogo_territorial_versionado
    a,b,_,u=obra
    conn=db.get_db()
    try:
        partida=conn.execute("SELECT id FROM partidas WHERE proyecto_id=? AND item='01.01'",(b,)).fetchone()["id"]
        rid=conn.execute("INSERT INTO recursos (codigo,descripcion,tipo,unidad,precio) VALUES ('MO-V','Oficial','MO','hora',25)").lastrowid
        conn.execute("INSERT INTO acu_items (partida_id,recurso_id,cantidad,precio) VALUES (?,?,0.5,25)",(partida,rid))
        conn.commit()
    finally:
        conn.close()
    c=C.comparar_proyectos(a,b,u)
    cap=C.capturar_comparacion_vigente(a,[b],u,(c,))
    monkeypatch.setattr(config,"USER_DATA_DIR",tmp_path)
    anterior=tmp_path/"antes.xlsx"
    exportar_excel_dinamico(cap,anterior)
    original=anterior.read_bytes()
    carpeta=tmp_path/"salarios_territoriales"
    carpeta.mkdir()
    # Corrección SINTÉTICA únicamente para probar la integración.
    viejo="03-2026-Diario-V"
    nuevo="03-2026-Diario-V-ensayo"
    datos={"esquema":1,"provincia":"Alicante","codigo_provincia":"03",
           "convenio":"03000795011982","sector":"Construcción y obras públicas",
           "publicacion":"2026-11-01","fuente":"https://example.org/ensayo",
           "referencia":"Ensayo de corrección","notas":"Caso sintético, no oficial.",
           "filas":[{"id":nuevo,"ejercicio":2026,"categoria":"Nivel V / Diario",
                     "sustituye":viejo,"efectos_desde":"2026-01-01",
                     "base":"49.00","anual":"28000.00"}]}
    (carpeta/"ensayo.json").write_text(json.dumps(datos),encoding="utf-8")
    cat=catalogo_territorial_versionado()
    assert viejo in {r[0] for r in cat.anuales(date(2026,10,31))}
    assert nuevo in {r[0] for r in cat.anuales(date(2026,11,1))}
    ruta=tmp_path/"despues.xlsx"
    exportar_excel_dinamico(cap,ruta)
    assert anterior.read_bytes()==original
    wb=load_workbook(ruta)
    try:
        activos={r[0] for r in wb["España - tablas territoriales"].iter_rows(min_row=4,values_only=True)}
        historia={r[0]:r for r in wb["España - historial salarial"].iter_rows(min_row=4,values_only=True)}
        assert viejo not in activos and nuevo in activos
        assert historia[viejo][28]=="No seleccionable"
        assert historia[nuevo][26:29]==(viejo,"2026-01-01","Seleccionable")
        ws=wb["España - coste horario"]
        for k,v in {"D4":"Alicante","E4":"03000795011982","F4":"Nivel V / Diario",
                    "G4":2026,"H4":"Ensayo de corrección","J4":29000,"K4":0,
                    "O4":7000,"P4":0,"Q4":0,"R4":"Ensayo","S4":1736,"V4":"Sí",
                    "Y4":viejo}.items():
            ws[k]=v
        wb["España - mano de obra"]["N4"]="Anual"
        obsoleto=tmp_path/"obsoleto.xlsx"
        wb.save(obsoleto)
        ws["Y4"]=nuevo
        corregido=tmp_path/"corregido.xlsx"
        wb.save(corregido)
    finally:
        wb.close()
    wb=_recalcular_calc(obsoleto,tmp_path)
    try:
        assert wb["España - coste horario"]["W4"].value=="Pendiente / revisar"
    finally:
        wb.close()
    wb=_recalcular_calc(corregido,tmp_path)
    try:
        ws=wb["España - coste horario"]
        assert ws["Z4"].value==28000
        assert ws["W4"].value=="Referencia documentada"
        assert ws["U4"].value==pytest.approx(36000/1736)
    finally:
        wb.close()
