import pytest

from toptal_de import audit
from toptal_de.database import initialize, warehouse_connection


def test_step_rollback_and_retry(tmp_path, monkeypatch):
    monkeypatch.setenv("DUCKDB_PATH", str(tmp_path / "warehouse.duckdb"))
    with warehouse_connection() as conn:
        initialize(conn)
        with pytest.raises(RuntimeError):
            with audit.run(conn, "test") as run_id:
                with audit.step(conn, run_id, "fixture", "country") as (_, metrics):
                    conn.execute("INSERT INTO warehouse.dim_country VALUES ('AR', 'Argentina')")
                    metrics.update(marker="1", rows_read=1, rows_written=1, inserted=1)
                with audit.step(conn, run_id, "fixture", "country") as (_, metrics):
                    conn.execute("INSERT INTO warehouse.dim_country VALUES ('BR', 'Brazil')")
                    metrics["marker"] = "2"
                    raise RuntimeError("simulated failure")

    with warehouse_connection() as conn:
        initialize(conn)
        assert audit.checkpoint(conn, "fixture", "country") == "1"
        assert conn.execute("SELECT country_code FROM warehouse.dim_country").fetchall() == [("AR",)]
        assert conn.execute("SELECT status FROM audit.runs").fetchone() == ("failed",)
        assert conn.execute(
            "SELECT error_type FROM audit.steps WHERE status='failed'"
        ).fetchone() == ("RuntimeError",)
        with audit.run(conn, "retry") as run_id:
            with audit.step(conn, run_id, "fixture", "country") as (_, metrics):
                conn.execute("INSERT INTO warehouse.dim_country VALUES ('BR', 'Brazil')")
                metrics.update(marker="2", rows_read=1, rows_written=1, inserted=1)
        assert audit.checkpoint(conn, "fixture", "country") == "2"
        assert conn.execute("SELECT count(*) FROM warehouse.dim_country").fetchone() == (2,)
