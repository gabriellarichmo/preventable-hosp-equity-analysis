"""
01_load_data.py
===============
Loads raw data files (County Health Rankings, ACS, USDA RUCC) into a SQLite
database for analysis.

Usage:
    python scripts/01_load_data.py

Prerequisites:
    Place the following files in data/raw/:
    - analytic_data2024.csv                          (County Health Rankings)
    - Ruralurbancontinuumcodes2023.csv               (USDA RUCC - long format)
    - ACSDT5Y2024.B19013_*.zip                       (ACS median income)
    - ACSST5Y2024.S2701_*.zip                        (ACS insurance coverage)

    The script will auto-download ACS race/ethnicity data via the Census API.

Output:
    - data/population_health.db       (SQLite database)
"""

import glob
import io
import os
import sqlite3
import sys
import zipfile

import pandas as pd
import requests

# ---------------------------------------------------------------------------
# Config
# ---------------------------------------------------------------------------
PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RAW_DIR = os.path.join(PROJECT_ROOT, "data", "raw")
DB_PATH = os.path.join(PROJECT_ROOT, "data", "population_health.db")
SQL_DIR = os.path.join(PROJECT_ROOT, "sql")


def load_chr_data(raw_dir: str) -> pd.DataFrame:
    """Load County Health Rankings analytic data (two-header CSV format)."""
    candidates = [f for f in os.listdir(raw_dir)
                  if "analytic" in f.lower() and f.endswith(".csv")]
    if not candidates:
        print("ERROR: No CHR analytic data file found in data/raw/")
        sys.exit(1)

    filepath = os.path.join(raw_dir, candidates[0])
    print(f"  Loading CHR data from: {candidates[0]}")

    # CHR has two header rows: human-readable (row 0) and coded (row 1).
    # Skip the human-readable row and use the coded names.
    df = pd.read_csv(filepath, skiprows=[0], dtype={"fipscode": str, "statecode": str})

    # Rename core identity columns
    df = df.rename(columns={
        "fipscode": "fips",
        "state": "state_abbr",
        "county": "county_name",
    })
    df["fips"] = df["fips"].astype(str).str.zfill(5)

    # Map CHR variable codes to our schema
    chr_vars = {
        "prev_hosp_rate": "v005_rawvalue",
        "pct_uninsured": "v085_rawvalue",
        "pcp_ratio": "v004_rawvalue",
        "median_household_income": "v063_rawvalue",
        "pct_below_poverty": "v024_rawvalue",
        "pct_65_and_older": "v057_rawvalue",
    }

    for target, source_col in chr_vars.items():
        if source_col in df.columns:
            df[target] = pd.to_numeric(df[source_col], errors="coerce")
        else:
            print(f"  WARNING: Column '{source_col}' not found for '{target}' — will be NULL")
            df[target] = None

    # Filter out state-level summary rows (FIPS ending in 000)
    df = df[~df["fips"].str.endswith("000")].copy()

    return df[["fips", "state_abbr", "county_name",
               "prev_hosp_rate", "pct_uninsured", "pcp_ratio",
               "median_household_income", "pct_below_poverty", "pct_65_and_older"]]


def load_rucc_data(raw_dir: str) -> pd.DataFrame:
    """Load USDA Rural-Urban Continuum Codes (long format: FIPS/Attribute/Value)."""
    candidates = [f for f in os.listdir(raw_dir)
                  if "rural" in f.lower() and (f.endswith(".csv") or f.endswith(".xlsx"))]
    if not candidates:
        print("ERROR: No USDA RUCC file found in data/raw/")
        sys.exit(1)

    filepath = os.path.join(raw_dir, candidates[0])
    print(f"  Loading RUCC data from: {candidates[0]}")
    df = pd.read_csv(filepath, dtype={"FIPS": str}, encoding="latin-1")

    # This file is in long format: FIPS, State, County_Name, Attribute, Value
    # Pivot to get RUCC_2023 code per county
    rucc_rows = df[df["Attribute"] == "RUCC_2023"].copy()

    result = pd.DataFrame({
        "fips": rucc_rows["FIPS"].astype(str).str.zfill(5),
        "rucc_code": pd.to_numeric(rucc_rows["Value"], errors="coerce"),
    })
    result["is_rural"] = (result["rucc_code"] >= 4).astype(int)

    return result.reset_index(drop=True)


