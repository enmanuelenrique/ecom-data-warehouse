"""Incremental PostgreSQL to DuckDB loads."""

import argparse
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


# SQL identifiers come only from this fixed list. Include parent timestamps
# when a change to the parent can affect the projected child record.
SOURCES = {
    "customers": ("dim_customer", "customer_id",
                  "SELECT customer_id, document_number, full_name, date_of_birth, updated_at FROM b2b.customers"),
    "products": ("dim_product", "product_id",
                 "SELECT product_id, sku, product_name, category, is_active, updated_at FROM b2b.products"),
    "suppliers": ("dim_supplier", "supplier_id", """
        SELECT supplier_id, company_name AS supplier_name, s.is_active AND c.is_active AS is_active,
               greatest(s.updated_at, c.updated_at) AS updated_at
        FROM b2b.suppliers s JOIN b2b.companies c ON c.company_id = s.supplier_id"""),
    "orders": ("fact_orders", "order_id", """
        SELECT order_id, company_id, customer_id, ordered_at, shipping_country_code, status, updated_at
        FROM b2b.orders"""),
    "order_items": ("fact_sales", "order_item_id", """
        SELECT i.order_item_id, i.order_id, i.company_id, i.supplier_id, i.product_id,
               i.quantity, i.supplier_unit_price, i.selling_unit_price,
               greatest(i.updated_at, o.updated_at) AS updated_at
        FROM b2b.order_items i JOIN b2b.orders o USING (order_id)"""),
}


def merge_rows(conn, entity, target, key, read, metrics):
    # Compare only the writable columns projected by the transformation.
    columns = [col[0] for col in conn.execute(
        f"SELECT * EXCLUDE (reason) FROM staging.{entity} LIMIT 0"
    ).description]
    new = ", ".join(f"s.{col}" for col in columns)
    old = ", ".join(f"t.{col}" for col in columns)
    conn.execute(f"""
        CREATE OR REPLACE TEMP TABLE changes AS
        SELECT {new}, t.{key} IS NULL AS is_new
        FROM staging.{entity} s LEFT JOIN warehouse.{target} t USING ({key})
        WHERE s.reason IS NULL AND (ROW({new}) IS DISTINCT FROM ROW({old}))
    """)
    written, inserted = conn.execute(
        "SELECT count(*), count(*) FILTER (is_new) FROM changes"
    ).fetchone()
    staged, rejected = conn.execute(
        f"SELECT count(*), count(reason) FROM staging.{entity}"
    ).fetchone()
    if staged != read:
        raise ValueError(f"{entity} staging row count mismatch")
    conn.execute(f"""
        INSERT OR REPLACE INTO warehouse.{target} ({', '.join(columns)})
        SELECT * EXCLUDE (is_new) FROM changes
    """)
    metrics.update(rows_read=read, rows_written=written, inserted=inserted,
                   updated=written - inserted, rejected=rejected,
                   unchanged=read - rejected - written)


def load_countries(conn, run_id):
    with audit.step(conn, run_id, "reference", "countries") as (_, metrics):
        query = (SQL / "countries.sql").read_text().strip().rstrip(";")
        conn.execute(f"CREATE OR REPLACE TABLE staging.countries AS SELECT *, "
                     f"NULL::VARCHAR AS reason FROM ({query})")
        read = conn.execute("SELECT count(*) FROM staging.countries").fetchone()[0]
        merge_rows(conn, "countries", "dim_country", "country_code", read, metrics)
    return metrics


def load_entity(conn, source, run_id, entity, upper):
    target, key, query = SOURCES[entity]
    with audit.step(conn, run_id, "postgres", entity) as (step_id, metrics):
        marker = audit.checkpoint(conn, "postgres", entity)
        previous = datetime.fromisoformat(marker) if marker else None
        if previous and upper < previous:
            raise ValueError(f"Source clock precedes {entity} checkpoint")
        lower = previous - OVERLAP if previous else None
        conn.execute(f"DELETE FROM raw.{entity}")
        read = 0
        with source.cursor(name=f"extract_{entity}") as cur:
            cur.execute(f"""
                SELECT * FROM ({query}) src
                WHERE updated_at >= coalesce(%s::timestamptz, '-infinity'::timestamptz)
                  AND updated_at <= %s
            """, (lower, upper))
            while batch := cur.fetchmany(5000):
                arrays = ", ".join("unnest(?)" for _ in batch[0])
                conn.execute(f"INSERT INTO raw.{entity} SELECT {arrays}",
                             list(map(list, zip(*batch))))
                read += len(batch)
        transform = (SQL / f"{entity}.sql").read_text()
        conn.execute(f"CREATE OR REPLACE TABLE staging.{entity} AS {transform}")
        conn.execute(f"""
            INSERT INTO quarantine.rejected_records
                (step_id, run_id, source, input_reference, payload, reason, retryable)
            SELECT ?, ?, 'postgres', 'b2b.{entity}/' || r.{key}, to_json(r), s.reason,
                   s.reason IN ('missing_company','missing_customer','missing_supplier',
                                'missing_product','missing_order')
            FROM staging.{entity} s JOIN raw.{entity} r USING ({key})
            WHERE s.reason IS NOT NULL
        """, [step_id, run_id])
        merge_rows(conn, entity, target, key, read, metrics)
        metrics["marker"] = upper.isoformat()
    return metrics


def reconcile_sales(conn, source, run_id):
    """Compare eligible sales against the same source snapshot used for extraction."""
    with audit.step(conn, run_id, "postgres", "sales_reconciliation") as (_, metrics):
        expected = source.execute("""
            SELECT count(*), coalesce(sum(quantity), 0),
                   coalesce(sum(quantity * selling_unit_price), 0),
                   coalesce(sum(quantity * supplier_unit_price), 0)
            FROM b2b.order_items JOIN b2b.orders USING (order_id)
            WHERE status IN ('CONFIRMED', 'SHIPPED', 'DELIVERED')
        """).fetchone()
        actual = conn.execute("""
            SELECT count(*), coalesce(sum(quantity), 0),
                   coalesce(sum(gross_sales), 0), coalesce(sum(supplier_revenue), 0)
            FROM warehouse.fact_sales JOIN warehouse.fact_orders USING (order_id)
            WHERE status IN ('CONFIRMED', 'SHIPPED', 'DELIVERED')
        """).fetchone()
        if expected != actual:
            raise ValueError(f"Sales reconciliation failed: source={expected}, target={actual}")
        metrics["rows_read"] = expected[0]
    return dict(zip(("lines", "units", "gross_sales", "supplier_revenue"), actual))


class SimulatedFailure(RuntimeError):
    """Intentional stop between committed steps for the recovery demo."""


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--fail-after", choices=["companies"],
                        help="Stop after the company commit to demonstrate recovery")
    args = parser.parse_args()
    with warehouse_connection() as conn, source_connection() as source:
        initialize(conn)
        with audit.run(conn, "b2b") as run_id:
            source.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ")
            upper = source.execute("SELECT clock_timestamp()").fetchone()[0]
            print("countries", load_countries(conn, run_id))
            print("companies", load_companies(conn, run_id, upper,
                                 lambda start, end: extract_companies(source, start, end)))
            # Raise outside audit.step so company history and its checkpoint survive.
            if args.fail_after == "companies":
                raise SimulatedFailure("Stopped after the companies commit")
            for entity in SOURCES:
                print(entity, load_entity(conn, source, run_id, entity, upper))
            print("reconciled", reconcile_sales(conn, source, run_id))


if __name__ == "__main__":
    main()
