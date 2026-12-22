import os
from pathlib import Path

import duckdb
import psycopg


def test_postgres_connection():
    database = os.environ["POSTGRES_DB"]
    user = os.environ["POSTGRES_USER"]
    with psycopg.connect(
        host=os.environ["POSTGRES_HOST"],
        port=os.environ["POSTGRES_PORT"],
        dbname=database,
        user=user,
        password=os.environ["POSTGRES_PASSWORD"],
        connect_timeout=5,
    ) as conn:
        row = conn.execute("SELECT current_database(), current_user").fetchone()
        assert row == (database, user)


def test_duckdb_connection():
    with duckdb.connect(os.environ["DUCKDB_PATH"], read_only=True) as conn:
        assert conn.execute("SELECT 1").fetchone() == (1,)


def test_duckdb_persistence(tmp_path: Path):
    path = tmp_path / "test.duckdb"
    with duckdb.connect(str(path)) as conn:
        conn.execute("CREATE TABLE probe AS SELECT 1 AS id")

    with duckdb.connect(str(path), read_only=True) as conn:
        assert conn.execute("SELECT id FROM probe").fetchall() == [(1,)]
