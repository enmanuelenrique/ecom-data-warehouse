from toptal_de import audit, b2b
from toptal_de.database import warehouse_connection, initialize


def test_order_history_and_pricing(tmp_path, monkeypatch):
    monkeypatch.setenv("DUCKDB_PATH", str(tmp_path / "test.duckdb"))
    with warehouse_connection() as conn:
        initialize(conn)
        with audit.run(conn, "test") as run_id:
            assert b2b.load_countries(conn, run_id)["inserted"] == 8
            assert b2b.load_countries(conn, run_id)["unchanged"] == 8
        conn.execute("""
            INSERT INTO warehouse.dim_company VALUES
                (10, 1, '30000000001', 'Original', 'AR', true, '2026-01-01', '2026-02-01'),
                (11, 1, '30000000001', 'Changed', 'AR', true, '2026-02-01', NULL);
            INSERT INTO raw.customers VALUES (1, 'doc', 'Buyer', '1990-01-01', now());
            INSERT INTO raw.products VALUES (1, 'sku', 'Item', 'Test', true, now());
            INSERT INTO raw.suppliers VALUES (1, 'Changed', true, now());
            INSERT INTO raw.orders VALUES
                (1, 1, 1, '2025-01-01', 'AR', 'DELIVERED', now()),
                (2, 1, 1, '2026-02-01', 'AR', 'CONFIRMED', now());
            INSERT INTO raw.order_items VALUES
                (1, 1, 1, 1, 1, 2, 10.25, 12.50, now()),
                (2, 2, 1, 1, 1, 1, 10.25, 12.50, now());
        """)

        def merge(entity):
            target, key, _ = b2b.SOURCES[entity]
            sql = (b2b.SQL / f"{entity}.sql").read_text()
            conn.execute(f"CREATE OR REPLACE TABLE staging.{entity} AS {sql}")
            n = conn.execute(f"SELECT count(*) FROM raw.{entity}").fetchone()[0]
            metrics = {}
            b2b.merge_rows(conn, entity, target, key, n, metrics)
            return metrics

        for entity in b2b.SOURCES:
            assert merge(entity)["rejected"] == 0
            assert merge(entity)["rows_written"] == 0
        assert conn.execute(
            "SELECT company_key FROM warehouse.fact_orders ORDER BY order_id"
        ).fetchall() == [(10,), (11,)]
        conn.execute("UPDATE raw.orders SET status='CANCELLED' WHERE order_id=2")
        assert merge("orders")["updated"] == 1
        assert conn.execute("""
            SELECT sum(gross_sales), sum(supplier_revenue)
            FROM warehouse.fact_sales JOIN warehouse.fact_orders USING (order_id)
            WHERE status <> 'CANCELLED'
        """).fetchone() == (25, 20.5)
