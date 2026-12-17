#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Ejecuta la operación de importación real en una base aislada."""
from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory
from decimal import Decimal as D
import json
import os
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))


def validar(ruta,raiz):
    from core import database as db
    from core.proyecto_moderno_simple import preparar_proyecto_moderno, importar_proyecto_moderno, recuperar_fuente_moderno
    from core.pie_nativo_moderno import calcular_pie_nativo, comprobar_pie_nativo
    from core.proyeccion_presupuesto_simple_moderno import _r2
    datos=ruta.read_bytes(); v=preparar_proyecto_moderno(datos,raiz=raiz)
    with TemporaryDirectory() as tmp:
        db.DB_PATH=Path(tmp)/'prueba.sqlite';db.al_guardar=None;db.init_db()
        db.set_decimales_ppto(2);db.set_decimales_metrado(2)
        with closing(db.get_db()) as c,c:
            r=importar_proyecto_moderno(c,v,confirmar=True,moneda='Euros')
            pid=r['proyecto_id']
        with closing(db.get_db()) as c:
            b,m=recuperar_fuente_moderno(c,pid)
            assert b==datos
            assert len(m['partidas'])==v.partidas+v.capitulos
            assert sum(x['cantidad_nativa'] is None for x in m['partidas'] if c.execute('SELECT es_titulo FROM partidas WHERE id=?',(x['id'],)).fetchone()[0]==0)==v.cantidades_ausentes
            assert sum(len(x['mediciones']) for x in m['partidas'])==v.mediciones
            filas,tot=db.calcular_totales(pid,conn=c)
            assert _r2(D(str(tot['cd'])))==v.pem
            assert m['pie_nativo_importado'] and not m['certificaciones_activas_importadas']
            comprobar_pie_nativo(tot,calcular_pie_nativo(v.pem,v.pie))
            assert m['pie_origen']=={k:None if val is None else str(val) for k,val in vars(v.pie).items()}
            assert c.execute('SELECT count(*) FROM valorizaciones WHERE proyecto_id=?',(pid,)).fetchone()[0]==0
            f=next(x['partida'] for x in filas if not x['partida']['es_titulo'] and x['partida']['metrado']>0 and x['partida']['precio_unitario']>0)
            c.execute('SAVEPOINT edicion')
            c.execute('UPDATE partidas SET metrado=metrado+1 WHERE id=?',(f['id'],))
            editado=db.calcular_totales(pid,conn=c)[1]
            comprobar_pie_nativo(editado,calcular_pie_nativo(v.pem+D(str(f['precio_unitario'])),v.pie))
            c.execute('ROLLBACK TO edicion');c.execute('RELEASE edicion')
            comprobar_pie_nativo(db.calcular_totales(pid,conn=c)[1],calcular_pie_nativo(v.pem,v.pie))
        return {**r,'sha256':v.sha256,'estado':'superado'}


if __name__=='__main__':
    with TemporaryDirectory() as tmp:
        os.environ['XDG_DATA_HOME']=tmp;os.environ['APPDATA']=tmp;os.environ['QT_QPA_PLATFORM']='offscreen'
        print(json.dumps(validar(Path(sys.argv[1]),sys.argv[2].encode('ascii'))))
