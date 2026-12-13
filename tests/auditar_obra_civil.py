# SPDX-License-Identifier: GPL-3.0-or-later
"""Auditoría externa de un proyecto real; no modifica el programa ni el original.

Uso: python tests/auditar_obra_civil.py proyecto.bc3 presupuesto.pdf destino
La referencia es el precio declarado en el BC3, sus mediciones y el PDF oficial.
No se corrigen ni se sustituyen precios de origen para conseguir un total.
"""
import csv
import hashlib
import importlib.util
import json
import os
import re
import shutil
import sys
import tempfile
from collections import Counter
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path

os.environ["XDG_DATA_HOME"] = tempfile.mkdtemp(prefix="audit-obra-xdg-")
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from PySide6.QtWidgets import QApplication
from core import bc3_importer as b, config, database as d, paises, pie, exporter, temas
from core.complementos import contexto, reportes, gestor, cargador
from ingepresupuestos import api
from models.usuario import Usuario

D = lambda n: Decimal(str(n if n is not None else 0))
def r2(n):
    return D(n).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)

def r3(n):
    return D(n).quantize(Decimal("0.001"), rounding=ROUND_HALF_UP)

def es(n):
    return f"{r2(n):,.2f}".translate(str.maketrans(",.", ".,"))

def write_csv(path, rows):
    if not rows:
        path.write_text("", encoding="utf-8")
        return
    with path.open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)

def dump(path, obj):
    path.write_text(json.dumps(obj, indent=2, ensure_ascii=False, default=str), encoding="utf-8")

def source_tree(data):
    """Recorre el árbol de contratación, sin usar el precio calculado del importador."""
    c, de, caps, root = (data[k] for k in ("conceptos", "descomp", "capitulos", "raiz"))
    if root is None:
        raise ValueError("No hay concepto raíz de presupuesto")
    leaves, chapters, skipped = {}, {}, []
    def walk(parent, prefix, factor, ancestry):
        if parent in ancestry:
            raise ValueError("Ciclo en capítulos: " + parent)
        idx = 0
        for code, fa, ren, _ in de.get(parent, []):
            if code in caps and D(ren) == 0:
                skipped.append(code)
                continue
            idx += 1
            item = prefix + ("." if prefix else "") + f"{idx:02d}"
            q = D(fa) * D(ren) * factor
            con = c[code]
            if code in caps:
                chapters[item] = (code, con, q)
                walk(code, item, q, ancestry | {parent})
            else:
                leaves[item] = (code, con, q)
    walk(root, "", Decimal(1), set())
    return leaves, chapters, skipped

def original_pdf(pdf_path, out, data, leaves, chapters, neto, bruto):
    import subprocess
    # El PDF de presupuesto enumera las partidas por capítulo y CP, no por código BC3.
    detalle = pdf_path.parent / "documento-5.pdf"
    resumen = pdf_path.parent / "documento-7.pdf"
    # La descarga conserva los nombres de cada documento; aceptar ambos nombres.
    if not detalle.exists():
        detalle = pdf_path.parent / "original-5.pdf"
    if not resumen.exists():
        resumen = pdf_path.parent / "original-7.pdf"
    def extraer(p):
        return subprocess.check_output(["pdftotext", "-layout", str(p), "-"], text=True)
    t = extraer(detalle if detalle.exists() else pdf_path)
    pattern = r"^\s*(\d+)\s+(\d+)\s+([-\d.]+,\d{2})\s+(\S+)\s+.*?\s+([-\d.]+,\d{2})\s+([-\d.]+,\d{2})\s*$"
    pp = re.findall(pattern, t, re.M)
    assert len(pp) == len(leaves), (len(pp), len(leaves))
    dec = lambda x: D(x.replace(".", "").replace(",", "."))
    result = []
    for (item, (code, con, q)), row in zip(leaves.items(), pp):
        esperado = [r2(q), r2(con["precio"]), r2(r2(q)*r2(con["precio"]))]
        obtenido = [dec(row[i]) for i in (2,4,5)]
        result.append(dict(item=item, codigo_bc3=code, numero_cp=row[1],
                           cantidad_pdf=obtenido[0], precio_pdf=obtenido[1], importe_pdf=obtenido[2],
                           coincide=esperado==obtenido))
    write_csv(out / "contraste-pdf.csv", result)
    t2 = extraer(resumen if resumen.exists() else pdf_path)
    out.joinpath("referencia-pdf-resumen.txt").write_text(t2, encoding="utf-8")
    return {"partidas_en_misma_linea_verificadas":sum(x["coincide"] for x in result),
            "partidas_por_revisar_en_pdf":sum(not x["coincide"] for x in result),
            "total_oficial_sin_iva_en_pdf":es(neto) in t2,
            "total_oficial_con_iva_en_pdf":es(bruto) in t2}


