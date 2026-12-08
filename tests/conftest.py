"""Fixtures: geram um dataset sintético fresco e carregam no SQLite."""

import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "data"))
sys.path.insert(0, str(ROOT / "server"))

import generate  # noqa: E402
import load  # noqa: E402


@pytest.fixture(scope="session")
def dataset(tmp_path_factory):
    """Gera CSVs e carrega o SQLite num diretório temporário."""
    workdir = tmp_path_factory.mktemp("billing")
    raw_dir = workdir / "raw"
    manifest = generate.generate(raw_dir)
    db_path = workdir / "billing.db"
    load.load(raw_dir, db_path)
    return {"raw_dir": raw_dir, "db_path": db_path, "manifest": manifest}


@pytest.fixture(scope="session")
def conn(dataset):
    import sqlite3

    connection = sqlite3.connect(dataset["db_path"])
    connection.row_factory = sqlite3.Row
    yield connection
    connection.close()


@pytest.fixture(scope="session")
def manifest(dataset):
    return dataset["manifest"]
