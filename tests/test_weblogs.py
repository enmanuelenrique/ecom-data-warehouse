"""Small synthetic arrivals exercise the production SQL without PostgreSQL."""

from contextlib import contextmanager
from datetime import UTC, datetime
from hashlib import sha256

import duckdb
import pytest

from toptal_de import audit, weblogs
from toptal_de.database import initialize


@pytest.fixture
def db():
    with duckdb.connect() as conn:
        initialize(conn)
        conn.execute("""
            CREATE TEMP TABLE platform_users (username VARCHAR, company_id BIGINT);
            INSERT INTO platform_users VALUES ('demo', 1), ('pending', 2);
            INSERT INTO warehouse.dim_company VALUES
                (10, 1, '30000000001', 'Original', 'AR', true, '2026-11-01', '2026-12-01'),
                (11, 1, '30000000001', 'Updated', 'AR', true, '2026-12-01', NULL);
        """)
        yield conn


def request(user="demo", day="01/Dec", network=10, agent="Windows", route="/"):
    return (f'10.{network}.1.2 - {user} [{day}/2026:02:00:00 +0200] '
            f'"GET {route} HTTP/1.1" 200 200 "-" "{agent}"')


def arrival(path, *lines):
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return path


def load(db, path, size=2):
    with audit.run(db, "weblogs") as run_id:
        return weblogs.load_file(db, run_id, path, size)


def test_device_country_and_identity(db, tmp_path):
    path = arrival(tmp_path / "devices.log", request(), request(network=20, agent="iPad Mobile"),
                   request(network=30, agent="Android Mobile"), request(network=40, agent="Bot Linux"),
                   request(user="-", network=50, agent="Unclassified"))
    assert load(db, path)["inserted"] == 5
    assert db.execute("""
        SELECT country_code, device_category, company_key FROM warehouse.fact_web_activity
        ORDER BY line_number
    """).fetchall() == [
        ("AR", "desktop", 11), ("BR", "tablet", 11), ("US", "mobile", 11),
        ("CL", "bot", 11), ("UY", "unknown", None),
    ]
    assert db.execute("""
        SELECT event_timestamp, username FROM warehouse.fact_web_activity WHERE line_number=5
    """).fetchone() == (datetime(2026, 12, 1, tzinfo=UTC), None)


def test_rejections_preserve_provenance(db, tmp_path):
    path = arrival(tmp_path / "bad.log", "broken", request(day="31/Feb"), request(network=99),
                   request(user="missing"), request(user="pending"))
    assert load(db, path)["rejected"] == 5
    assert db.execute("""
        SELECT input_reference, reason, retryable FROM quarantine.rejected_records
        JOIN audit.steps USING (step_id, run_id)
        WHERE payload->>'line' IS NOT NULL ORDER BY input_reference
    """).fetchall() == [
        ("bad.log:1", "malformed_line", False),
        ("bad.log:2", "invalid_timestamp", False),
        ("bad.log:3", "invalid_or_unmapped_ip", False),
        ("bad.log:4", "unknown_username", True),
        ("bad.log:5", "missing_company", True),
    ]
    assert load(db, path)["rows_read"] == 0
    assert db.execute("SELECT count(*) FROM quarantine.rejected_records").fetchone() == (5,)


def test_duplicates_late_arrival_and_replay(db, tmp_path):
    first = arrival(tmp_path / "first.log", request(), request(), request(), request(route="/other"))
    assert load(db, first) == dict(rows_read=4, inserted=2, duplicates=2, rejected=0)
    second = arrival(tmp_path / "second.log", request(), request(day="15/Nov"))
    assert load(db, second) == dict(rows_read=2, inserted=1, duplicates=1, rejected=0)
    assert load(db, second.rename(tmp_path / "renamed.log"))["rows_read"] == 0
    assert db.execute("""
        SELECT company_key, count(*) FROM warehouse.fact_web_activity GROUP BY 1 ORDER BY 1
    """).fetchall() == [(10, 1), (11, 2)]


def test_resume_after_second_batch_fails(db, tmp_path, monkeypatch):
    path = arrival(tmp_path / "retry.log", request(), "broken", request(route="/cart"))
    digest = sha256(path.read_bytes()).hexdigest()
    original = audit.step

    @contextmanager
    def interrupt(*args):
        with original(*args) as (step_id, metrics):
            yield step_id, metrics
            if metrics["marker"] == "3":
                # Both facts are visible here, but the second is still uncommitted.
                assert db.execute("SELECT count(*) FROM warehouse.fact_web_activity").fetchone() == (2,)
                raise RuntimeError("interrupted before commit")

    with monkeypatch.context() as patch:
        patch.setattr(audit, "step", interrupt)
        with pytest.raises(RuntimeError, match="interrupted before commit"):
            load(db, path)
    assert audit.checkpoint(db, "weblogs", digest) == "2"
    assert db.execute("SELECT count(*) FROM warehouse.fact_web_activity").fetchone() == (1,)
    assert load(db, path) == dict(rows_read=1, inserted=1, rejected=0, duplicates=0)
    assert audit.checkpoint(db, "weblogs", digest) == "3"
    assert db.execute("SELECT count(*) FROM quarantine.rejected_records").fetchone() == (1,)
