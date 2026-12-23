from datetime import UTC, datetime, timedelta

import pytest

from toptal_de import audit
from toptal_de.b2b import load_companies
from toptal_de.database import initialize, warehouse_connection


@pytest.fixture
def warehouse(tmp_path, monkeypatch):
    monkeypatch.setenv("DUCKDB_PATH", str(tmp_path / "warehouse.duckdb"))
    with warehouse_connection() as conn:
        initialize(conn)
        yield conn


T0 = datetime(2026, 1, 1, tzinfo=UTC)


def company(name, timestamp=T0):
    return (1, "30000000001", name, "AR", True, timestamp)


def load(conn, upper, *batches):
    with audit.run(conn, "test") as run_id:
        return load_companies(conn, run_id, upper, lambda start, end: batches)


def test_company_history_and_replay(warehouse):
    first = company("Original")
    change = T0 + timedelta(days=1)
    assert load(warehouse, T0, [first])["inserted"] == 1
    assert load(warehouse, T0, [first])["unchanged"] == 1
    assert load(warehouse, change, [company("New", change)])["updated"] == 1
    later = change + timedelta(minutes=1)
    assert load(warehouse, later, [company("New", later)])["rows_written"] == 0
    assert load(warehouse, later)["rows_read"] == 0
    assert warehouse.execute(
        """SELECT company_name, valid_from, valid_to FROM warehouse.dim_company
           ORDER BY valid_from"""
    ).fetchall() == [("Original", T0, change), ("New", change, None)]


def test_company_quarantine_and_failure(warehouse):
    invalid = (2, "bad", "Test", "AR", True, T0)
    metrics = load(warehouse, T0, [company("Original")], [invalid])
    assert (metrics["rows_read"], metrics["inserted"], metrics["rejected"]) == (2, 1, 1)
    assert warehouse.execute(
        "SELECT input_reference, reason FROM quarantine.rejected_records"
    ).fetchone() == ("b2b.companies/2", "invalid_cuit")

    def failing_extract(start, end):
        assert start == T0 - timedelta(minutes=5)
        yield [company("Changed", end)]
        raise RuntimeError("Interrupted extraction")

    with pytest.raises(RuntimeError, match="Interrupted"):
        with audit.run(warehouse, "test") as run_id:
            load_companies(warehouse, run_id, T0 + timedelta(hours=1), failing_extract)
    assert audit.checkpoint(warehouse, "postgres", "companies") == T0.isoformat()
    assert warehouse.execute("SELECT count(*) FROM raw.companies").fetchone() == (2,)


def test_failure_after_company_commit(warehouse, monkeypatch):
    from contextlib import nullcontext
    from unittest.mock import MagicMock

    from toptal_de import b2b

    source = MagicMock()
    source.execute.return_value.fetchone.return_value = (T0,)
    monkeypatch.setattr(b2b, "warehouse_connection", lambda: nullcontext(warehouse))
    monkeypatch.setattr(b2b, "source_connection", lambda: nullcontext(source))
    monkeypatch.setattr(b2b, "extract_companies", lambda *_: [[company("Original")]])
    monkeypatch.setattr("sys.argv", ["b2b", "--fail-after", "companies"])

    with pytest.raises(b2b.SimulatedFailure):
        b2b.main()

    assert warehouse.execute("SELECT status, error_type FROM audit.runs").fetchone() == (
        "failed", "SimulatedFailure"
    )
    assert warehouse.execute("SELECT entity FROM audit.checkpoints").fetchall() == [("companies",)]
    assert warehouse.execute("SELECT count(*) FROM warehouse.dim_company").fetchone() == (1,)
    assert warehouse.execute(
        "SELECT step_name FROM audit.steps WHERE status='success' ORDER BY step_name"
    ).fetchall() == [("companies",), ("countries",)]
