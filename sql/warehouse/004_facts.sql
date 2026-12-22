-- One current header per source order, including cancellations.
CREATE TABLE IF NOT EXISTS warehouse.fact_orders (
    order_id BIGINT PRIMARY KEY,
    company_key BIGINT NOT NULL,
    customer_id BIGINT NOT NULL,
    ordered_at TIMESTAMPTZ NOT NULL,
    shipping_country_code VARCHAR NOT NULL,
    status VARCHAR NOT NULL
);

-- One line per source order item. Join fact_orders for status and destination.
CREATE TABLE IF NOT EXISTS warehouse.fact_sales (
    order_item_id BIGINT PRIMARY KEY,
    order_id BIGINT NOT NULL,
    company_key BIGINT NOT NULL,
    customer_id BIGINT NOT NULL,
    supplier_id BIGINT NOT NULL,
    product_id BIGINT NOT NULL,
    quantity INTEGER NOT NULL CHECK (quantity > 0),
    supplier_unit_price DECIMAL(18,2) NOT NULL CHECK (supplier_unit_price >= 0),
    selling_unit_price DECIMAL(18,2) NOT NULL CHECK (selling_unit_price >= 0),
    gross_sales DECIMAL(30,2) GENERATED ALWAYS AS
        (quantity::DECIMAL(10,0) * selling_unit_price),
    supplier_revenue DECIMAL(30,2) GENERATED ALWAYS AS
        (quantity::DECIMAL(10,0) * supplier_unit_price)
);
