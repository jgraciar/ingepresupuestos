# SPDX-License-Identifier: GPL-3.0-or-later
"""Auditoría reproducible de muestras PZH locales sin modificar ni extraer datos."""
import argparse
from collections import Counter
from dataclasses import asdict
from decimal import Decimal
import hashlib
import json
from pathlib import Path
from core.auditoria_pzh_ampliada import auditar_obra_pzh_ampliada
from core.importes_certificados_pzh import resumir_certificaciones
from core.lector_cyp import FormatoCYPInvalido


def serializar(v):
    if isinstance(v, Decimal):
        return str(v)
    if isinstance(v, bytes):
        return v.hex()
    raise TypeError(type(v).__name__)


def resumir(datos, *, decimales=2):
    a = auditar_obra_pzh_ampliada(datos, decimales=decimales)
    precios = {c.codigo:c.precio for c in a['conceptos']}
    fases = Counter(m.fase for m in a['lineas_certificadas'])
    fases_numericas = Counter(m.fase for m in a['lineas_certificadas'] if m.parcial is not None)
    importes = ()
    estado_cert = 'sin_registros'
    if fases:
        estado_cert = 'sin_dimensiones' if not fases_numericas else 'no_conciliado'
        if fases_numericas and len(precios) == len(a['conceptos']) and all(
            m.padre in precios and m.hijo in precios for m in a['lineas_certificadas']
        ):
            try:
                ref = resumir_certificaciones(a['lineas_certificadas'], precios,
                                              decimales_parcial=decimales)
                importes = tuple(
                    {'fase': f, 'importe_a_origen_calculado': total,
                     'anterior_calculado': anterior, 'diferencia_calculada': diferencia}
                    for f,total,anterior,diferencia in ref if f in fases_numericas)
                estado_cert = 'calculo_con_precios_declarados_no_historicos'
            except (FormatoCYPInvalido,ArithmeticError):
                estado_cert = 'precios_ausentes_o_no_contrastados'
    return {
        'sha256':hashlib.sha256(datos).hexdigest(),
        'tamaño_bytes':len(datos),
        'conceptos':len(a['conceptos']),
        'precios_presentes':sum(c.precio is not None for c in a['conceptos']),
        'relaciones':len(a['relaciones']),
        'relaciones_con_sufijo_opaco':sum(bool(x.sufijo_opaco) for x in a['relaciones']),
        'jerarquia_sin_ambiguedad':a['jerarquia']['identidad_y_grafo_sin_ambiguedad'],
        'mediciones':len(a['mediciones']),
        'marcas_medicion':dict(Counter(m.marca for m in a['mediciones'])),
        'grupos_medicion':dict(Counter(g.estado for g in a['grupos_medicion'])),
        'grupos_con_incidencias':[asdict(g) for g in a['grupos_medicion'] if g.estado!='conciliado_a_precision'],
        'capitulos':dict(Counter(c.estado for c in a['capitulos'])),
        'capitulos_con_incidencias':[asdict(c) for c in a['capitulos'] if c.estado!='conciliado_a_centimos'],
        'registros_certificacion_por_fase':dict(fases),
        'registros_certificacion_numericos_por_fase':dict(fases_numericas),
        'estado_importes_certificacion':estado_cert,
        'importes_provisionales_fases_registradas':importes,
        'decimales_parcial':decimales,
        'importacion_autorizada':False,
    }


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('archivos', nargs='+', type=Path)
    p.add_argument('--decimales', type=int, default=2)
    args = p.parse_args()
    resultados = []
    try:
        for ruta in args.archivos:
            if ruta.stat().st_size>256*1024*1024:
                raise ValueError('Archivo superior al límite PZH.')
            resultados.append(resumir(ruta.read_bytes(), decimales=args.decimales))
    except (OSError,ValueError) as e:
        p.exit(2, f'No se pudo auditar: {e}\n')
    print(json.dumps(resultados, ensure_ascii=False, indent=2, default=serializar))


if __name__ == '__main__':
    main()
