-- The order must reference an existing company and customer relationship.
CREATE TABLE IF NOT EXISTS b2b.orders (
    order_id BIGINT GENERATED ALWAYS AS IDENTITY,
    company_id BIGINT NOT NULL,
    customer_id BIGINT NOT NULL,
    status VARCHAR(20) NOT NULL DEFAULT 'PENDING',
    shipping_country_code VARCHAR(2) NOT NULL,
    ordered_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,

    CONSTRAINT pk_orders PRIMARY KEY (order_id),
    CONSTRAINT uq_orders_order_company UNIQUE (order_id, company_id),
    CONSTRAINT fk_orders_company_customers FOREIGN KEY (company_id, customer_id)
        REFERENCES b2b.company_customers (company_id, customer_id),
    CONSTRAINT ck_orders_status CHECK (
        status IN ('PENDING', 'CONFIRMED', 'SHIPPED', 'DELIVERED', 'CANCELLED')
    ),
    CONSTRAINT ck_orders_shipping_country CHECK (shipping_country_code ~ '^[A-Z]{2}$')
);

-- Capture both prices at purchase. The order and catalog must share a company.
CREATE TABLE IF NOT EXISTS b2b.order_items (
    order_item_id BIGINT GENERATED ALWAYS AS IDENTITY,
    order_id BIGINT NOT NULL,
    company_id BIGINT NOT NULL,
    supplier_id BIGINT NOT NULL,
    product_id BIGINT NOT NULL,
    quantity INTEGER NOT NULL,
    supplier_unit_price NUMERIC(18,2) NOT NULL,
    selling_unit_price NUMERIC(18,2) NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,

    CONSTRAINT pk_order_items PRIMARY KEY (order_item_id),
    CONSTRAINT fk_order_items_orders FOREIGN KEY (order_id, company_id)
        REFERENCES b2b.orders (order_id, company_id),
    CONSTRAINT fk_order_items_company_catalog FOREIGN KEY (company_id, supplier_id, product_id)
        REFERENCES b2b.company_catalog (company_id, supplier_id, product_id),
    CONSTRAINT ck_order_items_quantity CHECK (quantity > 0),
    CONSTRAINT ck_order_items_supplier_price CHECK (supplier_unit_price >= 0 AND supplier_unit_price <> 'NaN'),
    CONSTRAINT ck_order_items_selling_price CHECK (selling_unit_price >= 0 AND selling_unit_price <> 'NaN')
);
