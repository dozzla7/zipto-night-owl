"""
Zippto Night Owl — Executive Analytics Dashboard
Covers M1 (Data Quality), M2 (Unit Economics), M3 (12 Questions),
M4 (Experiment & Novelty), M5 (Interactive KPIs & Drill-Down),
and Bonus (Daytime Halo, 4-Week Forecast, Ask-the-Data SQL Chat).
"""
import json
from pathlib import Path
import numpy as np
import pandas as pd
import altair as alt
import streamlit as st

from src.nl_sql_chat import (
    STARTER_QUESTIONS,
    build_analytics_sqlite_conn,
    generate_sql_and_answer,
)

PROC_DIR = Path("data/processed")
SQL_PATH = Path("sql/12_questions.sql")

st.set_page_config(
    page_title="Zippto Night Owl · Unit Economics & Experiment Readout",
    page_icon="🦉",
    layout="wide",
    initial_sidebar_state="expanded",
)

st.markdown(
    """
    <style>
    .block-container { padding-top: 1.4rem; padding-bottom: 2rem; }
    div[data-testid="stMetric"] {
        border: 1px solid rgba(128, 128, 128, 0.22);
        border-radius: 10px;
        padding: 12px 14px;
        background: rgba(128, 128, 128, 0.04);
    }
    .verdict-box {
        border-left: 4px solid #0f766e;
        padding: 0.75rem 1rem;
        border-radius: 6px;
        background: rgba(15, 118, 110, 0.08);
        margin-bottom: 1rem;
    }
    </style>
    """,
    unsafe_allow_html=True,
)


@st.cache_data
def load_core_data():
    orders = pd.read_parquet(PROC_DIR / "orders_delivered.parquet")
    store_nights = pd.read_parquet(PROC_DIR / "store_nights.parquet")
    forecast = pd.read_parquet(PROC_DIR / "night_demand_forecast.parquet")
    with open(PROC_DIR / "dq_audit.json") as f:
        dq_audit = json.load(f)
    with open(PROC_DIR / "q1_12_answers.json") as f:
        q1_12 = json.load(f)
    with open(PROC_DIR / "unit_economics.json") as f:
        ue = json.load(f)
    with open(PROC_DIR / "experiment_readout.json") as f:
        exp_out = json.load(f)
    with open(PROC_DIR / "bonus_and_robustness.json") as f:
        bonus = json.load(f)
    return orders, store_nights, forecast, dq_audit, q1_12, ue, exp_out, bonus


@st.cache_resource
def get_sqlite_conn():
    return build_analytics_sqlite_conn()


orders_df, store_nights_df, forecast_df, dq_audit, q1_12, ue, exp_out, bonus = load_core_data()

# --- Sidebar Global Filters (M5) ---
st.sidebar.title("🦉 Night Owl Filters")

period_opt = st.sidebar.radio(
    "Period",
    ["Since Launch (Weeks 9-16)", "All 16 Weeks", "Pre-Launch (Weeks 1-8)"],
    index=0,
)

all_cities = sorted(orders_df["city"].unique())
sel_cities = st.sidebar.multiselect("City", all_cities, default=all_cities)

hour_band_order = [
    "00-04 Night (₹58)",
    "06-12 Morning (₹34)",
    "12-17 Afternoon (₹34)",
    "17-22 Evening (₹34)",
    "22-00 Late Eve (₹42)",
]
sel_hour_bands = st.sidebar.multiselect("Hour Band", hour_band_order, default=hour_band_order)

day_night_opt = st.sidebar.radio("Day / Night", ["All", "Night (00-04 IST)", "Day (06-23 IST)"], index=0)

min_wk, max_wk = 1, 16
if period_opt == "Since Launch (Weeks 9-16)":
    default_wks = (9, 16)
elif period_opt == "Pre-Launch (Weeks 1-8)":
    default_wks = (1, 8)
else:
    default_wks = (1, 16)
sel_weeks = st.sidebar.slider("Week Range", min_wk, max_wk, default_wks)

all_exp = ["control", "free_delivery"]
sel_exp = st.sidebar.multiselect("Experiment Group", all_exp, default=all_exp)

margin_basis = st.sidebar.selectbox(
    "Margin Basis",
    [
        "Cost Sheet Standard (22% of GMV-Disc + Fee)",
        "Refund-Adjusted (22% of Net GMV-Disc + Fee)",
        "Conservative (100% Refund Hit)",
    ],
    index=0,
)

st.sidebar.divider()
st.sidebar.caption(
    "Cleaned data: **316,981** delivered orders across 16 weeks "
    "(**173,726** since launch; **29,343** night / **144,383** day)."
)

