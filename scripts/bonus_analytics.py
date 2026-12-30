"""Bonus Analytics: B3 (5-Year Monte Carlo Simulation) & B4 (Markowitz Efficient Frontier)."""

from pathlib import Path
import numpy as np
import pandas as pd
from scipy.optimize import minimize
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

PROJECT_ROOT = Path(__file__).resolve().parent.parent
PROC_DIR = PROJECT_ROOT / "data" / "processed"
CHART_DIR = PROJECT_ROOT / "reports" / "charts"
TRADING_DAYS = 252
RF_ANNUAL = 0.065


def run_monte_carlo_5yr(
    scheme_codes: list[str] | None = None,
    n_sims: int = 1000,
    horizon_years: int = 5,
    seed: int = 42,
) -> pd.DataFrame:
    """Simulate 5-year GBM NAV paths (1,000 simulations) with 5th/25th/50th/75th/95th percentile bands."""
    CHART_DIR.mkdir(parents=True, exist_ok=True)
    ret_df = pd.read_csv(PROC_DIR / "returns_computed.csv")
    ret_df["amfi_code"] = ret_df["amfi_code"].astype(str).str.zfill(6)
    fm = pd.read_csv(PROC_DIR / "01_fund_master.csv")
    fm["amfi_code"] = fm["amfi_code"].astype(str).str.zfill(6)

    if scheme_codes is None:
        sc = pd.read_csv(PROC_DIR / "fund_scorecard.csv")
        sc["amfi_code"] = sc["amfi_code"].astype(str).str.zfill(6)
        scheme_codes = sc["amfi_code"].head(5).tolist()

    rng = np.random.default_rng(seed)
    n_steps = horizon_years * TRADING_DAYS
    summary_rows = []

    fig, axes = plt.subplots(2, 3, figsize=(15.5, 9.0), dpi=150)
    axes_flat = axes.flatten()

    for idx, code in enumerate(scheme_codes):
        sub = ret_df[ret_df["amfi_code"] == code].dropna(subset=["daily_return"])
        r = sub["daily_return"].to_numpy()
        s0 = float(sub["nav"].iloc[-1])
        mu = float(np.mean(r))
        sigma = float(np.std(r, ddof=1))
        name = fm.loc[fm["amfi_code"] == code, "scheme_name"].iloc[0]

        # Geometric Brownian Motion: S_{t+1} = S_t * exp((mu - 0.5*sigma^2) + sigma * Z)
        shocks = rng.normal(loc=(mu - 0.5 * sigma ** 2), scale=sigma, size=(n_steps, n_sims))
        log_paths = np.vstack([np.zeros((1, n_sims)), np.cumsum(shocks, axis=0)])
        paths = s0 * np.exp(log_paths)

        years_axis = np.linspace(0, horizon_years, n_steps + 1)
        p5, p25, p50, p75, p95 = np.percentile(paths, [5, 25, 50, 75, 95], axis=1)

        summary_rows.append({
            "amfi_code": code,
            "scheme_name": name,
            "start_nav": round(s0, 2),
            "ann_drift_pct": round(mu * TRADING_DAYS * 100, 2),
            "ann_vol_pct": round(sigma * np.sqrt(TRADING_DAYS) * 100, 2),
            "yr5_p5_nav": round(float(p5[-1]), 2),
            "yr5_p25_nav": round(float(p25[-1]), 2),
            "yr5_median_nav": round(float(p50[-1]), 2),
            "yr5_p75_nav": round(float(p75[-1]), 2),
            "yr5_p95_nav": round(float(p95[-1]), 2),
            "prob_double_pct": round(float((paths[-1] >= 2 * s0).mean() * 100), 1),
        })

        ax = axes_flat[idx]
        ax.fill_between(years_axis, p5, p95, color="#3498db", alpha=0.18, label="5th–95th Pct")
        ax.fill_between(years_axis, p25, p75, color="#2980b9", alpha=0.32, label="25th–75th Pct")
        ax.plot(years_axis, p50, color="#1a5276", linewidth=2.2, label=f"Median (₹{p50[-1]:,.0f})")
        ax.axhline(s0, color="#7f8c8d", linestyle=":", linewidth=1.0)
        short = name.replace(" - Regular Plan - Growth", "").replace(" - Regular - Growth", "")
        ax.set_title(f"{short}\nStart ₹{s0:,.1f} → Med ₹{p50[-1]:,.1f}", fontsize=10, fontweight="bold")
        ax.set_xlabel("Projection Horizon (Years)")
        ax.set_ylabel("Projected NAV (₹)")
        ax.legend(loc="upper left", fontsize=7.8)
        ax.grid(True, linestyle="--", alpha=0.3)

    axes_flat[-1].axis("off")
    axes_flat[-1].text(
        0.05, 0.55,
        "Monte Carlo Parameters\n"
        f"• Model: Geometric Brownian Motion\n"
        f"• Simulations: {n_sims:,} paths / scheme\n"
        f"• Horizon: {horizon_years} years ({n_steps:,} trading days)\n"
        "• Bands: 5th–95th & 25th–75th percentiles\n"
        "• Calibrated on 1,149 historical daily returns",
        fontsize=10.5,
        va="center",
        bbox=dict(boxstyle="round,pad=0.6", fc="#f4f6f7", ec="#bdc3c7"),
    )
    fig.suptitle("5-Year Monte Carlo NAV Projection with Uncertainty Bands (Top 5 Schemes)", fontsize=13.5, fontweight="bold")
    plt.tight_layout()
    fig.savefig(CHART_DIR / "monte_carlo_5yr.png", dpi=150)
    plt.close(fig)

    out_df = pd.DataFrame(summary_rows)
    out_df.to_csv(PROC_DIR / "monte_carlo_5yr.csv", index=False)
    return out_df