def load_acs_income(raw_dir: str) -> pd.DataFrame:
    """Load ACS B19013 median household income from downloaded zip."""
    pattern = os.path.join(raw_dir, "ACSDT5Y*B19013*.zip")
    matches = glob.glob(pattern)
    if not matches:
        print("  WARNING: No ACS B19013 (income) zip found — skipping")
        return pd.DataFrame(columns=["fips", "acs_median_income"])

    print(f"  Loading ACS income from: {os.path.basename(matches[0])}")
    with zipfile.ZipFile(matches[0]) as z:
        data_file = [n for n in z.namelist() if "Data" in n and n.endswith(".csv")][0]
        with z.open(data_file) as f:
            df = pd.read_csv(io.BytesIO(f.read()), dtype=str, encoding="utf-8-sig",
                             skiprows=[1])  # Skip description row

    # GEO_ID format: 0500000US01001 — extract last 5 chars as FIPS
    df["fips"] = df["GEO_ID"].str[-5:]
    df["acs_median_income"] = pd.to_numeric(df["B19013_001E"], errors="coerce")

    return df[["fips", "acs_median_income"]]


def load_acs_insurance(raw_dir: str) -> pd.DataFrame:
    """Load ACS S2701 insurance coverage from downloaded zip."""
    pattern = os.path.join(raw_dir, "ACSST5Y*S2701*.zip")
    matches = glob.glob(pattern)
    if not matches:
        print("  WARNING: No ACS S2701 (insurance) zip found — skipping")
        return pd.DataFrame(columns=["fips", "acs_pct_uninsured"])

    print(f"  Loading ACS insurance from: {os.path.basename(matches[0])}")
    with zipfile.ZipFile(matches[0]) as z:
        data_file = [n for n in z.namelist() if "Data" in n and n.endswith(".csv")][0]
        with z.open(data_file) as f:
            # Only read columns we need (613 total is too many)
            df = pd.read_csv(io.BytesIO(f.read()), dtype=str, encoding="utf-8-sig",
                             skiprows=[1],
                             usecols=["GEO_ID", "S2701_C05_001E"])

    df["fips"] = df["GEO_ID"].str[-5:]
    df["acs_pct_uninsured"] = pd.to_numeric(df["S2701_C05_001E"], errors="coerce")

    return df[["fips", "acs_pct_uninsured"]]


def fetch_acs_race_data() -> pd.DataFrame:
    """Fetch race/ethnicity data from Census ACS 5-Year API (table B03002)."""
    print("  Fetching ACS race/ethnicity data from Census API...")
    base_url = "https://api.census.gov/data/2022/acs/acs5"
    variables = "B03002_001E,B03002_004E,B03002_012E"
    url = f"{base_url}?get=NAME,{variables}&for=county:*"

    try:
        resp = requests.get(url, timeout=60)
        resp.raise_for_status()
        data = resp.json()

        df = pd.DataFrame(data[1:], columns=data[0])
        df["fips"] = df["state"].str.zfill(2) + df["county"].str.zfill(3)

        for col in ["B03002_001E", "B03002_004E", "B03002_012E"]:
            df[col] = pd.to_numeric(df[col], errors="coerce")

        total = df["B03002_001E"]
        df["pct_black"] = (df["B03002_004E"] / total * 100).round(2)
        df["pct_hispanic"] = (df["B03002_012E"] / total * 100).round(2)

        print(f"  Retrieved race/ethnicity data for {len(df)} counties")
        return df[["fips", "pct_black", "pct_hispanic"]]

    except Exception as e:
        print(f"  WARNING: Could not fetch ACS data: {e}")
        print("  Race/ethnicity columns will be NULL.")
        return pd.DataFrame(columns=["fips", "pct_black", "pct_hispanic"])


