"""Panel de ventas · Proyecto Akila.

Ejecutar:  streamlit run app.py
"""
from pathlib import Path

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

from src import datos, metricas as m

RUTA_DATOS = Path(__file__).parent / "data" / "apartamentos_akila.csv"
NAVY, GRIS, ACENTO = "#1F3A5F", "#5B6B7C", "#E0A458"
MESES = ["", "enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto", "septiembre", "octubre", "noviembre", "diciembre"]
PALETA = ["#1F3A5F", "#3E6D9C", "#7FA7C9", "#E0A458", "#C25B4E", "#8A9BAE"]

st.set_page_config(page_title="Panel de ventas · Akila", page_icon="🏢", layout="wide")


# --------------------------------------------------------------------------- helpers
def num(v: float, dec: int = 0) -> str:
    """Formato colombiano: punto de miles, coma decimal."""
    if v is None or pd.isna(v):
        return "—"
    s = f"{v:,.{dec}f}"
    return s.replace(",", "X").replace(".", ",").replace("X", ".")


def cop(v: float) -> str:
    """Pesos en millones: '$ 174.699 millones'."""
    if v is None or pd.isna(v):
        return "—"
    return f"$ {num(v / 1e6)} millones"


def tarjeta(col, titulo: str, valor: str, detalle: str = "", acento: bool = False) -> None:
    borde = ACENTO if acento else "#E3E9F0"
    col.markdown(
        f"""<div style="border:1px solid {borde};border-top:4px solid {NAVY if not acento else ACENTO};border-radius:10px;
        padding:12px 14px 10px 14px;background:#fff;height:124px">
        <div style="font-size:12.5px;color:{GRIS};letter-spacing:.2px;text-transform:uppercase">{titulo}</div>
        <div style="font-size:{24 if len(valor) > 12 else 28}px;font-weight:700;color:{NAVY};line-height:1.15;margin:5px 0 3px 0;white-space:nowrap">{valor}</div>
        <div style="font-size:13px;color:{GRIS}">{detalle}</div></div>""",
        unsafe_allow_html=True)


def estilo(fig: go.Figure, alto: int = 340) -> go.Figure:
    fig.update_layout(height=alto, margin=dict(l=10, r=10, t=40, b=10), plot_bgcolor="white",
                      paper_bgcolor="white", font=dict(family="Arial", size=13, color="#222"),
                      legend=dict(orientation="h", y=1.12, x=0))
    if fig.layout.title.text:
        fig.update_layout(title_font=dict(size=15, color=NAVY))
    fig.update_xaxes(showgrid=False)
    fig.update_yaxes(gridcolor="#EEF1F5")
    return fig


@st.cache_data(show_spinner=False)
def cargar_datos(ruta: str):
    return datos.cargar(ruta)


# --------------------------------------------------------------------------- datos
try:
    df_total, validacion = cargar_datos(str(RUTA_DATOS))
except Exception as e:  # noqa: BLE001
    st.error(f"No se pudo leer el archivo de datos ({RUTA_DATOS.name}): {e}")
    st.stop()

corte = datos.fecha_de_corte(df_total)

# --------------------------------------------------------------------------- filtros
with st.sidebar:
    st.markdown(f"<h2 style='color:{NAVY};margin-bottom:0'>Akila</h2><div style='color:{GRIS}'>Panel de ventas</div>", unsafe_allow_html=True)
    st.divider()
    torres = st.multiselect("Torre", sorted(df_total["torre"].dropna().unique()), placeholder="Todas")
    tipos = st.multiselect("Tipo de apartamento", list(df_total["tipo_apartamento"].cat.categories), placeholder="Todos")
    fmin, fmax = df_total["fecha_venta"].min().date(), df_total["fecha_venta"].max().date()
    rango = st.date_input("Ventas entre", (fmin, fmax), min_value=fmin, max_value=fmax)
    st.divider()
    objetivo_pe = st.number_input("Punto de equilibrio pactado (% del valor)", min_value=0, max_value=100, value=60, step=5,
                                  help="Porcentaje mínimo del valor del proyecto vendido que la fiduciaria exige para liberar los recursos. Se pacta por proyecto.")
    st.divider()
    st.caption(f"Fecha de corte: **{corte:%d/%m/%Y}** (última venta registrada).")
    st.caption(f"{len(df_total)} unidades en el archivo.")

