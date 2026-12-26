"""Simple risk-based mutual fund recommendation module."""

from pathlib import Path
import pandas as pd

DEFAULT_PROC_DIR = Path(__file__).resolve().parent.parent / "data" / "processed"


def recommend_funds(
    risk_appetite: str,
    top_n: int = 3,
    proc_dir: Path | str = DEFAULT_PROC_DIR,
) -> pd.DataFrame:
    """Return top N funds ranked by Sharpe ratio within the matching risk_grade.

    Parameters
    ----------
    risk_appetite : str
        Target investor risk profile ('Low', 'Moderate', 'High', 'Moderately High', 'Very High').
    top_n : int
        Number of funds to recommend (default 3).
    proc_dir : Path | str
        Directory containing processed CSV datasets.
    """
    proc_path = Path(proc_dir)
    perf = pd.read_csv(proc_path / "07_scheme_performance.csv")
    sharpe = pd.read_csv(proc_path / "sharpe_values.csv")
    cagr = pd.read_csv(proc_path / "cagr_report.csv")

    perf["amfi_code"] = perf["amfi_code"].astype(str).str.zfill(6)
    sharpe["amfi_code"] = sharpe["amfi_code"].astype(str).str.zfill(6)
    cagr["amfi_code"] = cagr["amfi_code"].astype(str).str.zfill(6)

    merged = (
        perf[["amfi_code", "scheme_name", "fund_house", "category", "plan", "expense_ratio_pct", "aum_crore", "risk_grade"]]
        .merge(sharpe[["amfi_code", "ann_return_pct", "ann_volatility_pct", "sharpe_ratio"]], on="amfi_code")
        .merge(cagr[["amfi_code", "cagr_3yr_pct"]], on="amfi_code")
    )

    target = risk_appetite.strip().lower()
    valid_grades = {g.lower(): g for g in merged["risk_grade"].unique()}
    if target not in valid_grades:
        raise ValueError(f"Unsupported risk_appetite '{risk_appetite}'. Choose from: {sorted(valid_grades.values())}")

    canonical = valid_grades[target]
    filtered = merged[merged["risk_grade"] == canonical].sort_values("sharpe_ratio", ascending=False).head(top_n).copy()
    filtered.insert(0, "rec_rank", range(1, len(filtered) + 1))
    return filtered.reset_index(drop=True)


if __name__ == "__main__":
    for level in ["Low", "Moderate", "High"]:
        print(f"\n=== Top 3 Recommended Funds for Risk Appetite: {level} ===")
        recs = recommend_funds(level, top_n=3)
        print(recs[["rec_rank", "amfi_code", "scheme_name", "category", "plan", "cagr_3yr_pct", "sharpe_ratio", "expense_ratio_pct", "risk_grade"]].to_string(index=False))
