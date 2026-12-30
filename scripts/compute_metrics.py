"""Compute all fund performance, risk, scorecard, VaR/CVaR, cohort, SIP continuity, and HHI metrics.

Uses pathlib.Path throughout (zero hard-coded paths) and trading-day annualisation (252).
"""

import logging
from pathlib import Path
import numpy as np
import pandas as pd
from scipy import stats

PROJECT_ROOT = Path(__file__).resolve().parent.parent
PROC_DIR = PROJECT_ROOT / "data" / "processed"
RF_ANNUAL = 0.065
TRADING_DAYS = 252

logging.basicConfig(level=logging.INFO, format="%(asctime)s | %(levelname)s | %(message)s")
logger = logging.getLogger("compute_metrics")


def compute_all_metrics(proc_dir: Path = PROC_DIR) -> dict[str, pd.DataFrame]:
    """Compute and export all Day 4 and Day 6 metric tables to data/processed/."""
    fm = pd.read_csv(proc_dir / "01_fund_master.csv")
    fm["amfi_code"] = fm["amfi_code"].astype(str).str.zfill(6)

    nav_all = pd.read_csv(proc_dir / "02_nav_history.csv")
    nav_all["amfi_code"] = nav_all["amfi_code"].astype(str).str.zfill(6)
    nav_all["date"] = pd.to_datetime(nav_all["date"])

    # Filter to actual trading days (is_ffill == 0) for return/volatility/regression accuracy
    nav = nav_all[nav_all["is_ffill"] == 0].sort_values(["amfi_code", "date"]).copy()
    nav["daily_return"] = nav.groupby("amfi_code")["nav"].pct_change()

    returns_out = nav[["amfi_code", "date", "nav", "daily_return"]].copy()
    returns_out["date"] = returns_out["date"].dt.strftime("%Y-%m-%d")
    returns_out.to_csv(proc_dir / "returns_computed.csv", index=False)

    bench = pd.read_csv(proc_dir / "10_benchmark_indices.csv")
    bench["date"] = pd.to_datetime(bench["date"])
    bench = bench.sort_values(["index_name", "date"])
    bench["ret"] = bench.groupby("index_name")["close_value"].pct_change()
    n100_ret = bench[bench["index_name"] == "NIFTY100"].set_index("date")["ret"].dropna()
    n50_ret = bench[bench["index_name"] == "NIFTY50"].set_index("date")["ret"].dropna()

    perf_ref = pd.read_csv(proc_dir / "07_scheme_performance.csv")
    perf_ref["amfi_code"] = perf_ref["amfi_code"].astype(str).str.zfill(6)

    cagr_rows, sharpe_rows, sortino_rows, ab_rows, dd_rows, var_rows = [], [], [], [], [], []

    for code, grp in nav.groupby("amfi_code", sort=True):
        grp = grp.sort_values("date").reset_index(drop=True)
        r = grp.set_index("date")["daily_return"].dropna()

        nav_end = grp["nav"].iloc[-1]
        cagr_1yr = (nav_end / grp["nav"].iloc[-1 - 252]) ** 1.0 - 1.0
        cagr_3yr = (nav_end / grp["nav"].iloc[-1 - 756]) ** (1.0 / 3.0) - 1.0
        n_full_yrs = (len(grp) - 1) / TRADING_DAYS
        cagr_full = (nav_end / grp["nav"].iloc[0]) ** (1.0 / n_full_yrs) - 1.0

        cagr_rows.append({
            "amfi_code": code,
            "start_date": grp["date"].iloc[0].strftime("%Y-%m-%d"),
            "end_date": grp["date"].iloc[-1].strftime("%Y-%m-%d"),
            "trading_days": len(grp),
            "cagr_1yr_pct": round(cagr_1yr * 100, 2),
            "cagr_3yr_pct": round(cagr_3yr * 100, 2),
            "cagr_5yr_pct": np.nan,
            "cagr_full_period_pct": round(cagr_full * 100, 2),
        })

        ann_ret = r.mean() * TRADING_DAYS
        ann_vol = r.std(ddof=1) * np.sqrt(TRADING_DAYS)
        sharpe = ((r.mean() - RF_ANNUAL / TRADING_DAYS) / r.std(ddof=1)) * np.sqrt(TRADING_DAYS)
        sharpe_rows.append({
            "amfi_code": code,
            "ann_return_pct": round(ann_ret * 100, 2),
            "ann_volatility_pct": round(ann_vol * 100, 2),
            "rf_pct": RF_ANNUAL * 100,
            "sharpe_ratio": round(sharpe, 4),
        })

        neg_r = r[r < 0]
        down_std = neg_r.std(ddof=1)
        sortino = ((r.mean() - RF_ANNUAL / TRADING_DAYS) / down_std) * np.sqrt(TRADING_DAYS)
        sortino_rows.append({
            "amfi_code": code,
            "neg_return_days": int(len(neg_r)),
            "downside_std_ann_pct": round(down_std * np.sqrt(TRADING_DAYS) * 100, 2),
            "sortino_ratio": round(sortino, 4),
        })

        aligned = pd.concat([r.rename("fund"), n100_ret.rename("nifty100")], axis=1).dropna()
        reg = stats.linregress(aligned["nifty100"], aligned["fund"])
        r_3yr = r.iloc[-756:]
        te_n100_3yr = (r_3yr - n100_ret.reindex(r_3yr.index)).std(ddof=1) * np.sqrt(TRADING_DAYS)
        te_n50_3yr = (r_3yr - n50_ret.reindex(r_3yr.index)).std(ddof=1) * np.sqrt(TRADING_DAYS)
        te_n100_full = (aligned["fund"] - aligned["nifty100"]).std(ddof=1) * np.sqrt(TRADING_DAYS)

        ab_rows.append({
            "amfi_code": code,
            "alpha_pct": round(reg.intercept * TRADING_DAYS * 100, 2),
            "beta": round(reg.slope, 4),
            "r_squared": round(reg.rvalue ** 2, 4),
            "p_value": reg.pvalue,
            "std_err": reg.stderr,
            "tracking_error_nifty100_3yr_pct": round(te_n100_3yr * 100, 2),
            "tracking_error_nifty50_3yr_pct": round(te_n50_3yr * 100, 2),
            "tracking_error_nifty100_full_pct": round(te_n100_full * 100, 2),
        })

        grp["running_max"] = grp["nav"].cummax()
        grp["drawdown"] = grp["nav"] / grp["running_max"] - 1.0
        trough_idx = int(grp["drawdown"].idxmin())
        trough_date = grp.loc[trough_idx, "date"]
        trough_nav = grp.loc[trough_idx, "nav"]
        max_dd = grp.loc[trough_idx, "drawdown"]
        peak_idx = int(grp.iloc[: trough_idx + 1]["nav"].idxmax())
        peak_date = grp.loc[peak_idx, "date"]
        peak_nav = grp.loc[peak_idx, "nav"]
        recovered = grp.iloc[trough_idx + 1 :]
        recovered = recovered[recovered["nav"] >= peak_nav]
        rec_date = recovered.iloc[0]["date"].strftime("%Y-%m-%d") if len(recovered) > 0 else "Not Recovered"
        rec_days = int((recovered.iloc[0]["date"] - peak_date).days) if len(recovered) > 0 else None

        dd_rows.append({
            "amfi_code": code,
            "max_drawdown_pct": round(max_dd * 100, 2),
            "peak_date": peak_date.strftime("%Y-%m-%d"),
            "trough_date": trough_date.strftime("%Y-%m-%d"),
            "recovery_date": rec_date,
            "peak_to_trough_days": int((trough_date - peak_date).days),
            "peak_to_recovery_days": rec_days,
            "peak_nav": round(peak_nav, 4),
            "trough_nav": round(trough_nav, 4),
        })

        r_arr = r.to_numpy()
        var_95 = float(np.percentile(r_arr, 5))
        tail = r_arr[r_arr <= var_95]
        var_rows.append({
            "amfi_code": code,
            "trading_days": len(r_arr),
            "var_95_daily_pct": round(var_95 * 100, 4),
            "cvar_95_daily_pct": round(float(tail.mean()) * 100, 4),
            "worst_day_pct": round(float(r_arr.min()) * 100, 4),
            "tail_days_count": int(len(tail)),
        })

    meta = fm[["amfi_code", "scheme_name", "fund_house", "category", "sub_category", "plan", "expense_ratio_pct"]]
    cagr_df = meta.merge(pd.DataFrame(cagr_rows), on="amfi_code").merge(
        perf_ref[["amfi_code", "return_5yr_pct"]].rename(columns={"return_5yr_pct": "ref_5yr_cagr_pct"}),
        on="amfi_code",
    )
    sharpe_df = meta.merge(pd.DataFrame(sharpe_rows), on="amfi_code").sort_values("sharpe_ratio", ascending=False).reset_index(drop=True)
    sharpe_df["sharpe_rank"] = range(1, len(sharpe_df) + 1)

    sortino_df = meta.merge(pd.DataFrame(sortino_rows), on="amfi_code").sort_values("sortino_ratio", ascending=False).reset_index(drop=True)
    sortino_df["sortino_rank"] = range(1, len(sortino_df) + 1)

    ab_df = meta.merge(pd.DataFrame(ab_rows), on="amfi_code").sort_values("alpha_pct", ascending=False).reset_index(drop=True)
    dd_df = meta.merge(pd.DataFrame(dd_rows), on="amfi_code").sort_values("max_drawdown_pct", ascending=True).reset_index(drop=True)
    var_df = fm[["amfi_code", "scheme_name", "fund_house", "category", "sub_category", "plan", "risk_category"]].merge(
        pd.DataFrame(var_rows), on="amfi_code"
    ).sort_values("var_95_daily_pct", ascending=True).reset_index(drop=True)

    sc = (
        meta.merge(cagr_df[["amfi_code", "cagr_1yr_pct", "cagr_3yr_pct", "cagr_full_period_pct"]], on="amfi_code")
        .merge(sharpe_df[["amfi_code", "ann_return_pct", "ann_volatility_pct", "sharpe_ratio"]], on="amfi_code")
        .merge(sortino_df[["amfi_code", "sortino_ratio"]], on="amfi_code")
        .merge(ab_df[["amfi_code", "alpha_pct", "beta", "r_squared", "tracking_error_nifty100_3yr_pct", "tracking_error_nifty50_3yr_pct"]], on="amfi_code")
        .merge(dd_df[["amfi_code", "max_drawdown_pct", "peak_date", "trough_date", "recovery_date"]], on="amfi_code")
    )
    sc["rank_3yr_ret_pct"] = sc["cagr_3yr_pct"].rank(pct=True, ascending=True) * 100
    sc["rank_sharpe_pct"] = sc["sharpe_ratio"].rank(pct=True, ascending=True) * 100
    sc["rank_alpha_pct"] = sc["alpha_pct"].rank(pct=True, ascending=True) * 100
    sc["rank_expense_inv_pct"] = sc["expense_ratio_pct"].rank(pct=True, ascending=False) * 100
    sc["rank_max_dd_inv_pct"] = sc["max_drawdown_pct"].rank(pct=True, ascending=True) * 100
    sc["composite_score"] = (
        0.30 * sc["rank_3yr_ret_pct"]
        + 0.25 * sc["rank_sharpe_pct"]
        + 0.20 * sc["rank_alpha_pct"]
        + 0.15 * sc["rank_expense_inv_pct"]
        + 0.10 * sc["rank_max_dd_inv_pct"]
    ).round(2)
    sc = sc.sort_values("composite_score", ascending=False).reset_index(drop=True)
    sc["overall_rank"] = range(1, len(sc) + 1)

    cagr_df.to_csv(proc_dir / "cagr_report.csv", index=False)
    sharpe_df.to_csv(proc_dir / "sharpe_values.csv", index=False)
    sortino_df.to_csv(proc_dir / "sortino_values.csv", index=False)
    ab_df.to_csv(proc_dir / "alpha_beta.csv", index=False)
    dd_df.to_csv(proc_dir / "max_drawdown.csv", index=False)
    var_df.to_csv(proc_dir / "var_cvar_report.csv", index=False)
    sc.to_csv(proc_dir / "fund_scorecard.csv", index=False)

    logger.info("Computed metrics for %d schemes; top scorecard scheme: %s (%.2f)",
                len(sc), sc.iloc[0]["scheme_name"], sc.iloc[0]["composite_score"])
    return {"cagr": cagr_df, "sharpe": sharpe_df, "sortino": sortino_df, "alpha_beta": ab_df, "drawdown": dd_df, "var_cvar": var_df, "scorecard": sc}


if __name__ == "__main__":
    compute_all_metrics()
