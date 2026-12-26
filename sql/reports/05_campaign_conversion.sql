-- The fact grain is one row per accepted lead. All statuses enter the denominator.
SELECT c.campaign_name, count(*) AS total_leads,
       count(*) FILTER (WHERE l.conversion_status = 'CONVERTED') AS converted_leads,
       round(100.0 * converted_leads / count(*), 2) AS conversion_rate_pct
FROM warehouse.fact_marketing_lead l
JOIN warehouse.dim_campaign c USING (campaign_key)
GROUP BY c.campaign_name
ORDER BY conversion_rate_pct DESC, c.campaign_name;