# Apply filters
mask = (
    orders_df["city"].isin(sel_cities)
    & orders_df["hour_band"].isin(sel_hour_bands)
    & orders_df["week_num"].between(sel_weeks[0], sel_weeks[1])
    & orders_df["experiment_group"].isin(sel_exp)
)
if day_night_opt == "Night (00-04 IST)":
    mask = mask & orders_df["is_night"]
elif day_night_opt == "Day (06-23 IST)":
    mask = mask & (~orders_df["is_night"])

filtered = orders_df[mask].copy()

if margin_basis.startswith("Cost Sheet"):
    filtered["active_cm"] = filtered["cm_full"]
    filtered["active_var_cm"] = filtered["cm_variable"]
elif margin_basis.startswith("Refund-Adjusted"):
    filtered["active_cm"] = filtered["cm_full_adj_refund22"]
    filtered["active_var_cm"] = filtered["net_revenue_after_refund_margin"] - filtered["rider_cost_per_order"] - filtered["packaging_cost"]
else:
    filtered["active_cm"] = filtered["cm_full"] - filtered["refund_amount"]
    filtered["active_var_cm"] = filtered["cm_variable"] - filtered["refund_amount"]

# Header
st.title("Zippto Night Owl: Profitability & Experiment Readout")
st.markdown(
    """
    <div class="verdict-box">
    <b>Executive Verdict:</b> Late-night delivery (00:00–04:00 IST) is currently <b>margin-negative (-₹21.52/order; -₹6.32L over 8 weeks)</b>,
    but <b>Variable CM is positive (+₹48.71/order)</b>. Two structural levers explain 100% of the loss:
    (1) <b>Free delivery</b> burns ₹5.19L (82% of losses) while its +14.85% lift decays to <b>-0.03% by Week 8 (p=0.994)</b> with zero daytime halo (p=0.28);
    (2) <b>Gurugram & Hyderabad</b> sit at half break-even density (~23 vs ~47 orders/store-night).
    <b>Recommendation:</b> End blanket free delivery immediately, keep Bengaluru & Mumbai open with ₹25 delivery fee (already profitable in Control!), and consolidate or pause Gurugram/Hyderabad night stores.
    </div>
    """,
    unsafe_allow_html=True,
)

tabs = st.tabs([
    "1 · Overview & Drill-Down",
    "2 · Unit Economics & Simulator",
    "3 · Experiment & Novelty",
    "4 · Data Quality & 12 Qs",
    "5 · Bonus: Halo & 4W Forecast",
    "6 · Bonus: Ask the Data",
])

