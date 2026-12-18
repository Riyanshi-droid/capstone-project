# Data Dictionary — Bluestock Mutual Fund Analytics Platform

All processed tables live in `bluestock_mf.db` (SQLite) and as cleaned CSVs in `data/processed/`. Primary schema DDL is in `sql/schema.sql`, and analytical queries are in `sql/queries.sql`.

---

## 1. Dimension Tables

### `dim_fund` (`data/processed/01_fund_master.csv` ← `data/raw/01_fund_master.csv`, 40 rows)
| Column | SQLite Type | Key / Constraint | Business Definition | Source |
|---|---|---|---|---|
| `amfi_code` | `TEXT` | `PRIMARY KEY` | 6-digit AMFI unique mutual fund scheme code (`100016`–`149324`) | `01_fund_master.csv` |
| `fund_house` | `TEXT` | `NOT NULL` | Asset Management Company (AMC) name (10 AMCs) | `01_fund_master.csv` |
| `scheme_name` | `TEXT` | `NOT NULL` | Official mutual fund scheme name including plan and option | `01_fund_master.csv` |
| `category` | `TEXT` | `NOT NULL` | Broad SEBI asset class (`Equity`, `Debt`) | `01_fund_master.csv` |
| `sub_category` | `TEXT` | `NOT NULL` | Granular SEBI category (`Large Cap`, `Mid Cap`, `Small Cap`, `Liquid`, `Gilt`, etc.) | `01_fund_master.csv` |
| `plan` | `TEXT` | `CHECK (plan IN ('Regular', 'Direct'))` | Distribution plan type (`Regular` = distributor commission, `Direct` = zero commission) | `01_fund_master.csv` |
| `launch_date` | `DATE` | `NOT NULL` | Scheme inception date in ISO `YYYY-MM-DD` format | `01_fund_master.csv` |
| `benchmark` | `TEXT` | `NOT NULL` | Official benchmark index (e.g., `NIFTY 100 TRI`, `BSE 250 SmallCap TRI`) | `01_fund_master.csv` |
| `expense_ratio_pct` | `REAL` | `CHECK (>= 0)` | Annual Total Expense Ratio (TER) as % of AUM | `01_fund_master.csv` |
| `exit_load_pct` | `REAL` | `CHECK (>= 0)` | Redemption exit load % (0.0 for Liquid/Gilt/Index schemes) | `01_fund_master.csv` |
| `min_sip_amount` | `INTEGER` | `CHECK (> 0)` | Minimum Systematic Investment Plan (SIP) installment in INR | `01_fund_master.csv` |
| `min_lumpsum_amount` | `INTEGER` | `CHECK (> 0)` | Minimum initial lumpsum purchase amount in INR | `01_fund_master.csv` |
| `fund_manager` | `TEXT` | `NOT NULL` | Primary portfolio manager name | `01_fund_master.csv` |
| `risk_category` | `TEXT` | `NOT NULL` | SEBI Riskometer label (`Low`, `Moderate`, `Moderately High`, `High`, `Very High`) | `01_fund_master.csv` |
| `sebi_category_code` | `TEXT` | `NOT NULL` | 4-character internal SEBI category code (`EC01`–`EC06`, `EI01`, `DC01`–`DC02`) | `01_fund_master.csv` |

