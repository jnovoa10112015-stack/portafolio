"""Pruebas sobre el archivo real entregado por Akila. Ejecutar: pytest -q"""
from pathlib import Path

import pandas as pd
import pytest

from src import datos, metricas as m

RUTA = Path(__file__).resolve().parents[1] / "data" / "apartamentos_akila.csv"


@pytest.fixture(scope="module")
def df():
    d, _ = datos.cargar(RUTA)
    return d


def test_totales(df):
    assert m.total_vendidos(df) == 271
    assert m.total_disponibles(df) == 186
    assert m.total_vendidos(df) + m.total_disponibles(df) == len(df) == 457
    assert m.variedad_producto(df) == 5


def test_ventas_por_semana_suman_el_total(df):
    sem = m.ventas_por_semana(df)
    assert sem["unidades"].sum() == m.total_vendidos(df)
    assert sem["valor_cop"].sum() == pytest.approx(m.valor_vendido(df))
    assert sem["acumulado"].iloc[-1] == m.total_vendidos(df)
    # semanas consecutivas, sin huecos
    assert (sem["semana"].diff().dropna() == pd.Timedelta(weeks=1)).all()


def test_tabla_de_tipos(df):
    t = m.tipos_vendidos(df)
    assert t["vendidos"].sum() == 271
    assert t["pct_sobre_ventas"].sum() == pytest.approx(100, abs=0.3)
    assert t["disponibles"].sum() == 186


def test_validacion_detecta_codigos_repetidos():
    _, val = datos.cargar(RUTA)
    reglas = {h.regla: h for h in val.hallazgos}
    h = reglas["Mismo código de apartamento repetido"]
    assert h.filas == 266 and h.severidad == "error"


def test_lecturas_no_estan_vacias(df):
    frases = m.lecturas(df, datos.fecha_de_corte(df))
    assert len(frases) >= 3


def test_caja_cuadra_con_valor_vendido(df):
    caja = m.caja_por_trimestre(df)
    assert caja["total_cop"].sum() == pytest.approx(m.valor_vendido(df))


def test_indicadores_sector(df):
    corte = datos.fecha_de_corte(df)
    rot = m.rotacion_inventario(df, corte)
    assert rot["ventas_3_meses"] > 0 and rot["meses"] > 0
    pe = m.punto_equilibrio(df, 60)
    assert pe["valor_total"] == pytest.approx(m.valor_vendido(df) + m.valor_disponible(df))
    assert 0 < pe["faltan_cop"] < pe["valor_total"] * 0.02
    assert m.punto_equilibrio(df, 50)["alcanzado"]
    cam = m.caminos_punto_equilibrio(df, corte, 60)
    assert not cam.empty and (cam["unidades"] > 0).all()
    assert m.unidades_terminadas_por_vender(df, corte) == 0
    decs = m.decisiones(df, corte, 60)
    assert {d["titulo"] for d in decs} >= {"Precio", "Comercial", "Caja"}
