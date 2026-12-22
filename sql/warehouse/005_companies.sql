-- Retain the latest committed extract. Rejected rows are preserved separately.
CREATE TABLE IF NOT EXISTS raw.companies (
    step_id UUID NOT NULL,
    company_id BIGINT PRIMARY KEY,
    cuit VARCHAR,
    company_name VARCHAR,
    country_code VARCHAR,
    is_active BOOLEAN,
    updated_at TIMESTAMPTZ
);