### `dim_date` (Generated calendar table, `2022-01-01` to `2026-05-31`, 1,612 rows)
| Column | SQLite Type | Key / Constraint | Business Definition | Source |
|---|---|---|---|---|
| `date_key` | `DATE` | `PRIMARY KEY` | Calendar date in ISO `YYYY-MM-DD` format | Generated (`pandas.date_range`) |
| `year` | `INTEGER` | `NOT NULL` | Calendar year (2022–2026) | Derived |
| `quarter` | `INTEGER` | `CHECK (1..4)` | Calendar quarter (1–4) | Derived |
| `month` | `INTEGER` | `CHECK (1..12)` | Calendar month number (1–12) | Derived |
| `month_name` | `TEXT` | `NOT NULL` | 3-letter abbreviated month name (`Jan`–`Dec`) | Derived |
| `month_ym` | `TEXT` | `NOT NULL` | Year-month string (`YYYY-MM`) for monthly aggregations | Derived |
| `day` | `INTEGER` | `CHECK (1..31)` | Day of month (1–31) | Derived |
| `day_of_week` | `INTEGER` | `CHECK (0..6)` | Day of week index (`0 = Monday` .. `6 = Sunday`) | Derived |
| `day_name` | `TEXT` | `NOT NULL` | Full weekday name (`Monday`–`Sunday`) | Derived |
| `is_weekend` | `INTEGER` | `CHECK (0, 1)` | Weekend indicator (`1` for Saturday/Sunday, `0` otherwise) | Derived |

---

## 2. Core Star-Schema Fact Tables

### `fact_nav` (`data/processed/02_nav_history.csv` ← `data/raw/02_nav_history.csv`, 64,320 rows)
| Column | SQLite Type | Key / Constraint | Business Definition | Source |
|---|---|---|---|---|
| `amfi_code` | `TEXT` | `PK, FK -> dim_fund(amfi_code)` | AMFI scheme identifier | `02_nav_history.csv` |
| `nav_date` | `DATE` | `PK, FK -> dim_date(date_key)` | Calendar date (`YYYY-MM-DD`; CSV column name: `date`) | `02_nav_history.csv` |
| `nav` | `REAL` | `CHECK (nav > 0)` | Net Asset Value in INR per unit (forward-filled across weekends/holidays) | `02_nav_history.csv` |
| `daily_return` | `REAL` | `NOT NULL` | Simple daily return `(nav_t / nav_{t-1}) - 1`; `0.0` on first day and filled non-trading days | Derived |
| `is_ffill` | `INTEGER` | `CHECK (0, 1)` | `1` if NAV was forward-filled for a weekend/holiday, `0` for original trading day (`46,000` orig / `18,320` filled) | Derived |

### `fact_transactions` (`data/processed/08_investor_transactions.csv` ← `data/raw/08_investor_transactions.csv`, 32,778 rows)
| Column | SQLite Type | Key / Constraint | Business Definition | Source |
|---|---|---|---|---|
| `tx_id` | `INTEGER` | `PRIMARY KEY` | Surrogate deterministic transaction ID (`1`–`32778`) | Derived |
| `investor_id` | `TEXT` | `NOT NULL` | Investor identifier (`INV000001`–`INV005000`) | `08_investor_transactions.csv` |
| `transaction_date` | `DATE` | `FK -> dim_date(date_key)` | Transaction execution date (`YYYY-MM-DD`, `2024-01-01` to `2025-05-30`) | `08_investor_transactions.csv` |
| `amfi_code` | `TEXT` | `FK -> dim_fund(amfi_code)` | Target mutual fund scheme code | `08_investor_transactions.csv` |
| `transaction_type` | `TEXT` | `CHECK IN ('SIP','Lumpsum','Redemption')` | Standardised transaction category | `08_investor_transactions.csv` |
| `amount_inr` | `INTEGER` | `CHECK (> 0)` | Gross transaction amount in INR (`400`–`597,498`) | `08_investor_transactions.csv` |
| `state` | `TEXT` | `NOT NULL` | Investor's Indian state (12 states) | `08_investor_transactions.csv` |
| `city` | `TEXT` | `NOT NULL` | Investor's city | `08_investor_transactions.csv` |
| `city_tier` | `TEXT` | `CHECK IN ('T30','B30')` | AMFI city classification (`T30` = Top 30 cities, `B30` = Beyond Top 30) | `08_investor_transactions.csv` |
| `age_group` | `TEXT` | `NOT NULL` | Investor age bracket (`18-25`, `26-35`, `36-45`, `46-55`, `56+`) | `08_investor_transactions.csv` |
| `gender` | `TEXT` | `NOT NULL` | Investor gender (`Male`, `Female`) | `08_investor_transactions.csv` |
| `annual_income_lakh` | `REAL` | `CHECK (>= 0)` | Investor annual income in INR lakh (`3.0`–`99.7`) | `08_investor_transactions.csv` |
| `payment_mode` | `TEXT` | `NOT NULL` | Payment channel (`UPI`, `Net Banking`, `Mandate`, `Cheque`) | `08_investor_transactions.csv` |
| `kyc_status` | `TEXT` | `CHECK IN ('Verified','Pending')` | Investor KYC verification status (`30,146` Verified / `2,632` Pending) | `08_investor_transactions.csv` |

