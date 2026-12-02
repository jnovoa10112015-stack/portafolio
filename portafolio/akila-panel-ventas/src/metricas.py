"""Indicadores del tablero. Funciones puras sobre el DataFrame ya validado."""
from __future__ import annotations

import pandas as pd


def _trim(serie: pd.Series) -> pd.Series:
    """Trimestre legible: T3 2026."""
    p = serie.dt.to_period("Q")
    return ("T" + p.dt.quarter.astype(str) + " " + p.dt.year.astype(str)).astype("string")


def _n(v: float, dec: int = 0) -> str:
    """Número en formato colombiano (punto de miles, coma decimal)."""
    txt = f"{v:,.{dec}f}"
    return txt.replace(",", "X").replace(".", ",").replace("X", ".")


def _mill(v: float) -> str:
    return f"$ {_n(v / 1e6)} millones"


# ----------------------------------------------------------------------------------
# Los cinco apartados que pide dirección
# ----------------------------------------------------------------------------------
def vendidos(df: pd.DataFrame) -> pd.DataFrame:
    return df[df["estado"] == "Vendido"]


def disponibles(df: pd.DataFrame) -> pd.DataFrame:
    return df[df["estado"] == "Disponible"]


def total_vendidos(df: pd.DataFrame) -> int:
    return int(len(vendidos(df)))


def total_disponibles(df: pd.DataFrame) -> int:
    return int(len(disponibles(df)))


def valor_vendido(df: pd.DataFrame) -> float:
    return float(vendidos(df)["precio_cop"].sum())


def valor_disponible(df: pd.DataFrame) -> float:
    return float(disponibles(df)["precio_cop"].sum())


def variedad_producto(df: pd.DataFrame) -> int:
    return int(df["tipo_apartamento"].nunique())


def ventas_por_semana(df: pd.DataFrame) -> pd.DataFrame:
    """Una fila por semana (lunes), con unidades y valor. Semanas sin ventas aparecen en cero."""
    v = vendidos(df).dropna(subset=["semana_venta"])
    if v.empty:
        return pd.DataFrame(columns=["semana", "unidades", "valor_cop", "acumulado"])
    g = v.groupby("semana_venta").agg(unidades=("id", "count"), valor_cop=("precio_cop", "sum"))
    idx = pd.date_range(g.index.min(), g.index.max(), freq="W-MON")
    g = g.reindex(idx, fill_value=0)
    g.index.name = "semana"
    g["acumulado"] = g["unidades"].cumsum()
    return g.reset_index()


def tipos_vendidos(df: pd.DataFrame) -> pd.DataFrame:
    """Tabla por tipo: vendidos, % sobre ventas, disponibles, % del tipo ya vendido, valor."""
    total = total_vendidos(df)
    g = df.groupby("tipo_apartamento", observed=True).agg(
        vendidos=("estado", lambda s: int((s == "Vendido").sum())),
        disponibles=("estado", lambda s: int((s == "Disponible").sum())),
        valor_vendido_cop=("precio_cop", lambda s: float(s[df.loc[s.index, "estado"] == "Vendido"].sum())),
    ).reset_index()
    g["pct_sobre_ventas"] = (g["vendidos"] / total * 100).round(1) if total else 0.0
    g["total_tipo"] = g["vendidos"] + g["disponibles"]
    g["pct_tipo_vendido"] = (g["vendidos"] / g["total_tipo"] * 100).round(1)
    return g.sort_values("vendidos", ascending=False).reset_index(drop=True)