# ==============================================================================
# TAB 1: EXECUTIVE OVERVIEW & DRILL-DOWN (M5)
# ==============================================================================
with tabs[0]:
    if len(filtered) == 0:
        st.warning("No orders match the selected filters. Widen your sidebar selection.")
    else:
        n_orders = len(filtered)
        net_gmv = filtered["net_gmv"].sum()
        aov = filtered["gmv"].mean()
        cm_per_order = filtered["active_cm"].mean()
        total_cm = filtered["active_cm"].sum()
        cust_counts = filtered.groupby("customer_id").size()
        repeat_rate = 100.0 * (cust_counts >= 2).mean()
        ontime_pct = 100.0 * filtered["on_time"].mean()

        c1, c2, c3, c4, c5, c6 = st.columns(6)
        c1.metric("Delivered Orders", f"{n_orders:,}")
        c2.metric("Net GMV", f"₹{net_gmv/1e6:.2f}M", f"Gross ₹{filtered['gmv'].sum()/1e6:.2f}M")
        c3.metric("AOV (GMV)", f"₹{aov:,.2f}")
        c4.metric("Margin / Order", f"₹{cm_per_order:,.2f}", f"Total ₹{total_cm/1e5:+.2f}L")
        c5.metric("Repeat Rate (2+)", f"{repeat_rate:.1f}%", f"{len(cust_counts):,} users")
        c6.metric("On-Time %", f"{ontime_pct:.1f}%")

        col_l, col_r = st.columns(2)
        with col_l:
            st.subheader("Weekly Orders: Night vs. Day")
            wk_agg = (
                filtered.groupby(["week_num", "day_night"], as_index=False)
                .agg(orders=("order_id", "count"), cm_per_order=("active_cm", "mean"))
            )
            ch_wk = (
                alt.Chart(wk_agg)
                .mark_line(point=True)
                .encode(
                    x=alt.X("week_num:O", title="Week (1–8 Pre-Launch, 9–16 Post-Launch)"),
                    y=alt.Y("orders:Q", title="Delivered Orders"),
                    color=alt.Color("day_night:N", title="Window", scale=alt.Scale(domain=["Night", "Day"], range=["#7c3aed", "#0284c7"])),
                    tooltip=["week_num", "day_night", "orders", alt.Tooltip("cm_per_order:Q", format=".2f")],
                )
                .properties(height=310)
            )
            st.altair_chart(ch_wk, use_container_width=True)

        with col_r:
            st.subheader("Contribution Margin / Order by City & Window")
            city_agg = (
                filtered.groupby(["city", "day_night"], as_index=False)
                .agg(
                    orders=("order_id", "count"),
                    cm_per_order=("active_cm", "mean"),
                    total_cm=("active_cm", "sum"),
                )
            )
            ch_city = (
                alt.Chart(city_agg)
                .mark_bar()
                .encode(
                    x=alt.X("city:N", title="City"),
                    y=alt.Y("cm_per_order:Q", title="Contribution Margin / Order (₹)"),
                    color=alt.Color("day_night:N", title="Window", scale=alt.Scale(domain=["Night", "Day"], range=["#7c3aed", "#0284c7"])),
                    xOffset="day_night:N",
                    tooltip=["city", "day_night", "orders", alt.Tooltip("cm_per_order:Q", format=".2f"), alt.Tooltip("total_cm:Q", format=",.0f")],
                )
                .properties(height=310)
            )
            st.altair_chart(ch_city, use_container_width=True)

        st.subheader("Interactive Drill-Down")
        drill_level = st.radio(
            "Group drill-down by:",
            ["City × Day/Night", "City × Store (Night & Day)", "Store-Level (Night Only)", "Hour Band"],
            horizontal=True,
        )
        if drill_level == "City × Day/Night":
            gcols = ["city", "day_night"]
        elif drill_level == "City × Store (Night & Day)":
            gcols = ["city", "store_id", "day_night"]
        elif drill_level == "Store-Level (Night Only)":
            gcols = ["city", "store_id"]
        else:
            gcols = ["hour_band"]

        src_drill = filtered[filtered["is_night"]] if drill_level == "Store-Level (Night Only)" else filtered
        if len(src_drill) == 0:
            st.info("No matching orders for this drill-down level under current filters.")
        else:
            rep_tbl = (
                src_drill.groupby(gcols + ["customer_id"])
                .size()
                .reset_index(name="n")
                .assign(is_rep=lambda d: d["n"] >= 2)
                .groupby(gcols, as_index=False)["is_rep"]
                .mean()
                .rename(columns={"is_rep": "repeat_rate"})
            )
            drill_df = (
                src_drill.groupby(gcols, as_index=False)
                .agg(
                    orders=("order_id", "count"),
                    net_gmv=("net_gmv", "sum"),
                    aov=("gmv", "mean"),
                    on_time_pct=("on_time", lambda s: 100.0 * s.mean()),
                    refund_pct=("refund_amount", lambda s: 0.0),  # placeholder fixed below
                    var_cm_ord=("active_var_cm", "mean"),
                    store_cost_ord=("night_store_cost_allocated", "mean"),
                    full_cm_ord=("active_cm", "mean"),
                    total_cm=("active_cm", "sum"),
                )
            )
            ref_sum = src_drill.groupby(gcols, as_index=False).agg(r=("refund_amount", "sum"), g=("gmv", "sum"))
            drill_df["refund_pct"] = 100.0 * ref_sum["r"] / ref_sum["g"]
            drill_df = drill_df.merge(rep_tbl, on=gcols, how="left")
            drill_df["repeat_rate_pct"] = 100.0 * drill_df["repeat_rate"]
            drill_df = drill_df.drop(columns=["repeat_rate"])
            st.dataframe(
                drill_df.style.format({
                    "orders": "{:,}",
                    "net_gmv": "₹{:,.0f}",
                    "aov": "₹{:.2f}",
                    "on_time_pct": "{:.1f}%",
                    "refund_pct": "{:.2f}%",
                    "repeat_rate_pct": "{:.1f}%",
                    "var_cm_ord": "₹{:.2f}",
                    "store_cost_ord": "₹{:.2f}",
                    "full_cm_ord": "₹{:.2f}",
                    "total_cm": "₹{:,.0f}",
                }),
                use_container_width=True,
                hide_index=True,
            )