### `fact_performance` (`data/processed/07_scheme_performance.csv` ← `data/raw/07_scheme_performance.csv`, 40 rows)
| Column | SQLite Type | Key / Constraint | Business Definition | Source |
|---|---|---|---|---|
| `amfi_code` | `TEXT` | `PK, FK -> dim_fund(amfi_code)` | AMFI scheme identifier | `07_scheme_performance.csv` |
| `scheme_name` | `TEXT` | `NOT NULL` | Official scheme name | `07_scheme_performance.csv` |
| `fund_house` | `TEXT` | `NOT NULL` | AMC name | `07_scheme_performance.csv` |
| `category` | `TEXT` | `NOT NULL` | Scheme sub-category label | `07_scheme_performance.csv` |
| `plan` | `TEXT` | `CHECK IN ('Regular','Direct')` | Plan type | `07_scheme_performance.csv` |
| `return_1yr_pct` | `REAL` | `NOT NULL` | 1-year absolute/annualized return (%) | `07_scheme_performance.csv` |
| `return_3yr_pct` | `REAL` | `NOT NULL` | 3-year CAGR (%) | `07_scheme_performance.csv` |
| `return_5yr_pct` | `REAL` | `NOT NULL` | 5-year CAGR (%) | `07_scheme_performance.csv` |
| `benchmark_3yr_pct` | `REAL` | `NOT NULL` | Benchmark 3-year CAGR (%) | `07_scheme_performance.csv` |
| `alpha` | `REAL` | `NOT NULL` | Excess 3-year return over benchmark (`return_3yr_pct - benchmark_3yr_pct`) | `07_scheme_performance.csv` |
| `beta` | `REAL` | `NOT NULL` | Market sensitivity relative to benchmark | `07_scheme_performance.csv` |
| `sharpe_ratio` | `REAL` | `NOT NULL` | Risk-adjusted return ratio | `07_scheme_performance.csv` |
| `sortino_ratio` | `REAL` | `NOT NULL` | Downside-risk-adjusted return ratio | `07_scheme_performance.csv` |
| `std_dev_ann_pct` | `REAL` | `CHECK (> 0)` | Annualised standard deviation of returns (%) | `07_scheme_performance.csv` |
| `max_drawdown_pct` | `REAL` | `CHECK (<= 0)` | Worst peak-to-trough decline (%) | `07_scheme_performance.csv` |
| `aum_crore` | `INTEGER` | `CHECK (> 0)` | Scheme-level Assets Under Management in INR crore | `07_scheme_performance.csv` |
| `expense_ratio_pct` | `REAL` | `CHECK BETWEEN 0.1 AND 2.5` | Total Expense Ratio (%) | `07_scheme_performance.csv` |
| `morningstar_rating` | `INTEGER` | `CHECK BETWEEN 1 AND 5` | Fund star rating (3–5 in current snapshot) | `07_scheme_performance.csv` |
| `risk_grade` | `TEXT` | `NOT NULL` | SEBI Riskometer label | `07_scheme_performance.csv` |
| `is_negative_sharpe` | `INTEGER` | `CHECK (0, 1)` | Quality flag: `1` if `sharpe_ratio < 0` (`0` flagged) | Derived |
| `is_expense_ratio_valid` | `INTEGER` | `CHECK (0, 1)` | Quality flag: `1` if `0.1 <= expense_ratio_pct <= 2.5` (`40/40` valid) | Derived |
| `anomaly_flag` | `TEXT` | `NOT NULL` | Quality note (`OK`, `LIQUID_HIGH_SHARPE_NO_RF`, `INDEX_HIGH_EXPENSE`) | Derived |

