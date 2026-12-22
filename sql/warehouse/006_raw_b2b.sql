-- Latest committed extract per entity. Source timestamps drive the next window.
CREATE TABLE IF NOT EXISTS raw.customers (
    customer_id BIGINT PRIMARY KEY, document_number VARCHAR, full_name VARCHAR,
    date_of_birth DATE, updated_at TIMESTAMPTZ
);
CREATE TABLE IF NOT EXISTS raw.products (
    product_id BIGINT PRIMARY KEY, sku VARCHAR, product_name VARCHAR, category VARCHAR,
    is_active BOOLEAN, updated_at TIMESTAMPTZ
);
CREATE TABLE IF NOT EXISTS raw.suppliers (
    supplier_id BIGINT PRIMARY KEY, supplier_name VARCHAR, is_active BOOLEAN, updated_at TIMESTAMPTZ
);
CREATE TABLE IF NOT EXISTS raw.orders (
    order_id BIGINT PRIMARY KEY, company_id BIGINT, customer_id BIGINT,
    ordered_at TIMESTAMPTZ, shipping_country_code VARCHAR, status VARCHAR, updated_at TIMESTAMPTZ
);
CREATE TABLE IF NOT EXISTS raw.order_items (
    order_item_id BIGINT PRIMARY KEY, order_id BIGINT, company_id BIGINT, supplier_id BIGINT,
    product_id BIGINT, quantity INTEGER, supplier_unit_price DECIMAL(18,2),
    selling_unit_price DECIMAL(18,2), updated_at TIMESTAMPTZ
);
