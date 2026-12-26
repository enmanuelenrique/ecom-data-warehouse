SELECT device_category, count(*) AS total_requests,
       count(DISTINCT username) AS unique_users
FROM warehouse.fact_web_activity
WHERE username IS NOT NULL
GROUP BY device_category
ORDER BY total_requests DESC, device_category
LIMIT 5;
