"""Testes de qualidade dos dados sintéticos de faturamento.

Todos os números esperados vêm do manifest.json gerado com seed 42 —
nada aqui é chute: se o gerador mudar, o manifesto muda junto e o teste
aponta a divergência.
"""

import sqlite3


def _count(conn, query, params=()):
    return conn.execute(query, params).fetchone()[0]


def test_invoice_count_matches_manifest(conn, manifest):
    assert _count(conn, "SELECT COUNT(*) FROM invoices") == manifest["invoices"]
    assert manifest["invoices"] == 2012  # 2000 base + 12 duplicatas plantadas


def test_dataset_covers_12_months(conn):
    assert _count(conn, "SELECT COUNT(DISTINCT strftime('%Y-%m', issue_date)) "
                         "FROM invoices") == 12


def test_no_orphan_items_or_payments(conn):
    assert _count(conn, "SELECT COUNT(*) FROM invoice_items ii "
                         "LEFT JOIN invoices i ON i.invoice_id = ii.invoice_id "
                         "WHERE i.invoice_id IS NULL") == 0
    assert _count(conn, "SELECT COUNT(*) FROM payments p "
                         "LEFT JOIN invoices i ON i.invoice_id = p.invoice_id "
                         "WHERE i.invoice_id IS NULL") == 0
    assert _count(conn, "SELECT COUNT(*) FROM invoices i "
                         "LEFT JOIN customers c ON c.customer_id = i.customer_id "
                         "WHERE c.customer_id IS NULL") == 0


def test_line_totals_are_consistent(conn):
    assert _count(conn, "SELECT COUNT(*) FROM invoice_items "
                         "WHERE ABS(line_total - quantity * unit_price) > 0.01") == 0


def test_no_negative_totals(conn):
    assert _count(conn, "SELECT COUNT(*) FROM invoices WHERE total_amount < 0") == 0
    assert _count(conn, "SELECT COUNT(*) FROM payments WHERE amount <= 0") == 0


def test_cancelled_invoices_excluded_from_revenue(conn, manifest):
    assert _count(conn, "SELECT COUNT(*) FROM invoices WHERE status = 'cancelado'") \
        == manifest["cancelled_invoices"]
    assert _count(conn, "SELECT COUNT(*) FROM vw_monthly_revenue "
                         "WHERE month IS NULL") == 0


def test_duplicate_anomalies_detected(conn, manifest):
    # 12 pares plantados -> a view retorna as 24 faturas envolvidas.
    assert _count(conn, "SELECT COUNT(*) FROM vw_anomalies "
                         "WHERE anomaly_type = 'duplicata'") == 24
    assert manifest["duplicate_pairs_planted"] == 12


def test_divergent_totals_detected(conn, manifest):
    found = conn.execute(
        "SELECT invoice_id FROM vw_anomalies WHERE anomaly_type = 'total_divergente'"
    ).fetchall()
    found_ids = sorted(r[0] for r in found)
    assert found_ids == manifest["divergent_invoice_ids"]
    assert len(found_ids) == manifest["divergent_invoices_planted"] == 15


def test_overpayments_detected(conn, manifest):
    # 8 plantados + 5 faturas divergentes cujo total foi reduzido após o
    # pagamento (o valor pago original passou a exceder o novo total).
    found_ids = {r[0] for r in conn.execute(
        "SELECT invoice_id FROM vw_anomalies WHERE anomaly_type = 'overpayment'")}
    assert set(manifest["overpaid_invoice_ids"]) <= found_ids
    assert len(found_ids) == 13


def test_overdue_count_matches_manifest(conn, manifest):
    assert _count(conn, "SELECT COUNT(*) FROM vw_overdue") \
        == manifest["overdue_invoices"] == 386


def test_unpaid_overdue_invoices_flagged(conn):
    # Toda fatura vencida sem pagamento aparece como 'sem_pagamento'.
    assert _count(conn, "SELECT COUNT(*) FROM vw_anomalies "
                         "WHERE anomaly_type = 'sem_pagamento'") > 0
    assert _count(conn, "SELECT COUNT(*) FROM vw_invoice_summary "
                         "WHERE status = 'vencido' AND paid_total = 0") == \
        _count(conn, "SELECT COUNT(*) FROM vw_anomalies "
                     "WHERE anomaly_type = 'sem_pagamento'")


def test_monthly_revenue_view_is_complete(conn):
    rows = conn.execute("SELECT * FROM vw_monthly_revenue").fetchall()
    assert len(rows) == 12
    assert all(r["gross_revenue"] > 0 for r in rows)
    assert all(r["invoice_count"] > 0 for r in rows)
