# Bluestock Fintech — Mutual Fund Analytics Platform

An end-to-end Mutual Fund Analytics Platform built with **Python, Pandas, SciPy, SQLite, SQLAlchemy, Matplotlib, Seaborn, Plotly, and Streamlit**. It ingests AMFI mutual fund data and live `mfapi.in` NAV feeds, normalizes and loads an 11-table SQLite star schema, computes institutional performance/risk metrics and a 0–100 Fund Scorecard, and presents insights across interactive dashboards, a 16-page PDF report, and a 12-slide presentation deck.

---

## Project Structure

```text
mutual-fund-analytics/
├── run_pipeline.py                # Master execution script (runs full pipeline end-to-end)
├── data/
│   ├── raw/                       # 10 provided CSVs + 6 live mfapi.in raw CSV extracts
│   ├── processed/                 # 10 cleaned CSVs + computed metrics & bonus CSVs
│   └── db/                        # bluestock_mf.db (generated locally; *.db gitignored)
├── notebooks/
│   ├── 01_data_ingestion.ipynb
│   ├── 02_data_cleaning.ipynb
│   ├── 03_eda_analysis.ipynb
│   ├── 04_performance_analytics.ipynb
│   └── 05_advanced_analytics.ipynb
├── scripts/
│   ├── etl_pipeline.py            # Cleans 10 CSVs & builds SQLite star schema
│   ├── live_nav_fetch.py          # mfapi.in live NAV fetcher (with --weekday-only flag)
│   ├── compute_metrics.py         # Returns, CAGR, Sharpe, Sortino, Alpha/Beta, Max DD, Scorecard, VaR
│   ├── recommender.py             # Risk-based Top-3 fund recommender
│   ├── bonus_analytics.py         # B3: 5Y Monte Carlo GBM + B4: Markowitz Efficient Frontier
│   ├── email_report_generator.py  # B5: Weekly HTML performance digest & SMTP sender
│   └── register_weekday_task.ps1  # B1: Windows Task Scheduler registration (Weekdays 8 PM)
├── sql/
│   ├── schema.sql                 # Star schema DDL (PKs, FKs, CHECKs, indexes)
│   └── queries.sql                # 10 analytical SQL queries
├── dashboard/
│   ├── app.py                     # B2: 5-page interactive Streamlit dashboard
│   ├── POWERBI_SETUP_GUIDE.md     # Power BI Desktop setup & optional Power BI Service publish guide
│   └── screenshots/               # Rendered 4-page dashboard screenshots
├── reports/
│   ├── charts/                    # Exported PNG & interactive Plotly HTML charts
│   ├── Final_Report.pdf           # Comprehensive 16-page PDF report
│   ├── Presentation.pptx          # 12-slide executive presentation
│   ├── data_dictionary.md
│   ├── day1_data_quality_summary.md
│   └── weekly_performance_summary.html
├── requirements.txt
└── README.md
```

---

## Dataset Descriptions (`data/raw/` → `data/processed/`)

| Dataset | Rows | Description |
|---|---:|---|
| `01_fund_master.csv` | 40 | Master metadata for 40 schemes across 10 AMCs (AMFI code, category, TER, exit load, SEBI code, risk grade) |
| `02_nav_history.csv` | 46,000 → 64,320 | Daily NAVs (Jan 2022–May 2026); reindexed & forward-filled across weekends/holidays (`is_ffill`) |
| `03_aum_by_fund_house.csv` | 90 | AMC-level AUM snapshots (`aum_lakh_crore`, `aum_crore`, `num_schemes`) across 2022–2025 |
| `04_monthly_sip_inflows.csv` | 48 | Monthly industry SIP inflows (₹ Cr), active/new SIP accounts, SIP AUM, and YoY growth |
| `05_category_inflows.csv` | 144 | Monthly net inflows by mutual fund category for FY 2024–25 |
| `06_industry_folio_count.csv` | 21 | Industry folio growth (`13.26 Cr` Jan 2022 → `26.12 Cr` Dec 2025) split by Equity, Debt, Hybrid, Others |
| `07_scheme_performance.csv` | 40 | Scheme return, risk, Morningstar rating, TER validation & Sharpe anomaly flags |
| `08_investor_transactions.csv` | 32,778 | Investor SIP/Lumpsum/Redemption transactions across 12 states, T30/B30 tiers, age/gender & KYC status |
| `09_portfolio_holdings.csv` | 322 | Equity stock weights, market values, and sectors across 34 equity schemes |
| `10_benchmark_indices.csv` | 8,050 | Daily closing levels for 7 benchmarks (`NIFTY50`, `NIFTY100`, `NIFTY_MIDCAP150`, `BSE_SMALLCAP`, etc.) |

