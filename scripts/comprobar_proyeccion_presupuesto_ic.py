# SPDX-License-Identifier: GPL-3.0-or-later
"""Reproduce la proyección y compara precisiones con las fuentes completas.

No instala ni ejecuta la interfaz, no escribe proyectos operativos.
"""
import argparse
from collections import Counter
from decimal import Decimal as D
import io
import json
import tempfile
from pathlib import Path
from zipfile import ZipFile
from core.lectura_dbz import leer_dbz, _registros
from core.auditoria_obra_nativa import auditar_estado_nativo
from core.proyeccion_presupuesto_nativo_ic import (proyectar_presupuesto_nativo, contrastar_motor_edicion)


def comprobar(indice,artefactos,motor=None,*,decisiones=False):
    arr=json.loads(indice.read_text(encoding='utf-8'))
    c=Counter();estados=Counter();problemas=Counter();por_precision=Counter();elecciones=Counter()
    outer=inner=None;prev_base=prev_arc=prev_src=None
    inicial=None if motor is None else (motor.get_decimales_metrado(),motor.get_decimales_ppto(),
                {t:motor.get_decimales_cant_acu(t) for t in ('MO','MAT','EQ','SC','OTRO')})
    try:
        for s in arr:
            fuente=s['source'].split('#')[0];base,rest=fuente.split('/',1)
            if Path(base).name!=base or base in ('.','..'):raise ValueError('Ruta de artefacto inválida.')
            if base!=prev_base:
                if inner is not None and inner is not outer:inner.close()
                if outer is not None:outer.close()
                outer=ZipFile(artefactos/base);prev_base=base;prev_arc=None;inner=outer
            if '.zip/' in rest:
                arc,n=rest.split('.zip/',1);arc+='.zip'
                if arc!=prev_arc:
                    if inner is not outer:inner.close()
                    inner=ZipFile(io.BytesIO(outer.read(arc)));prev_arc=arc
            else:
                if inner is not outer:inner.close()
                n=rest;inner=outer;prev_arc=None
            if n.lower().endswith('.dbz'):
                if fuente!=prev_src:rev=leer_dbz(inner.read(n)).revisiones
                r=rev[int(s['source'].rsplit('#',1)[1])].registros
            else:
                names={x.casefold():x for x in inner.namelist()}
                r,_=_registros(inner.read(names[(n[:-3]+'idx').casefold()]),
                               inner.read(names[(n[:-3]+'dat').casefold()]))
            prev_src=fuente
            bc3=None
            if decisiones and base=='17241122454.zip' and n.lower().endswith('.dbd'):
                # Solo los pares homónimos de este artefacto ya contrastados.
                # No reutilizar la exportación de un DBD para un DBZ.
                bn=names.get((n[:-3]+'bc3').casefold())
                if bn:
                    from core.bc3_importer import leer_bc3
                    with tempfile.TemporaryDirectory() as td:
                        f=Path(td)/'contraste.bc3';f.write_bytes(inner.read(bn));bc3=leer_bc3(str(f))
                    elecciones['pares_bc3']+=1
            a=auditar_estado_nativo(r,decimales=3,bc3=bc3)
            x=proyectar_presupuesto_nativo(r,a)
            estados[x['estado']]+=1;c['instantaneas']+=1
            if x['moneda']['iso']=='EUR':c['moneda_eur']+=1
            if 'partidas' not in x:continue
            pr=x['partidas'];c['capitulos']+=sum(f['es_titulo'] for f in pr)
            c['ocurrencias_partidas']+=sum(not f['es_titulo'] for f in pr)
            c['acus']+=len(x['acus']);c['recursos']+=len(x['recursos'])
            c['lineas_acu']+=sum(len(v['items']) for v in x['acus'].values())
            c['complementos']+=sum(len(v['complementos']) for v in x['acus'].values())
            problemas.update(z['clase'] for z in x['problemas'])
            if x['total_edicion']==x['total_declarado']:c['totales_edicion_exactos_defecto']+=1
            if x['total_recalculado']==x['total_declarado']:c['totales_recalculados_exactos_defecto']+=1
            if decisiones:
                opciones={'decimales_metrado':3,'decimales_pu':3}
                y=proyectar_presupuesto_nativo(r,a,**opciones)
                ambiguos=[z for z in y['problemas'] if z['clase']=='escenario_pu_ambiguo']
                elecciones['pu_ambiguos_cuantificados']+=len(ambiguos)
                elecciones['pu_ambiguos_sin_efecto']+=sum(z['efecto_en_importe']==0 for z in ambiguos)
                elecciones['pu_candidato_no_determinado']+=sum(z['clase']=='precio_candidato_no_determinado' for z in y['problemas'])
                elecciones['sin_elegir_'+y['estado']]+=1
                if y['evidencia_bc3']['estado']=='directo_exportado' and y['estado_origen']=='indeterminado_ambos':
                    z=proyectar_presupuesto_nativo(r,a,**opciones,escenario_economico='directo_exportado_bc3')
                    elecciones['ambiguos_con_exportacion_directa']+=len(ambiguos)
                    elecciones['eleccion_bc3_'+z['estado']]+=1
                modo='directo' if y['estado_origen']=='indeterminado_ambos' else None
                z=proyectar_presupuesto_nativo(r,a,**opciones,escenario_economico=modo)
                elecciones['directo_si_indeterminado_'+z['estado']]+=1
                elecciones['pu_tres_decimales_conservados']+=sum(
                    f['precio_unitario']!=f['precio_unitario'].quantize(D('.01'))
                    and not f['es_titulo'] for f in z['partidas'])
                elecciones['total_editado_igual']+=z['total_recalculado']==z['total_declarado']
                if motor is not None:
                    motor.set_decimales_metrado(3);motor.set_decimales_ppto(2);motor.set_decimales_cant_acu(4)
                    m=contrastar_motor_edicion(z,motor)
                    elecciones['motor_'+m['estado']]+=1
                    elecciones['otros_no_persistibles']+=len(m['otros_no_persistibles'])
                if z['importacion_autorizada']:raise AssertionError('Autorización inesperada.')
            for dm,da in ((2,4),(3,4),(3,6),(6,6)):
                y=proyectar_presupuesto_nativo(r,a,decimales_metrado=dm,
                              decimales_acu=dict.fromkeys(('MO','MAT','EQ','SC','OTRO'),da))
                if y['total_declarado']!=x['total_declarado'] or not y['partidas'] or y['importacion_autorizada']:
                    raise AssertionError((s['source'],dm,da,'Proyección incoherente.'))
                k=f'metrado_{dm}_acu_{da}'
                por_precision[k+'_'+y['estado']]+=1
                por_precision[k+'_total_igual']+=(y['total_edicion']==y['total_declarado'])
                por_precision[k+'_total_recalculado_igual']+=(y['total_recalculado']==y['total_declarado'])
                for z in y['problemas']:por_precision[k+'_'+z['clase']]+=1
                if motor is not None:
                    # Solo este proceso de contraste, jamás el perfil de usuario.
                    motor.set_decimales_metrado(dm);motor.set_decimales_ppto(2)
                    motor.set_decimales_cant_acu(da)
                    z=contrastar_motor_edicion(y,motor)
                    por_precision[k+'_motor_'+z['estado']]+=1
                    for prb in z['problemas']:por_precision[k+'_'+prb['clase']]+=1
    finally:
        if inner is not None and inner is not outer:inner.close()
        if outer is not None:outer.close()
        if inicial is not None:
            dm,dp,ac=inicial
            motor.set_decimales_metrado(dm);motor.set_decimales_ppto(dp)
            for t,n in ac.items():motor.set_decimales_cant_acu(n,t)
    return {'conteos':dict(c),'estados':dict(estados),'problemas_defecto':dict(problemas),
            'por_precision':dict(por_precision),'decisiones':dict(elecciones)}


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--indice',type=Path,required=True)
    p.add_argument('--artefactos',type=Path,required=True)
    p.add_argument('--motor',action='store_true',help='contrasta además el motor real del programa (proceso aislado)')
    p.add_argument('--decisiones',action='store_true',help='contrasta pares BC3 ya identificados y escenarios explícitos')
    a=p.parse_args()
    motor=None
    if a.motor:from core import database as motor
    print(json.dumps(comprobar(a.indice,a.artefactos,motor,decisiones=a.decisiones),indent=2,ensure_ascii=False,sort_keys=True))
