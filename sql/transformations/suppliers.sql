SELECT r.* EXCLUDE (updated_at), CASE WHEN c.company_key IS NULL THEN 'missing_company' END AS reason
FROM raw.suppliers r
LEFT JOIN warehouse.dim_company c
  ON r.supplier_id = c.company_id AND c.valid_to IS NULL;
