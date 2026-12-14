# SPDX-License-Identifier: GPL-3.0-or-later
"""Estadística descriptiva de ofertas capturadas, sin decidir adjudicaciones."""
from dataclasses import dataclass
from decimal import Decimal
from core.comparar_presupuestos import ComparacionInvalida


@dataclass(frozen=True)
class Estadistica:
    n: int
    minimo: Decimal | None
    maximo: Decimal | None
    media: Decimal | None
    desviacion: Decimal | None


def describir(valores):
    v = tuple(valores)
    if not v:
        return Estadistica(0, None, None, None, None)
    if any(not isinstance(x, Decimal) or not x.is_finite() for x in v):
        raise ComparacionInvalida("Importe estadístico no válido.")
    media = sum(v, Decimal(0))/len(v)
    # Poblacional: se describen las ofertas observadas, no se infiere un mercado.
    desviacion = (sum(((x-media)**2 for x in v), Decimal(0))/len(v)).sqrt()
    return Estadistica(len(v), min(v), max(v), media, desviacion)


def estructura_comparable(archivo):
    if not archivo.ofertas:
        raise ComparacionInvalida("No hay ofertas.")
    primero = archivo.ofertas[0]
    base = {f.base.clave:f.base for f in primero.homogeneizacion.filas}
    ids = set()
    for o in archivo.ofertas:
        if o.proyecto_id in ids or o.proyecto_id == archivo.proyecto_base_id:
            raise ComparacionInvalida("Oferta estadística duplicada.")
        ids.add(o.proyecto_id)
        h = o.homogeneizacion
        c = o.comparacion
        if c.moneda != primero.comparacion.moneda or c.decimales != primero.comparacion.decimales:
            raise ComparacionInvalida("Moneda o precisión no homogénea.")
        if len(h.filas) != len(base) or {f.base.clave:f.base for f in h.filas} != base:
            raise ComparacionInvalida("Las ofertas no comparten las mismas partidas base.")
        if len({f.base.clave for f in h.filas}) != len(h.filas):
            raise ComparacionInvalida("Partidas base duplicadas.")
    return base


def analizar_ofertas(archivo):
    base = estructura_comparable(archivo)
    por_partida = {k:[] for k in base}
    comparables = []
    excluidas = []
    for o in archivo.ofertas:
        h = o.homogeneizacion
        motivos = []
        if h.pendientes:
            motivos.append("Pendientes")
        if h.estimaciones:
            motivos.append("Estimaciones")
        if h.coste_homogeneizado is None and not motivos:
            raise ComparacionInvalida("Cobertura homogeneizada inconsistente.")
        if motivos:
            excluidas.append((o.proyecto_id, ", ".join(motivos)))
        else:
            comparables.append(h.coste_homogeneizado)
        for f in h.filas:
            # Una omisión estimada jamás cuenta como precio ofrecido; un cero
            # expresamente ofertado sí. La equivalencia debe estar confirmada.
            if (f.oferta is not None and f.estado in ("Precio ofertado","Equivalencia confirmada")
                    and f.importe is not None and f.precio_aplicado is not None):
                por_partida[f.base.clave].append((o.proyecto_id,f.importe))
    detalle = []
    for k,b in base.items():
        valores = por_partida[k]
        estad = describir(v for _,v in valores)
        fuentes = tuple(pid for pid,v in valores if v==estad.minimo)
        detalle.append((b,estad,fuentes))
    faltan = sum(s.n==0 for _,s,_ in detalle)
    minimo = (sum((s.minimo for _,s,_ in detalle),Decimal(0))
              if detalle and not faltan else None)
    return dict(series=(
        ("Suma de partidas original",describir(o.comparacion.pem_nuevo for o in archivo.ofertas)),
        ("Total original con pie",describir(o.comparacion.total_nuevo for o in archivo.ofertas)),
        ("Suma homogeneizada sin estimaciones",describir(comparables))),
        excluidas=tuple(excluidas), detalle=tuple(detalle), faltan=faltan, minimo=minimo)


