# SPDX-License-Identifier: GPL-3.0-or-later
"""Informe financiero sobre calendarios expresos, sin modificar presupuestos."""
from types import SimpleNamespace
from ingepresupuestos import api
from core.complementos import reportes, contexto
from core.reportes_comparativos import _tabla, _n
from core.finanzas_ofertas import analizar_finanzas

def documento_financiero(archivo, escenarios, fecha_base, tasa_anual, *, resultados_archivados=None):
    resultados=(analizar_finanzas(archivo,escenarios,fecha_base,tasa_anual)
                if resultados_archivados is None else resultados_archivados)
    c=archivo.ofertas[0].comparacion
    d=c.decimales
    ofertas={o.proyecto_id:o for o in archivo.ofertas}
    bloques=[api.Campos([("Presupuesto base",c.nombre_base),("Serie",archivo.nombre),
        ("Captura UTC",archivo.creada_utc),("Moneda",c.moneda),
        ("Fecha de valoración",fecha_base.isoformat()),
        ("Tasa efectiva anual",format(tasa_anual*100,"f")+" %"),
        ("Base temporal","ACT/365 fijo")]),
        api.Parrafo("Perspectiva del contratante. Los calendarios son hipótesis expresas; "
            "los pagos contractuales concilian con el total original de cada oferta, "
            "incluido su pie. Los costes adicionales se identifican aparte. "
            "No se presupone que los alcances sean equivalentes ni se recomienda adjudicación."),
        api.Titulo("Resumen financiero",2),
        _tabla(["Oferta",("Total original",d),("Costes adicionales",d),("Desembolso nominal",d),
                ("Valor actual del coste",d),("Nominal menos VA",d),("Máximo diario",d)],
            [[ofertas[r.oferta_id].comparacion.nombre_nuevo+" (#"+str(r.oferta_id)+")",
              _n(r.total_oferta),_n(r.adicionales),_n(r.total_nominal),_n(r.valor_actual),
              _n(r.diferencia_temporal),_n(r.desembolso_maximo_diario)] for r in resultados]),
        api.Parrafo("El valor actual total se redondea una vez, después de sumar los valores actuales "
                    "sin redondear. Por ello, los valores mostrados por pago pueden diferir en céntimos de su suma.")]
    for r in resultados:
        o=ofertas[r.oferta_id]
        bloques.extend([api.SaltoPagina(),api.Titulo(o.comparacion.nombre_nuevo+" (#"+str(r.oferta_id)+")",2),
            api.Campos([("Primer pago",r.primer_pago.isoformat()),("Último pago",r.ultimo_pago.isoformat()),
                        ("Partidas pendientes de homogeneizar",str(o.homogeneizacion.pendientes)),
                        ("Estimaciones de alcance",str(o.homogeneizacion.estimaciones))]),
            _tabla(["Fecha","Concepto","Clase",("Días",0),("Pago",d),("Valor actual",d)],
                [[p.fecha.isoformat(),p.concepto,"Adicional" if p.adicional else "Contractual",
                  dias,_n(p.importe),_n(va)] for p,dias,va in r.pagos])])
    doc=api.Documento("Análisis financiero de ofertas",bloques,horizontal=True)
    reportes.comprobar(doc)
    return doc

def exportar_financiero(archivo, escenarios, fecha_base, tasa_anual, ruta, *, resultados_archivados=None):
    doc=documento_financiero(archivo,escenarios,fecha_base,tasa_anual,
                            resultados_archivados=resultados_archivados)
    c=archivo.ofertas[0].comparacion
    p=SimpleNamespace(id=archivo.proyecto_base_id,nombre=c.nombre_base,moneda=contexto.moneda(c.moneda))
    reportes.generar_documento(doc,p,ruta,proyecto={"id":archivo.proyecto_base_id,
        "nombre":c.nombre_base,"moneda":c.moneda})
