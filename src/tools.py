"""Camada 4: as ferramentas que o modelo pode chamar.

Cada ferramenta tem nome, descrição e parâmetros no formato de function calling
(OpenAI / OpenRouter). O modelo escolhe pelo nome; quem calcula é sempre o Python.
"""
from __future__ import annotations

import json
from typing import Any, Callable

import pandas as pd

from src import metrics

# Parâmetros reaproveitados pelas ferramentas
_CATEGORIA = {
    "type": "string",
    "description": "Categoria de produto para filtrar (Casa, Eletrônicos, Esportes, Informática ou Moda). "
                   "Omita para considerar todas as categorias.",
}
_INICIO = {"type": "string", "description": "Data inicial no formato AAAA-MM-DD (inclusive)."}
_FIM = {"type": "string", "description": "Data final no formato AAAA-MM-DD (inclusive)."}
_FILTROS = {"categoria": _CATEGORIA, "data_inicio": _INICIO, "data_fim": _FIM}


def _schema(nome: str, descricao: str, propriedades: dict | None = None, obrigatorios: list | None = None) -> dict:
    return {
        "type": "function",
        "function": {
            "name": nome,
            "description": descricao,
            "parameters": {"type": "object", "properties": propriedades or {}, "required": obrigatorios or []},
        },
    }


TOOLS: list[dict] = [
    _schema("receita_total",
            "Receita total (faturamento) em reais dos pedidos concluídos. Use para perguntas sobre "
            "quanto a loja vendeu, faturou ou arrecadou.", _FILTROS),
    _schema("total_pedidos",
            "Quantidade de pedidos concluídos. Use para perguntas sobre número de pedidos, vendas ou compras.",
            _FILTROS),
    _schema("ticket_medio",
            "Ticket médio: receita dividida pelo número de pedidos concluídos. Use para perguntas sobre "
            "valor médio por pedido ou por compra.", _FILTROS),
    _schema("clientes_unicos",
            "Número de clientes diferentes que compraram (pedidos concluídos).", _FILTROS),
    _schema("taxa_cancelamento",
            "Percentual de pedidos cancelados sobre todos os pedidos. Use para perguntas sobre cancelamentos.",
            _FILTROS),
    _schema("receita_por_mes",
            "Receita de cada mês (pedidos concluídos). Use para perguntas sobre evolução, sazonalidade, "
            "melhor ou pior mês.", {"categoria": _CATEGORIA}),
    _schema("receita_media_por_cliente",
            "Receita média por cliente: receita total dividida pelo número de clientes únicos. Use para "
            "perguntas sobre quanto cada cliente gasta em média.", _FILTROS),
    _schema("top_cidades",
            "Ranking das cidades com maior receita. Use para perguntas sobre onde a loja mais vende.",
            {"n": {"type": "integer", "description": "Quantas cidades listar (padrão 5)."},
             "categoria": _CATEGORIA}),
    _schema("resumo_periodo",
            "Resumo completo (receita, pedidos, ticket médio, clientes, cancelamento) entre duas datas. "
            "Use quando a pergunta citar um período, mês, trimestre ou intervalo de datas. "
            "Os dados vão de 2025-01-01 a 2025-12-31.",
            _FILTROS, ["data_inicio", "data_fim"]),
    _schema("listar_categorias",
            "Lista as categorias de produto existentes na base."),
]


def _filtros(args: dict) -> dict:
    return {k: args.get(k) for k in ("categoria", "data_inicio", "data_fim") if args.get(k)}


def executar(nome: str, argumentos: dict | str | None, df: pd.DataFrame) -> dict[str, Any]:
    """Executa a ferramenta pedida pelo modelo e devolve um dicionário serializável."""
    if isinstance(argumentos, str):
        argumentos = json.loads(argumentos or "{}")
    args = argumentos or {}
    f = _filtros(args)

    valor_brl: dict[str, Callable[..., float]] = {
        "receita_total": metrics.receita_total,
        "ticket_medio": metrics.ticket_medio,
        "receita_media_por_cliente": metrics.receita_media_por_cliente,
    }
    contagem: dict[str, Callable[..., int]] = {
        "total_pedidos": metrics.total_pedidos,
        "clientes_unicos": metrics.clientes_unicos,
    }

    if nome in valor_brl:
        v = valor_brl[nome](df, **f)
        return {"metrica": nome, "valor": v, "formatado": metrics.brl(v), "filtros": f}
    if nome in contagem:
        return {"metrica": nome, "valor": contagem[nome](df, **f), "filtros": f}
    if nome == "taxa_cancelamento":
        v = metrics.taxa_cancelamento(df, **f)
        return {"metrica": nome, "valor_pct": v, "formatado": f"{v:.2f}%".replace(".", ","), "filtros": f}
    if nome == "receita_por_mes":
        tabela = metrics.receita_por_mes(df, categoria=args.get("categoria"))
        return {"metrica": nome, "meses": [{"mes": r.mes, "receita": r.receita, "formatado": metrics.brl(r.receita)}
                                            for r in tabela.itertuples()], "filtros": f}
    if nome == "top_cidades":
        tabela = metrics.top_cidades(df, n=int(args.get("n") or 5), categoria=args.get("categoria"))
        return {"metrica": nome, "cidades": [{"cidade": r.cidade, "receita": r.receita,
                                              "formatado": metrics.brl(r.receita), "pedidos": int(r.pedidos)}
                                             for r in tabela.itertuples()], "filtros": f}
    if nome == "resumo_periodo":
        r = metrics.resumo(df, **f)
        return {"metrica": nome, **r,
                "receita_formatada": metrics.brl(r["receita_total"]),
                "ticket_formatado": metrics.brl(r["ticket_medio"]), "filtros": f}
    if nome == "listar_categorias":
        return {"categorias": metrics.categorias(df)}
    return {"erro": f"Ferramenta desconhecida: {nome}"}


NOMES = [t["function"]["name"] for t in TOOLS]
