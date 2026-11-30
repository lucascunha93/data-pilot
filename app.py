"""Camada 3 + 5: interface do Data Pilot.

Rode com:
    streamlit run app.py
"""
from __future__ import annotations

from datetime import date

import pandas as pd
import plotly.express as px
import streamlit as st

from src import agent, metrics
from src.data_prep import carregar_limpo

st.set_page_config(page_title="Data Pilot", page_icon="📊", layout="wide")


@st.cache_data
def dados() -> pd.DataFrame:
    return carregar_limpo()


df = dados()

st.sidebar.title("📊 Data Pilot")
st.sidebar.caption("Painel de vendas que também conversa.")
menu = st.sidebar.radio("Menu", ["Painel", "Conversa com os dados"], label_visibility="collapsed")
st.sidebar.divider()
st.sidebar.caption("O Python calcula, a IA só explica.")


# --------------------------------------------------------------------- painel
def painel() -> None:
    st.title("Painel de vendas · 2025")

    c1, c2 = st.columns([1, 2])
    categoria = c1.selectbox("Categoria", ["Todas"] + metrics.categorias(df))
    minimo, maximo = df["order_date"].min().date(), df["order_date"].max().date()
    periodo = c2.date_input("Período", value=(minimo, maximo), min_value=minimo, max_value=maximo,
                            format="DD/MM/YYYY")
    inicio, fim = (periodo if isinstance(periodo, tuple) and len(periodo) == 2 else (minimo, maximo))
    filtros = {"categoria": None if categoria == "Todas" else categoria,
               "data_inicio": str(inicio), "data_fim": str(fim)}

    r = metrics.resumo(df, **filtros)
    k1, k2, k3 = st.columns(3)
    k1.metric("Receita total", metrics.brl(r["receita_total"]))
    k2.metric("Pedidos concluídos", f"{r['total_pedidos']:,}".replace(",", "."))
    k3.metric("Ticket médio", metrics.brl(r["ticket_medio"]))
    k4, k5, k6 = st.columns(3)
    k4.metric("Clientes únicos", f"{r['clientes_unicos']:,}".replace(",", "."))
    k5.metric("Taxa de cancelamento", f"{r['taxa_cancelamento_pct']:.2f}%".replace(".", ","))
    k6.metric("Receita média por cliente", metrics.brl(r["receita_media_por_cliente"]))

    g1, g2 = st.columns([3, 2])
    mensal = metrics.receita_por_mes(df, **filtros)
    fig = px.bar(mensal, x="mes", y="receita", text_auto=".3s",
                 labels={"mes": "Mês", "receita": "Receita (R$)"}, title="Receita por mês")
    fig.update_traces(marker_color="#4C72B0")
    fig.update_layout(yaxis_tickprefix="R$ ", margin=dict(t=50, b=10))
    g1.plotly_chart(fig, use_container_width=True)

    cidades = metrics.top_cidades(df, n=5, **filtros).sort_values("receita")
    fig2 = px.bar(cidades, x="receita", y="cidade", orientation="h", text_auto=".3s",
                  labels={"receita": "Receita (R$)", "cidade": ""}, title="5 cidades que mais vendem")
    fig2.update_traces(marker_color="#DD8452")
    fig2.update_layout(xaxis_tickprefix="R$ ", margin=dict(t=50, b=10))
    g2.plotly_chart(fig2, use_container_width=True)

    with st.expander("Ver dados filtrados"):
        st.dataframe(metrics.filtrar(df, **filtros), use_container_width=True, hide_index=True)


# ------------------------------------------------------------------- conversa
EXEMPLOS = [
    "Qual foi a receita total?",
    "Qual o ticket médio da categoria Eletrônicos?",
    "Quais as 5 cidades que mais vendem?",
    "Como foi o mês de novembro de 2025?",
    "Qual a taxa de cancelamento de Moda?",
    "Quanto cada cliente gasta em média?",
]


def conversa() -> None:
    st.title("Conversa com os dados")
    st.caption("Pergunte em português. O modelo escolhe qual função chamar e responde com os números "
               "calculados pelo Python. Modelo: `" + (agent.os.getenv("OPENROUTER_MODEL") or "openrouter/free") + "`")

    if "historico" not in st.session_state:
        st.session_state.historico = []

    with st.expander("Exemplos de perguntas"):
        for e in EXEMPLOS:
            st.markdown(f"- {e}")

    for m in st.session_state.historico:
        with st.chat_message(m["role"]):
            st.markdown(m["content"])
            if m.get("chamadas"):
                with st.expander("Ferramentas usadas"):
                    st.json(m["chamadas"])

    pergunta = st.chat_input("Ex.: Qual foi a receita de Informática no primeiro trimestre?")
    if not pergunta:
        return

    with st.chat_message("user"):
        st.markdown(pergunta)
    with st.chat_message("assistant"):
        with st.spinner("Consultando os dados..."):
            try:
                resp = agent.perguntar(pergunta, df, st.session_state.historico)
                texto, chamadas = resp.texto, resp.chamadas
            except agent.ErroLLM as e:
                texto, chamadas = f"⚠️ {e}", []
            except Exception as e:  # rede, limite do modelo gratuito etc.
                texto, chamadas = f"⚠️ O modelo não respondeu agora ({type(e).__name__}). Tente de novo.", []
        st.markdown(texto)
        if chamadas:
            with st.expander("Ferramentas usadas"):
                st.json(chamadas)

    st.session_state.historico += [{"role": "user", "content": pergunta},
                                   {"role": "assistant", "content": texto, "chamadas": chamadas}]


if menu == "Painel":
    painel()
else:
    conversa()
