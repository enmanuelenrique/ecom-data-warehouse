-- Eleven prior calendar months plus the reporting month through the cutoff.
WITH months AS (
    SELECT month_start::DATE AS month_start
    FROM generate_series(
        date_trunc('month', $as_of::DATE) - INTERVAL '11 months',
        date_trunc('month', $as_of::DATE),
        INTERVAL '1 month'
    ) AS series(month_start)
), sales AS (
    SELECT date_trunc('month', o.ordered_at)::DATE AS month_start,
           sum(s.gross_sales) AS gross_sales
    FROM warehouse.fact_sales s
    JOIN warehouse.fact_orders o USING (order_id)
    WHERE o.status IN ('CONFIRMED', 'SHIPPED', 'DELIVERED')
      AND o.ordered_at >= (SELECT min(month_start) FROM months)
      AND o.ordered_at < $as_of::DATE + 1
    GROUP BY 1
)
SELECT month_start, coalesce(gross_sales, 0) AS gross_sales
FROM months LEFT JOIN sales USING (month_start)
ORDER BY month_start;
