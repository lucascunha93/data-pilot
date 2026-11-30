"""Camada 1: limpeza do dado bruto.

data/raw/sales.csv  ->  data/processed/sales_clean.csv
(separador ';' e vírgula como decimal, lido sempre do mesmo jeito)
"""
from __future__ import annotations

import unicodedata
from pathlib import Path

import pandas as pd

RAIZ = Path(__file__).resolve().parents[1]
RAW_PATH = RAIZ / "data" / "raw" / "sales.csv"
CLEAN_PATH = RAIZ / "data" / "processed" / "sales_clean.csv"

STATUS_VALIDOS = {"concluido", "cancelado", "pendente"}


def _sem_acento(texto: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFKD", texto) if not unicodedata.combining(c))


def padronizar_status(serie: pd.Series) -> pd.Series:
    """' Concluído', 'CONCLUIDO', 'concluido ' -> 'concluido'."""
    return serie.astype(str).str.strip().str.lower().map(_sem_acento)


def limpar(df: pd.DataFrame) -> pd.DataFrame:
    df = df.copy()
    # Datas: aceita 2025-03-14 e 14/03/2025
    iso = pd.to_datetime(df["order_date"], format="%Y-%m-%d", errors="coerce")
    br = pd.to_datetime(df["order_date"], format="%d/%m/%Y", errors="coerce")
    df["order_date"] = iso.fillna(br)

    df["status"] = padronizar_status(df["status"])
    df["unit_price"] = pd.to_numeric(df["unit_price"].astype(str).str.replace(",", ".", regex=False))
    df["quantity"] = pd.to_numeric(df["quantity"], errors="coerce").astype("Int64")
    for col in ["city", "state", "category", "product", "customer_id", "order_id"]:
        df[col] = df[col].astype(str).str.strip()

    df = df.dropna(subset=["order_date", "quantity", "unit_price"])
    df = df[df["status"].isin(STATUS_VALIDOS)]
    df = df.drop_duplicates().drop_duplicates(subset="order_id", keep="first")

    df["revenue"] = (df["quantity"].astype(float) * df["unit_price"]).round(2)
    df["month"] = df["order_date"].dt.to_period("M").astype(str)
    return df.sort_values("order_date").reset_index(drop=True)


def salvar(df: pd.DataFrame, caminho: Path = CLEAN_PATH) -> None:
    caminho.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(caminho, sep=";", decimal=",", index=False, date_format="%Y-%m-%d")


def carregar_limpo(caminho: Path = CLEAN_PATH) -> pd.DataFrame:
    """Lê o CSV limpo com o mesmo separador e decimal usados para salvar."""
    if not caminho.exists():
        preparar()
    df = pd.read_csv(caminho, sep=";", decimal=",", parse_dates=["order_date"],
                     dtype={"order_id": str, "customer_id": str, "month": str})
    return df


def preparar(raw: Path = RAW_PATH, destino: Path = CLEAN_PATH) -> pd.DataFrame:
    bruto = pd.read_csv(raw, dtype=str)
    limpo = limpar(bruto)
    salvar(limpo, destino)
    return limpo


if __name__ == "__main__":
    bruto = pd.read_csv(RAW_PATH, dtype=str)
    limpo = preparar()
    print(f"Bruto: {len(bruto)} linhas | limpo: {len(limpo)} linhas "
          f"({len(bruto) - len(limpo)} removidas) -> {CLEAN_PATH}")
    print(limpo["status"].value_counts().to_string())