def agregar_excel_estadistico(wb, archivo, res, hom, filas_hom, d):
    from core.excel_comparativos import _hoja,_v,_fila,_f,_ref,_rango
    base = estructura_comparable(archivo)
    est = _hoja(wb,"Estadística ofertas",
        "Desviación típica poblacional. El presupuesto base no es una oferta. "
        "Solo se comparan totales homogeneizados completos sin estimaciones.",
        ["Serie","N.º","Mínimo","Máximo","Media","Desv. típica"])
    minimo = _hoja(wb,"Mínimo teórico",
        "Importe mínimo por partida a medición común, incluso con mediciones negativas. "
        "Excluye omisiones estimadas; vacío si falta cobertura. No es una oferta.",
        ["Código base","Descripción","N.º precios","Mínimo","Máximo","Media","Desv. típica"])
    aux = _hoja(wb,"Precios comparables",
        "Importes a medición común. Solo precios de ofertas identificadas y equivalencias resueltas.",
        ["Código base","Oferta ID","Importe comparable"])
    series = _hoja(wb,"Datos estadísticos","Valores vinculados al resumen; no editar.",
        ["Oferta","Original CD","Original total","Simulado CD","Simulado total","Homog. sin estimaciones"])
    for j,o in enumerate(archivo.ofertas,4):
        _fila(series,j,[o.proyecto_id])
        for col,origen in ((2,"C"),(3,"I"),(4,"E"),(5,"K")):
            ref = _ref(res,origen,j)
            _f(series,j,col,f'IF(ISNUMBER({ref}),{ref},"")',d)
        n,o_,p_ = (_ref(res,k,j) for k in ("N","O","P"))
        _f(series,j,6,f'IF(AND(ISNUMBER({n}),{o_}=0,{p_}=0),{n},"")',d)
    series.sheet_state="hidden"
    def stats(ws,r,rango,col):
        n = ws.cell(r,col).column_letter + str(r)
        _f(ws,r,col,"COUNT("+rango+")",0)
        for offset,func in enumerate(("MIN","MAX","AVERAGE","STDEVP"),1):
            _f(ws,r,col+offset,f'IF({n}=0,"",{func}({rango}))',d)
    for j,(nombre,col) in enumerate((
        ("Suma de partidas original","B"),("Total original con pie","C"),
        ("Suma de partidas simulada","D"),("Total simulado con pie","E"),
        ("Suma homogeneizada sin estimaciones","F")),4):
        _v(est,j,1,nombre)
        stats(est,j,_rango(series,col,4,3+len(archivo.ofertas)),2)
    _v(est,10,1,"Ofertas excluidas del total comparable")
    _f(est,10,2,f"{len(archivo.ofertas)}-B8",0)
    _v(est,11,1,"Partidas sin precio ofertado comparable")
    _v(est,12,1,"Mínimo teórico (sin pie)")
    rr = 4
    for j,(k,b) in enumerate(base.items(),4):
        ident = ("Principal" if b.principal else b.sub)+" / "+b.codigo
        _fila(minimo,j,[ident,b.descripcion])
        ini=rr
        for o in archivo.ofertas:
            hr=filas_hom[o.proyecto_id,k]
            _fila(aux,rr,[ident,o.proyecto_id])
            h,i,k_ = (_ref(hom,col,hr) for col in ("H","I","K"))
            _f(aux,rr,3,f'IF(AND(ISNUMBER({h}),{i}=0,{k_}=0),{h},"")',d)
            rr+=1
        stats(minimo,j,_rango(aux,"C",ini,rr-1),3)
    if base:
        rg=_rango(minimo,"C",4,3+len(base))
        _f(est,11,2,f'COUNTIF({rg},0)',0)
        _f(est,12,2,f'IF(B11=0,SUM({_rango(minimo,"D",4,3+len(base))}),"")',d)
    else:
        _v(est,11,2,0,dec=0)
    est.column_dimensions["A"].width=46
    minimo.column_dimensions["B"].width=40
    aux.column_dimensions["A"].width=28
    return est
