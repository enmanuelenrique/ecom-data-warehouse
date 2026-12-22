CREATE TABLE IF NOT EXISTS audit.runs (
    run_id UUID PRIMARY KEY,
    pipeline VARCHAR NOT NULL,
    started_at TIMESTAMPTZ NOT NULL DEFAULT current_timestamp,
    finished_at TIMESTAMPTZ,
    status VARCHAR NOT NULL CHECK (status IN ('running', 'success', 'failed')),
    error_type VARCHAR
);

-- Each step is one independently committed attempt.
CREATE TABLE IF NOT EXISTS audit.steps (
    step_id UUID PRIMARY KEY,
    run_id UUID NOT NULL,
    source VARCHAR NOT NULL,
    step_name VARCHAR NOT NULL,
    started_at TIMESTAMPTZ NOT NULL DEFAULT current_timestamp,
    finished_at TIMESTAMPTZ,
    status VARCHAR NOT NULL CHECK (status IN ('running', 'success', 'failed')),
    marker VARCHAR,
    rows_read BIGINT,
    rows_written BIGINT,
    rejected BIGINT,
    duplicates BIGINT,
    inserted BIGINT,
    updated BIGINT,
    unchanged BIGINT,
    corrected BIGINT,
    error_type VARCHAR
);

-- A marker can represent a timestamp, composite cursor or file fingerprint.
CREATE TABLE IF NOT EXISTS audit.checkpoints (
    source VARCHAR NOT NULL,
    entity VARCHAR NOT NULL,
    marker VARCHAR NOT NULL,
    step_id UUID NOT NULL,
    advanced_at TIMESTAMPTZ NOT NULL DEFAULT current_timestamp,
    PRIMARY KEY (source, entity)
);

CREATE TABLE IF NOT EXISTS quarantine.rejected_records (
    step_id UUID NOT NULL,
    run_id UUID NOT NULL,
    source VARCHAR NOT NULL,
    input_reference VARCHAR NOT NULL,
    payload JSON NOT NULL,
    reason VARCHAR NOT NULL,
    retryable BOOLEAN NOT NULL DEFAULT false,
    recorded_at TIMESTAMPTZ NOT NULL DEFAULT current_timestamp
);
