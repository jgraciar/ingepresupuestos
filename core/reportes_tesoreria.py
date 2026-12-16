# SPDX-License-Identifier: GPL-3.0-or-later
"""Exportación de tesorería sin modificar el presupuesto."""
from types import SimpleNamespace
from ingepresupuestos import api
from core.complementos import reportes, contexto
from core.reportes_comparativos import _tabla,_n
from core.tesoreria_obra import analizar_tesoreria

def documento_tesoreria(nombre,moneda,flujos,fecha_base,saldo_inicial,tasa_anual,decimales=2, *, resultado_archivado=None):
    r=(analizar_tesoreria(flujos,fecha_base,saldo_inicial,tasa_anual,decimales)
       if resultado_archivado is None else resultado_archivado)
    credito=r if 'resultado' in r else None
    if credito is not None:
        r=credito['resultado']
    d=decimales
    bloques=[api.Campos([("Obra",nombre),("Moneda",moneda),
        ("Fecha base",fecha_base.isoformat()),("Tasa efectiva anual",format(tasa_anual*100,"f")+" %"),
        ("Base temporal","ACT/365 fijo")]),
        api.Parrafo("Previsión de flujos de caja al cierre diario, no contabilidad de devengo. "
            "Las fechas e importes son los del escenario; no se generan obligaciones contractuales. "
            "No se presupone el orden de movimientos del mismo día. El VAN y la TIR excluyen "
            "saldo inicial y financiación. Los intereses y comisiones son pagos explícitos."),
        api.Titulo("Resumen de tesorería",2),
        _tabla(["Concepto",("Importe",d)],[[nombre_,_n(r[k])] for nombre_,k in (
            ("Saldo inicial","saldo_inicial"),("Cobros contractuales","cobros_contractuales"),
            ("Otros cobros","otros_cobros"),("Pagos operativos","pagos_operativos"),
            ("Disposiciones","disposiciones"),("Amortización de principal","amortizaciones"),
            ("Costes financieros","costes_financieros"),("Saldo final","saldo_final"),
            ("Necesidad máxima antes de financiación","financiacion_necesaria"),
            ("Déficit residual con financiación","deficit_residual"),("VAN operativo","van_operativo"))]),
        api.Campos([("Fecha necesidad máxima",r["fecha_necesidad"].isoformat()),
            ("Fecha déficit residual",r["fecha_deficit"].isoformat()),
            ("TIR operativa",format(r["tir_operativa"]*100,".4f")+" %" if r["tir_operativa"] is not None else r["estado_tir"])]),
        api.Titulo("Previsión mensual",2),
        _tabla(["Mes",("Cobros",d),("Pagos",d),("Disposiciones",d),("Amortización",d),
                ("Costes financieros",d),("Saldo sin financiación",d),("Saldo final",d),("Saldo mínimo",d)],
            [[p.mes,_n(p.cobros),_n(p.pagos),_n(p.disposiciones),_n(p.amortizaciones),
              _n(p.costes_financieros),_n(p.saldo_operativo),_n(p.saldo_final),_n(p.saldo_minimo)] for p in r["periodos"]]),
        api.SaltoPagina(),api.Titulo("Movimientos previstos",2),
        _tabla(["Fecha","Clase","Concepto",("Importe",d)],
            [[f.fecha.isoformat(),f.clase,f.concepto,_n(f.importe)] for f in r["flujos"]])]
    if credito is not None:
        bloques.extend([api.SaltoPagina(),api.Titulo("Línea de crédito simulada",2),
            _tabla(["Concepto",("Importe",d)],[[titulo,_n(credito[k])] for titulo,k in (
                ("Deuda pendiente","deuda_final"),("Máximo utilizado","maximo_utilizado"),
                ("Límite disponible","limite_disponible"),("Costes financieros","costes_financieros"))])])
    doc=api.Documento("Tesorería y rentabilidad de obra",bloques,horizontal=True)
    reportes.comprobar(doc)
    return doc

def exportar_tesoreria(proyecto_id,nombre,moneda,flujos,fecha_base,saldo_inicial,tasa_anual,ruta,decimales=2, *, resultado_archivado=None):
    doc=documento_tesoreria(nombre,moneda,flujos,fecha_base,saldo_inicial,tasa_anual,decimales,
                            resultado_archivado=resultado_archivado)
    p=SimpleNamespace(id=proyecto_id,nombre=nombre,moneda=contexto.moneda(moneda))
    reportes.generar_documento(doc,p,ruta,proyecto={"id":proyecto_id,"nombre":nombre,"moneda":moneda})
