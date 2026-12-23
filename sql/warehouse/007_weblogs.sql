-- Only the most recent committed batch is kept in raw and staging.
CREATE TABLE IF NOT EXISTS raw.weblogs (
    line_number BIGINT NOT NULL,
    log_line VARCHAR NOT NULL
);

CREATE TABLE IF NOT EXISTS staging.weblogs (
    line_number BIGINT NOT NULL,
    event_key VARCHAR NOT NULL,
    event_timestamp TIMESTAMPTZ,
    client_ip VARCHAR,
    username VARCHAR,
    company_key BIGINT,
    country_code VARCHAR,
    device_category VARCHAR,
    user_agent VARCHAR,
    reason VARCHAR,
    is_duplicate BOOLEAN NOT NULL
);

-- A null username and company key identify an anonymous request.
CREATE TABLE IF NOT EXISTS warehouse.fact_web_activity (
    event_key VARCHAR PRIMARY KEY,
    event_timestamp TIMESTAMPTZ NOT NULL,
    client_ip VARCHAR NOT NULL,
    username VARCHAR,
    company_key BIGINT,
    country_code VARCHAR NOT NULL,
    device_category VARCHAR NOT NULL,
    user_agent VARCHAR NOT NULL,
    file_digest VARCHAR NOT NULL,
    line_number BIGINT NOT NULL,
    CHECK ((username IS NULL) = (company_key IS NULL))
);