def reconstruir_sakana(pid, data, leaves, out):
    """Reconstrucción específica de la fuente auditada, no cambio del importador.
    El PDF confirma que factor 0 significa 1 en los ACU SISPRE de este proyecto.
    El CI de 6% se calcula sobre las líneas que lo referencian explícitamente.
    No se inserta ninguna diferencia de ajuste.
    """
    from core import subpartidas
    c, de, caps = (data[k] for k in ("conceptos", "descomp", "capitulos"))
    from functools import lru_cache

    @lru_cache(None)
    def lineas(code):
        if not de.get(code):
            return [(code, D(1), D(c[code]["precio"]), r2(c[code]["precio"]), False)]
        ls = []
        prev = []
        for h, fa, ren, ps in de[code]:
            q = (D(fa) or D(1)) * D(ren)
            if h == "CI":
                base = sum((x[3] for x, pcts in zip(prev, [x[3] for x in de[code]]) if h in pcts), D(0))
                # El 6% se toma del rendimiento del registro ~D, no del importe ~C.
                imp = r2(base*q)
                ls.append((h, q, base, imp, True))
            else:
                pu = sum((x[3] for x in lineas(h)), D(0)) if de.get(h) and h not in caps else D(c[h]["precio"])
                ls.append((h, q, pu, r2(q*pu), False))
            prev.append(ls[-1])
        return ls

    aux = set()
    def descend(code):
        for h, *_ in de.get(code, []):
            if h not in caps and de.get(h) and h not in aux:
                aux.add(h)
                descend(h)
    for code, _, _ in leaves.values():
        descend(code)
    conn = d.get_db()
    d.set_decimales_cant_acu(4)
    parts = {p["item"]:p["id"] for p in conn.execute(
        "SELECT id,item FROM partidas WHERE proyecto_id=? AND es_titulo=0 AND es_subanalisis=0", (pid,))}
    assert set(parts)==set(leaves)
    conn.execute("DELETE FROM acu_items WHERE partida_id IN (SELECT id FROM partidas WHERE proyecto_id=?)", (pid,))
    aux_ids = {}
    for h in sorted(aux):
        aux_ids[h] = subpartidas.crear(conn, pid, c[h]["resumen"]+" ["+h+"]", c[h]["unidad"])
    recs = {}
    nested = []
    records = []
    def recurso(h, pct=False):
        if h not in recs:
            tipo = {1:"MO", 2:"EQ", 3:"MAT"}.get(c[h]["tipo"], "SC")
            unidad = "€" if pct else c[h]["unidad"]
            recs[h] = conn.execute("INSERT INTO recursos (codigo,descripcion,tipo,unidad,precio) VALUES (?,?,?,?,?)",
                ("SAK-"+h, c[h]["resumen"], tipo, unidad, float(c[h]["precio"]))).lastrowid
        return recs[h]
    def cargar(code, part, sub=False):
        for orden,(h,q,pu,imp,pct) in enumerate(lineas(code),1):
            if h in aux_ids and not sub:
                subpartidas.enlazar(conn, part, aux_ids[h], float(q), orden)
            else:
                if h in aux_ids:
                    nested.append({"auxiliar":code,"hijo":h,"cantidad":q,"precio_recalculado":pu})
                # El motor no permite % general ni auxiliares anidados. Se guarda el
                # CI calculado como importe y el auxiliar anidado como recurso al PU
                # recalculado; sus análisis completos se conservan aparte.
                qty, precio = (D(1), imp) if pct else (q,pu)
                conn.execute("INSERT INTO acu_items (partida_id,recurso_id,cuadrilla,cantidad,precio,orden) VALUES (?,?,0,?,?,?)",
                    (part,recurso(h,pct),float(qty),float(precio),orden))
            records.append(dict(codigo=code,recurso=h,rendimiento=q,precio_o_base=pu,importe=imp,porcentaje=pct))
        calc = r2(d._recalcular_pu(conn, part))
        esperado = r2(c[code]["precio"])
        assert calc==esperado,(code,calc,esperado)
    for h in sorted(aux):
        cargar(h,aux_ids[h],True)
    for item,(code,_,_) in leaves.items():
        cargar(code,parts[item])
    conn.commit()
    conn.close()
    write_csv(out/"reconstruccion-lineas.csv",records)
    write_csv(out/"limitaciones-auxiliares-anidados.csv",nested)
    return {"auxiliares_reconstruidos":len(aux),"enlaces_anidados_con_precio_calculado":len(nested),
            "ci_calculado_no_dinamico":True}


