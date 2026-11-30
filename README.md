# Data Pilot · Análise inteligente de dados com agentes de IA

Painel de vendas em Python que também conversa: você pergunta em português, e um agente de IA responde com as métricas que o **código calculou**. O modelo escolhe sozinho qual função chamar (*function calling*) e só explica o resultado.

> **Regra do projeto:** o Python calcula, a IA só explica. Por isso dá para usar um modelo gratuito sem que ele invente números.

Projeto do desafio **Data Pilot** da DIO (trilha Santander · Dados com Python e IA).

## Prints

O app rodando localmente com `streamlit run app.py`.

**Painel com a base completa**
![Painel](docs/prints/01_painel.jpg)

**Painel filtrado pela categoria Eletrônicos**
![Painel filtrado por Eletrônicos](docs/prints/02_painel_eletronicos.jpg)

**Conversa: os números do chat são os mesmos do painel** (ticket médio R$ 1.307,58 e cancelamento de 11,97% em Eletrônicos)
![Conversa](docs/prints/03_conversa.jpg)

**Uma pergunta, duas ferramentas:** o modelo chamou `resumo_periodo(2025-11-01, 2025-11-30)` e `top_cidades(n=3)`, e o expansor mostra os argumentos e o resultado de cada uma
![Ferramentas usadas](docs/prints/04_conversa_ferramentas.jpg)

---

## O que o Data Pilot faz

A aplicação tem dois menus:

| Menu | O que mostra |
|---|---|
| **Painel** | Receita total, pedidos, ticket médio, clientes únicos, taxa de cancelamento e receita média por cliente, mais os gráficos de receita por mês e das 5 cidades que mais vendem. Filtra por **categoria** e por **período**. |
| **Conversa com os dados** | Chat em português. O modelo decide qual ferramenta chamar, o Python executa e o modelo responde com os números recebidos. Cada resposta mostra as **ferramentas usadas** e os argumentos, para conferir que o número veio do código. |

### De onde vêm os dados

`data/raw/sales.csv` tem **3.060 linhas** de vendas fictícias de uma loja online em 2025: 5 categorias, 12 cidades e 900 clientes. A base foi gerada por [`scripts/gerar_dados.py`](scripts/gerar_dados.py) (semente fixa, então o resultado é sempre o mesmo) e sai **suja de propósito**, como uma exportação real:

- datas em dois formatos (`2025-03-14` e `14/03/2025`);
- status escritos de vários jeitos (`Concluído`, `concluido `, `CANCELADO`...);
- preços com vírgula decimal em parte das linhas;
- 2% de linhas duplicadas.

A limpeza ([`src/data_prep.py`](src/data_prep.py)) converte as datas, padroniza o status, remove os duplicados e cria a coluna `revenue = quantity × unit_price`. O resultado é salvo em `data/processed/sales_clean.csv`, com `;` como separador e vírgula como decimal, e lido do mesmo jeito. Ficam **3.000 pedidos**: 2.507 concluídos, 351 cancelados e 142 pendentes.

## Arquitetura

O projeto é montado em camadas e não usa framework de agentes:

```
data/raw/sales.csv
      │  src/data_prep.py     limpeza (pandas)
      ▼
data/processed/sales_clean.csv
      │  src/metrics.py       uma função por pergunta de negócio (só pedidos concluídos)
      ▼
 ┌────┴──────────────┐
 │                   │
app.py (Painel)    src/tools.py   ferramentas: nome + descrição + parâmetros
Streamlit+Plotly     │
                   src/agent.py   laço de function calling no OpenRouter
                     │
                   app.py (Conversa)
```

| Arquivo | Papel |
|---|---|
| `scripts/gerar_dados.py` | Gera o `sales.csv` bruto |
| `src/data_prep.py` | Limpa e salva o CSV processado |
| `src/metrics.py` | Métricas: receita, pedidos, ticket, clientes, cancelamento, receita por mês e as melhorias |
| `src/tools.py` | Lista de ferramentas (schema JSON) e `executar(nome, argumentos)` |
| `src/agent.py` | Chamada ao OpenRouter e laço que executa as ferramentas pedidas pelo modelo |
| `app.py` | Interface Streamlit com os dois menus |
| `tests/test_data_pilot.py` | 16 testes: limpeza, métricas, ferramentas e agente com um modelo simulado |

## Como instalar e rodar

Pré-requisito: Python 3.10 ou mais novo.

