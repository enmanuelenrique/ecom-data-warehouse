-- Extend only the earliest observed version backwards for historical orders.
WITH versions AS (
    SELECT *, min(valid_from) OVER (PARTITION BY company_id) AS first_seen
    FROM warehouse.dim_company
)
SELECT r.order_id, v.company_key, r.customer_id, r.ordered_at,
       r.shipping_country_code, r.status,
       CASE WHEN v.company_key IS NULL THEN 'missing_company'
            WHEN c.customer_id IS NULL THEN 'missing_customer'
            WHEN g.country_code IS NULL THEN 'unsupported_country'
            WHEN r.status NOT IN ('PENDING','CONFIRMED','SHIPPED','DELIVERED','CANCELLED')
                THEN 'invalid_status'
       END AS reason
FROM raw.orders r
LEFT JOIN versions v ON v.company_id = r.company_id
    AND (v.valid_from <= r.ordered_at OR v.valid_from = v.first_seen)
    AND (v.valid_to IS NULL OR r.ordered_at < v.valid_to)
LEFT JOIN warehouse.dim_customer c USING (customer_id)
LEFT JOIN warehouse.dim_country g ON g.country_code = r.shipping_country_code;