---

## Setup & Execution

1. **Install dependencies**:
   ```powershell
   pip install -r requirements.txt
   ```
   *(To run the interactive Streamlit web dashboard, also install Streamlit: `pip install streamlit`.)*

2. **Run the master pipeline** (rebuilds `data/processed/`, `data/db/bluestock_mf.db`, all metric CSVs, bonus quant outputs & weekly HTML digest):
   ```powershell
   python run_pipeline.py
   ```
   *(Add `--fetch-live` to refresh `mfapi.in` raw CSVs first, or `--send-email` when SMTP env vars are set.)*

3. **Run SQL queries against SQLite** (database files are excluded from Git via `*.db` in `.gitignore` and recreated by `run_pipeline.py`):
   ```powershell
   sqlite3 data/db/bluestock_mf.db < sql/queries.sql
   ```

4. **Open the Interactive Dashboard**:
   - **Streamlit Web App (Bonus B2)**:
     ```powershell
     streamlit run dashboard/app.py
     ```
   - **Power BI Desktop / Power BI Service (Optional)**: Follow `dashboard/POWERBI_SETUP_GUIDE.md` to build `bluestock_mf.pbix` and publish to Power BI Service (add your published workspace URL here once published).

---

## Bonus Challenges Implemented
- **B1 — Weekday 8 PM Scheduled NAV Fetch**: `scripts/live_nav_fetch.py --weekday-only` + `scripts/register_weekday_task.ps1` (Windows Task Scheduler) or Linux cron `0 20 * * 1-5 python scripts/live_nav_fetch.py --weekday-only`.
- **B2 — Streamlit Interactive Dashboard**: `dashboard/app.py` with 5 pages and `>= 2` slicers per page.
- **B3 — 5-Year Monte Carlo Simulation**: `scripts/bonus_analytics.py` (`data/processed/monte_carlo_5yr.csv`, `reports/charts/monte_carlo_5yr.png`).
- **B4 — Markowitz Efficient Frontier**: `scripts/bonus_analytics.py` (`data/processed/markowitz_frontier.csv`, `reports/charts/markowitz_efficient_frontier.png`).
- **B5 — Automated Weekly HTML Digest**: `scripts/email_report_generator.py` (`reports/weekly_performance_summary.html`).

---

## Key Highlights & Caveats
- **Top Scorecard Scheme**: `Mirae Asset Large Cap Fund - Regular - Growth` (`84.75/100`, 3Y CAGR `31.50%`, Sharpe `1.45`, Max DD `-11.27%`).
- **Industry Growth**: Folios doubled from `13.26 Cr` (Jan 2022) to `26.12 Cr` (Dec 2025); monthly SIP inflows peaked at `₹31,002 Cr` in Dec 2025; SBI Mutual Fund led AUM at `₹12.50 Lakh Cr`.
- **Data Caveat**: Capstone daily NAVs (`02_nav_history.csv`) and benchmarks (`10_benchmark_indices.csv`) exhibit near-zero cross-correlation (`-0.06` to `+0.07`) due to independent simulation, and 5 of 6 queried `mfapi.in` codes differ from the capstone master labels. Educational analytics only; not investment advice.
