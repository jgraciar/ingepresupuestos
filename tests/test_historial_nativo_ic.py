# SPDX-License-Identifier: GPL-3.0-or-later
"""Consulta histórica sin modificar valorizaciones ni inventar revisiones."""
from decimal import Decimal as D
import unittest
from core.historial_nativo_ic import consultar_historial_nativo
from core.persistencia_nativa_ic import archivar_estado_nativo, archivar_revisiones_nativas, releer_estado_nativo
from core.materializacion_nativa_ic import _DDL
from core.certificacion_nativa_v6 import VarianteNoContrastada
import test_materializacion_nativa_ic as base
from test_proyeccion_certificaciones_nativas import rev,dbz


class TestHistorialNativoIC(unittest.TestCase):
    def setUp(self):
        self.f=base.TestMaterializacionNativaIC()
        self.f.setUp();self.addCleanup(self.f.tearDown)
        self.c=self.f.c
        for ddl in _DDL:self.c.execute(ddl)

    def asociar(self,iid):
        h=releer_estado_nativo(self.c,iid)['huella_registros']
        pid=self.c.execute("INSERT INTO proyectos(nombre,usuario_id) VALUES ('Prueba',?)",(self.f.u,)).lastrowid
        self.c.execute("INSERT INTO nativa_ic_proyectos VALUES (?,?,?,?,?,?,?,?)",
                       (pid,iid,self.f.u,h,'directo','explícito','0','0'))
        part=self.c.execute("INSERT INTO partidas(proyecto_id,item,descripcion) VALUES (?,'01','Partida operativa')",(pid,)).lastrowid
        self.c.execute("INSERT INTO nativa_ic_partidas_origen VALUES (?,?,?,?,?,?,?,?,?)",
                       (part,pid,b'ICP1','partida','01',b'MEDIC_00000001','12.34',None,'0'))
        self.c.commit()
        return pid,part

    def test_dbz_revision_anterior_no_muestra_el_futuro(self):
        p1=[(1260131,37.02)];p2=p1+[(1260228,60)]
        ids=archivar_revisiones_nativas(self.c,dbz([rev([]),rev(p1,3),rev(p2,4,15)]),
                                      origen='prueba.dbz',decimales=3)
        pid,part=self.asociar(ids[1])
        h=consultar_historial_nativo(self.c,pid)['certificaciones']
        self.assertEqual(len(h['periodos']),1)
        self.assertEqual(h['periodos'][0]['acumulado_nativo'],D('37.02'))
        self.assertEqual(h['periodos'][0]['partidas'][0]['partida_id'],part)
        pid,part=self.asociar(ids[2])
        h=consultar_historial_nativo(self.c,pid)['certificaciones']
        self.assertEqual(len(h['periodos']),2)
        f=h['periodos'][1]['partidas'][0]
        self.assertEqual(f['diferencia_incremento_precio_actual'],D('7.98'))
        self.assertEqual(f['partida_id'],part)
        self.c.execute("DELETE FROM partidas WHERE id=?",(part,))
        f=consultar_historial_nativo(self.c,pid)['certificaciones']['periodos'][1]['partidas'][0]
        self.assertEqual(f['estado_vinculo'],'sin_partida_operativa')
        self.assertIsNone(f['partida_id'])
        self.assertEqual(f['importe_acumulado'],D(60))
        self.assertEqual(self.c.execute('SELECT COUNT(*) FROM valorizaciones').fetchone()[0],0)

    def test_resumen_sin_revisiones_no_inventa_detalle(self):
        r=rev([(1260131,37.02)],3)
        iid=archivar_estado_nativo(self.c,{k:(v,b'') for k,v in r.items()},origen='prueba',decimales=3)
        pid,_=self.asociar(iid)
        h=consultar_historial_nativo(self.c,pid)['certificaciones']
        self.assertEqual(h['estado'],'resumen_sin_revisiones')
        self.assertIsNone(h['periodos'])
        self.assertEqual(len(h['periodos_declarados']),1)

    def test_alteracion_y_proyecto_sin_procedencia(self):
        r=rev([(1260131,37.02)],3)
        iid=archivar_estado_nativo(self.c,{k:(v,b'') for k,v in r.items()},origen='prueba',decimales=3)
        pid,_=self.asociar(iid)
        self.assertIsNone(consultar_historial_nativo(self.c,999))
        self.c.execute("UPDATE nativa_ic_blobs SET contenido=X'00' WHERE length(contenido)>0")
        with self.assertRaises(VarianteNoContrastada):consultar_historial_nativo(self.c,pid)
