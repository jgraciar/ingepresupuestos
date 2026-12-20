# SPDX-License-Identifier: GPL-3.0-or-later
"""Reproduce el inventario de mediciones 41000 con originales locales."""
import argparse
from collections import Counter
import hashlib
import io
import json
from pathlib import Path
from core.auditoria_mediciones_menfis import auditar_mediciones_menfis
from core.auditoria_menfis_ole import CFB
from core.cabecera_ole_50000 import auditar_cabecera_50000


def evidencia(rutas, artefacto):
    muestras = []
    totales = Counter()
    fuera = []
    configuraciones = []
    compresiones = Counter()
    precision = Counter()
    estados_totales = Counter()
    for p in sorted(rutas):
        b = p.read_bytes()
        if not b.startswith(CFB):
            fuera.append({'muestra': p.name, 'motivo': 'contenedor_no_OLE'})
            continue
        r = auditar_mediciones_menfis(b)
        if r is None:
            from xlrd.compdoc import CompDoc
            flujo = CompDoc(b, logfile=io.StringIO()).get_named_stream('50000/GENCAB')
            if flujo is not None:
                try:
                    cabecera = auditar_cabecera_50000(flujo)
                except ValueError as exc:
                    cabecera = {'estado': 'no_contrastada', 'motivo': str(exc)}
                configuraciones.append({'muestra': p.name, 'sha256': hashlib.sha256(b).hexdigest(),
                                        **cabecera})
            fuera.append({'muestra': p.name, 'motivo': 'sin_flujo_41000'})
            continue
        if r['cabecera_50000'] is not None:
            configuraciones.append({'muestra': p.name, 'sha256': hashlib.sha256(b).hexdigest(),
                                    **r['cabecera_50000']})
        compresiones.update(r['compresiones'])
        precision.update(r['estados_precision'])
        estados_totales.update(r['estados'])
        n = sum(x.get('detalle', {}).get('lineas', 0) for x in r['filas'])
        f = sum(x.get('detalle', {}).get('grupos_formula', 0) for x in r['filas'])
        totales.update(r['estados_detalle'])
        totales['lineas'] += n
        totales['formulas'] += f
        bloques = []
        for x in r['filas']:
            detalle = x.get('detalle', {})
            bloques.append({
                'relacion': x['relacion'], 'offset': x['offset'],
                'bytes_originales': x['bytes_originales'], 'bytes_guardados': x['bytes_guardados'],
                'cantidad_relacion': x['cantidad_relacion'],
                'estado_total': x['estado'],
                'compresion': x['compresion'],
                **{k: x[k] for k in ('sha256_descodificado', 'motivo_compresion', 'diferencia', 'contraste_precision') if k in x},
                **{k: detalle[k] for k in ('estado', 'mascara', 'lineas', 'grupos_formula',
                   'cantidad_total', 'suma_por_fila', 'suma_al_final', 'motivo') if k in detalle}
            })
        muestras.append({
            'muestra': p.name, 'sha256': hashlib.sha256(b).hexdigest(),
            'bloques': r['bloques'], 'estados_totales': r['estados'],
            'estados_detalle': r['estados_detalle'], 'lineas': n, 'grupos_formula': f,
            'compresiones': r['compresiones'], 'estados_precision': r['estados_precision'],
            'precision_candidata': (r['cabecera_50000'] or {}).get('precision_medicion_candidata'),
            'detalle_bloques': bloques,
            'formula_ejemplos': [{k: x[k] for k in ('relacion', 'cantidad_relacion', 'detalle')}
                                 for x in r['filas'] if x.get('detalle', {}).get('grupos_formula')]
        })
    return {'artefacto': artefacto, 'muestras': muestras, 'fuera_de_alcance': fuera,
            'totales': dict(totales), 'compresiones': dict(compresiones),
            'estados_totales': dict(estados_totales), 'estados_precision': dict(precision),
            'configuraciones': configuraciones, 'importacion_autorizada': False}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('directorio', type=Path)
    p.add_argument('--artefacto', type=int, required=True)
    p.add_argument('--salida', type=Path, required=True)
    args = p.parse_args()
    rutas = list(args.directorio.rglob('*.men'))
    if not rutas:
        p.error('No se encontraron archivos originales.')
    res = evidencia(rutas, args.artefacto)
    args.salida.write_text(json.dumps(res, ensure_ascii=False, indent=2)+'\n', encoding='utf-8')


if __name__ == '__main__':
    main()
