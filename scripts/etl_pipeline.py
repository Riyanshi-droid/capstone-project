"""Master ETL pipeline for the Bluestock Mutual Fund Analytics Platform.

Cleans all 10 raw CSV datasets into data/processed/ (using pathlib.Path,
calendar-date forward-filling for NAV weekends/holidays, type validation,
and anomaly flags) and loads the SQLite star schema at data/db/bluestock_mf.db.
"""

import logging
import re
import sqlite3
from pathlib import Path
import pandas as pd
from sqlalchemy import create_engine, event

PROJECT_ROOT = Path(__file__).resolve().parent.parent
RAW_DIR = PROJECT_ROOT / "data" / "raw"
PROC_DIR = PROJECT_ROOT / "data" / "processed"
DB_DIR = PROJECT_ROOT / "data" / "db"
DB_PATH = DB_DIR / "bluestock_mf.db"
SCHEMA_PATH = PROJECT_ROOT / "sql" / "schema.sql"

logging.basicConfig(level=logging.INFO, format="%(asctime)s | %(levelname)s | %(message)s")
logger = logging.getLogger("etl_pipeline")


def strip_str_cols(df: pd.DataFrame) -> pd.DataFrame:
    """Strip leading/trailing whitespace from all string/object columns."""
    out = df.copy()
    for col in out.select_dtypes(include=["object", "string"]).columns:
        out[col] = out[col].astype(str).str.strip()
    return out


def clean_fund_master(raw_dir: Path = RAW_DIR, proc_dir: Path = PROC_DIR) -> pd.DataFrame:
    """Clean 01_fund_master.csv and persist to data/processed/."""
    df = pd.read_csv(raw_dir / "01_fund_master.csv")
    df = strip_str_cols(df)
    df["amfi_code"] = df["amfi_code"].astype(str).str.zfill(6)
    df["launch_date"] = pd.to_datetime(df["launch_date"]).dt.strftime("%Y-%m-%d")
    df = df.drop_duplicates(subset=["amfi_code"]).sort_values("amfi_code").reset_index(drop=True)
    assert (df["expense_ratio_pct"] >= 0).all()
    assert (df["min_sip_amount"] > 0).all()
    df.to_csv(proc_dir / "01_fund_master.csv", index=False)
    return df


def clean_nav_history(raw_dir: Path = RAW_DIR, proc_dir: Path = PROC_DIR) -> pd.DataFrame:
    """Clean 02_nav_history.csv: parse dates, sort, forward-fill weekends/holidays, validate NAV > 0."""
    df = pd.read_csv(raw_dir / "02_nav_history.csv")
    df["amfi_code"] = df["amfi_code"].astype(str).str.strip().str.zfill(6)
    df["date"] = pd.to_datetime(df["date"])
    df["nav"] = pd.to_numeric(df["nav"], errors="coerce")
    df = df.dropna(subset=["amfi_code", "date", "nav"])
    df = df[df["nav"] > 0]
    df = df.sort_values(["amfi_code", "date"]).drop_duplicates(subset=["amfi_code", "date"], keep="last")

    full_frames = []
    for code, grp in df.groupby("amfi_code", sort=True):
        idx = pd.date_range(grp["date"].min(), grp["date"].max(), freq="D")
        g = grp.set_index("date").reindex(idx)
        g["is_ffill"] = g["nav"].isna().astype(int)
        g["amfi_code"] = code
        g["nav"] = g["nav"].ffill()
        g = g.reset_index().rename(columns={"index": "date"})
        g["daily_return"] = g["nav"].pct_change().fillna(0.0).round(6)
        full_frames.append(g)

    out = pd.concat(full_frames, ignore_index=True).sort_values(["amfi_code", "date"]).reset_index(drop=True)
    assert (out["nav"] > 0).all(), "Invalid NAV <= 0 detected"
    assert not out.duplicated(subset=["amfi_code", "date"]).any(), "Duplicate (amfi_code, date) detected"
    out["date"] = out["date"].dt.strftime("%Y-%m-%d")
    out = out[["amfi_code", "date", "nav", "daily_return", "is_ffill"]]
    out.to_csv(proc_dir / "02_nav_history.csv", index=False)
    return out