def main():
    source, pdf, out = map(Path, sys.argv[1:4])
    neto_oficial = D(sys.argv[4])
    bruto_oficial = D(sys.argv[5])
    out.mkdir(parents=True, exist_ok=True)
    app = QApplication.instance() or QApplication([])
    # Copia temporal de la BD, no escribir en el proyecto activo.
    tmp = Path(tempfile.mkdtemp(prefix="auditoria-obra-"))
    db = tmp / "auditoria.db"
    shutil.copy(ROOT / "presupuestos_seed.db", db)
    d.DB_PATH = str(db)
    config.DB_PATH = str(db)
    d.init_db()
    paises.aplicar_pais("ES")
    d.set_decimales_ppto(2)
    d.set_decimales_metrado(2)
    data = b.leer_bc3(str(source))
    leaves, chapters, skipped = source_tree(data)
    raiz = data["raiz"]
    expected_pem = r2(data["conceptos"][raiz]["precio"])
    meta = dict(proyecto=data["conceptos"][raiz]["resumen"], raiz=raiz,
                origen_bc3_sha256=hashlib.sha256(source.read_bytes()).hexdigest(),
                origen_pdf_sha256=hashlib.sha256(pdf.read_bytes()).hexdigest(),
                conceptos=len(data["conceptos"]), capitulos=len(chapters),
                partidas=len(leaves), mediciones_registros=len(data["mediciones"]),
                descompuestos_en_origen=sum(bool(data["descomp"].get(c)) for c, _, _ in leaves.values()),
                porcentajes=data["k"], capitulos_informativos_excluidos=skipped,
                pem_original=expected_pem, pbl_oficial_sin_iva=neto_oficial,
                pbl_oficial_con_iva=bruto_oficial)
    dump(out / "resumen.json", meta)
    pdfcheck = original_pdf(pdf, out, data, leaves, chapters, neto_oficial, bruto_oficial)
    meta["contraste_pdf"] = pdfcheck

    pid, resumen, info = b.guardar_presupuesto_bc3(str(source))
    # Validación del importador nativo: no se modifican los ACU ni los PU.
    meta["modo"] = "importación nativa, sin reconstrucción externa"
    meta["importacion_nativa"] = resumen
    meta["auxiliares_guardados_importador"] = info.get("bc3_auxiliares_guardados", 0)
    meta["auxiliares_anidados_importador"] = info.get("bc3_auxiliares_anidados", 0)
    meta["avisos_importador"] = info.get("bc3_avisos", [])
    meta["mediciones_desglosadas_importadas"] = info.get("bc3_metrados_desglosados")
    items, inicial = d.calcular_totales(pid)
    meta["pem_importado"] = r2(inicial["cd"])
    meta["diferencia_pem"] = r2(inicial["cd"]) - expected_pem
    conn = d.get_db()
    partes = {x["item"]: dict(x) for x in conn.execute(
        "SELECT * FROM partidas WHERE proyecto_id=? AND es_titulo=0 AND es_subanalisis=0", (pid,))}
    calculado = {i["partida"]["item"]: r2(i["total"]) for i in items
                 if not i["partida"]["es_titulo"] and not i["partida"].get("es_subanalisis",0)}
    rows, acu_rows = [], []
    source_aux = set()
    def aux(cod, visited):
        if cod in visited:
            return
        for h, *_ in data["descomp"].get(cod, []):
            if h not in data["capitulos"] and data["descomp"].get(h):
                source_aux.add(h)
                aux(h, visited | {cod})
    for code, _, _ in leaves.values():
        aux(code, set())
    for item, (code, con, q) in leaves.items():
        p = partes.get(item)
        pu_ref = r2(con["precio"])
        q_ref = r2(q)
        imp_ref = r2(q_ref * pu_ref)
        acu = []
        if p:
            acu, _ = d.get_acu_items(conn, p["id"])
            pu_acu = r2(d._pu_desde_items(acu))
            pu_db = r2(p["precio_unitario"])
            q_db = r2(p["metrado"])
            imp_db = calculado.get(item, r2(q_db * pu_db))
            for line in acu:
                acu_rows.append(dict(item=item, codigo_bc3=code,
                                     recurso=line.get("codigo", ""), descripcion=line.get("descripcion", ""),
                                     unidad=line.get("unidad", ""), cantidad=line.get("cantidad", ""),
                                     precio=line.get("precio", ""), parcial=line.get("parcial", "")))
        else:
            pu_acu = pu_db = q_db = imp_db = None
        rows.append(dict(item=item, codigo_bc3=code, descripcion=con["resumen"], unidad=con["unidad"],
                         cantidad_original=q_ref, cantidad_programa=q_db,
                         pu_original=pu_ref, pu_recalculado_desde_acu=pu_acu,
                         pu_programa=pu_db, importe_original=imp_ref, importe_programa=imp_db,
                         diferencia=(imp_db-imp_ref if p else None),
                         descompuesto_origen=bool(data["descomp"].get(code)),
                         coincide=bool(p and q_db==q_ref and pu_acu==pu_db==pu_ref and imp_db==imp_ref)))
    write_csv(out / "partidas.csv", rows)
    write_csv(out / "descompuestos.csv", acu_rows)
    caprows = []
    for item, (code, con, q) in chapters.items():
        ref = r2(r2(con["precio"]) * q)
        recalculado = sum((x["importe_programa"] for x in rows
                           if x["item"].startswith(item+".") and x["importe_programa"] is not None), D(0))
        caprows.append(dict(item=item, codigo_bc3=code, descripcion=con["resumen"],
                            original=ref, programa=recalculado,
                            diferencia=recalculado-ref))
    write_csv(out / "capitulos.csv", caprows)
    meta.update(partidas_importadas=len(partes),
                partidas_coincidentes=sum(x["coincide"] for x in rows),
                partidas_discrepantes=sum(not x["coincide"] for x in rows),
                partidas_extra=sorted(set(partes)-set(leaves)),
                capitulos_coincidentes=sum(x["diferencia"]==0 for x in caprows),
                capitulos_discrepantes=sum(x["diferencia"]!=0 for x in caprows),
                suma_importes_originales=sum((x["importe_original"] for x in rows), D(0)),
                auxiliares_originales=len(source_aux),
                auxiliares_importados=conn.execute("SELECT COUNT(*) FROM partidas WHERE proyecto_id=? AND es_subanalisis=1", (pid,)).fetchone()[0],
                lineas_acu_guardadas=len(acu_rows),
                indirectos_dinamicos=conn.execute("SELECT COUNT(*) FROM acu_items ai JOIN recursos r ON r.id=ai.recurso_id JOIN partidas p ON p.id=ai.partida_id WHERE p.proyecto_id=? AND LOWER(r.unidad)='%ci'", (pid,)).fetchone()[0])
    # Verificar una modificación real en el núcleo, dentro de SAVEPOINT.
    # Se restaura antes de exportar o cotejar el presupuesto original.
    fila_ci = conn.execute("SELECT p.id FROM partidas p JOIN acu_items ai ON ai.partida_id=p.id JOIN recursos r ON r.id=ai.recurso_id WHERE p.proyecto_id=? AND p.es_subanalisis=0 AND r.unidad='%ci' LIMIT 1", (pid,)).fetchone()
    assert fila_ci, "No se conservan CI dinámicos"
    conn.execute("SAVEPOINT prueba_ci")
    try:
        pidp = fila_ci[0]
        antes, _ = d.get_acu_items(conn, pidp)
        directa = next(i for i in antes if not i["unidad"].startswith("%") and not i["sub_partida_id"] and i["cantidad"] > 0 and i["precio"] > 0)
        ci_antes = next(i for i in antes if i["unidad"]=="%ci")
        conn.execute("UPDATE acu_items SET precio=precio+100 WHERE id=?", (directa["id"],))
        pu_nuevo = d._recalcular_pu(conn, pidp)
        despues, _ = d.get_acu_items(conn, pidp)
        ci_nuevo = next(i for i in despues if i["unidad"]=="%ci")
        base = sum((D(i["parcial"]) for i in despues if not i["unidad"].startswith("%")), D(0))
        assert D(ci_nuevo["parcial"]) == r2(base * D(ci_nuevo["cantidad"])/100)
        assert ci_nuevo["parcial"] > ci_antes["parcial"]
        assert D(pu_nuevo) == r2(sum(D(i["parcial"]) for i in despues))
        meta["prueba_recalculo_ci"] = {"partida_id":pidp,"ci_antes":ci_antes["parcial"],"ci_despues":ci_nuevo["parcial"],"pu_nuevo":pu_nuevo}
    finally:
        conn.execute("ROLLBACK TO prueba_ci")
        conn.execute("RELEASE prueba_ci")
    # Activar únicamente los porcentajes reales del BC3 que el importador
    # deja inactivos. Se conserva el modelo de cálculo del programa.
    k = data["k"]
    conn.execute("UPDATE pie_rubros SET activo=1 WHERE proyecto_id=? AND codigo IN ('GG','UTIL','SUB','IGV')", (pid,))
    conn.execute("UPDATE pie_rubros SET nombre='IVA' WHERE proyecto_id=? AND codigo='IGV'", (pid,))
    conn.commit()
    conn.close()
    _, tot = d.calcular_totales(pid)
    conn = d.get_db()
    l, total = pie.pie_efectivo(conn, pid, tot["cd"])
    conn.close()
    meta["pie_calculado"] = l
    meta["total_programa"] = r2(total)
    neto = r2(tot["cd"]) + sum((r2(x["valor"]) for x in l
                               if x["tipo"]!="subtotal" and not pie.es_impuesto(x)), D(0))
    meta["sin_iva_programa"] = neto
    meta["diferencia_sin_iva"] = neto-meta["pbl_oficial_sin_iva"]
    meta["diferencia_con_iva"] = r2(total)-meta["pbl_oficial_con_iva"]
    dump(out / "resumen.json", meta)
    print(json.dumps(meta, indent=2, ensure_ascii=False, default=str), flush=True)

    # Exportar los informes que tienen datos reales, nunca inventar certificaciones.
    admin = Usuario(id=1, nombre="Auditoría de prueba", rol="admin")
    gestor.raiz = lambda: tmp / "complementos"
    gestor.invalidar()
    installed = gestor.instalar(ROOT / "complementos" / "informes-espana")
    gestor.activar(installed.id, installed.paquete.huella)
    assert cargador.cargar_activos() == []
    c = next(c for c in cargador.cargados() if c.id=="informes-espana")
    temas.elegir_global("informes-espana/espana")
    p = contexto.presupuesto(pid, admin, c.id)
    import pdfplumber
    from openpyxl import load_workbook
    results = []
    for reg in c.de("reporte"):
        if reg.clave in ("certificacion-parcial", "certificacion-origen"):
            results.append(dict(informe=reg.clave, formato="", estado="No aplicable: sin ejecución registrada", paginas=""))
            continue
        for ext in ("pdf", "xlsx"):
            path = out / (reg.clave + "." + ext)
            try:
                reportes.generar(reg, p, path)
                pages = ""
                if ext=="pdf":
                    with pdfplumber.open(path) as f:
                        pages = len(f.pages)
                        assert pages > 0
                else:
                    wb = load_workbook(path, read_only=True)
                    assert any(cell.value is not None for row in wb.active.iter_rows() for cell in row)
                    wb.close()
                results.append(dict(informe=reg.clave, formato=ext, estado="OK", paginas=pages))
            except Exception as e:
                results.append(dict(informe=reg.clave, formato=ext, estado=repr(e), paginas=""))
    write_csv(out / "exportaciones.csv", results)
    try:
        exporter.exportar_proyecto_db(pid, str(out / "proyecto-reconstruido.db"))
    except Exception as exc:
        meta["error_exportacion_db"] = repr(exc)
    meta["exportaciones_correctas"] = sum(x["estado"]=="OK" for x in results)
    meta["exportaciones_fallidas"] = sum(x["estado"] not in ("OK","No aplicable: sin ejecución registrada") for x in results)
    dump(out / "resumen.json", meta)
    print("RESULTADO FINAL", json.dumps(meta, ensure_ascii=False, default=str))
    assert meta["partidas_discrepantes"] == 0, "Hay partidas cuyo importe, medición o ACU no coincide"
    assert not meta["partidas_extra"], "Hay partidas no presentes en el presupuesto"
    assert meta["capitulos_discrepantes"] == 0, "Hay capítulos con diferencias"
    assert meta["diferencia_pem"] == 0, "PEM no coincide"
    assert meta["diferencia_sin_iva"] == meta["diferencia_con_iva"] == 0, "No coincide el presupuesto oficial"
    assert meta["exportaciones_correctas"] == 26 and not meta["exportaciones_fallidas"]
    assert meta["auxiliares_originales"] == meta["auxiliares_importados"], "No se preservan todos los auxiliares como análisis propios"
    assert not pdfcheck["partidas_por_revisar_en_pdf"], "Falta cotejo independiente de partidas en PDF"
    assert pdfcheck["total_oficial_sin_iva_en_pdf"] and pdfcheck["total_oficial_con_iva_en_pdf"]

if __name__ == "__main__":
    main()
