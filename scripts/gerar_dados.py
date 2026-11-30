"""Gera data/raw/sales.csv: vendas fictícias de uma loja online em 2025.

O arquivo sai "sujo" de propósito, como uma planilha real exportada de sistema:
- datas em dois formatos (2025-03-14 e 14/03/2025);
- status escritos de jeitos diferentes ("Concluído", "concluido ", "CANCELADO"...);
- preços com vírgula decimal em parte das linhas;
- cerca de 2% de linhas duplicadas.

Uso:
    python scripts/gerar_dados.py
"""
from __future__ import annotations

import csv
import random
from datetime import date, timedelta
from pathlib import Path

SEED = 42
N_PEDIDOS = 3000
SAIDA = Path(__file__).resolve().parents[1] / "data" / "raw" / "sales.csv"

PRODUTOS = {
    "Eletrônicos": [("Fone Bluetooth", 189.90), ("Smartwatch", 549.00), ("Caixa de Som Portátil", 299.90),
                    ("Smartphone 128GB", 1899.00), ("Tablet 10 polegadas", 1299.00)],
    "Informática": [("Notebook 15 polegadas", 3599.00), ("Mouse Sem Fio", 89.90), ("Teclado Mecânico", 349.90),
                    ("Monitor 24 polegadas", 899.00), ("SSD 1TB", 429.90)],
    "Casa": [("Luminária LED", 119.90), ("Jogo de Panelas", 459.90), ("Aspirador Vertical", 699.00),
             ("Cafeteira Elétrica", 239.90)],
    "Esportes": [("Tênis de Corrida", 399.90), ("Bicicleta Ergométrica", 1299.00), ("Kit Halteres", 249.90),
                 ("Garrafa Térmica", 79.90)],
    "Moda": [("Jaqueta Corta-vento", 279.90), ("Mochila Urbana", 189.90), ("Óculos de Sol", 159.90),
             ("Relógio Analógico", 329.90)],
}
PESO_CATEGORIA = {"Eletrônicos": 0.26, "Informática": 0.22, "Casa": 0.20, "Esportes": 0.16, "Moda": 0.16}

CIDADES = [("São Paulo", "SP", 0.22), ("Rio de Janeiro", "RJ", 0.13), ("Belo Horizonte", "MG", 0.09),
           ("Curitiba", "PR", 0.08), ("Porto Alegre", "RS", 0.07), ("Salvador", "BA", 0.07),
           ("Brasília", "DF", 0.07), ("Recife", "PE", 0.06), ("Fortaleza", "CE", 0.06),
           ("Florianópolis", "SC", 0.05), ("Criciúma", "SC", 0.04), ("Goiânia", "GO", 0.06)]

STATUS = [("concluido", 0.84), ("cancelado", 0.11), ("pendente", 0.05)]
GRAFIAS = {
    "concluido": ["Concluído", "concluido", "CONCLUIDO", "Concluido ", " concluído"],
    "cancelado": ["Cancelado", "cancelado", "CANCELADO", " Cancelado "],
    "pendente": ["Pendente", "pendente", "PENDENTE"],
}
# Vendas sobem no fim do ano (Black Friday e Natal)
PESO_MES = {1: 0.8, 2: 0.75, 3: 0.85, 4: 0.85, 5: 0.95, 6: 0.9, 7: 0.95, 8: 1.0, 9: 0.95, 10: 1.05, 11: 1.5, 12: 1.45}


def escolher(rng: random.Random, pares):
    itens, pesos = zip(*pares)
    return rng.choices(itens, weights=pesos, k=1)[0]


def sortear_data(rng: random.Random) -> date:
    mes = escolher(rng, PESO_MES.items())
    inicio = date(2025, mes, 1)
    fim = date(2025 + (mes == 12), (mes % 12) + 1, 1)
    return inicio + timedelta(days=rng.randrange((fim - inicio).days))


def main() -> None:
    rng = random.Random(SEED)
    clientes = [f"C{n:04d}" for n in range(1, 901)]
    linhas = []
    for i in range(1, N_PEDIDOS + 1):
        categoria = escolher(rng, PESO_CATEGORIA.items())
        produto, preco_base = rng.choice(PRODUTOS[categoria])
        cidade, uf, _ = rng.choices(CIDADES, weights=[c[2] for c in CIDADES], k=1)[0]
        dia = sortear_data(rng)
        preco = round(preco_base * rng.uniform(0.92, 1.05), 2)
        status = escolher(rng, STATUS)
        linhas.append({
            "order_id": f"P{i:05d}",
            "order_date": dia.isoformat() if rng.random() < 0.8 else dia.strftime("%d/%m/%Y"),
            "customer_id": rng.choice(clientes),
            "city": cidade,
            "state": uf,
            "category": categoria,
            "product": produto,
            "quantity": rng.choices([1, 2, 3, 4], weights=[0.62, 0.25, 0.09, 0.04], k=1)[0],
            "unit_price": f"{preco:.2f}" if rng.random() < 0.85 else f"{preco:.2f}".replace(".", ","),
            "status": rng.choice(GRAFIAS[status]),
        })

    duplicadas = rng.sample(linhas, k=int(N_PEDIDOS * 0.02))
    linhas.extend(dict(l) for l in duplicadas)
    rng.shuffle(linhas)

    SAIDA.parent.mkdir(parents=True, exist_ok=True)
    with SAIDA.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=list(linhas[0].keys()))
        writer.writeheader()
        writer.writerows(linhas)
    print(f"{len(linhas)} linhas gravadas em {SAIDA}")


if __name__ == "__main__":
    main()
