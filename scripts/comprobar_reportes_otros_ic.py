# SPDX-License-Identifier: GPL-3.0-or-later
"""Contraste dirigido de libros XLSX de los presupuestos IC con Otros.

No genera archivos de usuario: utiliza una BD temporal y libros en memoria.
Se elige el escenario directo solo para el contraste de estados indeterminados.
"""
import argparse
from collections import Counter
from decimal import Decimal as D
from pathlib import Path
import tempfile
from openpyxl import load_workbook
from core import database as d, exporter as e
from core.auditoria_obra_nativa import auditar_estado_nativo
from core.materializacion_nativa_ic import materializar_presupuesto_archivado
from core.persistencia_nativa_ic import archivar_estado_nativo
from core.precision_proyecto import PrecisionProyecto
from core.proyeccion_presupuesto_nativo_ic import proyectar_presupuesto_nativo
from scripts.comprobar_materializacion_nativa_ic import _originales


def _num(v):
    return D(str(v or 0)).quantize(D('.01'))


def _filas(libro):
    return [row for ws in libro for row in ws.iter_rows()]


def comprobar(indice,artefactos):
    cont=Counter()
    path=d.DB_PATH;dm=d.get_decimales_metrado();dp=d.get_decimales_ppto()
    ac={t:d.get_decimales_cant_acu(t) for t in ('MO','MAT','EQ','SC','OTRO')}
    try:
        with tempfile.TemporaryDirectory() as td:
            d.DB_PATH=Path(td)/'contraste.sqlite';d.init_db()
            conn=d.get_db()
            try:
                owner=conn.execute("""INSERT INTO usuarios(nombre,email,password_hash)
                         VALUES ('Prueba','p@contraste.invalid','sin-autenticacion')""").lastrowid
                conn.commit()
                for fuente,revision,r in _originales(indice,artefactos):
                    a=auditar_estado_nativo(r,decimales=3)
                    modo='directo' if a['presupuesto']['estado']=='indeterminado_ambos' else None
                    x=proyectar_presupuesto_nativo(r,a,decimales_metrado=3,decimales_pu=3,escenario_economico=modo)
                    if not any(i.get('tipo')=='OTRO' for i in x.get('recursos',{}).values()):
                        continue
                    iid=archivar_estado_nativo(conn,r,origen=fuente,revision=revision,decimales=3)
                    z=materializar_presupuesto_archivado(conn,iid,propietario_id=owner,
                                      precision=PrecisionProyecto(metrado=3,pu=3),escenario_economico=modo)
                    conn.commit();pid=z['proyecto_id'];cont['proyectos']+=1
                    d.set_decimales_metrado(2);d.set_decimales_ppto(2);d.set_decimales_cant_acu(2)
                    ins=d.get_insumos_proyecto(conn,pid)
                    esp_otros=sum(_num(i['parcial_total']) for i in ins if i['tipo']=='OTRO')
                    esp_insumos=sum(D(str(i['parcial_total'] or 0)) for i in ins)
                    otros_acu=[]
                    for f in conn.execute('SELECT id FROM partidas WHERE proyecto_id=? AND es_titulo=0',(pid,)):
                        otros_acu.extend(_num(i['parcial']) for i in d.get_acu_items(conn,f['id'])[0] if i['tipo']=='OTRO')
                    wb=load_workbook(e.exportar_acus(pid))
                    filas=_filas(wb)
                    otros=[_num(f[7].value) for f in filas if f[0].value=='OTRO']
                    assert sorted(otros)==sorted(otros_acu),(fuente,otros,otros_acu)
                    cont['acus_xlsx']+=1;cont['lineas_otros_acu']+=len(otros)
                    wb=load_workbook(e.exportar_insumos(pid))
                    filas=_filas(wb)
                    subt=[_num(f[5].value) for f in filas if f[0].value=='OTRO   Otros']
                    assert subt==[esp_otros],(fuente,subt,esp_otros)
                    total=[_num(f[5].value) for f in filas if f[0].value=='TOTAL COSTO DIRECTO']
                    assert total==[_num(esp_insumos)],(fuente,total,esp_insumos)
                    cont['insumos_xlsx']+=1
                    wb=load_workbook(e.exportar_presupuesto(pid))
                    filas=_filas(wb)
                    # Las filas hoja contienen cantidades y PU numéricos con tres decimales,
                    # y el parcial a dos. No se compara el texto del ítem, que puede envolverse.
                    hojas=[f for f in filas if len(f)>=7 and isinstance(f[4].value,(float,int))
                           and isinstance(f[5].value,(float,int)) and isinstance(f[6].value,(float,int))]
                    assert len(hojas)==z['partidas'],(fuente,len(hojas),z['partidas'])
                    assert all(f[4].number_format.endswith('.000') and f[5].number_format.endswith('.000')
                               and f[6].number_format.endswith('.00') for f in hojas),fuente
                    assert sum(_num(f[6].value) for f in hojas)==x['total_declarado'],fuente
                    assert d.get_decimales_metrado()==2 and d.get_decimales_cant_acu('OTRO')==2
                    cont['presupuestos_xlsx']+=1
            finally:conn.close()
    finally:
        d.DB_PATH=path;d.set_decimales_metrado(dm);d.set_decimales_ppto(dp)
        for t,n in ac.items():d.set_decimales_cant_acu(n,t)
    return dict(cont)


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--indice',type=Path,required=True)
    p.add_argument('--artefactos',type=Path,required=True)
    a=p.parse_args()
    print(comprobar(a.indice,a.artefactos))
