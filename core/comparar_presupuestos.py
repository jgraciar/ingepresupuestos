# SPDX-License-Identifier: GPL-3.0-or-later
"""Comparación de presupuestos existentes, sin escribir en la base de datos.

Emparejamiento conservador por subpresupuesto, código y unidad. Si cambia
la descripción, se muestra la diferencia, pero se exige revisar la identidad
de la unidad de obra. Se admiten correspondencias manuales explícitas entre
partidas no emparejadas, de igual unidad; no se usan heurísticas.
"""
from dataclasses import dataclass
from decimal import Decimal
from core.database import get_db, calcular_totales, get_decimales_ppto, parcial_wysiwyg, _rn
from core.mcp_operaciones import Operaciones, ErrorMCP


class ComparacionInvalida(ValueError):
    pass


def _d(x):
    return Decimal(str(x or 0))


def _norm(s):
    return " ".join((s or "").split()).casefold()


@dataclass(frozen=True)
class PartidaComparada:
    sub: str
    codigo: str
    unidad: str
    descripcion: str
    medicion: Decimal
    precio: Decimal
    importe: Decimal
    principal: bool = True
    capitulos: tuple[tuple[str, str], ...] = ()

    @property
    def clave(self):
        return self.principal, _norm(self.sub), _norm(self.codigo), _norm(self.unidad)


@dataclass(frozen=True)
class Diferencia:
    base: PartidaComparada | None
    nueva: PartidaComparada | None
    estado: str
    importe: Decimal
    efecto_medicion: Decimal | None
    efecto_precio: Decimal | None
    manual: bool = False


@dataclass(frozen=True)
class Comparacion:
    nombre_base: str
    nombre_nuevo: str
    moneda: str
    decimales: int
    filas: tuple[Diferencia, ...]
    pem_base: Decimal
    pem_nuevo: Decimal
    total_base: Decimal
    total_nuevo: Decimal

    @property
    def diferencia(self):
        return self.pem_nuevo - self.pem_base

    @property
    def diferencia_total(self):
        return self.total_nuevo - self.total_base


def _indexar(partidas):
    out = {}
    codigos = set()
    for p in partidas:
        if not p.codigo.strip():
            raise ComparacionInvalida("Existe una partida sin código; identifíquela antes de comparar.")
        codigo = p.clave[:-1]
        if codigo in codigos:
            raise ComparacionInvalida(f"Código ambiguo en el subpresupuesto: {p.sub} / {p.codigo} / {p.unidad}")
        codigos.add(codigo)
        out[p.clave] = p
    return out


def comparar_partidas(base, nueva, decimales, correspondencias=()):
    a, b = _indexar(base), _indexar(nueva)
    # Solo altas/bajas: no se deshacen coincidencias exactas automáticamente.
    # La clave incluye principal/subpresupuesto, código y unidad.
    manuales = {}
    usados = set()
    for par in correspondencias:
        if not isinstance(par, (tuple, list)) or len(par) != 2:
            raise ComparacionInvalida("Correspondencia manual no válida.")
        ka, kb = par
        if not isinstance(ka, tuple) or not isinstance(kb, tuple) or len(ka) != 4 or len(kb) != 4:
            raise ComparacionInvalida("Clave de correspondencia no válida.")
        try:
            valido = ka in a and kb in b and ka not in b and kb not in a and ka not in manuales and kb not in usados
        except TypeError:
            raise ComparacionInvalida("Clave de correspondencia no válida.") from None
        if not valido:
            raise ComparacionInvalida("Correspondencia obsoleta, repetida o en conflicto con una coincidencia exacta.")
        if ka[-1] != kb[-1] or not ka[-1]:
            raise ComparacionInvalida("La correspondencia exige la misma unidad de medida no vacía.")
        manuales[ka] = kb
        usados.add(kb)
    filas = []
    for k in sorted(a.keys() | b.keys()):
        if k in usados:
            continue
        manual = k in manuales
        x, y = a.get(k), b.get(manuales[k] if manual else k)
        if x is None:
            filas.append(Diferencia(None, y, "Alta", y.importe, None, None))
        elif y is None:
            filas.append(Diferencia(x, None, "Baja", -x.importe, None, None))
        else:
            delta = y.importe - x.importe
            if not manual and _norm(x.descripcion) != _norm(y.descripcion):
                filas.append(Diferencia(x, y, "Revisar descripción", delta, None, None))
                continue
            # Puente: cantidad nueva a precio base; residuo monetario exacto.
            intermedio = _d(parcial_wysiwyg(float(y.medicion), float(x.precio), decimales))
            em = intermedio - x.importe
            ep = y.importe - intermedio
            estado = "Sin cambios" if (x.medicion, x.precio, x.importe) == (y.medicion, y.precio, y.importe) else "Modificada"
            filas.append(Diferencia(x, y, "Correspondencia manual" if manual else estado, delta, em, ep, manual))
    return tuple(filas)


def proyectos_visibles(usuario, excluir=None):
    if usuario is None:
        raise ComparacionInvalida("No hay sesión de usuario.")
    conn = get_db()
    try:
        cond, args = Operaciones(usuario)._visible_sql()
        return [dict(r) for r in conn.execute(
            f"SELECT id,nombre,moneda FROM proyectos WHERE {cond} ORDER BY nombre,id", args)
            if r["id"] != excluir]
    finally:
        conn.close()


