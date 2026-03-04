"""
02_analysis.py
==============
Statistical analysis: correlation, multiple regression, and equity subgroup
comparisons for preventable hospitalization determinants.

Usage:
    python scripts/02_analysis.py

Prerequisites:
    Run 01_load_data.py first to create the SQLite database.

Output:
    - Prints full statistical results to console
    - Saves summary tables to data/processed/
"""

import os
import sqlite3
import warnings

import numpy as np
import pandas as pd
from scipy import stats
import statsmodels.api as sm

warnings.filterwarnings("ignore", category=FutureWarning)

# ---------------------------------------------------------------------------
# Config
# ---------------------------------------------------------------------------
PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DB_PATH = os.path.join(PROJECT_ROOT, "data", "population_health.db")
OUTPUT_DIR = os.path.join(PROJECT_ROOT, "data", "processed")
os.makedirs(OUTPUT_DIR, exist_ok=True)


def load_analysis_data() -> pd.DataFrame:
    """Load merged data from SQLite."""
    conn = sqlite3.connect(DB_PATH)
    df = pd.read_sql("""
        SELECT
            h.fips,
            c.county_name,
            c.state_abbr,
            c.rucc_code,
            c.is_rural,
            h.prev_hosp_rate,
            h.pct_uninsured,
            h.pcp_ratio,
            h.median_household_income,
            h.pct_below_poverty,
            h.pct_black,
            h.pct_hispanic,
            h.pct_65_and_older
        FROM health_metrics h
        JOIN counties c USING (fips)
        WHERE h.prev_hosp_rate IS NOT NULL
    """, conn)
    conn.close()
    print(f"Loaded {len(df)} counties with complete hospitalization data.\n")
    return df


def correlation_analysis(df: pd.DataFrame) -> pd.DataFrame:
    """Compute correlation matrix for key variables."""
    print("=" * 60)
    print("CORRELATION ANALYSIS")
    print("=" * 60)

    features = [
        "prev_hosp_rate", "median_household_income", "pct_uninsured",
        "pcp_ratio", "rucc_code", "pct_black", "pct_hispanic",
        "pct_below_poverty", "pct_65_and_older"
    ]
    available = [f for f in features if f in df.columns and df[f].notna().sum() > 100]
    corr = df[available].corr(method="pearson")

    # Show correlations with outcome
    print("\nCorrelations with Preventable Hospitalization Rate:")
    print("-" * 50)
    outcome_corr = corr["prev_hosp_rate"].drop("prev_hosp_rate").sort_values(ascending=False)
    for var, r in outcome_corr.items():
        n = df[[var, "prev_hosp_rate"]].dropna().shape[0]
        # Compute p-value
        _, p = stats.pearsonr(
            df[var].dropna().loc[df["prev_hosp_rate"].notna()],
            df["prev_hosp_rate"].dropna().loc[df[var].notna()]
        ) if n > 2 else (0, 1)
        sig = "***" if p < 0.001 else "**" if p < 0.01 else "*" if p < 0.05 else ""
        print(f"  {var:35s}  r = {r:+.3f}  (n={n}) {sig}")

    corr.to_csv(os.path.join(OUTPUT_DIR, "correlation_matrix.csv"))
    print(f"\nFull correlation matrix saved to data/processed/correlation_matrix.csv")
    return corr


def regression_analysis(df: pd.DataFrame) -> sm.regression.linear_model.RegressionResultsWrapper:
    """Multiple linear regression: predictors of preventable hospitalization."""
    print("\n" + "=" * 60)
    print("MULTIPLE LINEAR REGRESSION")
    print("=" * 60)

    predictors = ["median_household_income", "pct_uninsured", "pcp_ratio", "rucc_code"]
    outcome = "prev_hosp_rate"

    # Drop rows with any missing predictor or outcome
    analysis_df = df[[outcome] + predictors].dropna()
    print(f"\nAnalysis sample: {len(analysis_df)} counties (after dropping missing values)")

    X = analysis_df[predictors].copy()
    y = analysis_df[outcome]

    # Standardize predictors for comparable coefficients
    X_means = X.mean()
    X_stds = X.std()
    X_standardized = (X - X_means) / X_stds
    X_standardized = sm.add_constant(X_standardized)

    model = sm.OLS(y, X_standardized).fit()

    print("\n--- Model Summary ---")
    print(f"R-squared:          {model.rsquared:.4f}")
    print(f"Adjusted R-squared: {model.rsquared_adj:.4f}")
    print(f"F-statistic:        {model.fvalue:.2f} (p = {model.f_pvalue:.2e})")
    print(f"Observations:       {int(model.nobs)}")

    print("\n--- Standardized Coefficients ---")
    print(f"{'Variable':35s} {'Beta':>8s} {'SE':>8s} {'t':>8s} {'p-value':>10s}")
    print("-" * 75)
    for var in predictors:
        beta = model.params[var]
        se = model.bse[var]
        t = model.tvalues[var]
        p = model.pvalues[var]
        sig = "***" if p < 0.001 else "**" if p < 0.01 else "*" if p < 0.05 else ""
        print(f"  {var:33s} {beta:+8.3f} {se:8.3f} {t:8.2f} {p:10.4f} {sig}")

    # Save results
    results_df = pd.DataFrame({
        "variable": predictors,
        "beta_standardized": [model.params[v] for v in predictors],
        "std_error": [model.bse[v] for v in predictors],
        "t_value": [model.tvalues[v] for v in predictors],
        "p_value": [model.pvalues[v] for v in predictors],
    })
    results_df.to_csv(os.path.join(OUTPUT_DIR, "regression_results.csv"), index=False)
    print(f"\nRegression results saved to data/processed/regression_results.csv")

    return model