def clean_aum(raw_dir: Path = RAW_DIR, proc_dir: Path = PROC_DIR) -> pd.DataFrame:
    """Clean 03_aum_by_fund_house.csv preserving unit-explicit columns."""
    df = strip_str_cols(pd.read_csv(raw_dir / "03_aum_by_fund_house.csv"))
    df["date"] = pd.to_datetime(df["date"]).dt.strftime("%Y-%m-%d")
    df = df.drop_duplicates(subset=["date", "fund_house"]).sort_values(["date", "fund_house"]).reset_index(drop=True)
    assert (df["aum_lakh_crore"] > 0).all() and (df["aum_crore"] > 0).all()
    df.to_csv(proc_dir / "03_aum_by_fund_house.csv", index=False)
    return df


def clean_sip_inflows(raw_dir: Path = RAW_DIR, proc_dir: Path = PROC_DIR) -> pd.DataFrame:
    """Clean 04_monthly_sip_inflows.csv."""
    df = strip_str_cols(pd.read_csv(raw_dir / "04_monthly_sip_inflows.csv"))
    dt = pd.to_datetime(df["month"], format="%Y-%m")
    df["month"] = dt.dt.strftime("%Y-%m")
    df["month_date"] = dt.dt.strftime("%Y-%m-%d")
    df = df.drop_duplicates(subset=["month"]).sort_values("month").reset_index(drop=True)
    df = df[["month", "month_date", "sip_inflow_crore", "active_sip_accounts_crore", "new_sip_accounts_lakh", "sip_aum_lakh_crore", "yoy_growth_pct"]]
    df.to_csv(proc_dir / "04_monthly_sip_inflows.csv", index=False)
    return df


def clean_category_inflows(raw_dir: Path = RAW_DIR, proc_dir: Path = PROC_DIR) -> pd.DataFrame:
    """Clean 05_category_inflows.csv."""
    df = strip_str_cols(pd.read_csv(raw_dir / "05_category_inflows.csv"))
    dt = pd.to_datetime(df["month"], format="%Y-%m")
    df["month"] = dt.dt.strftime("%Y-%m")
    df["month_date"] = dt.dt.strftime("%Y-%m-%d")
    df = df.drop_duplicates(subset=["month", "category"]).sort_values(["month", "category"]).reset_index(drop=True)
    df = df[["month", "month_date", "category", "net_inflow_crore"]]
    df.to_csv(proc_dir / "05_category_inflows.csv", index=False)
    return df


def clean_industry_folios(raw_dir: Path = RAW_DIR, proc_dir: Path = PROC_DIR) -> pd.DataFrame:
    """Clean 06_industry_folio_count.csv."""
    df = strip_str_cols(pd.read_csv(raw_dir / "06_industry_folio_count.csv"))
    dt = pd.to_datetime(df["month"], format="%Y-%m")
    df["month"] = dt.dt.strftime("%Y-%m")
    df["month_date"] = dt.dt.strftime("%Y-%m-%d")
    df = df.drop_duplicates(subset=["month"]).sort_values("month").reset_index(drop=True)
    df = df[["month", "month_date", "total_folios_crore", "equity_folios_crore", "debt_folios_crore", "hybrid_folios_crore", "others_folios_crore"]]
    df.to_csv(proc_dir / "06_industry_folio_count.csv", index=False)
    return df


