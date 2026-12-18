#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Auditoría local reproducible de fuentes históricas, sin importación activa.

Ejemplos: modern obra --raiz R --pem 123.45; pzh obra --bc3 referencia.bc3.
No modifica los originales, no utiliza una base de trabajo ni transmite datos.
"""
import argparse
from collections import Counter, defaultdict
from dataclasses import asdict
from decimal import Decimal as D
from pathlib import Path
from tempfile import TemporaryDirectory
import hashlib
import json
import sqlite3
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))


def moderna(datos,raiz,esperado=None):
    from core.campos_conceptos_modernos import leer_campos_conceptos
    from core.relaciones_modernas import leer_relaciones_modernas
    from core.proyeccion_revision_9_2 import proyectar_lectura_f10
    from core.mediciones_revision_9_2 import leer_mediciones_f10_ampliado
    from core.descompuestos_revision_9_2 import leer_acus_f10_ampliado
    from core.pie_nativo_moderno import leer_pie_nativo
    from core.textos_modernos import leer_textos_modernos
    from core.rtf_texto_moderno import extraer_texto_rtf
    from core.archivo_certificacion_f10 import (preparar_archivo_f10_ampliado,
        archivar_certificacion_f10,recuperar_certificacion_f10,leer_archivo_f10)
    cs=leer_campos_conceptos(datos);rs=leer_relaciones_modernas(datos,revision=True)
    j=proyectar_lectura_f10(datos,raiz=raiz);p=j.presupuesto
    if esperado is not None and esperado!=p.calculado:raise ValueError('PEM documental no conciliado.')
    m=leer_mediciones_f10_ampliado(datos,j);a=leer_acus_f10_ampliado(datos,raiz=raiz)
    t=leer_textos_modernos(datos);textos=[extraer_texto_rtf(v) for v in t.values()]
    archivo=preparar_archivo_f10_ampliado(datos,raiz=raiz)
    with TemporaryDirectory() as tmp:
        db=Path(tmp)/'revision.sqlite'
        c=sqlite3.connect(db)
        try:
            i=archivar_certificacion_f10(c,archivo,confirmar=True)
            if archivar_certificacion_f10(c,archivo,confirmar=True)!=i:raise ValueError('Duplicación de archivo.')
            c.commit()
        finally:c.close()
        c=sqlite3.connect(db)
        try:
            recuperado=recuperar_certificacion_f10(c,i)
            if recuperado!=archivo:raise ValueError('Persistencia del archivo incoherente.')
            f=leer_archivo_f10(recuperado)
        finally:c.close()
    return {'formato':f['formato'],'sha256':archivo.sha256,'conceptos':len(cs),'relaciones':len(rs),
        'precios_adicionales':sum(len(c.precios_adicionales) for c in cs),
        'capitulos':sum(x.titulo for x in p.filas),'partidas':sum(not x.titulo for x in p.filas),
        'pem':str(p.calculado),'pem_documental_comprobado':esperado is not None,
        'mediciones_conciliadas':sum(len(ls) for k,ls in m.grupos),'mediciones_no_conciliadas':len(m.archivados),
        'descompuestos':dict(Counter(g.estado for g in a)),'textos':len(textos),
        'variables_pie_no_aplicadas':{k:None if v is None else str(v) for k,v in asdict(leer_pie_nativo(datos,ampliar_f10=True)).items()},
        'fechas':len(f['fechas']),'relaciones_fase':len(f['relaciones_fase']),
        'fases_con_importe_raiz':sum(x['importe_raiz'] is not None for x in f['auditoria']['fases']),
        'suma_fases_raiz':f['auditoria']['total_raiz'],'acumulado_concepto_raiz':f['auditoria']['acumulado_concepto_raiz'],
        'incidencias_fases':f['incidencias_globales'],'archivo_fases_reabierto':True,'importacion_autorizada':False}


def pzh(datos,bc3):
    from core.contraste_precios_pzh import contrastar_precios_pzh,auditar_relaciones_economicas_pzh
    from core.contraste_relaciones_pzh import contrastar_relaciones_pzh
    from core.mediciones_pzh import leer_mediciones_pzh,leer_certificaciones_pzh
    from core.bc3_importer import leer_bc3,filas_medicion
    origen=bc3.read_bytes();p=contrastar_precios_pzh(datos,origen)
    r=auditar_relaciones_economicas_pzh(datos,origen);c=contrastar_relaciones_pzh(datos,origen)
    ms=leer_mediciones_pzh(datos);cert=leer_certificaciones_pzh(datos)
    # Contrastar detalles por pareja y secuencia, conservando dimensiones ausentes.
    a=defaultdict(list);b=defaultdict(list)
    for m in ms:a[m.padre.decode('cp1252'),m.hijo.decode('cp1252')].append((m.comentario.decode('cp1252'),m.unidades,m.longitud,m.anchura,m.altura))
    for m in leer_bc3(str(bc3))['mediciones']:
        if m['lineas']:
            for f in filas_medicion(m['lineas']):b[m['padre'],m['hijo']].append((f['descripcion'],*(None if f[k] is None else D(str(f[k])) for k in ('n_elementos','largo','ancho','alto'))))
    return {'formato':'PZH','sha256':hashlib.sha256(datos).hexdigest(),'conceptos':len(p.conceptos),
        'precios':dict(Counter(x.estado for x in p.conceptos)),'relaciones':r['relaciones'],'cantidades':r['estados'],
        'grupos_orden_distinto':len(r['grupos_orden_distinto']),'relaciones_colisionadas_contrastadas':len(c.relaciones),
        'relaciones_colisionadas_pendientes':len(c.pendientes),'mediciones':len(ms),'detalle_mediciones_coincide_bc3':dict(a)==dict(b),
        'lineas_certificacion':len(cert),'importacion_autorizada':False}


def main():
    ap=argparse.ArgumentParser(description=__doc__);sub=ap.add_subparsers(dest='tipo',required=True)
    a=sub.add_parser('modern');a.add_argument('archivo',type=Path);a.add_argument('--raiz',required=True);a.add_argument('--pem',type=D)
    a=sub.add_parser('pzh');a.add_argument('archivo',type=Path);a.add_argument('--bc3',required=True,type=Path)
    a=ap.parse_args();d=a.archivo.read_bytes()
    print(json.dumps(moderna(d,a.raiz.encode('cp1252'),a.pem) if a.tipo=='modern' else pzh(d,a.bc3),ensure_ascii=False))

if __name__=='__main__':main()