# ==============================================================================
# TAB 2: UNIT ECONOMICS & WHAT-IF SIMULATOR (M2)
# ==============================================================================
with tabs[1]:
    st.subheader("M2 · Post-Launch Margin Build-Up: Night vs. Day")
    n_ue = ue["overall"]["Night"]
    d_ue = ue["overall"]["Day"]

    wf_rows = [
        {"Component": "1. Gross Goods Margin (22% of GMV-Disc)", "Night": n_ue["gross_margin_22pct_per_order"], "Day": d_ue["gross_margin_22pct_per_order"]},
        {"Component": "2. + Delivery Fee", "Night": n_ue["delivery_fee_per_order"], "Day": d_ue["delivery_fee_per_order"]},
        {"Component": "3. = Net Revenue", "Night": n_ue["net_revenue_per_order"], "Day": d_ue["net_revenue_per_order"]},
        {"Component": "4. - Rider Pay", "Night": -n_ue["rider_cost_per_order"], "Day": -d_ue["rider_cost_per_order"]},
        {"Component": "5. - Packaging (₹7)", "Night": -n_ue["packaging_cost_per_order"], "Day": -d_ue["packaging_cost_per_order"]},
        {"Component": "6. = Variable CM / Order", "Night": n_ue["variable_cm_per_order"], "Day": d_ue["variable_cm_per_order"]},
        {"Component": "7. - Night Store Fixed Cost", "Night": -n_ue["night_store_cost_per_order"], "Day": 0.0},
        {"Component": "8. = Full Contribution Margin", "Night": n_ue["full_cm_per_order"], "Day": d_ue["full_cm_per_order"]},
    ]
    wf_df = pd.DataFrame(wf_rows)

    col_w1, col_w2 = st.columns([1.2, 1])
    with col_w1:
        wf_long = wf_df.melt(id_vars="Component", var_name="Window", value_name="INR_per_Order")
        ch_wf = (
            alt.Chart(wf_long)
            .mark_bar()
            .encode(
                y=alt.Y("Component:N", sort=None, title=""),
                x=alt.X("INR_per_Order:Q", title="₹ per Delivered Order"),
                color=alt.Color("Window:N", scale=alt.Scale(domain=["Night", "Day"], range=["#7c3aed", "#0284c7"])),
                yOffset="Window:N",
                tooltip=["Component", "Window", alt.Tooltip("INR_per_Order:Q", format=".2f")],
            )
            .properties(height=360)
        )
        st.altair_chart(ch_wf, use_container_width=True)
    with col_w2:
        st.dataframe(
            wf_df.style.format({"Night": "₹{:.2f}", "Day": "₹{:.2f}"}),
            use_container_width=True,
            hide_index=True,
        )
        st.info(
            f"**Refund sensitivity on Night Full CM/order:**\n"
            f"- Cost-sheet basis (no refund hit): **₹{n_ue['full_cm_per_order']:.2f}**\n"
            f"- 22% refund margin loss: **₹{n_ue['full_cm_adj22_per_order']:.2f}**\n"
            f"- Conservative 100% refund hit: **₹{n_ue['full_cm_adj100_per_order']:.2f}**"
        )

    st.subheader("Hour Band & City Break-Even Analysis")
    hb_rows = [{"Hour Band": k, **v} for k, v in ue["by_hour_band"].items()]
    hb_df = pd.DataFrame(hb_rows).sort_values("Hour Band")
    st.dataframe(
        hb_df[[
            "Hour Band", "orders", "gmv_per_order", "net_revenue_per_order",
            "rider_cost_per_order", "variable_cm_per_order", "night_store_cost_per_order",
            "full_cm_per_order", "total_full_cm_inr", "on_time_pct",
        ]].style.format({
            "orders": "{:,}",
            "gmv_per_order": "₹{:.2f}",
            "net_revenue_per_order": "₹{:.2f}",
            "rider_cost_per_order": "₹{:.2f}",
            "variable_cm_per_order": "₹{:.2f}",
            "night_store_cost_per_order": "₹{:.2f}",
            "full_cm_per_order": "₹{:.2f}",
            "total_full_cm_inr": "₹{:,.0f}",
            "on_time_pct": "{:.1f}%",
        }),
        use_container_width=True,
        hide_index=True,
    )

    st.subheader("Interactive Night Owl Profitability Simulator (8-Week Run Rate)")
    s1, s2, s3 = st.columns(3)
    sim_fee = s1.slider("Night Delivery Fee (₹)", 0, 40, 25, step=5)
    sim_store_cost = s2.slider("Night Store Cost / Night (₹)", 1200, 3000, 2300, step=100)
    sim_gur_hyd_stores = s3.slider("Night Stores Open in Gurugram & Hyderabad (each)", 0, 4, 0, step=1)

    post_night = orders_df[orders_df["since_launch"] & orders_df["is_night"]].copy()
    sim_rows = []
    for city in ["Bengaluru", "Mumbai", "Gurugram", "Hyderabad"]:
        sub = post_night[post_night["city"] == city]
        n_stores = 4 if city in ["Bengaluru", "Mumbai"] else sim_gur_hyd_stores
        if n_stores == 0:
            sim_rows.append({"City": city, "Open Stores": 0, "Orders (8w)": 0, "Var CM/Ord": 0.0, "Full CM/Ord": 0.0, "8-Week Profit/Loss": 0.0})
            continue
        # Assume if stores reduced from 4 to k, hub consolidation captures ~min(1.0, k/4 * 1.4) of city demand, or linear retention
        demand_capture = 1.0 if n_stores == 4 else min(1.0, 0.45 * n_stores)
        # Paid fee vs ₹0 volume adjustment using experiment elasticity (+14.85% at ₹0 -> -12.9% if moving from 50% free to 0% free)
        # Actual control rate is baseline when fee = 25; interpolate linearly for intuition
        ctrl_share = (sub["experiment_group"] == "control").mean()
        avg_actual_fee = sub["delivery_fee"].mean()
        fee_delta = sim_fee - avg_actual_fee
        # Experiment showed ₹25 fee reduction gave +14.85% orders -> ~ -0.52% orders per ₹1 fee increase
        vol_mult = max(0.5, 1.0 - 0.0052 * fee_delta)
        sim_orders = int(round(len(sub) * demand_capture * vol_mult))
        base_goods_margin = (0.22 * (sub["gmv"] - sub["discount"])).mean()
        var_cm_ord = base_goods_margin + sim_fee - 58.0 - 7.0
        fixed_total = n_stores * 56 * sim_store_cost
        total_profit = sim_orders * var_cm_ord - fixed_total
        sim_rows.append({
            "City": city,
            "Open Stores": n_stores,
            "Orders (8w)": sim_orders,
            "Var CM/Ord": var_cm_ord,
            "Full CM/Ord": total_profit / max(1, sim_orders),
            "8-Week Profit/Loss": total_profit,
        })
    sim_df = pd.DataFrame(sim_rows)
    st.metric("Simulated 8-Week Night Owl Net P&L", f"₹{sim_df['8-Week Profit/Loss'].sum():,.0f}")
    st.dataframe(
        sim_df.style.format({
            "Orders (8w)": "{:,}",
            "Var CM/Ord": "₹{:.2f}",
            "Full CM/Ord": "₹{:.2f}",
            "8-Week Profit/Loss": "₹{:,.0f}",
        }),
        use_container_width=True,
        hide_index=True,
    )

