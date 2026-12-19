# SPDX-License-Identifier: GPL-3.0-or-later
"""Contraste dirigido de persistencia con artefactos nativos originales.

El índice JSON externo enumera source y regs, estos últimos como
clave hexadecimal -> [archivo de bytes primarios, archivo secundario
o cadena vacía]. No se incluyen las muestras en el repositorio.
La base SQLite de prueba se borra al terminar.
"""
import argparse
import collections
import io
import json
import sqlite3
import tempfile
import zipfile
from pathlib import Path

from core.bc3_importer import leer_bc3
from core.lectura_dbz import leer_dbz, _registros
from core.persistencia_nativa_ic import (
    archivar_componentes_nativos, archivar_revisiones_nativas, releer_estado_nativo,
)

_MAX=256*1024*1024


def verificar(condicion,mensaje):
    if not condicion:raise AssertionError(mensaje)


def leer_zip(z,n):
    verificar(z.getinfo(n).file_size<=_MAX,('componente demasiado grande',n))
    return z.read(n)


def comprobar(indice,artefactos,bc3_artefactos):
    p=indice.parent
    arr=json.loads(indice.read_text(encoding='utf-8'))
    grupos=collections.defaultdict(list)
    for s in arr:grupos[s['source'].split('#')[0]].append(s)
    counts=collections.Counter();esperados={}
    with tempfile.TemporaryDirectory() as td:
        dest=Path(td)/'persistencia.sqlite'
        c=sqlite3.connect(dest);c.execute('PRAGMA foreign_keys=ON')
        outer=inner=None;prev_base=prev_arc=None
        try:
            for fuente,ss in grupos.items():
                base,rest=fuente.split('/',1)
                verificar(Path(base).name==base and base not in ('.','..'),'Nombre de artefacto inválido')
                if base!=prev_base:
                    if inner is not None and inner is not outer:inner.close()
                    if outer is not None:outer.close()
                    outer=zipfile.ZipFile(artefactos/base);prev_base=base;prev_arc=None;inner=outer
                if '.zip/' in rest:
                    arc,nombre=rest.split('.zip/',1);arc+='.zip'
                    if arc!=prev_arc:
                        if inner is not outer:inner.close()
                        inner=zipfile.ZipFile(io.BytesIO(leer_zip(outer,arc)));prev_arc=arc
                else:
                    if inner is not outer:inner.close()
                    nombre=rest;inner=outer;prev_arc=None
                raw=leer_zip(inner,nombre)
                orig={'dbz':raw} if nombre.lower().endswith('.dbz') else {'dbd':raw}
                if 'dbz' in orig:
                    ids=archivar_revisiones_nativas(c,raw,origen=fuente,decimales=3)
                    verificar(len(ids)==len(ss),(fuente,'numero de revisiones'))
                    por_revision={int(s['source'].rsplit('#',1)[1]):s for s in ss}
                    ss=[por_revision[i] for i in range(len(ids))]
                    counts['contenedores_dbz']+=1
                else:
                    names={n.casefold():n for n in inner.namelist()}
                    for ext in ('idx','dat'):orig[ext]=leer_zip(inner,names[(nombre[:-3]+ext).casefold()])
                    bc3=None;bn=names.get((nombre[:-3]+'bc3').casefold())
                    if bn and base in bc3_artefactos:
                        f=Path(td)/'contraste.bc3';f.write_bytes(leer_zip(inner,bn));bc3=leer_bc3(str(f))
                        counts['bc3']+=1
                    ids=(archivar_componentes_nativos(c,orig['idx'],orig['dat'],dbd=raw,
                                                     origen=fuente,decimales=3,bc3=bc3),)
                    verificar(len(ss)==1,(fuente,'numero de presupuestos'))
                    counts['tripletes']+=1
                for iid,s in zip(ids,ss):
                    verificar(iid not in esperados,('instantanea repetida',fuente))
                    esperados[iid]=(s,orig)
                counts['archivos_origen']+=len(orig)
        finally:
            if inner is not None and inner is not outer:inner.close()
            if outer is not None:outer.close()
            c.close()
        # Reapertura independiente de la conexión que realizó las escrituras.
        c=sqlite3.connect(dest);c.row_factory=sqlite3.Row
        try:
            prev_fuente=None;lectura=None
            for iid,(s,orig) in esperados.items():
                r={}
                for k,v in s['regs'].items():
                    verificar(all(Path(n).name==n and n not in ('.','..') for n in v if n),
                              'Ruta de registro de contraste inválida')
                    r[bytes.fromhex(k)]=((p/v[0]).read_bytes(),(p/v[1]).read_bytes() if v[1] else b'')
                x=releer_estado_nativo(c,iid)
                if 'dbz' in orig:
                    if x['origen']!=prev_fuente:
                        lectura=leer_dbz(orig['dbz']);prev_fuente=x['origen']
                    registros_archivo=lectura.revisiones[x['revision']].registros
                else:
                    registros_archivo,_=_registros(orig['idx'],orig['dat'])
                completo={k:(bytes(v[0]),bytes(v[1])) for k,v in registros_archivo.items()}
                verificar(x['registros']==completo,(s['source'],'registros completos'))
                verificar(all(completo.get(k)==v for k,v in r.items()),(s['source'],'corpus previo'))
                verificar(x['fuentes']==orig,(s['source'],'fuentes originales'))
                verificar(x['coincide_auditoria_archivada'],(s['source'],'auditoria'))
                verificar(not x['importacion_autorizada'],(s['source'],'autorizacion'))
                counts['registros_previamente_leidos']+=len(r)
                counts['registros_adicionales']+=len(completo)-len(r)
                counts['instantaneas']+=1;counts['registros']+=len(completo)
                counts['bytes_registros']+=sum(len(a)+len(b) for a,b in completo.values())
                counts['auditorias_iguales']+=1
                counts['estado_presupuesto_'+x['auditoria']['presupuesto']['estado']]+=1
                counts['estado_catalogo_'+x['auditoria']['catalogo']['estado']]+=1
            counts['blobs_unicos']=c.execute('SELECT COUNT(*) FROM nativa_ic_blobs').fetchone()[0]
            counts['bytes_blobs_unicos']=c.execute('SELECT SUM(length(contenido)) FROM nativa_ic_blobs').fetchone()[0]
            counts['auditorias_comprimidas_bytes']=c.execute('SELECT SUM(length(auditoria)) FROM nativa_ic_instantaneas').fetchone()[0]
            verificar(c.execute('PRAGMA integrity_check').fetchone()[0]=='ok','Integridad SQLite')
            verificar(not c.execute('PRAGMA foreign_key_check').fetchall(),'Claves foráneas')
            counts['bytes_sqlite']=dest.stat().st_size
            return dict(counts)
        finally:c.close()


if __name__=='__main__':
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--indice',type=Path,required=True)
    ap.add_argument('--artefactos',type=Path,required=True)
    ap.add_argument('--bc3-artefacto',action='append',default=[],
                    help='Nombre de artefacto cuyos BC3 homónimos están previamente contrastados')
    a=ap.parse_args()
    print(json.dumps(comprobar(a.indice,a.artefactos,set(a.bc3_artefacto)),indent=2,ensure_ascii=False))
