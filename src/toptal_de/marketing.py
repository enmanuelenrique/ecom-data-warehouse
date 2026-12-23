"""Synchronize the complete marketing workbook with the analytical warehouse."""

import argparse
import hashlib
from collections import Counter
from datetime import date
from io import BytesIO
from pathlib import Path

from openpyxl import load_workbook

from . import audit
from .database import initialize, warehouse_connection

WORKBOOK = Path("data/Toptal Logs 2026 Marketing Leads.xlsx")
SQL = Path("sql/transformations")
FIELDS = ("lead_id", "company_name", "contact_name", "email", "country", "campaign",
          "created_at", "converted_company_id", "converted_at", "source")


def read_rows(content):
    book = load_workbook(BytesIO(content), read_only=True, data_only=True)
    try:
        rows = book["Marketing_Leads"].values
        if next(rows, ()) != FIELDS:
            raise ValueError("Unexpected Marketing_Leads columns")
        return [(number, *(None if v is None else str(v) for v in row))
                for number, row in enumerate(rows, 2) if any(v is not None for v in row)]
    finally:
        book.close()


def record_quality(conn, run_id, step_id, digest):
    rejected = conn.execute("""
        INSERT INTO quarantine.rejected_records
            (step_id, run_id, source, input_reference, payload, reason)
        SELECT ?, ?, 'marketing', ? || ':Marketing_Leads:' || r.row_number, to_json(r), s.reason
        FROM raw.marketing_leads r JOIN staging.marketing_leads s USING (row_number)
        WHERE NOT s.duplicate AND s.reason IS NOT NULL
    """, [step_id, run_id, digest]).fetchone()[0]
    conn.execute("""
        INSERT INTO audit.marketing_corrections
        SELECT ?, r.row_number, f.field_name, f.original, f.cleaned, f.reason
        FROM raw.marketing_leads r JOIN staging.marketing_leads s USING (row_number)
        CROSS JOIN LATERAL (VALUES
            ('campaign', r.campaign, s.campaign_name, 'campaign_alias'),
            ('country', r.country, s.country_code, 'country_alias'),
            ('source', r.source, s.acquisition_source, 'trim'),
            ('email', r.email, s.email, 'trim'),
            ('lead_id', r.lead_id, s.lead_id, 'trim')
        ) f(field_name, original, cleaned, reason)
        WHERE NOT s.duplicate AND s.reason IS NULL AND f.cleaned IS NOT NULL
          AND f.original IS DISTINCT FROM f.cleaned
    """, [step_id])
    corrected = conn.execute(
        "SELECT count(DISTINCT row_number) FROM audit.marketing_corrections WHERE step_id=?",
        [step_id],
    ).fetchone()[0]
    return rejected, corrected


def load_marketing(conn, path, as_of):
    with audit.run(conn, "marketing") as run_id:
        with audit.step(conn, run_id, "marketing", "leads") as (step_id, metrics):
            content = path.read_bytes()
            digest = hashlib.sha256(content).hexdigest()
            # Revisit pending conversions even if only company history changed.
            references = conn.execute("""
                SELECT count(*), bit_xor(hash(company_key, cuit, valid_from, valid_to)),
                       (SELECT bit_xor(hash(country_code)) FROM warehouse.dim_country)
                FROM warehouse.dim_company
            """).fetchone()
            if not references[0] or references[2] is None:
                raise ValueError("Run make load-b2b before marketing")
            marker = f"{digest}:{as_of}:{references}"
            if marker == audit.checkpoint(conn, "marketing", "leads"):
                return {"skipped": True}

            rows = read_rows(content)
            if not rows:
                raise ValueError("Refusing to replace leads with an empty workbook")
            conn.execute("DELETE FROM raw.marketing_leads")
            arrays = ", ".join("unnest(?)" for _ in range(len(FIELDS) + 1))
            conn.execute(f"INSERT INTO raw.marketing_leads SELECT {arrays}",
                         list(map(list, zip(*rows, strict=True))))
            conn.execute("SET VARIABLE marketing_as_of = ?", [as_of])
            conn.execute((SQL / "stage_marketing.sql").read_text())
            rejected, corrected = record_quality(conn, run_id, step_id, digest)
            duplicates = conn.execute(
                "SELECT count(*) FROM staging.marketing_leads WHERE duplicate"
            ).fetchone()[0]
            actions = Counter(row[0] for row in conn.execute(
                (SQL / "merge_marketing.sql").read_text()
            ).fetchall())
            accepted = conn.execute("SELECT count(*) FROM warehouse.fact_marketing_lead").fetchone()[0]
            if accepted + rejected + duplicates != len(rows):
                raise ValueError("Marketing snapshot does not reconcile")
            changed = actions["INSERT"] + actions["UPDATE"]
            metrics.update(marker=marker, rows_read=len(rows), rows_written=changed + actions["DELETE"],
                           inserted=actions["INSERT"], updated=actions["UPDATE"],
                           unchanged=accepted - changed, rejected=rejected,
                           duplicates=duplicates, corrected=corrected)
    return {**metrics, "deleted": actions["DELETE"], "accepted": accepted}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--workbook", type=Path, default=WORKBOOK)
    parser.add_argument("--as-of", type=date.fromisoformat, default=date(2026, 12, 22))
    args = parser.parse_args()
    with warehouse_connection() as conn:
        initialize(conn)
        result = load_marketing(conn, args.workbook, args.as_of)
        print({k: v for k, v in result.items() if k != "marker"})


if __name__ == "__main__":
    main()
