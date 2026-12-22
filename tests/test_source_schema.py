"""Integration tests against an initialized PostgreSQL b2b schema."""

import os
from uuid import uuid4

import psycopg
import pytest


@pytest.fixture
def source_connection():
    with psycopg.connect(
        host=os.environ["POSTGRES_HOST"],
        port=os.environ["POSTGRES_PORT"],
        dbname=os.environ["POSTGRES_DB"],
        user=os.environ["POSTGRES_USER"],
        password=os.environ["POSTGRES_PASSWORD"],
        connect_timeout=5,
    ) as conn:
        with conn.transaction(force_rollback=True):
            yield conn


def insert_company(conn, name):
    # Retry a collision without aborting the surrounding test transaction.
    while True:
        cuit = f"30{uuid4().int % 10**9:09d}"
        row = conn.execute(
            """
            INSERT INTO b2b.companies (cuit, company_name, country_code)
            VALUES (%s, %s, 'AR')
            ON CONFLICT (cuit) DO NOTHING
            RETURNING company_id, cuit
            """,
            (cuit, name),
        ).fetchone()
        if row:
            return row


@pytest.fixture
def test_order(source_connection):
    conn = source_connection
    company, _ = insert_company(conn, "Test buyer")
    supplier, _ = insert_company(conn, "Test supplier")
    conn.execute("INSERT INTO b2b.suppliers (supplier_id) VALUES (%s)", (supplier,))
    customer = conn.execute(
        """
        INSERT INTO b2b.customers (document_number, full_name, date_of_birth)
        VALUES (%s, 'Test customer', DATE '1990-01-01') RETURNING customer_id
        """,
        (uuid4().hex,),
    ).fetchone()[0]
    conn.execute(
        "INSERT INTO b2b.company_customers (company_id, customer_id) VALUES (%s, %s)",
        (company, customer),
    )
    product = conn.execute(
        """
        INSERT INTO b2b.products (sku, product_name, category)
        VALUES (%s, 'Test product', 'Test') RETURNING product_id
        """,
        (uuid4().hex,),
    ).fetchone()[0]
    conn.execute(
        """
        INSERT INTO b2b.supplier_products (supplier_id, product_id, default_price)
        VALUES (%s, %s, 80.00)
        """,
        (supplier, product),
    )
    conn.execute(
        """
        INSERT INTO b2b.company_catalog (company_id, supplier_id, product_id, selling_price)
        VALUES (%s, %s, %s, 100.00)
        """,
        (company, supplier, product),
    )
    order = conn.execute(
        """
        INSERT INTO b2b.orders (company_id, customer_id, shipping_country_code)
        VALUES (%s, %s, 'AR') RETURNING order_id
        """,
        (company, customer),
    ).fetchone()[0]
    return conn.execute(
        """
        INSERT INTO b2b.order_items (
            order_id, company_id, supplier_id, product_id, quantity,
            supplier_unit_price, selling_unit_price
        )
        SELECT %s, company_id, supplier_id, product_id, 1, default_price, selling_price
        FROM b2b.company_catalog
        JOIN b2b.supplier_products USING (supplier_id, product_id)
        WHERE company_id = %s AND supplier_id = %s AND product_id = %s
        RETURNING order_item_id
        """,
        (order, company, supplier, product),
    ).fetchone()[0]


def test_duplicate_cuit_rejected(source_connection):
    _, cuit = insert_company(source_connection, "First company")
    with pytest.raises(psycopg.errors.UniqueViolation) as exc:
        source_connection.execute(
            """
            INSERT INTO b2b.companies (cuit, company_name, country_code)
            VALUES (%s, 'Second company', 'AR')
            """,
            (cuit,),
        )
    assert exc.value.diag.constraint_name == "uq_companies_cuit"


def test_invalid_quantity_rejected(source_connection, test_order):
    with pytest.raises(psycopg.errors.CheckViolation) as exc:
        source_connection.execute(
            "UPDATE b2b.order_items SET quantity = 0 WHERE order_item_id = %s",
            (test_order,),
        )
    assert exc.value.diag.constraint_name == "ck_order_items_quantity"


def test_historical_prices_preserved(source_connection, test_order):
    conn = source_connection
    supplier_price = conn.execute(
        """
        UPDATE b2b.supplier_products AS sp
        SET default_price = 90.00, updated_at = clock_timestamp()
        FROM b2b.order_items AS i
        WHERE i.order_item_id = %s AND sp.supplier_id = i.supplier_id
          AND sp.product_id = i.product_id
        RETURNING sp.default_price
        """,
        (test_order,),
    ).fetchone()
    catalog_price = conn.execute(
        """
        UPDATE b2b.company_catalog AS c
        SET selling_price = 150.00, updated_at = clock_timestamp()
        FROM b2b.order_items AS i
        WHERE i.order_item_id = %s AND c.company_id = i.company_id
          AND c.supplier_id = i.supplier_id AND c.product_id = i.product_id
        RETURNING c.selling_price
        """,
        (test_order,),
    ).fetchone()
    assert supplier_price == (90,)
    assert catalog_price == (150,)
    historical_prices = conn.execute(
        """
        SELECT supplier_unit_price, selling_unit_price
        FROM b2b.order_items WHERE order_item_id = %s
        """,
        (test_order,),
    ).fetchone()
    assert historical_prices == (80, 100)
