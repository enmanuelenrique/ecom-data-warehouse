DELETE FROM staging.weblogs;

INSERT INTO staging.weblogs
WITH parsed AS (
    SELECT line_number, sha256(log_line) AS event_key,
           regexp_extract(log_line,
               '^(\S+) \S+ (\S+) \[([^\]]+)\] "(?:[^"\\]|\\.)*" [1-5][0-9]{2} (?:[0-9]+|-) "(?:[^"\\]|\\.)*" "((?:[^"\\]|\\.)*)"$',
               ['ip', 'login', 'stamp', 'agent']) AS fields
    FROM raw.weblogs
), normalized AS (
    SELECT line_number, event_key, fields.ip AS client_ip,
           nullif(fields.login, '-') AS username, fields.agent AS user_agent,
           try_strptime(fields.stamp, '%d/%b/%Y:%H:%M:%S %z') AS event_timestamp,
           -- Private networks are a synthetic fixture, not a real GeoIP lookup.
           CASE WHEN regexp_full_match(fields.ip, '10\.[0-9]{2}\.[0-9]{1,3}\.[0-9]{1,3}')
                     AND try_cast(split_part(fields.ip, '.', 3) AS INTEGER) <= 255
                     AND try_cast(split_part(fields.ip, '.', 4) AS INTEGER) <= 255
                THEN CASE split_part(fields.ip, '.', 2)
                    WHEN '10' THEN 'AR' WHEN '20' THEN 'BR' WHEN '30' THEN 'US'
                    WHEN '40' THEN 'CL' WHEN '50' THEN 'UY' WHEN '60' THEN 'MX'
                    WHEN '70' THEN 'CO' WHEN '80' THEN 'PY'
                END
           END AS country_code,
           CASE
               WHEN regexp_matches(fields.agent, 'bot|crawler|spider', 'i') THEN 'bot'
               WHEN regexp_matches(fields.agent, 'ipad|tablet', 'i') THEN 'tablet'
               WHEN regexp_matches(fields.agent, 'mobile|iphone', 'i') THEN 'mobile'
               WHEN regexp_matches(fields.agent, 'android', 'i') THEN 'tablet'
               WHEN regexp_matches(fields.agent, 'windows|macintosh|x11|linux', 'i') THEN 'desktop'
               ELSE 'unknown'
           END AS device_category
    FROM parsed
), versions AS (
    SELECT company_id, company_key, valid_from, valid_to,
           min(valid_from) OVER (PARTITION BY company_id) AS first_seen
    FROM warehouse.dim_company
), resolved AS (
    SELECT n.*, v.company_key,
           CASE WHEN client_ip = '' THEN 'malformed_line'
                WHEN event_timestamp IS NULL THEN 'invalid_timestamp'
                WHEN country_code IS NULL THEN 'invalid_or_unmapped_ip'
                WHEN username IS NOT NULL AND u.company_id IS NULL THEN 'unknown_username'
                WHEN username IS NOT NULL AND v.company_key IS NULL THEN 'missing_company'
           END AS reason
    FROM normalized n
    LEFT JOIN platform_users u USING (username)
    LEFT JOIN versions v ON u.company_id = v.company_id
        AND (n.event_timestamp >= v.valid_from OR v.valid_from = v.first_seen)
        AND (v.valid_to IS NULL OR n.event_timestamp < v.valid_to)
)
SELECT r.line_number, r.event_key, r.event_timestamp, r.client_ip, r.username,
       r.company_key, r.country_code, r.device_category, r.user_agent, r.reason,
       f.event_key IS NOT NULL OR
       row_number() OVER (PARTITION BY r.event_key ORDER BY r.line_number) > 1
FROM resolved r
LEFT JOIN warehouse.fact_web_activity f USING (event_key);