# ==============================================================================
# TAB 3: EXPERIMENT READOUT & NOVELTY (M4)
# ==============================================================================
with tabs[2]:
    st.subheader("M4 · Free-Delivery Experiment Readout (42,000 Assigned Users)")
    rand = exp_out["randomization"]
    r1, r2, r3, r4 = st.columns(4)
    r1.metric("Free Delivery Users", f"{rand['n_free_delivery']:,}", f"{rand['share_free_delivery_pct']:.2f}%")
    r2.metric("Control Users", f"{rand['n_control']:,}", f"{100-rand['share_free_delivery_pct']:.2f}%")
    r3.metric("SRM Check (p-value)", f"{rand['srm_p_value']:.4f}", "Pass (50/50 balanced)")
    r4.metric("City Split (Chi2 p)", f"{rand['city_p_value']:.4f}", "Pass (balanced)")

    st.markdown("**Pre-Launch Covariate Balance & CUPED Robustness**")
    bal_rows = []
    for k, v in rand["balance_metrics"].items():
        bal_rows.append({"Metric (Pre-Launch)": k, "Control": v["control_mean"], "Free Delivery": v["treatment_mean"], "p-value": v["p_value"], "SMD": v["smd"]})
    st.dataframe(
        pd.DataFrame(bal_rows).style.format({"Control": "{:.4f}", "Free Delivery": "{:.4f}", "p-value": "{:.4f}", "SMD": "{:+.4f}"}),
        use_container_width=True,
        hide_index=True,
    )

    st.markdown("**Post-Launch Intent-to-Treat (ITT) Effects per Assigned User**")
    itt = exp_out["itt_metrics"]
    itt_rows = []
    labels = {
        "night_converted": "Night Conversion Rate",
        "night_repeat_2plus": "2+ Night Orders Rate (All Users)",
        "night_orders": "Night Orders / User (Q12)",
        "night_gmv": "Night GMV / User (₹)",
        "night_net_rev": "Night Net Revenue / User (₹)",
        "night_var_cm": "Night Variable CM / User (₹)",
        "night_full_cm": "Night Full CM / User (₹)",
        "day_orders": "Day Orders / User (Halo Check)",
        "total_cm_post": "Total Post-Launch CM / User (₹)",
    }
    for k, label in labels.items():
        v = itt[k]
        itt_rows.append({
            "Metric": label,
            "Control": v["control_mean"],
            "Free Delivery": v["treatment_mean"],
            "Abs Diff": v["abs_diff"],
            "95% CI Low": v["ci_95_low"],
            "95% CI High": v["ci_95_high"],
            "% Lift": "n/a (neg base)" if v["control_mean"] < 0 else f"{v['rel_lift_pct']:+.2f}%",
            "p-value": v["p_value"],
        })
    st.dataframe(
        pd.DataFrame(itt_rows).style.format({
            "Control": "{:.4f}",
            "Free Delivery": "{:.4f}",
            "Abs Diff": "{:+.4f}",
            "95% CI Low": "{:+.4f}",
            "95% CI High": "{:+.4f}",
            "p-value": "{:.3e}",
        }),
        use_container_width=True,
        hide_index=True,
    )

    col_n1, col_n2 = st.columns([1.3, 1])
    with col_n1:
        st.subheader("Weekly Novelty Decay (Post-Launch Weeks 1–8)")
        wk_nov = pd.DataFrame(exp_out["weekly_novelty"]["rows"])
        wk_nov["ci_low_pct"] = 100.0 * wk_nov["orders_ci_low"] / wk_nov["control_orders_per_user"]
        wk_nov["ci_high_pct"] = 100.0 * wk_nov["orders_ci_high"] / wk_nov["control_orders_per_user"]
        base_nov = alt.Chart(wk_nov).encode(x=alt.X("post_week:O", title="Post-Launch Week (1 = Wk 9, 8 = Wk 16)"))
        band = base_nov.mark_area(opacity=0.22, color="#7c3aed").encode(y="ci_low_pct:Q", y2="ci_high_pct:Q")
        line = base_nov.mark_line(point=True, color="#7c3aed", strokeWidth=2.5).encode(
            y=alt.Y("orders_lift_pct:Q", title="Night Orders Lift vs Control (%)"),
            tooltip=["post_week", alt.Tooltip("orders_lift_pct:Q", format=".2f"), alt.Tooltip("orders_p_value:Q", format=".4f")],
        )
        zero_rule = alt.Chart(pd.DataFrame({"y": [0]})).mark_rule(strokeDash=[4, 4], color="#dc2626").encode(y="y:Q")
        st.altair_chart((band + line + zero_rule).properties(height=320), use_container_width=True)
        st.caption(
            f"Linear trend: **{exp_out['weekly_novelty']['lift_slope_pct_per_week']:.2f}% / week** "
            f"(R² = {exp_out['weekly_novelty']['lift_r2']:.3f}, p = {exp_out['weekly_novelty']['lift_trend_p_value']:.4f}). "
            f"Lift hits **-0.03% (p=0.994)** by Week 8."
        )

    with col_n2:
        st.subheader("City Subgroup Full CM / User")
        c_rows = []
        for city, d in exp_out["city_subgroups"].items():
            c_rows.append({"City": city, "Group": "Control (₹25 Fee)", "Full CM/User": d["night_full_cm"]["control_mean"]})
            c_rows.append({"City": city, "Group": "Free Delivery (₹0)", "Full CM/User": d["night_full_cm"]["treatment_mean"]})
        ch_cs = (
            alt.Chart(pd.DataFrame(c_rows))
            .mark_bar()
            .encode(
                x="City:N",
                y=alt.Y("Full CM/User:Q", title="Night Full CM / Assigned User (₹)"),
                color=alt.Color("Group:N", scale=alt.Scale(domain=["Control (₹25 Fee)", "Free Delivery (₹0)"], range=["#0f766e", "#dc2626"])),
                xOffset="Group:N",
                tooltip=["City", "Group", alt.Tooltip("Full CM/User:Q", format=".2f")],
            )
            .properties(height=320)
        )
        st.altair_chart(ch_cs, use_container_width=True)