# ----------------------------------------------------------------------------------
# Lo que dirección debería mirar
# ----------------------------------------------------------------------------------
def ritmo_de_venta(df: pd.DataFrame, corte: pd.Timestamp, semanas_recientes: int = 4, semanas_base: int = 12) -> dict:
    """Unidades/semana en las últimas N semanas vs las N anteriores."""
    v = vendidos(df).dropna(subset=["fecha_venta"])
    fin_rec = corte
    ini_rec = corte - pd.Timedelta(weeks=semanas_recientes)
    ini_base = ini_rec - pd.Timedelta(weeks=semanas_base)
    rec = v[(v["fecha_venta"] > ini_rec) & (v["fecha_venta"] <= fin_rec)]
    base = v[(v["fecha_venta"] > ini_base) & (v["fecha_venta"] <= ini_rec)]
    r_rec = len(rec) / semanas_recientes
    r_base = len(base) / semanas_base if semanas_base else 0
    semanas_totales = max(((v["fecha_venta"].max() - v["fecha_venta"].min()).days / 7), 1) if not v.empty else 1
    return {
        "reciente": r_rec,
        "base": r_base,
        "historico": len(v) / semanas_totales,
        "variacion_pct": ((r_rec - r_base) / r_base * 100) if r_base else None,
        "unidades_recientes": len(rec),
    }


def inventario_por_tipo(df: pd.DataFrame, corte: pd.Timestamp, ventana_semanas: int = 13) -> pd.DataFrame:
    """Por tipo: disponibles, ventas de los últimos 3 meses (13 semanas), rotación de inventario en meses
    (definición Camacol: oferta / promedio mensual de ventas de los últimos 3 cortes), y una clasificación relativa."""
    ini = corte - pd.Timedelta(weeks=ventana_semanas)
    v = vendidos(df).dropna(subset=["fecha_venta"])
    filas = []
    for tipo, grupo in df.groupby("tipo_apartamento", observed=True):
        disp = int((grupo["estado"] == "Disponible").sum())
        vend = int((grupo["estado"] == "Vendido").sum())
        vt = v[v["tipo_apartamento"] == tipo]
        recientes = int((vt["fecha_venta"] > ini).sum())
        ritmo_mes = recientes / (ventana_semanas / 4.345)  # unidades por mes
        meses = (disp / ritmo_mes) if ritmo_mes > 0 else None
        ultima = vt["fecha_venta"].max()
        sem_sin_venta = ((corte - ultima).days / 7) if pd.notna(ultima) else None
        pct_vendido = vend / (vend + disp) * 100 if (vend + disp) else 0
        pm2_v = vt["precio_m2"].mean() if not vt.empty else None
        pm2_d = grupo.loc[grupo["estado"] == "Disponible", "precio_m2"].mean() if disp else None
        filas.append({
            "tipo": str(tipo), "vendidos": vend, "disponibles": disp, "pct_vendido": round(pct_vendido, 1),
            "ventas_3_meses": recientes, "ritmo_mensual": round(ritmo_mes, 2),
            "meses_inventario": round(meses, 1) if meses is not None else None,
            "semanas_sin_venta": round(sem_sin_venta, 1) if sem_sin_venta is not None else None,
            "precio_m2_vendido": pm2_v, "precio_m2_disponible": pm2_d,
            "brecha_precio_m2_pct": ((pm2_d / pm2_v - 1) * 100) if (pm2_v and pm2_d) else None,
        })
    t = pd.DataFrame(filas)
    if t.empty:
        return t

    con_inv = t.dropna(subset=["meses_inventario"])
    mejor = con_inv["meses_inventario"].idxmin() if len(con_inv) >= 2 else None
    peor = con_inv["meses_inventario"].idxmax() if len(con_inv) >= 2 else None

    def clasificar(r):
        if r["disponibles"] == 0:
            return "Agotado"
        if r["ventas_3_meses"] == 0 or (r["meses_inventario"] or 99) > 12:
            return "Atascado"
        if r.name == mejor:
            return "Mejor rotación"
        if r.name == peor:
            return "Más lento"
        return "Normal"

    t["lectura"] = t.apply(clasificar, axis=1)
    return t.sort_values("meses_inventario", na_position="last").reset_index(drop=True)


