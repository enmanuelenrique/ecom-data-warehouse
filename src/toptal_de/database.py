"""Database connections and ordered warehouse initialization."""

import os
from contextlib import contextmanager
from pathlib import Path

import duckdb
import psycopg


def source_connection():
    return psycopg.connect(
        host=os.environ["POSTGRES_HOST"], port=os.environ["POSTGRES_PORT"],
        dbname=os.environ["POSTGRES_DB"], user=os.environ["POSTGRES_USER"],
        password=os.environ["POSTGRES_PASSWORD"], connect_timeout=5,
        options="-c timezone=UTC -c default_transaction_read_only=on",
    )


def warehouse_connection():
    path = Path(os.environ["DUCKDB_PATH"])
    path.parent.mkdir(parents=True, exist_ok=True)
    conn = duckdb.connect()
    try:
        # Avoid ambiguity between the warehouse.duckdb catalog and warehouse schema.
        conn.execute("ATTACH $path AS analytics", {"path": str(path.resolve())})
        conn.execute("USE analytics")
        conn.execute("SET TimeZone = 'UTC'")
        return conn
    except BaseException:
        conn.close()
        raise


@contextmanager
def transaction(conn):
    conn.begin()
    try:
        yield
    except BaseException:
        conn.rollback()
        raise
    else:
        conn.commit()


def initialize(conn):
    scripts = sorted(Path("sql/warehouse").glob("*.sql"))
    if not scripts:
        raise FileNotFoundError("Run from the repository root with sql/warehouse present")
    with transaction(conn):
        for script in scripts:
            conn.execute(script.read_text(encoding="utf-8"))


if __name__ == "__main__":
    with warehouse_connection() as warehouse:
        initialize(warehouse)
