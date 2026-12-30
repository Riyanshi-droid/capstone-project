# Bluestock Fintech — Mutual Fund Analytics Platform

An end-to-end Mutual Fund Analytics Platform built with **Python, Pandas, SciPy, SQLite, SQLAlchemy, Matplotlib, Seaborn, Plotly, and Streamlit**. It ingests AMFI mutual fund data and live `mfapi.in` NAV feeds, normalizes and loads a 11-table SQLite star schema, computes institutional performance/risk metrics and a 0–100 Fund Scorecard, and presents insights across interactive dashboards, a multi-page PDF report, and a 12-slide presentation deck.

---

## Project Structure

```text
mutual-fund-analytics/
├── data/
│   ├── raw/                  # 10 provided CSVs + 6 live mfapi.in raw CSV extracts
│   ├── processed/            # 10 cleaned CSVs + computed metrics & bonus CSVs
│   └── db/                   # bluestock_mf.db (generated locally; *.db gitignored)
├── notebooks/
│   ├── 01_data_ingestion.ipynb
│   ├── 02_data_cleaning.ipynb
│   ├── 03_eda_analysis.ipynb
│   ├── 04_performance_analytics.ipynb
│   └── 05_advanced_analytics.ipynb
├── scripts/
│   ├── etl_pipeline.py       # Master ETL: cleans 10 CSVs & builds SQLite star schema
│   ├── live_nav_fetch.py     # mfapi.in live NAV fetcher (with weekday-only schedule flag)
│   ├── compute_metrics.py    # Returns, CAGR, Sharpe, Sortino, Alpha/Beta, Max DD, Scorecard, VaR
│   ├── recommender.py        # Risk-based Top-3 fund recommender
│   ├── bonus_analytics.py    # B3: 5Y Monte Carlo GBM + B4: Markowitz Efficient Frontier
│   ├── email_report_generator.py  # B5: Weekly HTML performance digest & SMTP sender
│   └── register_weekday_task.ps1  # B1: Windows Task Scheduler registration (Weekdays 8 PM)
├── sql/
│   ├── schema.sql            # Star schema DDL (PKs, FKs, CHECKs, indexes)
│   └── queries.sql           # 10 analytical SQL queries
├── dashboard/
│   ├── app.py                # B2: 5-page interactive Streamlit dashboard
│   └── POWERBI_SETUP_GUIDE.md
├── reports/
│   ├── charts/               # Exported PNG & interactive Plotly HTML charts
│   ├── Final_Report.pdf      # Comprehensive 11-page PDF report
│   ├── Presentation.pptx     # 12-slide executive deck
│   ├── data_dictionary.md
│   ├── day1_data_quality_summary.md
│   └── weekly_performance_summary.html
├── requirements.txt
└── README.md
```

---

## Setup & Execution

1. **Install dependencies**:
   ```powershell
   pip install -r requirements.txt
   ```
   *(For the optional Streamlit dashboard alternative, install `streamlit`: `pip install streamlit`.)*

2. **Run ETL & rebuild `data/db/bluestock_mf.db`** (database files are excluded via `*.db` in `.gitignore`):
   ```powershell
   python scripts/etl_pipeline.py
   ```

3. **Compute performance, risk & scorecard metrics**:
   ```powershell
   python scripts/compute_metrics.py
   python scripts/recommender.py
   ```

4. **Run Bonus Quant Analytics & Weekly Digest**:
   ```powershell
   python scripts/bonus_analytics.py
   python scripts/email_report_generator.py
   ```

5. **Run SQL queries against SQLite**:
   ```powershell
   sqlite3 data/db/bluestock_mf.db < sql/queries.sql
   ```

6. **Launch Interactive Dashboard (Bonus B2)** or follow `dashboard/POWERBI_SETUP_GUIDE.md` for Power BI Desktop:
   ```powershell
   streamlit run dashboard/app.py
   ```

---

## Bonus Challenges Implemented
- **B1 — Scheduled Weekday NAV Ingestion**: `scripts/live_nav_fetch.py --weekday-only` + `scripts/register_weekday_task.ps1` (Windows Task Scheduler Mon–Fri 8:00 PM) or Linux cron `0 20 * * 1-5 python scripts/live_nav_fetch.py --weekday-only`.
- **B2 — Streamlit Web Dashboard**: `dashboard/app.py` with 5 interactive pages and `>= 2` multi-select filters per page.
- **B3 — 5-Year Monte Carlo Simulation**: `scripts/bonus_analytics.py` (`data/processed/monte_carlo_5yr.csv`, `reports/charts/monte_carlo_5yr.png`) simulating 1,000 GBM paths with 5th–95th percentile bands.
- **B4 — Markowitz Efficient Frontier**: `scripts/bonus_analytics.py` (`data/processed/markowitz_frontier.csv`, `reports/charts/markowitz_efficient_frontier.png`) optimizing Max-Sharpe (`2.46`) and Min-Variance (`3.52%` vol) across 5 schemes.
- **B5 — Automated Weekly HTML Email Digest**: `scripts/email_report_generator.py` generating `reports/weekly_performance_summary.html` with optional SMTP dispatch (`--send`).

---

## Key Highlights
- **Top Composite Scorecard Scheme**: `Mirae Asset Large Cap Fund - Regular - Growth` (`84.75/100`, 3Y CAGR `31.50%`, Sharpe `1.45`, Max DD `-11.27%`).
- **Industry Growth**: Folios doubled from `13.26 Cr` (Jan 2022) to `26.12 Cr` (Dec 2025); monthly SIP inflows peaked at `₹31,002 Cr` in Dec 2025; SBI Mutual Fund led AUM at `₹12.50 Lakh Cr`.
- **Data Caveat**: Capstone daily NAVs (`02_nav_history.csv`) and benchmarks (`10_benchmark_indices.csv`) exhibit near-zero cross-correlation (`-0.06` to `+0.07`) due to independent path simulation, and 5 of 6 `mfapi.in` sample codes differ from the capstone master labels. Educational analytics only; not financial advice.
