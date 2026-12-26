from datetime import date

import duckdb

from toptal_de.database import initialize
from toptal_de.reports import query


def test_reporting_windows_and_company_history():
    with duckdb.connect() as conn:
        conn.execute("SET TimeZone = 'UTC'")
        initialize(conn)
        conn.execute("""
            INSERT INTO warehouse.dim_company VALUES
                (1, 1, '30000000001', 'Original', 'AR', true, '2025-01-01', '2026-12-01'),
                (2, 1, '30000000001', 'Renamed', 'AR', true, '2026-12-01', NULL),
                (3, 2, '30000000002', 'Dormant', 'AR', true, '2025-01-01', NULL);
            INSERT INTO warehouse.fact_orders VALUES
                (1, 1, 1, '2026-09-24', 'AR', 'DELIVERED'),
                (2, 3, 2, '2026-09-23', 'AR', 'CONFIRMED'),
                (3, 3, 2, '2026-12-22', 'AR', 'CANCELLED'),
                (4, 3, 2, '2026-12-23', 'AR', 'SHIPPED'),
                (5, 2, 1, '2026-12-22 23:59:59', 'AR', 'CONFIRMED');
            INSERT INTO warehouse.fact_sales
                (order_item_id, order_id, company_key, customer_id, supplier_id,
                 product_id, quantity, supplier_unit_price, selling_unit_price)
            SELECT order_id, order_id, company_key, customer_id, 1, 1, 2, 3, 5
            FROM warehouse.fact_orders;
        """)
        cutoff = date(2026, 12, 22)
        months = query(conn, 3, cutoff)[1].fetchall()
        assert len(months) == 12
        assert months[0] == (date(2026, 1, 1), 0)
        assert months[-1] == (date(2026, 12, 1), 10)
        assert sum(amount for _, amount in months) == 30
        # Leave the renamed buyer with only the old key on the first eligible day.
        conn.execute("DELETE FROM warehouse.fact_sales WHERE order_id=5")
        conn.execute("DELETE FROM warehouse.fact_orders WHERE order_id=5")
        assert query(conn, 6, cutoff)[1].fetchall() == [(2, "Dormant", "AR")]
