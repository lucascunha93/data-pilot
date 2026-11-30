"""Camada 5: o agente. Sem framework: um laço de function calling sobre a API do OpenRouter.

1. Manda a pergunta + a lista de ferramentas ao modelo.
2. Se o modelo pedir uma ferramenta, o Python executa e devolve o resultado.
3. Repete até o modelo responder em texto, usando só os números recebidos.
"""
from __future__ import annotations

import json
import os
from dataclasses import dataclass, field
from typing import Any, Callable, Optional

import pandas as pd
import requests
from dotenv import load_dotenv

from src import tools

load_dotenv()

OPENROUTER_URL = "https://openrouter.ai/api/v1/chat/completions"
MAX_PASSOS = 5

SYSTEM_PROMPT = """Você é o Data Pilot, assistente de análise de vendas de uma loja online (dados de 2025).
Regras:
- Nunca calcule nem invente números. Para qualquer número, chame uma ferramenta.
- Use exatamente os valores retornados pelas ferramentas, de preferência o campo "formatado".
- Se a pergunta não puder ser respondida com as ferramentas, diga isso com clareza.
- Responda em português do Brasil, de forma curta e direta, e diga quais filtros foram usados."""


class ErroLLM(RuntimeError):
    pass


@dataclass
class Resposta:
    texto: str
    chamadas: list[dict] = field(default_factory=list)  # [{nome, argumentos, resultado}]


def chamar_openrouter(messages: list[dict], tool_list: list[dict], model: Optional[str] = None,
                      api_key: Optional[str] = None, timeout: int = 60) -> dict:
    """Uma chamada à API (formato OpenAI). Devolve a 'message' da primeira escolha."""
    api_key = api_key or os.getenv("OPENROUTER_API_KEY")
    if not api_key:
        raise ErroLLM("OPENROUTER_API_KEY não configurada. Copie .env.example para .env e preencha a chave.")
    resp = requests.post(
        OPENROUTER_URL,
        headers={"Authorization": f"Bearer {api_key}", "Content-Type": "application/json",
                 "X-Title": "Data Pilot"},
        json={"model": model or os.getenv("OPENROUTER_MODEL", "openrouter/free"),
              "messages": messages, "tools": tool_list, "tool_choice": "auto", "temperature": 0},
        timeout=timeout,
    )
    if resp.status_code != 200:
        raise ErroLLM(f"OpenRouter respondeu {resp.status_code}: {resp.text[:300]}")
    dados = resp.json()
    if "error" in dados:
        raise ErroLLM(f"OpenRouter: {dados['error']}")
    return dados["choices"][0]["message"]


def perguntar(pergunta: str, df: pd.DataFrame, historico: Optional[list[dict]] = None,
              llm: Callable[[list[dict], list[dict]], dict] = chamar_openrouter) -> Resposta:
    """Responde uma pergunta usando as ferramentas. `llm` é injetável para testes."""
    messages: list[dict[str, Any]] = [{"role": "system", "content": SYSTEM_PROMPT}]
    messages += [m for m in (historico or []) if m.get("role") in {"user", "assistant"}][-6:]
    messages.append({"role": "user", "content": pergunta})
    chamadas: list[dict] = []

    for _ in range(MAX_PASSOS):
        msg = llm(messages, tools.TOOLS)
        tool_calls = msg.get("tool_calls") or []
        if not tool_calls:
            return Resposta(texto=(msg.get("content") or "").strip() or "Não consegui gerar uma resposta.",
                            chamadas=chamadas)

        messages.append({"role": "assistant", "content": msg.get("content") or "", "tool_calls": tool_calls})
        for tc in tool_calls:
            nome = tc["function"]["name"]
            argumentos = tc["function"].get("arguments") or "{}"
            try:
                resultado = tools.executar(nome, argumentos, df)
            except Exception as exc:  # argumento inválido vindo do modelo
                resultado = {"erro": f"Falha ao executar {nome}: {exc}"}
            chamadas.append({"nome": nome, "argumentos": json.loads(argumentos) if isinstance(argumentos, str)
                             else argumentos, "resultado": resultado})
            messages.append({"role": "tool", "tool_call_id": tc.get("id", nome), "name": nome,
                             "content": json.dumps(resultado, ensure_ascii=False, default=str)})

    return Resposta(texto="A pergunta exigiu passos demais. Tente reformular de forma mais direta.",
                    chamadas=chamadas)