df = df_total.copy()
if torres:
    df = df[df["torre"].isin(torres)]
if tipos:
    df = df[df["tipo_apartamento"].isin(tipos)]
if isinstance(rango, tuple) and len(rango) == 2:
    ini, fin = pd.Timestamp(rango[0]), pd.Timestamp(rango[1])
    # El rango de fechas aplica a las ventas; los disponibles no tienen fecha y se conservan.
    df = df[(df["estado"] != "Vendido") | df["fecha_venta"].between(ini, fin)]

# --------------------------------------------------------------------------- cabecera
st.markdown(f"""
<style>
.block-container {{padding-top:1.6rem;padding-bottom:1rem}}
.tt {{border-collapse:collapse;width:100%;font-size:14px}}
.tt th {{background:#EEF2F7;color:{NAVY};font-weight:600;padding:9px 10px;text-align:right;border-bottom:2px solid #D5DEE8}}
.tt th:first-child {{text-align:left}}
.tt td {{padding:9px 10px;text-align:right;border-bottom:1px solid #E9EEF3;font-variant-numeric:tabular-nums}}
.tt tr:last-child td {{border-bottom:none}}
.tt tfoot td {{font-weight:600;color:{NAVY};border-top:2px solid #D5DEE8}}
</style>""", unsafe_allow_html=True)

st.markdown(f"<h1 style='color:{NAVY};margin-bottom:0;font-size:2rem'>Panel de ventas · Proyecto Akila</h1>"
            f"<div style='color:{GRIS};margin-bottom:0.8rem;font-size:15px'>Cómo va el proyecto de un vistazo · corte {corte.day} de {MESES[corte.month]} de {corte.year}</div>",
            unsafe_allow_html=True)

tv, td = m.total_vendidos(df), m.total_disponibles(df)
total = tv + td
ritmo = m.ritmo_de_venta(df, corte)
c1, c2, c3, c4, c5 = st.columns(5)
tarjeta(c1, "Apartamentos vendidos", f"{tv}", f"{tv / total * 100:.0f} % del proyecto" if total else "")
tarjeta(c2, "Apartamentos disponibles", f"{td}", f"{cop(m.valor_disponible(df))} por vender")
tarjeta(c3, "Valor vendido (millones)", f"$ {num(m.valor_vendido(df) / 1e6)}", f"COP · {cop(m.valor_vendido(df) / tv) if tv else '—'} por unidad")
cats = list(map(str, df["tipo_apartamento"].cat.categories))
tarjeta(c4, "Variedad de producto", f"{m.variedad_producto(df)} tipos", f"de {cats[0]} a {cats[-1]}" if len(cats) > 1 else (cats[0] if cats else ""))
var = ritmo["variacion_pct"]
if var is None:
    comp = "sin base de comparación"
elif abs(var) < 3:
    comp = "estable vs. 12 sem. previas"
else:
    comp = f"{var:+.0f} % vs. 12 sem. previas"
tarjeta(c5, "Ritmo de venta", f"{num(ritmo['reciente'], 1)} /sem", f"apartamentos por semana · {comp}", acento=True)
tab_dir, tab_det, tab_cal = st.tabs(["Panel", "Propuesta: de reportar a decidir", "Calidad de datos"])

