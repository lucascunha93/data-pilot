"""Testes da lógica do Data Pilot (sem chamar a API de verdade).

    pytest -q
"""
import json

import pandas as pd
import pytest

from src import agent, metrics, tools
from src.data_prep import carregar_limpo, limpar, padronizar_status


@pytest.fixture(scope="session")
def df():
    return carregar_limpo()


# ------------------------------------------------------------------ limpeza
def test_status_padronizado():
    s = pd.Series([" Concluído", "CONCLUIDO", "concluido ", "Cancelado ", "PENDENTE"])
    assert padronizar_status(s).tolist() == ["concluido", "concluido", "concluido", "cancelado", "pendente"]


def test_limpeza_datas_precos_duplicados():
    bruto = pd.DataFrame({
        "order_id": ["P1", "P1", "P2"], "order_date": ["2025-03-14", "2025-03-14", "15/04/2025"],
        "customer_id": ["C1", "C1", "C2"], "city": ["A", "A", "B"], "state": ["SP", "SP", "RJ"],
        "category": ["Casa", "Casa", "Moda"], "product": ["x", "x", "y"], "quantity": ["2", "2", "1"],
        "unit_price": ["10.50", "10.50", "7,25"], "status": ["Concluído", "Concluído", " CANCELADO"],
    })
    limpo = limpar(bruto)
    assert len(limpo) == 2
    assert limpo["order_date"].dt.strftime("%Y-%m-%d").tolist() == ["2025-03-14", "2025-04-15"]
    assert limpo["revenue"].tolist() == [21.0, 7.25]


def test_csv_limpo_sem_duplicados_e_tipos(df):
    assert df["order_id"].is_unique
    assert pd.api.types.is_datetime64_any_dtype(df["order_date"])
    assert set(df["status"]) <= {"concluido", "cancelado", "pendente"}


# ------------------------------------------------------------------ métricas
def test_metricas_consideram_so_concluidos(df):
    ok = df[df["status"] == "concluido"]
    assert metrics.receita_total(df) == round(ok["revenue"].sum(), 2)
    assert metrics.total_pedidos(df) == ok["order_id"].nunique()
    assert metrics.ticket_medio(df) == round(ok["revenue"].sum() / ok["order_id"].nunique(), 2)
    assert metrics.clientes_unicos(df) == ok["customer_id"].nunique()


def test_receita_por_mes_soma_igual_total(df):
    assert metrics.receita_por_mes(df)["receita"].sum() == pytest.approx(metrics.receita_total(df), abs=0.05)
    assert len(metrics.receita_por_mes(df)) == 12


def test_filtros_categoria_e_periodo(df):
    total = metrics.receita_total(df)
    por_cat = sum(metrics.receita_total(df, categoria=c) for c in metrics.categorias(df))
    assert por_cat == pytest.approx(total, abs=0.05)
    s1 = metrics.receita_total(df, data_inicio="2025-01-01", data_fim="2025-06-30")
    s2 = metrics.receita_total(df, data_inicio="2025-07-01", data_fim="2025-12-31")
    assert s1 + s2 == pytest.approx(total, abs=0.05)


def test_receita_media_por_cliente(df):
    esperado = round(metrics.receita_total(df) / metrics.clientes_unicos(df), 2)
    assert metrics.receita_media_por_cliente(df) == esperado


def test_top_cidades_ordenado(df):
    top = metrics.top_cidades(df, n=5)
    assert len(top) == 5 and top["receita"].is_monotonic_decreasing


def test_brl():
    assert metrics.brl(1234567.8) == "R$ 1.234.567,80"


# ------------------------------------------------------------- ferramentas
def test_toda_ferramenta_tem_schema_valido(df):
    for t in tools.TOOLS:
        fn = t["function"]
        assert fn["name"] and len(fn["description"]) > 20
        assert fn["parameters"]["type"] == "object"
        assert "erro" not in tools.executar(fn["name"], {"data_inicio": "2025-01-01", "data_fim": "2025-12-31"}
                                           if fn["name"] == "resumo_periodo" else {}, df)


def test_numeros_do_chat_batem_com_o_painel(df):
    painel = metrics.resumo(df, categoria="Eletrônicos")
    assert tools.executar("receita_total", {"categoria": "Eletrônicos"}, df)["valor"] == painel["receita_total"]
    assert tools.executar("ticket_medio", '{"categoria": "Eletrônicos"}', df)["valor"] == painel["ticket_medio"]
    assert tools.executar("taxa_cancelamento", {"categoria": "Eletrônicos"}, df)["valor_pct"] == \
        painel["taxa_cancelamento_pct"]


def test_ferramenta_com_periodo(df):
    r = tools.executar("resumo_periodo", {"data_inicio": "2025-11-01", "data_fim": "2025-11-30"}, df)
    assert r["receita_total"] == metrics.receita_total(df, data_inicio="2025-11-01", data_fim="2025-11-30")


# -------------------------------------------------------------------- agente
class LLMFalso:
    """Simula o modelo: na 1ª chamada pede uma ferramenta, na 2ª responde com o número recebido."""

    def __init__(self, nome, argumentos):
        self.nome, self.argumentos, self.vistas = nome, argumentos, []

    def __call__(self, messages, tool_list):
        self.vistas.append(messages)
        assert {t["function"]["name"] for t in tool_list} == set(tools.NOMES)
        ultima = messages[-1]
        if ultima["role"] == "tool":
            dado = json.loads(ultima["content"])
            return {"role": "assistant", "content": f"A receita foi {dado['formatado']}."}
        return {"role": "assistant", "content": None, "tool_calls": [{
            "id": "call_1", "type": "function",
            "function": {"name": self.nome, "arguments": json.dumps(self.argumentos)}}]}


def test_agente_executa_ferramenta_pedida_pelo_modelo(df):
    llm = LLMFalso("receita_total", {"categoria": "Casa"})
    resp = agent.perguntar("Quanto vendemos em Casa?", df, llm=llm)
    esperado = metrics.brl(metrics.receita_total(df, categoria="Casa"))
    assert resp.chamadas[0]["nome"] == "receita_total"
    assert resp.chamadas[0]["argumentos"] == {"categoria": "Casa"}
    assert esperado in resp.texto
    assert len(llm.vistas) == 2


def test_agente_sem_ferramenta_responde_direto(df):
    resp = agent.perguntar("Oi", df, llm=lambda m, t: {"role": "assistant", "content": "Olá!"})
    assert resp.texto == "Olá!" and resp.chamadas == []


def test_agente_ferramenta_desconhecida_nao_quebra(df):
    llm = LLMFalso("previsao_2030", {})
    calls = []

    def fake(messages, tool_list):
        if messages[-1]["role"] == "tool":
            calls.append(json.loads(messages[-1]["content"]))
            return {"role": "assistant", "content": "Não sei responder isso."}
        return llm(messages, tool_list)

    resp = agent.perguntar("E em 2030?", df, llm=fake)
    assert "erro" in calls[0] and resp.texto == "Não sei responder isso."


def test_sem_chave_da_erro_claro(monkeypatch):
    monkeypatch.delenv("OPENROUTER_API_KEY", raising=False)
    with pytest.raises(agent.ErroLLM, match="OPENROUTER_API_KEY"):
        agent.chamar_openrouter([{"role": "user", "content": "oi"}], tools.TOOLS)
