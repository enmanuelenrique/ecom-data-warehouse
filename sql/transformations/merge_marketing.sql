INSERT INTO warehouse.dim_campaign (campaign_name)
SELECT DISTINCT campaign_name FROM staging.marketing_leads
WHERE NOT duplicate AND reason IS NULL
EXCEPT SELECT campaign_name FROM warehouse.dim_campaign;

CREATE OR REPLACE TEMP TABLE lead_snapshot AS
SELECT lead_id, campaign_key, country_code, acquisition_source, created_at,
       CASE WHEN conversion_status = 'CONVERTED' THEN company_key END AS converted_company_key,
       CASE WHEN conversion_status = 'CONVERTED' THEN converted_at END AS converted_at,
       conversion_status
FROM staging.marketing_leads JOIN warehouse.dim_campaign USING (campaign_name)
WHERE NOT duplicate AND reason IS NULL;

-- The workbook represents the complete current set of leads.
MERGE INTO warehouse.fact_marketing_lead AS old
USING lead_snapshot AS incoming ON old.lead_id = incoming.lead_id
WHEN MATCHED AND old IS DISTINCT FROM incoming THEN UPDATE
WHEN NOT MATCHED THEN INSERT
WHEN NOT MATCHED BY SOURCE THEN DELETE
RETURNING merge_action;
