SELECT r.order_item_id, r.order_id, o.company_key, o.customer_id, r.supplier_id,
       r.product_id, r.quantity, r.supplier_unit_price, r.selling_unit_price,
       CASE WHEN o.order_id IS NULL THEN 'missing_order'
            WHEN c.company_id IS DISTINCT FROM r.company_id THEN 'company_mismatch'
            WHEN s.supplier_id IS NULL THEN 'missing_supplier'
            WHEN p.product_id IS NULL THEN 'missing_product'
            WHEN r.quantity <= 0 THEN 'invalid_quantity'
            WHEN r.supplier_unit_price < 0 OR r.selling_unit_price < 0 THEN 'negative_price'
       END AS reason
FROM raw.order_items r
LEFT JOIN warehouse.fact_orders o USING (order_id)
LEFT JOIN warehouse.dim_company c ON c.company_key = o.company_key
LEFT JOIN warehouse.dim_supplier s ON s.supplier_id = r.supplier_id
LEFT JOIN warehouse.dim_product p ON p.product_id = r.product_id;
