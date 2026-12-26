-- Aggregate requests first so joining at country grain cannot multiply sales.
WITH top_country AS (
    SELECT country_code, count(*) AS total_requests
    FROM warehouse.fact_web_activity
    WHERE username IS NOT NULL
    GROUP BY country_code
    ORDER BY total_requests DESC, country_code
    LIMIT 1
)
SELECT t.country_code, p.product_id, p.product_name,
       sum(s.quantity) AS units_sold, sum(s.gross_sales) AS gross_sales
FROM warehouse.fact_sales s
JOIN warehouse.fact_orders o USING (order_id)
JOIN warehouse.dim_product p USING (product_id)
JOIN top_country t ON t.country_code = o.shipping_country_code
WHERE o.status IN ('CONFIRMED', 'SHIPPED', 'DELIVERED')
GROUP BY t.country_code, p.product_id, p.product_name
ORDER BY units_sold DESC, p.product_id
LIMIT 10;
