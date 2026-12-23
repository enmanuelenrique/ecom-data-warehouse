"""Marketing integration tests use synthetic workbooks and an isolated warehouse."""

from datetime import date

import duckdb
import pytest
from openpyxl import Workbook

from toptal_de.database import initialize
from toptal_de.marketing import FIELDS, load_marketing


@pytest.fixture
def db():
    with duckdb.connect() as conn:
        conn.execute("SET TimeZone = 'UTC'")
        initialize(conn)
        conn.execute("""
            INSERT INTO warehouse.dim_country VALUES ('AR', 'Argentina');
            INSERT INTO warehouse.dim_company VALUES
                (10, 1, '30000000001', 'Original', 'AR', true, '2026-01-01', '2026-05-01'),
                (11, 1, '30000000001', 'Renamed', 'AR', true, '2026-05-01', NULL);
        """)
        yield conn


def lead(key, **overrides):
    values = dict(lead_id=key, company_name="Demo", contact_name="Test",
                  email="demo@example.test", country="AR", campaign="FinOps Workshop",
                  created_at="2026-01-01", source="Event")
    values.update(overrides)
    return [values.get(field) for field in FIELDS]


def load(db, path, *rows):
    if rows:
        book = Workbook()
        sheet = book.active
        sheet.title = "Marketing_Leads"
        sheet.append(FIELDS)
        for row in rows:
            sheet.append(row)
        book.save(path)
        book.close()
    return load_marketing(db, path, date(2026, 12, 22))


def test_three_rejection_rules_and_lineage(db, tmp_path):
    result = load(
        db, tmp_path / "demo.xlsx",
        lead(None), lead("conflict"), lead("conflict", source="Referral"),
        lead("email", email="invalid"), lead("future", created_at="2027-01-01"),
        lead("ambiguous", created_at="03/04/2026 10:00"),
        lead("invalid", created_at="2026-02-30"), lead("valid", country="XX"),
    )
    assert (result["rows_read"], result["accepted"], result["rejected"]) == (8, 1, 7)
    assert db.execute("""
        SELECT reason, count(*) FROM quarantine.rejected_records
        JOIN audit.steps USING (run_id, step_id)
        WHERE input_reference LIKE '%:Marketing_Leads:%'
        GROUP BY reason ORDER BY reason
    """).fetchall() == [
        ("invalid_creation_date", 3), ("invalid_email", 1), ("invalid_lead_identity", 3)
    ]
    assert db.execute("SELECT lead_id, country_code FROM warehouse.fact_marketing_lead").fetchone() == (
        "valid", None
    )


def test_snapshot_corrections_duplicates_and_replay(db, tmp_path):
    path = tmp_path / "demo.xlsx"
    row = lead("a", country="Argentina", campaign="finops workshop")
    first = load(db, path, row, row, lead("b"))
    assert (first["inserted"], first["duplicates"], first["corrected"]) == (2, 1, 1)
    assert load(db, path) == {"skipped": True}
    assert db.execute("""
        SELECT field_name, corrected_value FROM audit.marketing_corrections ORDER BY field_name
    """).fetchall() == [("campaign", "FinOps Workshop"), ("country", "AR")]
    changed = load(db, path, lead("a", source="Referral"), lead("c"))
    assert (changed["updated"], changed["inserted"], changed["deleted"]) == (1, 1, 1)
    assert db.execute("""
        SELECT lead_id, acquisition_source FROM warehouse.fact_marketing_lead ORDER BY lead_id
    """).fetchall() == [("a", "Referral"), ("c", "Event")]


def test_conversion_history_and_late_company(db, tmp_path):
    path = tmp_path / "demo.xlsx"
    load(db, path, lead("a", converted_company_id="30000000001", converted_at="2026-02-01"),
         lead("b", converted_company_id="30000000002", converted_at="2026-03-01"),
         lead("c", converted_company_id="30000000001", converted_at="2025-12-01"),
         lead("d"))
    query = """SELECT conversion_status, converted_company_key
               FROM warehouse.fact_marketing_lead ORDER BY lead_id"""
    assert db.execute(query).fetchall() == [
        ("CONVERTED", 10), ("PENDING_REFERENCE", None),
        ("INVALID_CONVERSION", None), ("UNCONVERTED", None)
    ]
    db.execute("""INSERT INTO warehouse.dim_company VALUES
                  (12, 2, '30000000002', 'Late', 'AR', true, '2026-06-01', NULL)""")
    rerun = load(db, path)
    assert (rerun["updated"], rerun["unchanged"]) == (1, 3)
    assert db.execute(query).fetchall()[1] == ("CONVERTED", 12)
