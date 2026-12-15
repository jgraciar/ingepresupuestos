# SPDX-License-Identifier: GPL-3.0-or-later
"""El detector registral no necesita conexión en sus pruebas unitarias."""
import pytest
from scripts.vigilar_convenios import leer_tramites, comparar, _SoloRegistro


CODIGO = "11000735011981"


def fila(fecha, tramite="ACUERDOS DERIVADOS DE CONVENIOS", codigo=CODIGO):
    return (f"<tr><td>{codigo}</td><td>CONSTRUCCION Y OBRAS PUBLICAS</td>"
            f"<td>{tramite}</td><td>Cádiz</td><td>{fecha}</td>"
            "<td>01/01/2021</td><td>31/12/2025</td><td></td></tr>")


def test_diferencias_regcon_y_fechas():
    previa=leer_tramites("<table>"+fila("05/01/2026")+"</table>",CODIGO)
    actual=leer_tramites("<table>"+fila("30/06/2026","ACUERDO DE MEDIACIÓN<br>Trámite del convenio")
                        +fila("05/01/2026")+fila("01/01/2026",codigo="29000095011982")+"</table>",CODIGO)
    assert len(actual)==2
    assert actual[0]["publicacion"]=="2026-06-30"
    assert actual[0]["tramite"]=="ACUERDO DE MEDIACIÓN Trámite del convenio"
    assert actual[0]["vigencia_hasta"]=="2025-12-31"
    dif=comparar(previa,actual)
    assert dif["nuevas"]==actual[:1]
    assert dif["ya_no_visibles"]==[] and not dif["sin_ancla_comun"]
    assert comparar(previa,actual[:1])["sin_ancla_comun"]
    assert comparar(previa,previa*2)["nuevas"]==previa


@pytest.mark.parametrize("html", ["<html>Acceso no disponible</html>",
                                    fila("31/02/2026"),
                                    f"<table><tr><td>{CODIGO}</td></tr></table>"])
def test_regcon_no_confunde_error_con_ausencia_de_novedades(html):
    with pytest.raises(ValueError):
        leer_tramites(html,CODIGO)


def test_codigo_y_redireccion_restringidos():
    with pytest.raises(ValueError):
        leer_tramites("<table></table>","123")
    for url in ("http://expinterweb.mites.gob.es/regcon/",
                "https://example.org/", "https://expinterweb.mites.gob.es:444/"):
        with pytest.raises(ValueError,match="Redirección externa"):
            _SoloRegistro().redirect_request(None,None,302,"",{},url)
