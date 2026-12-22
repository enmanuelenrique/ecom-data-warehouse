-- A customer has one identity across purchasing companies.
CREATE TABLE IF NOT EXISTS b2b.customers (
    customer_id BIGINT GENERATED ALWAYS AS IDENTITY,
    document_number VARCHAR(50) NOT NULL,
    full_name VARCHAR(200) NOT NULL,
    date_of_birth DATE NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,

    CONSTRAINT pk_customers PRIMARY KEY (customer_id),
    CONSTRAINT uq_customers_document_number UNIQUE (document_number),
    CONSTRAINT ck_customers_document_number CHECK (BTRIM(document_number) <> ''),
    CONSTRAINT ck_customers_full_name CHECK (BTRIM(full_name) <> '')
);

-- Record each company and customer relationship once.
CREATE TABLE IF NOT EXISTS b2b.company_customers (
    company_id BIGINT,
    customer_id BIGINT,
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,

    CONSTRAINT pk_company_customers PRIMARY KEY (company_id, customer_id),
    CONSTRAINT fk_company_customers_companies FOREIGN KEY (company_id)
        REFERENCES b2b.companies (company_id),
    CONSTRAINT fk_company_customers_customers FOREIGN KEY (customer_id)
        REFERENCES b2b.customers (customer_id)
);

-- Map authenticated weblog usernames to companies.
CREATE TABLE IF NOT EXISTS b2b.platform_users (
    user_id BIGINT GENERATED ALWAYS AS IDENTITY,
    company_id BIGINT NOT NULL,
    username VARCHAR(100) NOT NULL,
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,

    CONSTRAINT pk_platform_users PRIMARY KEY (user_id),
    CONSTRAINT uq_platform_users_username UNIQUE (username),
    CONSTRAINT fk_platform_users_companies FOREIGN KEY (company_id)
        REFERENCES b2b.companies (company_id),
    CONSTRAINT ck_platform_users_username CHECK (BTRIM(username) <> '')
);
