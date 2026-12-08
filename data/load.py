"""
Carga dos CSVs sintéticos no SQLite — billing-insights-agent.

    python data/load.py [--raw data/raw] [--db data/billing.db]

Recria o banco do zero (schema.sql + views.sql) e importa os CSVs
gerados por data/generate.py. Idempotente: pode rodar quantas vezes quiser.
"""

from __future__ import annotations

import argparse
import csv
import sqlite3
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TABLES = {
    "customers": "customers.csv",
    "products": "products.csv",
    "invoices": "invoices.csv",
    "invoice_items": "invoice_items.csv",
    "payments": "payments.csv",
}


def load(raw_dir: Path, db_path: Path) -> dict[str, int]:
    if db_path.exists():
        db_path.unlink()
    db_path.parent.mkdir(parents=True, exist_ok=True)
    started = time.perf_counter()

    conn = sqlite3.connect(db_path)
    try:
        conn.execute("PRAGMA foreign_keys = ON")
        for name in ("schema.sql", "views.sql"):
            conn.executescript((ROOT / "data" / "sql" / name).read_text(encoding="utf-8"))
        counts: dict[str, int] = {}
        for table, filename in TABLES.items():
            with open(raw_dir / filename, newline="", encoding="utf-8") as f:
                rows = list(csv.DictReader(f))
            cols = list(rows[0].keys())
            placeholders = ", ".join("?" for _ in cols)
            conn.executemany(
                f"INSERT INTO {table} ({', '.join(cols)}) VALUES ({placeholders})",
                [[r[c] for c in cols] for r in rows],
            )
            counts[table] = len(rows)
        conn.commit()
    finally:
        conn.close()

    elapsed = time.perf_counter() - started
    counts["_load_seconds"] = round(elapsed, 2)  # type: ignore[assignment]
    return counts


def main() -> None:
    parser = argparse.ArgumentParser(description="Carrega os CSVs sintéticos no SQLite.")
    parser.add_argument("--raw", default=str(ROOT / "data" / "raw"))
    parser.add_argument("--db", default=str(ROOT / "data" / "billing.db"))
    args = parser.parse_args()
    counts = load(Path(args.raw), Path(args.db))
    seconds = counts.pop("_load_seconds")
    for table, n in counts.items():
        print(f"{table}: {n} linhas")
    print(f"Banco criado em {args.db} ({seconds}s)")


if __name__ == "__main__":
    main()
