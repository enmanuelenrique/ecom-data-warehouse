-- Half-open intervals meet at the effective timestamp of the new version.
UPDATE warehouse.dim_company AS d
SET valid_to = s.updated_at
FROM staging.companies s
WHERE d.company_key = s.previous_key AND s.reason IS NULL AND s.action = 'update';

INSERT INTO warehouse.dim_company
    (company_id, cuit, company_name, country_code, is_active, valid_from)
SELECT company_id, cuit, company_name, country_code, is_active, updated_at
FROM staging.companies
WHERE reason IS NULL AND action IN ('insert', 'update');
