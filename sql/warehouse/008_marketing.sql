CREATE TABLE IF NOT EXISTS raw.marketing_leads (
    row_number BIGINT PRIMARY KEY,
    lead_id VARCHAR, company_name VARCHAR, contact_name VARCHAR, email VARCHAR,
    country VARCHAR, campaign VARCHAR, created_at VARCHAR,
    converted_company_id VARCHAR, converted_at VARCHAR, source VARCHAR
);

CREATE SEQUENCE IF NOT EXISTS warehouse.campaign_keys;
CREATE TABLE IF NOT EXISTS warehouse.dim_campaign (
    campaign_key BIGINT PRIMARY KEY DEFAULT nextval('warehouse.campaign_keys'),
    campaign_name VARCHAR UNIQUE NOT NULL
);

CREATE TABLE IF NOT EXISTS warehouse.fact_marketing_lead (
    lead_id VARCHAR PRIMARY KEY,
    campaign_key BIGINT NOT NULL,
    country_code VARCHAR,
    acquisition_source VARCHAR,
    created_at TIMESTAMPTZ NOT NULL,
    converted_company_key BIGINT,
    converted_at TIMESTAMPTZ,
    conversion_status VARCHAR NOT NULL
);

CREATE TABLE IF NOT EXISTS audit.marketing_corrections (
    step_id UUID NOT NULL, row_number BIGINT NOT NULL,
    field_name VARCHAR NOT NULL, original_value VARCHAR, corrected_value VARCHAR,
    reason VARCHAR NOT NULL
);
