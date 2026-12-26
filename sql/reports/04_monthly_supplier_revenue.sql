SELECT date_trunc('month', o.ordered_at)::DATE AS month_start,
       d.supplier_id, d.supplier_name, sum(s.quantity) AS units_sold,
       sum(s.supplier_revenue) AS supplier_revenue
FROM warehouse.fact_sales s
JOIN warehouse.fact_orders o USING (order_id)
JOIN warehouse.dim_supplier d USING (supplier_id)
WHERE o.status IN ('CONFIRMED', 'SHIPPED', 'DELIVERED')
GROUP BY 1, 2, 3
ORDER BY month_start, supplier_revenue DESC, d.supplier_id;
