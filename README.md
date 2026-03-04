# Structural Determinants of Preventable Hospitalizations
### A County-Level Health Equity Analysis Across U.S. Communities

**Author:** Gabriella — RN, BSN | Public Health Professional
**Tools:** Python, SQL (SQLite), Plotly, statsmodels, pandas
**Data Sources:** County Health Rankings, U.S. Census ACS 5-Year, USDA Rural-Urban Continuum Codes

---

## Business Context

Preventable hospitalizations — admissions for ambulatory care-sensitive conditions like diabetes complications, hypertension, and asthma — cost the U.S. healthcare system over **$30 billion annually**. These admissions are not random; they cluster in communities with systemic barriers to primary care access.

Health systems, payers, and public health agencies need **county-level intelligence** to allocate resources where they will have the greatest equity impact. This project builds that intelligence layer.

## Problem Statement

> Do structural social determinants — income, insurance coverage, primary care access, and rurality — predict preventable hospitalization rates across U.S. counties, and does this relationship disproportionately burden communities with higher proportions of Black and Hispanic residents?

## Data

| Source | Records | Key Variables |
|---|---|---|
| County Health Rankings (2024) | ~3,000 counties | Preventable hosp. rate, uninsured %, PCP ratio |
| U.S. Census ACS 5-Year | ~3,200 counties | Median income, race/ethnicity |
| USDA Rural-Urban Codes (2023) | ~3,100 counties | Rural-urban classification (1–9) |

All data is publicly available and joined on 5-digit FIPS county codes.

## Methods

1. **Data Integration (SQL):** Loaded three datasets into SQLite, joined on FIPS codes, validated for completeness.
2. **Exploratory Analysis (SQL):** Income quintile stratification, rural/urban comparisons, top-burden county identification.
3. **Correlation Analysis (Python):** Pearson correlations between all social determinants and hospitalization rates.
4. **Multiple Linear Regression (Python/statsmodels):** Standardized OLS regression to identify strongest independent predictors.
5. **Equity Subgroup Analysis (Python/scipy):** Two-sample t-tests and Cohen's d comparing hospitalization rates across racial composition quartiles.
6. **Visualization (Plotly):** Choropleth map, scatter plots with regression lines, equity gap bar chart.

## Key Findings

- Counties in the **lowest income quintile** had **45% higher** preventable hospitalization rates than the wealthiest quintile (3,520 vs. 2,424 per 100k).
- **Median household income** was the strongest independent predictor (β = −420, p < 0.001), followed by RUCC rurality code (β = −182, p < 0.001) and PCP access (β = +79, p < 0.001).
- **Poverty rate** showed the strongest bivariate correlation with hospitalization rates (r = +0.377, p < 0.001).
- Counties with the **highest Black population concentration** (top quartile) had **852 more** preventable hospitalizations per 100k than the lowest quartile (Cohen's d = 0.77, a large effect).

## Visualizations

| Chart | Description |
|---|---|
| **County Choropleth** | Preventable hospitalization rates mapped across all U.S. counties |
| **Determinant Scatter Matrix** | Income, insurance, PCP access, and rurality vs. hospitalization rate with regression lines |
| **Equity Gap Chart** | Income quintile bars stratified by racial composition, revealing compounding disparities |

Interactive versions: See the `dashboard/` folder for Plotly HTML files.

## Recommendations

Target **Federally Qualified Health Center (FQHC) expansion** and **community health worker programs** in counties scoring in the bottom tertile on ≥3 of the 4 key determinants (income, insurance, primary care access, rurality).

## Limitations

- **Ecological fallacy** — County-level patterns cannot be attributed to individuals.
- **Medicare data bias** — CHR hospitalization data reflects Medicare fee-for-service beneficiaries, underrepresenting younger and uninsured populations.
- **Unmeasured confounders** — Transportation access, language barriers, and historical disinvestment are not modeled.
- **Temporal lag** — Data reflects 2020–2022 estimates; COVID-era disruptions may affect patterns.

## Ethical Considerations

- Disparities in this analysis reflect **systemic failures**, not population-level deficits.
- Language throughout attributes outcomes to structural conditions (e.g., "counties with lower access" vs. "underserved populations").
- Analysis should inform **resource allocation toward** underserved areas, never justify withdrawal.

## Project Structure

```
preventable-hosp-equity-analysis/
├── data/
│   ├── raw/                  # Downloaded source files (not committed)
│   └── processed/            # Analysis outputs (CSVs)
├── sql/
│   ├── 01_create_schema.sql  # Database schema
│   └── 02_exploratory_queries.sql
├── scripts/
│   ├── 01_load_data.py       # ETL pipeline
│   ├── 02_analysis.py        # Statistical analysis
│   └── 03_visualizations.py  # Chart generation
├── notebooks/
│   └── analysis_walkthrough.ipynb  # Full narrative walkthrough
├── dashboard/                # Interactive Plotly HTML charts
├── docs/                     # Additional documentation
└── README.md
```

## How to Run

```bash
# 1. Install dependencies
pip install -r requirements.txt

# 2. Place raw data files in data/raw/ (see script docstrings for filenames)

# 3. Build the database
python scripts/01_load_data.py

# 4. Run statistical analysis
python scripts/02_analysis.py

# 5. Generate visualizations
python scripts/03_visualizations.py

# 6. Or run the Jupyter notebook for the full walkthrough
jupyter notebook notebooks/analysis_walkthrough.ipynb
```

---

*This project demonstrates competencies in: SQL data integration, Python statistical analysis, data visualization, health equity frameworks, and translating analytical findings into actionable public health recommendations.*
