-- Bluestock Mutual Fund Analytics Platform - 10 Analytical SQL Queries
-- Execute against: bluestock_mf.db

-- 1. Top 5 funds by AUM
SELECT
    f.amfi_code,
    f.scheme_name,
    f.fund_house,
    f.sub_category,
    f.plan,
    p.aum_crore,
    p.return_3yr_pct,
    p.sharpe_ratio
FROM fact_performance p
JOIN dim_fund f ON p.amfi_code = f.amfi_code
ORDER BY p.aum_crore DESC
LIMIT 5;

-- 2. Average NAV per month (top 5 largest-AUM schemes by month, latest 12 months shown via ORDER BY)
SELECT
    d.month_ym AS month,
    f.amfi_code,
    f.scheme_name,
    ROUND(AVG(n.nav), 4) AS avg_nav,
    ROUND(MIN(n.nav), 4) AS min_nav,
    ROUND(MAX(n.nav), 4) AS max_nav,
    SUM(CASE WHEN n.is_ffill = 0 THEN 1 ELSE 0 END) AS trading_days
FROM fact_nav n
JOIN dim_fund f ON n.amfi_code = f.amfi_code
JOIN dim_date d ON n.nav_date = d.date_key
GROUP BY d.month_ym, f.amfi_code, f.scheme_name
ORDER BY d.month_ym DESC, avg_nav DESC
LIMIT 20;

-- 3. SIP inflow YoY growth (monthly series + computed check)
SELECT
    month,
    sip_inflow_crore,
    active_sip_accounts_crore,
    new_sip_accounts_lakh,
    sip_aum_lakh_crore,
    yoy_growth_pct
FROM fact_sip_inflows
ORDER BY month;

-- 4. Transactions by state (volume, total INR, net flow, SIP share)
SELECT
    state,
    COUNT(*) AS total_transactions,
    COUNT(DISTINCT investor_id) AS unique_investors,
    SUM(amount_inr) AS total_volume_inr,
    ROUND(AVG(amount_inr), 2) AS avg_ticket_inr,
    SUM(CASE WHEN transaction_type = 'SIP' THEN amount_inr ELSE 0 END) AS sip_inr,
    SUM(CASE WHEN transaction_type = 'Lumpsum' THEN amount_inr ELSE 0 END) AS lumpsum_inr,
    SUM(CASE WHEN transaction_type = 'Redemption' THEN amount_inr ELSE 0 END) AS redemption_inr
FROM fact_transactions
GROUP BY state
ORDER BY total_volume_inr DESC;

-- 5. Funds with expense_ratio < 1%
SELECT
    f.amfi_code,
    f.scheme_name,
    f.fund_house,
    f.category,
    f.sub_category,
    f.plan,
    f.expense_ratio_pct,
    p.return_3yr_pct,
    p.sharpe_ratio
FROM dim_fund f
JOIN fact_performance p ON f.amfi_code = p.amfi_code
WHERE f.expense_ratio_pct < 1.0
ORDER BY f.expense_ratio_pct ASC, p.return_3yr_pct DESC;

-- 6. Category & sub-category risk-adjusted performance summary
SELECT
    f.category,
    f.sub_category,
    COUNT(*) AS scheme_count,
    ROUND(AVG(p.return_1yr_pct), 2) AS avg_1yr_return_pct,
    ROUND(AVG(p.return_3yr_pct), 2) AS avg_3yr_return_pct,
    ROUND(AVG(p.alpha), 2) AS avg_alpha,
    ROUND(AVG(p.sharpe_ratio), 2) AS avg_sharpe,
    ROUND(AVG(p.max_drawdown_pct), 2) AS avg_max_drawdown_pct
FROM fact_performance p
JOIN dim_fund f ON p.amfi_code = f.amfi_code
GROUP BY f.category, f.sub_category
ORDER BY avg_3yr_return_pct DESC;

-- 7. Direct vs Regular plan comparison (expense ratio, returns, alpha)
SELECT
    f.plan,
    COUNT(*) AS scheme_count,
    ROUND(AVG(f.expense_ratio_pct), 3) AS avg_expense_ratio_pct,
    ROUND(AVG(p.return_1yr_pct), 2) AS avg_1yr_return_pct,
    ROUND(AVG(p.return_3yr_pct), 2) AS avg_3yr_return_pct,
    ROUND(AVG(p.alpha), 2) AS avg_alpha,
    SUM(p.aum_crore) AS total_aum_crore
FROM dim_fund f
JOIN fact_performance p ON f.amfi_code = p.amfi_code
GROUP BY f.plan;

-- 8. Fund house AUM growth from earliest snapshot (2022-03-31) to latest (2025-12-31)
WITH bounds AS (
    SELECT MIN(snapshot_date) AS start_dt, MAX(snapshot_date) AS end_dt
    FROM fact_aum
)
SELECT
    a_end.fund_house,
    a_start.aum_lakh_crore AS aum_mar2022_lakh_cr,
    a_end.aum_lakh_crore AS aum_dec2025_lakh_cr,
    ROUND(a_end.aum_lakh_crore - a_start.aum_lakh_crore, 2) AS abs_growth_lakh_cr,
    ROUND((a_end.aum_lakh_crore - a_start.aum_lakh_crore) * 100.0 / a_start.aum_lakh_crore, 2) AS pct_growth,
    a_end.num_schemes AS schemes_dec2025
FROM fact_aum a_end
JOIN bounds b ON a_end.snapshot_date = b.end_dt
JOIN fact_aum a_start ON a_start.fund_house = a_end.fund_house AND a_start.snapshot_date = b.start_dt
ORDER BY a_end.aum_lakh_crore DESC;

-- 9. T30 vs B30 city tier & KYC status breakdown
SELECT
    city_tier,
    kyc_status,
    COUNT(*) AS tx_count,
    ROUND(COUNT(*) * 100.0 / SUM(COUNT(*)) OVER (), 2) AS tx_share_pct,
    SUM(amount_inr) AS total_amount_inr,
    ROUND(AVG(amount_inr), 2) AS avg_amount_inr
FROM fact_transactions
GROUP BY city_tier, kyc_status
ORDER BY city_tier, kyc_status;

-- 10. Top 10 equity sectors by total market value & average weight across schemes
SELECT
    h.sector,
    COUNT(DISTINCT h.amfi_code) AS schemes_holding,
    COUNT(*) AS total_positions,
    ROUND(AVG(h.weight_pct), 2) AS avg_weight_pct,
    ROUND(SUM(h.market_value_cr), 2) AS total_market_value_cr
FROM fact_portfolio_holdings h
JOIN dim_fund f ON h.amfi_code = f.amfi_code
GROUP BY h.sector
ORDER BY total_market_value_cr DESC
LIMIT 10;