def run_markowitz_frontier(
    scheme_codes: list[str] | None = None,
    n_portfolios: int = 5000,
    seed: int = 42,
) -> pd.DataFrame:
    """Compute Markowitz Efficient Frontier, Min-Variance, and Max-Sharpe portfolios for 5 funds."""
    CHART_DIR.mkdir(parents=True, exist_ok=True)
    ret_df = pd.read_csv(PROC_DIR / "returns_computed.csv")
    ret_df["amfi_code"] = ret_df["amfi_code"].astype(str).str.zfill(6)
    fm = pd.read_csv(PROC_DIR / "01_fund_master.csv")
    fm["amfi_code"] = fm["amfi_code"].astype(str).str.zfill(6)

    if scheme_codes is None:
        # Multi-style 5-fund basket across Large, Mid, Flexi, Small Cap & Short Duration Debt
        scheme_codes = ["148567", "100033", "120843", "119598", "100025"]

    piv = (
        ret_df[ret_df["amfi_code"].isin(scheme_codes)]
        .pivot(index="date", columns="amfi_code", values="daily_return")
        .dropna()
    )[scheme_codes]

    mu_ann = piv.mean().to_numpy() * TRADING_DAYS
    cov_ann = piv.cov().to_numpy() * TRADING_DAYS
    n_assets = len(scheme_codes)
    names = [fm.loc[fm["amfi_code"] == c, "scheme_name"].iloc[0].replace(" - Regular Plan - Growth", "").replace(" - Regular - Growth", "") for c in scheme_codes]

    def port_stats(w: np.ndarray) -> tuple[float, float, float]:
        ret = float(w @ mu_ann)
        vol = float(np.sqrt(w @ cov_ann @ w))
        sharpe = (ret - RF_ANNUAL) / vol
        return ret, vol, sharpe

    bounds = tuple((0.0, 1.0) for _ in range(n_assets))
    cons_sum = {"type": "eq", "fun": lambda w: np.sum(w) - 1.0}
    w0 = np.ones(n_assets) / n_assets

    res_sharpe = minimize(lambda w: -port_stats(w)[2], w0, method="SLSQP", bounds=bounds, constraints=cons_sum)
    res_minvol = minimize(lambda w: port_stats(w)[1], w0, method="SLSQP", bounds=bounds, constraints=cons_sum)

    w_max_sharpe = res_sharpe.x
    w_min_vol = res_minvol.x
    ms_ret, ms_vol, ms_sr = port_stats(w_max_sharpe)
    mv_ret, mv_vol, mv_sr = port_stats(w_min_vol)

    # Efficient frontier curve
    target_rets = np.linspace(mv_ret, float(mu_ann.max()), 40)
    ef_vols, ef_rets = [], []
    for tr in target_rets:
        cons = (cons_sum, {"type": "eq", "fun": lambda w, t=tr: float(w @ mu_ann) - t})
        res = minimize(lambda w: port_stats(w)[1], w0, method="SLSQP", bounds=bounds, constraints=cons)
        if res.success:
            ef_rets.append(tr)
            ef_vols.append(port_stats(res.x)[1])

    # Random simulated portfolios
    rng = np.random.default_rng(seed)
    rand_w = rng.dirichlet(np.ones(n_assets), size=n_portfolios)
    sim_rets = rand_w @ mu_ann
    sim_vols = np.sqrt(np.einsum("ij,jk,ik->i", rand_w, cov_ann, rand_w))
    sim_srs = (sim_rets - RF_ANNUAL) / sim_vols

    fig, ax = plt.subplots(figsize=(11.5, 6.8), dpi=150)
    sc_plot = ax.scatter(sim_vols * 100, sim_rets * 100, c=sim_srs, cmap="viridis", alpha=0.55, s=14)
    plt.colorbar(sc_plot, ax=ax, label="Sharpe Ratio (Rf = 6.5%)")
    ax.plot(np.array(ef_vols) * 100, np.array(ef_rets) * 100, color="#c0392b", linewidth=2.5, label="Efficient Frontier")
    ax.scatter(ms_vol * 100, ms_ret * 100, marker="*", s=260, color="#e74c3c", edgecolors="black", zorder=5,
               label=f"Max Sharpe ({ms_sr:.2f}): Ret {ms_ret*100:.1f}%, Vol {ms_vol*100:.1f}%")
    ax.scatter(mv_vol * 100, mv_ret * 100, marker="D", s=140, color="#f1c40f", edgecolors="black", zorder=5,
               label=f"Min Variance ({mv_sr:.2f}): Ret {mv_ret*100:.1f}%, Vol {mv_vol*100:.1f}%")

    offsets = [
        (-125, -4),   # Mirae Asset Large Cap (left of point)
        (10, 10),     # HDFC Mid-Cap (right-above)
        (-15, -30),   # Kotak Flexicap (below)
        (-105, -18),  # SBI Small Cap (below-left)
        (10, 6),      # HDFC Short Term Debt
    ]
    for i, nm in enumerate(names):
        vx = np.sqrt(cov_ann[i, i]) * 100
        vy = mu_ann[i] * 100
        ax.scatter(vx, vy, marker="o", s=70, color="white", edgecolors="black", zorder=6)
        dx, dy = offsets[i] if i < len(offsets) else (8, 5)
        ax.annotate(
            nm, (vx, vy), xytext=(dx, dy), textcoords="offset points",
            fontsize=8.2, fontweight="bold",
            arrowprops=dict(arrowstyle="-", color="#555555", lw=0.8),
            bbox=dict(boxstyle="round,pad=0.2", fc="white", ec="#cccccc", alpha=0.88),
        )
    ax.set_xlim(2.5, 28.0)

    ax.set_title("Markowitz Efficient Frontier — 5 Selected Mutual Fund Schemes (5,000 Portfolios)", fontsize=12.5, fontweight="bold")
    ax.set_xlabel("Annualized Volatility (%)")
    ax.set_ylabel("Annualized Expected Return (%)")
    ax.legend(loc="upper left", fontsize=8.8, frameon=True)
    ax.grid(True, linestyle="--", alpha=0.35)
    plt.tight_layout()
    fig.savefig(CHART_DIR / "markowitz_efficient_frontier.png", dpi=150)
    plt.close(fig)

    rows = []
    for label, w, (pr, pv, ps) in [
        ("Max_Sharpe", w_max_sharpe, (ms_ret, ms_vol, ms_sr)),
        ("Min_Variance", w_min_vol, (mv_ret, mv_vol, mv_sr)),
        ("Equal_Weight", w0, port_stats(w0)),
    ]:
        row = {
            "portfolio_type": label,
            "expected_return_pct": round(pr * 100, 2),
            "volatility_pct": round(pv * 100, 2),
            "sharpe_ratio": round(ps, 4),
        }
        for code, nm, wt in zip(scheme_codes, names, w):
            row[f"wt_{code}_{nm[:16].replace(' ', '_')}"] = round(float(wt) * 100, 2)
        rows.append(row)

    out_df = pd.DataFrame(rows)
    out_df.to_csv(PROC_DIR / "markowitz_frontier.csv", index=False)
    return out_df


if __name__ == "__main__":
    mc = run_monte_carlo_5yr()
    print("=== Bonus B3: 5-Year Monte Carlo Simulation ===")
    print(mc.to_string(index=False))
    mk = run_markowitz_frontier()
    print("\n=== Bonus B4: Markowitz Optimal Portfolios ===")
    print(mk.to_string(index=False))