### `fact_aum` (`data/processed/03_aum_by_fund_house.csv` ← `data/raw/03_aum_by_fund_house.csv`, 90 rows)
| Column | SQLite Type | Key / Constraint | Business Definition | Source |
|---|---|---|---|---|
| `snapshot_date` | `DATE` | `PK, FK -> dim_date(date_key)` | Quarterly/reporting date (`YYYY-MM-DD`; CSV column: `date`) | `03_aum_by_fund_house.csv` |
| `fund_house` | `TEXT` | `PK` | AMC name | `03_aum_by_fund_house.csv` |
| `aum_lakh_crore` | `REAL` | `CHECK (> 0)` | Total AMC AUM in INR lakh crore (`1 lakh crore = 100,000 crore`) | `03_aum_by_fund_house.csv` |
| `aum_crore` | `INTEGER` | `CHECK (> 0)` | Total AMC AUM in INR crore | `03_aum_by_fund_house.csv` |
| `num_schemes` | `INTEGER` | `CHECK (> 0)` | Active scheme count managed by the AMC | `03_aum_by_fund_house.csv` |

---

## 3. Supporting Industry, Portfolio & Benchmark Fact Tables

### `fact_sip_inflows` (`data/processed/04_monthly_sip_inflows.csv` ← `data/raw/04_monthly_sip_inflows.csv`, 48 rows)
| Column | SQLite Type | Key / Constraint | Business Definition | Source |
|---|---|---|---|---|
| `month` | `TEXT` | `PRIMARY KEY` | Reporting month (`YYYY-MM`, `2022-01` to `2025-12`) | `04_monthly_sip_inflows.csv` |
| `month_date` | `DATE` | `FK -> dim_date(date_key)` | First day of month (`YYYY-MM-01`) | Derived |
| `sip_inflow_crore` | `INTEGER` | `CHECK (> 0)` | Industry monthly SIP contribution in INR crore | `04_monthly_sip_inflows.csv` |
| `active_sip_accounts_crore` | `REAL` | `CHECK (> 0)` | Active SIP accounts in crore | `04_monthly_sip_inflows.csv` |
| `new_sip_accounts_lakh` | `REAL` | `CHECK (> 0)` | New SIP registrations during the month in lakh | `04_monthly_sip_inflows.csv` |
| `sip_aum_lakh_crore` | `REAL` | `CHECK (> 0)` | Total SIP-linked AUM in INR lakh crore | `04_monthly_sip_inflows.csv` |
| `yoy_growth_pct` | `REAL` | `NULL` allowed (2022) | Year-over-year % growth in monthly SIP inflows (`NULL` for `2022-01`–`2022-12`) | `04_monthly_sip_inflows.csv` |

### `fact_category_inflows` (`data/processed/05_category_inflows.csv` ← `data/raw/05_category_inflows.csv`, 144 rows)
| Column | SQLite Type | Key / Constraint | Business Definition | Source |
|---|---|---|---|---|
| `month` | `TEXT` | `PRIMARY KEY` | Reporting month (`YYYY-MM`, `2024-04` to `2025-03`) | `05_category_inflows.csv` |
| `month_date` | `DATE` | `FK -> dim_date(date_key)` | First day of month (`YYYY-MM-01`) | Derived |
| `category` | `TEXT` | `PRIMARY KEY` | Mutual fund category (12 categories including Hybrid, Sectoral/Thematic) | `05_category_inflows.csv` |
| `net_inflow_crore` | `REAL` | `NOT NULL` | Net monthly inflows in INR crore | `05_category_inflows.csv` |

