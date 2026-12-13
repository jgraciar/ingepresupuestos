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
    assert len(registros) == 16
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
    assert modulo.justificacion_precios(p).titulo == "Anejo de justificación de precios"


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
    with pytest.raises(api.ErrorComplemento):
        modulo.liquidacion_obra(p)


def test_liquidacion_no_confunde_saldo_de_obra_con_pagos(modulo):
    p = _obra_certificada()
    doc = modulo.liquidacion_obra(p)
    assert len([b for b in doc.bloques if isinstance(b, api.Tabla)]) == 1
    assert any("Saldo de liquidación no calculado" in b.texto
               for b in doc.bloques if isinstance(b, api.Parrafo))
    p.ajustes = {"liq_confirmado": True, "liq_referencia": "CF-01",
                 "liq_final": 120, "liq_abonos": 80,
                 "liq_otros_creditos": 5, "liq_deducciones": 3,
                 "liq_detalle": "Créditos y deducciones contrastados",
                 "liq_huella": modulo._huella_liquidacion(p, p.certificacion(2))}
    doc = modulo.liquidacion_obra(p)
    tabla = [b for b in doc.bloques if isinstance(b, api.Tabla)][-1]
    assert tabla.filas[-1].celdas[-1] == 42
    p.ajustes["liq_abonos"] = "80"
    assert len([b for b in modulo.liquidacion_obra(p).bloques
                if isinstance(b, api.Tabla)]) == 1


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


def test_justificacion_indirectos_documentados(modulo):
    p = _obra_presupuesto()
    p.ajustes = {"jp_confirmado": True, "jp_cd": 1000, "jp_ci": 40,
                 "jp_ci_detalle": "Instalaciones provisionales"}
    bloques = modulo._justificacion_documentada(p)
    assert any("4 %" in b.texto for b in bloques if isinstance(b, api.Parrafo))
    p.ajustes["jp_cd"] = 0
    assert any("pendientes de justificar" in b.texto
               for b in modulo._justificacion_documentada(p) if isinstance(b, api.Parrafo))


def test_unidad_incompleta_valor_documentado_y_huella(modulo):
    from dataclasses import replace
    p = _obra_presupuesto()
    x = p.hojas()[0]
    pref = f"cp2_{x.id}_"
    p.ajustes = {pref+"referencia": "PPTP 3.1", pref+"criterio": "Parte ejecutada",
                 pref+"importe": 4, pref+"confirmado": True,
                 pref+"huella": modulo._huella_partida(x)}
    assert modulo._incompletas(p, x)[-1].filas == [["Parte ejecutada reconocida", 4]]
    assert isinstance(modulo._incompletas(p, replace(x, precio_unitario=11))[0], api.Parrafo)


def _datos_economia(modulo, p, c, iva=21):
    pref = f"cert_{c.periodo.numero}_"
    p.ajustes.update({pref+k: v for k, v in
        {"confirmado": True, "ref": "Contrato", "huella": modulo._huella_cert(c),
         "gg": 13, "bi": 6, "coef": .9, "ajuste": 0, "iva": iva,
         "deduccion": 0}.items()})


def test_certificacion_economia_por_periodo_no_retroactiva(modulo):
    from dataclasses import replace
    p = _obra_certificada()
    c2 = p.certificacion(2)
    c1 = replace(c2, periodo=p.certificaciones[0], importe_periodo=32,
                 lineas=(replace(c2.lineas[0], medicion_periodo=4,
                                  precio_unitario=8, importe_periodo=32),))
    p.certificacion = lambda n: {1: c1, 2: c2}[n]
    _datos_economia(modulo, p, c2)
    assert modulo._economia_periodo(p, c2)[-1] == 38.88
    assert isinstance(modulo._economia_certificacion(p, c2, True)[0], api.Parrafo)
    _datos_economia(modulo, p, c1, iva=10)
    tabla = modulo._economia_certificacion(p, c2, True)[1]
    assert tabla.filas[-1].celdas[-1] == 76.58
    assert modulo._economia_periodo(p, replace(c2, importe_periodo=31)) is None
