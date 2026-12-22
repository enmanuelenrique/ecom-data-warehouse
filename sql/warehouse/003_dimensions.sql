CREATE SEQUENCE IF NOT EXISTS warehouse.company_keys;

-- One version per company per half-open interval [valid_from, valid_to).
-- A null valid_to denotes the current version.
CREATE TABLE IF NOT EXISTS warehouse.dim_company (
    company_key BIGINT PRIMARY KEY DEFAULT nextval('warehouse.company_keys'),
    company_id BIGINT NOT NULL,
    cuit VARCHAR NOT NULL,
    company_name VARCHAR NOT NULL,
    country_code VARCHAR NOT NULL,
    is_active BOOLEAN NOT NULL,
    valid_from TIMESTAMPTZ NOT NULL,
    valid_to TIMESTAMPTZ,
    UNIQUE (company_id, valid_from),
    CHECK (valid_to IS NULL OR valid_from < valid_to)
);

-- Type 1 dimensions use stable source IDs.
CREATE TABLE IF NOT EXISTS warehouse.dim_customer (
    customer_id BIGINT PRIMARY KEY,
    document_number VARCHAR NOT NULL,
    full_name VARCHAR NOT NULL,
    date_of_birth DATE NOT NULL
);

CREATE TABLE IF NOT EXISTS warehouse.dim_supplier (
    supplier_id BIGINT PRIMARY KEY,
    supplier_name VARCHAR NOT NULL,
    is_active BOOLEAN NOT NULL
);

CREATE TABLE IF NOT EXISTS warehouse.dim_product (
    product_id BIGINT PRIMARY KEY,
    sku VARCHAR NOT NULL,
    product_name VARCHAR NOT NULL,
    category VARCHAR NOT NULL,
    is_active BOOLEAN NOT NULL
);

CREATE TABLE IF NOT EXISTS warehouse.dim_country (
    country_code VARCHAR PRIMARY KEY,
    country_name VARCHAR NOT NULL
);