# =========================================================================== PANEL
with tab_dir:
    izq, der = st.columns([11, 9], gap="large")

    with izq:
        t1, o1, o2 = st.columns([4, 4, 3], vertical_alignment="center")
        t1.markdown(f"<h3 style='color:{NAVY};margin:0;white-space:nowrap'>Ventas por semana</h3>", unsafe_allow_html=True)
        medida = o1.radio("Medida", ["Apartamentos", "Valor (COP)"], horizontal=True, label_visibility="collapsed")
        grano = o2.radio("Agrupar por", ["Mes", "Semana"], horizontal=True, label_visibility="collapsed")
        sem = m.ventas_por_semana(df)
        if sem.empty:
            st.info("No hay ventas en el rango seleccionado.")
        else:
            y = "unidades" if medida == "Apartamentos" else "valor_cop"
            if grano == "Mes":
                serie = sem.set_index("semana").resample("MS").sum(numeric_only=True).reset_index()
                serie["acumulado"] = serie["unidades"].cumsum()
                etiqueta_x = "%b %Y"
                ancho = 22 * 24 * 3600 * 1000
            else:
                serie = sem
                etiqueta_x = "%d %b"
                ancho = 5 * 24 * 3600 * 1000
            texto = serie[y].map(lambda v: num(v) if y == "unidades" else num(v / 1e6)) if grano == "Mes" else None
            fig = go.Figure()
            fig.add_bar(x=serie["semana"], y=serie[y], marker=dict(color=NAVY, cornerradius=4), width=ancho,
                        text=texto, textposition="outside", textfont=dict(size=11, color=GRIS),
                        name="Ventas", hovertemplate=("%{x|" + etiqueta_x + "}<br>%{y:,.0f}<extra></extra>"))
            fig.add_scatter(x=serie["semana"], y=serie["acumulado"], name="Acumulado", yaxis="y2", mode="lines",
                            line=dict(color=ACENTO, width=2.5, shape="spline"),
                            hovertemplate="Acumulado: %{y}<extra></extra>")
            fig.update_layout(yaxis2=dict(overlaying="y", side="right", showgrid=False, showticklabels=False, rangemode="tozero"),
                              yaxis=dict(title="millones COP" if y == "valor_cop" else "apartamentos", rangemode="tozero"),
                              bargap=0.25, showlegend=True)
            if y == "valor_cop":
                fig.update_yaxes(tickformat=",.0f", tickprefix="", ticksuffix="", tickvals=None)
                fig.update_traces(selector=dict(type="bar"), customdata=serie[y] / 1e6,
                                  hovertemplate="%{x|" + etiqueta_x + "}<br>$ %{customdata:,.0f} millones<extra></extra>")
            st.plotly_chart(estilo(fig, 300), width="stretch")
            st.caption(f"Barras: ventas del periodo. Línea: acumulado ({tv} apartamentos). Datos desde la primera venta hasta el corte.")

    with der:
        st.markdown(f"<h3 style='color:{NAVY};margin:0 0 14px 0'>Tipos de apartamento vendidos</h3>", unsafe_allow_html=True)
        tt = m.tipos_vendidos(df)
        filas = "".join(
            f"<tr><td style='text-align:left'>{r.tipo_apartamento}</td><td>{r.vendidos}</td><td>{num(r.pct_sobre_ventas, 1)} %</td>"
            f"<td>{r.disponibles}</td><td>{num(r.pct_tipo_vendido)} %</td></tr>"
            for r in tt.itertuples())
        st.markdown(f"""
        <table class="tt"><thead><tr><th>Tipo</th><th>Vendidos</th><th>% de las ventas</th><th>Disponibles</th><th>% del tipo vendido</th></tr></thead>
        <tbody>{filas}</tbody>
        <tfoot><tr><td style='text-align:left'>Total</td><td>{tv}</td><td>100 %</td><td>{td}</td><td>{num(tv / total * 100) if total else '—'} %</td></tr></tfoot></table>
        """, unsafe_allow_html=True)
        st.caption("% de las ventas: peso de cada tipo sobre el total vendido. % del tipo vendido: cuánto de la oferta de ese tipo ya se vendió.")