def _leer(conn, pid, usuario):
    try:
        p = Operaciones(usuario)._proyecto(conn, pid)
    except ErrorMCP as e:
        raise ComparacionInvalida(str(e)) from None
    items, t = calcular_totales(pid, conn)
    nombres = {r["id"]: r["nombre"] or "" for r in conn.execute(
        "SELECT id,nombre FROM sub_presupuestos WHERE proyecto_id=?", (pid,))}
    # Usar títulos reales del proyecto (criterio de calcular_totales),
    # no deducir capítulos de la longitud de los códigos.
    titulos = {}
    for i in items:
        f = i["partida"]
        if not f["es_titulo"]:
            continue
        sid, codigo = f["sub_presupuesto_id"], f["item"] or ""
        clave = (sid, codigo)
        if clave in titulos:
            raise ComparacionInvalida("Título de capítulo duplicado: " + codigo)
        titulos[clave] = f["descripcion"] or ""
    hojas = []
    for i in items:
        f = i["partida"]
        if f["es_titulo"]:
            continue
        sid = f["sub_presupuesto_id"]
        codigo = f["item"] or ""
        partes = codigo.split(".")
        prefijos = [".".join(partes[:n]) for n in range(1, len(partes))]
        capitulos = tuple((k, titulos[(sid,k)]) for k in prefijos if (sid,k) in titulos)
        hojas.append(PartidaComparada(nombres.get(sid, ""), f["item"] or "",
            f["unidad"] or "", f["descripcion"] or "", _d(f["metrado"]),
            _d(f["precio_unitario"]), _d(i["total"]), sid is None, capitulos))
    dec = get_decimales_ppto()
    total = _rn(t["total"], dec)
    pem = _d(_rn(t["cd"], dec))
    if sum((f.importe for f in hojas), Decimal(0)) != pem:
        raise ComparacionInvalida("La suma de partidas no coincide con el coste directo del núcleo.")
    return p, hojas, pem, _d(total)


def comparar_proyectos(pid_base, pid_nuevo, usuario, correspondencias=()):
    if usuario is None or pid_base == pid_nuevo:
        raise ComparacionInvalida("Seleccione dos proyectos distintos en una sesión válida.")
    conn = get_db()
    try:
        conn.execute("BEGIN")
        a, pa, pema, ta = _leer(conn, pid_base, usuario)
        b, pb, pemb, tb = _leer(conn, pid_nuevo, usuario)
        moneda = a.get("moneda") or "Soles"
        if moneda != (b.get("moneda") or "Soles"):
            raise ComparacionInvalida("Los presupuestos tienen monedas diferentes; no se aplica cambio implícito.")
        dec = get_decimales_ppto()
        filas = comparar_partidas(pa, pb, dec, correspondencias)
        if sum((f.importe for f in filas), Decimal(0)) != pemb - pema:
            raise ComparacionInvalida("Las diferencias no reconcilian el presupuesto.")
        return Comparacion(a["nombre"], b["nombre"], moneda, dec, filas, pema, pemb, ta, tb)
    finally:
        conn.close()


@dataclass(frozen=True)
class OfertaComparada:
    proyecto_id: int
    comparacion: Comparacion


@dataclass(frozen=True)
class FilaOfertas:
    referencia: PartidaComparada
    es_base: bool
    diferencias: tuple[Diferencia | None, ...]


@dataclass(frozen=True)
class ComparacionOfertas:
    nombre_base: str
    moneda: str
    decimales: int
    pem_base: Decimal
    total_base: Decimal
    ofertas: tuple[OfertaComparada, ...]
    filas: tuple[FilaOfertas, ...]


def comparar_ofertas(pid_base, proyectos, usuario, correspondencias=None):
    """Una transacción de lectura y una referencia común para todas las ofertas.

    None en una celda significa ausencia de esa partida adicional; una baja
    es una Diferencia explícita con base y sin nueva. Un importe cero con
    partida presente nunca se interpreta como ausencia.
    """
    if usuario is None or type(pid_base) is not int:
        raise ComparacionInvalida("Seleccione un proyecto base en una sesión válida.")
    if not isinstance(proyectos, (tuple, list)) or not 2 <= len(proyectos) <= 20:
        raise ComparacionInvalida("Seleccione entre dos y veinte ofertas.")
    if any(type(n) is not int for n in proyectos) or len(set(proyectos)) != len(proyectos) or pid_base in proyectos:
        raise ComparacionInvalida("Las ofertas deben ser proyectos distintos del presupuesto base.")
    mapas = {} if correspondencias is None else correspondencias
    if not isinstance(mapas, dict) or any(k not in proyectos for k in mapas):
        raise ComparacionInvalida("Existen correspondencias de ofertas no seleccionadas.")
    conn = get_db()
    try:
        conn.execute("BEGIN")
        a, pa, pema, ta = _leer(conn, pid_base, usuario)
        moneda = a.get("moneda") or "Soles"
        dec = get_decimales_ppto()
        base = _indexar(pa)
        matrices = {k: [None] * len(proyectos) for k in base}
        adicionales = {}
        ofertas = []
        for i, pid in enumerate(proyectos):
            b, pb, pemb, tb = _leer(conn, pid, usuario)
            if moneda != (b.get("moneda") or "Soles"):
                raise ComparacionInvalida("Oferta " + b["nombre"] + ": los presupuestos tienen monedas diferentes.")
            filas = comparar_partidas(pa, pb, dec, mapas.get(pid, ()))
            if sum((f.importe for f in filas), Decimal(0)) != pemb - pema:
                raise ComparacionInvalida("Las diferencias no reconcilian el presupuesto de " + b["nombre"] + ".")
            ofertas.append(OfertaComparada(pid, Comparacion(a["nombre"], b["nombre"], moneda, dec, filas, pema, pemb, ta, tb)))
            for f in filas:
                if f.base is not None:
                    matrices[f.base.clave][i] = f
                else:
                    # No equiparar dos adicionales de igual código si difiere
                    # su descripción: se muestran en filas independientes.
                    p = f.nueva
                    clave = (*p.clave, _norm(p.descripcion))
                    if clave not in adicionales:
                        adicionales[clave] = (p, [None] * len(proyectos))
                    adicionales[clave][1][i] = f
        if any(f is None for celdas in matrices.values() for f in celdas):
            raise ComparacionInvalida("La matriz no cubre todas las partidas base.")
        salida = tuple(FilaOfertas(base[k], True, tuple(matrices[k])) for k in sorted(base))
        salida += tuple(FilaOfertas(adicionales[k][0], False, tuple(adicionales[k][1])) for k in sorted(adicionales))
        for i, oferta in enumerate(ofertas):
            diferencias = [r.diferencias[i] for r in salida if r.diferencias[i] is not None]
            if (sum((f.importe for f in diferencias), Decimal(0)) != oferta.comparacion.diferencia
                    or sum((f.nueva.importe for f in diferencias if f.nueva is not None), Decimal(0)) != oferta.comparacion.pem_nuevo):
                raise ComparacionInvalida("No concilian las columnas de la matriz.")
        return ComparacionOfertas(a["nombre"], moneda, dec, pema, ta, tuple(ofertas), salida)
    finally:
        conn.close()


