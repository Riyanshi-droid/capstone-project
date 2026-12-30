"""Bonus B2: Interactive 4-Page Streamlit Dashboard for Bluestock MF Analytics Platform.

Run locally with:
    streamlit run dashboard/app.py
"""

from pathlib import Path
import sqlite3
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

PROJECT_ROOT = Path(__file__).resolve().parent.parent
PROC_DIR = PROJECT_ROOT / "data" / "processed"
DB_PATH = PROJECT_ROOT / "data" / "db" / "bluestock_mf.db"

st.set_page_config(page_title="Bluestock Mutual Fund Analytics", page_icon="📈", layout="wide")


@st.cache_data
def load_data() -> dict[str, pd.DataFrame]:
    """Load processed datasets (or fall back to SQLite DB where appropriate)."""
    return {
        "fund_master": pd.read_csv(PROC_DIR / "01_fund_master.csv"),
        "nav_history": pd.read_csv(PROC_DIR / "02_nav_history.csv"),
        "aum": pd.read_csv(PROC_DIR / "03_aum_by_fund_house.csv"),
        "sip": pd.read_csv(PROC_DIR / "04_monthly_sip_inflows.csv"),
        "cat_inflows": pd.read_csv(PROC_DIR / "05_category_inflows.csv"),
        "folios": pd.read_csv(PROC_DIR / "06_industry_folio_count.csv"),
        "transactions": pd.read_csv(PROC_DIR / "08_investor_transactions.csv"),
        "holdings": pd.read_csv(PROC_DIR / "09_portfolio_holdings.csv"),
        "benchmark": pd.read_csv(PROC_DIR / "10_benchmark_indices.csv"),
        "scorecard": pd.read_csv(PROC_DIR / "fund_scorecard.csv"),
        "var_cvar": pd.read_csv(PROC_DIR / "var_cvar_report.csv"),
        "monte_carlo": pd.read_csv(PROC_DIR / "monte_carlo_5yr.csv"),
        "markowitz": pd.read_csv(PROC_DIR / "markowitz_frontier.csv"),
    }


data = load_data()
st.sidebar.title("Bluestock MF Analytics")
page = st.sidebar.radio(
    "Dashboard Page",
    [
        "1. Industry Overview",
        "2. Fund Performance & Risk",
        "3. Investor Analytics",
        "4. SIP & Market Trends",
        "5. Quant Lab (Monte Carlo & Markowitz)",
    ],
)

if page == "1. Industry Overview":
    st.title("Page 1 — Industry Overview")
    aum = data["aum"].copy()
    aum["year"] = pd.to_datetime(aum["date"]).dt.year
    years = sorted(aum["year"].unique())
    houses = sorted(aum["fund_house"].unique())

    col_f1, col_f2 = st.columns(2)
    sel_years = col_f1.multiselect("Filter Year", years, default=years)
    sel_houses = col_f2.multiselect("Filter Fund House", houses, default=houses)

    aum_filt = aum[aum["year"].isin(sel_years) & aum["fund_house"].isin(sel_houses)]
    latest_sip = data["sip"].iloc[-1]
    latest_fol = data["folios"].iloc[-1]

    k1, k2, k3, k4 = st.columns(4)
    k1.metric("Industry AUM (Dec 2025)", "₹81.0L Cr", "AMFI Benchmark")
    k2.metric(f"SIP Inflow ({latest_sip['month']})", f"₹{int(latest_sip['sip_inflow_crore']):,} Cr", f"{latest_sip['yoy_growth_pct']:.1f}% YoY")
    k3.metric(f"Total Folios ({latest_fol['month']})", f"{latest_fol['total_folios_crore']:.2f} Cr")
    k4.metric("Tracked Schemes", f"{len(data['fund_master'])}", "10 Top AMCs")

    tot_aum_trend = aum_filt.groupby("date", as_index=False)["aum_lakh_crore"].sum()
    c1, c2 = st.columns(2)
    c1.plotly_chart(px.line(tot_aum_trend, x="date", y="aum_lakh_crore", markers=True, title="Aggregate Sampled AMC AUM Trend (₹ Lakh Crore)"), use_container_width=True)
    latest_yr = aum_filt.sort_values("date").groupby("fund_house", as_index=False).last().sort_values("aum_lakh_crore", ascending=False)
    c2.plotly_chart(px.bar(latest_yr, x="fund_house", y="aum_lakh_crore", title="Latest AUM by Fund House (₹ Lakh Crore)"), use_container_width=True)

