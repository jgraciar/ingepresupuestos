# SPDX-License-Identifier: GPL-3.0-or-later
import struct
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile
from core.catalogo_v8 import leer_catalogo_v8
from core.palabras_v8 import leer_palabras_v8
from core.paginas_activas_v8 import seleccionar_paginas_activas
from core.lector_cyp import FormatoCYPInvalido
from test_integracion_v8 import (tabla_b,tabla_c,tabla_r,construir_tabla,pagina,p16,direccion)


def tabla_h(incoherente=False):
    a=pagina(b"\x00\x80",1)
    b=pagina(b"\x00\x81",2)
    d=pagina(b"\x00D",3)
    p16(a,6,1)
    p16(b,6,1)
    codigo=b"U01".ljust(13,b" ")
    palabra=b"ensayo".ljust(16,b" ")
    ref=direccion(3,8)
    a[16:29]=codigo
    a[29:33]=a[33:37]=ref
    b[16:32]=b"otro".ljust(16,b" ") if incoherente else palabra
    b[32:36]=b[36:40]=ref
    d[8:37]=codigo+palabra
    d[37:53]=b"\xff"*16
    p16(d,53,1)
    return construir_tabla((2,29,47),(a,b,d))


class PalabrasV8Test(unittest.TestCase):
    def test_indices_reciprocos(self):
        r=seleccionar_paginas_activas(tabla_h(),"H")
        self.assertEqual(dict(leer_palabras_v8(r.datos)),{(b"U01",b"ensayo"):1})
        r=seleccionar_paginas_activas(tabla_h(True),"H")
        with self.assertRaises(FormatoCYPInvalido):
            leer_palabras_v8(r.datos)

    def test_catalogo_con_palabras_y_tabla_no_interpretada(self):
        with TemporaryDirectory() as d:
            ruta=Path(d)/"catalogo.zip"
            with ZipFile(ruta,"w") as z:
                z.writestr("obra.pz8",b"8.0 ")
                for k,f in (("B",tabla_b),("C",tabla_c),("R",tabla_r),("H",tabla_h)):
                    z.writestr("obra"+k+".pt8",f())
            c=leer_catalogo_v8(ruta)
            self.assertEqual(c.incidencias["asociaciones de palabras"],1)
            from core.paquete_v8 import modelo_recuperado
            m=modelo_recuperado(c)
            from core.catalogos_archivados_v8 import buscar_conceptos_v8
            self.assertEqual(buscar_conceptos_v8(m,{},texto="ensayo")["filas"][0]["codigo"],"U01")
            with ZipFile(ruta,"a") as z:
                idx=pagina(b"\x00\x80",1)
                p16(idx,6,1)
                z.writestr("obraM.pt8",construir_tabla((2,30,52),(idx,)))
            with self.assertRaisesRegex(FormatoCYPInvalido,"Tabla auxiliar"):
                leer_catalogo_v8(ruta)


if __name__=="__main__":
    unittest.main()
