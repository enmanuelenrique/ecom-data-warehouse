"""Preview one synthetic change batch. Use --apply only after the initial warehouse load."""

import argparse
import os
import random

import psycopg

from b2b import WORKBOOK, company_rows, marketing_ids, order_inputs


def apply_changes(conn, reserved, seed):
    # A single demo batch owns these reserved keys. Serialize competing invocations.
    conn.execute("LOCK TABLE b2b.companies IN SHARE ROW EXCLUSIVE MODE")
    present = conn.execute(
        "SELECT count(*) FROM b2b.companies WHERE cuit = ANY(%s)", (reserved,)
    ).fetchone()[0]
    if present == len(reserved):
        return {}
    if present:
        raise ValueError("Partial overlap with reserved keys. Verify the workbook and seed.")
    if not conn.execute("SELECT EXISTS (SELECT FROM b2b.order_items)").fetchone()[0]:
        raise ValueError("Run the initial B2B stages first.")

    # Use stable business-key ordering. Explicitly advance timestamps on every update.
    counts = {}
    counts["renamed"] = conn.execute("""
        UPDATE b2b.companies SET company_name = company_name || ' Group', updated_at = now()
        WHERE company_id IN (
            SELECT company_id FROM b2b.companies WHERE is_active ORDER BY cuit LIMIT 20
        )
    """).rowcount
    counts["customers"] = conn.execute("""
        UPDATE b2b.customers SET full_name = full_name || ' Jr.', updated_at = now()
        WHERE customer_id IN (
            SELECT customer_id FROM b2b.customers ORDER BY document_number LIMIT 50
        )
    """).rowcount
    counts["deactivated"] = conn.execute("""
        UPDATE b2b.products SET is_active = false, updated_at = now()
        WHERE product_id IN (
            SELECT product_id FROM b2b.products WHERE is_active ORDER BY sku LIMIT 5
        )
    """).rowcount
    # Change current prices only. Previously captured order prices must survive.
    counts["supplier_prices"] = conn.execute("""
        UPDATE b2b.supplier_products SET default_price = round(default_price * 1.05, 2),
            updated_at = now()
        WHERE product_id IN (
            SELECT product_id FROM b2b.products WHERE is_active ORDER BY sku LIMIT 10
        )
    """).rowcount
    counts["catalog_prices"] = conn.execute("""
        UPDATE b2b.company_catalog SET selling_price = round(selling_price * 1.05, 2),
            updated_at = now()
        WHERE product_id IN (
            SELECT product_id FROM b2b.products WHERE is_active ORDER BY sku LIMIT 10
        )
    """).rowcount
    counts["cancelled"] = conn.execute("""
        UPDATE b2b.orders SET status = 'CANCELLED', updated_at = now()
        WHERE order_id IN (
            SELECT order_id FROM b2b.orders WHERE status = 'CONFIRMED'
            ORDER BY ordered_at, order_id LIMIT 20
        )
    """).rowcount

    with conn.cursor() as cur:
        with cur.copy(
            "COPY b2b.companies (cuit, company_name, country_code, is_active) FROM STDIN"
        ) as copy:
            for row in company_rows(len(reserved), seed + 1, reserved, set(reserved)):
                copy.write_row(row)
    counts["new_companies"] = len(reserved)
    counts["new_orders"], counts["new_lines"] = append_orders(conn, seed)
    return counts


def append_orders(conn, seed):
    rng = random.Random(seed)
    customers, countries, catalogs = order_inputs(conn)
    buyers = [buyer for buyer in customers if catalogs[buyer]]
    if not buyers:
        raise ValueError("No eligible buyers with customers and active offers.")
    # Let PostgreSQL generate the keys and timestamps for this small batch.
    headers = []
    for _ in range(100):
        buyer = rng.choice(buyers)
        headers.append((buyer, rng.choice(customers[buyer]), countries[buyer]))
    with conn.cursor() as cur:
        cur.executemany(
            """INSERT INTO b2b.orders (company_id, customer_id, shipping_country_code, status)
               VALUES (%s, %s, %s, 'CONFIRMED') RETURNING order_id, company_id""",
            headers, returning=True,
        )
        orders = [cur.fetchone()]
        while cur.nextset():
            orders.append(cur.fetchone())

        lines = 0
        with cur.copy(
            """COPY b2b.order_items (order_id, company_id, supplier_id, product_id,
               quantity, supplier_unit_price, selling_unit_price) FROM STDIN"""
        ) as copy:
            for order, buyer in orders:
                offers = catalogs[buyer]
                count = rng.randint(1, min(5, len(offers)))
                for supplier, product, cost, price in rng.sample(offers, count):
                    copy.write_row((order, buyer, supplier, product, rng.randint(1, 10),
                                    cost, price))
                    lines += 1
    return len(orders), lines


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--apply", action="store_true", help="Commit instead of rolling back")
    args = parser.parse_args()
    seed = 42
    _, reserved, _ = marketing_ids(WORKBOOK, seed)
    with psycopg.connect(
        host=os.environ["POSTGRES_HOST"], port=os.environ["POSTGRES_PORT"],
        dbname=os.environ["POSTGRES_DB"], user=os.environ["POSTGRES_USER"],
        password=os.environ["POSTGRES_PASSWORD"], connect_timeout=5,
    ) as conn:
        with conn.transaction(force_rollback=not args.apply):
            counts = apply_changes(conn, reserved, seed)
    if counts:
        print("Committed" if args.apply else "Preview rolled back", counts)
    else:
        print("All reserved keys already present. No changes made.")


if __name__ == "__main__":
    main()