@dataclass(frozen=True)
class AjusteAlcance:
    """Precio de referencia explícito para una partida omitida, o confirmación técnica."""
    clave: tuple
    tipo: str
    referencia: str
    precio: Decimal | None = None


@dataclass(frozen=True)
class FilaHomogeneizada:
    base: PartidaComparada
    oferta: PartidaComparada | None
    precio_aplicado: Decimal | None
    importe: Decimal | None
    estado: str
    referencia: str = ""


@dataclass(frozen=True)
class OfertaHomogeneizada:
    comparacion: Comparacion
    filas: tuple[FilaHomogeneizada, ...]
    subtotal_valorado: Decimal
    base_cubierta: Decimal
    base_pendiente: Decimal
    adicionales: Decimal
    ajustes_medicion: Decimal
    ajustes_omisiones: Decimal
    importe_pendiente_original: Decimal
    pendientes: int
    estimaciones: int

    @property
    def coste_homogeneizado(self):
        return None if self.pendientes else self.subtotal_valorado


def homogeneizar_oferta(comparacion, ajustes=()):
    """Misma medición base; solo coste directo, sin modificar los originales.

    Las bajas sin valoración y las descripciones no verificadas impiden
    obtener un total completo. El precio de una baja es una estimación
    explícita y nunca se presenta como precio ofertado.
    """
    c = comparacion
    por_clave = {f.base.clave: f for f in c.filas if f.base is not None}
    decisiones = {}
    for a in ajustes:
        if not isinstance(a, AjusteAlcance) or not isinstance(a.clave, tuple):
            raise ComparacionInvalida("Ajuste de alcance no válido.")
        if a.clave not in por_clave or a.clave in decisiones:
            raise ComparacionInvalida("Ajuste de alcance obsoleto o duplicado.")
        if not isinstance(a.referencia, str) or not a.referencia.strip():
            raise ComparacionInvalida("Documente la procedencia o equivalencia del ajuste.")
        f = por_clave[a.clave]
        if a.tipo == "estimar_omision":
            if f.estado != "Baja" or not isinstance(a.precio, Decimal) or not a.precio.is_finite() or a.precio < 0:
                raise ComparacionInvalida("Solo se admite un precio estimado no negativo para una partida omitida.")
        elif a.tipo == "confirmar_equivalencia":
            if f.estado != "Revisar descripción" or a.precio is not None:
                raise ComparacionInvalida("Solo se confirma una descripción discrepante, sin alterar su precio.")
        else:
            raise ComparacionInvalida("Tipo de ajuste de alcance no válido.")
        decisiones[a.clave] = a
    filas = []
    subtotal = cubierta = pendiente_base = adicionales = medicion = omisiones = pendiente_original = Decimal(0)
    pendientes = estimaciones = 0
    for f in c.filas:
        if f.base is None:
            adicionales += f.nueva.importe
            continue
        p, q = f.base, f.nueva
        a = decisiones.get(p.clave)
        if q is None and a is None:
            estado = "Omitida sin valorar"
        elif f.estado == "Revisar descripción" and a is None:
            estado = "Equivalencia pendiente"
        elif not p.clave[-1]:
            estado = "Unidad sin identificar"
        else:
            estado = None
        if estado:
            pendientes += 1
            pendiente_base += p.importe
            if q is not None:
                pendiente_original += q.importe
            filas.append(FilaHomogeneizada(p, q, None, None, estado))
            continue
        precio = a.precio if q is None else q.precio
        importe = _d(parcial_wysiwyg(float(p.medicion), float(precio), c.decimales))
        if not importe.is_finite():
            raise ComparacionInvalida("Importe homogeneizado no finito.")
        subtotal += importe
        cubierta += p.importe
        if q is None:
            estimaciones += 1
            omisiones += importe
            estado = "Omisión estimada"
        else:
            medicion += importe - q.importe
            estado = "Equivalencia confirmada" if a else "Precio ofertado"
        filas.append(FilaHomogeneizada(p, q, precio, importe, estado, a.referencia.strip() if a else ""))
    if cubierta + pendiente_base != c.pem_base:
        raise ComparacionInvalida("No concilia la cobertura del presupuesto base.")
    if c.pem_nuevo - adicionales - pendiente_original + medicion + omisiones != subtotal:
        raise ComparacionInvalida("No concilia el puente de homogeneización.")
    return OfertaHomogeneizada(c, tuple(filas), subtotal, cubierta, pendiente_base, adicionales,
        medicion, omisiones, pendiente_original, pendientes, estimaciones)


def homogeneizar_ofertas(comparacion, ajustes=None):
    decisiones = {} if ajustes is None else ajustes
    if not isinstance(decisiones, dict) or set(decisiones) - {o.proyecto_id for o in comparacion.ofertas}:
        raise ComparacionInvalida("Ajustes de ofertas no seleccionadas.")
    return tuple(homogeneizar_oferta(o.comparacion, decisiones.get(o.proyecto_id, ()))
        for o in comparacion.ofertas)


@dataclass(frozen=True)
class CapituloComparado:
    clave: tuple
    nombre: str
    nivel: int
    base: Decimal
    oferta: Decimal
    efecto_medicion: Decimal
    efecto_precio: Decimal
    otras_diferencias: Decimal
    altas: int
    bajas: int
    revisiones: int
    manuales: int
    detalle: tuple[Diferencia, ...]

    @property
    def diferencia(self):
        return self.oferta - self.base

    @property
    def porcentaje(self):
        return None if not self.base else self.diferencia * 100 / self.base


def _ruta_capitulo(p):
    ambito = (p.principal, _norm(p.sub))
    ruta = [(ambito, "Principal" if p.principal else p.sub)]
    if not p.capitulos:
        ruta.append(((*ambito, ("sin_capitulo", "")), "Sin capítulo"))
    else:
        clave = ambito
        for codigo, descripcion in p.capitulos:
            clave = (*clave, ("titulo", _norm(codigo)))
            ruta.append((clave, codigo + " — " + descripcion))
    return ruta


