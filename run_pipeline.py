"""Master execution script for the Bluestock Mutual Fund Analytics Platform.

Runs the full end-to-end analytical pipeline without manual steps:
1. Optional live NAV refresh from mfapi.in (--fetch-live)
2. ETL cleaning + SQLite star-schema DB build (scripts/etl_pipeline.py)
3. Performance, risk, VaR/CVaR & Scorecard metrics (scripts/compute_metrics.py)
4. Risk-based fund recommendations check (scripts/recommender.py)
5. Bonus Monte Carlo & Markowitz Frontier analytics (scripts/bonus_analytics.py)
6. Weekly HTML performance summary generation (scripts/email_report_generator.py)
"""

import argparse
import logging
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent
SCRIPTS_DIR = PROJECT_ROOT / "scripts"
sys.path.insert(0, str(SCRIPTS_DIR))

from etl_pipeline import run_etl
from live_nav_fetch import run_fetch
from compute_metrics import compute_all_metrics
from recommender import recommend_funds
from bonus_analytics import run_monte_carlo_5yr, run_markowitz_frontier
from email_report_generator import build_weekly_html, send_email_if_configured

logging.basicConfig(level=logging.INFO, format="%(asctime)s | %(levelname)s | %(message)s")
logger = logging.getLogger("run_pipeline")


def run_master_pipeline(fetch_live: bool = False, send_email: bool = False) -> None:
    """Execute all pipeline stages sequentially with full error propagation."""
    logger.info("Starting Bluestock Mutual Fund Analytics master pipeline...")

    if fetch_live:
        logger.info("[Stage 1/6] Fetching live NAV feeds from mfapi.in...")
        run_fetch(weekday_only=False)
    else:
        logger.info("[Stage 1/6] Skipping live network fetch (using existing data/raw/ files).")

    logger.info("[Stage 2/6] Running ETL pipeline -> data/processed/ & data/db/bluestock_mf.db...")
    run_etl()

    logger.info("[Stage 3/6] Computing performance, risk, VaR/CVaR, and Fund Scorecard metrics...")
    metrics = compute_all_metrics()

    logger.info("[Stage 4/6] Verifying risk-based fund recommender...")
    for risk in ("Low", "Moderate", "High"):
        top_pick = recommend_funds(risk, top_n=1).iloc[0]
        logger.info("  Recommender [%s]: #1 %s (Sharpe %.2f)", risk, top_pick["scheme_name"], top_pick["sharpe_ratio"])

    logger.info("[Stage 5/6] Running Bonus Quant Lab (5Y Monte Carlo & Markowitz Frontier)...")
    mc_df = run_monte_carlo_5yr()
    mk_df = run_markowitz_frontier()
    logger.info("  Monte Carlo simulated %d schemes; Markowitz optimized %d portfolios.", len(mc_df), len(mk_df))

    logger.info("[Stage 6/6] Generating weekly HTML performance digest...")
    reports_dir = PROJECT_ROOT / "reports"
    reports_dir.mkdir(parents=True, exist_ok=True)
    html_body = build_weekly_html()
    out_html = reports_dir / "weekly_performance_summary.html"
    out_html.write_text(html_body, encoding="utf-8")
    if send_email:
        send_email_if_configured(html_body, "Bluestock Weekly Mutual Fund Performance Summary")

    top_fund = metrics["scorecard"].iloc[0]
    logger.info(
        "Master pipeline finished cleanly. Top Scorecard Fund: %s (%.2f/100).",
        top_fund["scheme_name"],
        top_fund["composite_score"],
    )


def main() -> None:
    parser = argparse.ArgumentParser(description="Run the full Bluestock MF Analytics Pipeline.")
    parser.add_argument("--fetch-live", action="store_true", help="Fetch fresh NAV data from mfapi.in before ETL.")
    parser.add_argument("--send-email", action="store_true", help="Attempt SMTP delivery of the weekly HTML digest.")
    args = parser.parse_args()
    run_master_pipeline(fetch_live=args.fetch_live, send_email=args.send_email)


if __name__ == "__main__":
    main()
