SELECT * EXCLUDE (updated_at), CASE
    WHEN trim(document_number) = '' OR trim(full_name) = '' THEN 'missing_identity'
    WHEN date_of_birth > current_date THEN 'future_birth_date'
END AS reason
FROM raw.customers;
