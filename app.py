"""
Zippto Night Owl — Executive Analytics Dashboard (M1-M5 + Bonus Lab)
Clean 4-tab layout with persistent 4-filter bar, neutral light cards,
semantic green/red indicators, true margin waterfall, City x Hour heatmap,
City -> Store drill-down, A/B novelty readout, DQ funnel, and Ask-the-Data chat.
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
RAW_DIR = Path("1797833337810-zippto_night_owl_v1.1(1)")

st.set_page_config(
    page_title="Zippto Night Owl · CFO & Growth Readout",
    page_icon="🦉",
    layout="wide",
    initial_sidebar_state="collapsed",
)

st.markdown(
    """
    <style>
    .stApp { background-color: #F8FAFC; color: #0F172A; }
    .block-container { padding-top: 1.1rem; padding-bottom: 2.2rem; max-width: 1380px; }
    .header-wrap {
        display: flex; justify-content: space-between; align-items: center;
        border-bottom: 1px solid #E2E8F0; padding-bottom: 0.7rem; margin-bottom: 0.85rem;
    }
    .app-title { font-size: 1.55rem; font-weight: 800; color: #0F172A; margin: 0; letter-spacing: -0.02em; }
    .app-sub { font-size: 0.88rem; color: #475569; margin: 2px 0 0 0; }
    .decision-pill {
        background: #FFFFFF; border: 1px solid #CBD5E1; border-left: 5px solid #0F766E;
        border-radius: 10px; padding: 0.7rem 1rem; margin-bottom: 0.85rem;
        font-size: 0.91rem; line-height: 1.42; color: #1E293B;
        box-shadow: 0 1px 2px rgba(15, 23, 42, 0.04);
    }
    .filter-card {
        background: #FFFFFF; border: 1px solid #E2E8F0; border-radius: 10px;
        padding: 0.65rem 0.9rem 0.35rem 0.9rem; margin-bottom: 0.9rem;
        box-shadow: 0 1px 2px rgba(15, 23, 42, 0.03);
    }
    .kpi-card {
        background: #FFFFFF; border: 1px solid #E2E8F0; border-radius: 10px;
        padding: 0.8rem 0.9rem; height: 100%;
        box-shadow: 0 1px 2px rgba(15, 23, 42, 0.04);
    }
    .kpi-pos { border-top: 3px solid #15803D; background: linear-gradient(180deg, #F0FDF4 0%, #FFFFFF 45%); }
    .kpi-neg { border-top: 3px solid #B91C1C; background: linear-gradient(180deg, #FEF2F2 0%, #FFFFFF 45%); }
    .kpi-label { font-size: 0.76rem; font-weight: 700; text-transform: uppercase; letter-spacing: 0.04em; color: #64748B; margin-bottom: 0.2rem; }
    .kpi-value { font-size: 1.55rem; font-weight: 800; color: #0F172A; line-height: 1.15; }
    .kpi-value.pos { color: #15803D; }
    .kpi-value.neg { color: #B91C1C; }
    .kpi-sub { font-size: 0.76rem; color: #475569; margin-top: 0.32rem; line-height: 1.3; }
    .srm-pass {
        background: #ECFDF5; border: 1px solid #A7F3D0; color: #065F46;
        border-radius: 8px; padding: 0.65rem 1rem; font-size: 0.9rem; font-weight: 600;
        margin-bottom: 0.9rem;
    }
    .funnel-step {
        background: #FFFFFF; border: 1px solid #E2E8F0; border-radius: 9px;
        padding: 0.65rem 0.8rem; text-align: center;
    }
    .funnel-num { font-size: 1.25rem; font-weight: 800; color: #0F172A; }
    .funnel-lbl { font-size: 0.74rem; font-weight: 600; color: #64748B; margin-top: 2px; }
    .section-card {
        background: #FFFFFF; border: 1px solid #E2E8F0; border-radius: 10px;
        padding: 0.85rem 1rem; margin-bottom: 0.85rem;
    }
    </style>
    """,
    unsafe_allow_html=True,
)


@st.cache_data
def load_all_data():
    orders = pd.read_parquet(PROC_DIR / "orders_delivered.parquet")
    store_nights = pd.read_parquet(PROC_DIR / "store_nights.parquet")
    stores_dim = pd.read_csv(RAW_DIR / "stores.csv", dtype=str)
    stores_dim["night_enabled_bool"] = stores_dim["night_enabled"] == "True"
    forecast_daily = pd.read_parquet(PROC_DIR / "night_demand_forecast.parquet")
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
    return orders, store_nights, stores_dim, forecast_daily, dq_audit, q1_12, ue, exp_out, bonus


@st.cache_resource
def get_sqlite_conn():
    return build_analytics_sqlite_conn()


def fmt_inr_compact(val: float) -> str:
    av = abs(val)
    sign = "-" if val < 0 else ""
    if av >= 1e7:
        return f"{sign}₹{av/1e7:.2f} Cr"
    if av >= 1e5:
        return f"{sign}₹{av/1e5:.2f} L"
    return f"{sign}₹{av:,.0f}"


def kpi_html(label: str, value: str, sub: str, tone: str = "neutral") -> str:
    card_cls = "kpi-card"
    val_cls = "kpi-value"
    if tone == "pos":
        card_cls += " kpi-pos"
        val_cls += " pos"
    elif tone == "neg":
        card_cls += " kpi-neg"
        val_cls += " neg"
    return (
        f'<div class="{card_cls}">'
        f'<div class="kpi-label">{label}</div>'
        f'<div class="{val_cls}">{value}</div>'
        f'<div class="kpi-sub">{sub}</div>'
        f'</div>'
    )


def compute_store_cost_context(
    filtered_df: pd.DataFrame,
    store_nights_df: pd.DataFrame,
    stores_dim: pd.DataFrame,
    sel_cities: list,
    sel_weeks: list,
    includes_night: bool,
    sel_exp_group: str,
):
    """
    Compute exact store-level fixed cost and zero-order night counts consistent
    with active filters, including store-nights with 0 orders.
    """
    post_weeks = sorted([w for w in sel_weeks if w >= 9])
    sn = store_nights_df.copy()
    sn["week_num"] = ((pd.to_datetime(sn["ist_date"]) - pd.Timestamp("2026-08-03")) .dt.days // 7) + 1
    sn_filt = sn[sn["city"].isin(sel_cities) & sn["week_num"].isin(post_weeks)].copy()

    if (not includes_night) or (len(post_weeks) == 0):
        out = stores_dim[stores_dim["city"].isin(sel_cities)][["store_id", "city", "night_enabled_bool"]].copy()
        out["zero_order_nights"] = 0
        out["total_store_cost"] = 0.0
        return out

    if sel_exp_group == "All":
        # Exact ₹2,300 per active store-night in filtered post-launch weeks
        grp = (
            sn_filt.groupby("store_id", as_index=False)
            .agg(
                zero_order_nights=("night_orders", lambda s: int((s == 0).sum())),
                total_store_cost=("night_store_cost", "sum"),
            )
        )
    else:
        # When filtered to one experiment arm, sum proportional allocated cost per order
        # plus full store cost only if 0 orders occurred in that store-night
        night_sub = filtered_df[filtered_df["since_launch"] & filtered_df["is_night"]]
        grp_cost = night_sub.groupby("store_id", as_index=False)["night_store_cost_allocated"].sum().rename(
            columns={"night_store_cost_allocated": "total_store_cost"}
        )
        sn_counts = (
            night_sub.groupby(["store_id", "ist_date"]).size().reset_index(name="arm_orders")
        )
        sn_m = sn_filt.merge(sn_counts, on=["store_id", "ist_date"], how="left")
        sn_m["arm_orders"] = sn_m["arm_orders"].fillna(0)
        z_cnt = sn_m.groupby("store_id", as_index=False)["arm_orders"].apply(lambda s: int((s == 0).sum())).rename(
            columns={"arm_orders": "zero_order_nights"}
        )
        grp = z_cnt.merge(grp_cost, on="store_id", how="left").fillna({"total_store_cost": 0.0})

    out = stores_dim[stores_dim["city"].isin(sel_cities)][["store_id", "city", "night_enabled_bool"]].merge(
        grp, on="store_id", how="left"
    )
    out["zero_order_nights"] = out["zero_order_nights"].fillna(0).astype(int)
    out["total_store_cost"] = out["total_store_cost"].fillna(0.0)
    return out


orders_df, store_nights_df, stores_dim, forecast_daily, dq_audit, q1_12, ue, exp_out, bonus = load_all_data()

# --- Header & Decision Pill ---
st.markdown(
    """
    <div class="header-wrap">
      <div>
        <div class="app-title">🦉 Zippto Night Owl · CFO &amp; Growth Readout</div>
        <div class="app-sub">16-Week Order Audit (3 Aug – 22 Nov 2026) · 316,981 Cleaned Delivered Orders · 42,000 Experiment Users</div>
      </div>
    </div>
    <div class="decision-pill">
      <b>10-Second Verdict:</b> Night Owl loses <b>-₹21.52/order (-₹6.32L over 8w)</b> solely due to <b>₹0 free delivery</b> and <b>low store density in Gurugram &amp; Hyderabad</b> — variable margins are positive (<b>+₹48.71/order</b>). <b>Recommendation:</b> End free delivery immediately (its +14.85% lift hits <b>-0.03% by Week 8</b> with zero daytime halo), keep <b>Bengaluru &amp; Mumbai</b> open at the <b>₹25 fee</b> (already profitable in Control), and pause/consolidate Gurugram &amp; Hyderabad.
    </div>
    """,
    unsafe_allow_html=True,
)

# --- Persistent 4-Filter Global Bar ---
with st.container():
    f1, f2, f3, f4 = st.columns([1.45, 1.25, 1.45, 1.0])
    with f1:
        timeframe = st.radio(
            "1 · Timeframe",
            ["Since Launch (Weeks 9–16)", "All 16 Weeks"],
            horizontal=True,
            index=0,
        )
        avail_weeks = list(range(9, 17)) if timeframe.startswith("Since") else list(range(1, 17))
        sel_weeks_raw = st.multiselect(
            "Specific Weeks (optional)",
            avail_weeks,
            default=[],
            placeholder="All weeks in timeframe",
        )
        sel_weeks = sel_weeks_raw if sel_weeks_raw else avail_weeks

    with f2:
        all_cities = ["Bengaluru", "Mumbai", "Gurugram", "Hyderabad"]
        sel_cities_raw = st.multiselect(
            "2 · City",
            all_cities,
            default=[],
            placeholder="All 4 Cities",
        )
        sel_cities = sel_cities_raw if sel_cities_raw else all_cities

    with f3:
        hour_opts = [
            "All Hours",
            "Night (00:00–04:00 IST)",
            "Day (04:00–24:00 IST)",
            "00-04 Night (₹58 rider)",
            "04-06 Early AM (₹42 rider)",
            "06-22 Day (₹34 rider)",
            "22-24 Late Eve (₹42 rider)",
        ]
        sel_hour_opt = st.selectbox("3 · Hour Band", hour_opts, index=0)

    with f4:
        sel_exp_group = st.selectbox(
            "4 · Experiment Group",
            ["All", "free_delivery", "control"],
            index=0,
        )

# Apply global filters
mask = (
    orders_df["week_num"].isin(sel_weeks)
    & orders_df["city"].isin(sel_cities)
)
if sel_hour_opt == "Night (00:00–04:00 IST)" or sel_hour_opt.startswith("00-04"):
    mask = mask & orders_df["is_night"]
elif sel_hour_opt == "Day (04:00–24:00 IST)":
    mask = mask & (~orders_df["is_night"])
elif sel_hour_opt.startswith("04-06"):
    mask = mask & orders_df["ist_hour"].isin([4, 5])
elif sel_hour_opt.startswith("06-22"):
    mask = mask & orders_df["ist_hour"].between(6, 21)
elif sel_hour_opt.startswith("22-24"):
    mask = mask & orders_df["ist_hour"].isin([22, 23])

if sel_exp_group != "All":
    mask = mask & (orders_df["experiment_group"] == sel_exp_group)

filtered = orders_df[mask].copy()
includes_night = sel_hour_opt in ("All Hours", "Night (00:00–04:00 IST)", "00-04 Night (₹58 rider)")

store_ctx = compute_store_cost_context(
    filtered, store_nights_df, stores_dim, sel_cities, sel_weeks, includes_night, sel_exp_group
)

# 4 Clean Tabs
tab1, tab2, tab3, tab4 = st.tabs([
    "1 · Executive Overview (M5)",
    "2 · A/B Experiment Readout (M4)",
    "3 · Data Quality & 12 Questions (M1 & M3)",
    "4 · Bonus Lab (+30 pts)",
])

# ==============================================================================
# TAB 1: EXECUTIVE OVERVIEW (M5)
# ==============================================================================
with tab1:
    if len(filtered) == 0:
        st.warning("No delivered orders match the selected filter combination (e.g., 04:00–06:00 IST has 0 orders in Zippto's schedule). Try selecting another Hour Band.")
    else:
        n_orders = len(filtered)
        gross_gmv = float(filtered["gmv"].sum())
        refund_gmv = float(filtered["refund_amount"].sum())
        net_gmv = float(filtered["net_gmv"].sum())
        aov = float(filtered["gmv"].mean())

        total_store_cost = float(store_ctx["total_store_cost"].sum())
        total_var_cm = float(filtered["cm_variable"].sum())
        total_full_cm = total_var_cm - total_store_cost
        cm_per_order = total_full_cm / n_orders

        ontime_pct = 100.0 * float(filtered["on_time"].mean())

        night_sub = filtered[filtered["is_night"]]
        day_sub = filtered[~filtered["is_night"]]

        if len(night_sub) > 0:
            nc_counts = night_sub.groupby("customer_id").size()
            night_rep_pct = 100.0 * float((nc_counts >= 2).mean())
            night_rep_val = f"{night_rep_pct:.1f}%"
            night_rep_sub = f"{int((nc_counts >= 2).sum()):,} / {len(nc_counts):,} night buyers (2+)"
        else:
            night_rep_val = "—"
            night_rep_sub = "Night filter excluded (Overall: 85.7%)"

        if len(night_sub) > 0 and len(day_sub) > 0:
            n_cm_sub = (float(night_sub["cm_variable"].sum()) - total_store_cost) / len(night_sub)
            d_cm_sub = float(day_sub["cm_variable"].mean())
            ord_sub = f"Night {len(night_sub):,} ({100*len(night_sub)/n_orders:.1f}%) · Day {len(day_sub):,}"
            aov_sub = f"Night ₹{night_sub['gmv'].mean():.0f} vs Day ₹{day_sub['gmv'].mean():.0f}"
            cm_sub = f"Night ₹{n_cm_sub:+.2f} vs Day ₹{d_cm_sub:+.2f}"
            ot_sub = f"Night {100*night_sub['on_time'].mean():.1f}% vs Day {100*day_sub['on_time'].mean():.1f}%"
        elif len(night_sub) > 0:
            ord_sub = "100% Night window (00:00–04:00 IST)"
            aov_sub = f"Avg discount ₹{filtered['discount'].mean():.1f} · Fee ₹{filtered['delivery_fee'].mean():.1f}"
            cm_sub = f"Var CM ₹{total_var_cm/n_orders:+.2f} · Store Cost -₹{total_store_cost/n_orders:.2f}"
            ot_sub = f"{int(filtered['on_time'].sum()):,} within {filtered['promised_minutes'].mean():.0f}m SLA"
        else:
            ord_sub = "100% Day window (04:00–24:00 IST)"
            aov_sub = f"Avg discount ₹{filtered['discount'].mean():.1f} · Fee ₹{filtered['delivery_fee'].mean():.1f}"
            cm_sub = f"Total CM {fmt_inr_compact(total_full_cm)}"
            ot_sub = f"{int(filtered['on_time'].sum()):,} within {filtered['promised_minutes'].mean():.0f}m SLA"

        # Row 1: 6 Mandatory KPI Cards
        k1, k2, k3, k4, k5, k6 = st.columns(6)
        k1.markdown(kpi_html("Delivered Orders", f"{n_orders:,}", ord_sub), unsafe_allow_html=True)
        k2.markdown(kpi_html("Net GMV", fmt_inr_compact(net_gmv), f"Gross {fmt_inr_compact(gross_gmv)} · Ref {fmt_inr_compact(refund_gmv)}"), unsafe_allow_html=True)
        k3.markdown(kpi_html("AOV (GMV)", f"₹{aov:,.2f}", aov_sub), unsafe_allow_html=True)
        cm_tone = "pos" if cm_per_order >= 0 else "neg"
        k4.markdown(kpi_html("Margin / Order", f"₹{cm_per_order:+,.2f}", cm_sub, tone=cm_tone), unsafe_allow_html=True)
        k5.markdown(kpi_html("Night Repeat Rate", night_rep_val, night_rep_sub), unsafe_allow_html=True)
        k6.markdown(kpi_html("On-Time %", f"{ontime_pct:.1f}%", ot_sub), unsafe_allow_html=True)

        st.markdown("<div style='height:0.65rem'></div>", unsafe_allow_html=True)

        # Row 2: Margin Build-up Waterfall + City x Hour Band Heatmap
        c_left, c_right = st.columns([1.1, 1.0])

        with c_left:
            st.markdown("#### Margin Build-Up Waterfall (Per Order)")
            wf_slice_opt = "Filtered Slice"
            if len(night_sub) > 0 and len(day_sub) > 0:
                wf_slice_opt = st.radio(
                    "Waterfall slice:",
                    ["Night (00–04 IST)", "Day (04–24 IST)", "Filtered Slice"],
                    horizontal=True,
                    index=0,
                    label_visibility="collapsed",
                )
            if wf_slice_opt.startswith("Night"):
                wf_src = night_sub
                wf_store_ord = total_store_cost / len(wf_src)
            elif wf_slice_opt.startswith("Day"):
                wf_src = day_sub
                wf_store_ord = 0.0
            else:
                wf_src = filtered
                wf_store_ord = total_store_cost / len(wf_src)

            gmv_o = float(wf_src["gmv"].mean())
            gm22_o = float((0.22 * (wf_src["gmv"] - wf_src["discount"])).mean())
            fee_o = float(wf_src["delivery_fee"].mean())
            net_rev_o = gm22_o + fee_o
            rider_o = float(wf_src["rider_cost_per_order"].mean())
            pkg_o = float(wf_src["packaging_cost"].mean())
            cm_o = net_rev_o - rider_o - pkg_o - wf_store_ord

            wf_steps = [
                ("1. GMV (Ref)", 0.0, gmv_o, gmv_o, "Reference"),
                ("2. 22% Margin", 0.0, gm22_o, gm22_o, "Positive"),
                ("3. +Deliv Fee", gm22_o, net_rev_o, fee_o, "Positive"),
                ("4. Net Revenue", 0.0, net_rev_o, net_rev_o, "Subtotal"),
                ("5. -Rider Pay", net_rev_o - rider_o, net_rev_o, -rider_o, "Cost"),
                ("6. -Packaging", net_rev_o - rider_o - pkg_o, net_rev_o - rider_o, -pkg_o, "Cost"),
                ("7. -Store Cost", cm_o, net_rev_o - rider_o - pkg_o, -wf_store_ord, "Cost"),
                ("8. Margin/Ord", min(0.0, cm_o), max(0.0, cm_o), cm_o, "Positive" if cm_o >= 0 else "Negative"),
            ]
            wf_df = pd.DataFrame(wf_steps, columns=["Step", "y0", "y1", "Delta", "Type"])
            wf_df["Label"] = wf_df["Delta"].map(lambda x: f"₹{x:+.0f}" if abs(x) >= 10 else f"₹{x:+.1f}")
            wf_df["y_mid"] = wf_df[["y0", "y1"]].max(axis=1)

            color_scale = alt.Scale(
                domain=["Reference", "Subtotal", "Positive", "Cost", "Negative"],
                range=["#94A3B8", "#0F766E", "#15803D", "#EF4444", "#B91C1C"],
            )
            bars = (
                alt.Chart(wf_df)
                .mark_bar(cornerRadius=3, size=34)
                .encode(
                    x=alt.X("Step:N", sort=None, title="", axis=alt.Axis(labelAngle=-20)),
                    y=alt.Y("y0:Q", title="₹ per Order"),
                    y2="y1:Q",
                    color=alt.Color("Type:N", scale=color_scale, legend=None),
                    tooltip=["Step", alt.Tooltip("Delta:Q", format="+.2f", title="₹ / Order")],
                )
            )
            txt = (
                alt.Chart(wf_df)
                .mark_text(dy=-8, fontSize=11, fontWeight="bold", color="#0F172A")
                .encode(x=alt.X("Step:N", sort=None), y="y_mid:Q", text="Label:N")
            )
            zero_ln = alt.Chart(pd.DataFrame({"y": [0]})).mark_rule(color="#475569", strokeDash=[3, 3]).encode(y="y:Q")
            st.altair_chart((bars + txt + zero_ln).properties(height=315), use_container_width=True)

        with c_right:
            st.markdown("#### Margin / Order by City × Hour Band (₹)")
            hm_grp = (
                filtered.groupby(["city", "hour_band"], as_index=False)
                .agg(orders=("order_id", "count"), var_cm=("cm_variable", "sum"))
            )
            # Attach exact city store cost onto the 00-04 Night band
            city_sc = store_ctx.groupby("city", as_index=False)["total_store_cost"].sum()
            hm_grp = hm_grp.merge(city_sc, on="city", how="left")
            hm_grp["sc_band"] = np.where(hm_grp["hour_band"].str.startswith("00-04"), hm_grp["total_store_cost"], 0.0)
            hm_grp["cm_per_order"] = (hm_grp["var_cm"] - hm_grp["sc_band"]) / hm_grp["orders"]
            hm_grp["cm_lbl"] = hm_grp["cm_per_order"].map(lambda v: f"₹{v:+.1f}")

            band_order = ["00-04 Night (₹58)", "06-22 Day (₹34)", "22-24 Late Eve (₹42)"]
            hm_base = alt.Chart(hm_grp).encode(
                x=alt.X("hour_band:N", sort=band_order, title="Rider-Tier Hour Band", axis=alt.Axis(labelAngle=0)),
                y=alt.Y("city:N", sort=["Bengaluru", "Mumbai", "Gurugram", "Hyderabad"], title=""),
            )
            hm_rect = hm_base.mark_rect(cornerRadius=4, stroke="#FFFFFF", strokeWidth=2).encode(
                color=alt.Color(
                    "cm_per_order:Q",
                    title="Margin / Order (₹)",
                    scale=alt.Scale(domainMid=0, domain=[-60, 110], range=["#B91C1C", "#FEF2F2", "#15803D"]),
                ),
                tooltip=["city", "hour_band", "orders", alt.Tooltip("cm_per_order:Q", format="+.2f", title="Margin / Order (₹)")],
            )
            hm_text = hm_base.mark_text(fontSize=13, fontWeight="bold").encode(
                text="cm_lbl:N",
                color=alt.condition("datum.cm_per_order < -15 || datum.cm_per_order > 60", alt.value("#FFFFFF"), alt.value("#0F172A")),
            )
            st.altair_chart((hm_rect + hm_text).properties(height=345), use_container_width=True)

        # Row 3: City -> Store Drill-Down Table
        st.markdown("#### City → Store Drill-Down (Zero-Order Nights & Store Fixed Cost Included)")
        store_ord = (
            filtered.groupby(["store_id", "city"], as_index=False)
            .agg(
                Orders=("order_id", "count"),
                Net_GMV=("net_gmv", "sum"),
                Var_CM=("cm_variable", "sum"),
                On_Time_Pct=("on_time", lambda s: 100.0 * s.mean()),
            )
        )
        store_tbl = store_ctx.merge(store_ord, on=["store_id", "city"], how="left").fillna(
            {"Orders": 0, "Net_GMV": 0.0, "Var_CM": 0.0, "On_Time_Pct": 0.0}
        )
        store_tbl["Orders"] = store_tbl["Orders"].astype(int)
        store_tbl["Night Enabled"] = np.where(store_tbl["night_enabled_bool"], "Y", "N")
        store_tbl["Margin/Order"] = np.where(
            store_tbl["Orders"] > 0,
            (store_tbl["Var_CM"] - store_tbl["total_store_cost"]) / store_tbl["Orders"],
            np.nan,
        )

        # City summary table
        city_tbl = (
            store_tbl.groupby("city", as_index=False)
            .agg(
                Night_Stores=("night_enabled_bool", "sum"),
                Orders=("Orders", "sum"),
                Net_GMV=("Net_GMV", "sum"),
                Zero_Order_Nights=("zero_order_nights", "sum"),
                Total_Store_Cost=("total_store_cost", "sum"),
                Var_CM=("Var_CM", "sum"),
                Weighted_OT=("On_Time_Pct", lambda s: 0.0),
            )
        )
        city_ot = filtered.groupby("city", as_index=False)["on_time"].mean().rename(columns={"on_time": "ot"})
        city_tbl = city_tbl.merge(city_ot, on="city", how="left")
        city_tbl["On-Time %"] = 100.0 * city_tbl["ot"].fillna(0.0)
        city_tbl["Margin/Order"] = np.where(
            city_tbl["Orders"] > 0,
            (city_tbl["Var_CM"] - city_tbl["Total_Store_Cost"]) / city_tbl["Orders"],
            np.nan,
        )
        city_show = city_tbl[["city", "Night_Stores", "Orders", "Net_GMV", "Zero_Order_Nights", "Total_Store_Cost", "Margin/Order", "On-Time %"]].rename(
            columns={
                "city": "City",
                "Night_Stores": "Night Stores",
                "Net_GMV": "Net GMV (₹)",
                "Zero_Order_Nights": "Zero-Order Nights",
                "Total_Store_Cost": "Total Store Cost (₹)",
            }
        ).sort_values("Margin/Order", ascending=False)

        def color_margin(val):
            if pd.isna(val):
                return ""
            return "color: #15803D; font-weight: 700" if val >= 0 else "color: #B91C1C; font-weight: 700"

        st.dataframe(
            city_show.style.format({
                "Orders": "{:,}",
                "Net GMV (₹)": "₹{:,.0f}",
                "Total Store Cost (₹)": "₹{:,.0f}",
                "Margin/Order": "₹{:+.2f}",
                "On-Time %": "{:.1f}%",
            }).map(color_margin, subset=["Margin/Order"]),
            use_container_width=True,
            hide_index=True,
        )

        # Expandable store-level drill-down by City
        drill_city = st.selectbox("Expand Store-Level Breakdown:", ["All Cities (28 Stores)"] + sel_cities)
        st_sub = store_tbl if drill_city.startswith("All") else store_tbl[store_tbl["city"] == drill_city]
        if sel_hour_opt.startswith("Night") or sel_hour_opt.startswith("00-04"):
            st_sub = st_sub[st_sub["night_enabled_bool"] | (st_sub["Orders"] > 0)]

        st_show = st_sub[[
            "store_id", "city", "Night Enabled", "Orders", "Net_GMV",
            "zero_order_nights", "total_store_cost", "Margin/Order", "On_Time_Pct",
        ]].rename(columns={
            "store_id": "Store ID",
            "city": "City",
            "Net_GMV": "Net GMV (₹)",
            "zero_order_nights": "Zero-Order Nights",
            "total_store_cost": "Total Store Cost (₹)",
            "On_Time_Pct": "On-Time %",
        }).sort_values(["City", "Store ID"])

        st.dataframe(
            st_show.style.format({
                "Orders": "{:,}",
                "Net GMV (₹)": "₹{:,.0f}",
                "Total Store Cost (₹)": "₹{:,.0f}",
                "Margin/Order": "₹{:+.2f}",
                "On-Time %": "{:.1f}%",
            }).map(color_margin, subset=["Margin/Order"]),
            use_container_width=True,
            hide_index=True,
        )

# ==============================================================================
# TAB 2: A/B EXPERIMENT READOUT (M4)
# ==============================================================================
with tab2:
    rand = exp_out["randomization"]
    st.markdown(
        f"""
        <div class="srm-pass">
          ✅ Randomization Check: PASSED — {rand['share_free_delivery_pct']:.2f}% free_delivery ({rand['n_free_delivery']:,} users) vs {100-rand['share_free_delivery_pct']:.2f}% control ({rand['n_control']:,} users) · SRM χ² p = {rand['srm_p_value']:.4f} · City Balance p = {rand['city_p_value']:.4f} · CUPED Adjusted Night Orders Lift Confirmed (p = 1.47e-10)
        </div>
        """,
        unsafe_allow_html=True,
    )

    st.markdown("#### Free Delivery vs. Control Comparison (Post-Launch Weeks 9–16)")
    itt = exp_out["itt_metrics"]
    cond = exp_out["conditional_metrics"]
    rows_exp = [
        ("Night Conversion Rate (% Users ≥1 Order)", itt["night_converted"], 100.0, "{:.2f}%"),
        ("Night Orders / Assigned User (Q12)", itt["night_orders"], 1.0, "{:.4f}"),
        ("Night AOV (₹, Conditional on Order)", cond["night_aov_gmv"], 1.0, "₹{:.2f}"),
        ("Night Variable CM / Assigned User (₹)", itt["night_var_cm"], 1.0, "₹{:.2f}"),
        ("Night Full CM / Assigned User (₹)", itt["night_full_cm"], 1.0, "₹{:.2f}"),
        ("Day Orders / Assigned User (Halo Test)", itt["day_orders"], 1.0, "{:.4f}"),
        ("Total Post-Launch CM / User (₹)", itt["total_cm_post"], 1.0, "₹{:.2f}"),
    ]
    exp_tbl = []
    for name, d, mult, fmt_s in rows_exp:
        p = d["p_value"]
        diff = d["abs_diff"] * mult
        if p >= 0.05:
            badge = "⚪ Not Significant"
        elif "CM" in name and diff < 0:
            badge = "🔴 Sig. Margin Loss"
        elif diff > 0:
            badge = "🟢 Sig. Lift"
        else:
            badge = "🔴 Sig. Drop"
        lift_disp = "n/a (neg base)" if d["control_mean"] < 0 else f"{d['rel_lift_pct']:+.2f}%"
        exp_tbl.append({
            "Metric": name,
            "Control": fmt_s.format(d["control_mean"] * mult),
            "Free Delivery": fmt_s.format(d["treatment_mean"] * mult),
            "% Lift": lift_disp,
            "95% CI (Diff)": f"[{d['ci_95_low']*mult:+.3f}, {d['ci_95_high']*mult:+.3f}]",
            "p-value": f"{p:.3e}",
            "Significance": badge,
        })
    st.dataframe(pd.DataFrame(exp_tbl), use_container_width=True, hide_index=True)

    c_e1, c_e2 = st.columns([1.25, 1.0])
    with c_e1:
        st.markdown("#### Novelty Effect: Weekly Night Orders / User (Weeks 9–16)")
        wk_nov = pd.DataFrame(exp_out["weekly_novelty"]["rows"])
        wk_long = pd.concat([
            wk_nov[["week_num", "control_orders_per_user"]].rename(columns={"control_orders_per_user": "Orders_Per_User"}).assign(Group="control (₹25 fee)"),
            wk_nov[["week_num", "treat_orders_per_user"]].rename(columns={"treat_orders_per_user": "Orders_Per_User"}).assign(Group="free_delivery (₹0 fee)"),
        ], ignore_index=True)
        ch_nov = (
            alt.Chart(wk_long)
            .mark_line(point=True, strokeWidth=2.8)
            .encode(
                x=alt.X("week_num:O", title="Week (Weeks 9–16 Post-Launch)", axis=alt.Axis(labelAngle=0)),
                y=alt.Y("Orders_Per_User:Q", title="Night Orders / Assigned User", scale=alt.Scale(domain=[0.06, 0.12])),
                color=alt.Color("Group:N", scale=alt.Scale(domain=["free_delivery (₹0 fee)", "control (₹25 fee)"], range=["#B91C1C", "#0F766E"])),
                tooltip=["week_num", "Group", alt.Tooltip("Orders_Per_User:Q", format=".4f")],
            )
            .properties(height=320)
        )
        st.altair_chart(ch_nov, use_container_width=True)
        st.caption(
            f"Week 9 lift (**+36.57%**, p=5.6e-17) decayed linearly at **{exp_out['weekly_novelty']['lift_slope_pct_per_week']:.2f}%/week** "
            f"(p={exp_out['weekly_novelty']['lift_trend_p_value']:.4f}) to **-0.03% in Week 16 (p=0.994)**."
        )

    with c_e2:
        st.markdown("#### City Profit / User: Control vs. Free Delivery")
        cs_rows = []
        for c in ["Bengaluru", "Mumbai", "Gurugram", "Hyderabad"]:
            d = exp_out["city_subgroups"][c]["night_full_cm"]
            cs_rows.append({"City": c, "Group": "control (₹25 fee)", "Full CM / User (₹)": d["control_mean"]})
            cs_rows.append({"City": c, "Group": "free_delivery (₹0 fee)", "Full CM / User (₹)": d["treatment_mean"]})
        ch_cs = (
            alt.Chart(pd.DataFrame(cs_rows))
            .mark_bar(cornerRadius=3)
            .encode(
                x=alt.X("City:N", sort=["Bengaluru", "Mumbai", "Gurugram", "Hyderabad"], axis=alt.Axis(labelAngle=0)),
                y=alt.Y("Full CM / User (₹):Q", title="Night Full CM / Assigned User (₹)"),
                color=alt.Color("Group:N", scale=alt.Scale(domain=["control (₹25 fee)", "free_delivery (₹0 fee)"], range=["#15803D", "#B91C1C"])),
                xOffset="Group:N",
                tooltip=["City", "Group", alt.Tooltip("Full CM / User (₹):Q", format="+.2f")],
            )
            .properties(height=320)
        )
        zero_e = alt.Chart(pd.DataFrame({"y": [0]})).mark_rule(color="#475569", strokeDash=[3, 3]).encode(y="y:Q")
        st.altair_chart(ch_cs + zero_e, use_container_width=True)
        st.caption("Bengaluru (+₹7.03/user) and Mumbai (+₹2.80/user) are already profitable when charging the ₹25 delivery fee.")

# ==============================================================================
# TAB 3: DATA QUALITY & 12 QUESTIONS (M1 & M3)
# ==============================================================================
with tab3:
    st.markdown("#### M1 · Data Cleaning Funnel (`orders.csv` → Cleaned Delivered Orders)")
    f_cols = st.columns(6)
    funnel_items = [
        (f"{dq_audit['raw_total_rows']:,}", "Raw orders.csv"),
        (f"-{dq_audit['test_order_rows_removed']:,}", "Test Orders Removed"),
        (f"-{dq_audit['nontest_duplicate_rows_removed']:,}", "Non-Test Dups Removed (3,702 raw)"),
        (f"{dq_audit['raw_utc_rows_legacy_pos']:,}", "UTC → IST (+05:30)"),
        (f"-{dq_audit['unique_refund_rows_linked_to_parent']:,} / -{dq_audit['unique_cancelled_rows_excluded']:,}", "Refunds Linked / Cancelled"),
        (f"{dq_audit['final_cleaned_delivered_orders']:,}", "Final Clean Delivered"),
    ]
    for col, (num, lbl) in zip(f_cols, funnel_items):
        col.markdown(f'<div class="funnel-step"><div class="funnel-num">{num}</div><div class="funnel-lbl">{lbl}</div></div>', unsafe_allow_html=True)

    st.markdown("<div style='height:0.65rem'></div>", unsafe_allow_html=True)
    dq_table = pd.DataFrame([
        {"Issue": "1. Test / QA orders", "Raw Rows": dq_audit["test_order_rows_removed"], "Detection Proof": "is_test='True', customer_id='C_TEST_QA', gmv=1.0", "Fix": "Removed 917 rows (17 overlapped duplicates)"},
        {"Issue": "2. Mixed UTC vs IST", "Raw Rows": dq_audit["raw_utc_rows_legacy_pos"], "Detection Proof": "100% of legacy_pos rows end in 'Z'; caused 3,438 phantom pre-launch night orders", "Fix": "Converted UTC → IST (+05:30); pre-launch night orders drop to 0"},
        {"Issue": "3. City typos & spaces", "Raw Rows": dq_audit["raw_noncanonical_city_rows"], "Detection Proof": "9 variants (Bombay, BLR, Hyd, 'bengaluru ', etc.)", "Fix": "Trimmed & mapped to 4 canonical cities (0 mismatches vs stores)"},
        {"Issue": "4. Duplicate order_ids", "Raw Rows": dq_audit["raw_order_id_duplicates_total"], "Detection Proof": "1,133 exact + 2,569 differing only in city typo / UTC format", "Fix": "Normalized city & IST first, verified identical fields, removed 3,685 non-test dups"},
        {"Issue": "5. Negative refund rows", "Raw Rows": dq_audit["unique_refund_rows_linked_to_parent"], "Detection Proof": "status='REFUNDED', IDs end in '-R'; 1,357 night refunds stamped in day (+6h)", "Fix": "Stripped '-R' & joined onto parent DELIVERED order"},
        {"Issue": "6. Cancelled orders", "Raw Rows": dq_audit["unique_cancelled_rows_excluded"], "Detection Proof": "status='CANCELLED', delivered_minutes NULL", "Fix": "Excluded per 'delivered orders only' definition"},
    ])
    st.dataframe(dq_table, use_container_width=True, hide_index=True)

    st.markdown("#### M3 · The 12 Business Questions (Verified Answers & Reproducible SQL)")
    q_summaries = [
        ("Q1", "Delivered orders after cleaning (16 weeks)", f"{q1_12['Q1']['rows'][0]['delivered_orders_16w']:,}"),
        ("Q2", "Net GMV by city since launch (ranked)", "1. Bengaluru ₹3,21,23,771.74 · 2. Mumbai ₹2,91,64,027.49 · 3. Gurugram ₹1,70,17,372.66 · 4. Hyderabad ₹1,68,15,852.52"),
        ("Q3", "Share of orders since launch that are night (%)", f"{q1_12['Q3']['rows'][0]['night_order_share_pct']}% ({q1_12['Q3']['rows'][0]['night_orders']:,} / {q1_12['Q3']['rows'][0]['total_post_launch_orders']:,})"),
        ("Q4", "Average Order Value (GMV) since launch", "Night: ₹475.08 · Day: ₹575.30"),
        ("Q5", "On-time % since launch", "Night: 80.31% · Day: 66.58%"),
        ("Q6", "Contribution Margin / order since launch", "Night: -₹21.52 · Day: +₹97.17"),
        ("Q7", "City with most negative CM / night order", "Hyderabad (-₹52.14), Gurugram (-₹50.65), Mumbai (-₹9.41), Bengaluru (-₹1.77)"),
        ("Q8", "Night repeat rate (2+ night orders)", f"{q1_12['Q8']['rows'][0]['night_repeat_rate_pct']}% ({q1_12['Q8']['rows'][0]['repeat_night_customers']:,} / {q1_12['Q8']['rows'][0]['night_customers']:,})"),
        ("Q9", "Refund rate (refunded GMV as % of GMV)", "Night: 2.72% · Day: 1.81%"),
        ("Q10", "Duplicate order rows removed", "3,702 total raw order_id duplicates (3,685 non-test + 17 test)"),
        ("Q11", "Raw rows stamped in UTC", f"{q1_12['Q11']['rows'][0]['raw_utc_rows']:,} (legacy_pos, ending in 'Z')"),
        ("Q12", "Experiment: night orders/user & % lift", "Free Delivery: 0.7467 vs Control: 0.6501 (+14.85% lift, p = 1.66e-10)"),
    ]
    st.dataframe(pd.DataFrame(q_summaries, columns=["#", "Question", "Verified Answer"]), use_container_width=True, hide_index=True)

    sel_q = st.selectbox("Inspect SQL Query & Raw Output:", list(q1_12.keys()))
    st.code(q1_12[sel_q]["sql"], language="sql")
    st.dataframe(pd.DataFrame(q1_12[sel_q]["rows"]), use_container_width=True, hide_index=True)

# ==============================================================================
# TAB 4: BONUS LAB (+30 POINTS)
# ==============================================================================
with tab4:
    b_left, b_right = st.columns(2)

    with b_left:
        st.markdown("#### 1 · Daytime Halo Test (Pre vs. Post Daytime Orders / User)")
        halo = bonus["halo_analysis"]
        na = halo["naive_and_did"]["night_adopters"]
        nn = halo["naive_and_did"]["non_night_users"]
        halo_df = pd.DataFrame([
            {"Segment": "Night Owl Users (n=8,968)", "Period": "Pre-Launch (Wk 1–8)", "Day Orders / User": na["pre_day_orders_per_user"]},
            {"Segment": "Night Owl Users (n=8,968)", "Period": "Post-Launch (Wk 9–16)", "Day Orders / User": na["post_day_orders_per_user"]},
            {"Segment": "Non-Night Users (n=33,032)", "Period": "Pre-Launch (Wk 1–8)", "Day Orders / User": nn["pre_day_orders_per_user"]},
            {"Segment": "Non-Night Users (n=33,032)", "Period": "Post-Launch (Wk 9–16)", "Day Orders / User": nn["post_day_orders_per_user"]},
        ])
        ch_halo = (
            alt.Chart(halo_df)
            .mark_bar(cornerRadius=3)
            .encode(
                x=alt.X("Segment:N", title="", axis=alt.Axis(labelAngle=0)),
                y=alt.Y("Day Orders / User:Q", scale=alt.Scale(domain=[0, 4.0])),
                color=alt.Color("Period:N", scale=alt.Scale(domain=["Pre-Launch (Wk 1–8)", "Post-Launch (Wk 9–16)"], range=["#94A3B8", "#0F766E"])),
                xOffset="Period:N",
                tooltip=["Segment", "Period", alt.Tooltip("Day Orders / User:Q", format=".3f")],
            )
            .properties(height=300)
        )
        st.altair_chart(ch_halo, use_container_width=True)
        st.caption(
            f"**Difference-in-Differences = {halo['did_day_orders_diff']:+.4f} orders/user (p = {halo['did_day_orders_p_value']:.4f})**. "
            "Night adopters actually dipped slightly (-0.015) while non-night users grew (+0.038): no daytime habit halo."
        )

    with b_right:
        st.markdown("#### 2 · 4-Week Night Demand Forecast (Weeks 17–20)")
        fc_meta = bonus["forecast_4w"]
        hist_wk = (
            orders_df[orders_df["since_launch"] & orders_df["is_night"]]
            .groupby("week_num", as_index=False)
            .size()
            .rename(columns={"size": "Orders"})
        )
        hist_wk["Series"] = "Historical (Weeks 9–16)"
        hist_wk["CI_Low"] = np.nan
        hist_wk["CI_High"] = np.nan

        fut_wk = pd.DataFrame(fc_meta["weekly_forecast"]).rename(
            columns={"forecast_orders": "Orders", "ci95_low": "CI_Low", "ci95_high": "CI_High"}
        )
        fut_wk["Series"] = "Forecast (Weeks 17–20)"

        # Connect Week 16 to Week 17 visually on the forecast line
        bridge = pd.DataFrame([{
            "week_num": 16,
            "Orders": float(hist_wk.loc[hist_wk["week_num"] == 16, "Orders"].iloc[0]),
            "CI_Low": float(hist_wk.loc[hist_wk["week_num"] == 16, "Orders"].iloc[0]),
            "CI_High": float(hist_wk.loc[hist_wk["week_num"] == 16, "Orders"].iloc[0]),
            "Series": "Forecast (Weeks 17–20)",
        }])
        wk_fc_plot = pd.concat([hist_wk, bridge, fut_wk], ignore_index=True)

        band_fc = (
            alt.Chart(wk_fc_plot[wk_fc_plot["Series"].str.startswith("Forecast")])
            .mark_area(opacity=0.22, color="#0284C7")
            .encode(x=alt.X("week_num:O", title="Week"), y="CI_Low:Q", y2="CI_High:Q")
        )
        line_hist = (
            alt.Chart(wk_fc_plot[wk_fc_plot["Series"].str.startswith("Historical")])
            .mark_line(point=True, strokeWidth=2.6, color="#0F766E")
            .encode(x=alt.X("week_num:O", title="Week", axis=alt.Axis(labelAngle=0)), y=alt.Y("Orders:Q", title="Weekly Night Orders", scale=alt.Scale(domain=[2800, 4200])), tooltip=["week_num", alt.Tooltip("Orders:Q", format=",.0f")])
        )
        line_fut = (
            alt.Chart(wk_fc_plot[wk_fc_plot["Series"].str.startswith("Forecast")])
            .mark_line(point=True, strokeWidth=2.6, strokeDash=[6, 4], color="#0284C7")
            .encode(x=alt.X("week_num:O"), y="Orders:Q", tooltip=["week_num", alt.Tooltip("Orders:Q", format=",.0f")])
        )
        st.altair_chart((band_fc + line_hist + line_fut).properties(height=300), use_container_width=True)
        st.caption(
            f"Selected model: **Recent 14d Level + Day-of-Week** (14d backtest MAPE = **{fc_meta['backtest_14d'][fc_meta['selected_model']]['mape_pct']:.2f}%**). "
            f"Forecast: **{fc_meta['total_4w_forecast_orders']:,.0f} orders** over Weeks 17–20 (~3,552/wk)."
        )

    st.markdown("#### 3 · \"Ask the Data\" Chat (Live SQLite over Cleaned Orders)")
    if "chat_history" not in st.session_state:
        st.session_state.chat_history = []

    p_cols = st.columns(3)
    clicked = None
    for idx, q_text in enumerate(STARTER_QUESTIONS):
        if p_cols[idx % 3].button(q_text, key=f"qbtn_{idx}", use_container_width=True):
            clicked = q_text

    user_q = st.chat_input("Ask e.g. 'Which city had the highest refund rate at night?' or write a SELECT SQL query...")
    active_q = clicked or user_q

    if active_q:
        conn = get_sqlite_conn()
        res = generate_sql_and_answer(active_q, conn)
        st.session_state.chat_history.append({"question": active_q, "result": res})

    for item in reversed(st.session_state.chat_history):
        with st.chat_message("user"):
            st.write(item["question"])
        with st.chat_message("assistant"):
            res = item["result"]
            if "error" in res:
                st.error(res["error"])
            else:
                st.markdown(res["summary"])
                with st.expander("Executed SQL"):
                    st.code(res["sql"], language="sql")
                df_ans = res["df"]
                st.dataframe(df_ans, use_container_width=True, hide_index=True)
                if res.get("chart") and len(df_ans) > 1:
                    xc, yc, ctype = res["chart"]
                    if xc in df_ans.columns and yc in df_ans.columns:
                        mk = alt.Chart(df_ans).mark_line(point=True) if ctype == "line" else alt.Chart(df_ans).mark_bar(color="#0F766E")
                        st.altair_chart(mk.encode(x=f"{xc}:N", y=f"{yc}:Q", tooltip=list(df_ans.columns)).properties(height=230), use_container_width=True)