def equity_subgroup_analysis(df: pd.DataFrame):
    """Compare hospitalization rates across racial/ethnic composition quartiles."""
    print("\n" + "=" * 60)
    print("EQUITY SUBGROUP ANALYSIS")
    print("=" * 60)

    for group_name, col in [("Black", "pct_black"), ("Hispanic", "pct_hispanic")]:
        if col not in df.columns or df[col].notna().sum() < 50:
            print(f"\n  Skipping {group_name} analysis — insufficient data")
            continue

        valid = df[[col, "prev_hosp_rate"]].dropna()

        # Split into quartiles
        valid["quartile"] = pd.qcut(valid[col], 4, labels=["Q1 (Low)", "Q2", "Q3", "Q4 (High)"])

        print(f"\n--- {group_name} Population Concentration ---")
        summary = valid.groupby("quartile", observed=True)["prev_hosp_rate"].agg(
            ["count", "mean", "median", "std"]
        ).round(1)
        print(summary.to_string())

        # T-test: Q4 (highest concentration) vs Q1 (lowest)
        q4 = valid[valid["quartile"] == "Q4 (High)"]["prev_hosp_rate"]
        q1 = valid[valid["quartile"] == "Q1 (Low)"]["prev_hosp_rate"]

        t_stat, p_val = stats.ttest_ind(q4, q1, equal_var=False)
        cohens_d = (q4.mean() - q1.mean()) / np.sqrt((q4.std()**2 + q1.std()**2) / 2)

        print(f"\n  T-test (Q4 vs Q1): t = {t_stat:.2f}, p = {p_val:.4f}")
        print(f"  Cohen's d (effect size): {cohens_d:.3f}")
        print(f"  Mean difference: {q4.mean() - q1.mean():.1f} per 100k")


def rural_urban_analysis(df: pd.DataFrame):
    """Compare rural vs urban counties."""
    print("\n" + "=" * 60)
    print("RURAL vs URBAN ANALYSIS")
    print("=" * 60)

    if "is_rural" not in df.columns or df["is_rural"].notna().sum() < 50:
        print("  Insufficient rurality data. Skipping.")
        return

    rural = df[df["is_rural"] == 1]["prev_hosp_rate"].dropna()
    urban = df[df["is_rural"] == 0]["prev_hosp_rate"].dropna()

    print(f"\n  Rural counties:  n={len(rural)}, mean={rural.mean():.1f}, median={rural.median():.1f}")
    print(f"  Urban counties:  n={len(urban)}, mean={urban.mean():.1f}, median={urban.median():.1f}")

    t_stat, p_val = stats.ttest_ind(rural, urban, equal_var=False)
    cohens_d = (rural.mean() - urban.mean()) / np.sqrt((rural.std()**2 + urban.std()**2) / 2)

    print(f"\n  T-test: t = {t_stat:.2f}, p = {p_val:.4f}")
    print(f"  Cohen's d: {cohens_d:.3f}")
    print(f"  Rural counties average {rural.mean() - urban.mean():.1f} more preventable hospitalizations per 100k")


def income_quintile_analysis(df: pd.DataFrame):
    """Dose-response pattern across income quintiles."""
    print("\n" + "=" * 60)
    print("INCOME QUINTILE ANALYSIS")
    print("=" * 60)

    valid = df[["median_household_income", "prev_hosp_rate", "pct_uninsured", "pcp_ratio"]].dropna()
    valid["income_quintile"] = pd.qcut(
        valid["median_household_income"], 5,
        labels=["Q1 (Lowest)", "Q2", "Q3", "Q4", "Q5 (Highest)"]
    )

    summary = valid.groupby("income_quintile", observed=True).agg(
        county_count=("prev_hosp_rate", "count"),
        avg_hosp_rate=("prev_hosp_rate", "mean"),
        avg_uninsured=("pct_uninsured", "mean"),
        avg_pcp_ratio=("pcp_ratio", "mean"),
    ).round(1)

    print(f"\n{summary.to_string()}")

    # Rate ratio: Q1 vs Q5
    q1_rate = summary.loc["Q1 (Lowest)", "avg_hosp_rate"]
    q5_rate = summary.loc["Q5 (Highest)", "avg_hosp_rate"]
    print(f"\n  Rate ratio (Q1/Q5): {q1_rate / q5_rate:.2f}x")
    print(f"  Lowest-income counties average {q1_rate - q5_rate:.1f} more preventable hospitalizations per 100k")

    summary.to_csv(os.path.join(OUTPUT_DIR, "income_quintile_summary.csv"))


def main():
    print("=" * 60)
    print("Population Health Equity Analysis — Statistical Analysis")
    print("=" * 60)

    df = load_analysis_data()

    correlation_analysis(df)
    regression_analysis(df)
    income_quintile_analysis(df)
    rural_urban_analysis(df)
    equity_subgroup_analysis(df)

    # Save the full analysis dataset for visualization
    df.to_csv(os.path.join(OUTPUT_DIR, "analysis_dataset.csv"), index=False)
    print(f"\n\nFull analysis dataset saved to data/processed/analysis_dataset.csv")
    print("Run 03_visualizations.py next to generate charts.")


if __name__ == "__main__":
    main()
