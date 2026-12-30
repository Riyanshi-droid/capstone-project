# Power BI / Tableau Dashboard Guide (`bluestock_mf.pbix`)

> Note: `.pbix` is a proprietary Microsoft Power BI Desktop binary format that must be saved inside the Power BI Desktop application on Windows. For an immediately runnable interactive dashboard in Python, run the Streamlit alternative (`streamlit run dashboard/app.py`).

## Connecting Power BI Desktop
1. Open **Power BI Desktop** → **Get Data** → **Text/CSV** (or **ODBC** pointing to `data/db/bluestock_mf.db` via SQLite3 ODBC driver).
2. Load the cleaned tables from `data/processed/`:
   - `01_fund_master.csv` (`dim_fund`)
   - `02_nav_history.csv` (`fact_nav`)
   - `03_aum_by_fund_house.csv` (`fact_aum`)
   - `04_monthly_sip_inflows.csv` (`fact_sip_inflows`)
   - `05_category_inflows.csv` (`fact_category_inflows`)
   - `06_industry_folio_count.csv` (`fact_industry_folios`)
   - `08_investor_transactions.csv` (`fact_transactions`)
   - `fund_scorecard.csv` (`fact_scorecard`)
   - `10_benchmark_indices.csv` (`fact_benchmark_indices`)
3. Relate `fact_nav`, `fact_transactions`, and `fact_scorecard` to `dim_fund` on `amfi_code` (Many-to-One).

## 4-Page Layout & Required Slicers (≥ 2 per page)
- **Page 1 — Industry Overview**: KPI cards (Total Industry AUM `₹81L Cr`, Latest SIP Inflow `₹31,002 Cr`, Total Folios `26.12 Cr`, Tracked Schemes `40`), AUM Trend Line Chart, Top-10 AMC Bar Chart. Slicers: `Year`, `Fund House`.
- **Page 2 — Fund Performance**: Return vs. Volatility Scatter Plot (bubble = Composite Score), Sortable Fund Scorecard Table, Fund vs. NIFTY 100 Normalized Line Chart (with drill-through on `scheme_name`). Slicers: `Fund House`, `Sub-Category`, `Plan`.
- **Page 3 — Investor Analytics**: State Horizontal Bar/Map, Transaction Type Donut (`SIP` / `Lumpsum` / `Redemption`), Age Group Avg SIP Bar, Monthly Transaction Trend Line. Slicers: `State`, `Age Group`, `City Tier`.
- **Page 4 — SIP & Market Trends**: Dual-axis SIP Inflows vs. NIFTY 50, Category Inflow Matrix Heatmap, Top-5 Categories FY25 Bar, YoY SIP Growth KPI. Slicers: `Year`, `Category`.
- **Export**: Save as `dashboard/bluestock_mf.pbix` and export `dashboard/Dashboard.pdf` + 4 PNG page screenshots.
