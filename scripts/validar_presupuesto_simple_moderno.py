#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Ensayo aislado de persistencia y edición económica; no importador público.

No crea ACU, mediciones, periodos ni un pie económico de origen. El cero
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


def validar(ruta, raiz):
    from core import database as db
    from core.proyeccion_presupuesto_simple_moderno import proyectar_presupuesto_simple
    from core.campos_conceptos_modernos import leer_campos_conceptos
    datos=ruta.read_bytes()
    m=proyectar_presupuesto_simple(datos,raiz=raiz)
    cs={c.codigo:c for c in leer_campos_conceptos(datos)}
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
        esperados={}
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
                    (proyecto_id,item,descripcion,unidad,metrado,precio_unitario,nivel,es_titulo)
                    VALUES (?,?,?,?,?,?,?,?)""",
                    (pid,item,txt(cc.resumen),'' if f.titulo else txt(cc.unidad),
                     0 if f.titulo else float(f.cantidad_proyectada),
                     0 if f.titulo else float(f.precio_proyectado),len(f.ruta),int(f.titulo))).lastrowid
                esperados[i]=f.importe
                mapa.append((i,f.codigo.hex(),f.cantidad_nativa is None,f.precio_nativo is None))
            h=hashlib.sha256(datos).hexdigest()
            c.execute("INSERT INTO ensayo_fuente_moderno VALUES (?,?,?,?)",(pid,datos,h,json.dumps(mapa)))
        with closing(db.get_db()) as c:
            filas,tot=db.calcular_totales(pid,conn=c)
            if {r['partida']['id']:r2(r['total']) for r in filas}!=esperados or r2(tot['cd'])!=m.declarado:
                raise ValueError('El motor de destino no conserva todos los importes.')
            original,huella=c.execute("SELECT original,sha256 FROM ensayo_fuente_moderno WHERE proyecto_id=?",(pid,)).fetchone()
            if original!=datos or huella!=h:raise ValueError('Fuente archivada incoherente.')
            if c.execute("SELECT count(*) FROM metrados_detalle WHERE partida_id IN (SELECT id FROM partidas WHERE proyecto_id=?)",(pid,)).fetchone()[0]:
                raise ValueError('Se crearon mediciones no autorizadas.')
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
        return {'estado':'superado','sha256':h,'pem':str(m.declarado),'filas':len(m.filas),
                'capitulos':sum(x.titulo for x in m.filas),'partidas':sum(not x.titulo for x in m.filas),
                'pem_editado':str(r2(nuevo['cd'])),'pem_restaurado':str(r2(rest['cd'])),
                'alcance':'ensayo_economico_sin_mediciones_pie_ni_certificaciones'}


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('archivo',type=Path);p.add_argument('--raiz',required=True)
    a=p.parse_args()
    with TemporaryDirectory(prefix='datos-aislados-') as tmp:
        os.environ['XDG_DATA_HOME']=tmp;os.environ['APPDATA']=tmp;os.environ['QT_QPA_PLATFORM']='offscreen'
        print(json.dumps(validar(a.archivo,a.raiz.encode('ascii')),ensure_ascii=True))

if __name__=='__main__':main()