def mezcla_pago(df: pd.DataFrame) -> pd.DataFrame:
    v = vendidos(df)
    g = v.groupby("forma_pago", observed=True).agg(unidades=("id", "count"), valor_cop=("precio_cop", "sum")).reset_index()
    g["pct_unidades"] = (g["unidades"] / g["unidades"].sum() * 100).round(1)
    return g


def caja_por_trimestre(df: pd.DataFrame) -> pd.DataFrame:
    """Supuesto: la parte de contado se recibe en el trimestre de la venta; la parte a crédito,
    el banco la desembolsa en el trimestre de entrega. Es una aproximación para dirección, no contabilidad."""
    v = vendidos(df).copy()
    contado = v.dropna(subset=["fecha_venta"]).assign(trimestre=lambda d: _trim(d["fecha_venta"]), orden=lambda d: d["fecha_venta"].dt.to_period("Q").astype(str))
    credito = v.dropna(subset=["fecha_entrega"]).assign(trimestre=lambda d: _trim(d["fecha_entrega"]), orden=lambda d: d["fecha_entrega"].dt.to_period("Q").astype(str))
    c1 = contado.groupby(["orden", "trimestre"])["monto_contado_cop"].sum().rename("contado_cop")
    c2 = credito.groupby(["orden", "trimestre"])["monto_credito_cop"].sum().rename("credito_cop")
    out = pd.concat([c1, c2], axis=1).fillna(0).sort_index()
    out["total_cop"] = out["contado_cop"] + out["credito_cop"]
    out["acumulado_cop"] = out["total_cop"].cumsum()
    return out.reset_index().drop(columns=["orden"])


def entregas_por_trimestre(df: pd.DataFrame) -> pd.DataFrame:
    d = df.dropna(subset=["fecha_entrega"]).copy()
    d["orden"] = d["fecha_entrega"].dt.to_period("Q").astype(str)
    d["trimestre"] = _trim(d["fecha_entrega"])
    g = d.groupby(["orden", "trimestre", "estado"], observed=True).size().unstack(fill_value=0).reset_index()
    for col in ("Vendido", "Disponible"):
        if col not in g:
            g[col] = 0
    g["total"] = g["Vendido"] + g["Disponible"]
    return g.sort_values("orden").drop(columns=["orden"]).reset_index(drop=True)


