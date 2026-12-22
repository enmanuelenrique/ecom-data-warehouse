SELECT * FROM (VALUES
    ('AR', 'Argentina'), ('BR', 'Brazil'), ('CL', 'Chile'), ('CO', 'Colombia'),
    ('MX', 'Mexico'), ('PY', 'Paraguay'), ('US', 'United States'), ('UY', 'Uruguay')
) AS countries(country_code, country_name);