# ==============================================================================
# TAB 4: DATA QUALITY & THE 12 QUESTIONS (M1 & M3)
# ==============================================================================
with tabs[3]:
    st.subheader("M1 · Data Quality Audit & Reconciliation")
    dq_rows = [
        {"Issue": "Raw orders.csv rows", "Rows Affected": dq_audit["raw_total_rows"], "Fix Applied": "Source baseline (untouched)"},
        {"Issue": "Test / QA orders (is_test=True, C_TEST_QA)", "Rows Affected": dq_audit["test_order_rows_removed"], "Fix Applied": "Excluded all test orders (17 overlapped with duplicates)"},
        {"Issue": "Mixed UTC timestamps (legacy_pos, 'Z' suffix)", "Rows Affected": dq_audit["raw_utc_rows_legacy_pos"], "Fix Applied": "Converted UTC -> IST (+05:30); pre-launch night orders drop from 3,438 to 0"},
        {"Issue": "City spelling & whitespace typos (Bombay, BLR, Hyd, etc.)", "Rows Affected": dq_audit["raw_noncanonical_city_rows"], "Fix Applied": "Trimmed & mapped to 4 canonical cities (0 mismatches vs stores/customers)"},
        {"Issue": "Duplicate order_id rows (1,133 exact + 2,569 cross-system/city)", "Rows Affected": dq_audit["raw_order_id_duplicates_total"], "Fix Applied": "Normalized city & IST first, verified identical fields, removed 3,685 non-test + 17 test dup rows"},
        {"Issue": "Refunds stored as negative rows (Oxxxxxxx-R)", "Rows Affected": dq_audit["unique_refund_rows_linked_to_parent"], "Fix Applied": "Stripped '-R' & joined onto parent DELIVERED order (fixes 1,357 night refunds logged in daytime)"},
        {"Issue": "Cancelled orders (delivered_minutes NULL)", "Rows Affected": dq_audit["unique_cancelled_rows_excluded"], "Fix Applied": "Excluded per 'delivered orders only' definition"},
        {"Issue": "Final Cleaned Delivered Orders (16 Weeks)", "Rows Affected": dq_audit["final_cleaned_delivered_orders"], "Fix Applied": "Verified unique order_id, 0 nulls, reconciled GMV"},
    ]
    st.dataframe(pd.DataFrame(dq_rows), use_container_width=True, hide_index=True)

    st.subheader("M3 · The 12 Business Questions (Answer Table + SQL)")
    q_summaries = [
        ("Q1", "Delivered orders after cleaning (16 weeks)", f"{q1_12['Q1']['rows'][0]['delivered_orders_16w']:,}"),
        ("Q2", "Net GMV by city since launch (ranked)", "1. Bengaluru ₹32.12M · 2. Mumbai ₹29.16M · 3. Gurugram ₹17.02M · 4. Hyderabad ₹16.82M"),
        ("Q3", "Night share of post-launch orders (%)", f"{q1_12['Q3']['rows'][0]['night_order_share_pct']}% ({q1_12['Q3']['rows'][0]['night_orders']:,} / {q1_12['Q3']['rows'][0]['total_post_launch_orders']:,})"),
        ("Q4", "Average Order Value (GMV) since launch", "Night: ₹475.08 · Day: ₹575.30"),
        ("Q5", "On-time % since launch", "Night: 80.31% · Day: 66.58%"),
        ("Q6", "Contribution Margin / order since launch", "Night: -₹21.52 · Day: +₹97.17"),
        ("Q7", "City with most negative CM / night order", "Hyderabad (-₹52.14), followed by Gurugram (-₹50.65), Mumbai (-₹9.41), Bengaluru (-₹1.77)"),
        ("Q8", "Night repeat rate (2+ night orders)", f"{q1_12['Q8']['rows'][0]['night_repeat_rate_pct']}% ({q1_12['Q8']['rows'][0]['repeat_night_customers']:,} / {q1_12['Q8']['rows'][0]['night_customers']:,})"),
        ("Q9", "Refund rate (refunded GMV % of GMV)", "Night: 2.72% · Day: 1.81%"),
        ("Q10", "Duplicate order rows removed", "3,702 total raw order_id duplicates (3,685 non-test + 17 in test orders; 1,133 exact + 2,569 differing raw cols)"),
        ("Q11", "Raw rows stamped in UTC", f"{q1_12['Q11']['rows'][0]['raw_utc_rows']:,} (legacy_pos, ending in 'Z')"),
        ("Q12", "Experiment: night orders/user & % lift", "Free Delivery: 0.7467 vs Control: 0.6501 (+14.85% lift, p = 1.66e-10)"),
    ]
    st.dataframe(pd.DataFrame(q_summaries, columns=["#", "Question", "Verified Answer"]), use_container_width=True, hide_index=True)

    sel_q = st.selectbox("Inspect SQL & Full Output Table for Question:", list(q1_12.keys()))
    st.code(q1_12[sel_q]["sql"], language="sql")
    st.dataframe(pd.DataFrame(q1_12[sel_q]["rows"]), use_container_width=True, hide_index=True)

