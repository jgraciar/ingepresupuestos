# SPDX-License-Identifier: GPL-3.0-or-later
"""Auditoría de obras civiles: importación nativa, verificación BC3 y contraste documental.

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
                if not de.get(code) and D(con['precio']):
                    # Importe global explícito del capítulo, no un ACU
                    # inventado. Se compara también como capítulo.
                    leaves[item+'.01'] = (code, con, q)
                else:
                    walk(code, item, q, ancestry | {parent})
            else:
                leaves[item] = (code, con, q)
    walk(root, "", Decimal(1), set())
    return leaves, chapters, skipped

def original_pdf(pdf_path, out, data, leaves, chapters, neto, bruto):
    """Contraste de líneas del documento oficial, sin asumir la maquetación de Sakana."""
    import subprocess
    t = pdf_path.read_text(encoding="utf-8", errors="replace") if pdf_path.suffix == ".txt" else subprocess.check_output(["pdftotext", "-layout", str(pdf_path), "-"], text=True)
    pages = t.split("\f")
    lines = [(p, n, line) for p, page in enumerate(pages, 1)
             for n, line in enumerate(page.splitlines())]
    n = r"(?<![\d.,])[-+]?(?:\d{1,3}(?:\.\d{3})+|\d+),\d{2,6}(?![\d.,])"
    dec = lambda x: D(x.replace(".", "").replace(",", "."))
    # Cada código encabeza un bloque; su medición/precio/importe puede
    # estar muchas líneas después (descripción, mediciones, página nueva).
    # Las líneas de resultado se asignan solo al bloque del código activo.
    # En los documentos de presupuesto se usan códigos originales o
    # números de orden jerárquicos, a veces sin ceros a la izquierda.
    def orden(item):
        return '.'.join(str(int(x)) for x in item.split('.'))
    codigos = {code for code, _, _ in leaves.values()} | {orden(item) for item in leaves} | set(leaves)
    candidatos = {}
    if data["raiz"]=="PC1":
        # El presupuesto firmado de Landaben tiene dos columnas independientes.
        # Las cifras pueden ocupar dos líneas. No mezclar sus códigos o cifras.
        activo, pendientes = None, []
        for p, page in enumerate(pages,1):
            if "PRESUPUESTOS GLOBALES" not in page[:120]:
                continue
            ls = page.splitlines()
            hdr = next((l for l in ls[:9] if l.count("Código")==2 and "Cantidad" in l),None)
            if not hdr:
                continue
            corte = hdr.rfind("Código")-1
            for col in (0,1):
                for i, line in enumerate(ls):
                    x = line[:corte] if col==0 else line[corte:]
                    m = re.match(r"^\s*(\S+)\s+",x)
                    if m and m[1] in codigos:
                        activo, pendientes = m[1], []
                    if re.match(r"^\s*TOTAL (?:CAPÍTULO|SUBCAPÍTULO|APARTADO)\b",x):
                        if "TOTAL CAPÍTULO 11 SEGURIDAD Y SALUD" in x:
                            nums = re.findall(n,x)
                            if nums:
                                v=dec(nums[-1])
                                candidatos.setdefault("11",[]).append((p,i,col,[D(1),v,v]))
                        activo, pendientes = None, []
                        continue
                    if not activo:
                        continue
                    nums = re.findall(n,x)
                    if not nums:
                        continue
                    if re.fullmatch(r"\s*(?:"+n+r"\s*)+",x):
                        pendientes += list(map(dec,nums))
                        if len(pendientes)>=3:
                            candidatos.setdefault(activo,[]).append((p,i,col,pendientes[-3:]))
                            pendientes=[]
                    elif len(nums)>=3:
                        candidatos.setdefault(activo,[]).append((p,i,col,list(map(dec,nums[-3:]))))
                        pendientes=[]
    else:
        activo = None
        for p, i, line in lines:
            m = re.match(r"^\s*(\S+)\s+", line)
            if m and m[1] in codigos:
                activo = m[1]
            if activo:
                nums = re.findall(n, line)
                if len(nums) >= 3:
                    candidatos.setdefault(activo, []).append((p,i,0,list(map(dec, nums[-3:]))))
    result, usados = [], set()
    for item, (code, con, q) in leaves.items():
        qdoc = D(q).quantize(D(10)**-data['auditoria_decimales_medicion'], rounding=ROUND_HALF_UP)
        esperado = [qdoc, r2(con['precio']), r2(qdoc*r2(con['precio']))]
        posibles = candidatos.get(code, []) + candidatos.get(orden(item), []) + candidatos.get(item, [])
        elegido = next(((p,i,col) for p,i,col,val in posibles
                        if val == esperado and (p,i,col) not in usados), None)
        if elegido:
            usados.add(elegido)
        estado = "coincide" if elegido else "medición cero no impresa" if qdoc==0 else "pendiente"
        result.append(dict(item=item,codigo_bc3=code,cantidad_bc3=esperado[0],
                           precio_bc3=esperado[1],importe_bc3=esperado[2],
                           pagina_pdf=elegido[0] if elegido else "",
                           linea_pdf=elegido[1]+1 if elegido else "",
                           columna_pdf=elegido[2]+1 if elegido else "",
                           estado_pdf=estado,coincide=bool(elegido)))
    write_csv(out / "contraste-pdf.csv", result)
    out.joinpath("referencia-pdf-resumen.txt").write_text("\n".join(pages[-5:]), encoding="utf-8")
    return {"paginas": len([p for p in pages if p.strip()]),
            "partidas_en_misma_linea_verificadas":sum(x["coincide"] for x in result),
            "partidas_por_revisar_en_pdf":sum(x["estado_pdf"]=="pendiente" for x in result),
            "partidas_cero_no_impresas":sum(x["estado_pdf"]=="medición cero no impresa" for x in result),
            "total_oficial_sin_iva_en_pdf":es(neto) in t,
            "total_oficial_con_iva_en_pdf":es(bruto) in t if bruto is not None else None}


def main():
    source, pdf, out = map(Path, sys.argv[1:4])
    # Los importes de cada proyecto se derivan de los porcentajes de origen.
    # El anuncio se coteja de forma independiente para el conjunto del expediente.
    neto_oficial = bruto_oficial = None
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
    dm = data.get("decimales_medicion", 2)
    d.set_decimales_metrado(dm)  # Solo BD/entorno temporal de esta prueba.
    data["auditoria_decimales_medicion"] = dm
    leaves, chapters, skipped = source_tree(data)
    # Referencia de urbanización: 6% confirmado en el PDF, sobre los PU
    # de la obra, no en auxiliares. No se toma la decisión del importador.
    es_urbanizacion = data["raiz"] == "ANSOAIN_V7_ENTREGA"
    if es_urbanizacion:
        assert data["k"]["ci"] == 6
        leaves = {item:(cod, dict(con, precio=r2(D(con["precio"])*D("1.06"))) if cod not in data["capitulos"] else con,q)
                  for item,(cod,con,q) in leaves.items()}
    data["auditoria_ci_en_pu"] = 6 if es_urbanizacion else 0
    qref = lambda x: D(x).quantize(D(10)**-dm, rounding=ROUND_HALF_UP)
    raiz = data["raiz"]
    expected_pem = r2(data["conceptos"][raiz]["precio"])
    k = dict(data["k"])
    # Landaben publica el pie en el PDF firmado, no en ~K.
    if raiz == "PC1":
        assert not any(k[x] for x in ("gg","bi","iva"))
        k.update(gg=10,bi=6,iva=21)
    neto_oficial = expected_pem + r2(expected_pem * D(k["gg"])/100) + r2(expected_pem * D(k["bi"])/100)
    bruto_oficial = neto_oficial + r2(neto_oficial * D(k["iva"])/100)
    n_efectivos = sum(any(ren != 0 for _, _, ren, _ in data["descomp"].get(c, [])) for c, _, _ in leaves.values())
    meta = dict(decimales_medicion=dm,ci_referencia_aplicado=data["auditoria_ci_en_pu"],programa_origen=data["programa"], version_bc3=data["version"], proyecto=data["conceptos"][raiz]["resumen"], raiz=raiz,
                origen_bc3_sha256=hashlib.sha256(source.read_bytes()).hexdigest(),
                origen_pdf_sha256=hashlib.sha256(pdf.read_bytes()).hexdigest(),
                conceptos=len(data["conceptos"]), capitulos=len(chapters),
                partidas=len(leaves), mediciones_registros=len(data["mediciones"]),
                descompuestos_en_origen=sum(bool(data["descomp"].get(c)) for c, _, _ in leaves.values()),
                porcentajes=data["k"], capitulos_informativos_excluidos=skipped,
                pem_original=expected_pem, neto_referencia_bc3=neto_oficial,
                bruto_referencia_bc3=bruto_oficial,
                partidas_con_rendimientos_efectivos=n_efectivos)
    dump(out / "resumen.json", meta)
    pdfcheck = original_pdf(pdf, out, data, leaves, chapters, neto_oficial, bruto_oficial)
    meta["contraste_pdf"] = pdfcheck

    pid, resumen, info = b.guardar_presupuesto_bc3(str(source))
    # Validación del importador nativo: no se modifican los ACU ni los PU.
    meta["modo"] = "importación nativa, sin reconstrucción externa"
    meta["importacion_nativa"] = resumen
    meta['ci_implicito_importador'] = info.get('bc3_ci_implicito',0)
    meta["precios_declarados_sin_desglose_utilizable"] = info.get("bc3_precios_sin_desglose_utilizable", [])
    meta["auxiliares_guardados_importador"] = info.get("bc3_auxiliares_guardados", 0)
    meta["auxiliares_anidados_importador"] = info.get("bc3_auxiliares_anidados", 0)
    meta["auxiliares_anidados_enlazados"] = info.get("bc3_auxiliares_anidados_enlazados",0)
    meta["auxiliares_enlaces_dinamicos"] = info.get("bc3_auxiliares_enlaces_dinamicos",0)
    meta["auxiliares_enlaces_no_resueltos"] = info.get("bc3_auxiliares_enlaces_no_resueltos",0)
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
        q_ref = qref(q)
        imp_ref = r2(q_ref * pu_ref)
        acu = []
        if p:
            acu, _ = d.get_acu_items(conn, p["id"])
            pu_acu = r2(d._pu_desde_items(acu))
            pu_db = r2(p["precio_unitario"])
            q_db = qref(p["metrado"])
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
                         precio_declarado_sin_desglose=item in meta["precios_declarados_sin_desglose_utilizable"],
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
                mediciones_con_desglose_origen=sum(bool(m["lineas"]) for m in data["mediciones"]),
                indirectos_dinamicos=conn.execute("SELECT COUNT(*) FROM acu_items ai JOIN recursos r ON r.id=ai.recurso_id JOIN partidas p ON p.id=ai.partida_id WHERE p.proyecto_id=? AND LOWER(r.unidad)='%ci'", (pid,)).fetchone()[0])
    # Cotejar cada auxiliar, no solo el número de análisis guardados.
    auxrows = []
    for ap in conn.execute("SELECT id,especificaciones,precio_unitario FROM partidas WHERE proyecto_id=? AND es_subanalisis=1", (pid,)):
        cod = (ap["especificaciones"] or "").splitlines()[0].removeprefix("Código BC3: ")
        ac, _ = d.get_acu_items(conn, ap["id"])
        esperado = r2(data["conceptos"][cod]["precio"])
        calculado_aux = r2(d._pu_desde_items(ac))
        auxrows.append(dict(codigo=cod,precio_original=esperado,precio_recalculado=calculado_aux,
                            precio_guardado=r2(ap["precio_unitario"]),
                            coincide=esperado==calculado_aux==r2(ap["precio_unitario"])))
    write_csv(out/"auxiliares.csv", auxrows)
    meta["auxiliares_coincidentes"] = sum(x["coincide"] for x in auxrows)
    meta["auxiliares_discrepantes"] = sum(not x["coincide"] for x in auxrows)
    # Verificar una modificación real en el núcleo, dentro de SAVEPOINT.
    # Se restaura antes de exportar o cotejar el presupuesto original.
    fila_ci = conn.execute("SELECT p.id FROM partidas p JOIN acu_items ai ON ai.partida_id=p.id JOIN recursos r ON r.id=ai.recurso_id WHERE p.proyecto_id=? AND p.es_subanalisis=0 AND r.unidad='%ci' LIMIT 1", (pid,)).fetchone()
    if fila_ci:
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
    else:
        meta['prueba_recalculo_ci'] = 'No aplicable: no hay líneas %ci dinámicas importadas'
    # Activar exclusivamente los porcentajes del fichero BC3.
    if raiz == "PC1":
        # Datos del documento firmado, contrastar valores exactos en PDF.
        t = pdf.read_text(encoding="utf-8",errors="replace")
        for importe in ("595.908,14","357.544,89","6.912.534,47","1.451.632,24","8.364.166,71"):
            assert importe in t, "No se ha acreditado el pie firmado: "+importe
        for codigo,campo in (("GG","gg"),("UTIL","bi"),("IGV","iva")):
            conn.execute("UPDATE pie_rubros SET pct=? WHERE proyecto_id=? AND codigo=?", (k[campo],pid,codigo))
    conn.execute("UPDATE pie_rubros SET activo=1 WHERE proyecto_id=? AND codigo IN ('GG','UTIL','SUB','IGV')", (pid,))
    conn.execute("UPDATE pie_rubros SET nombre='IVA' WHERE proyecto_id=? AND codigo='IGV'", (pid,))
    meta["pie_fuente"] = "Resumen firmado PDF (GG 10%, BI 6%, IVA 21%)" if raiz=="PC1" else "Porcentajes explícitos de ~K"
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
    meta["diferencia_sin_iva"] = neto-meta["neto_referencia_bc3"]
    meta["diferencia_con_iva"] = r2(total)-bruto_oficial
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
    meta["descomposicion_integral_verificable"] = n_efectivos == len(leaves) and not meta["precios_declarados_sin_desglose_utilizable"]
    meta["mediciones_desglose_integral_conservado"] = meta["mediciones_desglosadas_importadas"] == meta["mediciones_con_desglose_origen"]
    meta["alcance_validacion"] = "Importación nativa BC3, sin modificar precios. El contraste PDF se acredita por separado."
    dump(out / "resumen.json", meta)
    print("RESULTADO FINAL", json.dumps(meta, ensure_ascii=False, default=str))
    errores = []
    for condicion, mensaje in (
        (meta["partidas_discrepantes"] == 0, "partidas con diferencias"),
        (not meta["partidas_extra"], "partidas extra"),
        (meta["capitulos_discrepantes"] == 0, "capítulos con diferencias"),
        (meta["diferencia_pem"] == 0, "PEM distinto del BC3"),
        (meta["diferencia_sin_iva"] == meta["diferencia_con_iva"] == 0, "pie distinto del BC3"),
        (meta["exportaciones_correctas"] == 26 and not meta["exportaciones_fallidas"], "exportaciones"),
        (meta["auxiliares_originales"] == meta["auxiliares_importados"], "faltan auxiliares"),
        (not meta["auxiliares_discrepantes"], "PU de auxiliares"),
        (not meta["auxiliares_enlaces_no_resueltos"], "enlaces auxiliares pendientes"),
        (meta["auxiliares_anidados_importador"]==meta["auxiliares_anidados_enlazados"], "auxiliares anidados no enlazados"),
    ):
        if not condicion:
            errores.append(mensaje)
    meta["errores_economicos_bc3"] = errores
    meta["contraste_pdf_valoradas_completo"] = (not pdfcheck["partidas_por_revisar_en_pdf"]
                                     and pdfcheck["total_oficial_sin_iva_en_pdf"]
                                     and pdfcheck["total_oficial_con_iva_en_pdf"])
    meta["contraste_pdf_completo"] = meta["contraste_pdf_valoradas_completo"] and not pdfcheck["partidas_cero_no_impresas"]
    dump(out / "resumen.json", meta)
    print("RESULTADO FINAL VERIFICADO", json.dumps(meta, ensure_ascii=False, default=str), flush=True)
    if not meta["contraste_pdf_valoradas_completo"]:
        print("::warning::Falta cotejo de partidas valoradas o totales.")
    if pdfcheck["partidas_cero_no_impresas"]:
        print("::notice::Partidas de medición cero presentes solo en el BC3:",pdfcheck["partidas_cero_no_impresas"])
    if not meta["descomposicion_integral_verificable"]:
        print("::warning::Hay partidas sin descomposición utilizable en el original.")
    assert not errores, errores

if __name__ == "__main__":
    main()