elif page == "2. Fund Performance & Risk":
    st.title("Page 2 — Fund Performance & Scorecard")
    sc = data["scorecard"].copy()
    sc["amfi_code"] = sc["amfi_code"].astype(str).str.zfill(6)

    f1, f2, f3 = st.columns(3)
    sel_house = f1.multiselect("Fund House", sorted(sc["fund_house"].unique()), default=sorted(sc["fund_house"].unique()))
    sel_sub = f2.multiselect("Sub-Category", sorted(sc["sub_category"].unique()), default=sorted(sc["sub_category"].unique()))
    sel_plan = f3.multiselect("Plan", sorted(sc["plan"].unique()), default=sorted(sc["plan"].unique()))

    filt = sc[sc["fund_house"].isin(sel_house) & sc["sub_category"].isin(sel_sub) & sc["plan"].isin(sel_plan)]
    c1, c2 = st.columns(2)
    fig_scatter = px.scatter(
        filt, x="ann_volatility_pct", y="cagr_3yr_pct", size="composite_score", color="sub_category",
        hover_name="scheme_name", title="3-Year CAGR (%) vs. Annualized Volatility (%)",
    )
    c1.plotly_chart(fig_scatter, use_container_width=True)

    scheme_choice = c2.selectbox("Compare Fund vs. NIFTY 100", filt["scheme_name"].tolist() if len(filt) else sc["scheme_name"].tolist())
    chosen_code = sc.loc[sc["scheme_name"] == scheme_choice, "amfi_code"].iloc[0]
    nav_td = data["nav_history"]
    nav_td = nav_td[(nav_td["is_ffill"] == 0) & (nav_td["amfi_code"].astype(str).str.zfill(6) == chosen_code)].sort_values("date")
    n100 = data["benchmark"][data["benchmark"]["index_name"] == "NIFTY100"].sort_values("date")
    comp = pd.DataFrame({
        "date": nav_td["date"].values,
        scheme_choice: nav_td["nav"].values / nav_td["nav"].iloc[0] * 100,
        "NIFTY 100": n100["close_value"].values / n100["close_value"].iloc[0] * 100,
    })
    c2.plotly_chart(px.line(comp, x="date", y=[scheme_choice, "NIFTY 100"], title="Base-100 Growth vs. NIFTY 100"), use_container_width=True)
    st.dataframe(filt[["overall_rank", "amfi_code", "scheme_name", "sub_category", "plan", "cagr_1yr_pct", "cagr_3yr_pct", "sharpe_ratio", "alpha_pct", "max_drawdown_pct", "composite_score"]], use_container_width=True)

elif page == "3. Investor Analytics":
    st.title("Page 3 — Investor Behaviour & Demographics")
    txn = data["transactions"].copy()
    f1, f2, f3 = st.columns(3)
    sel_states = f1.multiselect("State", sorted(txn["state"].unique()), default=sorted(txn["state"].unique()))
    sel_age = f2.multiselect("Age Group", sorted(txn["age_group"].unique()), default=sorted(txn["age_group"].unique()))
    sel_tier = f3.multiselect("City Tier", sorted(txn["city_tier"].unique()), default=sorted(txn["city_tier"].unique()))

    tf = txn[txn["state"].isin(sel_states) & txn["age_group"].isin(sel_age) & txn["city_tier"].isin(sel_tier)]
    c1, c2 = st.columns(2)
    by_state = tf.groupby("state", as_index=False)["amount_inr"].sum().sort_values("amount_inr", ascending=True)
    c1.plotly_chart(px.bar(by_state, x="amount_inr", y="state", orientation="h", title="Transaction Amount by State (INR)"), use_container_width=True)
    by_type = tf.groupby("transaction_type", as_index=False)["amount_inr"].sum()
    c2.plotly_chart(px.pie(by_type, names="transaction_type", values="amount_inr", hole=0.45, title="Transaction Mix (SIP vs. Lumpsum vs. Redemption)"), use_container_width=True)

    c3, c4 = st.columns(2)
    sip_age = tf[tf["transaction_type"] == "SIP"].groupby("age_group", as_index=False)["amount_inr"].mean()
    c3.plotly_chart(px.bar(sip_age, x="age_group", y="amount_inr", title="Average SIP Ticket Size by Age Group (INR)"), use_container_width=True)
    tf["month"] = tf["transaction_date"].str.slice(0, 7)
    vol_mo = tf.groupby("month", as_index=False)["amount_inr"].sum()
    c4.plotly_chart(px.line(vol_mo, x="month", y="amount_inr", markers=True, title="Monthly Transaction Volume (INR)"), use_container_width=True)

elif page == "4. SIP & Market Trends":
    st.title("Page 4 — SIP & Category Inflow Trends")
    sip = data["sip"].copy()
    cat = data["cat_inflows"].copy()
    f1, f2 = st.columns(2)
    sel_yr = f1.multiselect("SIP Year", sorted(sip["month"].str.slice(0, 4).unique()), default=sorted(sip["month"].str.slice(0, 4).unique()))
    sel_cats = f2.multiselect("Category", sorted(cat["category"].unique()), default=sorted(cat["category"].unique()))

    sf = sip[sip["month"].str.slice(0, 4).isin(sel_yr)]
    cf = cat[cat["category"].isin(sel_cats)]

    c1, c2 = st.columns(2)
    c1.plotly_chart(px.bar(sf, x="month", y="sip_inflow_crore", title="Monthly SIP Inflows (₹ Crore)"), use_container_width=True)
    cat_tot = cf.groupby("category", as_index=False)["net_inflow_crore"].sum().sort_values("net_inflow_crore", ascending=False).head(8)
    c2.plotly_chart(px.bar(cat_tot, x="category", y="net_inflow_crore", title="Top Categories by Net Inflow FY25 (₹ Crore)"), use_container_width=True)

    piv = cf.pivot(index="category", columns="month", values="net_inflow_crore")
    st.plotly_chart(px.imshow(piv, aspect="auto", color_continuous_scale="YlGnBu", title="Category Inflows Heatmap (₹ Crore)"), use_container_width=True)

else:
    st.title("Page 5 — Bonus Quant Lab (Monte Carlo & Markowitz)")
    st.subheader("5-Year Monte Carlo Simulation (1,000 Paths)")
    st.dataframe(data["monte_carlo"], use_container_width=True)
    st.subheader("Markowitz Efficient Frontier — Optimal Portfolios")
    st.dataframe(data["markowitz"], use_container_width=True)
