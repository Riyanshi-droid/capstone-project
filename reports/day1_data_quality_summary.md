# Day 1 Data Quality & AMFI Validation Summary

## 1. Ingestion Inventory
- **Provided CSV datasets (`10/10` loaded)**: `01_fund_master.csv` through `10_benchmark_indices.csv` in `data/raw/`.
- **Live `mfapi.in` NAV extracts (`6/6` fetched)**: Saved as raw CSVs in `data/raw/` (`mfapi_125497.csv`, `mfapi_119551.csv`, `mfapi_120503.csv`, `mfapi_118632.csv`, `mfapi_119092.csv`, `mfapi_120841.csv`).

| Dataset | Rows | Cols | Nulls | Exact Duplicates | Date Coverage |
|---|---:|---:|---:|---:|---|
| `01_fund_master.csv` | 40 | 15 | 0 | 0 | Launch: `1996-09-11` to `2015-12-28` |
| `02_nav_history.csv` | 46,000 | 3 | 0 | 0 | `2022-01-03` to `2026-05-29` |
| `03_aum_by_fund_house.csv` | 90 | 5 | 0 | 0 | `2022-03-31` to `2025-12-31` |
| `04_monthly_sip_inflows.csv` | 48 | 6 | 12 (`yoy_growth_pct`) | 0 | `2022-01` to `2025-12` |
| `05_category_inflows.csv` | 144 | 3 | 0 | 0 | `2024-04` to `2025-03` |
| `06_industry_folio_count.csv` | 21 | 6 | 0 | 0 | `2022-01` to `2025-12` |
| `07_scheme_performance.csv` | 40 | 19 | 0 | 0 | Snapshot metrics |
| `08_investor_transactions.csv` | 32,778 | 13 | 0 | 0 | `2024-01-01` to `2025-05-30` |
| `09_portfolio_holdings.csv` | 322 | 8 | 0 | 0 | `2025-12-31` |
| `10_benchmark_indices.csv` | 8,050 | 3 | 0 | 0 | `2022-01-03` to `2026-05-29` |

## 2. AMFI Code Validation & Cross-Table Referential Integrity
- **`01_fund_master.csv` ↔ `02_nav_history.csv`**: **100% match (`40/40` AMFI codes)**. Zero missing codes in either direction; every scheme has `1,150` daily NAV rows and zero `(amfi_code, date)` duplicates.
- **`01_fund_master.csv` ↔ `07_scheme_performance.csv` & `08_investor_transactions.csv`**: **100% match (`40/40` AMFI codes)** with zero mismatches on `scheme_name`, `fund_house`, `plan`, or `expense_ratio_pct` in `07_scheme_performance.csv`.
- **`01_fund_master.csv` ↔ `09_portfolio_holdings.csv`**: **`34/40` AMFI codes present**. The 6 missing codes (`100025`, `101208`, `118636`, `119120`, `120507`, `120844`) are all Debt schemes (Liquid, Gilt, Short Duration), which is expected because `09_portfolio_holdings.csv` tracks equity stock holdings. All 34 equity schemes have `weight_pct` summing to `99.98%–100.02%`.

## 3. AMFI Code Structure & Fund Master Findings
- All 40 `amfi_code` values are 6-digit integers (`100016`–`149324`), spanning 10 fund houses, 2 categories (`Equity`, `Debt`), 12 sub-categories, 2 plans (`32` Regular, `8` Direct), and 5 risk categories (`Low` to `Very High`).
- Regular/Direct pairs in `01_fund_master.csv` typically use consecutive `+1` AMFI codes (e.g., `119551`/`119552`, `119598`/`119599`, `120503`/`120504`, `118632`/`118633`, `119092`/`119093`).
- `sebi_category_code` uses 4-character codes (`EC01`–`EC06`, `EI01`, `DC01`–`DC02`), with `EI01` shared across `Index` and `Index/ETF`, `EC04` shared across `Flexi Cap` and `Large & Mid Cap`, and `DC02` shared across `Gilt` and `Short Duration`.

## 4. Key Data Quality Anomalies & Caveats
1. **Capstone AMFI codes vs. Live `mfapi.in` registry mismatch**:
   - `125497` (`HDFC Top 100 Fund - Direct Plan - Growth` in `01_fund_master.csv`) resolves on live `mfapi.in` to `SBI SMALL CAP FUND - Direct Plan - Growth`.
   - `119551` (`SBI Bluechip Fund - Regular Plan - Growth` in master) resolves on `mfapi.in` to `Aditya Birla Sun Life Banking & PSU Debt Fund - Direct Plan - IDCW-Re-investment`.
   - `120503` (`ICICI Pru Bluechip Fund - Regular - Growth` in master) resolves on `mfapi.in` to `Axis ELSS- Tax Saver Fund - Direct Plan - Growth Option`.
   - `119092` (`Axis Bluechip Fund - Regular - Growth` in master) resolves on `mfapi.in` to `HDFC Money Market Fund - Direct Plan - Growth Option`.
   - `120841` (`Kotak Bluechip Fund - Regular - Growth` in master) resolves on `mfapi.in` to `Quant Mid Cap Fund - Direct Plan - Growth Option`.
   - `118632` matches `Nippon India Large Cap Fund` by fund name, but is `Regular - Growth` in `01_fund_master.csv` vs. `Direct Plan - Growth Option` on `mfapi.in`, and NAV values differ (`42.8339` vs. `54.3991` on `2022-01-03`).
   - **Action**: Treat `02_nav_history.csv` (synthetic/capstone series) and live `mfapi.in` CSVs as separate sources; do not mix them on raw `amfi_code` without mapping.
2. **Date format & ordering differences**: Provided CSVs use ISO `YYYY-MM-DD` (or `YYYY-MM`) in chronological order; `mfapi.in` uses `DD-MM-YYYY` in reverse-chronological order with string `nav` values.
3. **Expected nulls in `04_monthly_sip_inflows.csv`**: `yoy_growth_pct` has `12` nulls for `2022-01` through `2022-12` (no 2021 baseline).
4. **Irregular snapshot cadence**:
   - `03_aum_by_fund_house.csv` has 9 semi-annual/irregular snapshots (missing `2025-06-30` and `2025-09-30`).
   - `06_industry_folio_count.csv` mixes quarterly (`2022-01`–`2024-10`) and monthly/irregular entries (`2024-12`–`2025-12`), with `±0.01` crore rounding differences between component sums and `total_folios_crore`.
5. **Transaction KYC flags & drawdown sign conventions**:
   - `08_investor_transactions.csv` has `2,632` (`8.03%`) rows with `kyc_status = 'Pending'`.
   - `07_scheme_performance.csv` stores `max_drawdown_pct` as negative percentages across all 40 rows (`-2.30` to `-24.78`).
