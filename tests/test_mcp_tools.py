"""Testes das ferramentas MCP (chamada direta + smoke test via stdio)."""

import os
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent

import mcp_server  # noqa: E402  (sys.path ajustado no conftest)


@pytest.fixture(autouse=True)
def _use_test_db(monkeypatch, dataset):
    monkeypatch.setenv("BILLING_DB", str(dataset["db_path"]))


def test_billing_summary_shape():
    result = mcp_server.billing_summary()
    assert result["invoices"] == 2007  # 2012 totais - 5 canceladas
    assert result["gross_revenue"] == 13449009.30
    assert result["anomalies_total"] == 254
    assert result["anomalies_by_type"]["duplicata"] == 24
    assert result["anomalies_by_type"]["total_divergente"] == 15
    assert set(result["anomalies_by_type"]) == {
        "duplicata", "total_divergente", "overpayment", "sem_pagamento"}


def test_billing_summary_month_filter():
    result = mcp_server.billing_summary(month="2025-06")
    assert result["month"] == "2025-06"
    assert result["invoices"] > 0
    assert result["invoices"] < 2012


def test_top_customers():
    result = mcp_server.top_customers(limit=5)
    customers = result["customers"]
    assert len(customers) == 5
    revenues = [c["total_revenue"] for c in customers]
    assert revenues == sorted(revenues, reverse=True)
    assert all(c["total_revenue"] > 0 for c in customers)


def test_overdue_invoices():
    result = mcp_server.overdue_invoices(limit=10)
    invoices = result["invoices"]
    assert len(invoices) == 10
    assert all(inv["outstanding_amount"] > 0 for inv in invoices)
    days = [inv["days_overdue"] for inv in invoices]
    assert days == sorted(days, reverse=True)


def test_find_anomalies_filter():
    result = mcp_server.find_anomalies(anomaly_type="total_divergente")
    assert len(result["anomalies"]) == 15
    assert all(a["anomaly_type"] == "total_divergente"
               for a in result["anomalies"])


def test_invoice_detail():
    result = mcp_server.invoice_detail(1)
    assert "invoice" in result and "items" in result and "payments" in result
    assert result["invoice"]["invoice_id"] == 1
    assert len(result["items"]) >= 1


def test_invoice_detail_not_found():
    result = mcp_server.invoice_detail(999999)
    assert "error" in result


def test_mcp_server_stdio_smoke():
    """Sobe o servidor via stdio e verifica que ele lista as ferramentas."""
    proc = subprocess.run(
        [sys.executable, str(ROOT / "scripts" / "smoke_mcp.py")],
        capture_output=True, text=True, timeout=60,
        env={**os.environ, "BILLING_DB": os.environ.get("BILLING_DB", "")},
    )
    assert proc.returncode == 0, proc.stdout + proc.stderr
    assert "Smoke test MCP: OK" in proc.stdout
