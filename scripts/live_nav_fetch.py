"""Fetch live mutual fund NAV history from mfapi.in and save raw CSV extracts.

Supports both one-off execution and scheduled weekday runs (Bonus B1).
"""

import argparse
import csv
import logging
from datetime import datetime
from pathlib import Path
import time
import requests

PROJECT_ROOT = Path(__file__).resolve().parent.parent
RAW_DIR = PROJECT_ROOT / "data" / "raw"
LOG_DIR = PROJECT_ROOT / "reports"

DEFAULT_SCHEMES = {
    "125497": "hdfc_top_100_direct",
    "119551": "sbi_bluechip",
    "120503": "icici_bluechip",
    "118632": "nippon_large_cap",
    "119092": "axis_bluechip",
    "120841": "kotak_bluechip",
}


def setup_logger() -> logging.Logger:
    """Configure console + file logging for automated weekday runs."""
    LOG_DIR.mkdir(parents=True, exist_ok=True)
    logger = logging.getLogger("live_nav_fetch")
    if not logger.handlers:
        logger.setLevel(logging.INFO)
        fmt = logging.Formatter("%(asctime)s | %(levelname)s | %(message)s")
        sh = logging.StreamHandler()
        sh.setFormatter(fmt)
        fh = logging.FileHandler(LOG_DIR / "live_nav_fetch.log", encoding="utf-8")
        fh.setFormatter(fmt)
        logger.addHandler(sh)
        logger.addHandler(fh)
    return logger


def fetch_scheme_nav(
    scheme_code: str,
    output_dir: Path = RAW_DIR,
    timeout: int = 30,
    retries: int = 3,
    logger: logging.Logger | None = None,
) -> Path:
    """Fetch JSON NAV history for one AMFI scheme code and write a raw CSV file."""
    output_dir.mkdir(parents=True, exist_ok=True)
    url = f"https://api.mfapi.in/mf/{scheme_code}"

    last_err: Exception | None = None
    for attempt in range(1, retries + 1):
        try:
            resp = requests.get(url, timeout=timeout, headers={"User-Agent": "BluestockMFPlatform/1.0"})
            resp.raise_for_status()
            payload = resp.json()
            meta = payload.get("meta", {})
            rows = payload.get("data", [])
            if not rows:
                raise ValueError(f"Empty NAV data returned for scheme {scheme_code}")

            dest = output_dir / f"mfapi_{scheme_code}.csv"
            with dest.open("w", newline="", encoding="utf-8") as f:
                writer = csv.writer(f)
                writer.writerow([
                    "scheme_code",
                    "scheme_name",
                    "fund_house",
                    "scheme_type",
                    "scheme_category",
                    "isin_growth",
                    "isin_div_reinvestment",
                    "date",
                    "nav",
                ])
                for row in rows:
                    writer.writerow([
                        meta.get("scheme_code", scheme_code),
                        meta.get("scheme_name", ""),
                        meta.get("fund_house", ""),
                        meta.get("scheme_type", ""),
                        meta.get("scheme_category", ""),
                        meta.get("isin_growth", ""),
                        meta.get("isin_div_reinvestment", ""),
                        row.get("date", ""),
                        row.get("nav", ""),
                    ])
            if logger:
                logger.info("Fetched %s (%s): %d rows -> %s", scheme_code, meta.get("scheme_name", ""), len(rows), dest.name)
            return dest
        except Exception as exc:
            last_err = exc
            if logger:
                logger.warning("Attempt %d/%d failed for %s: %s", attempt, retries, scheme_code, exc)
            time.sleep(2 * attempt)

    raise RuntimeError(f"Failed to fetch scheme {scheme_code} after {retries} attempts") from last_err


def run_fetch(schemes: dict[str, str] = DEFAULT_SCHEMES, weekday_only: bool = False) -> list[Path]:
    """Fetch live NAV CSVs for all configured schemes."""
    logger = setup_logger()
    if weekday_only and datetime.now().weekday() >= 5:
        logger.info("Skipping fetch on weekend (weekday-only schedule active).")
        return []

    saved_files: list[Path] = []
    for code in schemes:
        try:
            saved_files.append(fetch_scheme_nav(code, logger=logger))
        except Exception as exc:
            logger.error("Error fetching %s: %s", code, exc)
    return saved_files


def main() -> None:
    parser = argparse.ArgumentParser(description="Fetch live mutual fund NAV history from mfapi.in")
    parser.add_argument("--weekday-only", action="store_true", help="Skip execution on Saturday/Sunday (for cron/Task Scheduler)")
    args = parser.parse_args()
    run_fetch(weekday_only=args.weekday_only)


if __name__ == "__main__":
    main()
