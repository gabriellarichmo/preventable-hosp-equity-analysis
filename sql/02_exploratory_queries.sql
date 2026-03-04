-- ============================================================
-- Exploratory Analysis Queries
-- Run these after loading data to validate and explore patterns
-- ============================================================

-- 1. Data quality check: row counts and missing values
SELECT
    COUNT(*)                                            AS total_counties,
    SUM(CASE WHEN prev_hosp_rate IS NULL THEN 1 ELSE 0 END)  AS missing_hosp_rate,
    SUM(CASE WHEN pct_uninsured IS NULL THEN 1 ELSE 0 END)   AS missing_uninsured,
    SUM(CASE WHEN pcp_ratio IS NULL THEN 1 ELSE 0 END)       AS missing_pcp_ratio,
    SUM(CASE WHEN median_household_income IS NULL THEN 1 ELSE 0 END) AS missing_income
FROM health_metrics;


-- 2. Income quintile analysis: preventable hospitalizations by income level
SELECT
    income_quintile,
    COUNT(*)                          AS county_count,
    ROUND(AVG(prev_hosp_rate), 1)    AS avg_prev_hosp_rate,
    ROUND(AVG(pct_uninsured), 1)     AS avg_uninsured_pct,
    ROUND(AVG(pcp_ratio), 0)         AS avg_pcp_ratio
FROM (
    SELECT
        h.*,
        NTILE(5) OVER (ORDER BY median_household_income) AS income_quintile
    FROM health_metrics h
    WHERE prev_hosp_rate IS NOT NULL
      AND median_household_income IS NOT NULL
)
GROUP BY income_quintile
ORDER BY income_quintile;


-- 3. Rural vs. urban comparison
SELECT
    CASE WHEN c.is_rural = 1 THEN 'Rural' ELSE 'Urban' END AS classification,
    COUNT(*)                          AS county_count,
    ROUND(AVG(h.prev_hosp_rate), 1)  AS avg_hosp_rate,
    ROUND(AVG(h.pct_uninsured), 1)   AS avg_uninsured,
    ROUND(AVG(h.pcp_ratio), 0)       AS avg_pcp_ratio,
    ROUND(AVG(h.median_household_income), 0) AS avg_income
FROM health_metrics h
JOIN counties c USING (fips)
WHERE h.prev_hosp_rate IS NOT NULL
GROUP BY c.is_rural;


-- 4. Top 20 counties with highest preventable hospitalization rates
SELECT
    c.county_name,
    c.state_abbr,
    CASE WHEN c.is_rural = 1 THEN 'Rural' ELSE 'Urban' END AS classification,
    h.prev_hosp_rate,
    h.pct_uninsured,
    h.median_household_income,
    h.pcp_ratio
FROM health_metrics h
JOIN counties c USING (fips)
WHERE h.prev_hosp_rate IS NOT NULL
ORDER BY h.prev_hosp_rate DESC
LIMIT 20;


-- 5. State-level summary
SELECT
    c.state_abbr,
    COUNT(*)                          AS county_count,
    ROUND(AVG(h.prev_hosp_rate), 1)  AS avg_hosp_rate,
    ROUND(AVG(h.pct_uninsured), 1)   AS avg_uninsured,
    ROUND(AVG(h.median_household_income), 0) AS avg_income
FROM health_metrics h
JOIN counties c USING (fips)
WHERE h.prev_hosp_rate IS NOT NULL
GROUP BY c.state_abbr
ORDER BY avg_hosp_rate DESC;


-- 6. Equity lens: hospitalization rates by racial composition quartile
SELECT
    'Black population concentration' AS group_label,
    black_quartile AS quartile,
    COUNT(*) AS county_count,
    ROUND(AVG(prev_hosp_rate), 1) AS avg_hosp_rate
FROM (
    SELECT
        prev_hosp_rate,
        NTILE(4) OVER (ORDER BY pct_black) AS black_quartile
    FROM health_metrics
    WHERE prev_hosp_rate IS NOT NULL AND pct_black IS NOT NULL
)
GROUP BY black_quartile

UNION ALL

SELECT
    'Hispanic population concentration' AS group_label,
    hisp_quartile AS quartile,
    COUNT(*) AS county_count,
    ROUND(AVG(prev_hosp_rate), 1) AS avg_hosp_rate
FROM (
    SELECT
        prev_hosp_rate,
        NTILE(4) OVER (ORDER BY pct_hispanic) AS hisp_quartile
    FROM health_metrics
    WHERE prev_hosp_rate IS NOT NULL AND pct_hispanic IS NOT NULL
)
GROUP BY hisp_quartile
ORDER BY group_label, quartile;
