# SPDX-License-Identifier: GPL-3.0-or-later
import hashlib
import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile
from test_conversion_historica_cyp import base
from test_lector_cyp import entrada,indice
from core.paquete_historico_cyp import preparar_paquete
from core.lector_cyp import FormatoCYPInvalido


class PaqueteHistoricoTest(unittest.TestCase):
    def test_fuente_intacta_y_componentes_archivados(self):
        registros=base().registros
        bloques=[]
        entradas=[]
        pos=0
        for k,r in registros.items():
            b=bytes(r.principal)
            entradas.append(entrada(k,pos,len(b)))
            bloques.append(b)
            pos+=len(b)
        dat=b"".join(bloques)
        idx=indice(dat,entradas)
        with TemporaryDirectory() as d:
            ruta=Path(d)/"base.dbd"
            destino=Path(d)/"resultado.zip"
            partes={".dbd":b"descriptor",".idx":idx,".dat":dat}
            for k,v in partes.items():
                ruta.with_suffix(k).write_bytes(v)
            informe=preparar_paquete(ruta,destino,divisa="EUR")
            self.assertEqual(informe["conceptos_bc3"],5)
            self.assertFalse(informe["importacion_autorizada"])
            with ZipFile(destino) as z:
                self.assertEqual(hashlib.sha256(z.read("catalogo.bc3")).hexdigest(),
                                 informe["sha256_bc3"])
                for k,v in partes.items():
                    self.assertEqual(z.read("original/base"+k),v)
                    self.assertEqual(ruta.with_suffix(k).read_bytes(),v)
                self.assertEqual(json.loads(z.read("informe.json"))["auditoria"]["conceptos_recuperados"],5)
            anterior=destino.read_bytes()
            with self.assertRaises(FormatoCYPInvalido):
                preparar_paquete(ruta,destino,divisa="EUR")
            self.assertEqual(destino.read_bytes(),anterior)


if __name__=="__main__":
    unittest.main()