# ==============================================================================
# TAB 5: BONUS — DAYTIME HALO & 4-WEEK FORECAST
# ==============================================================================
with tabs[4]:
    col_b1, col_b2 = st.columns(2)
    with col_b1:
        st.subheader("Bonus 1 · Do Night Users Order More by Day?")
        halo = bonus["halo_analysis"]
        na = halo["naive_and_did"]["night_adopters"]
        nn = halo["naive_and_did"]["non_night_users"]
        st.metric("DiD Effect on Daytime Orders / User", f"{halo['did_day_orders_diff']:+.4f}", f"p = {halo['did_day_orders_p_value']:.4f} (No Halo)")
        halo_tbl = pd.DataFrame([
            {"Segment": "Night Adopters (n=8,968)", "Pre-Launch Day Orders": na["pre_day_orders_per_user"], "Post-Launch Day Orders": na["post_day_orders_per_user"], "Delta": na["delta_day_orders"]},
            {"Segment": "Non-Night Users (n=33,032)", "Pre-Launch Day Orders": nn["pre_day_orders_per_user"], "Post-Launch Day Orders": nn["post_day_orders_per_user"], "Delta": nn["delta_day_orders"]},
        ])
        st.dataframe(halo_tbl.style.format({"Pre-Launch Day Orders": "{:.3f}", "Post-Launch Day Orders": "{:.3f}", "Delta": "{:+.3f}"}), use_container_width=True, hide_index=True)
        st.markdown("**Stratified by Pre-Launch Activity Tier (Controlling for Heavy-User Selection)**")
        st.dataframe(
            pd.DataFrame(halo["stratified_by_pre_tier"]).style.format({
                "adopter_post_day_orders": "{:.3f}",
                "non_adopter_post_day_orders": "{:.3f}",
                "diff": "{:+.3f}",
                "p_value": "{:.4f}",
            }),
            use_container_width=True,
            hide_index=True,
        )

    with col_b2:
        st.subheader("Bonus 2 · 4-Week Night Demand Forecast (Weeks 17–20)")
        fc = bonus["forecast_4w"]
        st.metric("4-Week Forecasted Night Orders", f"{fc['total_4w_forecast_orders']:,.0f}", f"14d Backtest MAPE = {fc['backtest_14d'][fc['selected_model']]['mape_pct']:.2f}%")
        fc_plot = forecast_df.copy()
        fc_plot["ist_date"] = pd.to_datetime(fc_plot["ist_date"])
        base_fc = alt.Chart(fc_plot).encode(x=alt.X("ist_date:T", title="Date (IST)"))
        ci_fc = base_fc.mark_area(opacity=0.22, color="#0284c7").encode(y="ci95_low:Q", y2="ci95_high:Q")
        line_fc = base_fc.mark_line(point=True).encode(
            y=alt.Y("orders:Q", title="Daily Night Orders"),
            color=alt.Color("kind:N", scale=alt.Scale(domain=["Actual", "Forecast"], range=["#0f766e", "#0284c7"])),
            tooltip=["ist_date:T", "kind:N", alt.Tooltip("orders:Q", format=".0f")],
        )
        st.altair_chart((ci_fc + line_fc).properties(height=300), use_container_width=True)
        city_fc_df = pd.DataFrame([{"City": c, **v} for c, v in fc["city_forecasts"].items()])
        st.dataframe(
            city_fc_df.style.format({
                "total_4w_forecast_orders": "{:,.0f}",
                "avg_daily_orders": "{:.1f}",
                "avg_orders_per_store_night": "{:.1f}",
            }),
            use_container_width=True,
            hide_index=True,
        )