def build_database():
    """Main pipeline: load all data sources and build SQLite database."""
    print("=" * 60)
    print("Population Health Equity Analysis — Data Loader")
    print("=" * 60)

    # Step 1: Load CHR data (primary source)
    print("\n[1/5] Loading County Health Rankings data...")
    chr_df = load_chr_data(RAW_DIR)
    print(f"  Loaded {len(chr_df)} county records")

    # Step 2: Load RUCC codes
    print("\n[2/5] Loading USDA Rural-Urban Continuum Codes...")
    rucc_df = load_rucc_data(RAW_DIR)
    print(f"  Loaded {len(rucc_df)} RUCC records")

    # Step 3: Load ACS supplemental data (income + insurance from downloaded zips)
    print("\n[3/5] Loading ACS supplemental data from downloaded files...")
    acs_income = load_acs_income(RAW_DIR)
    acs_insurance = load_acs_insurance(RAW_DIR)
    print(f"  ACS income records: {len(acs_income)}")
    print(f"  ACS insurance records: {len(acs_insurance)}")

    # Step 4: Fetch ACS race/ethnicity data via API
    print("\n[4/5] Loading ACS race/ethnicity data...")
    race_df = fetch_acs_race_data()

    # Step 5: Merge and load into SQLite
    print("\n[5/5] Merging data and building SQLite database...")

    merged = chr_df.merge(rucc_df, on="fips", how="left")

    # Supplement CHR income/insurance with ACS data where CHR values are missing
    if not acs_income.empty:
        merged = merged.merge(acs_income, on="fips", how="left")
        mask = merged["median_household_income"].isna() & merged["acs_median_income"].notna()
        merged.loc[mask, "median_household_income"] = merged.loc[mask, "acs_median_income"]
        merged = merged.drop(columns=["acs_median_income"])
        print(f"  Filled {mask.sum()} missing income values from ACS")

    if not acs_insurance.empty:
        merged = merged.merge(acs_insurance, on="fips", how="left")
        mask = merged["pct_uninsured"].isna() & merged["acs_pct_uninsured"].notna()
        merged.loc[mask, "pct_uninsured"] = merged.loc[mask, "acs_pct_uninsured"]
        merged = merged.drop(columns=["acs_pct_uninsured"])
        print(f"  Filled {mask.sum()} missing uninsured values from ACS")

    if not race_df.empty:
        merged = merged.merge(race_df, on="fips", how="left")
    else:
        merged["pct_black"] = None
        merged["pct_hispanic"] = None

    # Create database
    if os.path.exists(DB_PATH):
        os.remove(DB_PATH)
    conn = sqlite3.connect(DB_PATH)

    # Execute schema
    schema_path = os.path.join(SQL_DIR, "01_create_schema.sql")
    with open(schema_path) as f:
        conn.executescript(f.read())

    # Insert counties
    counties_df = merged[["fips", "state_abbr", "county_name", "rucc_code", "is_rural"]].copy()
    counties_df["state_fips"] = counties_df["fips"].str[:2]
    counties_df = counties_df[["fips", "state_fips", "county_name", "state_abbr", "rucc_code", "is_rural"]]
    counties_df.to_sql("counties", conn, if_exists="replace", index=False)

    # Insert health metrics
    metrics_df = merged[["fips", "prev_hosp_rate", "pct_uninsured", "pcp_ratio",
                         "median_household_income", "pct_below_poverty",
                         "pct_black", "pct_hispanic", "pct_65_and_older"]].copy()
    metrics_df.to_sql("health_metrics", conn, if_exists="replace", index=False)

    # Validate
    cursor = conn.cursor()
    cursor.execute("SELECT COUNT(*) FROM counties")
    n_counties = cursor.fetchone()[0]
    cursor.execute("SELECT COUNT(*) FROM health_metrics WHERE prev_hosp_rate IS NOT NULL")
    n_valid = cursor.fetchone()[0]

    print(f"\n  Database created: {DB_PATH}")
    print(f"  Total counties loaded: {n_counties}")
    print(f"  Counties with valid hospitalization data: {n_valid}")

    # Quick sanity check
    cursor.execute("""
        SELECT
            ROUND(AVG(prev_hosp_rate), 1) as avg_hosp_rate,
            ROUND(AVG(pct_uninsured), 1) as avg_uninsured,
            ROUND(AVG(median_household_income), 0) as avg_income
        FROM health_metrics
        WHERE prev_hosp_rate IS NOT NULL
    """)
    row = cursor.fetchone()
    print(f"\n  Sanity check (means):")
    print(f"    Preventable hosp. rate:  {row[0]} per 100k")
    print(f"    Uninsured rate:          {row[1]}%")
    if row[2]:
        print(f"    Median household income: ${row[2]:,.0f}")
    else:
        print(f"    Median household income: N/A")

    conn.close()
    print("\n  Done! Ready for analysis.")


if __name__ == "__main__":
    build_database()
