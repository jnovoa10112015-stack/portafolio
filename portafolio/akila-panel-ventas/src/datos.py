"""Carga y validación de la cartera de apartamentos.

Regla de oro: el tablero nunca inventa ni borra datos en silencio. Todo lo que se
normaliza o se detecta como inconsistente queda registrado en `Validacion.hallazgos`
y se muestra en la pestaña "Calidad de datos".
"""
from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

import pandas as pd

COLUMNAS = [
    "id", "torre", "piso", "numero_puerta", "apartamento", "tipo_apartamento",
    "area_m2", "precio_cop", "estado", "fecha_venta", "fecha_entrega",
    "forma_pago", "porcentaje_credito", "monto_credito_cop", "monto_contado_cop",
]

ORDEN_TIPOS = ["Apartaestudio", "1 Alcoba", "2 Alcobas", "3 Alcobas", "Penthouse", "Ático"]


@dataclass
class Hallazgo:
    regla: str
    filas: int
    severidad: str  # "info" | "aviso" | "error"
    detalle: str
    accion: str


@dataclass
class Validacion:
    hallazgos: list[Hallazgo] = field(default_factory=list)

    def agregar(self, regla: str, filas: int, severidad: str, detalle: str, accion: str) -> None:
        if filas:
            self.hallazgos.append(Hallazgo(regla, int(filas), severidad, detalle, accion))

    def como_tabla(self) -> pd.DataFrame:
        if not self.hallazgos:
            return pd.DataFrame(columns=["Regla", "Filas", "Severidad", "Detalle", "Acción"])
        return pd.DataFrame(
            [(h.regla, h.filas, h.severidad, h.detalle, h.accion) for h in self.hallazgos],
            columns=["Regla", "Filas", "Severidad", "Detalle", "Acción"],
        )