def comparar_capitulos(comparacion, modo="referencia"):
    """Subtotales jerárquicos, a alcance de referencia o por estructura real.

    En referencia, las partidas vinculadas se imputan al capítulo base;
    las altas conservan el capítulo de oferta. En estructura real se
    imputan ambos lados a sus capítulos efectivos. Un traslado entre
    capítulos se muestra como movimiento sin atribuirlo a medición/precio.
    Los padres incluyen sus descendientes; solo se suman raíces.
    """
    if modo not in ("referencia", "original"):
        raise ComparacionInvalida("Modo de comparación por capítulos no válido.")
    datos = {}
    cero = Decimal(0)
    def registrar(ruta, b, n, em, ep, f):
        for clave, nombre in ruta:
            d = datos.setdefault(clave, dict(nombres=[],base=cero,oferta=cero,em=cero,ep=cero,
                otras=cero,altas=0,bajas=0,revisiones=0,manuales=0,detalle=[]))
            if nombre not in d["nombres"]:
                d["nombres"].append(nombre)
            d["base"] += b
            d["oferta"] += n
            d["em"] += em
            d["ep"] += ep
            d["otras"] += n-b-em-ep
            d["altas"] += f.estado == "Alta"
            d["bajas"] += f.estado == "Baja"
            d["revisiones"] += f.estado == "Revisar descripción"
            d["manuales"] += f.manual
            d["detalle"].append(f)
    for f in comparacion.filas:
        a, b = f.base, f.nueva
        ra = _ruta_capitulo(a) if a is not None else []
        rb = _ruta_capitulo(b) if b is not None else []
        x = a.importe if a else cero
        y = b.importe if b else cero
        em = f.efecto_medicion if f.efecto_medicion is not None else cero
        ep = f.efecto_precio if f.efecto_precio is not None else cero
        if modo=="referencia" or not a or not b:
            registrar(ra or rb, x,y,em,ep,f)
        else:
            # Ancestros comunes mantienen el puente; ramas distintas
            # contienen solo su propio lado, sin duplicar la diferencia.
            ma, mb = dict(ra), dict(rb)
            for k in sorted(ma.keys() | mb.keys()):
                if k in ma and k in mb:
                    registrar([(k,ma[k])],x,y,em,ep,f)
                    if mb[k] != ma[k] and mb[k] not in datos[k]["nombres"]:
                        datos[k]["nombres"].append(mb[k])
                elif k in ma:
                    registrar([(k,ma[k])],x,cero,cero,cero,f)
                else:
                    registrar([(k,mb[k])],cero,y,cero,cero,f)
    salida = tuple(CapituloComparado(k," / ".join(d["nombres"]),len(k)-2,d["base"],d["oferta"],
        d["em"],d["ep"],d["otras"],d["altas"],d["bajas"],d["revisiones"],d["manuales"],tuple(d["detalle"]))
        for k,d in sorted(datos.items()))
    raices = [r for r in salida if r.nivel==0]
    if (sum((r.base for r in raices),cero)!=comparacion.pem_base or
            sum((r.oferta for r in raices),cero)!=comparacion.pem_nuevo or
            any(r.efecto_medicion+r.efecto_precio+r.otras_diferencias!=r.diferencia for r in salida)):
        raise ComparacionInvalida("No concilian los subtotales por capítulo.")
    return salida


@dataclass(frozen=True)
class RecursoComparado:
    clave: tuple
    codigo: str
    descripcion: str
    tipo: str
    unidad: str
    cantidad: Decimal | None
    importe: Decimal

    @property
    def coste_unitario_atribuido(self):
        if self.cantidad is None or self.cantidad <= 0:
            return None
        return self.importe / self.cantidad


@dataclass(frozen=True)
class DiferenciaRecurso:
    base: RecursoComparado | None
    oferta: RecursoComparado | None
    diferencia: Decimal
    efecto_cantidad: Decimal | None
    efecto_coste_unitario: Decimal | None
    estado: str


@dataclass(frozen=True)
class ComparacionRecursos:
    nombre_base: str
    nombre_oferta: str
    proyecto_id: int
    moneda: str
    decimales: int
    cd_base: Decimal
    cd_oferta: Decimal
    filas: tuple[DiferenciaRecurso, ...]


def _recursos_proyecto(conn, pid, cd, dec):
    from core.database import get_insumos_proyecto
    datos = {}
    for ins in get_insumos_proyecto(conn, pid):
        codigo = ins.get("codigo") or ""
        descripcion = ins.get("descripcion") or ""
        tipo = ins.get("tipo") or "MAT"
        unidad = ins.get("unidad") or ""
        # Los recursos sin código se identifican solo por su ID de catálogo.
        # Una descripción distinta no se fusiona por mera coincidencia de código.
        identidad = ("codigo", _norm(codigo)) if codigo.strip() else ("id", str(ins["recurso_id"]))
        clave = (tipo, _norm(unidad), identidad, _norm(descripcion))
        q = None if not unidad.strip() or unidad.strip().startswith("%") else _d(ins["cantidad_total"])
        imp = _d(ins["parcial_total"])
        if clave in datos:
            anterior = datos[clave]
            q = anterior.cantidad + q if q is not None and anterior.cantidad is not None else None
            imp += anterior.importe
        datos[clave] = RecursoComparado(clave,codigo,descripcion,tipo,unidad,q,imp)
    # El informe de insumos del núcleo no atribuye importes a partidas
    # sin ACU útil. También puede usar una precisión monetaria distinta.
    residuo = cd - sum((r.importe for r in datos.values()), Decimal(0))
    if residuo:
        clave = ("SIN_DESGLOSE", "", ("residuo", ""), "")
        datos[clave] = RecursoComparado(clave,"","Coste no desglosado / ajuste de redondeo",
            "SIN_DESGLOSE","",None,residuo)
    return datos


