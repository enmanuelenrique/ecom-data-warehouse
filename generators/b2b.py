"""Initial B2B source load. Run from the repository root with uv and .env."""

import argparse
import os
import random
import re
from collections import defaultdict
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path

import psycopg
from faker import Faker
from openpyxl import load_workbook

WORKBOOK = Path("data/Toptal Logs 2026 Marketing Leads.xlsx")
COUNTRIES = ("AR", "BR", "US", "CL", "UY", "MX", "CO", "PY")


def marketing_ids(path, seed):
    """Split distinct synthetic company keys independently of workbook row order."""
    book = load_workbook(path, read_only=True, data_only=True)
    try:
        rows = book["Marketing_Leads"].values
        column = next(rows).index("converted_company_id")
        ids = {str(row[column]).strip() for row in rows if row[column] is not None}
    finally:
        book.close()

    candidates = sorted(key for key in ids if re.fullmatch(r"30[0-9]{9}", key))
    if not candidates:
        raise ValueError("No eligible marketing company references found")
    random.Random(seed).shuffle(candidates)
    reserve = max(1, len(candidates) // 20)
    return candidates[reserve:], candidates[:reserve], ids


def company_rows(count, seed, initial, excluded):
    rng = random.Random(seed)
    fake = Faker()
    fake.seed_instance(seed)
    keys = initial[:count]
    used = set(excluded)
    while len(keys) < count:
        key = f"30{rng.randrange(10**9):09d}"
        if key not in used:
            keys.append(key)
            used.add(key)

    # Company attributes are synthetic and independent of lead contact details.
    rng.shuffle(keys)
    return [
        (key, fake.company(), rng.choice(COUNTRIES), rng.random() < 0.95)
        for key in keys
    ]


def load(conn, companies, supplier_count, seed):
    # Serialize initial loads so two writers cannot both pass the empty check.
    conn.execute("LOCK TABLE b2b.companies, b2b.suppliers IN SHARE ROW EXCLUSIVE MODE")
    if conn.execute(
        "SELECT EXISTS (SELECT FROM b2b.companies) OR EXISTS (SELECT FROM b2b.suppliers)"
    ).fetchone()[0]:
        raise SystemExit("Initial load refused: companies or suppliers already populated.")

    with conn.cursor() as cur:
        with cur.copy(
            "COPY b2b.companies (cuit, company_name, country_code, is_active) FROM STDIN"
        ) as copy:
            for row in companies:
                copy.write_row(row)

        # Identity sequences can have gaps. Sample in stable business-key order.
        cur.execute("SELECT company_id FROM b2b.companies ORDER BY cuit")
        suppliers = random.Random(seed).sample(cur.fetchall(), supplier_count)
        with cur.copy("COPY b2b.suppliers (supplier_id) FROM STDIN") as copy:
            for row in suppliers:
                copy.write_row(row)


def customer_rows(count, seed):
    fake = Faker()
    fake.seed_instance(seed)
    rng = random.Random(seed)
    # Ages 18 through 85 on 2026-12-22, independent of the execution date.
    first, last = date(1940, 12, 23), date(2008, 12, 22)
    for i in range(1, count + 1):
        dob = first + timedelta(days=rng.randint(0, (last - first).days))
        yield f"DOC{i:09d}", fake.name(), dob


def company_customer_rows(companies, customers, count, seed):
    rng = random.Random(seed)
    # Spread extra links evenly, then sample distinct companies per customer.
    base, extra = divmod(count, len(customers))
    additional = set(rng.sample(customers, extra))
    for customer in customers:
        degree = base + int(customer in additional)
        for company in rng.sample(companies, degree):
            yield company, customer


def platform_user_rows(companies, count, seed):
    rng = random.Random(seed)
    for i in range(1, count + 1):
        yield rng.choice(companies), f"user_{i:07d}", rng.random() < 0.95


def load_customers(conn, args):
    conn.execute(
        "LOCK TABLE b2b.customers, b2b.company_customers, b2b.platform_users "
        "IN SHARE ROW EXCLUSIVE MODE"
    )
    if conn.execute(
        "SELECT EXISTS (SELECT FROM b2b.customers) "
        "OR EXISTS (SELECT FROM b2b.company_customers) "
        "OR EXISTS (SELECT FROM b2b.platform_users)"
    ).fetchone()[0]:
        raise SystemExit("Customer load refused: target tables already populated.")

    companies = [row[0] for row in conn.execute(
        "SELECT company_id FROM b2b.companies WHERE is_active ORDER BY cuit"
    )]
    if not companies:
        raise SystemExit("Load active companies first.")
    if not args.customers <= args.relationships <= args.customers * len(companies):
        raise SystemExit("Require between one and all active companies per customer.")

    with conn.cursor() as cur:
        with cur.copy(
            "COPY b2b.customers (document_number, full_name, date_of_birth) FROM STDIN"
        ) as copy:
            for row in customer_rows(args.customers, args.seed):
                copy.write_row(row)

        customers = [row[0] for row in cur.execute(
            "SELECT customer_id FROM b2b.customers ORDER BY document_number"
        )]
        with cur.copy(
            "COPY b2b.company_customers (company_id, customer_id) FROM STDIN"
        ) as copy:
            for row in company_customer_rows(companies, customers, args.relationships, args.seed):
                copy.write_row(row)

        with cur.copy(
            "COPY b2b.platform_users (company_id, username, is_active) FROM STDIN"
        ) as copy:
            for row in platform_user_rows(companies, args.users, args.seed):
                copy.write_row(row)


# Product families and typical wholesale ranges in USD.
PRODUCTS = [
    ("Computers", "Business laptop", 500, 1800),
    ("Displays", "Office monitor", 120, 600),
    ("Networking", "Managed switch", 80, 1200),
    ("Storage", "External SSD", 45, 350),
    ("Peripherals", "Wireless keyboard", 20, 120),
    ("Furniture", "Ergonomic chair", 100, 550),
    ("Printing", "Laser printer", 150, 750),
    ("Audio", "Conference headset", 30, 200),
]


def load_products(conn, args):
    conn.execute(
        "LOCK TABLE b2b.products, b2b.supplier_products, b2b.company_catalog "
        "IN SHARE ROW EXCLUSIVE MODE"
    )
    if conn.execute(
        "SELECT EXISTS (SELECT FROM b2b.products) "
        "OR EXISTS (SELECT FROM b2b.supplier_products) "
        "OR EXISTS (SELECT FROM b2b.company_catalog)"
    ).fetchone()[0]:
        raise SystemExit("Product load refused: target tables already populated.")

    buyers = [r[0] for r in conn.execute(
        "SELECT company_id FROM b2b.companies WHERE is_active ORDER BY cuit"
    )]
    suppliers = [r[0] for r in conn.execute(
        """SELECT supplier_id FROM b2b.suppliers s
           JOIN b2b.companies c ON c.company_id = s.supplier_id
           WHERE s.is_active AND c.is_active ORDER BY c.cuit"""
    )]
    if len(suppliers) < args.suppliers_per_product:
        raise SystemExit("Insufficient active suppliers for requested offers per product.")

    rng = random.Random(args.seed)
    base_prices = {}
    with conn.cursor() as cur:
        with cur.copy("COPY b2b.products (sku, product_name, category) FROM STDIN") as copy:
            for i in range(1, args.products + 1):
                category, name, low, high = rng.choice(PRODUCTS)
                sku = f"SKU-{i:08d}"
                base_prices[sku] = rng.randint(low, high)
                copy.write_row((sku, f"{name} {i:04d}", category))

        products = cur.execute("SELECT product_id, sku FROM b2b.products ORDER BY sku").fetchall()
        offers = []
        with cur.copy(
            "COPY b2b.supplier_products (supplier_id, product_id, default_price) FROM STDIN"
        ) as copy:
            for product, sku in products:
                for supplier in rng.sample(suppliers, args.suppliers_per_product):
                    price = Decimal(base_prices[sku] * rng.randint(90, 110)) / 100
                    offer = (supplier, product, price)
                    offers.append(offer)
                    copy.write_row(offer)

        rng.shuffle(buyers)
        base, extra = divmod(args.catalog_size, len(buyers))
        supplier_ids = set(suppliers)
        with cur.copy(
            "COPY b2b.company_catalog "
            "(company_id, supplier_id, product_id, selling_price) FROM STDIN"
        ) as copy:
            for i, buyer in enumerate(buyers):
                eligible = offers
                if buyer in supplier_ids:
                    eligible = [offer for offer in offers if offer[0] != buyer]
                count = base + int(i < extra)
                if count > len(eligible):
                    raise SystemExit("Too few eligible offers for the requested catalog size.")
                for supplier, product, price in rng.sample(eligible, count):
                    markup = rng.randint(args.min_markup, args.max_markup)
                    selling = (price * (100 + markup) / 100).quantize(
                        Decimal("0.01"), rounding=ROUND_HALF_UP
                    )
                    copy.write_row((buyer, supplier, product, selling))


ORDER_STATUSES = ("PENDING", "CONFIRMED", "SHIPPED", "DELIVERED", "CANCELLED")


def order_inputs(conn):
    customers = defaultdict(list)
    countries = {}
    for buyer, customer, country in conn.execute(
        """
        SELECT company_id, customer_id, country_code
        FROM b2b.company_customers cc
        JOIN b2b.companies c USING (company_id)
        JOIN b2b.customers USING (customer_id)
        WHERE cc.is_active AND c.is_active
        ORDER BY c.cuit, document_number
        """
    ):
        customers[buyer].append(customer)
        countries[buyer] = country

    catalogs = defaultdict(list)
    for buyer, supplier, product, cost, price in conn.execute(
        """
        SELECT cc.company_id, cc.supplier_id, cc.product_id, sp.default_price, cc.selling_price
        FROM b2b.company_catalog cc
        JOIN b2b.supplier_products sp USING (supplier_id, product_id)
        JOIN b2b.products p USING (product_id)
        JOIN b2b.suppliers s USING (supplier_id)
        JOIN b2b.companies sc ON sc.company_id = s.supplier_id
        WHERE cc.is_active AND sp.is_active AND p.is_active AND s.is_active AND sc.is_active
        ORDER BY sc.cuit, p.sku
        """
    ):
        catalogs[buyer].append((supplier, product, cost, price))
    return customers, countries, catalogs


def load_orders(conn, args):
    conn.execute("LOCK TABLE b2b.orders, b2b.order_items IN SHARE ROW EXCLUSIVE MODE")
    if conn.execute(
        "SELECT EXISTS (SELECT FROM b2b.orders) OR EXISTS (SELECT FROM b2b.order_items)"
    ).fetchone()[0]:
        raise SystemExit("Order load refused: target tables already populated.")

    customers, countries, catalogs = order_inputs(conn)
    buyers = [buyer for buyer in customers if catalogs[buyer]]
    if not buyers:
        raise SystemExit("Load active customer relationships and catalogs first.")

    rng = random.Random(args.seed)
    rng.shuffle(buyers)
    recent_buyers = buyers[len(buyers) // 20:]  # Reserve 5% for report 6.
    # Include the partial as-of month. The upper bound is exclusive.
    year, month = divmod(args.as_of.year * 12 + args.as_of.month - args.history_months, 12)
    start = datetime(year, month + 1, 1, tzinfo=timezone.utc)
    days = (args.as_of - start.date()).days + 1
    line_count = 0

    with conn.cursor() as cur:
        for offset in range(0, args.orders, 2000):
            size = min(2000, args.orders - offset)
            # COPY accepts explicit identity values. Allocate real sequence keys first.
            cur.execute(
                """SELECT nextval(pg_get_serial_sequence('b2b.orders', 'order_id'))
                   FROM generate_series(1, %s)""",
                (size,),
            )
            headers, lines = [], []
            for (order_id,) in cur:
                ordered = start + timedelta(seconds=rng.randrange(days * 86400))
                age = (args.as_of - ordered.date()).days
                buyer = rng.choice(recent_buyers if age < 90 else buyers)
                weights = (5, 10, 10, 65, 10) if age < 30 else (0, 0, 0, 90, 10)
                status = rng.choices(ORDER_STATUSES, weights=weights)[0]
                headers.append((order_id, buyer, rng.choice(customers[buyer]), status,
                                countries[buyer], ordered))
                offers = catalogs[buyer]
                count = rng.randint(1, min(args.max_items, len(offers)))
                for supplier, product, cost, price in rng.sample(offers, count):
                    lines.append((order_id, buyer, supplier, product, rng.randint(1, 10),
                                  cost, price))

            with cur.copy(
                """COPY b2b.orders (order_id, company_id, customer_id, status,
                   shipping_country_code, ordered_at) FROM STDIN"""
            ) as copy:
                for header in headers:
                    copy.write_row(header)
            with cur.copy(
                """COPY b2b.order_items (order_id, company_id, supplier_id, product_id,
                   quantity, supplier_unit_price, selling_unit_price) FROM STDIN"""
            ) as copy:
                for line in lines:
                    copy.write_row(line)
            line_count += len(lines)
    return line_count


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--stage", choices=("companies", "customers", "products", "orders"), default="companies")
    parser.add_argument("--orders", type=int, default=50000)
    parser.add_argument("--max-items", type=int, default=5)
    parser.add_argument("--history-months", type=int, default=18)
    parser.add_argument("--as-of", type=date.fromisoformat, default=date(2026, 12, 22))
    parser.add_argument("--products", type=int, default=1000)
    parser.add_argument("--suppliers-per-product", type=int, default=3)
    parser.add_argument("--catalog-size", type=int, default=50000)
    parser.add_argument("--min-markup", type=int, default=10, help="Minimum markup in percent")
    parser.add_argument("--max-markup", type=int, default=35, help="Maximum markup in percent")
    parser.add_argument("--customers", type=int, default=20000)
    parser.add_argument("--relationships", type=int, default=25000)
    parser.add_argument("--users", type=int, default=5000)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--companies", type=int, default=2000)
    parser.add_argument("--suppliers", type=int, default=100)
    parser.add_argument("--workbook", type=Path, default=WORKBOOK)
    args = parser.parse_args()
    if args.stage == "companies":
        if args.companies < 1 or not 0 <= args.suppliers <= args.companies:
            parser.error("Require companies > 0 and 0 <= suppliers <= companies")
        initial, reserved, excluded = marketing_ids(args.workbook, args.seed)
        companies = company_rows(args.companies, args.seed, initial, excluded)
    elif args.stage == "products":
        if min(args.products, args.suppliers_per_product, args.catalog_size) < 1:
            parser.error("Product, supplier and catalog counts must be positive")
        if not 0 <= args.min_markup <= args.max_markup:
            parser.error("Require 0 <= min-markup <= max-markup")
    elif args.stage == "orders":
        if min(args.orders, args.max_items, args.history_months) < 1:
            parser.error("Orders, maximum items and history months must be positive")
        if args.history_months > (args.as_of.year - 1) * 12 + args.as_of.month:
            parser.error("History window starts before year 1")
    elif args.customers < 1 or args.users < 0:
        parser.error("Require customers > 0 and users >= 0")

    with psycopg.connect(
        host=os.environ["POSTGRES_HOST"],
        port=os.environ["POSTGRES_PORT"],
        dbname=os.environ["POSTGRES_DB"],
        user=os.environ["POSTGRES_USER"],
        password=os.environ["POSTGRES_PASSWORD"],
        connect_timeout=5,
    ) as conn:
        if args.stage == "customers":
            load_customers(conn, args)
        elif args.stage == "products":
            load_products(conn, args)
        elif args.stage == "orders":
            line_count = load_orders(conn, args)
        else:
            load(conn, companies, args.suppliers, args.seed)

    if args.stage == "orders":
        print(f"Orders: {args.orders}, order items: {line_count}")
        return
    if args.stage == "products":
        print(f"Products: {args.products}, offers: {args.products * args.suppliers_per_product}, "
              f"listings: {args.catalog_size}")
        return
    if args.stage == "customers":
        print(f"Customers: {args.customers}, links: {args.relationships}, users: {args.users}")
        return

    print(f"Companies: {len(companies)}, suppliers: {args.suppliers}, "
          f"marketing keys matched: {min(len(initial), len(companies))}, "
          f"reserved: {len(reserved)}")


if __name__ == "__main__":
    main()
