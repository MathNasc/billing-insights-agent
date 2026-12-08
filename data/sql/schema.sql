-- Schema do billing-insights-agent.
-- Compatível com SQLite (alvo do projeto) e, com as notas abaixo, PostgreSQL.
--
-- Notas de compatibilidade PostgreSQL:
--   * INTEGER PRIMARY KEY AUTOINCREMENT -> SERIAL / GENERATED ALWAYS AS IDENTITY
--   * REAL -> NUMERIC(12,2)
--   * TEXT para datas (ISO 8601, 'YYYY-MM-DD') -> DATE
--   * As views usam apenas SQL padrão (strftime -> date_trunc/to_char no PG).

PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS customers (
    customer_id INTEGER PRIMARY KEY,
    name        TEXT NOT NULL,
    segment     TEXT NOT NULL,
    city        TEXT NOT NULL,
    state       TEXT NOT NULL,
    created_at  TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS products (
    product_id INTEGER PRIMARY KEY,
    name       TEXT NOT NULL,
    category   TEXT NOT NULL,
    unit_price REAL NOT NULL CHECK (unit_price >= 0)
);

CREATE TABLE IF NOT EXISTS invoices (
    invoice_id   INTEGER PRIMARY KEY,
    customer_id  INTEGER NOT NULL REFERENCES customers (customer_id),
    issue_date   TEXT NOT NULL,
    due_date     TEXT NOT NULL,
    status       TEXT NOT NULL CHECK (status IN ('pago', 'pendente', 'vencido', 'cancelado')),
    total_amount REAL NOT NULL CHECK (total_amount >= 0)
);

CREATE TABLE IF NOT EXISTS invoice_items (
    item_id    INTEGER PRIMARY KEY,
    invoice_id INTEGER NOT NULL REFERENCES invoices (invoice_id),
    product_id INTEGER NOT NULL REFERENCES products (product_id),
    quantity   INTEGER NOT NULL CHECK (quantity > 0),
    unit_price REAL NOT NULL CHECK (unit_price >= 0),
    line_total REAL NOT NULL CHECK (line_total >= 0)
);

CREATE TABLE IF NOT EXISTS payments (
    payment_id   INTEGER PRIMARY KEY,
    invoice_id   INTEGER NOT NULL REFERENCES invoices (invoice_id),
    payment_date TEXT NOT NULL,
    amount       REAL NOT NULL CHECK (amount > 0),
    method       TEXT NOT NULL CHECK (method IN ('boleto', 'pix', 'cartao', 'transferencia'))
);

CREATE INDEX IF NOT EXISTS idx_invoices_customer ON invoices (customer_id);
CREATE INDEX IF NOT EXISTS idx_invoices_issue ON invoices (issue_date);
CREATE INDEX IF NOT EXISTS idx_invoices_status ON invoices (status);
CREATE INDEX IF NOT EXISTS idx_items_invoice ON invoice_items (invoice_id);
CREATE INDEX IF NOT EXISTS idx_payments_invoice ON payments (invoice_id);
