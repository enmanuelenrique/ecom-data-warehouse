-- Try both numeric date conventions. Ambiguous dates have no safe interpretation.
CREATE OR REPLACE TEMP MACRO marketing_date(value_text) AS (
    CASE WHEN try_strptime(value_text, ['%d/%m/%Y %H:%M','%d/%m/%Y %I:%M %p','%d-%m-%Y'])
           <> try_strptime(value_text, ['%m/%d/%Y %H:%M','%m/%d/%Y %I:%M %p','%m-%d-%Y'])
         THEN NULL
         ELSE try_strptime(value_text, [
             '%Y-%m-%d %H:%M:%S','%Y/%m/%d %H:%M:%S','%d-%b-%Y %H:%M','%Y-%m-%d',
             '%d/%m/%Y %H:%M','%d/%m/%Y %I:%M %p','%d-%m-%Y',
             '%m/%d/%Y %H:%M','%m/%d/%Y %I:%M %p','%m-%d-%Y'
         ])::TIMESTAMPTZ END
);

CREATE OR REPLACE TABLE staging.marketing_leads AS
WITH campaigns AS (
    SELECT * FROM (VALUES
        ('FinOps Workshop'), ('Retail Transformation'), ('Manufacturing Analytics'),
        ('Q1 Enterprise ABM'), ('AI Readiness Assessment'), ('Data Platform Webinar'),
        ('Cloud Modernization'), ('Security & Compliance'), ('Partner Referral')
    ) t(label)
), ranked AS (
    SELECT *, row_number() OVER (
        PARTITION BY lead_id, company_name, contact_name, email, country, campaign,
                     created_at, converted_company_id, converted_at, source
        ORDER BY row_number
    ) > 1 AS duplicate
    FROM raw.marketing_leads
), normalized AS (
    SELECT row_number, duplicate, nullif(trim(lead_id), '') AS lead_id, trim(email) AS email,
           count(*) FILTER (NOT duplicate) OVER (PARTITION BY trim(lead_id)) AS variants,
           coalesce(label, nullif(trim(campaign), ''), 'Unknown') AS campaign_name,
           trim(source) AS acquisition_source,
           CASE upper(trim(country))
               WHEN 'ARGENTINA' THEN 'AR' WHEN 'ARG' THEN 'AR'
               WHEN 'BRAZIL' THEN 'BR' WHEN 'BRASIL' THEN 'BR' WHEN 'BRA' THEN 'BR'
               WHEN 'U.S.' THEN 'US' WHEN 'UNITED STATES' THEN 'US'
               WHEN 'CHL' THEN 'CL' WHEN 'CHILE' THEN 'CL'
               WHEN 'URY' THEN 'UY' WHEN 'URUGUAY' THEN 'UY'
               ELSE upper(trim(country))
           END AS code,
           marketing_date(trim(created_at)) AS created_at,
           nullif(trim(converted_company_id), '') AS reference_id,
           nullif(trim(converted_at), '') AS conversion_text,
           marketing_date(trim(converted_at)) AS converted_at
    FROM ranked LEFT JOIN campaigns ON
        replace(replace(lower(trim(campaign)), '-', ' '), '&', 'and')
        = replace(lower(label), '&', 'and')
), versions AS (
    SELECT *, min(valid_from) OVER (PARTITION BY cuit) AS first_seen
    FROM warehouse.dim_company
)
SELECT n.*, g.country_code, c.company_key,
       CASE WHEN lead_id IS NULL OR variants > 1 THEN 'invalid_lead_identity'
            WHEN NOT regexp_full_match(coalesce(email,''), '[^@\s]+@[^@\s.]+(\.[^@\s.]+)+')
                THEN 'invalid_email'
            WHEN n.created_at IS NULL OR n.created_at::DATE > getvariable('marketing_as_of')
                THEN 'invalid_creation_date'
       END AS reason,
       CASE WHEN reference_id IS NULL AND conversion_text IS NULL THEN 'UNCONVERTED'
            WHEN NOT regexp_full_match(coalesce(reference_id,''), '30[0-9]{9}')
                 OR converted_at IS NULL OR converted_at < n.created_at
                 OR converted_at::DATE > getvariable('marketing_as_of') THEN 'INVALID_CONVERSION'
            WHEN c.company_key IS NULL THEN 'PENDING_REFERENCE'
            ELSE 'CONVERTED'
       END AS conversion_status
FROM normalized n
LEFT JOIN warehouse.dim_country g ON n.code = g.country_code
LEFT JOIN versions c ON n.reference_id = c.cuit
    AND (n.converted_at >= c.valid_from OR c.valid_from = c.first_seen)
    AND (c.valid_to IS NULL OR n.converted_at < c.valid_to);
