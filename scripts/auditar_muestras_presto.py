# SPDX-License-Identifier: GPL-3.0-or-later
"""Auditoría por componentes de muestras Presto/PZH: solo lectura.

Ejecutar desde el repositorio con PYTHONPATH=. y rutas a los originales.
Cada lector informa por separado para que una variante no interpretada
no oculte evidencia independiente (por ejemplo, líneas de certificación).
"""
import argparse
from collections import Counter
from dataclasses import asdict
from decimal import Decimal
import hashlib
import json
import struct
from pathlib import Path
from core.auditoria_estructura_pzh import leer_identidades_pzh
from core.auditoria_pzh_ampliada import auditar_obra_pzh_ampliada
from core.importes_certificados_pzh import auditar_conceptos_economicos_pzh, resumir_certificaciones
from core.indice_conceptos_moderno import leer_indice_conceptos
from core.inventario_fases_f12 import inventariar_fases_f12
from core.mediciones_pzh import auditar_mediciones_pzh, leer_certificaciones_pzh
from core.pie_nativo_moderno import leer_pie_nativo
from core.pie_pzh_auditoria import auditar_pie_pzh
from core.relaciones_pzh import auditar_relaciones_pzh

LIMITE = 256 * 1024 * 1024


def _serializar(v):
    if isinstance(v, Decimal):
        return str(v)
    if isinstance(v, bytes):
        return v.hex()
    raise TypeError(type(v).__name__)


def auditar_archivo(datos):
    if not isinstance(datos, bytes) or len(datos) > LIMITE:
        raise ValueError('Archivo fuera del alcance.')
    r = {'sha256': hashlib.sha256(datos).hexdigest(),
         'bytes': len(datos), 'cabecera': datos[:4].hex(),
         'importacion_autorizada': False, 'componentes': {}}

    def intentar(nombre, lector, proyeccion):
        try:
            v = lector(datos)
            r['componentes'][nombre] = {'estado': 'leido', 'datos': proyeccion(v)}
            return v
        except (ValueError, ArithmeticError, KeyError, struct.error) as e:
            r['componentes'][nombre] = {'estado': 'no_contrastado', 'error': str(e)}
            return None

    if datos[:4] == bytes(4):
        r['formato'] = 'PZH'
        intentar('pie', auditar_pie_pzh, asdict)
        intentar('identidades', leer_identidades_pzh, len)
        cs = intentar('conceptos_economicos', auditar_conceptos_economicos_pzh,
                      lambda xs: {'registros': len(xs), 'precios_presentes': sum(x.precio is not None for x in xs)})
        intentar('relaciones', auditar_relaciones_pzh,
                 lambda xs: {'registros': len(xs),
                             'factores_explicitos': sum(13 in x.relacion.campos for x in xs),
                             'campos_opacos': dict(Counter(t for x in xs for t, _ in x.campos_opacos))})
        intentar('mediciones', auditar_mediciones_pzh,
                 lambda xs: {'registros': len(xs), 'referencias': sum(x.referencia is not None for x in xs)})
        cert = intentar('registros_certificacion', leer_certificaciones_pzh,
                        lambda xs: {'por_fase': dict(Counter(x.fase for x in xs)),
                                    'numericos_por_fase': dict(Counter(x.fase for x in xs if x.parcial is not None))})
        fases_numericas = {x.fase for x in cert or () if x.parcial is not None}
        if fases_numericas and cs and len({c.codigo for c in cs}) == len(cs):
            def provisional(_):
                # No materializar fases anteriores sin registros como ceros.
                xs = resumir_certificaciones(cert, {c.codigo:c.precio for c in cs}, decimales_parcial=2)
                return [{'fase': f, 'importe_calculado': total} for f, total, _, _ in xs if f in fases_numericas]
            intentar('importes_provisionales_precios_actuales', provisional, lambda xs: xs)
        intentar('contraste_interno', auditar_obra_pzh_ampliada,
                 lambda a: {'grupos_medicion': dict(Counter(g.estado for g in a['grupos_medicion'])),
                            'capitulos': dict(Counter(c.estado for c in a['capitulos'])),
                            'jerarquia_sin_ambiguedad': a['jerarquia']['identidad_y_grafo_sin_ambiguedad']})
    elif datos[:2] == b'\x0c\x00':
        r['formato'] = 'Presto familia 12'
        intentar('indice', leer_indice_conceptos,
                 lambda x: {'familia': x.familia, 'revision': x.revision, 'conceptos': len(x.conceptos)})
        intentar('pie', leer_pie_nativo, asdict)
        intentar('fases', inventariar_fases_f12,
                 lambda x: {'fechas': len(x.fechas), 'clases_fechas': dict(Counter(f.clase for f in x.fechas)),
                            'clases_relaciones': dict(Counter(f.clase for f in x.relaciones))})
    else:
        r['formato'] = 'no_contrastado'
    return r


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('archivos', type=Path, nargs='+')
    args = parser.parse_args()
    resultados = []
    for ruta in args.archivos:
        if ruta.stat().st_size > LIMITE:
            parser.error('Archivo superior al límite: '+ruta.name)
        resultados.append({'archivo': ruta.name, **auditar_archivo(ruta.read_bytes())})
    print(json.dumps(resultados, ensure_ascii=False, indent=2, default=_serializar))


if __name__ == '__main__':
    main()
