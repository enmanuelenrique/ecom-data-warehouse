-- CUIT is the external company identifier used for marketing integration.
CREATE TABLE IF NOT EXISTS b2b.companies (
    company_id BIGINT GENERATED ALWAYS AS IDENTITY,
    cuit VARCHAR(11) NOT NULL,
    company_name VARCHAR(200) NOT NULL,
    country_code VARCHAR(2) NOT NULL,
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,

    CONSTRAINT pk_companies PRIMARY KEY (company_id),
    CONSTRAINT uq_companies_cuit UNIQUE (cuit),
    CONSTRAINT ck_companies_cuit CHECK (cuit ~ '^[0-9]{11}$'),
    CONSTRAINT ck_companies_country CHECK (country_code ~ '^[A-Z]{2}$'),
    CONSTRAINT ck_companies_name CHECK (BTRIM(company_name) <> '')
);

-- The shared key allows a company to deactivate its supplier role independently.
CREATE TABLE IF NOT EXISTS b2b.suppliers (
    supplier_id BIGINT,
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,

    CONSTRAINT pk_suppliers PRIMARY KEY (supplier_id),
    CONSTRAINT fk_suppliers_companies FOREIGN KEY (supplier_id)
        REFERENCES b2b.companies (company_id)
);