def _comparar_recursos(a,b,dec):
    from decimal import ROUND_HALF_UP
    filas = []
    cero = Decimal(0)
    quantum = Decimal(10) ** -dec
    for k in sorted(a.keys() | b.keys()):
        x,y = a.get(k),b.get(k)
        delta = (y.importe if y else cero) - (x.importe if x else cero)
        ec = ep = None
        if k[0]=="SIN_DESGLOSE":
            estado = "Sin desglose"
        elif not x:
            estado = "Alta"
        elif not y:
            estado = "Baja"
        else:
            estado = "Sin cambios" if (x.cantidad,x.importe)==(y.cantidad,y.importe) else "Modificado"
            p0,p1 = x.coste_unitario_atribuido,y.coste_unitario_atribuido
            if p0 is not None and p1 is not None:
                intermedio = (y.cantidad*p0).quantize(quantum,rounding=ROUND_HALF_UP)
                ec = intermedio-x.importe
                ep = y.importe-intermedio
        filas.append(DiferenciaRecurso(x,y,delta,ec,ep,estado))
    return tuple(filas)


def comparar_recursos_proyectos(pid_base, proyectos, usuario):
    """Comparación del reparto de CD por recursos del núcleo, no precio de compra.

    Lee nuevamente los proyectos en una única transacción. No supone
    equivalencia de descripciones distintas ni suma porcentajes como cantidades.
    """
    if usuario is None or type(pid_base) is not int:
        raise ComparacionInvalida("Seleccione un proyecto base en una sesión válida.")
    if not isinstance(proyectos,(list,tuple)) or not 1<=len(proyectos)<=20:
        raise ComparacionInvalida("Seleccione entre una y veinte ofertas.")
    if any(type(n) is not int for n in proyectos) or len(set(proyectos))!=len(proyectos) or pid_base in proyectos:
        raise ComparacionInvalida("Seleccione proyectos distintos del presupuesto base.")
    conn = get_db()
    try:
        conn.execute("BEGIN")
        a,_,cd0,_ = _leer(conn,pid_base,usuario)
        moneda = a.get("moneda") or "Soles"
        dec = get_decimales_ppto()
        base = _recursos_proyecto(conn,pid_base,cd0,dec)
        salida = []
        for pid in proyectos:
            b,_,cd1,_ = _leer(conn,pid,usuario)
            if moneda != (b.get("moneda") or "Soles"):
                raise ComparacionInvalida("Los presupuestos tienen monedas diferentes.")
            oferta = _recursos_proyecto(conn,pid,cd1,dec)
            filas = _comparar_recursos(base,oferta,dec)
            if sum((f.diferencia for f in filas),Decimal(0))!=cd1-cd0:
                raise ComparacionInvalida("No concilian las diferencias por recurso.")
            salida.append(ComparacionRecursos(a["nombre"],b["nombre"],pid,moneda,dec,cd0,cd1,filas))
        return tuple(salida)
    finally:
        conn.close()


@dataclass(frozen=True)
class LineaDescompuesto:
    clave: tuple
    codigo: str
    descripcion: str
    tipo: str
    unidad: str
    cuadrilla: Decimal
    cantidad_neta: Decimal
    cantidad_efectiva: Decimal
    desperdicio: Decimal
    precio: Decimal
    parcial: Decimal
    subpartida: bool
    cantidad_bruta: Decimal | None = None
    orden: int | None = None


@dataclass(frozen=True)
class Descompuesto:
    partida: PartidaComparada
    rendimiento: Decimal
    lineas: tuple[LineaDescompuesto, ...]
    suma_analisis: Decimal
    diferencia_pu: Decimal


@dataclass(frozen=True)
class DiferenciaLineaDescompuesto:
    base: tuple[LineaDescompuesto, ...]
    oferta: tuple[LineaDescompuesto, ...]
    diferencia: Decimal
    efecto_consumo: Decimal | None
    efecto_precio: Decimal | None
    estado: str


@dataclass(frozen=True)
class DiferenciaDescompuesto:
    base: Descompuesto | None
    oferta: Descompuesto | None
    estado_partida: str
    lineas: tuple[DiferenciaLineaDescompuesto, ...]
    diferencia_pu: Decimal | None
    diferencia_analisis: Decimal | None
    diferencia_residuo: Decimal | None


@dataclass(frozen=True)
class ComparacionDescompuestos:
    nombre_base: str
    nombre_oferta: str
    proyecto_id: int
    moneda: str
    decimales: int
    filas: tuple[DiferenciaDescompuesto, ...]


def _descompuestos_proyecto(conn, pid, partidas):
    from core.database import get_acu_items
    index = _indexar(partidas)
    salida = {}
    consulta = """SELECT p.id,p.item,p.unidad,p.rendimiento,p.sub_presupuesto_id,
                         s.nombre AS sub_nombre
                  FROM partidas_ppto p LEFT JOIN sub_presupuestos s ON s.id=p.sub_presupuesto_id
                  WHERE p.proyecto_id=? AND p.es_titulo=0"""
    for meta in conn.execute(consulta,(pid,)):
        clave = (meta["sub_presupuesto_id"] is None, _norm(meta["sub_nombre"]),
                 _norm(meta["item"]),_norm(meta["unidad"]))
        if clave not in index or clave in salida:
            raise ComparacionInvalida("No se identifica unívocamente la partida de su descompuesto.")
        partida = index[clave]
        items,_ = get_acu_items(conn,meta["id"])
        cantidades = {r["id"]:_d(r["cantidad"]) for r in conn.execute(
            "SELECT id,cantidad FROM acu_items WHERE partida_id=?",(meta["id"],))}
        lineas = []
        for it in items:
            codigo = it.get("codigo") or ""
            descripcion = it.get("descripcion") or ""
            unidad = it.get("unidad") or ""
            tipo = it.get("tipo") or "MAT"
            sub = bool(it.get("sub_partida_id"))
            # Una subpartida se muestra como línea de ACU, sin sumar también
            # sus hojas. Los códigos sin identificar se emparejan por ID.
            identidad = ("codigo",_norm(codigo)) if codigo.strip() else (
                "id",str(it["sub_partida_id"] if sub else it["recurso_id"]))
            k = (sub,tipo,_norm(unidad),identidad,_norm(descripcion))
            lineas.append(LineaDescompuesto(k,codigo,descripcion,tipo,unidad,
                _d(it["cuadrilla"]),_d(it["cantidad_neta"]),_d(it["cantidad"]),
                _d(it["desperdicio"]),_d(it["precio"]),_d(it["parcial"]),sub,
                cantidades.get(it["id"]),int(it["id"])))
        suma = sum((x.parcial for x in lineas),Decimal(0))
        salida[clave] = Descompuesto(partida,_d(meta["rendimiento"]),tuple(lineas),
                                    suma,partida.precio-suma)
    if set(salida)!=set(index):
        raise ComparacionInvalida("Faltan descompuestos de partidas del presupuesto.")
    return salida