# =========================================================================== PROPUESTA
with tab_det:
    st.markdown(
        f"""<div style="border-left:4px solid {ACENTO};background:#FBF6EC;padding:10px 16px;border-radius:6px;margin-bottom:14px;font-size:14px">
        <b style="color:{NAVY}">Esto no estaba en el encargo.</b> Es la respuesta construida a "¿cómo optimizarías este proceso de reportaje?":
        un tablero que señala decisiones, con los indicadores del sector (Camacol · Coordenada Urbana) y el dato que manda en preventa: el punto de equilibrio de la fiducia.</div>""",
        unsafe_allow_html=True)

    rot = m.rotacion_inventario(df, corte)
    vel = m.velocidad_comercializacion(df, corte)
    pe = m.punto_equilibrio(df, objetivo_pe)
    utv = m.unidades_terminadas_por_vender(df, corte)

    # ---------------------------------------------------------------- barra punto de equilibrio
    p_v = min(pe["pct_actual"], 100); p_m = min(pe["objetivo_pct"], 100)
    estado_txt = ("Alcanzado" if pe["alcanzado"] else f"Faltan {cop(pe['faltan_cop'])}")
    st.markdown(f"""
    <div style="border:1px solid #E3E9F0;border-radius:12px;padding:20px 24px 18px 24px;background:#fff">
      <div style="display:flex;justify-content:space-between;align-items:baseline">
        <div><span style="font-size:22px;font-weight:700;color:{NAVY}">Punto de equilibrio de la fiducia</span>
             <span style="font-size:13px;color:{GRIS};margin-left:10px">pactado en {pe['objetivo_pct']:.0f} % del valor del proyecto · {cop(pe['meta'])}</span></div>
        <div style="font-size:26px;font-weight:700;color:{'#3E8E5A' if pe['alcanzado'] else ACENTO}">{estado_txt}</div>
      </div>
      <div style="position:relative;height:38px;background:#EEF2F7;border-radius:19px;margin:16px 0 8px 0;overflow:visible">
        <div style="position:absolute;left:0;top:0;height:38px;width:{p_v:.2f}%;background:{NAVY};border-radius:19px 0 0 19px"></div>
        <div style="position:absolute;left:{p_v:.2f}%;top:0;height:38px;width:{max(p_m - p_v, 0):.2f}%;background:{ACENTO};opacity:.85"></div>
        <div style="position:absolute;left:{p_m:.2f}%;top:-8px;height:54px;width:3px;background:{ACENTO}"></div>
        <div style="position:absolute;left:12px;top:9px;font-size:14px;font-weight:700;color:#fff">Vendido {cop(pe['vendido'])} · {num(pe['pct_actual'], 1)} %</div>
        <div style="position:absolute;left:calc({p_m:.2f}% + 10px);top:9px;font-size:14px;font-weight:700;color:{ACENTO};white-space:nowrap">Punto de equilibrio {pe['objetivo_pct']:.0f} %</div>
      </div>
      <div style="display:flex;justify-content:space-between;font-size:13px;color:{GRIS}">
        <span>{'La fiducia ya puede liberar los recursos de los compradores.' if pe['alcanzado'] else f"Falta el {num(pe['faltan_pct_proyecto'], 1)} % del valor del proyecto para que la fiducia libere los recursos y arranque la obra."}</span>
        <span>Proyecto {cop(pe['valor_total'])}</span>
      </div>
    </div>""", unsafe_allow_html=True)

    # ---------------------------------------------------------------- caminos para cerrarlo
    cam = m.caminos_punto_equilibrio(df, corte, objetivo_pe)
    if not pe["alcanzado"] and not cam.empty:
        st.markdown(f"<div style='font-size:15px;font-weight:600;color:{NAVY};margin:16px 0 6px 0'>Cómo cerrar la brecha: qué habría que vender, y cuánto tardaría al ritmo actual de cada tipo</div>", unsafe_allow_html=True)
        cc = st.columns(len(cam))
        for col, r in zip(cc, cam.itertuples()):
            mejor = r.Index == 0
            col.markdown(f"""<div style="border:1px solid {ACENTO if mejor else '#E3E9F0'};border-radius:10px;padding:12px 14px;background:{'#FBF6EC' if mejor else '#fff'};min-height:150px">
              <div style="font-size:12px;color:{GRIS};text-transform:uppercase">{r.tipo}{' · más corto' if mejor else ''}</div>
              <div style="font-size:24px;font-weight:700;color:{NAVY};margin:4px 0 2px 0">{int(r.unidades)} unidades</div>
              <div style="font-size:13px;color:#333">a {cop(r.precio_promedio)} en promedio{'' if r.alcanza else ' · no hay suficientes disponibles'}</div>
              <div style="font-size:13px;color:{GRIS};margin-top:6px">Rota {num(r.ritmo_mensual, 1)}/mes → <b style="color:{NAVY}">{num(r.meses_estimados, 1) if r.meses_estimados else '—'} meses</b></div>
            </div>""", unsafe_allow_html=True)

    # ---------------------------------------------------------------- decisiones
    st.markdown(f"<h3 style='color:{NAVY};margin:22px 0 2px 0'>Decisiones</h3>", unsafe_allow_html=True)
    st.caption("Hipótesis para probar y medir, no certezas. El detalle de cada una está en el desplegable de abajo.")
    decs = m.decisiones(df, corte, objetivo_pe)
    cols = st.columns(len(decs)) if decs else []
    iconos = {"Cerrar el punto de equilibrio": "⚖️", "Precio": "💲", "Comercial": "🎯", "Caja": "🏦"}
    for col, d in zip(cols, decs):
        hi = d["titulo"].startswith("Cerrar")
        col.markdown(
            f"""<div style="border:1px solid {ACENTO if hi else '#E3E9F0'};border-radius:10px;padding:14px 16px;background:{'#FBF6EC' if hi else '#fff'};min-height:170px">
            <div style="font-size:12px;color:{GRIS};text-transform:uppercase">{iconos.get(d['titulo'], '')} {d['titulo']}</div>
            <div style="font-size:17px;font-weight:700;color:{NAVY};margin:6px 0 10px 0;line-height:1.25">{d['decision']}</div>
            <div style="font-size:13px;color:#222;line-height:1.35"><b style="color:{GRIS}">Qué haría.</b> {d['accion']}</div></div>""",
            unsafe_allow_html=True)
    with st.expander("Ver el por qué de cada decisión (los datos detrás)"):
        for d in decs:
            st.markdown(f"**{d['titulo']}: {d['decision']}.** {d['dato']}")

    # ---------------------------------------------------------------- desplegables
    with st.expander("Indicadores del sector (Camacol) · rotación por tipo · caja por trimestre"):
        i1, i2, i3, i4 = st.columns(4)
        tarjeta(i1, "Rotación de inventario", f"{num(rot['meses'], 1) if rot['meses'] else '—'} meses", f"{td} disponibles ÷ {num(rot['promedio_mensual'], 1)} ventas/mes")
        tarjeta(i2, "Velocidad de comercialización", f"{vel['pct_vendido']:.0f} %", f"vendido a los {vel['meses_desde_lanzamiento']:.0f} meses de la primera venta" if vel["meses_desde_lanzamiento"] else "")
        tarjeta(i3, "Desistimientos", "Sin dato", "referencia nacional 21 % de las ventas (Camacol 2025) · pedir a la fuente", acento=True)
        tarjeta(i4, "Terminadas por vender (UTV)", f"{utv}", "disponibles con entrega ya cumplida" if utv else "ninguna entrega ha ocurrido aún")
        st.markdown(f"<h4 style='color:{NAVY};margin:14px 0 0 0'>Rotación de inventario por tipo (dato Camacol)</h4>", unsafe_allow_html=True)
        st.caption(f"Meses para agotar lo disponible al ritmo de los últimos 3 meses. Proyecto: {num(rot['meses'], 1)} meses. Referencia nacional 2025: entre 12 y 17 meses según segmento. Brecha: precio por m² de lo disponible frente a lo vendido.")
        inv = m.inventario_por_tipo(df, corte)
        colores = {"Mejor rotación": "#D9EAD3", "Normal": "#FFFFFF", "Más lento": "#FFF4CC", "Atascado": "#F4CCCC", "Agotado": "#EEEEEE"}
        filas = "".join(
            f"<tr style='background:{colores.get(r.lectura, '#fff')}'><td style='text-align:left'>{r.tipo}</td><td>{r.vendidos}</td><td>{r.disponibles}</td>"
            f"<td>{num(r.pct_vendido)} %</td><td>{r.ventas_3_meses}</td><td><b>{num(r.meses_inventario, 1) if r.meses_inventario is not None else '—'}</b></td>"
            f"<td>{('%+.0f %%' % r.brecha_precio_m2_pct) if r.brecha_precio_m2_pct is not None else '—'}</td><td style='text-align:left'>{r.lectura}</td></tr>"
            for r in inv.itertuples())
        st.markdown(f"""<table class="tt" style="font-size:13px"><thead><tr><th>Tipo</th><th>Vendidos</th><th>Disponibles</th><th>% vendido</th>
        <th>Ventas últimos 3 meses</th><th>Rotación (meses)</th><th>Brecha precio m²</th><th style='text-align:left'>Lectura</th></tr></thead>
        <tbody>{filas}</tbody></table>""", unsafe_allow_html=True)
        c_a, c_b = st.columns([3, 2], gap="large")
        with c_a:
            st.markdown(f"<h4 style='color:{NAVY};margin:14px 0 0 0'>Caja esperada por trimestre</h4>", unsafe_allow_html=True)
            st.caption("Supuesto: el contado entra al vender; el crédito lo desembolsa el banco al entregar. Para dimensionar, no reemplaza el flujo de caja contable.")
            caja = m.caja_por_trimestre(df)
            if not caja.empty:
                fig = go.Figure()
                fig.add_bar(x=caja["trimestre"], y=caja["contado_cop"] / 1e9, name="Contado (al vender)", marker=dict(color=NAVY, cornerradius=3),
                            hovertemplate="%{x}<br>Contado: %{y:,.1f} mil millones<extra></extra>")
                fig.add_bar(x=caja["trimestre"], y=caja["credito_cop"] / 1e9, name="Crédito (al entregar)", marker=dict(color=ACENTO, cornerradius=3),
                            hovertemplate="%{x}<br>Crédito: %{y:,.1f} mil millones<extra></extra>")
                fig.update_layout(barmode="stack", yaxis_title="miles de millones COP", bargap=0.3)
                st.plotly_chart(estilo(fig, 320), width="stretch")
        with c_b:
            st.markdown(f"<h4 style='color:{NAVY};margin:14px 0 0 0'>Forma de pago</h4>", unsafe_allow_html=True)
            for r in m.mezcla_pago(df).itertuples():
                st.markdown(f"<div style='display:flex;justify-content:space-between;padding:10px 0;border-bottom:1px solid #E9EEF3'>"
                            f"<span style='color:#222'>{r.forma_pago}</span><span style='color:{NAVY};font-weight:700'>{r.unidades} ventas · {num(r.pct_unidades, 1)} %</span></div>",
                            unsafe_allow_html=True)
            st.caption("El crédito domina: la caja depende de las entregas, no de las ventas.")

    with st.expander("Lo que los datos no dicen"):
        st.markdown(
            "- **Desistimientos.** El archivo no los trae y en Colombia representan alrededor de una de cada cinco ventas (Camacol, 2025): "
            "sin ese dato, el avance de ventas es optimista. Es el primer campo que pediría añadir a la fuente.\n"
            "- **Mezcla de producto atípica** (95 penthouses en 4 torres) y **códigos de apartamento repetidos** (ver Calidad de datos): "
            "las lecturas por tipo deben confirmarse con la fuente antes de actuar.\n"
            "- **Sin fecha de lanzamiento ni precios de lista históricos**: la velocidad de comercialización usa la primera venta como proxy, "
            "y el punto de equilibrio se calcula sobre el valor actual de la cartera.")

    with st.expander("Ver los datos filtrados"):
        st.dataframe(df.drop(columns=["semana_venta", "mes_venta"]), hide_index=True, width="stretch")
        st.download_button("Descargar CSV filtrado", df.to_csv(index=False).encode("utf-8"), "apartamentos_filtrados.csv", "text/csv")

