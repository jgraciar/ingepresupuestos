# SPDX-License-Identifier: GPL-3.0-or-later
"""Pruebas del complemento Informes de España."""
import importlib.util
import json
from pathlib import Path
from types import SimpleNamespace

import pytest

from core.complementos import esquema
from ingepresupuestos import api

CARPETA = Path(__file__).resolve().parents[1] / "complementos" / "informes-espana"


@pytest.fixture
def modulo():
    spec = importlib.util.spec_from_file_location("informes_espana", CARPETA / "complemento.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def presupuesto():
    return SimpleNamespace(
        nombre="Obra de prueba", moneda=api.Moneda("Euro", "€", ".", ","),
        decimales=2, decimales_metrado=3,
        insumos=(
            api.InsumoTotal(1, "M1", "Material A", "MAT", "m", 2.0, 3.0, 6.0),
            api.InsumoTotal(2, "M2", "Material B", "MAT", "ud", 1.0, 2.0, 2.0),
            api.InsumoTotal(3, "O1", "Oficial", "MO", "h", 20.0, 2.0, 40.0),
            api.InsumoTotal(4, "E1", "Equipo", "EQ", "h", 10.0, 3.0, 30.0),
            api.InsumoTotal(5, "S1", "Servicio", "SC", "ud", 5.0, 1.0, 5.0),
        ))


def test_manifiesto_valido():
    m = json.loads((CARPETA / "complemento.json").read_text(encoding="utf-8"))
    esquema.validar(m)


def test_cuatro_cuadros_sin_mezclar_naturalezas(modulo):
    app = api.Aplicacion("informes-espana")
    modulo.registrar(app)
    registros = [r for r in app._registros if r.clase == 'reporte']
    assert len(registros) == 43
    p = presupuesto()
    esperados = [(["M1", "M2"], 8.0), (["O1"], 40.0),
                 (["E1"], 30.0), (["S1"], 5.0)]
    for registro, (codigos, total) in zip(registros[:4], esperados):
        doc = registro.funcion(p)
        assert registro.extra["formatos"] == ("pdf", "xlsx")
        assert doc.titulo == registro.titulo
        tabla = doc.bloques[1]
        assert [f[0] for f in tabla.filas[:-1]] == codigos
        assert tabla.filas[-1].celdas[-1] == total
        assert tabla.filas[-1].estilo == "subtotal"


def test_cuadro_vacio(modulo):
    p = presupuesto()
    p.insumos = ()
    doc = modulo.cuadro(p, "MAT", "Cuadro de materiales")
    assert len(doc.bloques) == 1
    assert isinstance(doc.bloques[0], api.Parrafo)


def test_importe_procede_del_calculo_original(modulo):
    p = presupuesto()
    p.insumos = (api.InsumoTotal(1, "M1", "A", "MAT", "m", 1.234, 2.345, 2.90),)
    doc = modulo.cuadro(p, "MAT", "Cuadro de materiales")
    assert doc.bloques[1].filas[0][-1] == 2.90


def _partida(id_, codigo, precio, acu=(), abierto=None):
    return api.Partida(id_, codigo, "Partida " + codigo, 1, False, "m",
                       10, precio, 10 * precio, 0, "", acu=acu, abierto=abierto)


def _linea(codigo, tipo, parcial, auxiliar=0):
    return api.Insumo(1, codigo, codigo, tipo, "m", 0, 1, parcial, parcial,
                      bool(auxiliar), auxiliar)


def test_precios_auxiliares_anidados_y_descompuestos(modulo):
    p = presupuesto()
    a2 = _partida(20, "A2", 2, (_linea("M", "MAT", 2),))
    a1 = _partida(10, "A1", 2, (_linea("A2", "MAT", 2, 20),))
    a3 = _partida(30, "NO-USADO", 5)
    x = _partida(1, "01", 5, (_linea("A1", "MAT", 2, 10),
                              _linea("MO", "MO", 3)),
                 (_linea("M", "MAT", 2), _linea("MO", "MO", 3)))
    p.auxiliares = (a1, a2, a3)
    p.hojas = lambda: [x]
    assert [a.id for a in modulo._auxiliares_usados(p)] == [10, 20]
    assert modulo.precios_auxiliares(p).titulo == "Cuadro de precios auxiliares"
    assert modulo.precios_descompuestos(p).bloques[-1].filas[-1].celdas[-1] == 5
    tabla = modulo.cuadro_precios_2(p).bloques[-1]
    assert tabla.filas[:-1] == [["Mano de obra", 3.0], ["Materiales", 2.0]]
    assert tabla.filas[-1].celdas[-1] == 5
    assert modulo.justificacion_precios(p).titulo == "Anejo de descomposición de precios"


@pytest.mark.parametrize("valor, texto", [
    (0, "cero euros"), (1.01, "un euro con un céntimo"),
    (21.21, "veintiún euros con veintiún céntimos"),
    (100, "cien euros"), (101, "ciento un euros"),
    (1000000, "un millón de euros"), (-0.01, "menos cero euros con un céntimo"),
])
def test_precio_en_letra(modulo, valor, texto):
    assert modulo._precio_letras(presupuesto(), valor) == texto


def test_precio_sin_descomposicion_no_inventa_indirectos(modulo):
    p = presupuesto()
    p.hojas = lambda: [_partida(1, "01", 12)]
    tabla = modulo.cuadro_precios_2(p).bloques[-2]
    assert tabla.filas[0] == ["Diferencia no desglosada (requiere justificación)", 12.0]
    assert modulo.cuadro_precios_1(p).bloques[-1].filas[0][3:] == [12, "doce euros"]
    tabla = modulo.precios_descompuestos(p).bloques[-1]
    assert tabla.filas[0][-1] == 12


def _obra_presupuesto():
    from dataclasses import replace
    p = presupuesto()
    x = replace(_partida(1, "01.01", 10), sub_presupuesto="Instalaciones",
                mediciones=(api.LineaMetrado("Tramo A", 2, 5, None, None, 10),))
    y = replace(_partida(2, "01.02", 5), sub_presupuesto="Instalaciones")
    cap = replace(_partida(100, "01", 0), es_titulo=True,
                  descripcion="Instalaciones", parcial=150,
                  sub_presupuesto="Instalaciones")
    p.partidas = (cap, x, y)
    p.hojas = lambda: [x, y]
    p.costo_directo = 150
    p.pie = (api.LineaPie("Gastos Generales", "GG", "pct_cd", 13, 19.5, False),
             api.LineaPie("Utilidad", "UTIL", "pct_cd", 6, 9.0, False),
             api.LineaPie("Subtotal", "SUB", "subtotal", 0, 178.5, False),
             api.LineaPie("IVA", "IGV", "pct_sub", 21, 37.49, True, "IVA (21%)"))
    p.total = 215.99
    p.ajustes = {"pem_confirmado": True, "licitacion_publica": True}
    return p


def test_mediciones_sin_inventar_factores_y_sin_precios(modulo):
    p = _obra_presupuesto()
    doc = modulo.estado_mediciones(p)
    tablas = [b for b in doc.bloques if isinstance(b, api.Tabla)]
    assert len(tablas) == 2
    assert tablas[0].filas[0] == ["Tramo A", 2, 5, None, None, None, None, 10]
    assert tablas[1].filas[0][0] == "Medición directa registrada"
    assert all(c.titulo not in ("Precio unitario", "Importe")
               for t in tablas for c in t.columnas)


def test_mediciones_preservan_area_peso_y_diferencias(modulo):
    from dataclasses import replace
    p = _obra_presupuesto()
    x = replace(p.hojas()[0], mediciones=(
        api.LineaMetrado("Área", 2, None, None, None, 4, area=2),
        api.LineaMetrado("Armadura", 1, 2, None, None, 2, kg_m=1)))
    tabla = modulo._tabla_medicion(p, x)
    assert tabla.filas[0][5] == 2
    assert tabla.filas[1][6] == 1
    assert tabla.filas[-2][-1] == 4
    assert tabla.filas[-1].celdas[-1] == 10


def test_resumen_preserva_total_y_no_duplica_capitulos(modulo):
    p = _obra_presupuesto()
    doc = modulo.resumen_presupuesto(p)
    tablas = [b for b in doc.bloques if isinstance(b, api.Tabla)]
    assert len(tablas) == 2
    assert tablas[0].filas[0][-1] == 150
    assert len(tablas[0].filas) == 2
    f = tablas[1].filas
    assert f[0].celdas == ["Presupuesto de ejecución material (PEM)", 150]
    assert f[1][1] == 19.5 and f[2][1] == 9
    assert f[3].celdas[-1] == 178.5
    assert f[-1].celdas == ["Presupuesto base de licitación (PBL)", 215.99]
    for generar in (modulo.mediciones_presupuesto, modulo.presupuesto_capitulos):
        assert any(isinstance(b, api.Tabla) and any(
            isinstance(fila, api.Fila) and fila.celdas[-1] == 215.99
            for fila in b.filas) for b in generar(p).bloques)


def test_resumen_no_impone_porcentajes_ni_pbl(modulo):
    from dataclasses import replace
    p = _obra_presupuesto()
    p.pie = (replace(p.pie[0], valor=15, pct=10), *p.pie[1:])
    doc = modulo.resumen_presupuesto(p)
    tabla = [b for b in doc.bloques if isinstance(b, api.Tabla)][-1]
    assert tabla.filas[1][1] == 15
    assert tabla.filas[-1].celdas == ["Total del presupuesto", 215.99]
    assert any("no coincide" in b.texto for b in doc.bloques
               if isinstance(b, api.Parrafo))


def test_pem_no_confirmado(modulo):
    p = _obra_presupuesto()
    p.ajustes = {}
    tablas = [b for b in modulo.resumen_presupuesto(p).bloques if isinstance(b, api.Tabla)]
    assert tablas[-1].filas[0].celdas[0] == "Suma de partidas (base del PEM por comprobar)"
    assert tablas[-1].filas[-1].celdas[0] == "Total del presupuesto"


def _obra_certificada():
    p = _obra_presupuesto()
    c1 = api.PeriodoCertificacion(1, "2026-01-01", "2026-01-31", "cerrada")
    c2 = api.PeriodoCertificacion(2, "2026-02-01", "2026-02-28", "cerrada")
    # El precio cerrado del primer período era 8; en el segundo es 10.
    f = api.LineaCertificacion(1, "01.01", "Canalización", "m", "Instalaciones",
                               10, 10, 100, 4, 32, 3, 30, 7, 62, 3, 38)
    p.certificaciones = (c1, c2)
    p.certificacion = lambda n: api.Certificacion(c2, (f,), 100, 32, 30, 62, 38)
    p.ajustes = {}
    return p


def test_certificacion_usa_importes_del_nucleo(modulo):
    p = _obra_certificada()
    parcial = modulo.certificacion_parcial(p)
    origen = modulo.certificacion_origen(p)
    t = [b for b in parcial.bloques if isinstance(b, api.Tabla)][0]
    assert t.filas[0][-3:] == [3, 10, 30]
    t = [b for b in origen.bloques if isinstance(b, api.Tabla)][0]
    assert t.filas[0][-5:] == [7, 32, 30, 62, 38]
    assert t.filas[-1].celdas[-2:] == [62, 38]


def test_certificacion_avisa_periodo_anterior_abierto(modulo):
    from dataclasses import replace
    p = _obra_certificada()
    p.certificaciones = (replace(p.certificaciones[0], estado="abierta"),
                         p.certificaciones[1])
    doc = modulo.certificacion_origen(p)
    assert any("BORRADOR" in b.texto for b in doc.bloques if isinstance(b, api.Parrafo))


def test_no_hay_certificaciones(modulo):
    p = _obra_certificada()
    p.certificaciones = ()
    with pytest.raises(api.ErrorComplemento):
        modulo.certificacion_parcial(p)


def test_api_certificacion_restringida_al_proyecto():
    from dataclasses import fields
    p = _obra_certificada()
    valores = dict(id=1, nombre="Obra", cliente="", ubicacion="",
                   fecha_costos="", plazo_dias=1, jornada=8, estado="ejecucion",
                   moneda=p.moneda, decimales=2, partidas=(), pie=(), insumos=(),
                   costo_directo=100, total=100, certificaciones=p.certificaciones,
                   _leer_certificacion=p.certificacion)
    q = api.Presupuesto(**valores)
    assert q.certificacion(2).importe_origen == 62
    for n in (3, "2", True):
        with pytest.raises(api.ErrorComplemento):
            q.certificacion(n)

def test_catalogo_activo_no_simula_gestion_contractual(modulo):
    app = api.Aplicacion("informes-espana")
    modulo.registrar(app)
    registros = [r for r in app._registros if r.clase == "reporte"]
    assert len(registros) == 43
    assert {r.clave for r in registros} == {
        "materiales", "mano-obra", "maquinaria", "subcontratas",
        "precios-auxiliares", "precios-descompuestos", "precios-1", "precios-contradictorios", "unidades-incompletas", "justificacion-indirectos",
        "precios-2", "justificacion-precios", "estado-mediciones",
        "mediciones-presupuesto", "presupuesto-capitulos", "resumen-presupuesto", "valor-estimado", "desglose-pbl", "anualidades", "portada-expediente", "resumen-licitacion",
        "certificacion-parcial", "certificacion-origen",
        "certificacion-mediciones", "certificacion-economica", "certificacion-capitulos", "hoja-economica-certificacion", "registro-certificaciones", "certificacion-archivada", "seguimiento-contrato", "revision-precios", "catalogo-formulas-revision", "revision-excepcional", "abonos-cuenta", "retenciones-deducciones", "penalidades-garantias", "aprobaciones-pagos", "intereses-demora", "certificacion-final", "tramites-finales", "garantia-obra", "liquidacion-obra", "cierre-contrato-obra"}
    assert {r.clave for r in app._registros if r.clase == "accion"} == {
        "configurar-presupuesto", "configurar-vec", "configurar-expediente", "configurar-desglose-pbl", "configurar-anualidades", "configurar-modelo-carreteras", "justificar-indirectos", "seleccionar-certificacion", "configurar-certificacion",
        "configurar-contrato", "registrar-certificacion", "seleccionar-archivo-certificacion", "proponer-precio-contradictorio", "resolver-precio-contradictorio", "valorar-unidad-incompleta",
        "registrar-modificacion-contrato", "registrar-rectificacion-certificacion", "revertir-movimiento-certificacion", "registrar-revision-precios", "revision-oficial-boe", "revision-unidades-nuevas", "simular-revision-excepcional", "actualizar-calendario-boe", "registrar-abono-cuenta", "amortizar-abono-cuenta", "plan-devolucion-abono", "liberar-garantia-abono", "revertir-abono-cuenta", "registrar-deduccion", "devolver-retencion", "revertir-deduccion", "calcular-penalidad-demora", "calcular-reajuste-garantia", "aprobar-certificacion", "registrar-factura-certificacion", "registrar-pago-certificacion", "revertir-tramite-certificacion", "regularizar-factura-certificacion", "registrar-reembolso-certificacion", "calcular-intereses-demora", "preparar-certificacion-final", "calcular-revision-final", "aprobar-certificacion-final", "facturar-certificacion-final", "cobrar-certificacion-final", "revertir-tramite-final", "configurar-garantia-obra", "registrar-actuacion-garantia", "preparar-liquidacion-obra", "aprobar-liquidacion-obra", "registrar-cobro-liquidacion", "registrar-cancelacion-garantia", "cerrar-contrato-obra"}
    assert not hasattr(modulo, "liquidacion_obra")
    assert all(r.extra["formatos"] == ("pdf", "xlsx") for r in registros)


def test_costes_indirectos_fuera_de_subcontratas(modulo):
    p=presupuesto()
    p.insumos += (
        api.InsumoTotal(6,"CI","Costes indirectos","SC","%ci",100,6,6),
        api.InsumoTotal(7,"CI2","C. indirectos","SC","%ci_prev",200,6,12),
        api.InsumoTotal(8,"MA","Medios auxiliares","SC","%prev",100,2,2),
    )
    doc=modulo.cuadro(p,"SC","Cuadro de subcontratas y servicios")
    assert [f[0] for f in doc.bloques[1].filas[:-1]]==["S1"]
    assert doc.bloques[1].filas[-1].celdas[-1]==5
    bloques=modulo._cuadro_porcentuales(p,"CI","Costes indirectos")
    assert bloques[-1].filas[-1].celdas[-1]==18
    assert modulo._cuadro_porcentuales(p,"OTROS_PCT","Otros conceptos porcentuales")[-1].filas[-1].celdas[-1]==2


def test_importes_declarados_no_son_subcontratas(modulo):
    p=presupuesto()
    p.insumos += (
        api.InsumoTotal(6,"SS","SEGURIDAD Y SALUD — importe global sin desglose","SC","ud",54898.93,1,54898.93),
        api.InsumoTotal(7,"P","Precio declarado sin desglose utilizable: Partida","SC","ud",100,2,200),
    )
    doc=modulo.cuadro(p,"SC","Cuadro de subcontratas y servicios")
    assert [f[0] for f in doc.bloques[1].filas[:-1]]==["S1"]
    assert doc.bloques[1].filas[-1].celdas[-1]==5
    bloques=modulo._cuadro_porcentuales(p,"SIN_DESGLOSE","Importes sin desglose","Nota")
    assert bloques[-1].filas[-1].celdas[-1]==55098.93
    assert ("SIN_DESGLOSE", "Importes declarados sin desglose disponible") in modulo.NATURALEZAS


def test_control_mediciones_certificadas(modulo):
    p = _obra_certificada()
    doc = modulo.control_mediciones(p)
    t = next(b for b in doc.bloques if isinstance(b, api.Tabla))
    assert t.filas[0][-5:] == [10, 4, 3, 7, 3]
    assert len(t.filas) == 1


def _condiciones_prueba():
    return dict(cert_gg=13, cert_bi=6, cert_coef=0.9, cert_iva=21,
                cert_precios_proyecto=True)


def test_simulacion_economica_acumulada(modulo):
    p = _obra_certificada()
    c1, c2 = p.certificaciones
    segundo = p.certificacion(2)
    primero = api.Certificacion(c1, (), 100, 0, 32, 32, 68)
    p.certificacion = lambda n: primero if n == 1 else segundo
    p.ajustes = _condiciones_prueba()
    doc = modulo.certificacion_economica(p)
    t = next(b for b in doc.bloques if isinstance(b, api.Tabla))
    assert t.filas[0].celdas[1:] == [32, 30, 62]
    assert t.filas[-1].celdas[1:] == [41.47, 38.88, 80.35]
    assert any("SIMULACIÓN" in b.texto for b in doc.bloques if isinstance(b, api.Parrafo))


@pytest.mark.parametrize("clave,valor", [
    ("cert_precios_proyecto", False), ("cert_coef", 0), ("cert_iva", "NaN"),
    ("cert_gg", -1), ("cert_bi", 101), ("cert_gg", True)])
def test_simulacion_rechaza_condiciones_invalidas(modulo, clave, valor):
    p = _obra_certificada()
    p.ajustes = {**_condiciones_prueba(), clave: valor}
    with pytest.raises(api.ErrorComplemento):
        modulo.certificacion_economica(p)


def test_simulacion_rechaza_historico_inconsistente(modulo):
    p = _obra_certificada()
    p.ajustes = _condiciones_prueba()
    with pytest.raises(api.ErrorComplemento):
        modulo.certificacion_economica(p)


def test_simulacion_redondeo_y_rectificacion(modulo):
    from decimal import Decimal as D
    c = modulo._condiciones_cert(_condiciones_prueba())
    assert modulo._importes_cert(100, c)[-1] == D("129.59")
    assert modulo._importes_cert(-100, c)[-1] == D("-129.59")


def _obra_registro():
    p = _obra_certificada()
    p.estado = "ejecutado"
    c1, c2 = p.certificaciones
    segundo = p.certificacion(2)
    f = api.LineaCertificacion(1, "01.01", "Canalización", "m", "Instalaciones",
                              8, 10, 80, 0, 0, 4, 32, 4, 32, 6, 48)
    primero = api.Certificacion(c1, (f,), 80, 0, 32, 32, 48)
    p.certificacion = lambda n: primero if n == 1 else segundo
    p.ajustes = {**_condiciones_prueba(), "cert_expediente": "EXP-1",
                 "cert_contrato": "C-1", "cert_promotor": "Promotor",
                 "cert_adjudicatario": "Contratista",
                 "cert_adjudicacion_sin_iva": "107.10",
                 "certificacion_numero": 1}
    return p


def test_registro_conserva_condiciones_historicas(modulo):
    p = _obra_registro()
    r1 = modulo._crear_registro_cert(p)
    p.ajustes["cert_registro_1"] = modulo._json_cert(r1)
    with pytest.raises(api.ErrorComplemento, match="una sola vez"):
        modulo._crear_registro_cert(p)
    p.ajustes.update(certificacion_numero=2, cert_coef=1)
    r2 = modulo._crear_registro_cert(p)
    p.ajustes["cert_registro_2"] = modulo._json_cert(r2)
    assert r1["importes"][-1] == "41.47"
    assert r2["importes"][-1] == "43.20"
    doc = modulo.registro_certificaciones(p)
    tablas = [b for b in doc.bloques if isinstance(b, api.Tabla)]
    assert tablas[0].filas[-1].celdas[-2:] == [84.67, 84.67]
    assert tablas[1].filas[-1][-1] == 37.13
    p.ajustes["cert_coef"] = 0.8
    assert modulo.registro_certificaciones(p) == doc


def test_registro_rechaza_periodos_abiertos_y_saltos(modulo):
    from dataclasses import replace
    p = _obra_registro()
    p.ajustes["certificacion_numero"] = 2
    with pytest.raises(api.ErrorComplemento, match="en orden"):
        modulo._crear_registro_cert(p)
    p.ajustes["certificacion_numero"] = 1
    primero = p.certificacion(1)
    p.certificacion = lambda n: replace(primero, periodo=replace(primero.periodo, estado="abierta"))
    with pytest.raises(api.ErrorComplemento, match="Cierre"):
        modulo._crear_registro_cert(p)


def test_registro_detecta_cambio_de_datos_originales(modulo):
    from dataclasses import replace
    p = _obra_registro()
    r = modulo._crear_registro_cert(p)
    p.ajustes["cert_registro_1"] = modulo._json_cert(r)
    primero, segundo = p.certificacion(1), p.certificacion(2)
    p.certificacion = lambda n: replace(primero, importe_periodo=31) if n == 1 else segundo
    doc = modulo.registro_certificaciones(p)
    assert any("no coinciden" in b.texto for b in doc.bloques if isinstance(b, api.Parrafo))
    p.ajustes["certificacion_numero"] = 2
    with pytest.raises(api.ErrorComplemento, match="Ha cambiado"):
        modulo._crear_registro_cert(p)


@pytest.mark.parametrize("crudo", ["", "[]", '{"version": 1}', '{"numero": 1}'])
def test_registro_importado_invalido(modulo, crudo):
    p = _obra_registro()
    p.ajustes["cert_registro_1"] = crudo
    with pytest.raises(api.ErrorComplemento, match="ilegible"):
        modulo.registro_certificaciones(p)


def test_informe_archivado_no_depende_de_presupuesto_actual(modulo):
    p = _obra_registro()
    r = modulo._crear_registro_cert(p)
    a = api.CertificacionArchivada(p.certificacion(1), "Proyecto original", 2, 3,
                                   "2026-02-01T10:00:00+00:00", modulo._json_cert(r), "a"*64)
    p.certificaciones_archivadas = (1,)
    p.archivo_certificacion = lambda n: a
    doc = modulo.certificacion_archivada(p)
    tablas = [b for b in doc.bloques if isinstance(b, api.Tabla)]
    assert tablas[0].filas[0][-3:] == [4, 8, 32]
    assert tablas[-1].filas[-1].celdas[-1] == 41.47
    p.certificaciones = ()
    p.certificacion = lambda n: pytest.fail("No debe consultar períodos vivos")
    p.nombre = "Proyecto modificado"
    p.decimales = 4
    p.ajustes = {}
    assert modulo.certificacion_archivada(p) == doc


def test_registro_antiguo_sin_instantanea(modulo):
    p = _obra_registro()
    p.certificaciones_archivadas = ()
    assert "No existen instantáneas" in modulo.certificacion_archivada(p).bloques[0].texto


def _obra_movimientos(modulo):
    p = _obra_registro()
    r = modulo._crear_registro_cert(p)
    p.ajustes["cert_registro_1"] = modulo._json_cert(r)
    return p


def _datos_mov(ref="DOC-1", **kw):
    return dict(fecha="2026-02-05", referencia=ref, motivo="Documento de prueba",
                confirmado=True, **kw)


def _anadir_mov(modulo, p, tipo, datos, **kw):
    d = modulo._crear_movimiento(p, tipo, datos, **kw)
    p.ajustes["cert_movimiento_" + str(d["numero"])] = modulo._json_cert(d)
    return d


def _conciliacion(modulo, p):
    doc = modulo.seguimiento_contrato(p)
    tabla = [b for b in doc.bloques if isinstance(b, api.Tabla)][-1]
    return {f.celdas[0]: f.celdas[1] for f in tabla.filas}


def test_modificacion_y_rectificacion_no_duplican_importes(modulo):
    p = _obra_movimientos(modulo)
    anterior = p.ajustes["cert_registro_1"]
    _anadir_mov(modulo, p, "modificacion", _datos_mov(base=20))
    _anadir_mov(modulo, p, "rectificacion", _datos_mov("DOC-2", certificacion=1, base=-4, iva=-0.84))
    t = _conciliacion(modulo, p)
    assert t["Adjudicación inicial sin IVA"] == 107.10
    assert t["Importe contractual actualizado sin IVA"] == 127.10
    assert t["Base sin IVA acumulada rectificada"] == 30.27
    assert t["IVA acumulado rectificado"] == 6.36
    assert t["Total económico rectificado con IVA"] == 36.63
    assert t["Diferencia contractual sin IVA"] == 96.83
    assert p.ajustes["cert_registro_1"] == anterior
    p.ajustes["certificacion_numero"] = 2
    r2 = modulo._crear_registro_cert(p)
    assert r2["importes"][0] == "30.00"
    assert r2["contrato"]["cert_adjudicacion_sin_iva"] == "107.10"


def test_reversion_conserva_original_y_no_se_repite(modulo):
    p = _obra_movimientos(modulo)
    _anadir_mov(modulo, p, "modificacion", _datos_mov(base=-10))
    original = p.ajustes["cert_movimiento_1"]
    _anadir_mov(modulo, p, "rectificacion", _datos_mov("DOC-2", certificacion=1, base=0, iva=1.20))
    r = _anadir_mov(modulo, p, "", _datos_mov("REV-1"), anula=1)
    assert r["base"] == "10.00" and r["anula"] == 1
    assert p.ajustes["cert_movimiento_1"] == original
    _anadir_mov(modulo, p, "", _datos_mov("REV-2"), anula=2)
    t = _conciliacion(modulo, p)
    assert t["Importe contractual actualizado sin IVA"] == 107.10
    assert t["Total económico rectificado con IVA"] == 41.47
    for n in (1, 3):
        with pytest.raises(api.ErrorComplemento, match="reversión"):
            modulo._crear_movimiento(p, "", _datos_mov("REV-3"), anula=n)


def test_movimientos_rechazan_duplicados_y_documentos_invalidos(modulo):
    p = _obra_movimientos(modulo)
    _anadir_mov(modulo, p, "modificacion", _datos_mov(base=20))
    casos = [
        ("modificacion", _datos_mov("doc-1", base=1)),
        ("modificacion", _datos_mov("DOC-2", base=-200)),
        ("modificacion", _datos_mov("DOC-2", base=1.001)),
        ("modificacion", _datos_mov("DOC-2", base=0)),
        ("modificacion", _datos_mov("DOC-2", base=2, iva=1)),
        ("rectificacion", _datos_mov("DOC-2", certificacion=2, base=2)),
        ("rectificacion", _datos_mov("DOC-2", certificacion=1, base=0, iva=0)),
        ("rectificacion", {**_datos_mov("DOC-2", certificacion=1, base=1), "fecha": "2026-01-01"}),
        ("modificacion", {**_datos_mov("DOC-2", base=1), "confirmado": False}),
        ("modificacion", {**_datos_mov("DOC-2", base=1), "fecha": "2026-02-30"}),
    ]
    for tipo, datos in casos:
        with pytest.raises(api.ErrorComplemento):
            modulo._crear_movimiento(p, tipo, datos)


def test_movimientos_importados_inconsistentes(modulo):
    p = _obra_movimientos(modulo)
    d = _anadir_mov(modulo, p, "rectificacion", _datos_mov(certificacion=1, base=2))
    p.ajustes["cert_movimiento_1"] = modulo._json_cert({**d, "huella_cert": "incorrecta"})
    with pytest.raises(api.ErrorComplemento):
        modulo.seguimiento_contrato(p)


def test_contrato_modificado_antes_de_primera_certificacion(modulo):
    p = _obra_registro()
    _anadir_mov(modulo, p, "modificacion", _datos_mov(base=25))
    assert _conciliacion(modulo, p)["Importe contractual actualizado sin IVA"] == 132.10
    assert modulo._crear_registro_cert(p)["contrato"]["cert_adjudicacion_sin_iva"] == "107.10"


def _datos_revision(**kw):
    datos = dict(formula="Fórmula de prueba", mes_base="2025-01", mes="2026-01",
                 revisable=20, fijo="0.5",
                 indices=[dict(codigo="A", peso="0.5", i0=100, it=110)],
                 reconocido_base=1, reconocido_iva=0.21, fuente_indices="Publicación de prueba",
                 situacion="Provisional")
    return {**datos, **kw}


def test_revision_calculo_provisional_definitivo_y_reversion(modulo):
    p = _obra_movimientos(modulo)
    inicial = p.ajustes["cert_registro_1"]
    r = _anadir_mov(modulo, p, "revision", _datos_mov(certificacion=1, revision=_datos_revision()))
    assert r["revision"]["kt"] == "1.050000000000"
    assert r["revision"]["calculado"] == "1.00"
    assert r["base"] == "1.00"
    final = _datos_revision(indices=[dict(codigo="A", peso="0.5", i0=100, it=115)],
                            reconocido_base=1.5, reconocido_iva=0.32, situacion="Definitiva")
    r2 = _anadir_mov(modulo, p, "revision", _datos_mov("DEF", certificacion=1, revision=final))
    assert r2["base"] == "0.50" and r2["iva"] == "0.11"
    t = _conciliacion(modulo, p)
    assert t["Importe contractual actualizado sin IVA"] == 107.10
    assert t["Revisión de precios sin IVA"] == 1.5
    assert t["Total económico con revisión e IVA"] == 43.29
    assert t["Diferencia contractual sin IVA"] == 72.83
    assert p.ajustes["cert_registro_1"] == inicial
    with pytest.raises(api.ErrorComplemento, match="último"):
        modulo._crear_movimiento(p, "", _datos_mov("REV"), anula=1)
    _anadir_mov(modulo, p, "", _datos_mov("REV-2"), anula=2)
    assert _conciliacion(modulo, p)["Revisión de precios sin IVA"] == 1
    _anadir_mov(modulo, p, "", _datos_mov("REV-1"), anula=1)
    assert _conciliacion(modulo, p)["Total económico con revisión e IVA"] == 41.47


def test_revision_negativa_y_diferencia_documentada(modulo):
    p = _obra_movimientos(modulo)
    datos = _datos_revision(indices=[dict(codigo="A", peso="0.5", i0=100, it=80)],
                            reconocido_base=-1.8, reconocido_iva=-0.38)
    r = _anadir_mov(modulo, p, "revision", _datos_mov(certificacion=1, revision=datos))
    assert r["revision"]["calculado"] == "-2.00"
    assert r["base"] == "-1.80"
    assert _conciliacion(modulo, p)["Total económico con revisión e IVA"] == 39.29
    doc = modulo.revision_precios(p)
    assert [b for b in doc.bloques if isinstance(b, api.Tabla)][-1].filas[-1].celdas[-1] == -2.18


@pytest.mark.parametrize("kw", [
    {"fijo": 0.4}, {"mes": "2026-02"}, {"mes_base": "2027-01"},
    {"revisable": 40}, {"revisable": 0}, {"situacion": "Otra"},
    {"indices": [{"codigo": "A", "peso": 0.5, "i0": 0, "it": 110}]},
    {"indices": [{"codigo": "A", "peso": 0.25, "i0": 100, "it": 110},
                 {"codigo": "a", "peso": 0.25, "i0": 100, "it": 110}]},
    {"indices": [{"codigo": "A", "peso": 0.5, "i0": 0.00000001, "it": 1000000000}]},
    {"reconocido_base": "NaN"}
])
def test_revision_rechaza_datos_invalidos(modulo, kw):
    p = _obra_movimientos(modulo)
    with pytest.raises(api.ErrorComplemento):
        modulo._crear_movimiento(p, "revision", _datos_mov(certificacion=1, revision=_datos_revision(**kw)))


def test_revision_no_duplica_y_conserva_formula(modulo):
    p = _obra_movimientos(modulo)
    _anadir_mov(modulo, p, "revision", _datos_mov(certificacion=1, revision=_datos_revision()))
    for datos in [_datos_revision(), _datos_revision(revisable=21, reconocido_base=2),
                  _datos_revision(fijo=0.4, indices=[dict(codigo="A", peso=0.6, i0=100, it=110)],
                                  reconocido_base=2)]:
        with pytest.raises(api.ErrorComplemento):
            modulo._crear_movimiento(p, "revision", _datos_mov("DOC-2", certificacion=1, revision=datos))


def test_revision_meses_separados_no_superan_base(modulo):
    p = _obra_movimientos(modulo)
    import json
    r = json.loads(p.ajustes["cert_registro_1"])
    r["hasta"] = "2026-02-28"
    p.ajustes["cert_registro_1"] = modulo._json_cert(r)
    _anadir_mov(modulo, p, "revision", _datos_mov(certificacion=1, revision=_datos_revision(),
                                               ) | {"fecha": "2026-03-01"})
    datos = _datos_revision(mes="2026-02", revisable=15)
    with pytest.raises(api.ErrorComplemento, match="suma de bases"):
        modulo._crear_movimiento(p, "revision", {**_datos_mov("FEB", certificacion=1, revision=datos),
                                                  "fecha": "2026-03-02"})
    datos = _datos_revision(mes="2026-02", revisable=14, reconocido_base=0.7, reconocido_iva=0.15)
    _anadir_mov(modulo, p, "revision", {**_datos_mov("FEB", certificacion=1, revision=datos),
                                       "fecha": "2026-03-02"})
    assert _conciliacion(modulo, p)["Revisión de precios sin IVA"] == 1.7


def test_revision_definitiva_sin_diferencia_economica(modulo):
    p = _obra_movimientos(modulo)
    _anadir_mov(modulo, p, "revision", _datos_mov(certificacion=1, revision=_datos_revision()))
    r = _anadir_mov(modulo, p, "revision", _datos_mov("DEF", certificacion=1,
                        revision=_datos_revision(situacion="Definitiva")))
    assert r["base"] == r["iva"] == "0.00"
    assert _conciliacion(modulo, p)["Revisión de precios sin IVA"] == 1
    with pytest.raises(api.ErrorComplemento):
        modulo._crear_movimiento(p, "revision", _datos_mov("PROV", certificacion=1,
                                                         revision=_datos_revision()))


def test_catalogo_boe_completo_obras(modulo):
    from decimal import Decimal as D
    c = modulo._catalogo_obras_boe()
    assert len(c) == 81
    assert {k[0] for k in c} == set("12345678")
    for f in c.values():
        assert sum(map(D, f["pesos"].values()), D(f["fijo"])) == 1
    assert c["121"]["pesos"]["U"] == "0.22"
    assert c["261"]["pesos"]["T"] == "0.27"
    assert c["811"]["fijo"] == "0.42"
    assert c["812"]["pesos"]["M"] == "0.04"
    assert c["711"]["pesos"]["O"] == "0.11"


def test_fuentes_indices_ine_y_boe(modulo):
    from decimal import Decimal as D
    csv = "\ufeffMateriales;Periodo;Total\nAluminio;2026M03;153,092\nAluminio;2026M02;148,668\nAluminio;2026M01;146,426\nMateriales bituminosos;2026M03;140,839\n"
    datos = modulo._parsear_indices_ine(csv)
    html = """<p>Índices de materiales generales, base dic-11</p><table>
    <tr><th></th><th>Ene-26</th><th>Feb-26</th><th>Mar-26</th></tr>
    <tr><td>A. Aluminio.</td><td>146,426</td><td>148,668</td><td>153,092</td></tr>
    <tr><td>B. Materiales bituminosos.</td><td>113,687</td><td>115,830</td><td>140,839</td></tr></table>"""
    boe = modulo._parsear_indices_boe(html)
    assert all(boe[k] == v for k,v in datos.items())
    assert datos["2026-03","A"] == D("153.092")
    assert modulo._planta_publicada("2024-04") == (D("143.293"),"BOE-A-2026-8464")
    assert modulo._planta_publicada("2024-05")[0] == D("153.685")
    assert modulo._planta_publicada("2026-03")[0] == D("160.790")
    assert modulo._planta_publicada("2026-04") is None
    with pytest.raises(api.ErrorComplemento):
        modulo._parsear_indices_ine(csv+"Aluminio;2026M03;1\n")
    with pytest.raises(api.ErrorComplemento):
        modulo._parsear_indices_ine("IPC;Periodo;Total\nGeneral;2026M03;100")


def _control_boe(**kw):
    return dict(formalizacion="2024-12-01", fin_ofertas="2024-07-01",
                regimen="LCSP: un año", mes="2026-01", revisable=10,
                pliego=True, expediente=True, sin_demora=True, regimen_confirmado=True, **kw)


def test_control_ordinario_umbral_y_fecha_base(modulo):
    p = _obra_movimientos(modulo)
    contrato, registros = modulo._contrato_y_registros(p.ajustes)
    d = _control_boe()
    c = modulo._control_revision_ordinaria(d, registros[0], contrato, registros)
    assert c["mes_base"] == "2024-10"
    assert c["limite"] == "2025-12-01"
    assert c["maximo"] == "12.85"
    assert c["ejecutado_anterior"] == "0.00"
    for cambio in (dict(revisable=12.86), dict(formalizacion="2025-02-01"),
                   dict(pliego=False), dict(sin_demora=False), dict(expediente=False),
                   dict(regimen_confirmado=False), dict(regimen="Otro"),
                   dict(regimen="LCSP: dos años"), dict(mes="2026-02"),
                   dict(fin_ofertas="2025-01-01")):
        with pytest.raises(api.ErrorComplemento):
            modulo._control_revision_ordinaria({**d, **cambio}, registros[0], contrato, registros)


def test_revision_ine_flujo_completo_con_control(modulo, monkeypatch):
    p = _obra_movimientos(modulo)
    catalogo = modulo._catalogo_obras_boe()
    assert catalogo["272"]["pesos"] == {"T":"0.24"}
    monkeypatch.setattr(modulo, "_leer_ine", lambda ctx:
        "Materiales;Periodo;Total\nMateriales electrónicos;2024M10;100\nMateriales electrónicos;2026M01;110\n")
    respuestas = iter([
        {**_control_boe(), "certificacion":"1", "formula":"272 — Telecomunicaciones móviles: instalaciones",
         "orden_base":"", "orden_mes":""},
        dict(reconocido_base=0.24, reconocido_iva=0.05, fecha="2026-02-10",
             referencia="INE-1", motivo="Revisión de prueba", confirmado=True)
    ])
    class Contexto:
        presupuesto = p
        def preguntar(self, texto): return True
        def pedir_datos(self, *args, **kwargs): return next(respuestas)
        def guardar_ajustes_obra(self, ajustes, *, esperados):
            assert p.ajustes == esperados
            p.ajustes = ajustes
        def avisar(self, texto): pass
    modulo.revision_oficial_boe(Contexto())
    contrato, registros = modulo._contrato_y_registros(p.ajustes)
    m = modulo._movimientos_cert(p.ajustes, contrato, registros)[0]
    assert m["revision"]["calculado"] == "0.24"
    assert m["revision"]["control_ordinario"]["maximo"] == "12.85"
    assert m["revision"]["fuente_indices"] == "INE 77209 / INE 77209"
    doc = modulo.revision_precios(p)
    assert any("Control ordinario declarado" in b.texto for b in doc.bloques if isinstance(b, api.Parrafo))
    assert _conciliacion(modulo,p)["Revisión de precios sin IVA"] == 0.24


def test_catalogo_reconoce_html_boe(modulo):
    # Reproduce la estructura HTML: encabezado, subíndices, coma decimal.
    catalogo = modulo._catalogo_obras_boe()
    trozos = []
    for n,f in catalogo.items():
        terminos = [f'{v.replace(".",",")}{k}<sub>t</sub>/{k}<sub>0</sub>'
                    for k,v in f["pesos"].items()]
        trozos.append(f'<p>FÓRMULA {n}. {f["titulo"]}.</p>'
                      + '<p>K<sub>t</sub> = ' + " + ".join(terminos)
                      + " + " + f["fijo"].replace(".",",") + "</p>")
    html = "\n".join(trozos)
    extraido = modulo._parsear_formulas_boe(html)
    assert set(extraido) == set(catalogo)
    assert all(extraido[k]["pesos"] == f["pesos"] and extraido[k]["fijo"] == f["fijo"]
               for k,f in catalogo.items())


def test_catalogo_exportable(modulo):
    doc = modulo.catalogo_formulas_revision(presupuesto())
    tabla = next(b for b in doc.bloques if isinstance(b, api.Tabla))
    assert len(tabla.filas) == 81
    assert tabla.filas[0][0] == "111"
    assert tabla.filas[-1][0] == "832"


def test_fuentes_oficiales_en_linea(modulo):
    import os
    from decimal import Decimal as D
    from urllib.request import urlopen
    if os.environ.get("VALIDAR_FUENTES_ESPANA") != "1":
        pytest.skip("Validación externa opcional en CI")
    import time
    for intento in range(3):
        try:
            html = modulo._descargar_boe(modulo._BOE_FORMULAS)
            trimestre = modulo._descargar_boe("BOE-A-2026-19466")
            with urlopen(modulo._INE_CSV, timeout=45) as r:
                csv = r.read(8_000_001).decode("utf-8-sig")
            break
        except (OSError, api.ErrorComplemento) as exc:
            if intento == 2:
                pytest.fail(f"Fuentes oficiales inaccesibles tras tres intentos: {exc!r}")
            time.sleep(5 * (intento + 1))
    catalogo = modulo._catalogo_obras_boe()
    oficial = modulo._parsear_formulas_boe(html)
    assert set(oficial) == set(catalogo)
    for k, f in catalogo.items():
        assert D(oficial[k]["fijo"]) == D(f["fijo"]), k
        assert {a:D(b) for a,b in oficial[k]["pesos"].items()} == {a:D(b) for a,b in f["pesos"].items()}, k
    ine = modulo._parsear_indices_ine(csv)
    boe = modulo._parsear_indices_boe(trimestre)
    assert len(boe) >= 45
    for clave, v in boe.items():
        if clave[1] == "O" and clave not in ine:
            assert modulo._planta_publicada(clave[0])[0] == v
        else:
            assert ine[clave] == v, clave


def test_demora_compara_coeficientes_completos(modulo):
    from decimal import Decimal as D
    f = {"fijo": "0.2", "pesos": {"A": "0.4", "S": "0.4"}}
    base = {("2024-10","A"):D(100), ("2024-10","S"):D(100)}
    actual = {("2026-01","A"):D(150), ("2026-01","S"):D(90)}
    previsto = {("2025-12","A"):D(110), ("2025-12","S"):D(120)}
    c, d = modulo._resolver_indices_revision(f, "PRUEBA", "2024-10", "2026-01", 100,
                        base, actual, mes_previsto="2025-12", previsto=previsto)
    assert d["kt_real"] == "1.160000000000"
    assert d["kt_previsto"] == "1.120000000000"
    assert c["calculado"] == "12.00"
    # No se mezclan los mínimos individuales de materiales.
    assert {i["codigo"]:D(i["it"]) for i in c["indices"]} == {"A":D(110),"S":D(120)}
    actual["2026-01","A"] = D(95)
    c, d = modulo._resolver_indices_revision(f, "PRUEBA", "2024-10", "2026-01", 100,
                        base, actual, mes_previsto="2025-12", previsto=previsto)
    assert c["kt"] == "0.940000000000"
    assert c["calculado"] == "-6.00"


def test_provisional_usa_ultimo_mes_completo_anterior(modulo):
    from decimal import Decimal as D
    f = {"fijo": "0.2", "pesos": {"A": "0.4", "S": "0.4"}}
    base = {("2024-10","A"):D(100), ("2024-10","S"):D(100)}
    actual = {("2025-11","A"):D(110), ("2025-11","S"):D(120),
              ("2025-12","A"):D(150), ("2026-01","A"):D(160),
              ("2026-02","A"):D(200), ("2026-02","S"):D(200)}
    with pytest.raises(api.ErrorComplemento):
        modulo._resolver_indices_revision(f, "PRUEBA", "2024-10", "2026-01", 100, base, actual)
    c,d = modulo._resolver_indices_revision(f, "PRUEBA", "2024-10", "2026-01", 100,
                                base, actual, permitir_provisional=True)
    assert d["mes_indices_real"] == "2025-11"
    assert c["mes"] == "2026-01"
    assert c["calculado"] == "12.00"
    with pytest.raises(api.ErrorComplemento):
        modulo._resolver_indices_revision(f, "PRUEBA", "2024-10", "2026-01", 100,
                                {}, actual, permitir_provisional=True)
    with pytest.raises(api.ErrorComplemento):
        modulo._resolver_indices_revision(f, "PRUEBA", "2024-10", "2026-01", 100,
                        base, actual, mes_previsto="2025-12", previsto=actual,
                        permitir_provisional=True)


def test_flujo_oficial_provisional_y_definitivo_con_demora(modulo, monkeypatch):
    p = _obra_movimientos(modulo)
    serie = ["Materiales;Periodo;Total\nMateriales electrónicos;2024M10;100\n"
             "Materiales electrónicos;2025M11;110\nMateriales electrónicos;2025M12;120\n"]
    monkeypatch.setattr(modulo, "_leer_ine", lambda ctx: serie[0])
    def registrar(ref, reconocido, iva):
        respuestas = iter([
            {**_control_boe(), "certificacion":"1",
             "formula":"272 — Telecomunicaciones móviles: instalaciones", "orden_base":"",
             "orden_mes":"", "orden_previsto":"", "sin_demora":False, "demora_documentada":True,
             "mes_previsto":"2025-11", "provisional":True},
            dict(reconocido_base=reconocido,reconocido_iva=iva,fecha="2026-02-10",
                 referencia=ref,motivo="Prueba de revisión",confirmado=True)
        ])
        class Contexto:
            presupuesto = p
            def preguntar(self, texto): return True
            def pedir_datos(self, *args, **kwargs): return next(respuestas)
            def guardar_ajustes_obra(self, ajustes, *, esperados):
                assert p.ajustes == esperados
                p.ajustes = ajustes
            def avisar(self, texto): pass
        modulo.revision_oficial_boe(Contexto())
    registrar("PROV-BOE",0.24,0.05)
    serie[0] += "Materiales electrónicos;2026M01;105\n"
    registrar("DEF-BOE",0.12,0.03)
    contrato, registros = modulo._contrato_y_registros(p.ajustes)
    m1,m2 = modulo._movimientos_cert(p.ajustes,contrato,registros)
    assert m1["revision"]["situacion"] == "Provisional"
    assert m1["revision"]["control_ordinario"]["indices_aplicados"]["mes_indices_real"] == "2025-12"
    assert m1["revision"]["kt"] == "1.024000000000"
    assert m2["revision"]["situacion"] == "Definitiva"
    assert m2["revision"]["kt"] == "1.012000000000"
    assert m2["base"] == "-0.12" and m2["iva"] == "-0.02"
    assert _conciliacion(modulo,p)["Revisión de precios sin IVA"] == 0.12
    import json
    d = json.loads(p.ajustes["cert_movimiento_2"])
    d["revision"]["control_ordinario"]["indices_aplicados"]["kt_real"] = "9"
    p.ajustes["cert_movimiento_2"] = modulo._json_cert(d)
    with pytest.raises(api.ErrorComplemento):
        modulo._movimientos_cert(p.ajustes,contrato,registros)


def test_control_fecha_inicio_expediente_distinta_fin_ofertas(modulo):
    p = _obra_movimientos(modulo)
    contrato, registros = modulo._contrato_y_registros(p.ajustes)
    d = {**_control_boe(), "inicio_expediente":"2023-05-01",
         "fin_ofertas":"2023-06-01", "formalizacion":"2023-07-01",
         "regimen":"LCSP: dos años"}
    assert modulo._control_revision_ordinaria(d, registros[0], contrato, registros)["limite"] == "2025-07-01"
    with pytest.raises(api.ErrorComplemento):
        modulo._control_revision_ordinaria({**d,"inicio_expediente":"2023-05-12"},
                                             registros[0], contrato, registros)


def _obra_mixta(modulo):
    p = _obra_movimientos(modulo)
    r = json.loads(p.ajustes["cert_registro_1"])
    r.update(desde="2025-12-01", hasta="2026-02-28")
    p.ajustes["cert_registro_1"] = modulo._json_cert(r)
    return p


def _desglose_mixto():
    return [dict(mes="2025-12", antes=10, despues=8),
            dict(mes="2026-01", antes=0, despues=12),
            dict(mes="2026-02", antes=0, despues=4.27)]


def test_desglose_mixto_umbral_temporal_y_economico(modulo):
    p = _obra_mixta(modulo)
    contrato, registros = modulo._contrato_y_registros(p.ajustes)
    datos = {**_control_boe(), "formalizacion":"2024-12-15",
             "desglose":_desglose_mixto(), "desglose_confirmado":True,
             "referencia_desglose":"Mediciones mensuales", "revisable":8.58}
    c = modulo._control_revision_ordinaria(datos, registros[0], contrato, registros)
    assert c["limite"] == "2025-12-15"
    assert c["maximo"] == "8.58"
    assert c["ejecutado_anterior_tramo"] == "18.00"
    assert c["importe_tramo"] == "12.00"
    feb = modulo._control_revision_ordinaria({**datos,"mes":"2026-02","revisable":4.27},
                                              registros[0],contrato,registros)
    assert feb["maximo"] == "4.27"
    for cambio in (dict(revisable=8.59),dict(mes="2025-12",revisable=0.01),
                   dict(desglose_confirmado=False),dict(desglose=_desglose_mixto()[:-1]),
                   dict(desglose=[dict(mes="2025-12",antes=10,despues=8),
                                  dict(mes="2026-01",antes=1,despues=11),
                                  dict(mes="2026-02",antes=0,despues=4.27)])):
        with pytest.raises(api.ErrorComplemento):
            modulo._control_revision_ordinaria({**datos,**cambio},registros[0],contrato,registros)


def test_periodo_mixto_un_mes_no_prorratea_dias(modulo):
    p = _obra_movimientos(modulo)
    contrato, registros = modulo._contrato_y_registros(p.ajustes)
    d = {**_control_boe(),"formalizacion":"2025-01-15",
         "desglose_confirmado":True,"referencia_desglose":"Mediciones fechadas",
         "desglose":[dict(mes="2026-01",antes=25,despues=9.27)],"revisable":9.27}
    c = modulo._control_revision_ordinaria(d,registros[0],contrato,registros)
    assert c["maximo"] == "9.27"
    assert c["ejecutado_anterior_tramo"] == "25.00"
    with pytest.raises(api.ErrorComplemento):
        modulo._control_revision_ordinaria({**d,"revisable":9.28},registros[0],contrato,registros)
    with pytest.raises(api.ErrorComplemento):
        modulo._control_revision_ordinaria({**d,"formalizacion":"2025-02-01"},registros[0],contrato,registros)


def test_flujo_revision_varios_meses_conserva_desglose(modulo,monkeypatch):
    p = _obra_mixta(modulo)
    monkeypatch.setattr(modulo,"_leer_ine",lambda ctx:
        "Materiales;Periodo;Total\nMateriales electrónicos;2024M10;100\n"
        "Materiales electrónicos;2026M01;110\nMateriales electrónicos;2026M02;120\n")
    def registrar(mes,base,ref,reconocido,filas):
        respuestas = iter([
            {**_control_boe(),"formalizacion":"2024-12-15","certificacion":"1",
             "formula":"272 — Telecomunicaciones móviles: instalaciones",
             "mes":mes,"revisable":base,"orden_base":"","orden_mes":""},
            dict(desglose_confirmado=True,referencia_desglose="Mediciones mensuales",desglose=filas),
            dict(reconocido_base=reconocido,reconocido_iva=0,fecha="2026-03-10",
                 referencia=ref,motivo="Prueba",confirmado=True)
        ])
        class Contexto:
            presupuesto = p
            def preguntar(self,texto): return True
            def pedir_datos(self,*args,**kwargs): return next(respuestas)
            def guardar_ajustes_obra(self,ajustes,*,esperados):
                assert p.ajustes == esperados
                p.ajustes = ajustes
            def avisar(self,texto): pass
        modulo.revision_oficial_boe(Contexto())
    registrar("2026-01",8,"ENE",0.19,_desglose_mixto())
    alterado = _desglose_mixto()
    alterado[0]["despues"] = 7
    alterado[1]["despues"] = 13
    with pytest.raises(api.ErrorComplemento,match="mismo desglose"):
        registrar("2026-02",4,"FEB-ERR",0.19,alterado)
    registrar("2026-02",4,"FEB",0.19,_desglose_mixto())
    contrato,registros = modulo._contrato_y_registros(p.ajustes)
    m1,m2 = modulo._movimientos_cert(p.ajustes,contrato,registros)
    assert m1["revision"]["calculado"] == "0.19"
    assert m2["revision"]["calculado"] == "0.19"
    assert m1["revision"]["control_ordinario"]["maximo"] == "8.58"
    assert m2["revision"]["control_ordinario"]["maximo"] == "4.27"
    assert _conciliacion(modulo,p)["Revisión de precios sin IVA"] == 0.38
    assert any("Desglose de ejecución" in b.texto for b in modulo.revision_precios(p).bloques
               if isinstance(b,api.Parrafo))


def _confirmacion_modificado(**cambios):
    return {**dict(referencia_modificaciones="Informe de dirección facultativa MOD-1",
                   unidades_existentes=True, sin_unidades_nuevas=True,
                   criterio_precio_inicial=True), **cambios}


def test_revision_modificado_conserva_umbral_inicial_y_contexto(modulo,monkeypatch):
    p = _obra_movimientos(modulo)
    original = p.ajustes["cert_registro_1"]
    _anadir_mov(modulo,p,"modificacion",_datos_mov("MOD-1",base=20))
    serie = ["Materiales;Periodo;Total\nMateriales electrónicos;2024M10;100\n"
             "Materiales electrónicos;2025M12;110\n"]
    monkeypatch.setattr(modulo,"_leer_ine",lambda ctx: serie[0])
    def registrar(ref,reconocido,confirmacion):
        respuestas = iter([
            {**_control_boe(),"certificacion":"1",
             "formula":"272 — Telecomunicaciones móviles: instalaciones",
             "orden_base":"","orden_mes":"","provisional":True},
            confirmacion,
            dict(reconocido_base=reconocido,reconocido_iva=0,fecha="2026-02-10",
                 referencia=ref,motivo="Prueba de revisión",confirmado=True)
        ])
        class Contexto:
            presupuesto = p
            def preguntar(self,texto): return True
            def pedir_datos(self,*args,**kwargs): return next(respuestas)
            def guardar_ajustes_obra(self,ajustes,*,esperados):
                assert p.ajustes == esperados
                p.ajustes = ajustes
            def avisar(self,texto): pass
        modulo.revision_oficial_boe(Contexto())
    with pytest.raises(api.ErrorComplemento,match="unidades existentes"):
        registrar("NUEVAS",0.24,_confirmacion_modificado(sin_unidades_nuevas=False))
    registrar("PROV-MOD",0.24,_confirmacion_modificado())
    contrato,registros = modulo._contrato_y_registros(p.ajustes)
    movs = modulo._movimientos_cert(p.ajustes,contrato,registros)
    co = movs[-1]["revision"]["control_ordinario"]
    assert co["maximo"] == "12.85"
    assert co["contexto_modificado"]["importe_inicial"] == "107.10"
    assert co["contexto_modificado"]["importe_actualizado"] == "127.10"
    assert co["contexto_modificado"]["modificaciones_netas"] == "20.00"
    assert len(co["contexto_modificado"]["movimientos"]) == 1
    assert movs[-1]["revision"]["calculado"] == "0.24"
    # Una reducción posterior no altera la revisión provisional archivada.
    _anadir_mov(modulo,p,"modificacion",_datos_mov("MOD-2",base=-30))
    serie[0] += "Materiales electrónicos;2026M01;120\n"
    registrar("DEF-MOD",0.48,_confirmacion_modificado())
    movs = modulo._movimientos_cert(p.ajustes,contrato,registros)
    assert movs[1]["revision"]["control_ordinario"] == co
    nuevo = movs[-1]["revision"]["control_ordinario"]
    assert nuevo["maximo"] == "12.85"
    assert nuevo["contexto_modificado"]["importe_actualizado"] == "97.10"
    assert nuevo["contexto_modificado"]["modificaciones_netas"] == "-10.00"
    assert movs[-1]["base"] == "0.24"
    assert _conciliacion(modulo,p)["Revisión de precios sin IVA"] == 0.48
    assert p.ajustes["cert_registro_1"] == original
    assert any("Contrato modificado: variaciones" in b.texto for b in modulo.revision_precios(p).bloques
               if isinstance(b,api.Parrafo))
    # No se acepta un contexto importado que reescriba el presupuesto original.
    d = json.loads(p.ajustes["cert_movimiento_4"])
    d["revision"]["control_ordinario"]["contexto_modificado"]["importe_inicial"] = "97.10"
    p.ajustes["cert_movimiento_4"] = modulo._json_cert(d)
    with pytest.raises(api.ErrorComplemento,match="contexto de modificaciones"):
        modulo._movimientos_cert(p.ajustes,contrato,registros)


def test_control_modificado_reversion_y_bloqueo_rectificacion(modulo):
    p = _obra_movimientos(modulo)
    m = _anadir_mov(modulo,p,"modificacion",_datos_mov("MOD",base=20))
    _anadir_mov(modulo,p,"",_datos_mov("REV-MOD"),anula=m["numero"])
    contrato,registros = modulo._contrato_y_registros(p.ajustes)
    movs = modulo._movimientos_cert(p.ajustes,contrato,registros)
    contexto = modulo._contexto_modificado(_confirmacion_modificado(),contrato,movs)
    assert contexto["importe_actualizado"] == "107.10"
    assert contexto["modificaciones_netas"] == "0.00"
    assert len(contexto["movimientos"]) == 2
    modulo._validar_contexto_modificado({"contexto_modificado":contexto},contrato,movs)
    with pytest.raises(api.ErrorComplemento):
        modulo._validar_contexto_modificado({},contrato,movs)
    _anadir_mov(modulo,p,"rectificacion",_datos_mov("RECT",certificacion=1,base=2))
    movs = modulo._movimientos_cert(p.ajustes,contrato,registros)
    with pytest.raises(api.ErrorComplemento,match="rectificados"):
        modulo._validar_contexto_modificado({"contexto_modificado":contexto},contrato,movs)


def _obra_unidades_nuevas(modulo):
    p = _obra_movimientos(modulo)
    _anadir_mov(modulo,p,"modificacion",{**_datos_mov("MOD-UN",base=40),"fecha":"2024-10-01"})
    return p


def _datos_unidad(**cambios):
    return {**dict(modificacion=1,unidad="N01",referencia="Precio nuevo aprobado N01",
                  importe_unidad=20,regimen="LCSP: un año",precio_actualizado=True,
                  criterio_confirmado=True,desglose_confirmado=True,sin_demora=True,
                  ejecucion=[dict(certificacion=1,base=15)]),**cambios}


def test_control_unidad_nueva_umbral_independiente(modulo):
    p = _obra_unidades_nuevas(modulo)
    contrato,registros = modulo._contrato_y_registros(p.ajustes)
    movs = modulo._movimientos_cert(p.ajustes,contrato,registros)
    u = modulo._control_nueva_unidad(_datos_unidad(),registros,movs,1,11,"2026-01")
    assert u["maximo"] == "11.00"
    assert u["limite"] == "2025-10-01"
    assert u["fecha_base"] == "2024-10-01"
    assert u["anterior"] == "0.00"
    assert u["ejecucion"] == [dict(certificacion=1,base="15.00")]
    for d,base in [(_datos_unidad(),11.01),(_datos_unidad(regimen="LCSP: dos años"),1),
                   (_datos_unidad(criterio_confirmado=False),1),
                   (_datos_unidad(importe_unidad=41),1),
                   (_datos_unidad(ejecucion=[dict(certificacion=1,base=21)]),1),
                   (_datos_unidad(ejecucion=[]),1),
                   (_datos_unidad(ejecucion=[dict(certificacion=1,base=3)]),1)]:
        with pytest.raises(api.ErrorComplemento):
            modulo._control_nueva_unidad(d,registros,movs,1,base,"2026-01")


def test_revision_unidades_nuevas_independientes_regularizacion(modulo,monkeypatch):
    p = _obra_unidades_nuevas(modulo)
    serie = ["Materiales;Periodo;Total\nMateriales electrónicos;2024M10;100\n"
             "Materiales electrónicos;2025M12;110\n"]
    monkeypatch.setattr(modulo,"_leer_ine",lambda ctx: serie[0])
    def registrar(codigo,ejecucion,base,ref,reconocido,importe=20):
        respuestas = iter([
            {**_datos_unidad(unidad=codigo,referencia="Precio nuevo aprobado "+codigo,
                              importe_unidad=importe),"modificacion":"1","certificacion":"1",
             "revisable":base,"formula":"272 — Telecomunicaciones móviles: instalaciones",
             "orden_base":"","orden_mes":"","provisional":True},
            dict(ejecucion=[dict(certificacion=1,base=ejecucion)],desglose_confirmado=True),
            dict(reconocido_base=reconocido,reconocido_iva=0,fecha="2026-02-10",
                 referencia=ref,motivo="Prueba",confirmado=True)
        ])
        class Contexto:
            presupuesto = p
            def preguntar(self,texto): return True
            def pedir_datos(self,*args,**kwargs): return next(respuestas)
            def guardar_ajustes_obra(self,ajustes,*,esperados):
                assert p.ajustes == esperados
                p.ajustes = ajustes
            def avisar(self,texto): pass
        modulo.revision_unidades_nuevas(Contexto())
    registrar("N01",15,10,"PROV-N01",0.24)
    registrar("N02",10,5,"PROV-N02",0.12)
    contrato,registros = modulo._contrato_y_registros(p.ajustes)
    movs = modulo._movimientos_cert(p.ajustes,contrato,registros)
    assert movs[-2]["revision"]["control_nueva_unidad"]["maximo"] == "11.00"
    assert movs[-1]["revision"]["control_nueva_unidad"]["maximo"] == "6.00"
    assert _conciliacion(modulo,p)["Revisión de precios sin IVA"] == 0.36
    with pytest.raises(api.ErrorComplemento,match="suma de importes"):
        registrar("N03",3,1,"EXCESO",0.02,importe=5)
    serie[0] += "Materiales electrónicos;2026M01;120\n"
    registrar("N01",15,10,"DEF-N01",0.48)
    assert _conciliacion(modulo,p)["Revisión de precios sin IVA"] == 0.60
    movs = modulo._movimientos_cert(p.ajustes,contrato,registros)
    assert movs[-1]["base"] == "0.24"
    with pytest.raises(api.ErrorComplemento,match="histórica"):
        registrar("N02",11,5,"ALTERADO",0.24)
    with pytest.raises(api.ErrorComplemento,match="unidades nuevas"):
        _anadir_mov(modulo,p,"revision",_datos_mov("GLOBAL",certificacion=1,revision=_datos_revision(revisable=5)))
    with pytest.raises(api.ErrorComplemento,match="Revierta primero"):
        _anadir_mov(modulo,p,"",_datos_mov("REV-MOD"),anula=1)
    assert any("Revisión diferenciada" in b.texto for b in modulo.revision_precios(p).bloques
               if isinstance(b,api.Titulo))
    _anadir_mov(modulo,p,"",{**_datos_mov("REV-DEF-N01"),"fecha":"2026-02-11"},anula=4)
    assert _conciliacion(modulo,p)["Revisión de precios sin IVA"] == 0.36


def test_unidad_nueva_no_se_solapa_con_revision_global(modulo):
    p = _obra_unidades_nuevas(modulo)
    _anadir_mov(modulo,p,"revision",_datos_mov("GLOBAL",certificacion=1,revision=_datos_revision()))
    contrato,registros = modulo._contrato_y_registros(p.ajustes)
    movs = modulo._movimientos_cert(p.ajustes,contrato,registros)
    with pytest.raises(api.ErrorComplemento,match="revisión global activa"):
        modulo._control_nueva_unidad(_datos_unidad(),registros,movs,1,1,"2026-01")


def test_reparto_original_excluye_todas_las_unidades_nuevas(modulo):
    p = _obra_unidades_nuevas(modulo)
    contrato,registros = modulo._contrato_y_registros(p.ajustes)
    movs = modulo._movimientos_cert(p.ajustes,contrato,registros)
    d = dict(referencia="Relación valorada separada",confirmado=True,criterio_inicial=True,
             filas=[dict(certificacion=1,original=24.27,nuevas=10)])
    r = modulo._reparto_original(d,contrato,registros,movs,1)
    orig = modulo._registros_originales({"reparto_original":r},contrato,registros,movs,1)
    control = modulo._control_revision_ordinaria({**_control_boe(),"revisable":2.85},orig[0],contrato,orig)
    assert control["maximo"] == "2.85"
    with pytest.raises(api.ErrorComplemento):
        modulo._control_revision_ordinaria({**_control_boe(),"revisable":2.86},orig[0],contrato,orig)
    with pytest.raises(api.ErrorComplemento,match="conciliar"):
        modulo._reparto_original({**d,"filas":[dict(certificacion=1,original=24.28,nuevas=10)]},
                                  contrato,registros,movs,1)


def test_coexisten_revision_original_y_unidad_nueva(modulo,monkeypatch):
    p = _obra_unidades_nuevas(modulo)
    serie = ["Materiales;Periodo;Total\nMateriales electrónicos;2024M10;100\n"
             "Materiales electrónicos;2025M12;110\n"]
    monkeypatch.setattr(modulo,"_leer_ine",lambda ctx: serie[0])
    def contexto(respuestas):
        respuestas = iter(respuestas)
        class Contexto:
            presupuesto = p
            def preguntar(self,texto): return True
            def pedir_datos(self,*args,**kwargs): return next(respuestas)
            def guardar_ajustes_obra(self,ajustes,*,esperados):
                assert p.ajustes == esperados
                p.ajustes = ajustes
            def avisar(self,texto): pass
        return Contexto()
    def documento(ref,reconocido):
        return dict(reconocido_base=reconocido,reconocido_iva=0,fecha="2026-02-10",
                    referencia=ref,motivo="Prueba",confirmado=True)
    def original(ref,reconocido,nuevas=10):
        modulo.revision_oficial_boe(contexto([
            {**_control_boe(),"certificacion":"1","revisable":2,
             "formula":"272 — Telecomunicaciones móviles: instalaciones","orden_base":"","orden_mes":"",
             "provisional":True,"separar_original":True},
            dict(referencia="Relación valorada separada",confirmado=True,criterio_inicial=True,
                 filas=[dict(certificacion=1,original=round(34.27-nuevas,2),nuevas=nuevas)]),
            documento(ref,reconocido)]))
    def unidad(ref,reconocido,ejecucion=10):
        modulo.revision_unidades_nuevas(contexto([
            {**_datos_unidad(importe_unidad=20),"modificacion":"1","certificacion":"1",
             "revisable":5,"formula":"272 — Telecomunicaciones móviles: instalaciones",
             "orden_base":"","orden_mes":"","provisional":True},
            dict(ejecucion=[dict(certificacion=1,base=ejecucion)],desglose_confirmado=True),
            documento(ref,reconocido)]))
    original("ORIG-PROV",0.05)
    with pytest.raises(api.ErrorComplemento,match="reparto documentado"):
        unidad("N-EXCESO",0.12,11)
    unidad("N-PROV",0.12)
    assert _conciliacion(modulo,p)["Revisión de precios sin IVA"] == 0.17
    serie[0] += "Materiales electrónicos;2026M01;120\n"
    original("ORIG-DEF",0.10)
    unidad("N-DEF",0.24)
    assert _conciliacion(modulo,p)["Revisión de precios sin IVA"] == 0.34
    contrato,registros = modulo._contrato_y_registros(p.ajustes)
    movs = modulo._movimientos_cert(p.ajustes,contrato,registros)
    assert movs[-2]["base"] == "0.05"
    assert movs[-1]["base"] == "0.12"
    assert movs[-2]["revision"]["control_ordinario"]["maximo"] == "2.85"
    assert movs[-1]["revision"]["control_nueva_unidad"]["maximo"] == "6.00"
    with pytest.raises(api.ErrorComplemento,match="reparto histórico"):
        original("ALTERADO",0.10,9)
    assert any("Revisión exclusiva de obra original" in b.texto for b in modulo.revision_precios(p).bloques
               if isinstance(b,api.Parrafo))
    _anadir_mov(modulo,p,"",{**_datos_mov("REV-ORIG-DEF"),"fecha":"2026-02-11"},anula=4)
    assert _conciliacion(modulo,p)["Revisión de precios sin IVA"] == 0.29
    assert _conciliacion(modulo,p)["Base sin IVA acumulada rectificada"] == 34.27


def _obra_unidad_mixta(modulo):
    p = _obra_mixta(modulo)
    _anadir_mov(modulo,p,"modificacion",{**_datos_mov("MOD-MIX",base=40),"fecha":"2024-12-15"})
    return p


def _tramos_nueva():
    return [dict(mes="2025-12",antes=2,despues=1),
            dict(mes="2026-01",antes=0,despues=8),
            dict(mes="2026-02",antes=0,despues=4)]


def test_unidad_nueva_periodo_mixto_y_demora(modulo):
    p = _obra_unidad_mixta(modulo)
    contrato,registros = modulo._contrato_y_registros(p.ajustes)
    movs = modulo._movimientos_cert(p.ajustes,contrato,registros)
    d = _datos_unidad(tramos_confirmados=True,referencia_tramos="Mediciones N01",
                      tramos_unidad=_tramos_nueva(),sin_demora=False,
                      demora_documentada=True,mes_previsto="2025-12")
    u = modulo._control_nueva_unidad(d,registros,movs,1,7,"2026-01")
    assert u["maximo"] == "7.00"
    assert u["anterior_tramo"] == "3.00"
    assert u["importe_tramo"] == "8.00"
    assert u["limite"] == "2025-12-15"
    assert u["mes_previsto"] == "2025-12"
    for cambio,base,mes in [(dict(),7.01,"2026-01"),
            (dict(tramos_confirmados=False),1,"2026-01"),
            (dict(demora_documentada=False),1,"2026-01"),
            (dict(mes_previsto="2026-01"),1,"2026-01"),
            (dict(sin_demora=True),0.01,"2025-12"),
            (dict(sin_demora=True,tramos_unidad=[dict(mes="2025-12",antes=2,despues=1),
                dict(mes="2026-01",antes=1,despues=7),dict(mes="2026-02",antes=0,despues=4)]),1,"2026-01")]:
        with pytest.raises(api.ErrorComplemento):
            modulo._control_nueva_unidad({**d,**cambio},registros,movs,1,base,mes)
    assert modulo._control_nueva_unidad({**d,"sin_demora":True},registros,movs,1,4,"2026-02")["maximo"] == "4.00"


def test_flujo_unidad_mixta_demora_provisional_y_definitiva(modulo,monkeypatch):
    p = _obra_unidad_mixta(modulo)
    serie = ["Materiales;Periodo;Total\nMateriales electrónicos;2024M12;100\n"
             "Materiales electrónicos;2025M12;110\n"]
    monkeypatch.setattr(modulo,"_leer_ine",lambda ctx: serie[0])
    def registrar(ref,reconocido,tramos,mes="2026-01",base=5,demora=True):
        respuestas = iter([
            {**_datos_unidad(),"modificacion":"1","certificacion":"1","revisable":base,
             "formula":"272 — Telecomunicaciones móviles: instalaciones","orden_base":"","orden_mes":"",
             "provisional":True,"sin_demora":not demora,"demora_documentada":demora,
             "mes_previsto":"2025-12","orden_previsto":""},
            dict(ejecucion=[dict(certificacion=1,base=15)],desglose_confirmado=True),
            dict(mes=mes,referencia_tramos="Mediciones N01",tramos_unidad=tramos,tramos_confirmados=True),
            dict(reconocido_base=reconocido,reconocido_iva=0,fecha="2026-03-10",
                 referencia=ref,motivo="Prueba",confirmado=True)
        ])
        class Contexto:
            presupuesto = p
            def preguntar(self,texto): return True
            def pedir_datos(self,*args,**kwargs): return next(respuestas)
            def guardar_ajustes_obra(self,ajustes,*,esperados):
                assert p.ajustes == esperados
                p.ajustes = ajustes
            def avisar(self,texto): pass
        modulo.revision_unidades_nuevas(Contexto())
    registrar("N-PROV",0.12,_tramos_nueva())
    serie[0] += "Materiales electrónicos;2026M01;105\nMateriales electrónicos;2026M02;120\n"
    registrar("N-DEF",0.06,_tramos_nueva())
    registrar("FEB",0.19,_tramos_nueva(),mes="2026-02",base=4,demora=False)
    contrato,registros = modulo._contrato_y_registros(p.ajustes)
    movs = modulo._movimientos_cert(p.ajustes,contrato,registros)
    assert movs[1]["revision"]["situacion"] == "Provisional"
    assert movs[2]["revision"]["situacion"] == "Definitiva"
    assert movs[2]["base"] == "-0.06"
    assert movs[2]["revision"]["kt"] == "1.012000000000"
    assert movs[3]["revision"]["control_nueva_unidad"]["maximo"] == "4.00"
    assert _conciliacion(modulo,p)["Revisión de precios sin IVA"] == 0.25
    cambiado = _tramos_nueva()
    cambiado[0]["despues"] = 2
    cambiado[1]["despues"] = 7
    with pytest.raises(api.ErrorComplemento,match="desglose temporal histórico"):
        registrar("ALTERADO",0.06,cambiado)
    assert any("Demora imputable de la unidad" in b.texto for b in modulo.revision_precios(p).bloques
               if isinstance(b,api.Parrafo))
    assert any("Desglose temporal de la unidad" in b.texto for b in modulo.revision_precios(p).bloques
               if isinstance(b,api.Parrafo))


def _obra_excepcional(modulo):
    import calendar
    p = _obra_movimientos(modulo)
    r = json.loads(p.ajustes["cert_registro_1"])
    p.ajustes["cert_adjudicacion_sin_iva"] = "200.00"
    r["contrato"]["cert_adjudicacion_sin_iva"] = "200.00"
    for n, mes in enumerate(range(2,6),1):
        fila = {**r,"numero":n,"desde":f"2022-{mes:02d}-01",
                "hasta":f"2022-{mes:02d}-{calendar.monthrange(2022,mes)[1]:02d}"}
        p.ajustes["cert_registro_"+str(n)] = modulo._json_cert(fila)
    return p


def _datos_excepcional_prueba(**kw):
    d=dict(ambito="Estatal",formalizacion="2022-01-01",fin_ofertas="2021-12-01",
           solicitud="2022-03-15",aprobacion_final="2022-06-15",con_formula=False,
           supuesto_art6="En ejecución, licitación, adjudicación o formalización a 02/03/2022",
           duracion_meses=4,materiales_ampliados=True,formula="171",referencia="Expediente histórico",
           impacto_desde="2022-02",impacto_hasta="2022-05",obra_publica=True,
           regimen_confirmado=True,archivo_completo=True,formula_confirmada=True)
    return {**d,**kw}


def _serie_excepcional(modulo, siderurgicos=110, energia=500, cemento=100):
    from decimal import Decimal as D
    f=modulo._catalogo_obras_boe()["171"]
    serie={}
    for m in ("2022-01","2022-02","2022-03","2022-04","2022-05"):
        for k in f["pesos"]:
            serie[m,k]=D(100 if m=="2022-01" else {"S":siderurgicos,"E":energia,"C":cemento}.get(k,100))
    return serie


def test_excepcional_umbral_estricto_y_tope(modulo):
    p=_obra_excepcional(modulo)
    contrato,registros=modulo._contrato_y_registros(p.ajustes)
    d=modulo._datos_excepcional(_datos_excepcional_prueba(),contrato,registros,[])
    assert d["mes_base"]=="2022-01"
    r=modulo._calcular_excepcional(d,_serie_excepcional(modulo))
    assert r["base_impacto"]=="137.08"
    assert r["porcentaje"]=="5.000000"
    assert r["supera"] is False
    assert r["propuesta"]=="0.00"
    r=modulo._calcular_excepcional(d,_serie_excepcional(modulo,200))
    assert r["supera"] is True
    assert r["cuantia_bruta"]=="68.54"
    assert r["tope"]=="40.00"
    assert r["propuesta"]=="40.00"
    assert "E" not in r["formula_cuantia"]["pesos"]
    assert set(r["formula_impacto"]["pesos"]) <= modulo._MATERIALES_AMPLIADOS
    # El aumento de energía no altera ninguna de las dos cuantías.
    assert r==modulo._calcular_excepcional(d,_serie_excepcional(modulo,200,100))


def test_excepcional_materiales_ampliados_y_corte(modulo):
    p=_obra_excepcional(modulo)
    contrato,registros=modulo._contrato_y_registros(p.ajustes)
    datos=_datos_excepcional_prueba()
    d=modulo._datos_excepcional(datos,contrato,registros,[])
    r=modulo._calcular_excepcional(d,_serie_excepcional(modulo,110,100,200))
    assert r["porcentaje"]=="7.000000" and r["supera"]
    d0=modulo._datos_excepcional({**datos,"materiales_ampliados":False},contrato,registros,[])
    assert not modulo._calcular_excepcional(d0,_serie_excepcional(modulo,110,100,200))["supera"]
    d1=modulo._datos_excepcional({**datos,"con_formula":True,"fin_excepcional":"2022-04-01"},
                                 contrato,registros,[])
    assert [b["cuantia"] for b in d1["bases"]]==[True,True,False,False]
    for cambio in (dict(duracion_meses=3),dict(solicitud="2022-07-01"),
                   dict(impacto_desde="2022-03"),dict(ambito="Comunitat Valenciana"),
                   dict(con_formula=True,fin_excepcional="2022-03-15"),
                   dict(supuesto_art6="Anuncio de licitación",fecha_anuncio="2022-04-01")):
        with pytest.raises(api.ErrorComplemento):
            modulo._datos_excepcional({**datos,**cambio},contrato,registros,[])
    serie=_serie_excepcional(modulo)
    del serie["2022-05","S"]
    with pytest.raises(api.ErrorComplemento,match="Falta índice"):
        modulo._construir_simulacion_excepcional(d,serie,"INE prueba","a"*64)


def test_excepcional_guardado_informe_y_conciliacion(modulo,monkeypatch):
    p=_obra_excepcional(modulo)
    serie=_serie_excepcional(modulo,200)
    nombres=modulo._NOMBRES_MATERIALES
    csv="Materiales;Periodo;Total\n"+"\n".join(
        nombres[k]+";"+m.replace("-","M")+";"+str(v) for (m,k),v in serie.items())
    monkeypatch.setattr(modulo,"_leer_ine",lambda ctx:csv)
    datos=_datos_excepcional_prueba(formula="171 — prueba")
    class Contexto:
        presupuesto=p
        def preguntar(self,texto): return True
        def pedir_datos(self,*args,**kwargs): return datos
        def guardar_ajustes_obra(self,ajustes,*,esperados):
            assert p.ajustes==esperados
            p.ajustes=ajustes
        def avisar(self,texto): pass
    anterior=dict(p.ajustes)
    modulo.simular_revision_excepcional(Contexto())
    assert {k:v for k,v in p.ajustes.items() if k!=modulo._EXCEPCIONAL}==anterior
    sim=json.loads(p.ajustes[modulo._EXCEPCIONAL])
    assert sim["resultado"]["propuesta"]=="40.00"
    doc=modulo.informe_revision_excepcional(p)
    assert any("SIMULACIÓN HISTÓRICA" in b.texto for b in doc.bloques if isinstance(b,api.Parrafo))
    assert not any(k.startswith("cert_movimiento_") for k in p.ajustes)
    sim["resultado"]["propuesta"]="41.00"
    p.ajustes[modulo._EXCEPCIONAL]=modulo._json_cert(sim)
    with pytest.raises(api.ErrorComplemento,match="inconsistente"):
        modulo.informe_revision_excepcional(p)


def _formula_pliego_prueba(**kw):
    return {**dict(referencia="PCAP cláusula 25",documento="Cláusula 25 y justificación de aplicabilidad",
                   fijo="0.5",terminos=[dict(codigo="T",peso="0.4"),dict(codigo="A",peso="0.1")],
                   justificada=True),**kw}


def test_formula_pliego_ponderaciones_y_catalogo_intacto(modulo):
    original=modulo._catalogo_obras_boe()["272"]
    datos=modulo._normalizar_formula_pliego(_formula_pliego_prueba(),"272")
    f=modulo._formula_control_pliego({"formula":"272","formula_pliego":datos})
    assert f["pesos"]=={"A":"0.1","T":"0.4"}
    assert f["fijo"]=="0.5"
    assert modulo._catalogo_obras_boe()["272"]==original
    assert modulo._referencia_formula(f,"272")=="Pliego: PCAP cláusula 25"
    for cambio in (dict(fijo="0.4"),dict(justificada=False),
                   dict(terminos=[dict(codigo="Z",peso="0.5")]),
                   dict(terminos=[dict(codigo="A",peso="0.2"),dict(codigo="A",peso="0.3")])):
        with pytest.raises(api.ErrorComplemento):
            modulo._normalizar_formula_pliego(_formula_pliego_prueba(**cambio),"272")


def test_revision_oficial_formula_pliego_regularizacion(modulo,monkeypatch):
    p=_obra_movimientos(modulo)
    serie=["Materiales;Periodo;Total\nMateriales electrónicos;2024M10;100\nAluminio;2024M10;100\n"
           "Materiales electrónicos;2025M12;110\nAluminio;2025M12;120\n"]
    monkeypatch.setattr(modulo,"_leer_ine",lambda ctx:serie[0])
    def registrar(ref,reconocido,formula=None):
        d={**_control_boe(),"certificacion":"1",
           "formula":"272 — Telecomunicaciones móviles: instalaciones",
           "orden_base":"","orden_mes":"","provisional":True,
           "personalizar_formula":formula is not None}
        respuestas=iter([d]+([formula] if formula is not None else [])+[
            dict(reconocido_base=reconocido,reconocido_iva=0,fecha="2026-02-10",
                 referencia=ref,motivo="Prueba",confirmado=True)])
        class Contexto:
            presupuesto=p
            def preguntar(self,texto): return True
            def pedir_datos(self,*args,**kwargs): return next(respuestas)
            def guardar_ajustes_obra(self,ajustes,*,esperados):
                assert p.ajustes==esperados
                p.ajustes=ajustes
            def avisar(self,texto): pass
        modulo.revision_oficial_boe(Contexto())
    registrar("PCAP-PROV",0.60,_formula_pliego_prueba())
    serie[0]+="Materiales electrónicos;2026M01;120\nAluminio;2026M01;130\n"
    registrar("PCAP-DEF",1.10,_formula_pliego_prueba())
    contrato,registros=modulo._contrato_y_registros(p.ajustes)
    movs=modulo._movimientos_cert(p.ajustes,contrato,registros)
    assert movs[0]["revision"]["kt"]=="1.060000000000"
    assert movs[1]["revision"]["kt"]=="1.110000000000"
    assert movs[1]["base"]=="0.50"
    assert movs[1]["revision"]["formula"]=="Pliego: PCAP cláusula 25"
    assert _conciliacion(modulo,p)["Revisión de precios sin IVA"]==1.10
    with pytest.raises(api.ErrorComplemento):
        registrar("PCAP-ALTERADA",1.10,_formula_pliego_prueba(fijo="0.6",
            terminos=[dict(codigo="T",peso="0.3"),dict(codigo="A",peso="0.1")]))
    with pytest.raises(api.ErrorComplemento):
        registrar("TIPO",0.48)
    assert any("Fórmula específica del pliego" in b.texto for b in modulo.revision_precios(p).bloques
               if isinstance(b,api.Parrafo))


def test_unidad_nueva_formula_especifica_del_pliego(modulo,monkeypatch):
    p=_obra_unidades_nuevas(modulo)
    monkeypatch.setattr(modulo,"_leer_ine",lambda ctx:
        "Materiales;Periodo;Total\nMateriales electrónicos;2024M10;100\nAluminio;2024M10;100\n"
        "Materiales electrónicos;2026M01;120\nAluminio;2026M01;130\n")
    respuestas=iter([
        {**_datos_unidad(),"modificacion":"1","certificacion":"1","revisable":10,
         "formula":"272 — Telecomunicaciones móviles: instalaciones","orden_base":"","orden_mes":"",
         "personalizar_formula":True},
        dict(ejecucion=[dict(certificacion=1,base=15)],desglose_confirmado=True),
        _formula_pliego_prueba(),
        dict(reconocido_base=1.10,reconocido_iva=0,fecha="2026-02-10",
             referencia="NUEVA-PCAP",motivo="Prueba",confirmado=True)])
    class Contexto:
        presupuesto=p
        def preguntar(self,texto): return True
        def pedir_datos(self,*args,**kwargs): return next(respuestas)
        def guardar_ajustes_obra(self,ajustes,*,esperados):
            assert p.ajustes==esperados
            p.ajustes=ajustes
        def avisar(self,texto): pass
    modulo.revision_unidades_nuevas(Contexto())
    contrato,registros=modulo._contrato_y_registros(p.ajustes)
    movs=modulo._movimientos_cert(p.ajustes,contrato,registros)
    assert movs[-1]["revision"]["kt"]=="1.110000000000"
    assert movs[-1]["revision"]["control_nueva_unidad"]["formula_pliego"]["referencia"]=="PCAP cláusula 25"
    assert _conciliacion(modulo,p)["Revisión de precios sin IVA"]==1.10


def test_excepcional_formula_especifica_proyecto(modulo,monkeypatch):
    p=_obra_excepcional(modulo)
    fp=dict(referencia="Fórmula proyecto",documento="Anejo de justificación de precios",
            fijo="0.3",terminos=[dict(codigo="S",peso="0.4"),dict(codigo="E",peso="0.2"),
                               dict(codigo="C",peso="0.1")],justificada=True)
    nombres=modulo._NOMBRES_MATERIALES
    csv="Materiales;Periodo;Total\n"+"\n".join(
        nombres[k]+";"+m.replace("-","M")+";"+str(v) for m in ("2022-01","2022-02","2022-03","2022-04","2022-05")
        for k,v in (("S",100 if m=="2022-01" else 120),("C",100 if m=="2022-01" else 110)))
    monkeypatch.setattr(modulo,"_leer_ine",lambda ctx:csv)
    respuestas=iter([_datos_excepcional_prueba(formula="171 — prueba",personalizar_formula=True),fp])
    class Contexto:
        presupuesto=p
        def preguntar(self,texto): return True
        def pedir_datos(self,*args,**kwargs): return next(respuestas)
        def guardar_ajustes_obra(self,ajustes,*,esperados):
            assert p.ajustes==esperados
            p.ajustes=ajustes
        def avisar(self,texto): pass
    modulo.simular_revision_excepcional(Contexto())
    sim=json.loads(p.ajustes[modulo._EXCEPCIONAL])
    assert sim["control"]["origen_formula"]=="Proyecto"
    assert sim["resultado"]["porcentaje"]=="9.000000"
    assert sim["resultado"]["cuantia_bruta"]=="12.34"
    assert sim["resultado"]["formula_cuantia"]["fijo"]=="0.5"
    assert set(sim["resultado"]["formula_cuantia"]["pesos"])=={"S","C"}
    assert any("Fórmula específica: Proyecto" in b.texto for b in modulo.informe_revision_excepcional(p).bloques
               if isinstance(b,api.Parrafo))
    contrato,registros=modulo._contrato_y_registros(p.ajustes)
    with pytest.raises(api.ErrorComplemento):
        modulo._datos_excepcional({**sim["control"],"origen_formula":"Pliego"},contrato,registros,[])


def test_calendario_historico_disponibilidad_y_plantas(modulo):
    f={"fijo":"0.5","pesos":{"A":"0.5"}}
    p=modulo._plan_indices_historicos(f,"2024-10","2026-01","2026-02-10",provisional=True)
    assert p["mes_indices_real"]=="2025-03"
    assert {e["orden"] for e in p["indices"]}=={"BOE-A-2025-19087","BOE-A-2025-26654"}
    assert modulo._plan_indices_historicos(f,"2024-10","2026-01","2026-09-17",provisional=True)["mes_indices_real"]=="2025-12"
    assert modulo._plan_indices_historicos(f,"2024-10","2026-01","2026-09-18")["mes_indices_real"]=="2026-01"
    for base,mes,corte,provisional in [
        ("2020-12","2026-01","2026-02-10",True),
        ("2024-10","2026-01","2026-02-10",False),
        ("2025-01","2026-01","2025-10-01",True),
        ("2024-10","2026-01","2026-09-19",True)]:
        with pytest.raises(api.ErrorComplemento):
            modulo._plan_indices_historicos(f,base,mes,corte,provisional=provisional)
    planta={"fijo":"0.5","pesos":{"O":"0.5"}}
    with pytest.raises(api.ErrorComplemento,match="aún no estaban"):
        modulo._plan_indices_historicos(planta,"2024-10","2025-03","2026-04-16")
    plan=modulo._plan_indices_historicos(planta,"2024-10","2025-03","2026-04-17")
    assert all(e["orden"]=="BOE-A-2026-8464" for e in plan["indices"])


def test_revision_historica_boe_provisional_y_definitiva(modulo,monkeypatch):
    p=_obra_movimientos(modulo)
    ordenes={
        "BOE-A-2025-19087":("Oct-24","Nov-24","Dic-24",100),
        "BOE-A-2025-26654":("Ene-25","Feb-25","Mar-25",110),
        "BOE-A-2026-19466":("Ene-26","Feb-26","Mar-26",120)}
    def leer(ctx,orden):
        a,b,c,v=ordenes[orden]
        return ("<p>"+orden+"</p><table><tr><th></th><th>"+a+"</th><th>"+b+"</th><th>"+c+"</th></tr>"
            "<tr><td>A. Aluminio.</td><td>100</td><td>100</td><td>100</td></tr>"
            "<tr><td>T. Materiales electrónicos.</td>"+("<td>"+str(v)+"</td>")*3+"</tr></table>")
    monkeypatch.setattr(modulo,"_leer_boe",leer)
    def registrar(corte,ref,reconocido,fecha):
        respuestas=iter([{**_control_boe(),"certificacion":"1",
            "formula":"272 — Telecomunicaciones móviles: instalaciones","orden_base":"","orden_mes":"",
            "fecha_calculo_boe":corte,"provisional":True},
            dict(reconocido_base=reconocido,reconocido_iva=0,fecha=fecha,referencia=ref,motivo="Prueba",confirmado=True)])
        class Contexto:
            presupuesto=p
            def preguntar(self,texto): return True
            def pedir_datos(self,*args,**kwargs): return next(respuestas)
            def guardar_ajustes_obra(self,ajustes,*,esperados):
                assert p.ajustes==esperados
                p.ajustes=ajustes
            def avisar(self,texto): pass
        modulo.revision_oficial_boe(Contexto())
    registrar("2026-02-10","HIST-PROV",0.24,"2026-02-10")
    registrar("2026-09-18","HIST-DEF",0.48,"2026-09-19")
    contrato,registros=modulo._contrato_y_registros(p.ajustes)
    movs=modulo._movimientos_cert(p.ajustes,contrato,registros)
    assert movs[0]["revision"]["control_ordinario"]["calendario_boe"]["mes_indices_real"]=="2025-03"
    assert movs[1]["base"]=="0.24"
    assert movs[1]["revision"]["situacion"]=="Definitiva"
    assert _conciliacion(modulo,p)["Revisión de precios sin IVA"]==0.48
    with pytest.raises(api.ErrorComplemento):
        registrar("2026-09-18","FECHA-INCORRECTA",0.48,"2026-09-17")
    assert any("Disponibilidad histórica" in b.texto for b in modulo.revision_precios(p).bloques if isinstance(b,api.Parrafo))
    d=json.loads(p.ajustes["cert_movimiento_2"])
    d["revision"]["control_ordinario"]["calendario_boe"]["indices"][0]["publicacion"]="2024-01-01"
    p.ajustes["cert_movimiento_2"]=modulo._json_cert(d)
    with pytest.raises(api.ErrorComplemento,match="histórica"):
        modulo._movimientos_cert(p.ajustes,contrato,registros)


def test_calendario_ampliado_2021_y_cabecera_abril(modulo):
    from decimal import Decimal as D
    f={"fijo":"0.5","pesos":{"A":"0.5"}}
    p=modulo._plan_indices_historicos(f,"2021-01","2021-06","2022-03-15")
    assert p["mes_indices_real"]=="2021-06"
    assert {e["orden"] for e in p["indices"]}=={"BOE-A-2021-21595","BOE-A-2022-4118"}
    assert len(modulo._CALENDARIO_BOE)==21
    p=modulo._plan_indices_historicos(f,"2021-01","2021-06","2022-03-14",provisional=True)
    assert p["mes_indices_real"]=="2021-03"
    html="""<table><tr><th></th><th>Abril-21</th><th>May-21</th><th>Jun-21</th></tr>
        <tr><td>A. Aluminio.</td><td>110,050</td><td>114,917</td><td>118,634</td></tr></table>"""
    assert modulo._parsear_indices_boe(html)["2021-04","A"]==D("110.050")
    assert modulo._publicacion_historica("2021-01","O")==("2026-04-17","BOE-A-2026-8464")


def _sumario_prueba(fecha,items):
    from xml.etree import ElementTree as ET
    raiz=ET.Element("response")
    ET.SubElement(ET.SubElement(raiz,"status"),"code").text="200"
    sumario=ET.SubElement(ET.SubElement(raiz,"data"),"sumario")
    metadatos=ET.SubElement(sumario,"metadatos")
    ET.SubElement(metadatos,"publicacion").text="BOE"
    ET.SubElement(metadatos,"fecha_publicacion").text=fecha.replace("-","")
    departamento=ET.SubElement(ET.SubElement(ET.SubElement(sumario,"diario"),"seccion"),"departamento")
    for orden,titulo in items:
        item=ET.SubElement(departamento,"item")
        ET.SubElement(item,"identificador").text=orden
        ET.SubElement(item,"titulo").text=titulo
    return ET.tostring(raiz,encoding="utf-8")


def test_sumario_boe_fecha_y_filtro(modulo):
    from datetime import date
    fecha=date(2026,9,19)
    titulo="Orden sobre los índices de precios de la mano de obra y materiales, aplicables a la revisión de precios de contratos."
    xml=_sumario_prueba("2026-09-19",[("BOE-A-2026-99991",titulo),("BOE-A-2026-99992","Orden sobre becas")])
    assert modulo._parsear_sumario_indices(xml,fecha)==[("BOE-A-2026-99991",titulo)]
    with pytest.raises(api.ErrorComplemento):
        modulo._parsear_sumario_indices(xml,date(2026,9,20))
    with pytest.raises(api.ErrorComplemento):
        modulo._parsear_sumario_indices(b"<error/>",fecha)


def test_extension_calendario_correccion_y_conservacion(modulo,monkeypatch):
    from datetime import date
    titulo="Orden sobre índices de materiales generales aplicables a la revisión de precios"
    # Documentos ficticios exclusivamente para comprobar el algoritmo.
    ordenes={"BOE-A-2026-99991":("Abr-26","May-26","Jun-26","150"),
             "BOE-A-2026-99992":("Ene-26","Feb-26","Mar-26","130")}
    def sumario(fecha):
        return {date(2026,9,20):[("BOE-A-2026-99991",titulo)],
                date(2026,9,22):[("BOE-A-2026-99992","Corrección: "+titulo)]}.get(fecha,[])
    def leer(ctx,orden):
        a,b,c,v=ordenes[orden]
        return ("<p>"+orden+"</p><table><tr><th></th><th>"+a+"</th><th>"+b+"</th><th>"+c+"</th></tr>"
            "<tr><td>A. Aluminio.</td>"+("<td>"+v+"</td>")*3+"</tr></table>")
    monkeypatch.setattr(modulo,"_leer_sumario_indices",sumario)
    monkeypatch.setattr(modulo,"_leer_boe",leer)
    ext1,_=modulo._ampliar_calendario_boe(None,None,"2026-09-20")
    ext2,nuevas=modulo._ampliar_calendario_boe(None,ext1,"2026-09-22")
    assert ext1["hasta"]=="2026-09-20" and len(ext1["ordenes"])==1
    assert len(ext2["ordenes"])==2 and len(nuevas)==1
    assert modulo._publicacion_historica("2026-01","A","2026-09-21",ext2)==("2026-09-18","BOE-A-2026-19466")
    assert modulo._publicacion_historica("2026-01","A","2026-09-22",ext2)==("2026-09-22","BOE-A-2026-99992")
    f={"fijo":"0.5","pesos":{"A":"0.5"}}
    plan1=modulo._plan_indices_historicos(f,"2026-01","2026-06","2026-09-20",extension=ext1)
    plan2=modulo._plan_indices_historicos(f,"2026-01","2026-06","2026-09-22",extension=ext2)
    assert plan1["indices"][0]["orden"]=="BOE-A-2026-19466"
    assert plan2["indices"][0]["orden"]=="BOE-A-2026-99992"
    assert plan1["extension"]==ext1
    b,a,pr,cal=modulo._fuentes_boe_historicas(None,f,"2026-01","2026-06","2026-09-22",extension=ext2)
    assert b["2026-01","A"]==130 and a["2026-06","A"]==150
    assert cal["extension"]==ext2
    with pytest.raises(api.ErrorComplemento):
        modulo._plan_indices_historicos(f,"2026-01","2026-06","2026-09-23",extension=ext2)
    monkeypatch.setattr(modulo,"_leer_sumario_indices",lambda fecha:[("BOE-A-2026-99993",titulo)])
    monkeypatch.setattr(modulo,"_leer_boe",lambda ctx,orden:orden)
    with pytest.raises(api.ErrorComplemento,match="manualmente"):
        modulo._ampliar_calendario_boe(None,ext2,"2026-09-23")
    assert len(ext2["ordenes"])==2


def test_fuentes_oficiales_en_linea_sumario_y_orden_2021(modulo):
    import os
    from datetime import date
    from decimal import Decimal as D
    from urllib.request import Request, urlopen
    if os.environ.get("VALIDAR_FUENTES_ESPANA")!="1":
        pytest.skip("Validación externa opcional en CI")
    try:
        req=Request("https://www.boe.es/datosabiertos/api/boe/sumario/20220315",
                    headers={"Accept":"application/xml"})
        with urlopen(req,timeout=15) as respuesta:
            xml=respuesta.read(8_000_001)
        html=modulo._descargar_boe("BOE-A-2022-4118")
    except (OSError,api.ErrorComplemento):
        pytest.skip("Fuentes públicas no accesibles desde el ejecutor")
    assert len(xml)<=8_000_000
    items=modulo._parsear_sumario_indices(xml,date(2022,3,15))
    assert "BOE-A-2022-4118" in dict(items)
    indices=modulo._parsear_indices_boe(html)
    assert indices["2021-04","A"]==D("110.050")
    assert indices["2021-06","A"]==D("118.634")


def test_extension_rechaza_dos_ordenes_mismo_dia(modulo):
    a=dict(orden="BOE-A-2026-99991",publicacion="2026-09-20",sha256="a"*64,claves=["2026-01:A"])
    b={**a,"orden":"BOE-A-2026-99992"}
    with pytest.raises(api.ErrorComplemento,match="mismo día"):
        modulo._validar_extension_boe(dict(version=1,hasta="2026-09-20",ordenes=[a,b]))


def _datos_abono(**kw):
    d=dict(tipo="Materiales acopiados",lote="AC-01",certificacion=0,
           valoracion_ref="Valoración DF",recuperable=False,modo_coste="Coste inicial de proyecto",
           coste_inicial=30,coef=0.9,gg=13,bi=6,credito_base=100,credito_total=121,
           base=20,iva=4.2,garantia_ref="AV-01",garantia=24.2,plan="Plan aprobado 1",
           pliego=True,autorizacion=True,posesion=True,recepcion=True,conservacion=True,
           plan_confirmado=True,no_solapado=True,fecha="2025-12-01",
           referencia="AB-01",motivo="Materiales útiles",confirmado=True)
    return {**d,**kw}


def test_limites_abonos_reglamentarios(modulo):
    assert modulo._limite_abono(_datos_abono())["maximo"]=="24.09"
    assert modulo._limite_abono(_datos_abono(credito_base=10))["maximo"]=="10.00"
    with pytest.raises(api.ErrorComplemento,match="50 %"):
        modulo._limite_abono(_datos_abono(modo_coste="Dirección de obra",precio_unidades=50))
    assert modulo._limite_abono(_datos_abono(tipo="Instalaciones",amortizacion_fiscal=30,pendiente=40))["maximo"]=="20.00"
    assert modulo._limite_abono(_datos_abono(tipo="Equipos",amortizacion_fiscal=30,pendiente=40))["maximo"]=="8.00"
    assert modulo._limite_abono(_datos_abono(tipo="Equipos",amortizacion_fiscal=5,pendiente=40))["maximo"]=="5.00"


def test_abonos_validacion_y_reintegro(modulo):
    from decimal import Decimal as D
    p=_obra_movimientos(modulo)
    contrato,registros=modulo._contrato_y_registros(p.ajustes)
    def validar(d,previos,clase="abono"):
        return modulo._validar_abono({**d,"numero":len(previos)+1,"version":1,"contrato":contrato,"clase":clase},contrato,registros,previos)
    for cambio in (dict(base=24.10,garantia=100),dict(garantia=24.19),
                   dict(autorizacion=False),dict(plan_confirmado=False),dict(credito_total=24.19)):
        with pytest.raises(api.ErrorComplemento):
            validar(_datos_abono(**cambio),[])
    a=validar(_datos_abono(),[])
    assert a["maximo"]=="24.09"
    assert modulo._saldo_abono([a],1)==(D("20"),D("4.2"))
    for cambio in (dict(referencia="OTRO"),dict(referencia="OTRO",lote="AC-02")):
        with pytest.raises(api.ErrorComplemento):
            validar(_datos_abono(**cambio),[a])
    r=dict(abono=1,certificacion=1,base=12,iva=2.52,plan_aplicado=True,
           fecha="2026-02-05",referencia="RE-1",motivo="Deducción",confirmado=True)
    b=validar(r,[a],"reintegro")
    assert modulo._saldo_abono([a,b],1)==(D("8"),D("1.68"))
    assert modulo._totales_abonos([a,b])==(D("8"),D("1.68"))
    for cambio in (dict(base=8.01),dict(base=8,iva=1.67),dict(fecha="2025-11-30"),
                   dict(certificacion=0),dict(plan_aplicado=False)):
        with pytest.raises(api.ErrorComplemento):
            validar({**r,"referencia":"RE-2",**cambio},[a,b],"reintegro")
    ultimo=validar({**r,"referencia":"RE-2","base":8,"iva":1.68},[a,b],"reintegro")
    assert modulo._totales_abonos([a,b,ultimo])==(D(0),D(0))
    p.ajustes.update({modulo._ABONO+str(x["numero"]):modulo._json_cert(x) for x in (a,b,ultimo)})
    assert modulo._abonos_cuenta(p.ajustes,contrato,registros)==[a,b,ultimo]
    assert any("Saldo conjunto" in x.texto for x in modulo.informe_abonos_cuenta(p).bloques if isinstance(x,api.Titulo))
    a["maximo"]="999"
    p.ajustes[modulo._ABONO+"1"]=modulo._json_cert(a)
    with pytest.raises(api.ErrorComplemento,match="inconsistente"):
        modulo._abonos_cuenta(p.ajustes,contrato,registros)


def test_abonos_flujo_acciones_y_conciliacion(modulo):
    p=_obra_movimientos(modulo)
    original=dict(p.ajustes)
    d=_datos_abono()
    respuestas=iter([{**d,"certificacion":"0"},d,
        dict(abono="1 — AC-01; saldo 20.00 €",certificacion="1",base=12,iva=2.52,plan_aplicado=True,
             fecha="2026-02-05",referencia="RE-01",motivo="Deducción",confirmado=True)])
    class Contexto:
        presupuesto=p
        def pedir_datos(self,*args,**kwargs): return next(respuestas)
        def preguntar(self,texto): return True
        def guardar_ajustes_obra(self,ajustes,*,esperados):
            assert p.ajustes==esperados
            p.ajustes=ajustes
        def avisar(self,texto): pass
    ctx=Contexto()
    modulo.registrar_abono_cuenta(ctx)
    modulo.amortizar_abono_cuenta(ctx)
    assert {k:v for k,v in p.ajustes.items() if not k.startswith(modulo._ABONO)}==original
    doc=modulo.seguimiento_contrato(p)
    assert any("Conciliación auxiliar de abonos" in x.texto for x in doc.bloques if isinstance(x,api.Titulo))
    tablas=[b for b in doc.bloques if isinstance(b,api.Tabla)]
    assert tablas[-1].filas[-1][1]==51.15


def test_plan_y_garantia_abono(modulo):
    from decimal import Decimal as D
    p=_obra_movimientos(modulo)
    contrato,registros=modulo._contrato_y_registros(p.ajustes)
    movs=[]
    def registrar(clase,d):
        x=modulo._validar_abono({**d,"numero":len(movs)+1,"version":1,"contrato":contrato,"clase":clase},contrato,registros,movs)
        movs.append(x)
        return x
    def doc(ref,fecha,**kw):
        return dict(referencia=ref,fecha=fecha,motivo="Prueba",confirmado=True,abono=1,**kw)
    registrar("abono",_datos_abono())
    plazos=[dict(fecha="2026-02-05",base=12,iva=2.52),dict(fecha="2026-03-05",base=8,iva=1.68)]
    with pytest.raises(api.ErrorComplemento,match="suma del plan"):
        registrar("plan",doc("P0","2025-12-02",acuerdo_plan=True,plazos=plazos[:1]))
    registrar("plan",doc("P1","2025-12-02",acuerdo_plan=True,plazos=plazos))
    r=doc("R1","2026-02-05",certificacion=1,base=12,iva=2.52,plan_aplicado=True)
    with pytest.raises(api.ErrorComplemento,match="anticipado"):
        registrar("reintegro",{**r,"base":20,"iva":4.2})
    with pytest.raises(api.ErrorComplemento,match="liberable"):
        registrar("liberacion",doc("G0","2026-02-05",importe=1,cancelacion_acreditada=True))
    registrar("reintegro",r)
    assert modulo._saldo_abono(movs,1)==(D("8"),D("1.68"))
    assert modulo._totales_abonos(movs)==(D("8"),D("1.68"))
    with pytest.raises(api.ErrorComplemento,match="liberable"):
        registrar("liberacion",doc("G0","2026-02-06",importe=14.53,cancelacion_acreditada=True))
    registrar("liberacion",doc("G1","2026-02-06",importe=14.52,cancelacion_acreditada=True))
    assert modulo._garantia_cancelada(movs,1)==D("14.52")
    with pytest.raises(api.ErrorComplemento,match="dependientes"):
        registrar("reversion",doc("X1","2026-02-07",anula=3))
    registrar("plan",doc("P2","2026-02-07",acuerdo_plan=True,plazos=[dict(fecha="2026-03-10",base=8,iva=1.68)]))
    registrar("reintegro",doc("R2","2026-02-08",certificacion=1,base=8,iva=1.68,plan_aplicado=True,
                              anticipo_autorizado=True,acuerdo_anticipo="Acuerdo órgano contratación"))
    registrar("liberacion",doc("G2","2026-02-09",importe=9.68,cancelacion_acreditada=True))
    assert modulo._totales_abonos(movs)==(D(0),D(0))
    assert modulo._garantia_cancelada(movs,1)==D("24.2")
    p.ajustes.update({modulo._ABONO+str(x["numero"]):modulo._json_cert(x) for x in movs})
    assert modulo._abonos_cuenta(p.ajustes,contrato,registros)==movs
    informe=modulo.informe_abonos_cuenta(p)
    assert any("Plan vigente" in b.texto for b in informe.bloques if isinstance(b,api.Titulo))


def test_reversion_abono_reintegro_sin_dependencias(modulo):
    from decimal import Decimal as D
    p=_obra_movimientos(modulo)
    contrato,registros=modulo._contrato_y_registros(p.ajustes)
    movs=[]
    def registrar(clase,d):
        x=modulo._validar_abono({**d,"numero":len(movs)+1,"version":1,"contrato":contrato,"clase":clase},contrato,registros,movs)
        movs.append(x)
    registrar("abono",_datos_abono())
    registrar("reintegro",dict(abono=1,certificacion=1,base=12,iva=2.52,plan_aplicado=True,
         fecha="2026-02-05",referencia="R1",motivo="Deducción",confirmado=True))
    registrar("reversion",dict(abono=1,anula=2,fecha="2026-02-06",referencia="X1",motivo="Rectificación",confirmado=True))
    assert modulo._saldo_abono(movs,1)==(D(20),D("4.20"))
    assert modulo._totales_abonos(movs)==(D(20),D("4.20"))
    registrar("reversion",dict(abono=1,anula=1,fecha="2026-02-07",referencia="X2",motivo="Rectificación",confirmado=True))
    assert modulo._totales_abonos(movs)==(D(0),D(0))
    assert modulo._saldo_abono(movs,1)==(D(0),D(0))
    assert len(movs)==4
    p.ajustes.update({modulo._ABONO+str(x["numero"]):modulo._json_cert(x) for x in movs})
    assert modulo._abonos_cuenta(p.ajustes,contrato,registros)==movs


def test_revision_abonos_liquido_acumulado_y_reintegro(modulo,monkeypatch):
    from decimal import Decimal as D
    p=_obra_movimientos(modulo)
    r=json.loads(p.ajustes["cert_registro_1"])
    p.ajustes["cert_registro_2"]=modulo._json_cert({**r,"numero":2,"desde":"2026-02-01","hasta":"2026-02-28"})
    def contexto(respuestas=()):
        it=iter(respuestas)
        class Contexto:
            presupuesto=p
            def pedir_datos(self,*args,**kwargs): return next(it)
            def preguntar(self,texto): return True
            def guardar_ajustes_obra(self,ajustes,*,esperados):
                assert p.ajustes==esperados
                p.ajustes=ajustes
            def avisar(self,texto): pass
        return Contexto()
    modulo._guardar_abono(contexto(),p,"abono",_datos_abono(certificacion=1,fecha="2026-02-01"))
    # Un equipo recuperable no se suma al líquido objeto de revisión.
    modulo._guardar_abono(contexto(),p,"abono",_datos_abono(tipo="Equipos",lote="EQ-1",certificacion=1,
        fecha="2026-02-01",referencia="EQ-1",garantia_ref="AV-EQ",recuperable=True,
        amortizacion_fiscal=10,pendiente=50,base=5,iva=1.05,garantia=6.05))
    monkeypatch.setattr(modulo,"_leer_ine",lambda ctx:
        "Materiales;Periodo;Total\nMateriales electrónicos;2024M10;100\n"
        "Materiales electrónicos;2026M01;110\nMateriales electrónicos;2026M02;120\n")
    def revision(n,base,ref,reconocido):
        datos={**_control_boe(),"certificacion":str(n),"mes":f"2026-{n:02d}",
               "revisable":base,"formula":"272 — Telecomunicaciones móviles: instalaciones",
               "orden_base":"","orden_mes":"","provisional":False}
        modulo.revision_oficial_boe(contexto([datos,
            dict(referencia="Detalle líquido expediente",confirmado=True),
            dict(reconocido_base=reconocido,reconocido_iva=0,
                 fecha="2026-03-05",referencia=ref,motivo="Prueba",confirmado=True)]))
    revision(1,32, "REV-1",0.77)
    contrato,registros=modulo._contrato_y_registros(p.ajustes)
    movs=modulo._movimientos_cert(p.ajustes,contrato,registros)
    co=movs[0]["revision"]["control_ordinario"]
    assert co["maximo"]=="32.85"
    assert co["abonos_revision"]["filas"][0]==dict(certificacion=1,obra="34.27",abonos="20.00",reintegros="0.00",liquido="54.27")
    # El reintegro futuro no altera la primera revisión.
    modulo._guardar_abono(contexto(),p,"reintegro",dict(abono=1,certificacion=2,base=12,iva=2.52,
        plan_aplicado=True,fecha="2026-03-02",referencia="RE-1",motivo="Deducción",confirmado=True))
    revision(2,22.27,"REV-2",1.07)
    movs=modulo._movimientos_cert(p.ajustes,contrato,registros)
    assert movs[0]["revision"]["control_ordinario"]==co
    co2=movs[1]["revision"]["control_ordinario"]
    assert co2["ejecutado_anterior"]=="54.27"
    assert co2["maximo"]=="22.27"
    assert co2["abonos_revision"]["filas"][1]["liquido"]=="22.27"
    assert modulo._totales_revision(movs)==(D("1.84"),D("0"))
    assert any("Base líquida revisable" in b.texto for b in modulo.revision_precios(p).bloques if isinstance(b,api.Parrafo))
    with pytest.raises(api.ErrorComplemento,match="revisiones incompatibles"):
        modulo._guardar_abono(contexto(),p,"abono",_datos_abono(certificacion=1,fecha="2026-03-06",
            lote="AC-02",referencia="AB-02",garantia_ref="AV-02"))
    with pytest.raises(api.ErrorComplemento,match="revisiones incompatibles"):
        modulo._guardar_abono(contexto(),p,"reversion",dict(abono=1,anula=3,fecha="2026-03-06",
            referencia="X-RE",motivo="Reversión",confirmado=True))
    # No se modifica la obra certificada ni se suma el equipo recuperable a la revisión.
    assert sum(m[5] for _,_,m in registros)==D("68.54")
    assert modulo._totales_abonos(modulo._abonos_cuenta(p.ajustes,contrato,registros))==(D("13"),D("2.73"))


def test_abono_independiente_bloquea_revision_automatica(modulo):
    p=_obra_movimientos(modulo)
    contrato,registros=modulo._contrato_y_registros(p.ajustes)
    d=modulo._validar_abono({**_datos_abono(),"numero":1,"version":1,"contrato":contrato,"clase":"abono"},contrato,registros,[])
    with pytest.raises(api.ErrorComplemento,match="independiente"):
        modulo._contexto_abonos_revision(dict(referencia="Detalle",confirmado=True),[d],registros,1)
    p.ajustes[modulo._ABONO+"1"]=modulo._json_cert(d)
    with pytest.raises(api.ErrorComplemento,match="conciliar los abonos"):
        _anadir_mov(modulo,p,"revision",_datos_mov("GLOBAL",certificacion=1,revision=_datos_revision(revisable=5)))


def _datos_deduccion(modulo,**kw):
    return {**dict(certificacion=1,tipo=modulo._TIPOS_DEDUCCION[0],acuerdo="PCAP cláusula 15",
            limite=5.36,importe=3,tasa_garantia=5,complementaria=False,pcap_retencion=True,
            autorizada=True,sin_cambio_iva=True,fecha="2026-02-05",referencia="RET-1",
            motivo="Documento de prueba",confirmado=True),**kw}


def test_deducciones_limites_y_devoluciones(modulo):
    from decimal import Decimal as D
    p=_obra_movimientos(modulo)
    contrato,registros=modulo._contrato_y_registros(p.ajustes)
    movs=[]
    def registrar(clase,datos):
        d=modulo._validar_deduccion({**datos,"clase":clase,"version":1,"numero":len(movs)+1,"contrato":contrato},
                                      contrato,registros,movs)
        movs.append(d)
    d=_datos_deduccion(modulo)
    for cambio in (dict(pcap_retencion=False),dict(limite=5.37),dict(sin_cambio_iva=False),
                   dict(tasa_garantia=10,complementaria=False)):
        with pytest.raises(api.ErrorComplemento):
            registrar("deduccion",{**d,**cambio})
    registrar("deduccion",d)
    with pytest.raises(api.ErrorComplemento,match="autorizado"):
        registrar("deduccion",{**d,"referencia":"RET-2","importe":3})
    registrar("deduccion",{**d,"referencia":"RET-2","importe":2.36})
    registrar("deduccion",{**d,"tipo":"Penalidad","acuerdo":"Resolución P1","limite":10,"importe":7,"referencia":"P1"})
    with pytest.raises(api.ErrorComplemento,match="autorizado"):
        registrar("deduccion",{**d,"tipo":"Penalidad","acuerdo":"Resolución P1","limite":10,"importe":4,"referencia":"P2"})
    devolver=dict(origen=1,certificacion=0,importe=2,fecha="2026-02-06",referencia="DEV",
                 motivo="Acuerdo de devolución",confirmado=True,devolucion_acreditada=True)
    with pytest.raises(api.ErrorComplemento):
        registrar("devolucion",{**devolver,"origen":3})
    registrar("devolucion",devolver)
    assert modulo._saldo_retencion(movs,1)==D("1.00")
    assert modulo._totales_deducciones(movs)[modulo._TIPOS_DEDUCCION[0]]==D("3.36")
    revers=dict(anula=1,certificacion=1,fecha="2026-02-07",referencia="X",motivo="Corrección",confirmado=True)
    with pytest.raises(api.ErrorComplemento,match="dependientes"):
        registrar("reversion",revers)
    registrar("reversion",{**revers,"anula":4,"certificacion":0})
    registrar("reversion",{**revers,"referencia":"X2"})
    assert modulo._totales_deducciones(movs)[modulo._TIPOS_DEDUCCION[0]]==D("2.36")
    p.ajustes.update({modulo._DEDUCCION+str(x["numero"]):modulo._json_cert(x) for x in movs})
    assert modulo._deducciones_cert(p.ajustes,contrato,registros,[],[])==movs


def test_deducciones_flujo_y_liquido_certificado(modulo):
    from decimal import Decimal as D
    p=_obra_movimientos(modulo)
    original=dict(p.ajustes)
    class Contexto:
        presupuesto=p
        def preguntar(self,texto): return True
        def guardar_ajustes_obra(self,ajustes,*,esperados):
            assert p.ajustes==esperados
            p.ajustes=ajustes
        def avisar(self,texto): pass
    ctx=Contexto()
    d=_datos_deduccion(modulo)
    modulo._guardar_deduccion(ctx,p,"deduccion",d)
    modulo._guardar_deduccion(ctx,p,"deduccion",{**d,"tipo":"Penalidad","acuerdo":"Resolución P1",
        "limite":40,"importe":10,"referencia":"P1"})
    with pytest.raises(api.ErrorComplemento,match="líquido disponible"):
        modulo._guardar_deduccion(ctx,p,"deduccion",{**d,"tipo":"Penalidad","acuerdo":"Resolución P2",
            "limite":40,"importe":35,"referencia":"P2"})
    # Una corrección económica posterior no puede dejar deducciones sin cobertura.
    with pytest.raises(api.ErrorComplemento,match="líquido disponible"):
        modulo._crear_movimiento(p,"rectificacion",_datos_mov("RECT",certificacion=1,base=-30,iva=0))
    assert {k:v for k,v in p.ajustes.items() if not k.startswith(modulo._DEDUCCION)}==original
    contrato,registros=modulo._contrato_y_registros(p.ajustes)
    assert modulo._bruto_cert_deducciones(registros,[],[],1)==D("41.47")
    tablas=[b for b in modulo.informe_deducciones(p).bloques if isinstance(b,api.Tabla)]
    assert tablas[-1].filas[0][-1]==28.47
    tablas=[b for b in modulo.seguimiento_contrato(p).bloques if isinstance(b,api.Tabla)]
    assert tablas[-1].filas[-1][1]==28.47


def _datos_penalidad(**kw):
    return {**dict(plazo="2025-12-31",desde="2026-01-01",hasta="2026-04-10",
                  dias_excluidos=0,referencia="Informe de demora",modo="LCSP ordinaria",
                  penalidades_previas=0,imputable=True,plazo_confirmado=True,
                  precio_confirmado=True,no_solapado=True),**kw}


def test_penalidad_demora_ordinaria_y_pliego(modulo):
    p=_obra_movimientos(modulo)
    contrato,registros=modulo._contrato_y_registros(p.ajustes)
    d=_datos_penalidad()
    r=modulo._calculo_penalidad_demora(d,contrato,[])
    assert r["dias"]==100
    assert r["diaria_exacta"]=="0.06426"
    assert r["propuesta"]=="6.43"
    assert r["hitos_nuevos"]==1
    assert modulo._calculo_penalidad_demora(r,contrato,[])==r
    r=modulo._calculo_penalidad_demora({**d,"modo":"Pliego: euros diarios","tasa":"0.2",
        "pliego_justificado":True,"clausula":"PCAP y memoria","dias_excluidos":10,
        "motivo_exclusion":"Suspensión documentada","penalidades_previas":5.36},contrato,[])
    assert r["propuesta"]=="18.00" and r["acumulado"]=="23.36"
    assert r["hitos_nuevos"]==3
    for cambio in (dict(imputable=False),dict(desde="2025-12-31"),dict(dias_excluidos=101),
                   dict(dias_excluidos=1),dict(modo="Pliego: euros diarios",tasa=1)):
        with pytest.raises(api.ErrorComplemento):
            modulo._calculo_penalidad_demora({**d,**cambio},contrato,[])
    _anadir_mov(modulo,p,"modificacion",_datos_mov("MOD",base=40))
    movs=modulo._movimientos_cert(p.ajustes,contrato,registros)
    with pytest.raises(api.ErrorComplemento,match="períodos"):
        modulo._calculo_penalidad_demora(d,contrato,movs)


def test_reajuste_garantia_y_calculos_guardados(modulo):
    p=_obra_movimientos(modulo)
    class Contexto:
        presupuesto=p
        def preguntar(self,texto): return True
        def guardar_ajustes_obra(self,ajustes,*,esperados):
            assert p.ajustes==esperados
            p.ajustes=ajustes
        def avisar(self,texto): pass
    ctx=Contexto()
    modulo._guardar_deduccion(ctx,p,"deduccion",_datos_deduccion(modulo))
    _anadir_mov(modulo,p,"modificacion",_datos_mov("MOD",base=40))
    contrato,movs,ded=modulo._contexto_calculos(p)
    d=dict(modificacion=1,notificacion="2026-02-05",fecha_control="2026-02-23",
        tasa_garantia=5,garantia_externa=2.36,referencia="Acuerdo y notificación",
        regimen_confirmado=True,saldo_confirmado=True,notificacion_confirmada=True,
        vencimiento_confirmado="2026-02-20",calendario_confirmado=True)
    r=modulo._calculo_reajuste_garantia(d,contrato,movs,ded)
    assert r["garantia_anterior_teorica"]=="5.36"
    assert r["garantia_objetivo"]=="7.36"
    assert r["retencion_neta"]=="3.00"
    assert r["diferencia"]=="2.00"
    assert r["plazo_nominal"]=="2026-02-20"
    assert r["fuera_plazo"] is True
    assert modulo._calculo_reajuste_garantia(r,contrato,movs,ded)==r
    assert not modulo._calculo_reajuste_garantia({**d,"vencimiento_confirmado":""},contrato,movs,ded)["fuera_plazo"]
    with pytest.raises(api.ErrorComplemento):
        modulo._calculo_reajuste_garantia({**d,"tasa_garantia":10},contrato,movs,ded)
    original=dict(p.ajustes)
    modulo._guardar_calculo_auxiliar(ctx,p,modulo._SIM_GARANTIA,d)
    modulo._guardar_calculo_auxiliar(ctx,p,modulo._SIM_PENALIDAD,
        _datos_penalidad(plazo="2026-02-05",desde="2026-02-06",hasta="2026-02-15"))
    assert {k:v for k,v in p.ajustes.items() if k not in (modulo._SIM_GARANTIA,modulo._SIM_PENALIDAD)}==original
    doc=modulo.informe_penalidades_garantias(p)
    assert len([b for b in doc.bloques if isinstance(b,api.Titulo)])==2
    sim=json.loads(p.ajustes[modulo._SIM_GARANTIA])
    sim["resultado"]["diferencia"]="200.00"
    p.ajustes[modulo._SIM_GARANTIA]=modulo._json_cert(sim)
    with pytest.raises(api.ErrorComplemento,match="inconsistente"):
        modulo.informe_penalidades_garantias(p)


def test_tramites_certificacion_aprobacion_factura_y_cobros(modulo):
    from decimal import Decimal as D
    p=_obra_movimientos(modulo)
    class Contexto:
        presupuesto=p
        def preguntar(self,texto): return True
        def guardar_ajustes_obra(self,ajustes,*,esperados):
            assert p.ajustes==esperados
            p.ajustes=ajustes
        def avisar(self,texto): pass
    ctx=Contexto()
    def registrar(clase,ref,fecha,**kw):
        modulo._guardar_tramite(ctx,p,clase,dict(certificacion=1,fecha=fecha,referencia=ref,
                    motivo="Documento de prueba",confirmado=True,**kw))
    modulo._guardar_deduccion(ctx,p,"deduccion",_datos_deduccion(modulo))
    with pytest.raises(api.ErrorComplemento):
        registrar("aprobacion","A0","2026-02-01",aprobada=True)
    registrar("aprobacion","A1","2026-02-06",aprobada=True)
    with pytest.raises(api.ErrorComplemento,match="aprobación vigente"):
        registrar("aprobacion","A2","2026-02-07",aprobada=True)
    with pytest.raises(api.ErrorComplemento,match="aprobación vigente"):
        modulo._crear_movimiento(p,"rectificacion",_datos_mov("RECT",certificacion=1,base=1,iva=0))
    with pytest.raises(api.ErrorComplemento,match="aprobación vigente"):
        modulo._guardar_deduccion(ctx,p,"deduccion",_datos_deduccion(modulo,referencia="RET2",importe=1))
    with pytest.raises(api.ErrorComplemento):
        registrar("pago","P0","2026-02-10",importe=1,cobro_acreditado=True)
    f=dict(numero_factura="F-2026-1",entrega="2026-01-31",emision="2026-02-07",
           bruto_factura=41.47,correcta=True,importe_bruto_confirmado=True,
           vencimiento_confirmado="2026-03-09",calendario_confirmado=True)
    with pytest.raises(api.ErrorComplemento,match="factura no coincide"):
        registrar("factura","F0","2026-02-07",**{**f,"bruto_factura":38.47})
    registrar("factura","F1","2026-02-07",**f)
    registrar("pago","P1","2026-02-10",importe=20,cobro_acreditado=True)

    from datetime import date
    from core.prevision_cobros import preparar_cobros
    from core.tesoreria_obra import analizar_tesoreria
    antes=dict(p.ajustes)
    datos=modulo.datos_cobros_tesoreria(p)
    cuenta=datos["cuentas"][0]
    assert cuenta["liquido"]=="38.47" and cuenta["saldo"]=="18.47"
    assert cuenta["deducciones"]=="3.00"
    plan=preparar_cobros(datos,date(2026,2,10))
    assert len(plan["efectivos"])==1 and plan["efectivos"][0].importe==D(20)
    assert plan["pendientes_sin_fecha"]==((1,D("18.47"),"Facturada"),)
    assert not plan["previstos"] and not plan["completa"]
    plan=preparar_cobros(datos,date(2026,2,10),usar_vencimientos=True)
    assert plan["completa"] and plan["previstos"][0].fecha==date(2026,3,9)
    assert plan["previstos"][0].importe==D("18.47")
    r=analizar_tesoreria(plan["previstos"],date(2026,2,11),D(20),D(0))
    assert r["saldo_final"]==D("38.47")
    plan=preparar_cobros(datos,date(2026,3,10),usar_vencimientos=True)
    assert not plan["previstos"] and not plan["completa"]
    plan=preparar_cobros(datos,date(2026,3,10),{1:date(2026,3,12)})
    assert plan["previstos"][0].fecha==date(2026,3,12)
    assert p.ajustes==antes
    with pytest.raises(api.ErrorComplemento,match="saldo aprobado"):
        registrar("pago","P2","2026-02-11",importe=18.48,cobro_acreditado=True)
    registrar("pago","P2","2026-03-12",importe=18.47,cobro_acreditado=True)
    *_,filas=modulo._contexto_tramites(p)
    assert filas[0]["snapshot"]["liquido"]=="38.47"
    assert filas[1]["vencimiento_nominal"]=="2026-03-08"
    assert not filas[1]["presentacion_tardia"]
    assert modulo._resumen_tramites(filas)["Cobros acreditados"]==D("38.47")
    assert modulo._resumen_tramites(filas)["Facturado pendiente de cobro"]==0
    assert any("Cobrado" in fila for b in modulo.informe_aprobaciones_pagos(p).bloques
               if isinstance(b,api.Tabla) for fila in b.filas if isinstance(fila,list))
    with pytest.raises(api.ErrorComplemento,match="dependientes"):
        registrar("reversion","X0","2026-03-13",anula=1)
    registrar("reversion","X1","2026-03-13",anula=4)
    *_,filas=modulo._contexto_tramites(p)
    assert modulo._resumen_tramites(filas)["Facturado pendiente de cobro"]==D("18.47")
    registrar("reversion","X2","2026-03-13",anula=3)
    registrar("reversion","X3","2026-03-13",anula=2)
    registrar("reversion","X4","2026-03-13",anula=1)
    *_,filas=modulo._contexto_tramites(p)
    assert not modulo._tramites_activos(filas)
    assert modulo._crear_movimiento(p,"rectificacion",_datos_mov("RECT",certificacion=1,base=1,iva=0))


def test_factura_tardia_vencimiento_y_snapshot(modulo):
    p=_obra_movimientos(modulo)
    contrato,regs,movs,abonos,ded,_=modulo._contexto_tramites(p)
    comun=dict(version=1,contrato=contrato,certificacion=1,confirmado=True,motivo="Prueba")
    a=modulo._validar_tramite({**comun,"numero":1,"clase":"aprobacion","fecha":"2026-02-05",
         "referencia":"A","aprobada":True,"snapshot":modulo._snapshot_liquido(regs,movs,abonos,ded,1)},contrato,regs,[])
    f={**comun,"numero":2,"clase":"factura","fecha":"2026-04-01","referencia":"F",
       "numero_factura":"F1","emision":"2026-03-30","entrega":"2026-01-31","correcta":True,
       "importe_bruto_confirmado":True,"bruto_factura":41.47}
    with pytest.raises(api.ErrorComplemento,match="Vencimiento"):
        modulo._validar_tramite({**f,"vencimiento_confirmado":"2026-03-07","calendario_confirmado":True},contrato,regs,[a])
    f=modulo._validar_tramite(f,contrato,regs,[a])
    assert f["presentacion_tardia"] is True
    assert f["vencimiento_confirmado"]==""
    p.ajustes[modulo._TRAMITE+"1"]=modulo._json_cert(a)
    p.ajustes[modulo._TRAMITE+"2"]=modulo._json_cert(f)
    assert modulo._contexto_tramites(p)[-1]==[a,f]
    a["snapshot"]["huella"]="a"*64
    p.ajustes[modulo._TRAMITE+"1"]=modulo._json_cert(a)
    with pytest.raises(api.ErrorComplemento,match="aprobación vigente"):
        modulo.informe_aprobaciones_pagos(p)


def test_regularizacion_despues_del_cobro_y_reembolso(modulo):
    from decimal import Decimal as D
    p=_obra_movimientos(modulo)
    class Contexto:
        presupuesto=p
        def preguntar(self,texto): return True
        def guardar_ajustes_obra(self,ajustes,*,esperados):
            assert p.ajustes==esperados
            p.ajustes=ajustes
        def avisar(self,texto): pass
    ctx=Contexto()
    def registrar(clase,ref,fecha,**kw):
        modulo._guardar_tramite(ctx,p,clase,dict(certificacion=1,fecha=fecha,referencia=ref,
                    motivo="Documento de prueba",confirmado=True,**kw))
    registrar("aprobacion","A1","2026-02-06",aprobada=True)
    registrar("factura","F1","2026-02-07",numero_factura="F-1",entrega="2026-01-31",
        emision="2026-02-07",bruto_factura=41.47,correcta=True,importe_bruto_confirmado=True)
    registrar("pago","P1","2026-03-01",importe=41.47,cobro_acreditado=True)
    antes=dict(p.ajustes)
    d=dict(certificacion=1,fecha="2026-03-10",referencia="RF1",motivo="Rectificación acreditada",
           confirmado=True,acuerdo="AC1",fecha_acuerdo="2026-03-08",
           numero_factura="R-1",factura_rectificada="F-1",emision="2026-03-09",
           delta_base=-10,delta_iva=-2.10,acuerdo_acreditado=True,rectificativa_acreditada=True)
    for cambio in (dict(factura_rectificada="AJENA"),dict(rectificativa_acreditada=False),
                   dict(delta_base=-100),dict(fecha="2026-02-28"),dict(numero_factura="F-1")):
        with pytest.raises(api.ErrorComplemento):
            modulo._guardar_regularizacion(ctx,p,{**d,**cambio})
        assert p.ajustes==antes
    modulo._guardar_regularizacion(ctx,p,d)
    assert all(p.ajustes[k]==v for k,v in antes.items())
    _,_,movs,_,_,filas=modulo._contexto_tramites(p)
    assert len(movs)==1 and movs[0]["base"]=="-10.00"
    assert filas[-1]["snapshot"]["liquido"]=="29.37"
    resumen=modulo._resumen_tramites(filas)
    assert resumen["Cobros acreditados"]==D("41.47")
    assert resumen["Cobros en exceso pendientes de devolución"]==D("12.10")
    from datetime import date
    from core.prevision_cobros import preparar_cobros
    datos=modulo.datos_cobros_tesoreria(p)
    plan=preparar_cobros(datos,date(2026,3,10),{1:date(2026,3,11)},usar_vencimientos=True)
    assert plan["previstos"][0].clase=="Pago operativo"
    assert plan["previstos"][0].importe==D("12.10")
    assert len(plan["efectivos"])==1 and plan["efectivos"][0].importe==D("41.47")
    assert resumen["Facturado pendiente de cobro"]==0
    with pytest.raises(api.ErrorComplemento):
        registrar("reembolso","RE0","2026-03-11",importe=12.11,cobro_acreditado=True)
    registrar("reembolso","RE1","2026-03-11",importe=5,cobro_acreditado=True)
    assert modulo._resumen_tramites(modulo._contexto_tramites(p)[-1])["Cobros en exceso pendientes de devolución"]==D("7.10")
    registrar("reembolso","RE2","2026-03-12",importe=7.10,cobro_acreditado=True)
    assert modulo._resumen_tramites(modulo._contexto_tramites(p)[-1])["Cobros netos"]==D("29.37")
    d2={**d,"referencia":"RF2","acuerdo":"AC2","fecha_acuerdo":"2026-03-13",
        "numero_factura":"R-2","factura_rectificada":"R-1","emision":"2026-03-14",
        "fecha":"2026-03-15","delta_base":5,"delta_iva":1.05}
    modulo._guardar_regularizacion(ctx,p,d2)
    assert modulo._resumen_tramites(modulo._contexto_tramites(p)[-1])["Facturado pendiente de cobro"]==D("6.05")
    registrar("pago","P2","2026-03-16",importe=6.05,cobro_acreditado=True)
    *_,filas=modulo._contexto_tramites(p)
    resumen=modulo._resumen_tramites(filas)
    assert resumen["Cobros netos"]==D("35.42")
    assert resumen["Facturado pendiente de cobro"]==0
    assert resumen["Cobros en exceso pendientes de devolución"]==0
    with pytest.raises(api.ErrorComplemento,match="rectificativas"):
        registrar("reversion","X","2026-03-17",anula=3)
    with pytest.raises(api.ErrorComplemento,match="aprobación vigente"):
        modulo._crear_movimiento(p,"rectificacion",_datos_mov("RECT",certificacion=1,base=1,iva=0))
    assert any("Facturas rectificativas" in b.texto for b in modulo.informe_aprobaciones_pagos(p).bloques if isinstance(b,api.Titulo))
    r=json.loads(p.ajustes[modulo._TRAMITE+"4"])
    r["snapshot"]["huella"]="a"*64
    p.ajustes[modulo._TRAMITE+"4"]=modulo._json_cert(r)
    with pytest.raises(api.ErrorComplemento,match="fuentes"):
        modulo._contexto_tramites(p)


def test_interes_demora_semestres_y_cobros_parciales(modulo):
    from decimal import Decimal as D
    from datetime import date
    r=modulo._tramos_interes_mora(D("1000"),date(2026,6,25),date(2026,7,20),
        [dict(fecha="2026-07-10",importe="400")],"Actual/365")
    assert [x["dias"] for x in r["tramos"]]==[5,10,10]
    assert [x["tipo"] for x in r["tramos"]]==["10.15","10.40","10.40"]
    assert [x["principal"] for x in r["tramos"]]==["1000.00","1000.00","600.00"]
    assert r["interes"]=="5.95" and r["pendiente"]=="600.00"
    assert r["dias_mora"]==25
    r=modulo._tramos_interes_mora(D("1000"),date(2024,2,28),date(2024,3,1),[],"Actual/Actual")
    assert r["tramos"][0]["divisor"]==366 and r["dias_mora"]==2
    r=modulo._tramos_interes_mora(D("1000"),date(2026,6,25),date(2026,7,20),
        [dict(fecha="2026-06-25",importe="1000")],"Actual/365")
    assert r["dias_mora"]==0 and r["interes"]=="0.00"
    with pytest.raises(api.ErrorComplemento):
        modulo._tramos_interes_mora(D("1000"),date(2026,6,25),date(2027,1,1),[],"Actual/365")


def test_intereses_demora_flujo_e_integridad(modulo):
    p=_obra_movimientos(modulo)
    class Contexto:
        presupuesto=p
        def preguntar(self,texto): return True
        def guardar_ajustes_obra(self,ajustes,*,esperados):
            assert p.ajustes==esperados
            p.ajustes=ajustes
        def avisar(self,texto): pass
    ctx=Contexto()
    def registrar(clase,ref,fecha,**kw):
        modulo._guardar_tramite(ctx,p,clase,dict(certificacion=1,fecha=fecha,referencia=ref,
                    motivo="Documento de prueba",confirmado=True,**kw))
    registrar("aprobacion","A1","2026-02-06",aprobada=True)
    registrar("factura","F1","2026-02-07",numero_factura="F-1",entrega="2026-01-31",
        emision="2026-02-07",bruto_factura=41.47,correcta=True,importe_bruto_confirmado=True,
        vencimiento_confirmado="2026-03-09",calendario_confirmado=True)
    registrar("pago","P1","2026-03-19",importe=20,cobro_acreditado=True)
    _,regs,_,_,_,filas=modulo._contexto_tramites(p)
    d=dict(certificacion=1,fecha_control="2026-03-29",referencia="Expediente mora",
        regimen_confirmado=True,mora_acreditada=True,base_confirmada=True,criterio_confirmado=True,
        base_dias="Actual/365",costes_adicionales=5,costes_acreditados=True,
        referencia_costes="Justificante adicional",ya_reconocido=10)
    r=modulo._calculo_mora(d,regs,filas)
    assert r["interes"]=="0.18"
    assert r["indemnizacion_fija"]=="40.00"
    assert r["total"]=="45.18" and r["diferencia"]=="35.18"
    assert r["pendiente"]=="21.47"
    assert modulo._calculo_mora(r,regs,filas)==r
    with pytest.raises(api.ErrorComplemento):
        modulo._calculo_mora({**d,"costes_acreditados":False},regs,filas)
    original=dict(p.ajustes)
    ctx.pedir_datos=lambda *args,**kw:{**d,"certificacion":"1"}
    modulo.calcular_intereses_demora(ctx)
    assert all(p.ajustes[k]==v for k,v in original.items())
    clave=modulo._SIM_MORA+"_1"
    assert any("Certificación 1" in b.texto for b in modulo.informe_intereses_demora(p).bloques if isinstance(b,api.Titulo))
    registrar("pago","P2","2026-04-01",importe=21.47,cobro_acreditado=True)
    # Un cobro posterior al corte no cambia el cálculo histórico.
    assert modulo.informe_intereses_demora(p)
    sim=json.loads(p.ajustes[clave])
    sim["resultado"]["interes"]="500.00"
    p.ajustes[clave]=modulo._json_cert(sim)
    with pytest.raises(api.ErrorComplemento,match="inconsistente"):
        modulo.informe_intereses_demora(p)


def _obra_final_prueba(modulo):
    from dataclasses import replace
    p=_obra_registro()
    c1,c2=p.certificaciones
    primero=p.certificacion(1)
    f=replace(primero.lineas[0],precio_unitario=10,importe_base=100,
              importe_periodo=40,importe_origen=40,importe_saldo=60)
    primero=api.Certificacion(c1,(f,),100,0,40,40,60)
    g=replace(f,medicion_anterior=4,importe_anterior=40,medicion_periodo=3,importe_periodo=30,
              medicion_origen=7,importe_origen=70,medicion_saldo=3,importe_saldo=30)
    segundo=api.Certificacion(c2,(g,),100,40,30,70,30)
    p.certificacion=lambda n: primero if n==1 else segundo
    archivos={}
    for n in (1,2):
        p.ajustes["certificacion_numero"]=n
        r=modulo._crear_registro_cert(p)
        resumen=modulo._json_cert(r)
        p.ajustes["cert_registro_"+str(n)]=resumen
        archivos[n]=api.CertificacionArchivada(p.certificacion(n),"Obra prueba",2,2,
                    "2026-03-01T10:00:00Z",resumen,str(n)*64)
    p.certificaciones_archivadas=(1,2)
    p.archivo_certificacion=lambda n:archivos[n]
    return p


def _datos_final_prueba(**kw):
    return {**dict(recepcion="2026-03-01",medicion="2026-03-20",expedicion="2026-04-04",
          ref_recepcion="Acta R",ref_medicion="Acta M",ref_audiencia="Conformidad",
          ref_expedicion="CF-1",recepcion_confirmada=True,medicion_confirmada=True,
          audiencia_confirmada=True,archivo_completo=True,criterio_confirmado=True,
          plazo_medicion=1,plazo_aprobacion=3,valor_estimado=0,
          mediciones=[dict(linea=1,final=10)]),**kw}


def test_medicion_general_final_y_excesos(modulo):
    p=_obra_final_prueba(modulo)
    d=_datos_final_prueba()
    r=modulo._calculo_final(p,d)
    assert r["filas"][0]["certificada"]=="7"
    assert r["importe_anterior"][0]=="70.00"
    assert r["importe_final"][0]=="100.00"
    assert r["diferencias"][0]=="30.00"
    assert r["importe_final"][5]=="107.10"
    assert r["limite_medicion"]=="2026-04-01"
    assert r["limite_expedicion"]=="2026-04-11"
    assert r["limite_aprobacion"]=="2026-06-01"
    e={**d,"mediciones":[dict(linea=1,final=11)],"solo_mediciones":True,"ref_excesos":"Informe DF"}
    assert modulo._calculo_final(p,e)["porcentaje_variacion"]=="10.00"
    with pytest.raises(api.ErrorComplemento):
        modulo._calculo_final(p,{**e,"solo_mediciones":False})
    with pytest.raises(api.ErrorComplemento,match="10 %"):
        modulo._calculo_final(p,{**e,"mediciones":[dict(linea=1,final=12)]})
    assert modulo._calculo_final(p,{**d,"mediciones":[dict(linea=1,final=6)]})["diferencias"][0]=="-10.00"
    with pytest.raises(api.ErrorComplemento):
        modulo._calculo_final(p,{**d,"plazo_aprobacion":5,"ref_ampliacion":"PCAP","valor_estimado":12000000,"complejidad_confirmada":True})
    r=modulo._calculo_final(p,{**d,"plazo_aprobacion":5,"ref_ampliacion":"PCAP",
                             "valor_estimado":13000000,"complejidad_confirmada":True})
    assert r["limite_aprobacion"]=="2026-08-01"


def test_propuesta_final_guardado_integridad_y_archivo(modulo):
    p=_obra_final_prueba(modulo)
    class Contexto:
        presupuesto=p
        def preguntar(self,texto): return True
        def guardar_ajustes_obra(self,ajustes,*,esperados):
            assert p.ajustes==esperados
            p.ajustes=ajustes
        def avisar(self,texto): pass
    original=dict(p.ajustes)
    modulo._guardar_propuesta_final(Contexto(),p,_datos_final_prueba())
    assert all(p.ajustes[k]==v for k,v in original.items())
    doc=modulo.informe_certificacion_final(p)
    assert any("Medición general y diferencias" in b.texto for b in doc.bloques if isinstance(b,api.Titulo))
    sim=json.loads(p.ajustes[modulo._FINAL])
    sim["entrada"]["cantidades"][0]="9"
    p.ajustes[modulo._FINAL]=modulo._json_cert(sim)
    with pytest.raises(api.ErrorComplemento,match="inconsistente"):
        modulo.informe_certificacion_final(p)
    p.certificaciones_archivadas=(1,)
    with pytest.raises(api.ErrorComplemento,match="archivo completo"):
        modulo._calculo_final(p,_datos_final_prueba())


def _datos_revision_final_prueba(**kw):
    return {**dict(meses="2026-01,2026-02",base_revisable=30,referencia="PCAP y relación mensual",
          meses_confirmados=True,base_confirmada=True,criterio_confirmado=True,iva_confirmado=True),**kw}


def test_revision_final_media_y_regularizacion(modulo):
    p=_obra_final_prueba(modulo)
    _anadir_mov(modulo,p,"revision",_datos_mov("ENE",certificacion=1,
          revision=_datos_revision(reconocido_base=0.8,reconocido_iva=0.17)))
    _anadir_mov(modulo,p,"revision",{**_datos_mov("FEB",certificacion=2,
          revision=_datos_revision(mes="2026-02",indices=[dict(codigo="A",peso=0.5,i0=100,it=120)],
          reconocido_base=2,reconocido_iva=0.42,situacion="Definitiva")),"fecha":"2026-03-02"})
    final=modulo._calculo_final(p,_datos_final_prueba())
    movs=modulo._fuentes_final(p)[2]
    d=_datos_revision_final_prueba()
    r=modulo._calculo_revision_final(final,movs,d)
    assert r["media"]=="1.075000000000"
    assert r["revision"]=="2.25" and r["iva_revision"]=="0.47"
    assert r["regularizacion_base"]=="0.20" and r["regularizacion_iva"]=="0.04"
    assert r["situacion"]=="Provisional"
    # Dos certificados en el mismo mes no alteran la media.
    extra={**movs[0],"certificacion":3,"numero":3}
    assert modulo._calculo_revision_final(final,[*movs,extra],d)["media"]==r["media"]
    for cambio in (dict(meses="2026-01"),dict(meses="2026-01,2026-01,2026-02"),
                   dict(base_revisable=33),dict(base_revisable=-1),dict(meses_confirmados=False)):
        with pytest.raises(api.ErrorComplemento):
            modulo._calculo_revision_final(final,movs,{**d,**cambio})
    negativo=modulo._calculo_final(p,_datos_final_prueba(mediciones=[dict(linea=1,final=6)]))
    assert modulo._calculo_revision_final(negativo,movs,{**d,"base_revisable":-10})["revision"]=="-0.75"
    # Regularización posterior: no sumar otra vez el coeficiente provisional.
    _anadir_mov(modulo,p,"revision",{**_datos_mov("ENE-DEF",certificacion=1,
          revision=_datos_revision(indices=[dict(codigo="A",peso=0.5,i0=100,it=130)],
          reconocido_base=3,reconocido_iva=0.63,situacion="Definitiva")),"fecha":"2026-03-03"})
    nuevo=modulo._calculo_revision_final(modulo._calculo_final(p,_datos_final_prueba()),
          modulo._fuentes_final(p)[2],d)
    assert nuevo["media"]=="1.125000000000"
    assert nuevo["revision"]=="3.75" and nuevo["regularizacion_base"]=="0.00"
    assert nuevo["situacion"]=="Definitiva"


def test_revision_final_guardada_informe_y_huella(modulo):
    p=_obra_final_prueba(modulo)
    _anadir_mov(modulo,p,"revision",_datos_mov("ENE",certificacion=1,revision=_datos_revision()))
    class Contexto:
        presupuesto=p
        def preguntar(self,texto): return True
        def guardar_ajustes_obra(self,ajustes,*,esperados):
            assert p.ajustes==esperados
            p.ajustes=ajustes
        def avisar(self,texto): pass
    ctx=Contexto()
    modulo._guardar_propuesta_final(ctx,p,_datos_final_prueba())
    original=dict(p.ajustes)
    modulo._guardar_revision_final(ctx,p,_datos_revision_final_prueba(meses="2026-01"))
    assert all(p.ajustes[k]==v for k,v in original.items())
    doc=modulo.informe_certificacion_final(p)
    assert any("Revisión de precios del adicional" in b.texto for b in doc.bloques if isinstance(b,api.Titulo))
    sim=json.loads(p.ajustes[modulo._REV_FINAL])
    sim["entrada"]["base_revisable"]="29"
    p.ajustes[modulo._REV_FINAL]=modulo._json_cert(sim)
    doc=modulo.informe_certificacion_final(p)
    assert any("Revisión final desactualizada" in b.texto for b in doc.bloques if isinstance(b,api.Parrafo))


def _obra_final_modificada_prueba(modulo,base=42.84,fecha="2026-02-01"):
    from dataclasses import replace
    p=_obra_final_prueba(modulo)
    primero,segundo=p.certificacion(1),p.certificacion(2)
    existente=replace(segundo.lineas[0],medicion_base=12,importe_base=120,
        medicion_saldo=5,importe_saldo=50)
    nueva=replace(existente,partida_id=2,codigo="01.02",descripcion="Nueva unidad",
        precio_unitario=4,medicion_base=5,importe_base=20,medicion_anterior=0,importe_anterior=0,
        medicion_periodo=2,importe_periodo=8,medicion_origen=2,importe_origen=8,
        medicion_saldo=3,importe_saldo=12)
    nuevo=api.Certificacion(segundo.periodo,(existente,nueva),140,40,38,78,62)
    archivo1=p.archivo_certificacion(1)
    p.certificacion=lambda n: primero if n==1 else nuevo
    del p.ajustes["cert_registro_2"]
    p.ajustes["certificacion_numero"]=2
    r=modulo._crear_registro_cert(p)
    resumen=modulo._json_cert(r)
    p.ajustes["cert_registro_2"]=resumen
    archivo2=api.CertificacionArchivada(nuevo,"Obra prueba",2,2,"2026-03-01T10:00:00Z",resumen,"2"*64)
    p.archivo_certificacion=lambda n: archivo1 if n==1 else archivo2
    _anadir_mov(modulo,p,"modificacion",{**_datos_mov("MOD-1",base=base),"fecha":fecha})
    return p


def test_certificacion_final_modificada_con_unidad_nueva(modulo):
    p=_obra_final_modificada_prueba(modulo)
    d=_datos_final_prueba(mediciones=[dict(linea=1,final=12),dict(linea=2,final=5)])
    r=modulo._calculo_final(p,d)
    assert r["contrato_vigente"]=="149.94"
    assert r["exceso_sobre_vigente"]=="0.00"
    assert r["importe_final"][0]=="140.00"
    assert r["importe_anterior"][0]=="78.00"
    assert r["diferencias"][5]=="66.40"
    assert r["filas"][0]["inicial"]=="1E+1"
    assert r["filas"][1]["modificacion_alta"]==1
    assert r["filas"][1]["inicial"]=="0"
    assert r["modificaciones"][0]["referencia"]=="MOD-1"
    with pytest.raises(api.ErrorComplemento,match="contrato modificado"):
        modulo._calculo_revision_final(r,[],{})
    class Contexto:
        presupuesto=p
        def preguntar(self,texto): return True
        def guardar_ajustes_obra(self,ajustes,*,esperados):
            assert p.ajustes==esperados
            p.ajustes=ajustes
        def avisar(self,texto): pass
    original=dict(p.ajustes)
    modulo._guardar_propuesta_final(Contexto(),p,d)
    assert all(p.ajustes[k]==v for k,v in original.items())
    doc=modulo.informe_certificacion_final(p)
    assert any("Conciliación de modificaciones contractuales" in b.texto for b in doc.bloques if isinstance(b,api.Titulo))
    # Un exceso posterior no confunde el modificado ya aprobado con el límite.
    e={**d,"solo_mediciones":True,"ref_excesos":"Informe DF",
       "mediciones":[dict(linea=1,final=13),dict(linea=2,final=5)]}
    assert modulo._calculo_final(p,e)["exceso_sobre_vigente"]=="10.71"
    with pytest.raises(api.ErrorComplemento,match="10 %"):
        modulo._calculo_final(p,{**e,"mediciones":[dict(linea=1,final=14),dict(linea=2,final=5)]})


@pytest.mark.parametrize("base,fecha",[(40,"2026-02-01"),(42.84,"2026-02-15"),(42.84,"2026-01-15")])
def test_certificacion_final_modificada_rechaza_desajustes(modulo,base,fecha):
    p=_obra_final_modificada_prueba(modulo,base,fecha)
    with pytest.raises(api.ErrorComplemento):
        modulo._fuentes_final(p)


def _datos_final_ambitos_prueba(**kw):
    return {**dict(referencia="Reparto y criterio acreditados",
        meses_confirmados=True,base_confirmada=True,criterio_confirmado=True,iva_confirmado=True,
        ambitos=[dict(numero=1,meses="2026-01",base_revisable=10),
                 dict(numero=2,meses="2027-03",base_revisable=5)]),**kw}


def test_revision_final_modificada_medias_independientes(modulo):
    p=_obra_final_modificada_prueba(modulo)
    final=modulo._calculo_final(p,_datos_final_prueba(
        mediciones=[dict(linea=1,final=12),dict(linea=2,final=5)]))
    # Movimientos sintéticos para probar aritmética por ámbitos. La
    # validación legal y documental de los movimientos se prueba aparte.
    original={**modulo._calcular_revision(_datos_revision()),
        "situacion":"Definitiva","fuente_indices":"BOE de prueba"}
    nueva={**modulo._calcular_revision(_datos_revision(mes_base="2026-02",mes="2027-03",
        indices=[dict(codigo="A",peso=0.5,i0=100,it=120)])),
        "situacion":"Provisional","fuente_indices":"BOE de prueba",
        "control_nueva_unidad":{"modificacion":1,"unidad":"01.02"}}
    movs=[dict(tipo="revision",numero=2,anula=0,certificacion=1,revision=original,base="1.00",iva="0.21"),
          dict(tipo="revision",numero=3,anula=0,certificacion=2,revision=nueva,base="2.00",iva="0.42")]
    d=_datos_final_ambitos_prueba()
    r=modulo._calculo_revision_final(final,movs,d)
    assert [g["media"] for g in r["ambitos"]]==["1.050000000000","1.100000000000"]
    assert [g["adicional"] for g in r["ambitos"]]==["53.55","12.85"]
    assert r["revision"]=="1.00" and r["iva_revision"]=="0.22"
    assert r["regularizacion_base"]=="0.00"
    assert r["situacion"]=="Provisional"
    assert r["residuo_no_revisado"]=="0.00"
    for cambio in (dict(ambitos=d["ambitos"][:1]),
        dict(ambitos=[d["ambitos"][0],{**d["ambitos"][1],"base_revisable":13}]),
        dict(ambitos=[d["ambitos"][0],{**d["ambitos"][1],"meses":"2026-01"}])):
        with pytest.raises(api.ErrorComplemento):
            modulo._calculo_revision_final(final,movs,{**d,**cambio})
    with pytest.raises(api.ErrorComplemento,match="reparto documentado"):
        modulo._calculo_revision_final(final,[{**movs[0],"certificacion":2},movs[1]],d)


def test_revision_final_modificada_registro_informe(modulo):
    p=_obra_final_modificada_prueba(modulo)
    _anadir_mov(modulo,p,"revision",_datos_mov("ENE",certificacion=1,revision=_datos_revision()))
    d=_datos_final_prueba(mediciones=[dict(linea=1,final=12),dict(linea=2,final=5)])
    class Contexto:
        presupuesto=p
        def preguntar(self,texto): return True
        def guardar_ajustes_obra(self,ajustes,*,esperados):
            assert p.ajustes==esperados
            p.ajustes=ajustes
        def avisar(self,texto): pass
    ctx=Contexto()
    modulo._guardar_propuesta_final(ctx,p,d)
    original=dict(p.ajustes)
    datos=_datos_final_ambitos_prueba(ambitos=[
        dict(numero=1,meses="2026-01",base_revisable=10),
        dict(numero=2,meses="",base_revisable=0)])
    modulo._guardar_revision_final(ctx,p,datos)
    assert all(p.ajustes[k]==v for k,v in original.items())
    doc=modulo.informe_certificacion_final(p)
    assert any("Revisión diferenciada del adicional final" in b.texto for b in doc.bloques if isinstance(b,api.Titulo))
    sim=json.loads(p.ajustes[modulo._REV_FINAL])
    sim["entrada"]["ambitos"][0]["base_revisable"]="9"
    p.ajustes[modulo._REV_FINAL]=modulo._json_cert(sim)
    assert any("Revisión final desactualizada" in b.texto for b in modulo.informe_certificacion_final(p).bloques if isinstance(b,api.Parrafo))


def _contexto_final_tramite_prueba(modulo,p):
    class Contexto:
        presupuesto=p
        def preguntar(self,texto): return True
        def guardar_ajustes_obra(self,ajustes,*,esperados):
            assert p.ajustes==esperados
            p.ajustes=ajustes
        def avisar(self,texto): pass
    ctx=Contexto()
    modulo._guardar_propuesta_final(ctx,p,_datos_final_prueba())
    return ctx


def _documento_final_prueba(ref,fecha,**kw):
    return dict(referencia=ref,fecha=fecha,motivo="Prueba",confirmado=True,**kw)


def _aprobacion_final_prueba(**kw):
    return {**_documento_final_prueba("AP-F","2026-04-10",modo_revision="Sin revisión pendiente",
        ref_revision="No procede revisión",deducciones=2,ref_deducciones="Retención final documentada",
        conciliado=True,aprobada=True),**kw}


def test_tramites_finales_cobros_parciales_y_reversion(modulo):
    p=_obra_final_prueba(modulo)
    ctx=_contexto_final_tramite_prueba(modulo,p)
    original=dict(p.ajustes)
    modulo._guardar_tramite_final(ctx,p,"aprobacion",_aprobacion_final_prueba())
    a=modulo._tramites_finales(p)[0]
    s=a["snapshot"]
    assert s["base"]=="32.13"
    assert modulo._decimal_cert(s["liquido"])==modulo._decimal_cert(s["bruto"])-2
    assert modulo._snapshot_final_vigente(p,s)
    assert all(p.ajustes[k]==v for k,v in original.items())
    with pytest.raises(api.ErrorComplemento):
        modulo._guardar_propuesta_final(ctx,p,_datos_final_prueba())
    factura=_documento_final_prueba("FAC-F","2026-04-15",numero_factura="F-1",
        entrega="2026-03-01",emision="2026-04-14",bruto_factura=s["bruto"],
        correcta=True,importe_bruto_confirmado=True,vencimiento_confirmado="2026-05-15",calendario_confirmado=True)
    with pytest.raises(api.ErrorComplemento):
        modulo._guardar_tramite_final(ctx,p,"factura",{**factura,"bruto_factura":1})
    modulo._guardar_tramite_final(ctx,p,"factura",factura)
    f=modulo._tramites_finales(p)[1]
    assert f["vencimiento_nominal"]=="2026-05-10" and f["presentacion_tardia"]
    pago=_documento_final_prueba("P-1","2026-05-16",importe=10,cobro_acreditado=True)
    modulo._guardar_tramite_final(ctx,p,"pago",pago)
    with pytest.raises(api.ErrorComplemento):
        modulo._guardar_tramite_final(ctx,p,"pago",{**pago,"referencia":"P-2","importe":100})
    resto=modulo._decimal_cert(s["liquido"])-10
    from datetime import date
    from core.prevision_cobros import preparar_cobros
    datos=modulo.datos_cobros_tesoreria(p)
    cuenta=next(x for x in datos["cuentas"] if x["certificacion"]=="Final")
    assert cuenta["saldo"]==str(resto)
    plan=preparar_cobros(datos,date(2026,5,16),{"Final":"2026-05-30"})
    assert len(plan["previstos"])==1 and plan["previstos"][0].importe==resto
    assert len(plan["efectivos"])==1 and plan["efectivos"][0].importe==10
    modulo._guardar_tramite_final(ctx,p,"pago",{**pago,"referencia":"P-2","importe":str(resto)})
    assert modulo._cobro_neto(modulo._tramites_activos(modulo._tramites_finales(p)))==modulo._decimal_cert(s["liquido"])
    with pytest.raises(api.ErrorComplemento,match="dependientes"):
        modulo._guardar_tramite_final(ctx,p,"reversion",_documento_final_prueba("R-1","2026-05-17",anula=1))
    for n in (4,3,2,1):
        modulo._guardar_tramite_final(ctx,p,"reversion",_documento_final_prueba("R-"+str(n),"2026-05-18",anula=n))
    assert not modulo._tramites_activos(modulo._tramites_finales(p))
    assert len(modulo._tramites_finales(p))==8
    modulo._guardar_propuesta_final(ctx,p,_datos_final_prueba())


def test_tramites_finales_fuentes_cambiadas_y_revision(modulo):
    p=_obra_final_prueba(modulo)
    ctx=_contexto_final_tramite_prueba(modulo,p)
    for cambio in (dict(fecha="2026-04-01"),dict(deducciones=100),dict(conciliado=False)):
        with pytest.raises(api.ErrorComplemento):
            modulo._guardar_tramite_final(ctx,p,"aprobacion",_aprobacion_final_prueba(**cambio))
    modulo._guardar_tramite_final(ctx,p,"aprobacion",_aprobacion_final_prueba())
    del p.ajustes[modulo._FINAL]
    assert any("fuentes actuales difieren" in b.texto for b in modulo.informe_tramites_finales(p).bloques if isinstance(b,api.Parrafo))
    with pytest.raises(api.ErrorComplemento,match="fuentes cambiadas"):
        modulo._guardar_tramite_final(ctx,p,"factura",_documento_final_prueba("F","2026-04-20"))
    p=_obra_final_prueba(modulo)
    _anadir_mov(modulo,p,"revision",_datos_mov("ENE",certificacion=1,revision=_datos_revision(situacion="Definitiva")))
    ctx=_contexto_final_tramite_prueba(modulo,p)
    with pytest.raises(api.ErrorComplemento,match="revisiones registradas"):
        modulo._guardar_tramite_final(ctx,p,"aprobacion",_aprobacion_final_prueba())
    modulo._guardar_revision_final(ctx,p,_datos_revision_final_prueba(meses="2026-01"))
    modulo._guardar_tramite_final(ctx,p,"aprobacion",_aprobacion_final_prueba(modo_revision="Revisión definitiva conciliada"))
    assert modulo._tramites_finales(p)[0]["snapshot"]["revision_base"]=="1.50"


def _datos_garantia_prueba(**kw):
    return {**dict(recepcion="2026-03-01",ref_recepcion="Acta R",ref_pliego="PCAP cláusula 15",
        meses=12,excepcion="",recepcion_confirmada=True,pliego_confirmado=True),**kw}


def test_garantia_obra_informe_desfavorable_y_reparacion(modulo):
    p=_obra_final_prueba(modulo)
    ctx=_contexto_final_tramite_prueba(modulo,p)
    original=dict(p.ajustes)
    modulo._guardar_garantia_obra(ctx,p,_datos_garantia_prueba())
    g=modulo._garantia_obra(p)
    assert g["vencimiento"]=="2027-03-01"
    assert g["inicio_informe"]=="2027-02-14"
    incidencia=_documento_final_prueba("INC-1","2027-02-15",clase="incidencia",
        causa="Deficiencia de ejecución",instrucciones="Reparación DF",limite_reparacion="2027-03-15")
    modulo._guardar_actuacion_garantia(ctx,p,incidencia)
    informe=_documento_final_prueba("INF-1","2027-02-20",clase="informe",
        resultado="Desfavorable",direccion_confirmada=True)
    with pytest.raises(api.ErrorComplemento):
        modulo._guardar_actuacion_garantia(ctx,p,{**informe,"resultado":"Favorable"})
    modulo._guardar_actuacion_garantia(ctx,p,informe)
    modulo._guardar_actuacion_garantia(ctx,p,_documento_final_prueba("SUB-1","2027-03-20",clase="subsanacion",
        incidencia=1,verificada=True))
    modulo._guardar_actuacion_garantia(ctx,p,{**informe,"referencia":"INF-2","fecha":"2027-03-21","resultado":"Favorable"})
    filas=modulo._actuaciones_garantia(p)
    assert filas[2]["fuera_plazo"]
    pendientes,cerradas,ultimo=modulo._estado_garantia(filas)
    assert not pendientes and 1 in cerradas and ultimo["resultado"]=="Favorable"
    assert all(p.ajustes[k]==v for k,v in original.items())
    with pytest.raises(api.ErrorComplemento):
        modulo._guardar_garantia_obra(ctx,p,_datos_garantia_prueba(meses=24))
    with pytest.raises(api.ErrorComplemento):
        modulo._guardar_actuacion_garantia(ctx,p,{**incidencia,"fecha":"2027-03-22","referencia":"INC-2"})
    modulo._guardar_actuacion_garantia(ctx,p,_documento_final_prueba("REV-1","2027-03-22",clase="reversion",anula=4))
    assert modulo._estado_garantia(modulo._actuaciones_garantia(p))[2]["resultado"]=="Desfavorable"
    doc=modulo.informe_garantia_obra(p)
    assert any(isinstance(b,api.Tabla) for b in doc.bloques)


def test_garantia_obra_rechaza_plazos_y_fuentes_incompatibles(modulo):
    p=_obra_final_prueba(modulo)
    ctx=_contexto_final_tramite_prueba(modulo,p)
    for cambio in (dict(meses=6),dict(recepcion="2026-03-02"),dict(pliego_confirmado=False),dict(meses=0)):
        with pytest.raises(api.ErrorComplemento):
            modulo._guardar_garantia_obra(ctx,p,_datos_garantia_prueba(**cambio))
    modulo._guardar_garantia_obra(ctx,p,_datos_garantia_prueba(meses=6,excepcion="Caso especial motivado"))
    with pytest.raises(api.ErrorComplemento):
        modulo._guardar_actuacion_garantia(ctx,p,_documento_final_prueba("INF","2026-08-01",
            clase="informe",resultado="Favorable",direccion_confirmada=True))
    modulo._guardar_actuacion_garantia(ctx,p,_documento_final_prueba("INF","2026-09-02",
        clase="informe",resultado="Favorable",direccion_confirmada=True))
    assert modulo._actuaciones_garantia(p)[0]["informe_tardio"]
    datos=json.loads(p.ajustes[modulo._ACT_GARANTIA+"1"])
    datos["huella_garantia"]="0"*64
    p.ajustes[modulo._ACT_GARANTIA+"1"]=modulo._json_cert(datos)
    with pytest.raises(api.ErrorComplemento):
        modulo._actuaciones_garantia(p)


def test_garantia_obra_incidencia_posterior_a_informe_favorable(modulo):
    p=_obra_final_prueba(modulo)
    ctx=_contexto_final_tramite_prueba(modulo,p)
    modulo._guardar_garantia_obra(ctx,p,_datos_garantia_prueba())
    informe=_documento_final_prueba("INF","2027-02-15",clase="informe",
        resultado="Favorable",direccion_confirmada=True)
    modulo._guardar_actuacion_garantia(ctx,p,informe)
    assert modulo._garantia_apta_para_liquidar(modulo._actuaciones_garantia(p))
    modulo._guardar_actuacion_garantia(ctx,p,_documento_final_prueba("INC","2027-02-20",clase="incidencia",
        causa="Deficiencia de ejecución",instrucciones="Reparación DF",limite_reparacion="2027-03-15"))
    modulo._guardar_actuacion_garantia(ctx,p,_documento_final_prueba("SUB","2027-03-05",clase="subsanacion",
        incidencia=2,verificada=True))
    assert not modulo._garantia_apta_para_liquidar(modulo._actuaciones_garantia(p))
    modulo._guardar_actuacion_garantia(ctx,p,{**informe,"referencia":"INF-2","fecha":"2027-03-06"})
    assert modulo._garantia_apta_para_liquidar(modulo._actuaciones_garantia(p))


def _datos_liquidacion_prueba(**kw):
    return {**dict(fecha_propuesta="2027-03-05",notificacion="2027-03-06",
        audiencia="Conformidad",contestacion="2027-03-08",ref_propuesta="Propuesta DF",
        ref_audiencia="Conformidad contratista",valoracion_confirmada=True,
        ajustes_confirmados=True,audiencia_confirmada=True,ajustes=[]),**kw}


def _contexto_liquidacion_prueba(modulo,p):
    ctx=_contexto_final_tramite_prueba(modulo,p)
    for n in (1,2):
        modulo._guardar_tramite(ctx,p,"aprobacion",_documento_final_prueba("AP-"+str(n),
            "2026-03-05",certificacion=n,aprobada=True))
    modulo._guardar_tramite_final(ctx,p,"aprobacion",_aprobacion_final_prueba())
    modulo._guardar_garantia_obra(ctx,p,_datos_garantia_prueba())
    modulo._guardar_actuacion_garantia(ctx,p,_documento_final_prueba("INF","2027-02-20",
        clase="informe",resultado="Favorable",direccion_confirmada=True))
    return ctx


def test_liquidacion_concilia_adicional_y_pendiente(modulo):
    p=_obra_final_prueba(modulo)
    ctx=_contexto_liquidacion_prueba(modulo,p)
    f=modulo._fuentes_liquidacion(p)
    assert f["totales"]["base"]=="107.10"
    assert f["totales"]["cobrado"]=="0.00"
    d=_datos_liquidacion_prueba(ajustes=[dict(concepto="Diferencia acreditada",referencia="AJ-1",
        base=10,iva=2.1,deduccion=1)])
    r=modulo._calculo_liquidacion(p,d)
    assert r["adicional_liquido"]=="11.10"
    assert r["definitiva"]["base"]=="117.10"
    assert r["limite_propuesta"]=="2027-04-01"
    assert r["limite_pago_lcsp"]=="2027-04-30"
    assert r["limite_reglamentario"]=="2027-05-08"
    modulo._guardar_liquidacion(ctx,p,d)
    assert modulo._recuperar_liquidacion(p)==r
    with pytest.raises(api.ErrorComplemento):
        modulo._guardar_aprobacion_liquidacion(ctx,p,_documento_final_prueba("AL","2027-03-07",aprobada=True))
    modulo._guardar_aprobacion_liquidacion(ctx,p,_documento_final_prueba("AL","2027-03-10",aprobada=True))
    with pytest.raises(api.ErrorComplemento):
        modulo._guardar_liquidacion(ctx,p,d)
    s=modulo._tramites_finales(p)[0]["snapshot"]
    modulo._guardar_tramite_final(ctx,p,"factura",_documento_final_prueba("FAC","2027-03-11",
        numero_factura="F-1",entrega="2026-03-01",emision="2027-03-11",bruto_factura=s["bruto"],
        correcta=True,importe_bruto_confirmado=True,vencimiento_confirmado="",calendario_confirmado=False))
    modulo._guardar_tramite_final(ctx,p,"pago",_documento_final_prueba("P-1","2027-03-12",importe=10,cobro_acreditado=True))
    assert modulo._recuperar_liquidacion(p)==r
    assert modulo._fuentes_liquidacion(p)["totales"]["cobrado"]=="10.00"
    assert any(isinstance(b,api.Tabla) for b in modulo.informe_liquidacion_obra(p).bloques)


def test_liquidacion_rechaza_fuentes_y_ajustes_incompatibles(modulo):
    p=_obra_final_prueba(modulo)
    with pytest.raises(api.ErrorComplemento):
        modulo._fuentes_liquidacion(p)
    ctx=_contexto_liquidacion_prueba(modulo,p)
    ajuste=dict(concepto="Ajuste",referencia="AJ",base=1,iva=0,deduccion=0)
    for cambio in (dict(fecha_propuesta="2027-02-25"),dict(ajustes_confirmados=False),
        dict(ajustes=[ajuste,ajuste]),dict(audiencia="Sin contestación")):
        with pytest.raises(api.ErrorComplemento):
            modulo._calculo_liquidacion(p,_datos_liquidacion_prueba(**cambio))
    d=_datos_liquidacion_prueba(audiencia="Sin contestación",contestacion="")
    r=modulo._calculo_liquidacion(p,d)
    assert r["fecha_cierre_audiencia"]=="2027-03-16"
    modulo._guardar_liquidacion(ctx,p,d)
    modulo._guardar_aprobacion_liquidacion(ctx,p,_documento_final_prueba("AL","2027-03-20",aprobada=True))
    modulo._guardar_actuacion_garantia(ctx,p,_documento_final_prueba("REV","2027-03-21",clase="reversion",anula=1))
    doc=modulo.informe_liquidacion_obra(p)
    assert any("fuentes actuales difieren" in b.texto for b in doc.bloques if isinstance(b,api.Parrafo))


def _datos_cancelacion_prueba(**kw):
    return {**dict(tipo="Aval",importe=5,fecha="2027-03-15",efectividad="2027-03-16",
        referencia="CANCEL-G",justificante="Justificante G",confirmado=True,
        responsabilidades_depuradas=True,importe_confirmado=True,sin_duplicidad=True,
        retencion_conciliada=False),**kw}


def _contexto_cierre_prueba(modulo,p,base=10):
    ctx=_contexto_liquidacion_prueba(modulo,p)
    modulo._guardar_liquidacion(ctx,p,_datos_liquidacion_prueba(ajustes=[
        dict(concepto="Diferencia",referencia="AJ",base=base,iva=0,deduccion=0)]))
    modulo._guardar_aprobacion_liquidacion(ctx,p,_documento_final_prueba("AL","2027-03-10",aprobada=True))
    return ctx


@pytest.mark.parametrize("base,clase",[(10,"pago"),(-10,"reintegro")])
def test_cierre_liquidacion_saldos_independientes(modulo,base,clase):
    p=_obra_final_prueba(modulo)
    ctx=_contexto_cierre_prueba(modulo,p,base)
    d=_documento_final_prueba("P-LIQ","2027-03-12",clase=clase,importe=4,
        documento_economico="Documento contable",cobro_acreditado=True)
    with pytest.raises(api.ErrorComplemento):
        modulo._guardar_cobro_liquidacion(ctx,p,{**d,"importe":11})
    modulo._guardar_cobro_liquidacion(ctx,p,d)
    modulo._guardar_cobro_liquidacion(ctx,p,{**d,"referencia":"P-LIQ2","importe":6})
    assert modulo._fuentes_cierre(p)["pendiente_liquidacion"]=="0.00"
    modulo._guardar_cobro_liquidacion(ctx,p,_documento_final_prueba("REV","2027-03-13",clase="reversion",anula=2))
    assert modulo._decimal_cert(modulo._fuentes_cierre(p)["pendiente_liquidacion"])==(6 if base>0 else -6)
    from datetime import date
    from core.prevision_cobros import preparar_cobros
    datos=modulo.datos_cobros_tesoreria(p)
    cuenta=next(x for x in datos["cuentas"] if x["certificacion"]=="Liquidación")
    assert modulo._decimal_cert(cuenta["liquido"])==base
    assert modulo._decimal_cert(cuenta["saldo"])==(6 if base>0 else -6)
    plan=preparar_cobros(datos,date(2027,3,13),{"Liquidación":"2027-03-20"})
    assert len(plan["previstos"])==1
    assert plan["previstos"][0].importe==6
    assert plan["previstos"][0].clase==("Cobro contractual" if base>0 else "Pago operativo")
    assert len(plan["efectivos"])==1 and plan["efectivos"][0].importe==4
    modulo._guardar_cobro_liquidacion(ctx,p,{**d,"fecha":"2027-03-14","referencia":"P-LIQ3","importe":6})
    for cambio in (dict(fecha="2027-03-01"),dict(responsabilidades_depuradas=False),
                   dict(tipo="Retención en precio")):
        with pytest.raises(api.ErrorComplemento):
            modulo._guardar_cancelacion_garantia(ctx,p,_datos_cancelacion_prueba(**cambio))
    modulo._guardar_cancelacion_garantia(ctx,p,_datos_cancelacion_prueba())
    f=modulo._fuentes_cierre(p)
    assert f["pendiente_liquidacion"]=="0.00" and not f["apto"]
    with pytest.raises(api.ErrorComplemento):
        modulo._guardar_cierre_obra(ctx,p,_documento_final_prueba("CIERRE","2027-03-20",
            expediente_completo=True,responsabilidades_depuradas=True))
    assert any(isinstance(b,api.Campos) for b in modulo.informe_cierre_contrato(p).bloques)


def test_cierre_historico_y_conciliacion_completa(modulo):
    p=_obra_final_prueba(modulo)
    ctx=_contexto_cierre_prueba(modulo,p)
    for n in (1,2):
        activos=modulo._tramites_activos(modulo._contexto_tramites(p)[5])
        a=next(x for x in activos if x["clase"]=="aprobacion" and x["certificacion"]==n)
        s=a["snapshot"]
        bruto=modulo._decimal_cert(s["base"])+modulo._decimal_cert(s["iva"])
        modulo._guardar_tramite(ctx,p,"factura",_documento_final_prueba("FAC-"+str(n),"2027-03-11",
            certificacion=n,numero_factura="F-"+str(n),entrega="2026-03-01",emision="2027-03-11",
            bruto_factura=str(bruto),correcta=True,importe_bruto_confirmado=True,
            vencimiento_confirmado="",calendario_confirmado=False))
        modulo._guardar_tramite(ctx,p,"pago",_documento_final_prueba("P-"+str(n),"2027-03-12",
            certificacion=n,importe=s["liquido"],cobro_acreditado=True))
    s=modulo._tramites_finales(p)[0]["snapshot"]
    modulo._guardar_tramite_final(ctx,p,"factura",_documento_final_prueba("FAC-F","2027-03-11",
        numero_factura="F-F",entrega="2026-03-01",emision="2027-03-11",bruto_factura=s["bruto"],
        correcta=True,importe_bruto_confirmado=True,vencimiento_confirmado="",calendario_confirmado=False))
    modulo._guardar_tramite_final(ctx,p,"pago",_documento_final_prueba("P-F","2027-03-12",importe=s["liquido"],cobro_acreditado=True))
    modulo._guardar_cobro_liquidacion(ctx,p,_documento_final_prueba("P-LIQ","2027-03-12",clase="pago",
        importe=10,documento_economico="Documento",cobro_acreditado=True))
    modulo._guardar_cancelacion_garantia(ctx,p,_datos_cancelacion_prueba())
    assert modulo._fuentes_cierre(p)["apto"]
    d=_documento_final_prueba("CIERRE","2027-03-20",expediente_completo=True,responsabilidades_depuradas=True)
    with pytest.raises(api.ErrorComplemento):
        modulo._guardar_cierre_obra(ctx,p,{**d,"fecha":"2027-03-15"})
    modulo._guardar_cierre_obra(ctx,p,d)
    assert modulo._CIERRE_OBRA in p.ajustes
    assert any(isinstance(b,api.Campos) for b in modulo.informe_cierre_contrato(p).bloques)
    with pytest.raises(api.ErrorComplemento):
        modulo._guardar_cobro_liquidacion(ctx,p,_documento_final_prueba("REV","2027-03-21",clase="reversion",anula=1))


def test_resumen_certificacion_capitulos_excluyentes(modulo):
    from dataclasses import replace
    p = _obra_certificada()
    c = p.certificacion(2)
    f = c.lineas[0]
    subcap = replace(p.partidas[0], id=101, item="01.01", descripcion="Subcapítulo")
    f = replace(f, codigo="01.01.01")
    otra = replace(f, partida_id=2, codigo="01.02")
    suelta = replace(f, partida_id=3, codigo="09", sub_presupuesto="Otro")
    p.partidas += (subcap,)
    c = replace(c, lineas=(f, otra, suelta), importe_base=300,
                importe_anterior=96, importe_periodo=90, importe_origen=186, importe_saldo=114)
    p.certificacion = lambda n: c
    doc = modulo.certificacion_capitulos(p)
    tabla = next(b for b in doc.bloques if isinstance(b, api.Tabla))
    assert tabla.filas[0] == ["Instalaciones", "01", "Instalaciones", 200,64,60,124,76,62]
    assert tabla.filas[1][:2] == ["Otro","09"]
    assert tabla.filas[-1].celdas[3:] == [300,96,90,186,114,62]
    assert len(tabla.filas) == 3


def test_resumen_certificacion_capitulos_rechaza_desajuste(modulo):
    from dataclasses import replace
    p = _obra_certificada()
    c = replace(p.certificacion(2), importe_periodo=31)
    p.certificacion = lambda n: c
    with pytest.raises(api.ErrorComplemento, match="no concilian"):
        modulo.certificacion_capitulos(p)


def test_resumen_certificacion_capitulos_avance_exceso_y_base_cero(modulo):
    from dataclasses import replace
    p = _obra_certificada()
    c = p.certificacion(2)
    f = replace(c.lineas[0], importe_base=50, importe_saldo=-12)
    z = replace(f, partida_id=2, codigo="99", importe_base=0,
                importe_anterior=0, importe_periodo=10, importe_origen=10, importe_saldo=-10)
    p.certificacion = lambda n: replace(c, lineas=(f,z), importe_base=50,
                   importe_periodo=40, importe_origen=72, importe_saldo=-22)
    tabla = next(b for b in modulo.certificacion_capitulos(p).bloques if isinstance(b, api.Tabla))
    assert tabla.filas[0][-1] == 124
    assert tabla.filas[1][-1] is None
    assert tabla.filas[-1].celdas[-1] == 144


def test_hoja_economica_certificacion_preserva_tasas_historicas(modulo):
    p = _obra_registro()
    r1 = modulo._crear_registro_cert(p)
    p.ajustes["cert_registro_1"] = modulo._json_cert(r1)
    p.ajustes.update(certificacion_numero=2, cert_coef=1)
    r2 = modulo._crear_registro_cert(p)
    p.ajustes["cert_registro_2"] = modulo._json_cert(r2)
    doc = modulo.hoja_economica_certificacion(p)
    tablas = [b for b in doc.bloques if isinstance(b, api.Tabla)]
    assert tablas[0].filas[-1].celdas[1:] == [41.47,43.20,84.67]
    assert [f[3] for f in tablas[1].filas] == [0.9,1]
    p.ajustes["cert_coef"] = 0.4
    p.certificacion = lambda n: pytest.fail("No debe consultar períodos vivos")
    assert modulo.hoja_economica_certificacion(p) == doc
    p.ajustes["cert_archivo_numero"] = 1
    tabla = next(b for b in modulo.hoja_economica_certificacion(p).bloques if isinstance(b, api.Tabla))
    assert tabla.filas[-1].celdas[1:] == [0,41.47,41.47]


def test_hoja_economica_certificacion_sin_registro(modulo):
    with pytest.raises(api.ErrorComplemento, match="No existen"):
        modulo.hoja_economica_certificacion(_obra_certificada())


def _datos_pc(**kw):
    return dict(regimen="Público", sub="", codigo="PC-01", descripcion="Unidad nueva",
                unidad="m", precio=12.345678, fecha_base="2025-01-01",
                fecha="2026-02-01", referencia="PROP-1", fundamento="Costes documentados", **kw)


def _agregar_pc(modulo, p, d):
    p.ajustes[modulo._PC + str(d["numero"])] = modulo._json_cert(d)


def test_precios_contradictorios_propuesta_y_resolucion(modulo):
    p = _obra_registro()
    contrato = modulo._contrato_cert(p.ajustes)
    d = modulo._pc_propuesta(_datos_pc(), contrato, 1)
    _agregar_pc(modulo, p, d)
    tabla = next(b for b in modulo.precios_contradictorios(p).bloques if isinstance(b, api.Tabla))
    assert tabla.filas[0][-3:] == [12.345678, "Pendiente", None]
    r = modulo._pc_resolucion(dict(estado="Aprobado", fecha="2026-02-04",
                  referencia="AC-1", audiencia="AUD-1", precio=11.125), d, 2)
    _agregar_pc(modulo, p, r)
    tabla = next(b for b in modulo.precios_contradictorios(p).bloques if isinstance(b, api.Tabla))
    assert tabla.filas[0][-3:] == [12.345678, "Aprobado", 11.125]
    p.certificacion = lambda n: pytest.fail("No debe leer certificaciones")
    p.partidas = ()
    assert next(b for b in modulo.precios_contradictorios(p).bloques if isinstance(b, api.Tabla)) == tabla
    assert p.ajustes[modulo._PC + "1"] == modulo._json_cert(d)


def test_precios_contradictorios_rechaza_duplicados_y_documentos_invalidos(modulo):
    p = _obra_registro()
    contrato = modulo._contrato_cert(p.ajustes)
    d = modulo._pc_propuesta(_datos_pc(), contrato, 1)
    _agregar_pc(modulo, p, d)
    with pytest.raises(api.ErrorComplemento, match="posterior"):
        modulo._pc_propuesta({**_datos_pc(), "fecha_base":"2027-01-01"}, contrato, 2)
    with pytest.raises(api.ErrorComplemento, match="audiencia"):
        modulo._pc_resolucion(dict(estado="Aprobado", fecha="2026-02-04",
                    referencia="AC-1", audiencia="", precio=11), d, 2)
    _agregar_pc(modulo, p, modulo._pc_propuesta(_datos_pc(), contrato, 2))
    with pytest.raises(api.ErrorComplemento, match="Ya existe"):
        modulo._pc_registro(p.ajustes)


def test_precios_contradictorios_rechazo_y_nueva_propuesta(modulo):
    p = _obra_registro()
    contrato = modulo._contrato_cert(p.ajustes)
    d = modulo._pc_propuesta(_datos_pc(), contrato, 1)
    _agregar_pc(modulo, p, d)
    r = modulo._pc_resolucion(dict(estado="Rechazado", fecha="2026-02-04",
                    referencia="AC-1", audiencia="AUD-1", precio=99), d, 2)
    assert r["precio"] is None
    _agregar_pc(modulo, p, r)
    nueva = modulo._pc_propuesta({**_datos_pc(), "fecha":"2026-02-05", "referencia":"PROP-2"}, contrato, 3)
    _agregar_pc(modulo, p, nueva)
    propuestas, resoluciones = modulo._pc_registro(p.ajustes)
    assert list(propuestas) == [1,3] and list(resoluciones) == [1]
    tabla = next(b for b in modulo.precios_contradictorios(p).bloques if isinstance(b, api.Tabla))
    assert tabla.filas[0][-2:] == ["Rechazado", None]
    assert tabla.filas[1][-2:] == ["Pendiente", None]


@pytest.mark.parametrize("precio", [-1, "NaN", "Infinity", True, "0.0000001"])
def test_precios_contradictorios_precio_invalido(modulo, precio):
    with pytest.raises(api.ErrorComplemento):
        modulo._pc_precio(precio)


def _datos_ui():
    return dict(base=dict(sub="",codigo="01",descripcion="Canalización",unidad="m",
                          precio="6.00",grupos={"MO":"2.00","MAT":"3.00","EQ":"1.00"}),
                valorados={"MO":1,"MAT":3,"EQ":0}, cantidad=2.125,
                fecha="2026-02-01", referencia="UI-1", pliego="Cuadro 2 / cláusula 15",
                zona="Tramo A", fundamento="Material incorporado y mano de obra parcial")


def test_unidades_incompletas_importes_y_snapshot(modulo):
    p = _obra_registro()
    d = modulo._ui_normalizar(_datos_ui(), modulo._contrato_cert(p.ajustes), 1)
    assert d["precio_parcial"] == "4.00"
    assert d["importe"] == "8.50"
    p.ajustes[modulo._UI+"1"] = modulo._json_cert(d)
    doc = modulo.unidades_incompletas(p)
    tablas = [b for b in doc.bloques if isinstance(b, api.Tabla)]
    assert tablas[0].filas[0][-4:] == [2.125,6,4,8.5]
    assert tablas[1].filas[-1].celdas[1:] == [6,4]
    p.partidas = ()
    p.certificacion = lambda n: pytest.fail("No debe consultar certificaciones")
    assert modulo.unidades_incompletas(p) == doc


@pytest.mark.parametrize("valores", [{"MO":3,"MAT":0,"EQ":0},
    {"MO":2,"MAT":3,"EQ":1}, {"MO":0,"MAT":0,"EQ":0},
    {"MO":1,"MAT":3}, {"MO":-1,"MAT":3,"EQ":1}])
def test_unidades_incompletas_rechaza_componentes_invalidos(modulo, valores):
    p = _obra_registro()
    with pytest.raises(api.ErrorComplemento):
        modulo._ui_normalizar({**_datos_ui(),"valorados":valores}, modulo._contrato_cert(p.ajustes), 1)


def test_unidades_incompletas_rechaza_doble_registro(modulo):
    p = _obra_registro()
    contrato = modulo._contrato_cert(p.ajustes)
    d = modulo._ui_normalizar(_datos_ui(), contrato, 1)
    e = modulo._ui_normalizar({**_datos_ui(),"referencia":"UI-2"}, contrato, 2)
    p.ajustes[modulo._UI+"1"] = modulo._json_cert(d)
    p.ajustes[modulo._UI+"2"] = modulo._json_cert(e)
    with pytest.raises(api.ErrorComplemento, match="Ya existe"):
        modulo._ui_registro(p.ajustes)


def test_unidades_incompletas_base_no_inventa_desglose(modulo):
    from dataclasses import replace
    p = _obra_registro()
    x = p.hojas()[0]
    with pytest.raises(api.ErrorComplemento, match="descomposición"):
        modulo._ui_base(p, x)
    linea = api.Insumo(1,"M","Material","MAT","m",1,1,6,6)
    x = replace(x,precio_unitario=6,acu=(linea,))
    assert modulo._ui_base(p,x)["grupos"] == {"MAT":"6.00"}
    with pytest.raises(api.ErrorComplemento, match="no concilia"):
        modulo._ui_base(p,replace(x,precio_unitario=7))


def _datos_ci():
    return dict(fecha="2026-01-01",directos=10000,fuente="Presupuesto sin CI",
                plazo="Dos meses",adoptado=6,motivo="Redondeo justificado",
                lineas=[dict(concepto="Oficina de obra",tratamiento="Indirecto de obra",
                             unidad="mes",cantidad=2,precio=275,referencia="Oferta 1"),
                        dict(concepto="Caseta valorada",tratamiento="Partida o partida alzada",
                             unidad="ud",cantidad=1,precio=800,referencia="Partida 01"),
                        dict(concepto="Administración central",tratamiento="Gasto general de empresa",
                             unidad="mes",cantidad=2,precio=100,referencia="Estudio GG")])


def test_justificacion_indirectos_calcula_y_excluye(modulo):
    p = _obra_presupuesto()
    d = modulo._ci_normalizar(_datos_ci())
    assert d["indirectos"] == "550.00"
    assert d["calculado"] == "5.5000"
    assert d["importe_adoptado"] == "600.00"
    assert d["diferencia"] == "50.00"
    p.ajustes[modulo._CI_JUST] = modulo._json_cert(d)
    doc = modulo.justificacion_indirectos(p)
    tablas = [b for b in doc.bloques if isinstance(b, api.Tabla)]
    assert tablas[1].filas[1] == ["Costes indirectos estimados",550]
    assert tablas[2].filas[-1].celdas == ["K adoptado",6]
    assert modulo._ci_leer(p) == d


@pytest.mark.parametrize("base", [0,-1,"NaN",True,0.001])
def test_justificacion_indirectos_rechaza_base_invalida(modulo,base):
    with pytest.raises(api.ErrorComplemento):
        modulo._ci_normalizar({**_datos_ci(),"directos":base})


def test_justificacion_indirectos_no_duplica_conceptos(modulo):
    d = _datos_ci()
    d["lineas"].append(dict(d["lineas"][0]))
    with pytest.raises(api.ErrorComplemento, match="duplicados"):
        modulo._ci_normalizar(d)


def test_justificacion_indirectos_control_precio_unitario(modulo):
    from dataclasses import replace
    p = _obra_presupuesto()
    x = p.hojas()[0]
    r = api.Insumo(1,"M","Material","MAT","m",1,1,100,100)
    ci = api.Insumo(2,"CI","Costes indirectos","SC","%ci",1,6,100,6)
    p.hojas = lambda:[replace(x,precio_unitario=106,acu=(r,ci))]
    f = modulo._ci_contraste(p,6)[0]
    assert f[3:] == [106,6,100,6,0,"Coincide"]
    f = modulo._ci_contraste(p,5)[0]
    assert f[-2:] == [1,"Revisar"]
    p.hojas = lambda:[replace(x,precio_unitario=107,acu=(r,ci))]
    assert modulo._ci_contraste(p,6)[0][-1] == "Sin desglose conciliado"


def test_justificacion_indirectos_detecta_registro_inconsistente(modulo):
    p = _obra_presupuesto()
    d = modulo._ci_normalizar(_datos_ci())
    d["calculado"] = "99.0000"
    p.ajustes[modulo._CI_JUST] = modulo._json_cert(d)
    with pytest.raises(api.ErrorComplemento,match="inconsistente"):
        modulo.justificacion_indirectos(p)


@pytest.mark.parametrize("tipo,retencion,esperados",[("Efectivo",False,1),("Aval",False,0),
    ("Seguro de caución",False,0),("Retención en precio",True,0)])
def test_prevision_garantia_efectiva_sin_duplicar(modulo,tipo,retencion,esperados):
    from datetime import date
    from decimal import Decimal as D
    from core.prevision_cobros import preparar_cobros
    p=_obra_final_prueba(modulo)
    ctx=_contexto_cierre_prueba(modulo,p)
    modulo._guardar_cancelacion_garantia(ctx,p,_datos_cancelacion_prueba(tipo=tipo,
        retencion_conciliada=retencion))
    antes=dict(p.ajustes)
    datos=modulo.datos_cobros_tesoreria(p)
    plan=preparar_cobros(datos,date(2027,3,16))
    assert len(plan["otros_efectivos"])==esperados
    assert not plan["efectivos"]
    if esperados:
        assert plan["otros_efectivos"][0]["importe"]==D(5)
        assert plan["otros_efectivos"][0]["fecha"]==date(2027,3,16)
    assert p.ajustes==antes


@pytest.mark.parametrize("precision", [2, 3, 4, 6])
def test_vec_calculo_y_documento(modulo, precision):
    from decimal import Decimal
    p = _obra_presupuesto()
    p.decimales = precision
    datos = dict(base="178.50", opciones="10", prorrogas="20",
                 modificaciones="30", primas="1", suministros="2")
    motor = modulo._motor_vec()
    filas, total = motor.calcular(datos, precision)
    assert total == Decimal("241.50")
    p.ajustes["vec"] = dict(datos, referencia="Pliego de prueba", sin_solapes=True)
    doc = modulo.informe_vec(p)
    assert doc.bloques[2].filas[-1].celdas[-1] == 241.50
    assert p.total == 215.99
    for invalido in ("NaN", "Infinity", "-1", True, None):
        with pytest.raises(ValueError):
            motor.calcular(dict(datos, base=invalido), precision)


def test_vec_requiere_confirmacion_y_persistencia(modulo):
    p = _obra_presupuesto()
    p.estado = "elaboracion"
    with pytest.raises(api.ErrorComplemento):
        modulo.informe_vec(p)
    datos = {k: 0 for k, _ in modulo._motor_vec().CONCEPTOS}
    datos.update(base=100, referencia="Expediente de prueba", sin_solapes=True)
    ctx = SimpleNamespace(presupuesto=p, ajustes=p.ajustes,
                          pedir_datos=lambda *a, **kw: datos,
                          guardar_ajustes=lambda a: p.ajustes.update(a))
    modulo.configurar_vec(ctx)
    assert json.loads(p.ajustes["vec"])["base"] == "100.00"
    assert modulo.informe_vec(p).bloques[2].filas[-1].celdas[-1] == 100
    datos["sin_solapes"] = False
    with pytest.raises(api.ErrorComplemento):
        modulo.configurar_vec(ctx)


def test_desglose_pbl_concilia_sin_duplicar_indirectos(modulo):
    p = _obra_presupuesto()
    datos = {"indirectos": "20", "referencia": "Anejo de costes"}
    filas, total = modulo._costes_pbl(p, datos)
    assert filas[0][1] == 130
    assert filas[1][1] == 20
    assert str(total) == "215.99"
    p.ajustes["desglose_pbl"] = datos
    assert modulo.informe_desglose_pbl(p).bloques[2].filas[-1].celdas[-1] == 215.99
    with pytest.raises(api.ErrorComplemento):
        modulo._costes_pbl(p, {**datos, "indirectos": "151"})
    p.total += 1
    with pytest.raises(api.ErrorComplemento):
        modulo._costes_pbl(p, datos)


def test_anualidades_conciliadas(modulo):
    p = _obra_presupuesto()
    datos = {"distribucion": "2028;115,99\n2027;100", "referencia": "PCAP"}
    filas, total = modulo._anualidades(p, datos)
    assert [e for e,v in filas] == ["2027","2028"]
    assert str(total) == "215.99"
    p.ajustes["anualidades"] = datos
    assert modulo.informe_anualidades(p).bloques[2].filas[-1].celdas[-1] == 215.99
    for distribucion in ("2027;100\n2027;115,99", "2027;215", "2027;NaN", "2027;-1"):
        with pytest.raises(api.ErrorComplemento):
            modulo._anualidades(p, {**datos, "distribucion": distribucion})


def test_desglose_salarial_no_incrementa_pbl(modulo):
    p = _obra_presupuesto()
    datos = {"indirectos":"20", "referencia":"Anejo", "aplicacion_salarial":"Aplicable",
             "salarial":"Convenio de prueba", "salarios":[
                 {"categoria":"Oficial", "genero":"Mujer", "importe":20},
                 {"categoria":"Oficial", "genero":"Hombre", "importe":30}]}
    p.ajustes["desglose_pbl"] = datos
    estado, filas, total = modulo._salarios_pbl(p, datos)
    assert estado == "Aplicable"
    assert total == 50
    doc = modulo.informe_desglose_pbl(p)
    assert doc.bloques[2].filas[-1].celdas[-1] == 215.99
    assert doc.bloques[-2].filas[-1].celdas[-1] == 50
    for cambio in ({"salarios":[]}, {"salarial":""},
                   {"salarios":datos["salarios"]*2},
                   {"aplicacion_salarial":"No aplicable"}):
        with pytest.raises(api.ErrorComplemento):
            modulo._salarios_pbl(p, {**datos, **cambio})


def test_anualidades_tabla_editable(modulo):
    p = _obra_presupuesto()
    datos = {"distribucion":[{"ejercicio":"2027","importe":100},
                             {"ejercicio":"2028","importe":115.99}], "referencia":"PCAP"}
    assert str(modulo._anualidades(p, datos)[1]) == "215.99"
    with pytest.raises(api.ErrorComplemento):
        modulo._anualidades(p, {**datos, "distribucion":datos["distribucion"][:1]})


def test_anualidades_validacion_previa_saldos(modulo):
    p = _obra_presupuesto()
    filas, total = modulo._filas_anualidades(p, {"distribucion": [
        {"ejercicio": "2027", "importe": "100,005"}]})
    assert str(total) == "100.01"
    assert filas[0][0] == "2027"
    for importe in ("NaN", "Infinity", "-1", True, None, "abc"):
        with pytest.raises(api.ErrorComplemento):
            modulo._filas_anualidades(p, {"distribucion": [
                {"ejercicio": "2027", "importe": importe}]})
    with pytest.raises(api.ErrorComplemento):
        modulo._filas_anualidades(p, {"distribucion": [
            {"ejercicio": "2027", "importe": 100},
            {"ejercicio": "2027", "importe": 115.99}]})


def test_desglose_pbl_con_descuento_registrado(modulo):
    from dataclasses import replace
    p = _obra_presupuesto()
    p.pie = (*p.pie, replace(p.pie[0], nombre="Descuento", codigo="DTO", valor=-10))
    p.total = 205.99
    datos = {"indirectos": "20", "referencia": "Anejo"}
    filas, total = modulo._costes_pbl(p, datos)
    assert str(total) == "205.99"
    assert filas[-1][1] == -10
    with pytest.raises(api.ErrorComplemento):
        modulo._costes_pbl(p, {**datos, "indirectos": "-1"})
    p.total = 215.99
    with pytest.raises(api.ErrorComplemento):
        modulo._costes_pbl(p, datos)