def _comparar_lineas_descompuesto(a,b,dec):
    from decimal import ROUND_HALF_UP
    grupos = []
    for lineas in (a,b):
        g = {}
        for x in lineas:
            g.setdefault(x.clave,[]).append(x)
        grupos.append(g)
    filas = []
    cero = Decimal(0)
    quantum = Decimal(10)**-dec
    for k in sorted(grupos[0].keys() | grupos[1].keys()):
        x,y = (tuple(g.get(k,())) for g in grupos)
        v0,v1 = (sum((l.parcial for l in ls),cero) for ls in (x,y))
        ec = ep = None
        if not x:
            estado = "Alta"
        elif not y:
            estado = "Baja"
        elif len(x)!=1 or len(y)!=1:
            estado = "Varias líneas; revisar"
        else:
            from dataclasses import replace
            estado = "Sin cambios" if replace(x[0],orden=None)==replace(y[0],orden=None) else "Modificada"
            if x[0].unidad.strip() and not x[0].unidad.strip().startswith("%"):
                intermedio = (y[0].cantidad_efectiva*x[0].precio).quantize(quantum,rounding=ROUND_HALF_UP)
                ec = intermedio-v0
                ep = v1-intermedio
        filas.append(DiferenciaLineaDescompuesto(x,y,v1-v0,ec,ep,estado))
    return tuple(filas)


def _comparar_descompuesto(f,a,b,dec):
    x = a[f.base.clave] if f.base else None
    y = b[f.nueva.clave] if f.nueva else None
    # Los análisis de partidas no equivalentes permanecen visibles pero
    # no se atribuyen diferencias de precio unitario ni efectos por recurso.
    comparable = bool(x and y and f.estado!="Revisar descripción" and f.base.clave[-1])
    if not comparable:
        return DiferenciaDescompuesto(x,y,f.estado,(),None,None,None)
    filas = _comparar_lineas_descompuesto(x.lineas,y.lineas,dec)
    da = y.suma_analisis-x.suma_analisis
    dr = y.diferencia_pu-x.diferencia_pu
    dp = y.partida.precio-x.partida.precio
    if sum((r.diferencia for r in filas),Decimal(0))!=da or da+dr!=dp:
        raise ComparacionInvalida("No concilia la diferencia del precio descompuesto.")
    return DiferenciaDescompuesto(x,y,f.estado,filas,dp,da,dr)


def comparar_descompuestos_proyectos(pid_base, proyectos, usuario, correspondencias=None):
    """ACU directo por unidad de obra, sin modificar los presupuestos."""
    if usuario is None or type(pid_base) is not int:
        raise ComparacionInvalida("Seleccione un proyecto base en una sesión válida.")
    if not isinstance(proyectos,(list,tuple)) or not 1<=len(proyectos)<=20:
        raise ComparacionInvalida("Seleccione entre una y veinte ofertas.")
    if any(type(n) is not int for n in proyectos) or len(set(proyectos))!=len(proyectos) or pid_base in proyectos:
        raise ComparacionInvalida("Seleccione proyectos distintos del presupuesto base.")
    mapas = {} if correspondencias is None else correspondencias
    if not isinstance(mapas,dict) or set(mapas)-set(proyectos):
        raise ComparacionInvalida("Correspondencias de ofertas no seleccionadas.")
    conn = get_db()
    try:
        conn.execute("BEGIN")
        p,pa,_,_ = _leer(conn,pid_base,usuario)
        moneda = p.get("moneda") or "Soles"
        dec = get_decimales_ppto()
        a = _descompuestos_proyecto(conn,pid_base,pa)
        salida = []
        for pid in proyectos:
            q,pb,_,_ = _leer(conn,pid,usuario)
            if moneda != (q.get("moneda") or "Soles"):
                raise ComparacionInvalida("Los presupuestos tienen monedas diferentes.")
            b = _descompuestos_proyecto(conn,pid,pb)
            filas = comparar_partidas(pa,pb,dec,mapas.get(pid,()))
            salida.append(ComparacionDescompuestos(p["nombre"],q["nombre"],pid,moneda,dec,
                tuple(_comparar_descompuesto(f,a,b,dec) for f in filas)))
        return tuple(salida)
    finally:
        conn.close()


@dataclass(frozen=True)
class OfertaArchivada:
    proyecto_id: int
    comparacion: Comparacion
    ajustes: tuple[AjusteAlcance, ...]
    homogeneizacion: OfertaHomogeneizada
    capitulos_referencia: tuple[CapituloComparado, ...]
    capitulos_originales: tuple[CapituloComparado, ...]
    recursos: ComparacionRecursos
    descompuestos: ComparacionDescompuestos
    pie_base: tuple | None = None
    pie_oferta: tuple | None = None
    decimales_medicion: int = 2
    decimales_acu: tuple = (("MO",4),("MAT",4),("EQ",4),("SC",4))
    jornada_base: Decimal | None = None
    jornada_oferta: Decimal | None = None


@dataclass(frozen=True)
class ComparacionArchivada:
    id: int
    proyecto_base_id: int
    nombre: str
    version: int
    creada_utc: str
    ofertas: tuple[OfertaArchivada, ...]


def _tipos_archivo():
    return {t.__name__:t for t in (PartidaComparada,Diferencia,Comparacion,
        AjusteAlcance,FilaHomogeneizada,OfertaHomogeneizada,CapituloComparado,
        RecursoComparado,DiferenciaRecurso,ComparacionRecursos,LineaDescompuesto,
        Descompuesto,DiferenciaLineaDescompuesto,DiferenciaDescompuesto,
        ComparacionDescompuestos,OfertaArchivada)}


