"""
Gerador de dados sintéticos de faturamento — billing-insights-agent.

100% sintético, seed determinística (42): qualquer pessoa que rodar este
script obtém exatamente o mesmo dataset. Nenhum dado real, nenhum dado da
Avanade ou de qualquer empresa.

Gera, em data/raw/:
  - customers.csv, products.csv, invoices.csv, invoice_items.csv, payments.csv
  - manifest.json (contagens e anomalias plantadas, para os testes)

Anomalias plantadas de propósito (para o pipeline detectar):
  - faturas duplicadas (mesmo cliente, mesma data, mesmo valor)
  - faturas com total divergente da soma dos itens
  - pagamentos acima do valor da fatura (overpayment)
  - faturas vencidas sem pagamento (decorrem do comportamento gerado)

Uso:
    python data/generate.py [--out data/raw] [--seed 42]
"""

from __future__ import annotations

import argparse
import csv
import json
import random
from datetime import date, timedelta
from pathlib import Path

# --- Constantes do dataset (usadas também pelos testes) ----------------------
SEED = 42
REFERENCE_DATE = date(2026, 1, 31)  # "hoje" para o cálculo de vencimento
N_CUSTOMERS = 120
N_PRODUCTS = 24
N_INVOICES = 2000
N_DUPLICATE_PAIRS = 12   # pares de faturas duplicadas plantadas
N_DIVERGENT = 15         # faturas com total divergente dos itens
N_OVERPAYMENTS = 8       # faturas com pagamento acima do total
N_CANCELLED = 5          # faturas canceladas (fora da receita)

FIRST_NAMES = [
    "Ana", "Bruno", "Carla", "Diego", "Eduarda", "Felipe", "Gabriela",
    "Henrique", "Isabela", "João", "Karina", "Lucas", "Mariana", "Nicolas",
    "Olivia", "Paulo", "Renata", "Thiago", "Vanessa", "Yuri",
]
LAST_NAMES = [
    "Silva", "Santos", "Oliveira", "Souza", "Rodrigues", "Ferreira",
    "Alves", "Pereira", "Lima", "Gomes", "Costa", "Ribeiro", "Martins",
    "Carvalho", "Almeida", "Lopes", "Soares", "Fernandes", "Vieira",
    "Barbosa",
]
COMPANY_SUFFIXES = ["Comércio", "Logística", "Tech", "Serviços", "Distribuidora",
                    "Consultoria", "Varejo", "Indústria", "Soluções", "Group"]
SEGMENTS = ["Varejo", "Atacado", "Serviços", "Indústria"]
CITIES = [("São Paulo", "SP"), ("Rio de Janeiro", "RJ"), ("Belo Horizonte", "MG"),
          ("Curitiba", "PR"), ("Porto Alegre", "RS"), ("Salvador", "BA"),
          ("Fortaleza", "CE"), ("Campinas", "SP"), ("Recife", "PE"),
          ("Florianópolis", "SC")]

PRODUCTS = [
    ("Licença ERP Standard", "Licenças", 1490.00),
    ("Licença ERP Premium", "Licenças", 4990.00),
    ("Licença BI Pro", "Licenças", 990.00),
    ("Módulo Fiscal NF-e", "Software", 790.00),
    ("Módulo Estoque", "Software", 690.00),
    ("Módulo Financeiro", "Software", 890.00),
    ("Servidor Rack 2U", "Hardware", 4290.00),
    ("Notebook Corporativo", "Hardware", 3590.00),
    ("Impressora Térmica", "Hardware", 549.00),
    ("Leitor Código de Barras", "Hardware", 349.00),
    ("Consultoria Implantação", "Consultoria", 2400.00),
    ("Consultoria Migração de Dados", "Consultoria", 3200.00),
    ("Treinamento Power BI", "Treinamento", 1190.00),
    ("Treinamento SQL Avançado", "Treinamento", 990.00),
    ("Suporte Técnico Mensal", "Suporte", 490.00),
    ("Suporte Premium 24x7", "Suporte", 1290.00),
    ("Backup em Nuvem 500GB", "Software", 299.00),
    ("Antivírus Corporativo", "Software", 199.00),
    ("Tablet PDV", "Hardware", 1890.00),
    ("Balança Comercial", "Hardware", 899.00),
    ("Auditoria de Dados", "Consultoria", 2800.00),
    ("Workshop IA Generativa", "Treinamento", 1490.00),
    ("Integração API Terceiros", "Consultoria", 2100.00),
    ("Monitoramento 24x7", "Suporte", 890.00),
]
PAYMENT_METHODS = ["boleto", "pix", "cartao", "transferencia"]


def _money(value: float) -> float:
    return round(value + 1e-9, 2)


