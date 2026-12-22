-- Create the namespace for the B2B transactional source.
-- IF NOT EXISTS allows repeated initialization without dropping existing data.

CREATE SCHEMA IF NOT EXISTS b2b;

COMMENT ON SCHEMA b2b IS
    'Transactional source for the B2B e-commerce platform.';
