-- Include never-ordered companies. Resolve historical keys before the anti-join.
SELECT c.company_id, c.company_name, c.country_code
FROM warehouse.dim_company c
WHERE c.is_active AND c.valid_to IS NULL
  AND NOT EXISTS (
      SELECT 1
      FROM warehouse.fact_orders o
      JOIN warehouse.dim_company h USING (company_key)
      WHERE h.company_id = c.company_id
        AND o.status IN ('CONFIRMED', 'SHIPPED', 'DELIVERED')
        AND o.ordered_at >= $as_of::DATE - 89
        AND o.ordered_at < $as_of::DATE + 1
  )
ORDER BY c.company_id;
