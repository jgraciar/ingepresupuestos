#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Ensayo aislado de persistencia y edición económica; no importador público.

No crea ACU, periodos ni un pie económico de origen. El cero
del pie es una configuración explícita del ensayo de PEM exclusivamente.
No escribe en la base de trabajo del usuario.
"""
import argparse
from contextlib import closing
from decimal import Decimal as D, ROUND_HALF_UP
import hashlib
import json
import os
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))


def validar(ruta, raiz, evidencia_pie=None, *, revision10=False):
    from core import database as db
    from core.proyeccion_presupuesto_simple_moderno import proyectar_presupuesto_simple
    from core.campos_conceptos_modernos import leer_campos_conceptos
    from core.detalle_presupuesto_simple_moderno import leer_detalle_simple
    datos=ruta.read_bytes()
    if revision10:
        from core.proyeccion_revision_10 import proyectar_arlegui
        from core.textos_modernos import leer_textos_modernos
        from core.rtf_texto_moderno import extraer_texto_rtf
        m,mediciones=proyectar_arlegui(datos,raiz=raiz)
        textos={k:extraer_texto_rtf(v) for k,v in leer_textos_modernos(datos).items()}
    else:
        m=proyectar_presupuesto_simple(datos,raiz=raiz)
        mediciones,textos=leer_detalle_simple(datos,m)
    cs={c.codigo:c for c in leer_campos_conceptos(datos)}
    detalles={}; especificaciones={}
    pie_resultado=None
    def txt(v):
        return v.decode('cp1252') if isinstance(v,bytes) else v or ''
    def r2(v):
        return D(str(v)).quantize(D('.01'),rounding=ROUND_HALF_UP)
    with TemporaryDirectory(prefix='ensayo-presupuesto-') as tmp:
        db.DB_PATH=Path(tmp)/'ensayo.sqlite'
        db.al_guardar=None
        db.init_db()
        db.set_decimales_ppto(2);db.set_decimales_metrado(2)
        db.set_config('decimales_ppto','2');db.set_config('decimales_metrado','2')
        esperados={}; ocurrencias={}
        with closing(db.get_db()) as c,c:
            pid=c.execute("""INSERT INTO proyectos(nombre,moneda,gf_pct,utilidad_pct,igv_pct)
                VALUES (?,'Euros',0,0,0)""",(txt(cs[raiz].resumen),)).lastrowid
            c.execute("""CREATE TABLE ensayo_fuente_moderno (proyecto_id INTEGER PRIMARY KEY,
                original BLOB NOT NULL, sha256 TEXT NOT NULL, mapa_json TEXT NOT NULL)""")
            mapa=[]
            for f in m.filas:
                item='.'.join(str(i).zfill(3) for i in f.ruta)
                cc=cs[f.codigo]
                i=c.execute("""INSERT INTO partidas
                    (proyecto_id,item,descripcion,unidad,metrado,precio_unitario,nivel,es_titulo,especificaciones)
                    VALUES (?,?,?,?,?,?,?,?,?)""",
                    (pid,item,txt(cc.resumen),'' if f.titulo else txt(cc.unidad),
                     0 if f.titulo else float(f.cantidad_proyectada),
                     0 if f.titulo else float(f.precio_proyectado),len(f.ruta),int(f.titulo),textos.get(f.codigo,''))).lastrowid
                especificaciones[i]=textos.get(f.codigo,'')
                if not f.titulo: ocurrencias.setdefault(f.codigo,[]).append(i)
                ls=mediciones.get((f.padre,f.codigo),()) if not f.titulo else ()
                if ls:
                    vals=[(None,j,l.comentario or '',None,
                          None if l.dimensiones[0] is None else float(l.dimensiones[0]),None,
                          *[None if v is None else float(v) for v in l.dimensiones[1:]],float(l.parcial))
                          for j,l in enumerate(ls)]
                    ids=db.guardar_filas_metrado(c,i,vals)
                    detalles[i]=tuple((fid,*v[1:]) for fid,v in zip(ids,vals))
                    mapa.append({'partida':i,'mediciones':[(fid,l.identificador) for fid,l in zip(ids,ls)]})
                esperados[i]=f.importe
                mapa.append({'partida':i,'codigo':f.codigo.hex(),'padre':f.padre.hex(),'ruta':f.ruta,'cantidad_ausente':f.cantidad_nativa is None,'precio_ausente':f.precio_nativo is None})
            h=hashlib.sha256(datos).hexdigest()
            c.execute("INSERT INTO ensayo_fuente_moderno VALUES (?,?,?,?)",(pid,datos,h,json.dumps(mapa)))
        with closing(db.get_db()) as c:
            filas,tot=db.calcular_totales(pid,conn=c)
            if {r['partida']['id']:r2(r['total']) for r in filas}!=esperados or r2(tot['cd'])!=m.declarado:
                raise ValueError('El motor de destino no conserva todos los importes.')
            original,huella=c.execute("SELECT original,sha256 FROM ensayo_fuente_moderno WHERE proyecto_id=?",(pid,)).fetchone()
            if original!=datos or huella!=h:raise ValueError('Fuente archivada incoherente.')
            for i,ls in detalles.items():
                recuperados=tuple(tuple(r) for r in c.execute("""SELECT id,orden,descripcion,n_estructuras,n_elementos,area,largo,ancho,alto,parcial FROM metrados_detalle WHERE partida_id=? ORDER BY orden""",(i,)))
                if recuperados!=ls:raise ValueError('Detalle de medición persistido diferente.')
            if c.execute("SELECT count(*) FROM metrados_detalle WHERE partida_id IN (SELECT id FROM partidas WHERE proyecto_id=?)",(pid,)).fetchone()[0]!=sum(map(len,detalles.values())):
                raise ValueError('Número de mediciones persistidas incoherente.')
            if dict(c.execute("SELECT id,especificaciones FROM partidas WHERE proyecto_id=?",(pid,)).fetchall())!=especificaciones:
                raise ValueError('Descripción extensa persistida diferente.')
            if revision10:
                assert len(m.filas)==236 and sum(map(len,detalles.values()))==283
                assert len(ocurrencias)==45 and len(detalles)==120
                assert sum(f.cantidad_nativa is None for f in m.filas if not f.titulo)==96
                # Seleccionar una ocurrencia con una medición positiva y una hermana.
                grupo=next(ids for ids in ocurrencias.values() if len(ids)>1 and any(i in detalles and any(v[4] is not None and v[-1]>0 for v in detalles[i]) for i in ids))
                i=next(i for i in grupo if i in detalles and any(v[4] is not None and v[-1]>0 for v in detalles[i]))
                hermano=next(j for j in grupo if j!=i)
                antes=tuple(c.execute("SELECT metrado,precio_unitario FROM partidas WHERE id=?",(hermano,)).fetchone())
                medicion_hermana=tuple(tuple(r) for r in c.execute("SELECT * FROM metrados_detalle WHERE partida_id=? ORDER BY orden",(hermano,)))
                c.execute("SAVEPOINT independiente")
                c.execute("UPDATE partidas SET metrado=metrado+1 WHERE id=?",(i,))
                filas_ed,_=db.calcular_totales(pid,conn=c)
                assert next(r2(r['total']) for r in filas_ed if r['partida']['id']==hermano)==esperados[hermano]
                assert tuple(c.execute("SELECT metrado,precio_unitario FROM partidas WHERE id=?",(hermano,)).fetchone())==antes
                assert tuple(tuple(r) for r in c.execute("SELECT * FROM metrados_detalle WHERE partida_id=? ORDER BY orden",(hermano,)))==medicion_hermana
                c.execute("ROLLBACK TO independiente");c.execute("RELEASE independiente")
            # Edición real de una cantidad positiva, seguida de rollback.
            f=next(r['partida'] for r in filas if not r['partida']['es_titulo'] and r['partida']['precio_unitario']>0 and r['partida']['metrado']>0)
            c.execute("SAVEPOINT editar")
            c.execute("UPDATE partidas SET metrado=metrado+1 WHERE id=?",(f['id'],))
            _,nuevo=db.calcular_totales(pid,conn=c)
            if r2(nuevo['cd'])!=m.declarado+r2(f['precio_unitario']):
                raise ValueError('El recálculo de la edición no coincide.')
            c.execute("ROLLBACK TO editar");c.execute("RELEASE editar")
            _,rest=db.calcular_totales(pid,conn=c)
            if r2(rest['cd'])!=m.declarado:raise ValueError('Rollback económico incoherente.')
            # Modificar una línea real de medición y actualizar el metrado como la planilla.
            from math import prod
            i,ls=next((i,ls) for i,ls in detalles.items() if any(v[4] is not None and v[-1]>0 for v in ls))
            anterior=next(v for v in ls if v[4] is not None and v[-1]>0)
            cambiado=list(anterior); cambiado[4]+=1
            cambiado[-1]=db._rn(prod(v for v in cambiado[3:9] if v is not None),2)
            nuevas=[tuple(cambiado) if v[0]==anterior[0] else v for v in ls]
            precio=next(r['partida']['precio_unitario'] for r in filas if r['partida']['id']==i)
            oldq=sum(D(str(v[-1])) for v in ls)
            newq=sum(D(str(v[-1])) for v in nuevas)
            c.execute("SAVEPOINT editar_medicion")
            if db.guardar_filas_metrado(c,i,nuevas)!=[v[0] for v in ls]:
                raise ValueError('La edición modificó IDs de línea.')
            c.execute("UPDATE partidas SET metrado=? WHERE id=?",(float(newq),i))
            _,nuevo_med=db.calcular_totales(pid,conn=c)
            if r2(nuevo_med['cd'])!=m.declarado-r2(oldq*D(str(precio)))+r2(newq*D(str(precio))):
                raise ValueError('Recálculo de medición incoherente.')
            c.execute("ROLLBACK TO editar_medicion");c.execute("RELEASE editar_medicion")
            _,rest_med=db.calcular_totales(pid,conn=c)
            if r2(rest_med['cd'])!=m.declarado:raise ValueError('Rollback de medición incoherente.')
            if evidencia_pie is not None:
                from core.pie_documental_moderno import leer_pie_documentado, guardar_pie_documentado
                from dataclasses import asdict
                pie=leer_pie_documentado(evidencia_pie,pagina_detalle=57,pagina_portada=2,pem_esperado=m.declarado)
                with c:
                    c.execute("CREATE TABLE ensayo_pie_documental (proyecto_id INTEGER PRIMARY KEY, fuente_sha256 TEXT NOT NULL, evidencia_json TEXT NOT NULL)")
                    c.execute("INSERT INTO ensayo_pie_documental VALUES (?,?,?)",
                              (pid,h,json.dumps(evidencia_pie,ensure_ascii=True,sort_keys=True)))
                    guardar_pie_documentado(c,pid,pie,confirmar=True)
                c.execute("SAVEPOINT editar_con_pie")
                c.execute("UPDATE partidas SET metrado=metrado+1 WHERE id=?",(f['id'],))
                _,editado=db.calcular_totales(pid,conn=c)
                pem_ed=r2(editado['cd'])
                if r2(editado['total'])!=pem_ed+r2(pem_ed*pie.gg_pct/100)+r2(pem_ed*pie.bi_pct/100):
                    raise ValueError('El pie no se recalcula al editar.')
                c.execute("ROLLBACK TO editar_con_pie");c.execute("RELEASE editar_con_pie")
                pie_resultado={**asdict(pie),'total_editado':str(r2(editado['total']))}
        if evidencia_pie is not None:
            with closing(db.get_db()) as c:
                huella,evid=c.execute("SELECT fuente_sha256,evidencia_json FROM ensayo_pie_documental WHERE proyecto_id=?",(pid,)).fetchone()
                if huella!=h or json.loads(evid)!=evidencia_pie:
                    raise ValueError('Evidencia documental no conservada.')
                _,tot_pie=db.calcular_totales(pid,conn=c)
                if tuple(r2(tot_pie[k]) for k in ('cd','gf','utilidad','total'))!=(pie.pem,pie.gg,pie.bi,pie.total_sin_impuestos):
                    raise ValueError('Pie persistido diferente.')
                pie_resultado={k:str(v) if isinstance(v,D) else v for k,v in pie_resultado.items()}
        return {'estado':'superado','sha256':h,'pem':str(m.declarado),'filas':len(m.filas),
                'capitulos':sum(x.titulo for x in m.filas),'partidas':sum(not x.titulo for x in m.filas),
                'pem_editado':str(r2(nuevo['cd'])),'pem_restaurado':str(r2(rest['cd'])),
                'partidas_medidas':len(detalles),'lineas_medicion':sum(map(len,detalles.values())),
                'textos_extensos':sum(bool(v) for v in especificaciones.values()),
                'pem_editado_medicion':str(r2(nuevo_med['cd'])),'pem_restaurado_medicion':str(r2(rest_med['cd'])),
                'pie_documental':pie_resultado,
                'alcance':'ensayo_economico_con_mediciones_y_textos_y_pie_documental_sin_certificaciones' if evidencia_pie else 'ensayo_economico_con_mediciones_y_textos_sin_pie_ni_certificaciones'}


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('archivo',type=Path);p.add_argument('--raiz',required=True)
    p.add_argument('--pie-evidencia',type=Path)
    p.add_argument('--revision10',action='store_true')
    a=p.parse_args()
    with TemporaryDirectory(prefix='datos-aislados-') as tmp:
        os.environ['XDG_DATA_HOME']=tmp;os.environ['APPDATA']=tmp;os.environ['QT_QPA_PLATFORM']='offscreen'
        evidencia=json.loads(a.pie_evidencia.read_text(encoding='utf-8')) if a.pie_evidencia else None
        print(json.dumps(validar(a.archivo,a.raiz.encode('ascii'),evidencia,revision10=a.revision10),ensure_ascii=True))

if __name__=='__main__':main()
