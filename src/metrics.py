"""Camada 2: uma função por pergunta de negócio.

Regra: receita, pedidos, ticket e clientes consideram só pedidos CONCLUÍDOS.
A taxa de cancelamento olha todos os pedidos do recorte.
Todas aceitam os mesmos filtros opcionais: categoria e período (datas ISO).
"""
from __future__ import annotations

from typing import Optional

import pandas as pd


def filtrar(df: pd.DataFrame, categoria: Optional[str] = None,
            data_inicio: Optional[str] = None, data_fim: Optional[str] = None) -> pd.DataFrame:
    out = df
    if categoria and categoria.lower() not in {"todas", "todos", "all"}:
        out = out[out["category"].str.lower() == categoria.lower()]
    if data_inicio:
        out = out[out["order_date"] >= pd.Timestamp(data_inicio)]
    if data_fim:
        out = out[out["order_date"] <= pd.Timestamp(data_fim)]
    return out


def concluidos(df: pd.DataFrame, **filtros) -> pd.DataFrame:
    out = filtrar(df, **filtros)
    return out[out["status"] == "concluido"]


def receita_total(df: pd.DataFrame, **filtros) -> float:
    return round(float(concluidos(df, **filtros)["revenue"].sum()), 2)


def total_pedidos(df: pd.DataFrame, **filtros) -> int:
    return int(concluidos(df, **filtros)["order_id"].nunique())


def ticket_medio(df: pd.DataFrame, **filtros) -> float:
    pedidos = total_pedidos(df, **filtros)
    return round(receita_total(df, **filtros) / pedidos, 2) if pedidos else 0.0


def clientes_unicos(df: pd.DataFrame, **filtros) -> int:
    return int(concluidos(df, **filtros)["customer_id"].nunique())


def taxa_cancelamento(df: pd.DataFrame, **filtros) -> float:
    """Percentual de pedidos cancelados sobre todos os pedidos do recorte."""
    recorte = filtrar(df, **filtros)
    total = recorte["order_id"].nunique()
    cancelados = recorte.loc[recorte["status"] == "cancelado", "order_id"].nunique()
    return round(100 * cancelados / total, 2) if total else 0.0


def receita_por_mes(df: pd.DataFrame, **filtros) -> pd.DataFrame:
    out = (concluidos(df, **filtros).groupby("month", as_index=False)["revenue"].sum()
           .rename(columns={"month": "mes", "revenue": "receita"}))
    out["receita"] = out["receita"].round(2)
    return out.sort_values("mes").reset_index(drop=True)


# ----------------------------------------------------------------- melhorias
def receita_media_por_cliente(df: pd.DataFrame, **filtros) -> float:
    """Melhoria 1 (métrica nova): quanto cada cliente comprou, em média."""
    clientes = clientes_unicos(df, **filtros)
    return round(receita_total(df, **filtros) / clientes, 2) if clientes else 0.0


def top_cidades(df: pd.DataFrame, n: int = 5, **filtros) -> pd.DataFrame:
    """Melhoria 2 (gráfico novo): as n cidades com maior receita."""
    base = concluidos(df, **filtros).assign(cidade=lambda d: d["city"] + " - " + d["state"])
    out = (base.groupby("cidade", as_index=False)
           .agg(receita=("revenue", "sum"), pedidos=("order_id", "nunique"))
           .sort_values("receita", ascending=False).head(int(n)))
    out["receita"] = out["receita"].round(2)
    return out.reset_index(drop=True)


def resumo(df: pd.DataFrame, **filtros) -> dict:
    """Todas as métricas de uma vez, para o painel e para a ferramenta de período."""
    return {
        "receita_total": receita_total(df, **filtros),
        "total_pedidos": total_pedidos(df, **filtros),
        "ticket_medio": ticket_medio(df, **filtros),
        "clientes_unicos": clientes_unicos(df, **filtros),
        "taxa_cancelamento_pct": taxa_cancelamento(df, **filtros),
        "receita_media_por_cliente": receita_media_por_cliente(df, **filtros),
    }


def categorias(df: pd.DataFrame) -> list[str]:
    return sorted(df["category"].dropna().unique().tolist())


def brl(valor: float) -> str:
    """1234567.8 -> 'R$ 1.234.567,80'"""
    return "R$ " + f"{valor:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")
