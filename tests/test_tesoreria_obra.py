# SPDX-License-Identifier: GPL-3.0-or-later
from datetime import date,timedelta
from decimal import Decimal as D
import pytest
from core.comparar_presupuestos import ComparacionInvalida
from core.tesoreria_obra import Flujo,analizar_tesoreria,simular_retraso_cobros

I=date(2026,1,1)

def f(dias,clase,importe):
    return Flujo(I+timedelta(days=dias),clase,D(importe),clase)

def test_tesoreria_financiacion_y_periodos():
    flujos=(f(0,"Pago operativo",100),f(0,"Disposición de financiación",80),
            f(365,"Cobro contractual",120),f(365,"Amortización de principal",80),
            f(365,"Coste financiero",5))
    r=analizar_tesoreria(flujos,I,D(10),D(".10"))
    assert r["saldo_final"]==25
    assert r["saldo_operativo"]==30
    assert r["financiacion_necesaria"]==90
    assert r["deficit_residual"]==10
    assert r["costes_financieros"]==5
    assert r["maximo_disposicion_neta"]==80 and r["disposicion_neta_final"]==0
    assert r["van_operativo"]==D("9.09")
    assert r["tir_operativa"]==D(".2")
    assert len(r["periodos"])==13 and r["periodos"][1].mes=="2026-02"
    assert r["periodos"][1].saldo_final==-10 and r["periodos"][1].cobros==0
    assert r["fecha_necesidad"]==I
    assert r["fecha_deficit"]==I

def test_tesoreria_retraso_y_dias_intramensuales():
    flujos=(f(0,"Pago operativo",100),f(3,"Cobro contractual",100),
            f(4,"Pago operativo",90),f(40,"Cobro contractual",100))
    normal=analizar_tesoreria(flujos,I,D(0),D(0))
    tarde=analizar_tesoreria(simular_retraso_cobros(flujos,10),I,D(0),D(0))
    assert normal["financiacion_necesaria"]==100
    assert tarde["financiacion_necesaria"]==190
    assert normal["saldo_final"]==tarde["saldo_final"]==10
    assert normal["tir_operativa"] is None
    assert flujos[1].fecha==I+timedelta(days=3)
    assert normal["van_operativo"]==10

def test_tesoreria_rechazos():
    for flujos in ((),(f(-1,"Pago operativo",1),),(f(0,"Desconocido",1),),
                  (f(0,"Pago operativo","NaN"),),(f(0,"Pago operativo","0.001"),),
                  (f(0,"Pago operativo",-1),)):
        with pytest.raises(ComparacionInvalida):
            analizar_tesoreria(flujos,I,D(0),D(0))
    with pytest.raises(ComparacionInvalida):
        simular_retraso_cobros((),-1)

def test_tesoreria_exporta_pdf_xlsx(tmp_path):
    from core.reportes_tesoreria import exportar_tesoreria
    from openpyxl import load_workbook
    import pypdfium2 as pdfium
    flujos=(f(0,"Pago operativo",100),f(365,"Cobro contractual",120))
    for ext in ("pdf","xlsx"):
        ruta=tmp_path/("tesoreria."+ext)
        exportar_tesoreria(1,"Obra de prueba","Euros",flujos,I,D(0),D(".1"),ruta)
        assert ruta.stat().st_size>100
        if ext=="pdf":
            pdf=pdfium.PdfDocument(str(ruta))
            try:
                texto=" ".join(pdf[i].get_textpage().get_text_range() for i in range(len(pdf)))
                assert "Previsión mensual" in texto and "VAN operativo" in texto
            finally:
                pdf.close()
        else:
            wb=load_workbook(ruta,data_only=True)
            try:
                vals=[x for ws in wb for row in ws.values for x in row]
                assert "VAN operativo" in vals and 9.09 in vals
            finally:
                wb.close()


def test_sensibilidad_tesoreria_variaciones_independientes():
    from core.sensibilidad_financiera import HipotesisTesoreria, sensibilidad_tesoreria
    fs=(f(0,"Pago operativo",100),f(3,"Cobro contractual",100),
        f(4,"Pago operativo",90),f(40,"Cobro contractual",100))
    filas=sensibilidad_tesoreria(fs,I,D(0),D(0),(
        HipotesisTesoreria("Retraso",10),
        HipotesisTesoreria("Costes",variacion_costes=D(".1"))))
    assert filas[0]["saldo_final"]==10
    assert filas[1]["necesidad"]==190
    assert filas[1]["diferencia_necesidad"]==90
    assert filas[2]["saldo_final"]==-9
    assert filas[2]["diferencia_van"]==-19
    assert fs[1].fecha==I+timedelta(days=3) and fs[0].importe==100


def test_sensibilidad_tesoreria_credito():
    from core.sensibilidad_financiera import HipotesisTesoreria, sensibilidad_tesoreria
    from core.financiacion_obra import LineaCredito
    fs=(f(0,"Pago operativo",100),f(365,"Cobro contractual",120))
    linea=LineaCredito(D(200),D(0),D(0),I+timedelta(days=365))
    filas=sensibilidad_tesoreria(fs,I,D(0),D(0),(
        HipotesisTesoreria("Interés",variacion_tin=D(".1")),),linea=linea)
    assert filas[0]["costes_financieros"]==0
    assert filas[1]["costes_financieros"]>0
    assert filas[1]["saldo_final"]<filas[0]["saldo_final"]
    assert linea.tin_anual==0
    with pytest.raises(ComparacionInvalida):
        sensibilidad_tesoreria(fs,I,D(0),D(0),(HipotesisTesoreria("Retraso",1),),linea=linea)


@pytest.mark.parametrize("h", [
    ("Base",0,D(0),D(0)),("x",-1,D(0),D(0)),
    ("x",0,D("NaN"),D(0)),("x",0,D("-1.01"),D(0)),
    ("x",0,D(0),D(".1"))])
def test_sensibilidad_tesoreria_rechazos(h):
    from core.sensibilidad_financiera import HipotesisTesoreria, sensibilidad_tesoreria
    with pytest.raises(ComparacionInvalida):
        sensibilidad_tesoreria((f(0,"Pago operativo",100),),I,D(0),D(0),
                              (HipotesisTesoreria(*h),))