# ==============================================================================
# TAB 6: BONUS — ASK THE DATA CHAT
# ==============================================================================
with tabs[5]:
    st.subheader("Bonus 3 · Ask the Data (Live SQLite Analyst)")
    st.caption(
        "Ask a plain-English question (or write a read-only `SELECT` SQL query) over the cleaned "
        "`orders_delivered`, `store_nights`, `experiment_assignment`, and `stores` tables."
    )

    if "chat_history" not in st.session_state:
        st.session_state.chat_history = []

    st.markdown("**Quick prompts:**")
    q_cols = st.columns(4)
    clicked_prompt = None
    for idx, prompt in enumerate(STARTER_QUESTIONS):
        if q_cols[idx % 4].button(prompt, key=f"starter_{idx}", use_container_width=True):
            clicked_prompt = prompt

    user_input = st.chat_input("Ask about Zippto Night Owl metrics, cities, stores, promos, or paste a SELECT query...")
    query_to_run = clicked_prompt or user_input

    if query_to_run:
        conn = get_sqlite_conn()
        res = generate_sql_and_answer(query_to_run, conn)
        st.session_state.chat_history.append({"question": query_to_run, "result": res})

    for item in reversed(st.session_state.chat_history):
        with st.chat_message("user"):
            st.write(item["question"])
        with st.chat_message("assistant"):
            res = item["result"]
            if "error" in res:
                st.error(res["error"])
                if "sql" in res:
                    st.code(res["sql"], language="sql")
            else:
                st.markdown(res["summary"])
                with st.expander("View executed SQL"):
                    st.code(res["sql"], language="sql")
                df_ans = res["df"]
                st.dataframe(df_ans, use_container_width=True, hide_index=True)
                if res.get("chart") and len(df_ans) > 1:
                    xc, yc, ctype = res["chart"]
                    if xc in df_ans.columns and yc in df_ans.columns:
                        mark = alt.Chart(df_ans).mark_line(point=True) if ctype == "line" else alt.Chart(df_ans).mark_bar()
                        st.altair_chart(
                            mark.encode(x=f"{xc}:N", y=f"{yc}:Q", tooltip=list(df_ans.columns)).properties(height=250),
                            use_container_width=True,
                        )