def generate(out_dir: Path, seed: int = SEED) -> dict:
    rng = random.Random(seed)
    out_dir.mkdir(parents=True, exist_ok=True)

    # --- Clientes ------------------------------------------------------------
    customers = []
    for i in range(1, N_CUSTOMERS + 1):
        if i % 3 == 0:
            name = f"{rng.choice(LAST_NAMES)} {rng.choice(COMPANY_SUFFIXES)}"
        else:
            name = f"{rng.choice(FIRST_NAMES)} {rng.choice(LAST_NAMES)}"
        city, state = rng.choice(CITIES)
        customers.append({
            "customer_id": i,
            "name": name,
            "segment": rng.choice(SEGMENTS),
            "city": city,
            "state": state,
            "created_at": date(2024, 1, 1) + timedelta(days=rng.randrange(0, 365)),
        })

    # --- Produtos ------------------------------------------------------------
    products = [
        {"product_id": i + 1, "name": name, "category": cat, "unit_price": price}
        for i, (name, cat, price) in enumerate(PRODUCTS)
    ]
    assert len(products) == N_PRODUCTS

    # --- Faturas -------------------------------------------------------------
    invoices: list[dict] = []
    items: list[dict] = []
    payments: list[dict] = []
    item_id = 1
    payment_id = 1

    for inv_id in range(1, N_INVOICES + 1):
        customer = rng.choice(customers)
        # Distribuição ao longo de 2025, com leve sazonalidade (dezembro maior)
        month = rng.choices(range(1, 13), weights=[8, 8, 9, 8, 9, 8, 8, 8, 9, 9, 9, 10])[0]
        day = rng.randrange(1, 29)
        issue = date(2025, month, day)
        due = issue + timedelta(days=30)

        n_items = rng.choices([1, 2, 3, 4], weights=[40, 35, 18, 7])[0]
        chosen = rng.sample(products, k=n_items)
        total = 0.0
        for prod in chosen:
            qty = rng.choices([1, 2, 3, 5, 10], weights=[55, 25, 10, 5, 5])[0]
            line = _money(prod["unit_price"] * qty)
            items.append({
                "item_id": item_id,
                "invoice_id": inv_id,
                "product_id": prod["product_id"],
                "quantity": qty,
                "unit_price": prod["unit_price"],
                "line_total": line,
            })
            item_id += 1
            total = _money(total + line)

        invoices.append({
            "invoice_id": inv_id,
            "customer_id": customer["customer_id"],
            "issue_date": issue,
            "due_date": due,
            "status": "pendente",  # recalculado depois dos pagamentos
            "total_amount": total,
        })

        # Pagamentos: ~82% pagas integralmente, ~8% parciais, ~10% sem pagamento
        roll = rng.random()
        if roll < 0.82:
            pay_date = issue + timedelta(days=rng.randrange(0, 46))
            payments.append({
                "payment_id": payment_id,
                "invoice_id": inv_id,
                "payment_date": pay_date,
                "amount": total,
                "method": rng.choice(PAYMENT_METHODS),
            })
            payment_id += 1
        elif roll < 0.90:
            frac = rng.choice([0.5, 0.6, 0.7, 0.8, 0.9])
            pay_date = issue + timedelta(days=rng.randrange(0, 40))
            payments.append({
                "payment_id": payment_id,
                "invoice_id": inv_id,
                "payment_date": pay_date,
                "amount": _money(total * frac),
                "method": rng.choice(PAYMENT_METHODS),
            })
            payment_id += 1
        # else: sem pagamento

    # --- Anomalias plantadas --------------------------------------------------
    # 1) Faturas canceladas (5, fora da receita)
    cancelled_ids = set(rng.sample([inv["invoice_id"] for inv in invoices], N_CANCELLED))
    for inv in invoices:
        if inv["invoice_id"] in cancelled_ids:
            inv["status"] = "cancelado"

    # 2) Faturas duplicadas: cópia exata (mesmo cliente, data e valor), novo id
    base_for_dup = [inv for inv in invoices if inv["status"] != "cancelado"]
    dup_sources = rng.sample(base_for_dup, N_DUPLICATE_PAIRS)
    next_id = N_INVOICES + 1
    duplicate_invoice_ids = []
    for src in dup_sources:
        new_inv = dict(src)
        new_inv["invoice_id"] = next_id
        new_inv["status"] = "pendente"
        invoices.append(new_inv)
        duplicate_invoice_ids.append(next_id)
        for it in [x for x in items if x["invoice_id"] == src["invoice_id"]]:
            new_item = dict(it)
            new_item["item_id"] = item_id
            new_item["invoice_id"] = next_id
            items.append(new_item)
            item_id += 1
        next_id += 1
    # Duplicatas não recebem pagamento próprio (ficam pendentes/vencidas).

    # 3) Totais divergentes: altera o total sem tocar nos itens
    divergent_pool = [inv for inv in invoices
                      if inv["status"] != "cancelado"
                      and inv["invoice_id"] not in duplicate_invoice_ids]
    divergent_ids = []
    for inv in rng.sample(divergent_pool, N_DIVERGENT):
        delta = _money(inv["total_amount"] * rng.choice([0.05, 0.10, -0.07, 0.15]))
        inv["total_amount"] = _money(inv["total_amount"] + delta)
        divergent_ids.append(inv["invoice_id"])

    # 4) Overpayments: pagamento extra acima do total
    paid_pool = [inv for inv in invoices
                 if inv["status"] != "cancelado"
                 and any(p["invoice_id"] == inv["invoice_id"] for p in payments)]
    overpaid_ids = []
    for inv in rng.sample(paid_pool, N_OVERPAYMENTS):
        payments.append({
            "payment_id": payment_id,
            "invoice_id": inv["invoice_id"],
            "payment_date": inv["issue_date"] + timedelta(days=rng.randrange(1, 20)),
            "amount": _money(rng.uniform(10, 100)),
            "method": "pix",
        })
        payment_id += 1
        overpaid_ids.append(inv["invoice_id"])

    # --- Status final ----------------------------------------------------------
    paid_by_invoice: dict[int, float] = {}
    for p in payments:
        paid_by_invoice[p["invoice_id"]] = _money(
            paid_by_invoice.get(p["invoice_id"], 0.0) + p["amount"])
    for inv in invoices:
        if inv["status"] == "cancelado":
            continue
        paid = paid_by_invoice.get(inv["invoice_id"], 0.0)
        if paid >= inv["total_amount"] - 0.01:
            inv["status"] = "pago"
        elif inv["due_date"] < REFERENCE_DATE:
            inv["status"] = "vencido"
        else:
            inv["status"] = "pendente"

    # --- Escrita dos CSVs ------------------------------------------------------
    def _write_csv(filename: str, rows: list[dict], fieldnames: list[str]) -> None:
        with open(out_dir / filename, "w", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=fieldnames)
            writer.writeheader()
            for row in rows:
                writer.writerow({k: row[k] for k in fieldnames})

    _write_csv("customers.csv", customers,
               ["customer_id", "name", "segment", "city", "state", "created_at"])
    _write_csv("products.csv", products,
               ["product_id", "name", "category", "unit_price"])
    _write_csv("invoices.csv", invoices,
               ["invoice_id", "customer_id", "issue_date", "due_date", "status", "total_amount"])
    _write_csv("invoice_items.csv", items,
               ["item_id", "invoice_id", "product_id", "quantity", "unit_price", "line_total"])
    _write_csv("payments.csv", payments,
               ["payment_id", "invoice_id", "payment_date", "amount", "method"])

    total_invoices = len(invoices)
    total_items = len(items)
    total_payments = len(payments)
    gross = _money(sum(inv["total_amount"] for inv in invoices
                       if inv["status"] != "cancelado"))
    paid_total = _money(sum(p["amount"] for p in payments))
    overdue = sum(1 for inv in invoices if inv["status"] == "vencido")

    manifest = {
        "seed": seed,
        "reference_date": REFERENCE_DATE.isoformat(),
        "customers": len(customers),
        "products": len(products),
        "invoices": total_invoices,
        "invoice_items": total_items,
        "payments": total_payments,
        "cancelled_invoices": N_CANCELLED,
        "duplicate_pairs_planted": N_DUPLICATE_PAIRS,
        "duplicate_invoice_ids": duplicate_invoice_ids,
        "divergent_invoices_planted": N_DIVERGENT,
        "divergent_invoice_ids": sorted(divergent_ids),
        "overpayments_planted": N_OVERPAYMENTS,
        "overpaid_invoice_ids": sorted(overpaid_ids),
        "gross_revenue": gross,
        "total_paid": paid_total,
        "overdue_invoices": overdue,
    }
    (out_dir / "manifest.json").write_text(
        json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf-8")
    return manifest


def main() -> None:
    parser = argparse.ArgumentParser(description="Gera dados sintéticos de faturamento.")
    parser.add_argument("--out", default="data/raw", help="Diretório de saída dos CSVs")
    parser.add_argument("--seed", type=int, default=SEED)
    args = parser.parse_args()
    manifest = generate(Path(args.out), seed=args.seed)
    print(f"Clientes:   {manifest['customers']}")
    print(f"Produtos:   {manifest['products']}")
    print(f"Faturas:    {manifest['invoices']} "
          f"({N_INVOICES} base + {N_DUPLICATE_PAIRS} duplicatas plantadas)")
    print(f"Itens:      {manifest['invoice_items']}")
    print(f"Pagamentos: {manifest['payments']}")
    print(f"Receita bruta (sem canceladas): R$ {manifest['gross_revenue']:,.2f}")
    print(f"Total pago: R$ {manifest['total_paid']:,.2f}")
    print(f"Faturas vencidas: {manifest['overdue_invoices']}")
    print(f"Anomalias plantadas: {N_DUPLICATE_PAIRS} duplicatas, "
          f"{N_DIVERGENT} divergentes, {N_OVERPAYMENTS} overpayments")


if __name__ == "__main__":
    main()