# ----------------------------------------------------------------------------------
# Lecturas en lenguaje de dirección (reglas, no IA)
# ----------------------------------------------------------------------------------
def lecturas(df: pd.DataFrame, corte: pd.Timestamp) -> list[str]:
    frases: list[str] = []
    tv, td = total_vendidos(df), total_disponibles(df)
    total = tv + td
    if total:
        frases.append(f"El proyecto va en {tv / total * 100:.0f} % vendido: {tv} de {total} apartamentos, "
                      f"por {_mill(valor_vendido(df))}. Quedan {td} por vender ({_mill(valor_disponible(df))}).")

    r = ritmo_de_venta(df, corte)
    if r["base"]:
        var = r["variacion_pct"] or 0
        if abs(var) < 3:
            comp = f"igual al de las 12 semanas anteriores ({_n(r['base'], 1)} por semana): la venta es estable"
        else:
            comp = f"{abs(var):.0f} % {'por encima' if var > 0 else 'por debajo'} de las 12 semanas anteriores ({_n(r['base'], 1)} por semana)"
        frases.append(f"Ritmo reciente: {_n(r['reciente'], 1)} apartamentos por semana en las últimas 4 semanas, {comp}.")
        if r["reciente"] > 0:
            meses = td / (r["reciente"] * 4.345)
            frases.append(f"A este ritmo el inventario se agota en unos {meses:.0f} meses.")

    inv = inventario_por_tipo(df, corte)
    if not inv.empty:
        con_inv = inv.dropna(subset=["meses_inventario"])
        if len(con_inv) >= 2:
            mejor, peor = con_inv.iloc[0], con_inv.iloc[-1]
            frases.append(f"Lo que mejor rota es {mejor['tipo']}: {mejor['pct_vendido']:.0f} % vendido y {_n(mejor['meses_inventario'], 1)} meses de inventario "
                          f"al ritmo actual. Si la demanda se sostiene, es el candidato natural a revisar precio al alza antes de que se agote.")
            frases.append(f"Lo más lento es {peor['tipo']}: {peor['disponibles']} disponibles y {_n(peor['meses_inventario'], 1)} meses de inventario "
                          f"({peor['ventas_3_meses']} ventas en los últimos 3 meses). Es donde conviene concentrar el esfuerzo comercial o revisar precio.")
        atasc = inv[inv["lectura"] == "Atascado"]
        for _, t in atasc.iterrows():
            detalle = f"{t['semanas_sin_venta']:.0f} semanas sin una venta" if t["semanas_sin_venta"] else "sin ventas recientes"
            frases.append(f"{t['tipo']}: {t['disponibles']} disponibles y {detalle}. Requiere acción.")
        brecha = inv.dropna(subset=["brecha_precio_m2_pct"])
        if not brecha.empty:
            b = brecha.loc[brecha["brecha_precio_m2_pct"].abs().idxmax()]
            if abs(b["brecha_precio_m2_pct"]) >= 5:
                dir_ = "más caro" if b["brecha_precio_m2_pct"] > 0 else "más barato"
                frases.append(f"En {b['tipo']} lo disponible está {abs(b['brecha_precio_m2_pct']):.0f} % {dir_} por m² que lo ya vendido: "
                              f"{'revisar si el precio frena la venta' if b['brecha_precio_m2_pct'] > 0 else 'hay margen para subir precio'}.")
            else:
                frases.append("El precio por m² de lo disponible está alineado con lo ya vendido en todos los tipos (brechas menores al 5 %): "
                              "lo que queda no está sobrevalorado frente a lo que ya se vendió.")

    m = mezcla_pago(df)
    if not m.empty and "Crédito" in set(m["forma_pago"]):
        cred = m[m["forma_pago"] == "Crédito"].iloc[0]
        frases.append(f"{cred['pct_unidades']:.0f} % de las ventas son a crédito: buena parte de la caja llega con las entregas, "
                      f"no con las ventas. Ver la proyección de caja por trimestre.")
    return frases


# ----------------------------------------------------------------------------------
# Indicadores del sector (Camacol / fiducia)
# ----------------------------------------------------------------------------------
def rotacion_inventario(df: pd.DataFrame, corte: pd.Timestamp) -> dict:
    """Rotación de inventario del proyecto, definición Camacol: oferta disponible / promedio mensual
    de ventas de los últimos 3 meses. Resultado en meses."""
    v = vendidos(df).dropna(subset=["fecha_venta"])
    ini = corte - pd.DateOffset(months=3)
    ventas_3m = int((v["fecha_venta"] > ini).sum())
    promedio_mensual = ventas_3m / 3
    disp = total_disponibles(df)
    return {"ventas_3_meses": ventas_3m, "promedio_mensual": promedio_mensual,
            "meses": (disp / promedio_mensual) if promedio_mensual else None}


def velocidad_comercializacion(df: pd.DataFrame, corte: pd.Timestamp) -> dict:
    """% del proyecto vendido y meses transcurridos desde la primera venta (proxy del lanzamiento)."""
    v = vendidos(df).dropna(subset=["fecha_venta"])
    total = len(df)
    primera = v["fecha_venta"].min() if not v.empty else None
    meses = ((corte - primera).days / 30.44) if primera is not None else None
    return {"pct_vendido": (len(v) / total * 100) if total else 0, "meses_desde_lanzamiento": meses, "primera_venta": primera}


