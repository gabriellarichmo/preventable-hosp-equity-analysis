-- ============================================================
-- Population Health Equity Analysis — Database Schema
-- Database: SQLite (portable, no server required)
-- ============================================================

-- County reference table
CREATE TABLE IF NOT EXISTS counties (
    fips            TEXT PRIMARY KEY,   -- 5-digit FIPS code (zero-padded)
    state_fips      TEXT NOT NULL,
    county_name     TEXT NOT NULL,
    state_abbr      TEXT,
    rucc_code       INTEGER,           -- USDA Rural-Urban Continuum Code (1-9)
    is_rural        INTEGER            -- 1 if RUCC >= 4, else 0
);

-- Core health and socioeconomic metrics (one row per county)
CREATE TABLE IF NOT EXISTS health_metrics (
    fips                        TEXT PRIMARY KEY REFERENCES counties(fips),
    prev_hosp_rate              REAL,    -- Preventable hospital stays per 100,000 Medicare enrollees
    pct_uninsured               REAL,    -- % of population under 65 without health insurance
    pcp_ratio                   INTEGER, -- Population-to-primary care physician ratio
    median_household_income     INTEGER, -- Median household income (dollars)
    pct_below_poverty           REAL,    -- % of population below federal poverty level
    pct_black                   REAL,    -- % Non-Hispanic Black population
    pct_hispanic                REAL,    -- % Hispanic/Latino population
    pct_65_and_older            REAL     -- % population aged 65+
);

-- Indexes for common query patterns
CREATE INDEX IF NOT EXISTS idx_counties_state ON counties(state_abbr);
CREATE INDEX IF NOT EXISTS idx_counties_rural ON counties(is_rural);
CREATE INDEX IF NOT EXISTS idx_health_prev_hosp ON health_metrics(prev_hosp_rate);