def cargar(ruta: str | Path) -> tuple[pd.DataFrame, Validacion]:
    """Lee el CSV, normaliza tipos y devuelve (datos, validación)."""
    bruto = pd.read_csv(ruta)
    val = Validacion()

    faltantes = [c for c in COLUMNAS if c not in bruto.columns]
    if faltantes:
        raise ValueError(f"Faltan columnas en el archivo: {faltantes}")

    df = bruto.copy()

    # --- Normalización de texto (mayúsculas/minúsculas, espacios) -----------------
    for col in ["torre", "tipo_apartamento", "estado", "forma_pago", "apartamento"]:
        original = df[col].copy()
        df[col] = df[col].astype("string").str.strip()
        if col in ("estado", "forma_pago"):
            df[col] = df[col].str.capitalize()
        cambiados = (original.astype("string") != df[col]).fillna(False).sum()
        val.agregar(f"Normalización de texto en '{col}'", cambiados, "info",
                    "Espacios o mayúsculas distintas unificadas.", "Ninguna; corregido al cargar.")

    # --- Tipos ----------------------------------------------------------------------
    df["fecha_venta"] = pd.to_datetime(df["fecha_venta"], errors="coerce")
    df["fecha_entrega"] = pd.to_datetime(df["fecha_entrega"], errors="coerce")
    for col in ["area_m2", "precio_cop", "porcentaje_credito", "monto_credito_cop", "monto_contado_cop", "piso", "numero_puerta"]:
        df[col] = pd.to_numeric(df[col], errors="coerce")

    vendidos = df["estado"].eq("Vendido")
    disponibles = df["estado"].eq("Disponible")

    # --- Reglas de negocio -----------------------------------------------------------
    val.agregar("Estado no reconocido", (~(vendidos | disponibles)).sum(), "error",
                "Valores distintos de Vendido/Disponible.", "Revisar en la fuente; se excluyen de los conteos por estado.")

    val.agregar("Vendido sin fecha de venta", (vendidos & df["fecha_venta"].isna()).sum(), "aviso",
                "No se puede ubicar la venta en una semana.", "Se cuenta como vendido pero no aparece en la serie semanal.")

    val.agregar("Disponible con fecha de venta", (disponibles & df["fecha_venta"].notna()).sum(), "aviso",
                "Contradicción entre estado y fecha.", "Se respeta el estado; revisar en la fuente.")

    val.agregar("Fecha de entrega inválida o vacía", df["fecha_entrega"].isna().sum(), "aviso",
                "Formato no reconocido.", "Excluido de las proyecciones de entrega.")

    val.agregar("Venta posterior a la entrega", (vendidos & (df["fecha_venta"] > df["fecha_entrega"])).sum(), "aviso",
                "La venta ocurre después de la fecha de entrega registrada.", "Revisar; posible error de fecha.")

    dif = (df["monto_credito_cop"].fillna(0) + df["monto_contado_cop"].fillna(0) - df["precio_cop"]).abs()
    val.agregar("Montos que no suman el precio", (vendidos & (dif > 1000)).sum(), "error",
                "crédito + contado ≠ precio.", "Revisar en la fuente; se usa el precio como valor de venta.")

    pct_calc = (df["monto_credito_cop"] / df["precio_cop"] * 100).round(0)
    val.agregar("Porcentaje de crédito inconsistente", (vendidos & ((pct_calc - df["porcentaje_credito"]).abs() > 1)).sum(), "aviso",
                "El % declarado no coincide con monto_credito / precio.", "Se usa el monto, no el porcentaje.")

    val.agregar("Precio o área no positivos", ((df["precio_cop"] <= 0) | (df["area_m2"] <= 0)).sum(), "error",
                "Valores cero o negativos.", "Excluidos de precio por m².")

    codigo_esperado = df["torre"] + " Apto " + df["piso"].astype("Int64").astype(str) + df["numero_puerta"].astype("Int64").astype(str).str.zfill(2)
    val.agregar("Código de apartamento no coincide con torre/piso/puerta", (df["apartamento"] != codigo_esperado).sum(), "aviso",
                "El texto del código no corresponde a la ubicación.", "Se usa la ubicación como referencia.")

    # Duplicados: el mismo código con características distintas
    dup_codigos = df[df["apartamento"].duplicated(keep=False)]
    grupos = dup_codigos.groupby("apartamento")
    n_codigos = grupos.ngroups
    n_filas = len(dup_codigos)
    distinto_tipo = (grupos["tipo_apartamento"].nunique() > 1).sum()
    val.agregar("Mismo código de apartamento repetido", n_filas, "error" if n_codigos else "info",
                f"{n_codigos} códigos aparecen más de una vez ({distinto_tipo} con tipos de apartamento distintos entre sí). "
                "Ej.: un mismo código figura como 2 Alcobas y como Penthouse.",
                "Se cuenta cada fila como una unidad usando 'id' (único). Akila debe revisar la codificación: "
                "o hay unidades mal identificadas o hay registros duplicados.")

    val.agregar("Filas completamente duplicadas", df.duplicated(subset=[c for c in COLUMNAS if c != "id"]).sum(), "error",
                "Mismos valores en todas las columnas.", "Se conservan (podrían ser unidades distintas); revisar.")

    # --- Campos derivados -------------------------------------------------------------
    df["precio_m2"] = df["precio_cop"] / df["area_m2"].where(df["area_m2"] > 0)
    df["semana_venta"] = df["fecha_venta"].dt.to_period("W-SUN").dt.start_time
    df["trimestre_entrega"] = df["fecha_entrega"].dt.to_period("Q").astype("string")
    df["mes_venta"] = df["fecha_venta"].dt.to_period("M").dt.start_time

    tipos_presentes = [t for t in ORDEN_TIPOS if t in set(df["tipo_apartamento"].dropna())]
    otros = sorted(set(df["tipo_apartamento"].dropna()) - set(tipos_presentes))
    df["tipo_apartamento"] = pd.Categorical(df["tipo_apartamento"], categories=tipos_presentes + otros, ordered=True)

    return df, val


def fecha_de_corte(df: pd.DataFrame) -> pd.Timestamp:
    """Última fecha de venta registrada: el 'hoy' del tablero."""
    return df["fecha_venta"].max().normalize()