```bash
git clone https://github.com/lucascunha93/data-pilot.git
cd data-pilot
python -m venv .venv
# Windows: .venv\Scripts\activate   |   Linux/Mac: source .venv/bin/activate
pip install -r requirements.txt
```

### Configurar o `.env`

1. Crie uma conta gratuita em [openrouter.ai](https://openrouter.ai) e gere uma chave em **Keys**.
2. Copie o exemplo e coloque a sua chave:

```bash
cp .env.example .env        # Windows: copy .env.example .env
```

```env
OPENROUTER_API_KEY=sk-or-v1-...
OPENROUTER_MODEL=openrouter/free
```

O `.env` está no `.gitignore`; só o `.env.example` vai para o repositório.

### Rodar

```bash
python scripts/gerar_dados.py   # opcional: o sales.csv já vem no repositório
python -m src.data_prep         # opcional: o app gera o CSV limpo se ele não existir
streamlit run app.py
```

> Use `streamlit run app.py`, não `python app.py`.

Para rodar os testes, que não precisam de chave:

```bash
pytest -q
```

## Ferramentas que o modelo pode chamar

Todas as ferramentas, exceto `listar_categorias`, aceitam os filtros opcionais `categoria`, `data_inicio` e `data_fim` (AAAA-MM-DD).

| Ferramenta | Responde a perguntas como |
|---|---|
| `receita_total` | "Quanto a loja faturou?" |
| `total_pedidos` | "Quantos pedidos tivemos em Moda?" |
| `ticket_medio` | "Qual o ticket médio de Eletrônicos?" |
| `clientes_unicos` | "Quantos clientes compraram?" |
| `taxa_cancelamento` | "Qual a taxa de cancelamento?" |
| `receita_por_mes` | "Qual foi o melhor mês?" |
| `receita_media_por_cliente` ⭐ | "Quanto cada cliente gasta em média?" |
| `top_cidades` ⭐ (parâmetro `n`) | "Quais as 5 cidades que mais vendem?" |
| `resumo_periodo` ⭐ (parâmetros `data_inicio` e `data_fim` obrigatórios) | "Como foi novembro?", "E o primeiro trimestre?" |
| `listar_categorias` | "Quais categorias existem?" |

⭐ = melhoria minha.

Como funciona uma pergunta:

1. O app envia a pergunta, um *system prompt* ("nunca calcule, sempre chame uma ferramenta") e a lista `TOOLS` ao modelo.
2. O modelo devolve `tool_calls` com o nome da função e os argumentos.
3. `tools.executar()` roda a função em pandas e devolve JSON com o valor bruto e o valor já formatado (`R$ 1.234,56`).
4. O resultado volta ao modelo como mensagem `tool`, e o laço se repete (até 5 passos) até vir uma resposta em texto.

## Melhorias que escolhi

Fiz os quatro caminhos sugeridos no fim das aulas:

1. **Métrica nova: receita média por cliente.** Fica no painel (card) e no chat (ferramenta `receita_media_por_cliente`).
2. **Gráfico novo: as 5 cidades que mais vendem.** Fica no painel (barras horizontais) e no chat (`top_cidades`, com o parâmetro `n`).
3. **Intenção nova com parâmetro de período: `resumo_periodo(data_inicio, data_fim)`.** O modelo converte "novembro" ou "primeiro trimestre" em datas. O painel ganhou um filtro de período e todas as métricas passaram a aceitar categoria e datas.
4. **Portfólio:** este README, os prints em [`docs/prints`](docs/prints), 16 testes automatizados e o expansor "Ferramentas usadas" no chat, que mostra de onde veio cada número.

### Os números do chat batem com os do painel

O painel e as ferramentas chamam as mesmas funções de `src/metrics.py`, com os mesmos filtros. O teste `test_numeros_do_chat_batem_com_o_painel` garante isso. Na base completa:

| Métrica | Valor |
|---|---|
| Receita total | R$ 2.537.152,63 |
| Pedidos concluídos | 2.507 |
| Ticket médio | R$ 1.012,03 |
| Clientes únicos | 836 |
| Taxa de cancelamento | 11,70% |
| Receita média por cliente | R$ 3.034,87 |

## Limitações

- O modelo gratuito (`openrouter/free`) tem limite de uso e velocidade variável, então às vezes uma resposta falha. O app mostra um aviso e basta perguntar de novo.
- Se trocar de modelo em `OPENROUTER_MODEL`, confira no OpenRouter se ele suporta **tool calling**.
- Os dados são fictícios e servem para demonstrar o padrão. Para usar outra base, basta adaptar `src/data_prep.py`; as camadas de cima não mudam.