def _codificar_archivo(x):
    from dataclasses import fields
    if isinstance(x,Decimal):
        if not x.is_finite():
            raise ComparacionInvalida("Decimal no finito en la comparación.")
        return {"decimal":str(x)}
    if type(x).__name__ in _tipos_archivo() and type(x) is _tipos_archivo()[type(x).__name__]:
        return {"tipo":type(x).__name__,"campos":{f.name:_codificar_archivo(getattr(x,f.name)) for f in fields(x)}}
    if isinstance(x,tuple):
        return [_codificar_archivo(y) for y in x]
    if x is None or type(x) in (str,int,bool):
        return x
    raise ComparacionInvalida("Tipo de dato no admitido en la instantánea.")


def _decodificar_archivo(x):
    from dataclasses import fields
    if isinstance(x,list):
        return tuple(_decodificar_archivo(y) for y in x)
    if isinstance(x,dict):
        if set(x)=={"decimal"} and isinstance(x["decimal"],str):
            d = Decimal(x["decimal"])
            if d.is_finite():
                return d
        if set(x)=={"tipo","campos"} and isinstance(x["tipo"],str) and isinstance(x["campos"],dict):
            t = _tipos_archivo().get(x["tipo"])
            if t:
                from dataclasses import MISSING
                presentes = set(x["campos"])
                permitidos = {f.name for f in fields(t)}
                requeridos = {f.name for f in fields(t) if f.default is MISSING and f.default_factory is MISSING}
                if requeridos <= presentes <= permitidos:
                    return t(**{k:_decodificar_archivo(v) for k,v in x["campos"].items()})
        raise ComparacionInvalida("Formato de instantánea no reconocido.")
    if x is None or type(x) in (str,int,bool):
        return x
    raise ComparacionInvalida("Dato histórico no válido.")


def _usuario_archivo(usuario, escritura=False):
    if usuario is None or type(getattr(usuario,"id",None)) is not int:
        raise ComparacionInvalida("Se requiere una sesión identificada.")
    if escritura and usuario.es_invitado:
        raise ComparacionInvalida("La sesión de invitado no puede guardar versiones.")


def _autorizar_proyectos_archivo(conn,usuario,ids):
    for pid in ids:
        try:
            Operaciones(usuario)._proyecto(conn,pid)
        except ErrorMCP:
            raise ComparacionInvalida("No tiene acceso actual a todos los proyectos de esta versión.") from None


def guardar_comparacion_archivada(pid_base, proyectos, usuario, nombre, comparaciones, ajustes=None):
    return _capturar_comparacion(pid_base,proyectos,usuario,nombre,comparaciones,ajustes,archivar=True)


def capturar_comparacion_vigente(pid_base, proyectos, usuario, comparaciones, ajustes=None):
    """Instantánea coherente para exportar, sin crear una versión ni escribir."""
    return _capturar_comparacion(pid_base,proyectos,usuario,"Comparación vigente",comparaciones,ajustes,archivar=False)


def _capturar_pie_simulacion(conn,pid,proyecto,cd,total):
    from core.pie import pie_efectivo
    from core.paises import impuesto
    lineas,resultado = pie_efectivo(conn,pid,float(cd),proyecto)
    if _d(resultado)!=total:
        raise ComparacionInvalida("El pie no concilia con el total capturado.")
    # El pie simple omite líneas de importe cero; conservar sus parámetros
    # para que sigan disponibles cuando cambie el coste directo.
    if not conn.execute("SELECT 1 FROM pie_rubros WHERE proyecto_id=? LIMIT 1",(pid,)).fetchone():
        return (("pct_cd","GG","Gastos generales",_d(proyecto.get("gf_pct")),Decimal(0)),
                ("pct_cd","UTIL","Beneficio / utilidad",_d(proyecto.get("utilidad_pct")),Decimal(0)),
                ("subtotal","SUB","Subtotal",Decimal(0),Decimal(0)),
                ("pct_sub","IGV",impuesto()[0],_d(proyecto.get("igv_pct")),Decimal(0)))
    salida = []
    for l in lineas:
        tipo = l["tipo"]
        if tipo not in ("pct_cd","pct_sub","pct_util","subtotal"):
            tipo = "fijo" if l["has_items"] else "pct_cd"
        salida.append((tipo,l["codigo"],l["nombre"],_d(l["pct"]),_d(l["valor"]) if tipo=="fijo" else Decimal(0)))
    return tuple(salida)


