# SPDX-License-Identifier: GPL-3.0-or-later
"""Auditoría local de catálogos nativos sin modificación ni exportación.

Uso: python -m core.auditoria_catalogo_nativo archivo
La salida JSON contiene métricas, no rutas, textos ni claves de terceros.
"""
import argparse
from collections import Counter
import hashlib
import json
import sys

from core.lector_cyp import leer_cyp, FormatoCYPInvalido
from core.revision_catalogo_nativo import preparar_revision


def resumir_catalogo(base):
    revision = preparar_revision(base)
    conceptos = revision.conceptos
    estados = Counter(c.estado for c in conceptos.values())
    familias = Counter(c.familia_propuesta for c in conceptos.values())
    incidencias = Counter(i for c in conceptos.values() for i in c.incidencias)
    return {
        "version": base.version,
        "registros": len(base.registros),
        "bytes_datos": base.bytes_datos,
        "bloques_libres": base.bloques_libres,
        "bytes_libres": base.bytes_libres,
        "conceptos_interpretados": len(conceptos),
        "conceptos_pendientes_lectura": len(revision.pendientes_lectura),
        "agrupaciones": len(revision.agrupaciones),
        "conceptos_bloqueados": len(revision.bloqueados),
        "conceptos_sin_incidencias_detectadas": len(conceptos) - len(revision.bloqueados),
        "estados_economicos": dict(sorted(estados.items())),
        "familias_propuestas": dict(sorted(familias.items())),
        "incidencias": dict(sorted(incidencias.items())),
        "autorizacion_importacion": False,
    }


def auditar_archivo(ruta):
    """Identifica por SHA-256 el mismo flujo leído, sin publicar su contenido."""
    with open(ruta, "rb") as f:
        # El hash se calcula mientras el lector consume el flujo; después
        # se incluyen los posibles bytes restantes del archivo.
        huella = hashlib.sha256()

        class Flujo:
            def read(self, n=-1):
                bloque = f.read(n)
                huella.update(bloque)
                return bloque

        flujo = Flujo()
        base = leer_cyp(flujo)
        while flujo.read(1024 * 1024):
            pass
    resumen = resumir_catalogo(base)
    resumen["sha256"] = huella.hexdigest()
    return resumen


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archivo")
    args = parser.parse_args(argv)
    try:
        resultado = auditar_archivo(args.archivo)
    except (OSError, FormatoCYPInvalido):
        print("No se pudo auditar el archivo: formato no reconocido o lectura incompleta.",
              file=sys.stderr)
        return 2
    print(json.dumps(resultado, ensure_ascii=False, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