def clean_scheme_performance(raw_dir: Path = RAW_DIR, proc_dir: Path = PROC_DIR) -> pd.DataFrame:
    """Clean 07_scheme_performance.csv and attach Sharpe/expense-ratio anomaly flags."""
    df = strip_str_cols(pd.read_csv(raw_dir / "07_scheme_performance.csv"))
    df["amfi_code"] = df["amfi_code"].astype(str).str.zfill(6)
    numeric_cols = [
        "return_1yr_pct", "return_3yr_pct", "return_5yr_pct", "benchmark_3yr_pct",
        "alpha", "beta", "sharpe_ratio", "sortino_ratio", "std_dev_ann_pct",
        "max_drawdown_pct", "aum_crore", "expense_ratio_pct", "morningstar_rating",
    ]
    for c in numeric_cols:
        df[c] = pd.to_numeric(df[c], errors="raise")

    df["is_negative_sharpe"] = (df["sharpe_ratio"] < 0).astype(int)
    df["is_expense_ratio_valid"] = df["expense_ratio_pct"].between(0.1, 2.5).astype(int)

    def _flag(row: pd.Series) -> str:
        flags = []
        if row["is_negative_sharpe"] == 1:
            flags.append("NEGATIVE_SHARPE")
        if row["is_expense_ratio_valid"] == 0:
            flags.append("EXPENSE_OUT_OF_RANGE")
        if row["category"] == "Liquid" and row["sharpe_ratio"] > 4.0:
            flags.append("LIQUID_HIGH_SHARPE_NO_RF")
        if ("Index" in row["category"] or "BeES" in row["scheme_name"]) and row["expense_ratio_pct"] > 0.5:
            flags.append("INDEX_HIGH_EXPENSE")
        return ";".join(flags) if flags else "OK"

    df["anomaly_flag"] = df.apply(_flag, axis=1)
    df = df.drop_duplicates(subset=["amfi_code"]).sort_values("amfi_code").reset_index(drop=True)
    df.to_csv(proc_dir / "07_scheme_performance.csv", index=False)
    return df


def _standardize_tx_type(val: str) -> str:
    s = re.sub(r"[^a-z]", "", str(val).lower())
    if "sip" in s:
        return "SIP"
    if "lump" in s:
        return "Lumpsum"
    if "redemp" in s or "redeem" in s:
        return "Redemption"
    raise ValueError(f"Unknown transaction_type: {val}")


def _standardize_kyc(val: str) -> str:
    s = re.sub(r"[^a-z]", "", str(val).lower())
    if s in {"verified", "valid", "yes", "complete", "completed"}:
        return "Verified"
    if s in {"pending", "incomplete", "no"}:
        return "Pending"
    raise ValueError(f"Unknown kyc_status: {val}")


def clean_investor_transactions(raw_dir: Path = RAW_DIR, proc_dir: Path = PROC_DIR) -> pd.DataFrame:
    """Clean 08_investor_transactions.csv: standardise types, validate amount > 0 & KYC enum."""
    df = strip_str_cols(pd.read_csv(raw_dir / "08_investor_transactions.csv"))
    df["amfi_code"] = df["amfi_code"].astype(str).str.zfill(6)
    df["transaction_date"] = pd.to_datetime(df["transaction_date"], format="mixed").dt.strftime("%Y-%m-%d")
    df["transaction_type"] = df["transaction_type"].apply(_standardize_tx_type)
    df["kyc_status"] = df["kyc_status"].apply(_standardize_kyc)
    df["amount_inr"] = pd.to_numeric(df["amount_inr"], errors="coerce").astype("int64")
    df["annual_income_lakh"] = pd.to_numeric(df["annual_income_lakh"], errors="coerce")
    df = df[df["amount_inr"] > 0].sort_values(["transaction_date", "investor_id", "amfi_code"]).reset_index(drop=True)
    df.insert(0, "tx_id", range(1, len(df) + 1))
    df.to_csv(proc_dir / "08_investor_transactions.csv", index=False)
    return df


def clean_portfolio_holdings(raw_dir: Path = RAW_DIR, proc_dir: Path = PROC_DIR) -> pd.DataFrame:
    """Clean 09_portfolio_holdings.csv."""
    df = strip_str_cols(pd.read_csv(raw_dir / "09_portfolio_holdings.csv"))
    df["amfi_code"] = df["amfi_code"].astype(str).str.zfill(6)
    df["portfolio_date"] = pd.to_datetime(df["portfolio_date"]).dt.strftime("%Y-%m-%d")
    df = df.drop_duplicates(subset=["amfi_code", "stock_symbol", "portfolio_date"]).sort_values(["amfi_code", "weight_pct"], ascending=[True, False]).reset_index(drop=True)
    assert (df["weight_pct"] > 0).all()
    df.to_csv(proc_dir / "09_portfolio_holdings.csv", index=False)
    return df