# =========================================================================== CALIDAD
with tab_cal:
    st.subheader("Calidad de los datos de entrada")
    st.markdown("El tablero no corrige ni elimina registros en silencio. Cada regla que se dispara aparece aquí con "
                "cuántas filas afecta y qué hace el tablero al respecto. Los conteos del panel usan **`id`** como unidad, que es único.")
    tabla = validacion.como_tabla()
    if tabla.empty:
        st.success("Sin hallazgos: el archivo pasó todas las validaciones.")
    else:
        color = {"error": "#F4CCCC", "aviso": "#FFF4CC", "info": "#EEF1F5"}
        st.dataframe(tabla.style.apply(lambda r: [f"background-color:{color.get(r['Severidad'], '#fff')}"] * len(r), axis=1),
                     hide_index=True, width="stretch")
    st.markdown("**Notas sobre el archivo recibido**")
    st.markdown(
        "- El archivo no registra desistimientos. En el mercado colombiano representan cerca de una de cada cinco ventas (Camacol, mayo de 2025); "
        "sin ese campo, el avance de ventas puede estar sobreestimado. Es el primer dato que pediría añadir a la fuente.\n"
        "- La mezcla de producto es atípica para un proyecto real: 95 penthouses frente a 82 apartamentos de 2 alcobas, en 4 torres. "
        "Si el archivo es una muestra o un dato de prueba, las lecturas de rotación por tipo deben tomarse con cautela.\n"
        "- El enunciado menciona el tipo *Ático*; el archivo trae *Penthouse*. Se muestra como viene.\n"
        "- Las fechas de entrega varían apartamento a apartamento dentro de una misma torre; en un proyecto real suelen ser por torre o etapa. "
        "Las proyecciones de entrega usan la fecha tal cual.\n"
        f"- Fecha de corte del tablero: {corte:%d/%m/%Y}, la última venta registrada. Si el archivo se actualiza, el corte se mueve solo."
    )
