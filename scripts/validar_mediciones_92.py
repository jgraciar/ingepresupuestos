#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Persistencia y edición de mediciones presupuestarias de dos muestras reales."""
from pathlib import Path
from tempfile import TemporaryDirectory
from contextlib import closing
from decimal import Decimal as D
from math import prod
import json
import os
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))


def validar(datos,raiz,bc3):
    from core import database as db
    from core.proyecto_moderno_9_2 import preparar_proyecto_92,importar_proyecto_92
    from core.proyecto_moderno_simple import recuperar_fuente_moderno
    from core.pie_nativo_moderno import calcular_pie_nativo,comprobar_pie_nativo
    from core.proyeccion_revision_9_2 import proyectar_revision_9_2
    from core.mediciones_revision_9_2 import leer_mediciones_92
    from unittest.mock import patch
    v=preparar_proyecto_92(datos,raiz=raiz,bc3_contraste=bc3,incluir_mediciones=True)
    j=proyectar_revision_9_2(datos,raiz=raiz);ms=leer_mediciones_92(datos,j)
    esperado=(235,1201,1,126) if v.familia==12 else (310,540,4,0)
    assert (len(ms.grupos),v.mediciones_editables,v.mediciones_archivadas,sum(l.factor is not None for _,ls in ms.grupos for l in ls))==esperado
    with TemporaryDirectory() as tmp:
        db.DB_PATH=Path(tmp)/'mediciones.sqlite';db.al_guardar=None;db.init_db()
        db.set_decimales_ppto(2);db.set_decimales_metrado(2);db.set_decimales_cant_acu(3)
        kw=dict(moneda='Euros',confirmar=True,aceptar_acu_parciales=True,aceptar_ausencias_proyectadas=True)
        with closing(db.get_db()) as c,c:
            n=c.execute('SELECT count(*) FROM metrados_detalle').fetchone()[0]
            db.set_decimales_metrado(3)
            try:importar_proyecto_92(c,v,**kw)
            except ValueError as e:assert 'Precisión' in str(e)
            else:raise AssertionError('Precisión incompatible admitida.')
            db.set_decimales_metrado(2)
            with patch('core.proyecto_moderno_9_2.configurar_pie_nativo',side_effect=ValueError('fallo de ensayo')):
                try:importar_proyecto_92(c,v,**kw)
                except ValueError as e:assert str(e)=='fallo de ensayo',str(e)
                else:raise AssertionError('Falta rollback.')
            assert c.execute('SELECT count(*) FROM metrados_detalle').fetchone()[0]==n
            r=importar_proyecto_92(c,v,**kw);pid=r['proyecto_id']
        def r2(x):return D(str(db._rn(x,2)))
        with closing(db.get_db()) as c:
            b,m=recuperar_fuente_moderno(c,pid)
            assert b==datos and not m['certificaciones_activas_importadas']
            from core.textos_revision_9_2 import leer_textos_92
            tx=leer_textos_92(datos,bc3);por_codigo={t.codigo.hex():t for t in tx}
            assert (len(tx),v.textos_presupuesto,v.textos_exportados_diferentes,v.textos_no_exportados)==(
                (1467,620,12,2) if v.familia==12 else (863,317,0,0))
            assert len(m['textos_fuente'])==len(tx)
            for t in m['textos_fuente']:
                orig=por_codigo[t['codigo']]
                assert (t['texto'],t['sha256_rtf'],t['contraste'])==(orig.texto,orig.sha256_rtf,orig.contraste)
            assert sum(str(t['id']) in m['textos_editables'] for t in m['partidas'])==v.textos_presupuesto
            for i,k in m['textos_editables'].items():
                assert c.execute('SELECT especificaciones FROM partidas WHERE id=?',(int(i),)).fetchone()[0]==por_codigo[k].texto
            for i,t in m['clasificacion_recursos'].items():
                assert c.execute('SELECT tipo FROM recursos WHERE id=?',(int(i),)).fetchone()[0]==t['tipo_destino']
                assert t['provisional']==(t['naturaleza']=='sin_naturaleza_asignada')
            assert r['recursos_sin_naturaleza']==(74 if v.familia==12 else 38)
            if v.familia==10:
                from core.archivo_certificacion_f10 import recuperar_certificacion_f10, leer_archivo_f10
                fa=recuperar_certificacion_f10(c,m['fases_archivadas']['archivo_f10_id'])
                fm=leer_archivo_f10(fa)
                assert fa.original==datos and fa.modelo_sha256==m['fases_archivadas']['modelo_sha256']
                assert fm['auditoria']['total_raiz']=={'decimal':'4806.97'}
                assert fm['auditoria']['acumulado_concepto_raiz']=={'decimal':'4806.97'}
                assert [x['importe_raiz']['decimal'] for x in fm['auditoria']['fases'] if x['importe_raiz'] is not None]==['4683.65','123.32']
                assert len(fm['fechas'])==55 and len(fm['relaciones_fase'])==351
            else:
                fa=m['fases_archivadas']
                assert len(fa['fechas'])==1892 and len(fa['relaciones'])==268
                assert not any(x['clase']==2 for x in fa['relaciones'])
                assert fa['importacion_autorizada'] is False
            # Los textos son editables, pero el original queda inmutable.
            ti=next(iter(m['textos_editables']));tk=m['textos_editables'][ti]
            c.execute('SAVEPOINT editar_texto')
            c.execute('UPDATE partidas SET especificaciones=? WHERE id=?',('Texto de prueba',int(ti)))
            assert c.execute('SELECT especificaciones FROM partidas WHERE id=?',(int(ti),)).fetchone()[0]=='Texto de prueba'
            assert recuperar_fuente_moderno(c,pid)[0]==datos
            c.execute('ROLLBACK TO editar_texto');c.execute('RELEASE editar_texto')
            assert c.execute('SELECT especificaciones FROM partidas WHERE id=?',(int(ti),)).fetchone()[0]==por_codigo[tk].texto

            assert m['mediciones_archivadas']==[list(x) for x in ms.archivados]
            por_partida={(bytes.fromhex(t['padre']),bytes.fromhex(t['codigo'])):t['id'] for t in m['partidas']}
            assert len(m['mediciones_editables'])==len(ms.grupos)
            assert sum(map(len,m['mediciones_editables'].values()))==v.mediciones_editables
            for k,ls in ms.grupos:
                i=por_partida[k];mapa=m['mediciones_editables'][str(i)]
                filas=c.execute('SELECT * FROM metrados_detalle WHERE partida_id=? ORDER BY orden',(i,)).fetchall()
                assert len(filas)==len(ls)==len(mapa)
                for f,l,t in zip(filas,ls,mapa):
                    assert (f['id'],t['identificador'])==(t['id'],l.identificador)
                    assert f['descripcion']==(l.comentario or '')
                    assert tuple(f[x] for x in ('n_estructuras','n_elementos','area','largo','ancho','alto'))==tuple(None if x is None else float(x) for x in (l.factor,l.dimensiones[0],None,*l.dimensiones[1:]))
                    dims=[f[x] for x in ('n_estructuras','n_elementos','area','largo','ancho','alto') if f[x] is not None]
                    assert r2(prod(dims) if dims else 0)==r2(f['parcial'])==l.parcial
                assert sum((r2(f['parcial']) for f in filas),D(0))==r2(c.execute('SELECT metrado FROM partidas WHERE id=?',(i,)).fetchone()[0])
            _,tot=db.calcular_totales(pid,conn=c);comprobar_pie_nativo(tot,calcular_pie_nativo(v.pem,v.pie))
            # Editar una línea con factor si existe, usando la regla de la hoja de mediciones.
            f=c.execute('''SELECT d.*,p.metrado,p.precio_unitario FROM metrados_detalle d JOIN partidas p ON p.id=d.partida_id
                WHERE p.proyecto_id=? AND p.precio_unitario>0 AND d.n_elementos>0 AND d.parcial>0
                ORDER BY d.n_estructuras IS NULL,d.id LIMIT 1''',(pid,)).fetchone()
            assert f is not None
            c.execute('SAVEPOINT editar_medicion')
            dims=[f[x] for x in ('n_estructuras','n_elementos','area','largo','ancho','alto')]
            dims[1]+=1
            parcial=r2(prod(x for x in dims if x is not None));assert parcial!=r2(f['parcial'])
            nuevo_metrado=r2(f['metrado'])-r2(f['parcial'])+parcial
            c.execute('UPDATE metrados_detalle SET n_elementos=?,parcial=? WHERE id=?',(dims[1],float(parcial),f['id']))
            c.execute('UPDATE partidas SET metrado=? WHERE id=?',(float(nuevo_metrado),f['partida_id']))
            nuevo_pem=v.pem-r2(f['metrado']*f['precio_unitario'])+r2(float(nuevo_metrado)*f['precio_unitario'])
            comprobar_pie_nativo(db.calcular_totales(pid,conn=c)[1],calcular_pie_nativo(nuevo_pem,v.pie))
            c.execute('ROLLBACK TO editar_medicion');c.execute('RELEASE editar_medicion')
            comprobar_pie_nativo(db.calcular_totales(pid,conn=c)[1],calcular_pie_nativo(v.pem,v.pie))
            assert c.execute('SELECT count(*) FROM valorizaciones WHERE proyecto_id=?',(pid,)).fetchone()[0]==0
        return {**r,'grupos_medicion':esperado[0],'factores':esperado[3],'pem_editado_medicion':str(nuevo_pem),'estado':'superado'}

if __name__=='__main__':
    with TemporaryDirectory() as tmp:
        os.environ['XDG_DATA_HOME']=tmp;os.environ['APPDATA']=tmp;os.environ['QT_QPA_PLATFORM']='offscreen'
        print(json.dumps(validar(Path(sys.argv[1]).read_bytes(),sys.argv[2].encode('ascii'),Path(sys.argv[3]).read_bytes())))
