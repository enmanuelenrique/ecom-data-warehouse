-- Materialize decisions before closing any current versions.
CREATE OR REPLACE TABLE staging.companies AS
WITH checked AS (
    SELECT r.*, d.company_key AS previous_key,
           CASE
               WHEN r.company_id <= 0 THEN 'invalid_company_id'
               WHEN NOT coalesce(regexp_full_match(r.cuit, '[0-9]{11}'), false) THEN 'invalid_cuit'
               WHEN coalesce(trim(r.company_name), '') = '' THEN 'missing_name'
               WHEN r.country_code IS NULL OR r.country_code NOT IN
                    ('AR','BR','US','CL','UY','MX','CO','PY') THEN 'unsupported_country'
               WHEN r.is_active IS NULL THEN 'missing_activity'
               WHEN r.updated_at IS NULL THEN 'missing_timestamp'
               WHEN r.updated_at < d.valid_from THEN 'stale_timestamp'
           END AS issue,
           (r.cuit, r.company_name, r.country_code, r.is_active) IS DISTINCT FROM
           (d.cuit, d.company_name, d.country_code, d.is_active) AS changed,
           d.valid_from
    FROM raw.companies r
    LEFT JOIN warehouse.dim_company d
      ON d.company_id = r.company_id AND d.valid_to IS NULL
)
SELECT * EXCLUDE (changed, valid_from, issue),
       CASE WHEN issue IS NOT NULL THEN issue
            WHEN changed AND updated_at = valid_from THEN 'timestamp_conflict'
       END AS reason,
       CASE WHEN previous_key IS NULL THEN 'insert'
            WHEN changed THEN 'update' ELSE 'unchanged'
       END AS action
FROM checked;
