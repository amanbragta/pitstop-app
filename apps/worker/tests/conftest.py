"""A real Postgres for the store tests, built from the web app's migrations."""

import os
import re
from collections.abc import Iterator
from pathlib import Path

import psycopg
import pytest
from psycopg import sql
from psycopg.conninfo import conninfo_to_dict, make_conninfo
from psycopg.rows import TupleRow

TEST_DATABASE_URL = os.environ.get(
    "TEST_DATABASE_URL",
    "postgresql://pitstop:pitstop@127.0.0.1:5435/pitstop_worker_test",
)
TEST_DATABASE_NAME = re.compile(r"^[a-z0-9_]+_test$")
MIGRATIONS = Path(__file__).resolve().parents[2] / "web" / "prisma" / "migrations"


@pytest.fixture(scope="session")
def database_url() -> str:
    name = conninfo_to_dict(TEST_DATABASE_URL).get("dbname")
    if not isinstance(name, str) or not TEST_DATABASE_NAME.match(name):
        raise RuntimeError(
            f"refusing to use {name!r}: test database names end in _test"
        )

    with psycopg.connect(
        make_conninfo(TEST_DATABASE_URL, dbname="postgres"), autocommit=True
    ) as admin:
        exists = admin.execute(
            "SELECT 1 FROM pg_database WHERE datname = %s", (name,)
        ).fetchone()
        if exists is None:
            admin.execute(sql.SQL("CREATE DATABASE {}").format(sql.Identifier(name)))

    with psycopg.connect(TEST_DATABASE_URL) as conn:
        conn.execute("DROP SCHEMA public CASCADE")
        conn.execute("CREATE SCHEMA public")
        for migration in sorted(MIGRATIONS.glob("*/migration.sql")):
            conn.execute(migration.read_bytes())

    return TEST_DATABASE_URL


@pytest.fixture
def conn(database_url: str) -> Iterator[psycopg.Connection[TupleRow]]:
    with psycopg.connect(database_url) as conn:
        conn.execute("TRUNCATE incidents, commits, deployments RESTART IDENTITY")
        conn.commit()
        yield conn
