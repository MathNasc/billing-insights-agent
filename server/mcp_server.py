"""
Servidor MCP (Model Context Protocol) — billing-insights-agent.

Expõe os dados sintéticos de faturamento como ferramentas somente-leitura
para um agente (Claude, via agent/agent.py, ou qualquer cliente MCP).

Ferramentas:
  - billing_summary   — resumo geral (receita, pagos, vencidos, anomalias)
  - top_customers     — maiores clientes por receita
  - overdue_invoices  — faturas vencidas com saldo a receber
  - find_anomalies    — anomalias detectadas pelas views (com filtro por tipo)
  - invoice_detail    — detalhe de uma fatura (itens, pagamentos, saldo)

Guardrails: o servidor SÓ LÊ o SQLite. Nenhuma ferramenta escreve,
atualiza ou apaga dados — anomalias são sinalizadas, nunca corrigidas.

Uso:
    python server/mcp_server.py            # stdio (para clientes MCP)
    BILLING_DB=/caminho/billing.db python server/mcp_server.py

Inspecionar as ferramentas sem chave de API:
    python scripts/smoke_mcp.py
"""

from __future__ import annotations

import json
import os
import sqlite3
from pathlib import Path

from mcp.server.fastmcp import FastMCP

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_DB = ROOT / "data" / "billing.db"
REFERENCE_DATE = "2026-01-31"

mcp = FastMCP("billing-insights")


def _db_path() -> Path:
    return Path(os.environ.get("BILLING_DB", DEFAULT_DB))


def _connect() -> sqlite3.Connection:
    db = _db_path()
    if not db.exists():
        raise FileNotFoundError(
            f"Banco não encontrado: {db}. Gere os dados com "
            "`python data/generate.py` e carregue com `python data/load.py`."
        )
    conn = sqlite3.connect(db)
    conn.row_factory = sqlite3.Row
    return conn


def _rows(query: str, params: tuple = ()) -> list[dict]:
    with _connect() as conn:
        return [dict(r) for r in conn.execute(query, params)]


def _one(query: str, params: tuple = ()) -> dict:
    rows = _rows(query, params)
    return rows[0] if rows else {}


@mcp.tool()
def billing_summary(month: str | None = None) -> dict:
    """Resumo do faturamento. `month` opcional no formato 'YYYY-MM' (ex.: '2025-06').

    Retorna total de faturas, receita bruta, valor pago, faturas vencidas
    e total de anomalias detectadas.
    """
    month_filter = "AND strftime('%Y-%m', issue_date) = ?" if month else ""
    params: tuple = (month,) if month else ()
    totals = _one(
        f"""SELECT COUNT(*) AS invoices,
                   ROUND(SUM(total_amount), 2) AS gross_revenue,
                   SUM(CASE WHEN status = 'pago' THEN 1 ELSE 0 END) AS paid_invoices,
                   SUM(CASE WHEN status = 'vencido' THEN 1 ELSE 0 END) AS overdue_invoices,
                   SUM(CASE WHEN status = 'pendente' THEN 1 ELSE 0 END) AS pending_invoices
            FROM invoices
            WHERE status <> 'cancelado' {month_filter}""",
        params,
    )
    paid = _one("SELECT ROUND(SUM(amount), 2) AS total_paid FROM payments")
    anomalies = _one("SELECT COUNT(*) AS total FROM vw_anomalies")
    by_type = _rows(
        "SELECT anomaly_type, COUNT(*) AS n FROM vw_anomalies GROUP BY 1 ORDER BY 1")
    return {
        "month": month or "2025 (ano todo)",
        "reference_date": REFERENCE_DATE,
        **totals,
        "total_paid": paid.get("total_paid"),
        "anomalies_total": anomalies.get("total"),
        "anomalies_by_type": {r["anomaly_type"]: r["n"] for r in by_type},
    }


@mcp.tool()
def top_customers(limit: int = 10) -> dict:
    """Os N maiores clientes por receita (padrão: 10)."""
    limit = max(1, min(limit, 50))
    return {"customers": _rows(
        "SELECT * FROM vw_top_customers LIMIT ?", (limit,))}


@mcp.tool()
def overdue_invoices(limit: int = 20) -> dict:
    """Faturas vencidas com saldo a receber, ordenadas por dias de atraso."""
    limit = max(1, min(limit, 50))
    return {"reference_date": REFERENCE_DATE,
            "invoices": _rows("SELECT * FROM vw_overdue LIMIT ?", (limit,))}


@mcp.tool()
def find_anomalies(anomaly_type: str | None = None, limit: int = 50) -> dict:
    """Anomalias detectadas. `anomaly_type`: duplicata, total_divergente,
    overpayment ou sem_pagamento. Sem filtro, retorna todos os tipos."""
    limit = max(1, min(limit, 100))
    if anomaly_type:
        rows = _rows(
            "SELECT * FROM vw_anomalies WHERE anomaly_type = ? LIMIT ?",
            (anomaly_type, limit))
    else:
        rows = _rows("SELECT * FROM vw_anomalies LIMIT ?", (limit,))
    return {"anomalies": rows}


@mcp.tool()
def invoice_detail(invoice_id: int) -> dict:
    """Detalhe de uma fatura: dados, itens, pagamentos, saldo e anomalias."""
    invoice = _one("SELECT * FROM vw_invoice_summary WHERE invoice_id = ?",
                   (invoice_id,))
    if not invoice:
        return {"error": f"Fatura {invoice_id} não encontrada."}
    customer = _one(
        "SELECT customer_id, name, segment, city, state FROM customers "
        "WHERE customer_id = ?", (invoice["customer_id"],))
    items = _rows(
        """SELECT ii.product_id, p.name AS product, p.category,
                  ii.quantity, ii.unit_price, ii.line_total
           FROM invoice_items ii JOIN products p ON p.product_id = ii.product_id
           WHERE ii.invoice_id = ?""", (invoice_id,))
    payments = _rows(
        "SELECT payment_id, payment_date, amount, method FROM payments "
        "WHERE invoice_id = ? ORDER BY payment_date", (invoice_id,))
    anomalies = _rows(
        "SELECT anomaly_type, description FROM vw_anomalies WHERE invoice_id = ?",
        (invoice_id,))
    return {"invoice": invoice, "customer": customer, "items": items,
            "payments": payments, "anomalies": anomalies}


def main() -> None:
    mcp.run()


if __name__ == "__main__":
    main()