def _capturar_comparacion(pid_base, proyectos, usuario, nombre, comparaciones, ajustes, *, archivar):
    """Crea una versión privada con todos los resultados en una sola transacción.

    Las comparaciones visibles deben coincidir con una lectura nueva; si
    cambió el presupuesto, se exige actualizar antes de archivar. Los
    informes históricos no vuelven a calcular importes ni leen recursos vivos.
    """
    import json,hashlib
    from datetime import datetime,timezone
    _usuario_archivo(usuario,archivar)
    if not isinstance(nombre,str) or not nombre.strip() or len(nombre.strip())>160:
        raise ComparacionInvalida("Indique un nombre de serie entre 1 y 160 caracteres.")
    nombre = nombre.strip()
    if type(pid_base) is not int or not isinstance(proyectos,(tuple,list)) or not 1<=len(proyectos)<=20:
        raise ComparacionInvalida("Selección de proyectos no válida.")
    if any(type(n) is not int for n in proyectos) or len(set(proyectos))!=len(proyectos) or pid_base in proyectos:
        raise ComparacionInvalida("Los proyectos deben ser distintos.")
    if not isinstance(comparaciones,(tuple,list)) or len(comparaciones)!=len(proyectos):
        raise ComparacionInvalida("Faltan resultados visibles de las ofertas.")
    mapas = {} if ajustes is None else ajustes
    if not isinstance(mapas,dict) or set(mapas)-set(proyectos):
        raise ComparacionInvalida("Ajustes de ofertas no seleccionadas.")
    conn = get_db()
    try:
        conn.execute("BEGIN IMMEDIATE" if archivar else "BEGIN")
        p,pa,cd0,t0 = _leer(conn,pid_base,usuario)
        moneda = p.get("moneda") or "Soles"
        dec = get_decimales_ppto()
        r0 = _recursos_proyecto(conn,pid_base,cd0,dec)
        d0 = _descompuestos_proyecto(conn,pid_base,pa)
        from core.database import get_decimales_metrado, get_decimales_cant_acu
        pie0 = _capturar_pie_simulacion(conn,pid_base,p,cd0,t0)
        dm = get_decimales_metrado()
        da = tuple((tipo,get_decimales_cant_acu(tipo)) for tipo in ("MO","MAT","EQ","SC"))
        ofertas = []
        for pid,visible in zip(proyectos,comparaciones):
            if not isinstance(visible,Comparacion):
                raise ComparacionInvalida("Comparación visible no válida.")
            q,pb,cd1,t1 = _leer(conn,pid,usuario)
            if moneda != (q.get("moneda") or "Soles"):
                raise ComparacionInvalida("Los presupuestos tienen monedas diferentes.")
            vinculos = tuple((f.base.clave,f.nueva.clave) for f in visible.filas if f.manual)
            filas = comparar_partidas(pa,pb,dec,vinculos)
            actual = Comparacion(p["nombre"],q["nombre"],moneda,dec,filas,cd0,cd1,t0,t1)
            if actual!=visible:
                raise ComparacionInvalida("Los presupuestos o la configuración han cambiado. Actualice la comparación.")
            decisiones = tuple(mapas.get(pid,()))
            hom = homogeneizar_oferta(actual,decisiones)
            r1 = _recursos_proyecto(conn,pid,cd1,dec)
            rec = ComparacionRecursos(p["nombre"],q["nombre"],pid,moneda,dec,cd0,cd1,
                                       _comparar_recursos(r0,r1,dec))
            d1 = _descompuestos_proyecto(conn,pid,pb)
            des = ComparacionDescompuestos(p["nombre"],q["nombre"],pid,moneda,dec,
                    tuple(_comparar_descompuesto(f,d0,d1,dec) for f in filas))
            ofertas.append(OfertaArchivada(pid,actual,decisiones,hom,
                comparar_capitulos(actual),comparar_capitulos(actual,"original"),rec,des,
                pie0,_capturar_pie_simulacion(conn,pid,q,cd1,t1),dm,da,
                _d(p.get("jornada_laboral") or 8),_d(q.get("jornada_laboral") or 8)))
        fecha = datetime.now(timezone.utc).isoformat(timespec="seconds")
        if not archivar:
            return ComparacionArchivada(0,pid_base,nombre,0,fecha,tuple(ofertas))
        version = conn.execute("""SELECT COALESCE(MAX(version),0)+1 FROM comparaciones_archivadas
            WHERE propietario_id=? AND proyecto_base_id=? AND nombre=?""",(usuario.id,pid_base,nombre)).fetchone()[0]
        contenido = json.dumps({"esquema":1,"propietario_id":usuario.id,"proyecto_base_id":pid_base,
            "nombre":nombre,"version":version,"creada_utc":fecha,"ofertas":_codificar_archivo(tuple(ofertas))},
            ensure_ascii=False,sort_keys=True,separators=(",",":"),allow_nan=False)
        huella = hashlib.sha256(contenido.encode("utf-8")).hexdigest()
        cur = conn.execute("""INSERT INTO comparaciones_archivadas
            (propietario_id,proyecto_base_id,nombre,version,creada_utc,contenido,huella)
            VALUES (?,?,?,?,?,?,?)""",(usuario.id,pid_base,nombre,version,fecha,contenido,huella))
        identificador = cur.lastrowid
        conn.commit()
        return ComparacionArchivada(identificador,pid_base,nombre,version,fecha,tuple(ofertas))
    finally:
        conn.close()


def _leer_archivo_comparacion(conn, fila, usuario):
    import json,hashlib
    from decimal import InvalidOperation
    try:
        contenido = fila["contenido"]
        if hashlib.sha256(contenido.encode("utf-8")).hexdigest()!=fila["huella"]:
            raise ValueError()
        d = json.loads(contenido)
        if d["esquema"]!=1 or any(d[k]!=fila[k] for k in
            ("propietario_id","proyecto_base_id","nombre","version","creada_utc")):
            raise ValueError()
        ofertas = _decodificar_archivo(d["ofertas"])
        if not isinstance(ofertas,tuple) or not 1<=len(ofertas)<=20 or not all(isinstance(o,OfertaArchivada) for o in ofertas):
            raise ValueError()
        ids = [o.proyecto_id for o in ofertas]
        if any(type(n) is not int for n in ids) or len(set(ids))!=len(ids) or fila["proyecto_base_id"] in ids:
            raise ValueError()
    except (ValueError,TypeError,KeyError,AttributeError,InvalidOperation,RecursionError) as e:
        raise ComparacionInvalida("Versión histórica dañada o de formato no admitido.") from e
    _autorizar_proyectos_archivo(conn,usuario,[fila["proyecto_base_id"],*ids])
    return ComparacionArchivada(fila["id"],fila["proyecto_base_id"],fila["nombre"],fila["version"],fila["creada_utc"],ofertas)


def listar_comparaciones_archivadas(pid_base,usuario):
    _usuario_archivo(usuario)
    conn = get_db()
    try:
        _autorizar_proyectos_archivo(conn,usuario,[pid_base])
        return tuple(dict(r) for r in conn.execute("""SELECT id,nombre,version,creada_utc
            FROM comparaciones_archivadas WHERE propietario_id=? AND proyecto_base_id=?
            ORDER BY creada_utc DESC,id DESC""",(usuario.id,pid_base)))
    finally:
        conn.close()


def recuperar_comparacion_archivada(identificador,usuario):
    _usuario_archivo(usuario)
    conn = get_db()
    try:
        conn.execute("BEGIN")
        fila = conn.execute("SELECT * FROM comparaciones_archivadas WHERE id=? AND propietario_id=?",
                            (identificador,usuario.id)).fetchone()
        if fila is None:
            raise ComparacionInvalida("Versión histórica no disponible para esta sesión.")
        return _leer_archivo_comparacion(conn,fila,usuario)
    finally:
        conn.close()
