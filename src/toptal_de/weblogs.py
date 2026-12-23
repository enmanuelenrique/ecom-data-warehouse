"""Ingest immutable, UTF-8 Apache combined log arrivals into DuckDB."""

import argparse
import hashlib
from itertools import islice
from pathlib import Path

from . import audit
from .database import initialize, source_connection, warehouse_connection

STAGE_SQL = Path("sql/transformations/weblogs.sql")
SOURCE = "weblogs"


def map_users(conn):
    # Include historical usernames even if their account is now inactive.
    conn.execute("CREATE TEMP TABLE platform_users (username VARCHAR PRIMARY KEY, company_id BIGINT)")
    with source_connection() as source, source.cursor(name="web_users") as cursor:
        cursor.execute("SELECT username, company_id FROM b2b.platform_users")
        while batch := cursor.fetchmany(5000):
            conn.execute("INSERT INTO platform_users SELECT unnest(?), unnest(?)",
                         list(map(list, zip(*batch))))


def load_batch(conn, run_id, name, digest, offset, lines, sql):
    end = offset + len(lines)
    with audit.step(conn, run_id, SOURCE, digest) as (step_id, metrics):
        conn.execute("DELETE FROM raw.weblogs")
        conn.execute(
            "INSERT INTO raw.weblogs SELECT unnest(range(?, ?)), unnest(?)",
            [offset + 1, end + 1, lines],
        )
        conn.execute(sql)
        # Rejections take precedence over duplicate classification.
        rejected = conn.execute("""
            INSERT INTO quarantine.rejected_records
                (step_id, run_id, source, input_reference, payload, reason, retryable)
            SELECT ?, ?, 'weblogs', ? || ':' || r.line_number,
                   json_object('file_digest', ?, 'line', r.log_line), s.reason,
                   s.reason IN ('unknown_username', 'missing_company')
            FROM staging.weblogs s JOIN raw.weblogs r USING (line_number)
            WHERE s.reason IS NOT NULL
        """, [step_id, run_id, name, digest]).fetchone()[0]
        duplicates = conn.execute("""
            SELECT count(*) FROM staging.weblogs WHERE reason IS NULL AND is_duplicate
        """).fetchone()[0]
        inserted = conn.execute("""
            INSERT INTO warehouse.fact_web_activity
                (event_key, event_timestamp, client_ip, username, company_key,
                 country_code, device_category, user_agent, file_digest, line_number)
            SELECT event_key, event_timestamp, client_ip, username, company_key,
                   country_code, device_category, user_agent, ?, line_number
            FROM staging.weblogs WHERE reason IS NULL AND NOT is_duplicate
        """, [digest]).fetchone()[0]
        if inserted + duplicates + rejected != len(lines):
            raise ValueError("Weblog batch outcomes do not reconcile")
        metrics.update(rows_read=len(lines), rows_written=inserted, inserted=inserted,
                       rejected=rejected, duplicates=duplicates, marker=str(end))
    return metrics


def load_file(conn, run_id, path, batch_size):
    sql = STAGE_SQL.read_text(encoding="utf-8")
    totals = dict(rows_read=0, inserted=0, rejected=0, duplicates=0)
    with path.open("rb") as stream:
        digest = hashlib.file_digest(stream, "sha256").hexdigest()
        stream.seek(0)
        offset = int(audit.checkpoint(conn, SOURCE, digest) or 0)
        for _ in range(offset):
            next(stream)
        while batch := list(islice(stream, batch_size)):
            lines = [line.rstrip(b"\r\n").decode("utf-8") for line in batch]
            metrics = load_batch(conn, run_id, path.name, digest, offset, lines, sql)
            for key in totals:
                totals[key] += metrics[key]
            offset += len(lines)
        if not totals["rows_read"]:
            # Record zero work on replay without modifying the durable checkpoint.
            with audit.step(conn, run_id, SOURCE, digest):
                pass
    return totals


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("files", nargs="*", type=Path)
    parser.add_argument("--batch-size", type=int, default=25_000)
    args = parser.parse_args()
    paths = args.files or sorted(Path("data/weblogs").glob("*.log"))
    if not paths or args.batch_size < 1:
        parser.error("Provide at least one log file and a positive batch size")
    with warehouse_connection() as conn:
        initialize(conn)
        if not conn.execute("SELECT EXISTS (SELECT 1 FROM warehouse.dim_company)").fetchone()[0]:
            parser.error("Load B2B companies before weblog ingestion")
        with audit.run(conn, SOURCE) as run_id:
            map_users(conn)
            for path in paths:
                print(path.name, load_file(conn, run_id, path, args.batch_size))


if __name__ == "__main__":
    main()