def punto_equilibrio(df: pd.DataFrame, objetivo_pct: float) -> dict:
    """Distancia al punto de equilibrio pactado con la fiducia, medido sobre el VALOR del proyecto
    (suma de precios de todas las unidades). Devuelve pesos vendidos, meta, faltante y avance."""
    valor_total = float(df["precio_cop"].sum())
    vendido = valor_vendido(df)
    meta = valor_total * objetivo_pct / 100
    faltan = max(meta - vendido, 0.0)
    return {"objetivo_pct": objetivo_pct, "valor_total": valor_total, "vendido": vendido, "meta": meta,
            "faltan_cop": faltan, "faltan_pct_proyecto": (faltan / valor_total * 100) if valor_total else 0,
            "alcanzado": faltan <= 0, "pct_actual": (vendido / valor_total * 100) if valor_total else 0}


def caminos_punto_equilibrio(df: pd.DataFrame, corte: pd.Timestamp, objetivo_pct: float) -> pd.DataFrame:
    """Por tipo: cuántas unidades disponibles (a su precio promedio) cierran la brecha del punto de equilibrio,
    a qué ritmo se vende ese tipo y cuánto tardaría al ritmo actual. Ordenado por tiempo estimado."""
    pe = punto_equilibrio(df, objetivo_pct)
    inv = inventario_por_tipo(df, corte)
    d = disponibles(df)
    filas = []
    for _, r in inv.iterrows():
        precio_prom = float(d.loc[d["tipo_apartamento"] == r["tipo"], "precio_cop"].mean()) if r["disponibles"] else None
        if not precio_prom or pe["faltan_cop"] <= 0:
            continue
        unidades = int(-(-pe["faltan_cop"] // precio_prom))  # techo
        alcanza = unidades <= r["disponibles"]
        ritmo = r["ritmo_mensual"]
        meses = (unidades / ritmo) if ritmo else None
        filas.append({"tipo": r["tipo"], "unidades": unidades, "precio_promedio": precio_prom, "disponibles": int(r["disponibles"]),
                      "alcanza": alcanza, "ritmo_mensual": ritmo, "meses_estimados": meses, "rotacion_meses": r["meses_inventario"]})
    out = pd.DataFrame(filas)
    if out.empty:
        return out
    return out.sort_values("meses_estimados", na_position="last").reset_index(drop=True)


def unidades_terminadas_por_vender(df: pd.DataFrame, corte: pd.Timestamp) -> int:
    """UTV: disponibles cuya fecha de entrega ya pasó. Indicador de riesgo Camacol."""
    d = disponibles(df)
    return int((d["fecha_entrega"] <= corte).sum())


def decisiones(df: pd.DataFrame, corte: pd.Timestamp, objetivo_pe: float) -> list[dict]:
    """Tres decisiones para dirección, cada una con: qué decidir, por qué (dato) y qué haría.
    Reglas explícitas; devuelve dicts con claves titulo, decision, dato, accion."""
    out: list[dict] = []
    inv = inventario_por_tipo(df, corte).dropna(subset=["meses_inventario"])
    rot = rotacion_inventario(df, corte)
    pe = punto_equilibrio(df, objetivo_pe)
    td = total_disponibles(df)

    # 1. Precio: entre los tipos que rotan bien (≤ mediana), el de mayor valor disponible
    if len(inv) >= 2:
        d = disponibles(df)
        inv = inv.copy()
        inv["valor_disp"] = inv["tipo"].map(lambda t: float(d.loc[d["tipo_apartamento"] == t, "precio_cop"].sum()))
        mediana = inv["meses_inventario"].median()
        candidatos = inv[inv["meses_inventario"] <= mediana]
        if candidatos.empty:
            candidatos = inv
        mejor = candidatos.sort_values("valor_disp", ascending=False).iloc[0]
        mas_rapido = inv.iloc[0]
        brecha = mejor["brecha_precio_m2_pct"] or 0
        impacto = mejor["valor_disp"] * 0.02
        out.append({
            "titulo": "Precio",
            "decision": f"Subir precio en {mejor['tipo']}" + (" (tras el punto de equilibrio)" if not pe["alcanzado"] else ""),
            "dato": (f"Rota en {_n(mejor['meses_inventario'], 1)} meses, tan bien como el más rápido ({mas_rapido['tipo']}, {_n(mas_rapido['meses_inventario'], 1)}), "
                     f"y concentra el mayor valor disponible: {_mill(mejor['valor_disp'])} en {int(mejor['disponibles'])} unidades. "
                     f"Cada 2 % de precio ahí vale {_mill(impacto)}. "
                     + ("El m² disponible vale lo mismo que el ya vendido: hay demanda y no se está cobrando prima por ella."
                        if abs(brecha) < 5 else f"Lo disponible ya está {brecha:+.0f} % por m² frente a lo vendido.")),
            "accion": f"Probar +2 a 3 % en las próximas unidades de {mejor['tipo']} y medir el ritmo 4 semanas. Si cae, se revierte.",
        })
        # 2. Comercial: el más lento
        peor = inv.iloc[-1]
        out.append({
            "titulo": "Comercial",
            "decision": f"Concentrar el esfuerzo comercial en {peor['tipo']}",
            "dato": (f"Es lo más lento: {int(peor['disponibles'])} disponibles, {_n(peor['meses_inventario'], 1)} meses de rotación "
                     f"y {int(peor['ventas_3_meses'])} ventas en los últimos 3 meses. A ese ritmo es lo último que se agota y lo que retrasa el cierre del proyecto."),
            "accion": (f"Pauta y fuerza de ventas 4 semanas sobre {peor['tipo']}, con incentivo puntual (escrituración, parqueadero) "
                       f"antes que descuento. Meta: rotación de {_n(inv['meses_inventario'].median(), 1)} meses."),
        })

    # 3. Caja
    mz = mezcla_pago(df)
    caja = caja_por_trimestre(df)
    if not mz.empty and not caja.empty:
        cred = mz[mz["forma_pago"] == "Crédito"]
        pct_cred = float(cred["pct_unidades"].iloc[0]) if not cred.empty else 0
        monto_cred = float(vendidos(df)["monto_credito_cop"].sum())
        top = caja.sort_values("credito_cop", ascending=False).head(2)
        trims = " y ".join(top["trimestre"].tolist())
        out.append({
            "titulo": "Caja",
            "decision": "Alinear el plan financiero de obra con las entregas",
            "dato": (f"{pct_cred:.0f} % de las ventas son a crédito: {_mill(monto_cred)} entran solo cuando el banco desembolse, "
                     f"es decir, con las entregas, concentradas en {trims}. Hasta entonces el proyecto vive de las cuotas de contado."),
            "accion": "Cruzar la curva con el cronograma de obra y vigilar las torres que concentran más crédito: un mes de atraso aplaza el desembolso.",
        })

    # 0. Punto de equilibrio (va primero si no se ha alcanzado)
    if not pe["alcanzado"]:
        cam = caminos_punto_equilibrio(df, corte, objetivo_pe)
        if not cam.empty:
            mejor = cam.iloc[0]
            equiv = " · ".join(f"{int(c.unidades)} de {c.tipo}" for c in cam.head(3).itertuples())
            out.insert(0, {
                "titulo": "Cerrar el punto de equilibrio",
                "decision": f"Faltan {_mill(pe['faltan_cop'])}",
                "dato": f"Equivalen a {equiv}. {mejor['tipo']} es el camino más corto: al ritmo actual ({_n(mejor['ritmo_mensual'], 1)}/mes) se cierra en {_n(mejor['meses_estimados'], 1)} meses.",
                "accion": f"Promoción puntual de 2 semanas sobre {mejor['tipo']}: libera la fiducia sin tocar el precio de lista del resto.",
            })
    return out
