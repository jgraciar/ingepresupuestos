# SPDX-License-Identifier: GPL-3.0-or-later
"""Reproduce el inventario de mediciones 41000 con originales locales."""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
from core.auditoria_mediciones_menfis import auditar_mediciones_menfis
from core.auditoria_menfis_ole import CFB


def evidencia(rutas, artefacto):
    muestras = []
    totales = Counter()
    fuera = []
    for p in sorted(rutas):
        b = p.read_bytes()
        if not b.startswith(CFB):
            fuera.append({'muestra': p.name, 'motivo': 'contenedor_no_OLE'})
            continue
        r = auditar_mediciones_menfis(b)
        if r is None:
            fuera.append({'muestra': p.name, 'motivo': 'sin_flujo_41000'})
            continue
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
                **{k: detalle[k] for k in ('estado', 'mascara', 'lineas', 'grupos_formula',
                   'cantidad_total', 'suma_por_fila', 'suma_al_final', 'motivo') if k in detalle}
            })
        muestras.append({
            'muestra': p.name, 'sha256': hashlib.sha256(b).hexdigest(),
            'bloques': r['bloques'], 'estados_totales': r['estados'],
            'estados_detalle': r['estados_detalle'], 'lineas': n, 'grupos_formula': f,
            'detalle_bloques': bloques,
            'formula_ejemplos': [{k: x[k] for k in ('relacion', 'cantidad_relacion', 'detalle')}
                                 for x in r['filas'] if x.get('detalle', {}).get('grupos_formula')]
        })
    return {'artefacto': artefacto, 'muestras': muestras, 'fuera_de_alcance': fuera,
            'totales': dict(totales), 'importacion_autorizada': False}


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
