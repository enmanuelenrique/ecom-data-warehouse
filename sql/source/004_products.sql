-- Product identity is independent of supplier pricing.
CREATE TABLE IF NOT EXISTS b2b.products (
    product_id BIGINT GENERATED ALWAYS AS IDENTITY,
    sku VARCHAR(50) NOT NULL,
    product_name VARCHAR(200) NOT NULL,
    category VARCHAR(100) NOT NULL,
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,

    CONSTRAINT pk_products PRIMARY KEY (product_id),
    CONSTRAINT uq_products_sku UNIQUE (sku),
    CONSTRAINT ck_products_sku CHECK (BTRIM(sku) <> ''),
    CONSTRAINT ck_products_name CHECK (BTRIM(product_name) <> ''),
    CONSTRAINT ck_products_category CHECK (BTRIM(category) <> '')
);

-- Current supplier offers and default prices.
CREATE TABLE IF NOT EXISTS b2b.supplier_products (
    supplier_id BIGINT,
    product_id BIGINT,
    default_price NUMERIC(18,2) NOT NULL,
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,

    CONSTRAINT pk_supplier_products PRIMARY KEY (supplier_id, product_id),
    CONSTRAINT fk_supplier_products_suppliers FOREIGN KEY (supplier_id)
        REFERENCES b2b.suppliers (supplier_id),
    CONSTRAINT fk_supplier_products_products FOREIGN KEY (product_id)
        REFERENCES b2b.products (product_id),
    CONSTRAINT ck_supplier_products_price CHECK (default_price >= 0 AND default_price <> 'NaN')
);

-- Companies set selling prices for specific supplier offers.
CREATE TABLE IF NOT EXISTS b2b.company_catalog (
    company_id BIGINT,
    supplier_id BIGINT,
    product_id BIGINT,
    selling_price NUMERIC(18,2) NOT NULL,
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,

    CONSTRAINT pk_company_catalog PRIMARY KEY (company_id, supplier_id, product_id),
    CONSTRAINT fk_company_catalog_companies FOREIGN KEY (company_id)
        REFERENCES b2b.companies (company_id),
    CONSTRAINT fk_company_catalog_supplier_products FOREIGN KEY (supplier_id, product_id)
        REFERENCES b2b.supplier_products (supplier_id, product_id),
    CONSTRAINT ck_company_catalog_price CHECK (selling_price >= 0 AND selling_price <> 'NaN')
);