def clean_benchmark_indices(raw_dir: Path = RAW_DIR, proc_dir: Path = PROC_DIR) -> pd.DataFrame:
    """Clean 10_benchmark_indices.csv."""
    df = strip_str_cols(pd.read_csv(raw_dir / "10_benchmark_indices.csv"))
    df["date"] = pd.to_datetime(df["date"]).dt.strftime("%Y-%m-%d")
    df = df.drop_duplicates(subset=["date", "index_name"]).sort_values(["index_name", "date"]).reset_index(drop=True)
    assert (df["close_value"] > 0).all()
    df.to_csv(proc_dir / "10_benchmark_indices.csv", index=False)
    return df


def build_dim_date() -> pd.DataFrame:
    """Build calendar date dimension covering 2022-01-01 to 2026-05-31."""
    dates = pd.date_range("2022-01-01", "2026-05-31", freq="D")
    return pd.DataFrame({
        "date_key": dates.strftime("%Y-%m-%d"),
        "year": dates.year,
        "quarter": dates.quarter,
        "month": dates.month,
        "month_name": dates.strftime("%b"),
        "month_ym": dates.strftime("%Y-%m"),
        "day": dates.day,
        "day_of_week": dates.day_of_week,
        "day_name": dates.strftime("%A"),
        "is_weekend": (dates.day_of_week >= 5).astype(int),
    })


def load_sqlite(tables: dict[str, pd.DataFrame], db_path: Path = DB_PATH, schema_path: Path = SCHEMA_PATH) -> None:
    """Create star schema from schema.sql and load all cleaned tables via SQLAlchemy."""
    db_path.parent.mkdir(parents=True, exist_ok=True)
    if db_path.exists():
        db_path.unlink()

    with sqlite3.connect(db_path) as conn:
        conn.executescript(schema_path.read_text(encoding="utf-8"))

    engine = create_engine(f"sqlite:///{db_path.as_posix()}")

    @event.listens_for(engine, "connect")
    def _set_fk(dbapi_connection, _record):
        cur = dbapi_connection.cursor()
        cur.execute("PRAGMA foreign_keys=ON;")
        cur.close()

    load_order = [
        "dim_fund", "dim_date", "fact_nav", "fact_transactions",
        "fact_performance", "fact_aum", "fact_sip_inflows",
        "fact_category_inflows", "fact_industry_folios",
        "fact_portfolio_holdings", "fact_benchmark_indices",
    ]
    with engine.begin() as conn:
        for table_name in load_order:
            df = tables[table_name]
            df.to_sql(table_name, conn, if_exists="append", index=False, chunksize=5000)
            db_count = pd.read_sql(f"SELECT COUNT(*) AS cnt FROM {table_name}", conn)["cnt"].iloc[0]
            assert db_count == len(df), f"Row count mismatch on {table_name}: {db_count} != {len(df)}"
            logger.info("Loaded %-24s : %6d rows", table_name, db_count)


def run_etl() -> None:
    """Execute full cleaning and SQLite loading pipeline."""
    PROC_DIR.mkdir(parents=True, exist_ok=True)
    DB_DIR.mkdir(parents=True, exist_ok=True)

    fm = clean_fund_master()
    nav = clean_nav_history()
    aum = clean_aum()
    sip = clean_sip_inflows()
    cat = clean_category_inflows()
    fol = clean_industry_folios()
    perf = clean_scheme_performance()
    txn = clean_investor_transactions()
    hold = clean_portfolio_holdings()
    bench = clean_benchmark_indices()
    dim_date = build_dim_date()

    load_sqlite({
        "dim_fund": fm,
        "dim_date": dim_date,
        "fact_nav": nav.rename(columns={"date": "nav_date"}),
        "fact_transactions": txn,
        "fact_performance": perf,
        "fact_aum": aum.rename(columns={"date": "snapshot_date"}),
        "fact_sip_inflows": sip,
        "fact_category_inflows": cat,
        "fact_industry_folios": fol,
        "fact_portfolio_holdings": hold,
        "fact_benchmark_indices": bench.rename(columns={"date": "index_date"}),
    })
    logger.info("ETL pipeline complete. SQLite DB ready at %s", DB_PATH)


if __name__ == "__main__":
    run_etl()
