-- Views analíticas do billing-insights-agent.
-- Data de referência para vencimento: 2026-01-31 (fim do dataset sintético).
-- No SQLite, strftime('%Y-%m', ...) extrai o mês; no PostgreSQL use
-- to_char(issue_date, 'YYYY-MM') / date_trunc('month', issue_date).

-- Receita mensal (exclui canceladas)
CREATE VIEW IF NOT EXISTS vw_monthly_revenue AS
SELECT
    strftime('%Y-%m', issue_date) AS month,
    COUNT(*) AS invoice_count,
    ROUND(SUM(total_amount), 2) AS gross_revenue,
    ROUND(SUM(CASE WHEN status = 'pago' THEN total_amount ELSE 0 END), 2) AS paid_revenue,
    ROUND(SUM(CASE WHEN status = 'vencido' THEN total_amount ELSE 0 END), 2) AS overdue_amount
FROM invoices
WHERE status <> 'cancelado'
GROUP BY month
ORDER BY month;

-- Top clientes por receita (exclui canceladas)
CREATE VIEW IF NOT EXISTS vw_top_customers AS
SELECT
    c.customer_id,
    c.name AS customer_name,
    c.segment,
    COUNT(i.invoice_id) AS invoice_count,
    ROUND(SUM(i.total_amount), 2) AS total_revenue,
    ROUND(AVG(i.total_amount), 2) AS avg_ticket
FROM customers c
JOIN invoices i ON i.customer_id = c.customer_id
WHERE i.status <> 'cancelado'
GROUP BY c.customer_id, c.name, c.segment
ORDER BY total_revenue DESC;

-- Inadimplência: faturas vencidas com saldo a receber
CREATE VIEW IF NOT EXISTS vw_overdue AS
SELECT
    i.invoice_id,
    i.customer_id,
    c.name AS customer_name,
    i.issue_date,
    i.due_date,
    i.total_amount,
    COALESCE(SUM(p.amount), 0) AS paid_amount,
    ROUND(i.total_amount - COALESCE(SUM(p.amount), 0), 2) AS outstanding_amount,
    CAST(julianday('2026-01-31') - julianday(i.due_date) AS INTEGER) AS days_overdue
FROM invoices i
JOIN customers c ON c.customer_id = i.customer_id
LEFT JOIN payments p ON p.invoice_id = i.invoice_id
WHERE i.status = 'vencido'
GROUP BY i.invoice_id, i.customer_id, c.name, i.issue_date, i.due_date, i.total_amount
ORDER BY days_overdue DESC;

-- Resumo por fatura: soma dos itens vs. total, pago vs. saldo
CREATE VIEW IF NOT EXISTS vw_invoice_summary AS
SELECT
    i.invoice_id,
    i.customer_id,
    i.issue_date,
    i.due_date,
    i.status,
    i.total_amount,
    ROUND(COALESCE(it.items_total, 0), 2) AS items_total,
    ROUND(i.total_amount - COALESCE(it.items_total, 0), 2) AS total_vs_items_diff,
    ROUND(COALESCE(p.paid_total, 0), 2) AS paid_total,
    ROUND(i.total_amount - COALESCE(p.paid_total, 0), 2) AS balance
FROM invoices i
LEFT JOIN (
    SELECT invoice_id, SUM(line_total) AS items_total
    FROM invoice_items GROUP BY invoice_id
) it ON it.invoice_id = i.invoice_id
LEFT JOIN (
    SELECT invoice_id, SUM(amount) AS paid_total
    FROM payments GROUP BY invoice_id
) p ON p.invoice_id = i.invoice_id;

-- Anomalias detectadas (o coração do projeto).
-- Tipos:
--   duplicata        — mesmo cliente, mesma data de emissão, mesmo valor
--   total_divergente — total da fatura difere da soma dos itens (> R$ 0,01)
--   overpayment      — pago acima do total da fatura
--   sem_pagamento    — vencida e sem nenhum pagamento registrado
CREATE VIEW IF NOT EXISTS vw_anomalies AS
SELECT invoice_id, 'duplicata' AS anomaly_type,
       'Mesmo cliente, mesma data de emissão e mesmo valor de outra fatura' AS description
FROM (
    SELECT customer_id, issue_date, total_amount, invoice_id
    FROM invoices WHERE status <> 'cancelado'
)
WHERE (customer_id, issue_date, total_amount) IN (
    SELECT customer_id, issue_date, total_amount
    FROM invoices WHERE status <> 'cancelado'
    GROUP BY customer_id, issue_date, total_amount
    HAVING COUNT(*) > 1
)
UNION ALL
SELECT invoice_id, 'total_divergente',
       'Total da fatura difere da soma dos itens em R$ ' || ABS(total_vs_items_diff)
FROM vw_invoice_summary
WHERE status <> 'cancelado' AND ABS(total_vs_items_diff) > 0.01
UNION ALL
SELECT invoice_id, 'overpayment',
       'Valor pago excede o total da fatura em R$ ' || ABS(balance)
FROM vw_invoice_summary
WHERE status <> 'cancelado' AND balance < -0.01
UNION ALL
SELECT invoice_id, 'sem_pagamento',
       'Fatura vencida sem nenhum pagamento registrado'
FROM vw_invoice_summary
WHERE status = 'vencido' AND paid_total = 0;
