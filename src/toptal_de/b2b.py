"""Incremental PostgreSQL to DuckDB loads."""

from datetime import datetime, timedelta
from pathlib import Path

from . import audit
from .database import initialize, source_connection, warehouse_connection

SQL = Path("sql/transformations")
OVERLAP = timedelta(minutes=5)


def extract_companies(source, lower, upper):
    with source.cursor(name="company_extract") as cursor:
        cursor.execute(
            """SELECT company_id, cuit, company_name, country_code, is_active, updated_at
               FROM b2b.companies
               WHERE updated_at >= coalesce(%s::timestamptz, '-infinity'::timestamptz)
                 AND updated_at <= %s
               ORDER BY updated_at, company_id""",
            (lower, upper),
        )
        while rows := cursor.fetchmany(5000):
            yield rows


def load_companies(conn, run_id, upper, extract):
    with audit.step(conn, run_id, "postgres", "companies") as (step_id, metrics):
        marker = audit.checkpoint(conn, "postgres", "companies")
        previous = datetime.fromisoformat(marker) if marker else None
        if previous and upper < previous:
            raise ValueError("Source clock precedes the company checkpoint")
        lower = previous - OVERLAP if previous else None

        conn.execute("DELETE FROM raw.companies")
        read = 0
        for batch in extract(lower, upper):
            # Bind one array per column to avoid per-row DuckDB inserts.
            conn.execute(
                """INSERT INTO raw.companies
                   SELECT ?, unnest(?), unnest(?), unnest(?), unnest(?), unnest(?), unnest(?)""",
                [step_id, *map(list, zip(*batch))],
            )
            read += len(batch)

        conn.execute((SQL / "stage_companies.sql").read_text())
        conn.execute(
            """INSERT INTO quarantine.rejected_records
                   (step_id, run_id, source, input_reference, payload, reason)
               SELECT s.step_id, ?, 'postgres', 'b2b.companies/' || s.company_id,
                      to_json(r), s.reason
               FROM staging.companies s JOIN raw.companies r USING (company_id)
               WHERE s.reason IS NOT NULL""",
            [run_id],
        )
        inserted, updated, unchanged, rejected = conn.execute(
            """SELECT count(*) FILTER (reason IS NULL AND action='insert'),
                      count(*) FILTER (reason IS NULL AND action='update'),
                      count(*) FILTER (reason IS NULL AND action='unchanged'),
                      count(reason) FROM staging.companies"""
        ).fetchone()
        if inserted + updated + unchanged + rejected != read:
            raise ValueError("Company row reconciliation failed")
        conn.execute((SQL / "merge_companies.sql").read_text())
        metrics.update(marker=upper.isoformat(), rows_read=read, inserted=inserted,
                       updated=updated, unchanged=unchanged, rejected=rejected,
                       rows_written=inserted + updated)
    return metrics


def main():
    with warehouse_connection() as conn, source_connection() as source:
        initialize(conn)
        with audit.run(conn, "b2b") as run_id:
            upper = source.execute("SELECT clock_timestamp()").fetchone()[0]
            print(load_companies(conn, run_id, upper,
                                 lambda start, end: extract_companies(source, start, end)))


if __name__ == "__main__":
    main()
