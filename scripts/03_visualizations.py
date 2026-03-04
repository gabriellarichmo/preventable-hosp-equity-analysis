"""
03_visualizations.py
====================
Generates portfolio-ready visualizations using Plotly.

Usage:
    python scripts/03_visualizations.py

Prerequisites:
    Run 01_load_data.py and 02_analysis.py first.

Output:
    - dashboard/choropleth_hosp_rate.html
    - dashboard/scatter_determinants.html
    - dashboard/equity_gap_chart.html
    - dashboard/ (PNG exports if kaleido installed)
"""

import os
import sqlite3

import numpy as np
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
from plotly.subplots import make_subplots

# ---------------------------------------------------------------------------
# Config
# ---------------------------------------------------------------------------
PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DB_PATH = os.path.join(PROJECT_ROOT, "data", "population_health.db")
DASH_DIR = os.path.join(PROJECT_ROOT, "dashboard")
os.makedirs(DASH_DIR, exist_ok=True)

# Color palette (accessible, professional)
COLORS = {
    "primary": "#1B4F72",
    "rural": "#E67E22",
    "urban": "#2E86C1",
    "accent": "#C0392B",
    "gradient": "RdYlBu_r",  # Red (high) → Blue (low) for hosp. rates
}


def load_data() -> pd.DataFrame:
    """Load analysis-ready data from SQLite."""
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
            h.pct_hispanic
        FROM health_metrics h
        JOIN counties c USING (fips)
        WHERE h.prev_hosp_rate IS NOT NULL
    """, conn)
    conn.close()
    return df


def viz_choropleth(df: pd.DataFrame):
    """Viz 1: County-level choropleth of preventable hospitalization rates."""
    print("  Creating choropleth map...")

    fig = px.choropleth(
        df,
        geojson="https://raw.githubusercontent.com/plotly/datasets/master/geojson-counties-fips.json",
        locations="fips",
        color="prev_hosp_rate",
        color_continuous_scale=COLORS["gradient"],
        scope="usa",
        hover_name="county_name",
        hover_data={
            "state_abbr": True,
            "prev_hosp_rate": ":.0f",
            "pct_uninsured": ":.1f",
            "median_household_income": ":$,.0f",
            "fips": False,
        },
        labels={
            "prev_hosp_rate": "Preventable Hospitalizations<br>(per 100k)",
            "pct_uninsured": "Uninsured (%)",
            "median_household_income": "Median Income",
            "state_abbr": "State",
        },
        title="Preventable Hospitalization Rates Across U.S. Counties",
    )

    fig.update_layout(
        geo=dict(bgcolor="rgba(0,0,0,0)", lakecolor="white"),
        paper_bgcolor="white",
        font=dict(family="Arial, sans-serif", size=12),
        title_font_size=18,
        margin=dict(l=10, r=10, t=60, b=10),
        coloraxis_colorbar=dict(
            title="Rate per 100k",
            thickness=15,
            len=0.6,
        ),
    )

    filepath = os.path.join(DASH_DIR, "choropleth_hosp_rate.html")
    fig.write_html(filepath)
    print(f"    Saved: {filepath}")

    try:
        fig.write_image(os.path.join(DASH_DIR, "choropleth_hosp_rate.png"),
                        width=1200, height=600, scale=2)
    except Exception:
        pass  # kaleido not installed — HTML is sufficient

    return fig


def viz_scatter_determinants(df: pd.DataFrame):
    """Viz 2: Scatter plots of each social determinant vs. hospitalization rate."""
    print("  Creating scatter plot matrix...")

    determinants = [
        ("median_household_income", "Median Household Income ($)"),
        ("pct_uninsured", "Uninsured Rate (%)"),
        ("pcp_ratio", "Population per Primary Care Physician"),
        ("rucc_code", "Rural-Urban Continuum Code (1=Metro, 9=Rural)"),
    ]

    fig = make_subplots(
        rows=2, cols=2,
        subplot_titles=[label for _, label in determinants],
        horizontal_spacing=0.12,
        vertical_spacing=0.15,
    )

    for idx, (col, label) in enumerate(determinants):
        row = idx // 2 + 1
        col_idx = idx % 2 + 1

        valid = df[[col, "prev_hosp_rate", "is_rural"]].dropna()

        # Color by rural/urban
        for is_rural, color, name in [(0, COLORS["urban"], "Urban"), (1, COLORS["rural"], "Rural")]:
            subset = valid[valid["is_rural"] == is_rural]
            fig.add_trace(
                go.Scatter(
                    x=subset[col],
                    y=subset["prev_hosp_rate"],
                    mode="markers",
                    marker=dict(size=3, color=color, opacity=0.4),
                    name=name,
                    showlegend=(idx == 0),
                    legendgroup=name,
                ),
                row=row, col=col_idx,
            )

        # Add OLS trendline
        slope, intercept, r, p, _ = __import__("scipy").stats.linregress(valid[col], valid["prev_hosp_rate"])
        x_line = np.linspace(valid[col].min(), valid[col].max(), 100)
        y_line = slope * x_line + intercept

        fig.add_trace(
            go.Scatter(
                x=x_line, y=y_line,
                mode="lines",
                line=dict(color=COLORS["accent"], width=2),
                name=f"R²={r**2:.3f}",
                showlegend=False,
            ),
            row=row, col=col_idx,
        )

        # Add R² annotation
        fig.add_annotation(
            text=f"r = {r:+.3f}, p {'< 0.001' if p < 0.001 else f'= {p:.3f}'}",
            xref=f"x{idx+1}" if idx > 0 else "x",
            yref=f"y{idx+1}" if idx > 0 else "y",
            x=valid[col].quantile(0.95),
            y=valid["prev_hosp_rate"].quantile(0.95),
            showarrow=False,
            font=dict(size=10, color=COLORS["accent"]),
        )

    fig.update_layout(
        title="Social Determinants vs. Preventable Hospitalization Rate",
        title_font_size=16,
        height=700,
        width=1000,
        paper_bgcolor="white",
        plot_bgcolor="white",
        font=dict(family="Arial, sans-serif", size=11),
        legend=dict(x=0.85, y=1.12, orientation="h"),
    )

    # Label all y-axes
    for i in range(1, 5):
        yaxis = f"yaxis{i}" if i > 1 else "yaxis"
        fig.update_layout(**{yaxis: dict(title="Prev. Hosp. Rate (per 100k)")})

    filepath = os.path.join(DASH_DIR, "scatter_determinants.html")
    fig.write_html(filepath)
    print(f"    Saved: {filepath}")

    try:
        fig.write_image(os.path.join(DASH_DIR, "scatter_determinants.png"),
                        width=1000, height=700, scale=2)
    except Exception:
        pass

    return fig


def viz_equity_gap(df: pd.DataFrame):
    """Viz 3: Income quintile bar chart showing equity gaps by racial composition."""
    print("  Creating equity gap chart...")

    valid = df[["median_household_income", "prev_hosp_rate", "pct_black"]].dropna()
    valid["income_quintile"] = pd.qcut(
        valid["median_household_income"], 5,
        labels=["Q1<br>(Lowest)", "Q2", "Q3", "Q4", "Q5<br>(Highest)"]
    )

    # Overall rates by quintile
    overall = valid.groupby("income_quintile", observed=True)["prev_hosp_rate"].mean()

    # High Black population concentration (top quartile)
    black_threshold = valid["pct_black"].quantile(0.75)
    high_black = valid[valid["pct_black"] >= black_threshold]
    high_black_rates = high_black.groupby("income_quintile", observed=True)["prev_hosp_rate"].mean()

    # Low Black population concentration (bottom quartile)
    low_black = valid[valid["pct_black"] <= valid["pct_black"].quantile(0.25)]
    low_black_rates = low_black.groupby("income_quintile", observed=True)["prev_hosp_rate"].mean()

    fig = go.Figure()

    quintile_labels = overall.index.tolist()

    fig.add_trace(go.Bar(
        name="All Counties",
        x=quintile_labels,
        y=overall.values,
        marker_color=COLORS["primary"],
        text=[f"{v:.0f}" for v in overall.values],
        textposition="outside",
    ))

    fig.add_trace(go.Bar(
        name="High Black Pop. Concentration (Top 25%)",
        x=quintile_labels,
        y=high_black_rates.reindex(quintile_labels).values,
        marker_color=COLORS["accent"],
        text=[f"{v:.0f}" if not np.isnan(v) else "" for v in high_black_rates.reindex(quintile_labels).values],
        textposition="outside",
    ))

    fig.add_trace(go.Bar(
        name="Low Black Pop. Concentration (Bottom 25%)",
        x=quintile_labels,
        y=low_black_rates.reindex(quintile_labels).values,
        marker_color=COLORS["urban"],
        text=[f"{v:.0f}" if not np.isnan(v) else "" for v in low_black_rates.reindex(quintile_labels).values],
        textposition="outside",
    ))

    fig.update_layout(
        title="Preventable Hospitalizations by Income Quintile & Racial Composition",
        title_font_size=16,
        xaxis_title="County Income Quintile",
        yaxis_title="Preventable Hospitalizations (per 100k)",
        barmode="group",
        height=500,
        width=900,
        paper_bgcolor="white",
        plot_bgcolor="white",
        font=dict(family="Arial, sans-serif", size=12),
        legend=dict(x=0.3, y=1.15, orientation="h"),
        yaxis=dict(gridcolor="lightgray"),
    )

    filepath = os.path.join(DASH_DIR, "equity_gap_chart.html")
    fig.write_html(filepath)
    print(f"    Saved: {filepath}")

    try:
        fig.write_image(os.path.join(DASH_DIR, "equity_gap_chart.png"),
                        width=900, height=500, scale=2)
    except Exception:
        pass

    return fig


def main():
    print("=" * 60)
    print("Population Health Equity Analysis — Visualizations")
    print("=" * 60)

    df = load_data()
    print(f"Loaded {len(df)} counties.\n")

    viz_choropleth(df)
    viz_scatter_determinants(df)
    viz_equity_gap(df)

    print(f"\nAll visualizations saved to: {DASH_DIR}/")
    print("Open the .html files in a browser to view interactive charts.")
    print("Upload .html files to your GitHub repo or embed screenshots in your README.")


if __name__ == "__main__":
    main()