### `fact_industry_folios` (`data/processed/06_industry_folio_count.csv` ← `data/raw/06_industry_folio_count.csv`, 21 rows)
| Column | SQLite Type | Key / Constraint | Business Definition | Source |
|---|---|---|---|---|
| `month` | `TEXT` | `PRIMARY KEY` | Reporting month (`YYYY-MM`, `2022-01` to `2025-12`) | `06_industry_folio_count.csv` |
| `month_date` | `DATE` | `FK -> dim_date(date_key)` | First day of month (`YYYY-MM-01`) | Derived |
| `total_folios_crore` | `REAL` | `CHECK (> 0)` | Total industry investor folios in crore | `06_industry_folio_count.csv` |
| `equity_folios_crore` | `REAL` | `CHECK (> 0)` | Equity scheme folios in crore | `06_industry_folio_count.csv` |
| `debt_folios_crore` | `REAL` | `CHECK (> 0)` | Debt scheme folios in crore | `06_industry_folio_count.csv` |
| `hybrid_folios_crore` | `REAL` | `CHECK (> 0)` | Hybrid scheme folios in crore | `06_industry_folio_count.csv` |
| `others_folios_crore` | `REAL` | `CHECK (> 0)` | Other scheme folios (Index/ETF/FoF) in crore | `06_industry_folio_count.csv` |

### `fact_portfolio_holdings` (`data/processed/09_portfolio_holdings.csv` ← `data/raw/09_portfolio_holdings.csv`, 322 rows)
| Column | SQLite Type | Key / Constraint | Business Definition | Source |
|---|---|---|---|---|
| `amfi_code` | `TEXT` | `PK, FK -> dim_fund(amfi_code)` | Equity scheme AMFI code (34 equity schemes) | `09_portfolio_holdings.csv` |
| `stock_symbol` | `TEXT` | `PK` | NSE ticker symbol | `09_portfolio_holdings.csv` |
| `stock_name` | `TEXT` | `NOT NULL` | Company name | `09_portfolio_holdings.csv` |
| `sector` | `TEXT` | `NOT NULL` | Industry sector classification | `09_portfolio_holdings.csv` |
| `weight_pct` | `REAL` | `CHECK (> 0)` | Portfolio allocation weight % (sums to `99.98%–100.02%` per scheme) | `09_portfolio_holdings.csv` |
| `market_value_cr` | `REAL` | `CHECK (>= 0)` | Holding market value in INR crore | `09_portfolio_holdings.csv` |
| `current_price_inr` | `REAL` | `CHECK (> 0)` | Reference equity share price in INR | `09_portfolio_holdings.csv` |
| `portfolio_date` | `DATE` | `PK, FK -> dim_date(date_key)` | Portfolio disclosure date (`2025-12-31`) | `09_portfolio_holdings.csv` |

### `fact_benchmark_indices` (`data/processed/10_benchmark_indices.csv` ← `data/raw/10_benchmark_indices.csv`, 8,050 rows)
| Column | SQLite Type | Key / Constraint | Business Definition | Source |
|---|---|---|---|---|
| `index_date` | `DATE` | `PK, FK -> dim_date(date_key)` | Trading date (`YYYY-MM-DD`; CSV column: `date`) | `10_benchmark_indices.csv` |
| `index_name` | `TEXT` | `PK` | Benchmark identifier (`NIFTY50`, `NIFTY100`, `NIFTY_MIDCAP150`, `BSE_SMALLCAP`, `CRISIL_GILT`, `CRISIL_LIQUID`, `NIFTY500`) | `10_benchmark_indices.csv` |
| `close_value` | `REAL` | `CHECK (> 0)` | Daily closing index level | `10_benchmark_indices.csv` |
