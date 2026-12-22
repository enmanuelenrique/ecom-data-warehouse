SELECT * EXCLUDE (updated_at), CASE
    WHEN trim(sku) = '' OR trim(product_name) = '' OR trim(category) = ''
    THEN 'missing_product_attribute'
END AS reason
FROM raw.products;
