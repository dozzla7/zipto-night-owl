"""
Zippto Night Owl — Minimalist Executive Analytics Dashboard
Clean Swiss-grid UI with full Light/Dark mode parity, persistent step navigation,
zero decorative clutter, micro-animations on cards & charts, and full M1-M5 + Bonus Lab depth.
"""
import html as html_lib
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
    page_title="Zippto Night Owl · Profitability & Experiment Readout",
    layout="wide",
    initial_sidebar_state="collapsed",
)

TAB_OPTIONS = [
    "01 · Overview & Unit Economics",
    "02 · Experiment & Novelty",
    "03 · Data Audit & 12 Questions",
    "04 · Bonus Lab & Ask Data",
]


def get_palette(dark: bool) -> dict:
    if dark:
        return {
            "bg": "#0B0F14",
            "surface": "#121821",
            "surface_alt": "#1A222F",
            "border": "#243040",
            "text": "#F1F5F9",
            "muted": "#94A3B8",
            "grid": "#1E293B",
            "axis": "#94A3B8",
            "accent": "#38BDF8",
            "pos": "#10B981",
            "pos_bg": "rgba(16, 185, 129, 0.14)",
            "pos_text": "#34D399",
            "neg": "#F87171",
            "neg_bg": "rgba(248, 113, 113, 0.15)",
            "neg_text": "#FCA5A5",
            "neu_bg": "#1E293B",
            "neu_text": "#CBD5E1",
            "bar_neutral": "#475569",
            "bar_subtotal": "#E2E8F0",
            "hm_mid": "#1A222D",
            "shadow": "0 1px 3px rgba(0, 0, 0, 0.35)",
            "shadow_hover": "0 6px 18px rgba(0, 0, 0, 0.48)",
        }
    return {
        "bg": "#FAFAFA",
        "surface": "#FFFFFF",
        "surface_alt": "#F3F4F6",
        "border": "#E5E7EB",
        "text": "#111827",
        "muted": "#6B7280",
        "grid": "#F1F5F9",
        "axis": "#6B7280",
        "accent": "#0F766E",
        "pos": "#059669",
        "pos_bg": "#ECFDF5",
        "pos_text": "#065F46",
        "neg": "#DC2626",
        "neg_bg": "#FEF2F2",
        "neg_text": "#991B1B",
        "neu_bg": "#F3F4F6",
        "neu_text": "#4B5563",
        "bar_neutral": "#94A3B8",
        "bar_subtotal": "#1E293B",
        "hm_mid": "#F8FAFC",
        "shadow": "0 1px 2px rgba(17, 24, 39, 0.04)",
        "shadow_hover": "0 6px 16px rgba(17, 24, 39, 0.08)",
    }


def inject_theme_css(p: dict):
    st.markdown(
        f"""
        <style>
        :root {{
            --bg: {p['bg']};
            --surface: {p['surface']};
            --surface-alt: {p['surface_alt']};
            --border: {p['border']};
            --text: {p['text']};
            --muted: {p['muted']};
            --accent: {p['accent']};
            --pos: {p['pos']};
            --neg: {p['neg']};
        }}
        @keyframes fadeSlideUp {{
            from {{ opacity: 0; transform: translateY(8px); }}
            to   {{ opacity: 1; transform: translateY(0); }}
        }}
        @keyframes chartReveal {{
            from {{ opacity: 0; transform: translateY(6px) scale(0.992); }}
            to   {{ opacity: 1; transform: translateY(0) scale(1); }}
        }}
        .stApp, [data-testid="stAppViewContainer"], [data-testid="stMain"] {{
            background-color: var(--bg) !important;
            color: var(--text) !important;
        }}
        header[data-testid="stHeader"] {{
            background: transparent !important;
            height: 2.5rem !important;
        }}
        [data-testid="stMainBlockContainer"] {{
            padding-top: 3.5rem !important;
            padding-bottom: 2.5rem !important;
            padding-left: 2.2rem !important;
            padding-right: 2.2rem !important;
            max-width: 100% !important;
        }}
        h1, h2, h3, h4, p, span, label, .stMarkdown, .stCaption {{
            color: var(--text);
        }}
        [data-testid="stCaptionContainer"] p {{
            color: var(--muted) !important;
            font-size: 0.82rem !important;
        }}
        /* Selectboxes, Inputs, Popovers, Chevrons — complete Dark & Light parity */
        [data-baseweb="select"] > div,
        [data-baseweb="input"] > div,
        [data-testid="stChatInput"] textarea {{
            background-color: var(--surface) !important;
            border-color: var(--border) !important;
            color: var(--text) !important;
            border-radius: 8px !important;
            transition: border-color 0.2s ease;
        }}
        [data-baseweb="select"] span,
        [data-baseweb="select"] div,
        [data-baseweb="select"] input {{
            color: var(--text) !important;
        }}
        [data-baseweb="select"] svg {{
            fill: var(--text) !important;
            color: var(--text) !important;
        }}
        [data-baseweb="tag"] {{
            background-color: var(--surface-alt) !important;
            border: 1px solid var(--border) !important;
        }}
        [data-baseweb="tag"] span, [data-baseweb="tag"] svg {{
            color: var(--text) !important;
            fill: var(--text) !important;
        }}
        [data-baseweb="popover"],
        [data-baseweb="popover"] > div,
        [data-baseweb="menu"],
        [data-baseweb="menu"] ul {{
            background-color: var(--surface) !important;
            color: var(--text) !important;
            border: 1px solid var(--border) !important;
        }}
        [data-baseweb="menu"] li,
        [role="listbox"] li,
        [role="option"],
        [role="option"] * {{
            background-color: var(--surface) !important;
            color: var(--text) !important;
        }}
        [role="option"]:hover,
        [role="option"]:hover *,
        [role="option"][aria-selected="true"],
        [role="option"][aria-selected="true"] * {{
            background-color: var(--surface-alt) !important;
            color: var(--accent) !important;
        }}
        /* Expander — fix white-on-white focus/hover in Dark Mode */
        [data-testid="stExpander"] {{
            background-color: var(--surface) !important;
            border: 1px solid var(--border) !important;
            border-radius: 10px !important;
            margin-top: 0.45rem;
            overflow: hidden;
        }}
        [data-testid="stExpander"] details,
        [data-testid="stExpander"] summary,
        [data-testid="stExpander"] summary:focus,
        [data-testid="stExpander"] summary:active {{
            background-color: var(--surface) !important;
            color: var(--text) !important;
            font-weight: 600 !important;
        }}
        [data-testid="stExpander"] summary:hover {{
            background-color: var(--surface-alt) !important;
            color: var(--text) !important;
        }}
        [data-testid="stExpander"] summary svg {{
            fill: var(--text) !important;
            color: var(--text) !important;
        }}
        /* Persistent Section Tabs (styled st.radio for zero rerun reset) */
        .nav-tabs-wrap [data-testid="stRadio"] > div {{
            flex-direction: row !important;
            flex-wrap: wrap !important;
            gap: 0.45rem !important;
            border-bottom: 1px solid var(--border) !important;
            padding-bottom: 0.55rem !important;
            margin-bottom: 0.65rem !important;
        }}
        .nav-tabs-wrap [data-testid="stRadio"] label {{
            background-color: var(--surface) !important;
            border: 1px solid var(--border) !important;
            border-radius: 8px !important;
            padding: 0.38rem 0.85rem !important;
            margin: 0 !important;
            cursor: pointer !important;
            transition: background-color 0.18s ease, border-color 0.18s ease;
        }}
        .nav-tabs-wrap [data-testid="stRadio"] label:hover {{
            background-color: var(--surface-alt) !important;
            border-color: var(--accent) !important;
        }}
        .nav-tabs-wrap [data-testid="stRadio"] label:has(input:checked) {{
            background-color: var(--surface-alt) !important;
            border-color: var(--accent) !important;
        }}
        .nav-tabs-wrap [data-testid="stRadio"] label > div:first-child {{
            display: none !important;
        }}
        .nav-tabs-wrap [data-testid="stRadio"] label p {{
            font-size: 0.85rem !important;
            font-weight: 600 !important;
            color: var(--text) !important;
            margin: 0 !important;
        }}
        /* Radio & Buttons */
        [data-testid="stRadio"] label span, [data-testid="stRadio"] p {{
            color: var(--text) !important;
        }}
        .stButton > button {{
            background-color: var(--surface) !important;
            color: var(--text) !important;
            border: 1px solid var(--border) !important;
            border-radius: 8px !important;
            font-size: 0.82rem !important;
            font-weight: 500 !important;
            transition: transform 0.18s ease, border-color 0.18s ease, background-color 0.18s ease;
        }}
        .stButton > button:hover {{
            border-color: var(--accent) !important;
            background-color: var(--surface-alt) !important;
            transform: translateY(-1px);
        }}
        /* Code blocks & Chat messages in Dark Mode */
        [data-testid="stCode"], pre, code {{
            background-color: var(--surface-alt) !important;
            color: var(--text) !important;
            border-color: var(--border) !important;
        }}
        [data-testid="stChatMessage"] {{
            background-color: var(--surface) !important;
            border: 1px solid var(--border) !important;
            border-radius: 10px !important;
            padding: 0.75rem 1rem !important;
        }}
        /* Vega Chart Container + Toolbar Dark Parity + Overflow Clipping Fix */
        [data-testid="stVegaLiteChart"] {{
            animation: chartReveal 0.42s cubic-bezier(0.22, 1, 0.36, 1) both;
            background: var(--surface);
            border: 1px solid var(--border);
            border-radius: 12px;
            padding: 0.65rem 0.65rem 0.35rem 0.65rem;
            box-shadow: {p['shadow']};
            overflow: hidden !important;
            box-sizing: border-box !important;
            transition: box-shadow 0.25s ease;
        }}
        [data-testid="stVegaLiteChart"]:hover {{
            box-shadow: {p['shadow_hover']};
        }}
        [data-testid="stElementToolbar"],
        [data-testid="stElementToolbar"] > div {{
            background-color: var(--surface-alt) !important;
            border: 1px solid var(--border) !important;
            border-radius: 8px !important;
        }}
        [data-testid="stElementToolbar"] button,
        [data-testid="stElementToolbar"] svg {{
            color: var(--text) !important;
            fill: var(--text) !important;
        }}
        /* Custom Editorial Typography & Cards */
        .top-title {{
            font-size: 1.48rem;
            font-weight: 700;
            letter-spacing: -0.025em;
            color: var(--text);
            margin: 0;
            line-height: 1.25;
        }}
        .top-meta {{ font-size: 0.84rem; color: var(--muted); margin-top: 3px; }}
        .verdict-bar {{
            background: var(--surface);
            border: 1px solid var(--border);
            border-left: 3px solid var(--accent);
            border-radius: 10px;
            padding: 0.75rem 1rem;
            margin: 0.6rem 0 0.85rem 0;
            font-size: 0.88rem;
            line-height: 1.5;
            color: var(--text);
            box-shadow: {p['shadow']};
            animation: fadeSlideUp 0.35s ease both;
        }}
        .step-header {{
            font-size: 0.72rem;
            font-weight: 700;
            text-transform: uppercase;
            letter-spacing: 0.08em;
            color: var(--muted);
            margin: 0.45rem 0 0.45rem 0;
        }}
        .step-title {{ font-size: 1.0rem; font-weight: 600; color: var(--text); margin: 0 0 0.35rem 0; }}
        .kpi-card {{
            background: var(--surface);
            border: 1px solid var(--border);
            border-radius: 11px;
            padding: 0.8rem 0.9rem;
            min-height: 108px;
            display: flex;
            flex-direction: column;
            justify-content: space-between;
            box-shadow: {p['shadow']};
            animation: fadeSlideUp 0.4s cubic-bezier(0.22, 1, 0.36, 1) both;
            transition: transform 0.2s ease, box-shadow 0.2s ease, border-color 0.2s ease;
        }}
        .kpi-card:hover {{
            transform: translateY(-2px);
            box-shadow: {p['shadow_hover']};
            border-color: var(--accent);
        }}
        .kpi-pos {{ border-top: 2.5px solid {p['pos']}; }}
        .kpi-neg {{ border-top: 2.5px solid {p['neg']}; }}
        .kpi-label {{ font-size: 0.7rem; font-weight: 600; text-transform: uppercase; letter-spacing: 0.05em; color: var(--muted); white-space: nowrap; }}
        .kpi-value {{ font-size: 1.32rem; font-weight: 700; color: var(--text); line-height: 1.2; white-space: nowrap; margin: 0.25rem 0; }}
        .kpi-value.pos {{ color: {p['pos']}; }}
        .kpi-value.neg {{ color: {p['neg']}; }}
        .kpi-sub {{ font-size: 0.73rem; color: var(--muted); line-height: 1.3; }}
        .note-strip {{
            background: var(--surface-alt);
            border: 1px solid var(--border);
            border-radius: 8px;
            padding: 0.55rem 0.8rem;
            font-size: 0.81rem;
            color: var(--text);
            margin-top: 0.45rem;
            line-height: 1.42;
        }}
        .srm-badge {{
            display: flex;
            align-items: center;
            justify-content: space-between;
            flex-wrap: wrap;
            gap: 0.5rem;
            background: {p['pos_bg']};
            border: 1px solid {p['pos']};
            color: {p['pos_text']};
            border-radius: 9px;
            padding: 0.6rem 0.95rem;
            font-size: 0.85rem;
            font-weight: 600;
            margin-bottom: 0.9rem;
            animation: fadeSlideUp 0.35s ease both;
        }}
        .funnel-step {{
            background: var(--surface);
            border: 1px solid var(--border);
            border-radius: 10px;
            padding: 0.65rem 0.55rem;
            text-align: center;
            min-height: 82px;
            display: flex;
            flex-direction: column;
            justify-content: center;
            box-shadow: {p['shadow']};
            transition: transform 0.18s ease, border-color 0.18s ease;
        }}
        .funnel-step:hover {{ transform: translateY(-2px); border-color: var(--accent); }}
        .funnel-num {{ font-size: 1.05rem; font-weight: 700; color: var(--text); white-space: nowrap; }}
        .funnel-lbl {{ font-size: 0.71rem; font-weight: 500; color: var(--muted); margin-top: 4px; line-height: 1.25; }}
        .tbl-wrap {{
            width: 100%;
            overflow-x: auto;
            border: 1px solid var(--border);
            border-radius: 10px;
            background: var(--surface);
            margin-bottom: 0.85rem;
        }}
        .tbl-scroll {{ max-height: 390px; overflow-y: auto; }}
        table.clean-tbl {{
            width: 100%;
            border-collapse: collapse;
            background: var(--surface);
            font-size: 0.84rem;
        }}
        table.clean-tbl th {{
            position: sticky;
            top: 0;
            background: var(--surface-alt);
            color: var(--muted);
            font-weight: 600;
            font-size: 0.75rem;
            text-transform: uppercase;
            letter-spacing: 0.04em;
            padding: 9px 11px;
            text-align: left;
            border-bottom: 1px solid var(--border);
            white-space: nowrap;
            z-index: 1;
        }}
        table.clean-tbl td {{
            padding: 8px 11px;
            border-bottom: 1px solid var(--border);
            color: var(--text);
            vertical-align: top;
            transition: background-color 0.15s ease;
        }}
        table.clean-tbl tr:hover td {{ background-color: var(--surface-alt); }}
        table.clean-tbl tr:last-child td {{ border-bottom: none; }}
        .num-cell {{ text-align: right !important; font-variant-numeric: tabular-nums; white-space: nowrap; }}
        .pill-pos {{ display: inline-block; background: {p['pos_bg']}; color: {p['pos_text']}; font-weight: 600; font-size: 0.75rem; padding: 2px 9px; border-radius: 999px; white-space: nowrap; }}
        .pill-neg {{ display: inline-block; background: {p['neg_bg']}; color: {p['neg_text']}; font-weight: 600; font-size: 0.75rem; padding: 2px 9px; border-radius: 999px; white-space: nowrap; }}
        .pill-neu {{ display: inline-block; background: {p['neu_bg']}; color: {p['neu_text']}; font-weight: 500; font-size: 0.75rem; padding: 2px 9px; border-radius: 999px; white-space: nowrap; }}
        </style>
        """,
        unsafe_allow_html=True,
    )


def style_altair(chart: alt.Chart, p: dict) -> alt.Chart:
    return (
        chart.properties(autosize=alt.AutoSizeParams(type="fit", contains="padding"))
        .configure_view(stroke=None, fill="transparent")
        .configure(background="transparent")
        .configure_axis(
            labelColor=p["axis"],
            titleColor=p["axis"],
            gridColor=p["grid"],
            domainColor=p["border"],
            tickColor=p["border"],
            labelFontSize=11,
            titleFontSize=11,
        )
        .configure_legend(
            labelColor=p["text"],
            titleColor=p["muted"],
            labelFontSize=11,
        )
    )


def render_html_table(
    df: pd.DataFrame,
    pal: dict,
    formats: dict = None,
    margin_cols: list = None,
    right_align_cols: list = None,
    scrollable: bool = False,
):
    formats = formats or {}
    margin_cols = set(margin_cols or [])
    right_align_cols = set(right_align_cols or [])

    ths = []
    for c in df.columns:
        cls = ' class="num-cell"' if (c in right_align_cols or c in margin_cols) else ""
        ths.append(f"<th{cls}>{html_lib.escape(str(c))}</th>")

    trs = []
    for _, row in df.iterrows():
        tds = []
        for c in df.columns:
            val = row[c]
            style = ""
            cls = ""
            if c in margin_cols and pd.notna(val):
                color = pal["pos"] if float(val) >= 0 else pal["neg"]
                style = f' style="color:{color};font-weight:700"'
                cls = ' class="num-cell"'
            elif c in right_align_cols:
                cls = ' class="num-cell"'

            if pd.isna(val):
                txt = "—"
            elif c in formats:
                txt = formats[c].format(val)
            else:
                txt = str(val)
            tds.append(f"<td{cls}{style}>{html_lib.escape(txt)}</td>")
        trs.append("<tr>" + "".join(tds) + "</tr>")

    wrap_cls = "tbl-wrap tbl-scroll" if scrollable else "tbl-wrap"
    st.markdown(
        f'<div class="{wrap_cls}"><table class="clean-tbl"><thead><tr>{"".join(ths)}</tr></thead>'
        f'<tbody>{"".join(trs)}</tbody></table></div>',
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


def kpi_html(label: str, value: str, sub: str, tone: str = "neutral", delay_ms: int = 0) -> str:
    card_cls = "kpi-card"
    val_cls = "kpi-value"
    if tone == "pos":
        card_cls += " kpi-pos"
        val_cls += " pos"
    elif tone == "neg":
        card_cls += " kpi-neg"
        val_cls += " neg"
    return (
        f'<div class="{card_cls}" style="animation-delay:{delay_ms}ms">'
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
    post_weeks = sorted([w for w in sel_weeks if w >= 9])
    sn = store_nights_df.copy()
    sn["week_num"] = ((pd.to_datetime(sn["ist_date"]) - pd.Timestamp("2026-08-03")).dt.days // 7) + 1
    sn_filt = sn[sn["city"].isin(sel_cities) & sn["week_num"].isin(post_weeks)].copy()

    if (not includes_night) or (len(post_weeks) == 0):
        out = stores_dim[stores_dim["city"].isin(sel_cities)][["store_id", "city", "night_enabled_bool"]].copy()
        out["zero_order_nights"] = 0
        out["total_store_cost"] = 0.0
        return out

    if sel_exp_group == "All":
        grp = (
            sn_filt.groupby("store_id", as_index=False)
            .agg(
                zero_order_nights=("night_orders", lambda s: int((s == 0).sum())),
                total_store_cost=("night_store_cost", "sum"),
            )
        )
    else:
        night_sub = filtered_df[filtered_df["since_launch"] & filtered_df["is_night"]]
        grp_cost = (
            night_sub.groupby("store_id", as_index=False)["night_store_cost_allocated"]
            .sum()
            .rename(columns={"night_store_cost_allocated": "total_store_cost"})
        )
        sn_counts = night_sub.groupby(["store_id", "ist_date"]).size().reset_index(name="arm_orders")
        sn_m = sn_filt.merge(sn_counts, on=["store_id", "ist_date"], how="left")
        sn_m["arm_orders"] = sn_m["arm_orders"].fillna(0)
        z_cnt = (
            sn_m.groupby("store_id", as_index=False)["arm_orders"]
            .apply(lambda s: int((s == 0).sum()))
            .rename(columns={"arm_orders": "zero_order_nights"})
        )
        grp = z_cnt.merge(grp_cost, on="store_id", how="left").fillna({"total_store_cost": 0.0})

    out = stores_dim[stores_dim["city"].isin(sel_cities)][["store_id", "city", "night_enabled_bool"]].merge(
        grp, on="store_id", how="left"
    )
    out["zero_order_nights"] = out["zero_order_nights"].fillna(0).astype(int)
    out["total_store_cost"] = out["total_store_cost"].fillna(0.0)
    return out


def sql_df_formats(df: pd.DataFrame):
    fmt_map = {}
    right_cols = []
    margin_cols = []
    for col in df.columns:
        cl = col.lower()
        if any(k in cl for k in ["pct", "rate", "lift"]):
            fmt_map[col] = "{:.2f}%"
            right_cols.append(col)
        elif "orders_per_user" in cl:
            fmt_map[col] = "{:.4f}"
            right_cols.append(col)
        elif "orders_per_night" in cl:
            fmt_map[col] = "{:.1f}"
            right_cols.append(col)
        elif cl in ("orders", "assigned_users", "total_orders", "active_customers", "week_num", "hour_ist"):
            fmt_map[col] = "{:,}"
            right_cols.append(col)
        elif any(k in cl for k in ["total_full_cm", "net_gmv", "gross_gmv", "refunded_gmv"]):
            fmt_map[col] = "₹{:,.0f}"
            right_cols.append(col)
            if "cm" in cl:
                margin_cols.append(col)
        elif any(k in cl for k in ["gmv", "aov", "discount", "cm", "rev"]):
            fmt_map[col] = "₹{:,.2f}"
            right_cols.append(col)
            if "cm" in cl:
                margin_cols.append(col)
    return fmt_map, right_cols, margin_cols


orders_df, store_nights_df, stores_dim, forecast_daily, dq_audit, q1_12, ue, exp_out, bonus = load_all_data()

# --- Top Header + Light/Dark Theme Switch ---
h_left, h_right = st.columns([5.2, 1.0])
with h_right:
    dark_mode = st.toggle("Dark Mode", value=False, key="dark_mode_toggle")
pal = get_palette(dark_mode)
inject_theme_css(pal)

with h_left:
    st.markdown(
        """
        <div class="top-title">Zippto Night Owl — Profitability &amp; Experiment Readout</div>
        <div class="top-meta">16-Week Order Audit (3 Aug – 22 Nov 2026) · 316,981 Cleaned Delivered Orders · 42,000 Experiment Users</div>
        """,
        unsafe_allow_html=True,
    )

st.markdown(
    """
    <div class="verdict-bar">
      <b>Executive Summary:</b> Night Owl currently loses <b>-₹21.52/order (-₹6.32 L over 8w)</b>, even though variable margins are healthy (<b>+₹48.71/order</b>). Losses stem from two fixable levers: <b>free night delivery</b> (whose +14.85% lift faded to -0.03% by Week 16 with zero daytime halo) and <b>low store density in Gurugram &amp; Hyderabad</b>. Charging the ₹25 fee keeps <b>Bengaluru &amp; Mumbai profitable</b>; pausing or hub-consolidating Gurugram &amp; Hyderabad eliminates the remaining loss.
    </div>
    """,
    unsafe_allow_html=True,
)

# --- Persistent 4-Filter Global Bar ---
f1, f2, f3, f4, f5 = st.columns([1.32, 0.95, 1.05, 1.23, 0.9])
with f1:
    timeframe = st.selectbox(
        "Timeframe",
        ["Post-Launch (Wk 9–16)", "All 16 Weeks", "Pre-Launch (Wk 1–8)"],
        index=0,
    )
avail_weeks = (
    list(range(9, 17)) if timeframe.startswith("Post")
    else (list(range(1, 9)) if timeframe.startswith("Pre") else list(range(1, 17)))
)
with f2:
    sel_weeks_raw = st.multiselect("Specific Weeks", avail_weeks, default=[], placeholder="All in range")
    sel_weeks = sel_weeks_raw if sel_weeks_raw else avail_weeks
with f3:
    all_cities = ["Bengaluru", "Mumbai", "Gurugram", "Hyderabad"]
    sel_cities_raw = st.multiselect("City", all_cities, default=[], placeholder="All 4 Cities")
    sel_cities = sel_cities_raw if sel_cities_raw else all_cities
with f4:
    hour_opts = [
        "All Hours",
        "Night (00:00–04:00 IST)",
        "Day (04:00–24:00 IST)",
        "00-04 Night (₹58 rider)",
        "04-06 Early AM (₹42 rider)",
        "06-22 Day (₹34 rider)",
        "22-24 Late Eve (₹42 rider)",
    ]
    sel_hour_opt = st.selectbox("Hour Band", hour_opts, index=0)
with f5:
    sel_exp_group = st.selectbox("Experiment Group", ["All", "free_delivery", "control"], index=0)

# Apply global filters
mask = orders_df["week_num"].isin(sel_weeks) & orders_df["city"].isin(sel_cities)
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

# --- Persistent Step Navigation (stays on active section across reruns & chat clicks) ---
st.markdown('<div class="nav-tabs-wrap">', unsafe_allow_html=True)
active_tab = st.radio(
    "Section",
    TAB_OPTIONS,
    horizontal=True,
    label_visibility="collapsed",
    key="nav_tabs",
)
st.markdown('</div>', unsafe_allow_html=True)

# ==============================================================================
# TAB 1: OVERVIEW & UNIT ECONOMICS (M5 + M2)
# ==============================================================================
if active_tab == TAB_OPTIONS[0]:
    if len(filtered) == 0:
        st.warning("No delivered orders match the current filters (for example, 04:00–06:00 IST has 0 orders in Zippto's schedule). Try another Hour Band or Timeframe.")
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
            night_rep_sub = "Night excluded (Overall: 85.7%)"

        if len(night_sub) > 0 and len(day_sub) > 0:
            n_cm_sub = (float(night_sub["cm_variable"].sum()) - total_store_cost) / len(night_sub)
            d_cm_sub = float(day_sub["cm_variable"].mean())
            ord_sub = f"Night {len(night_sub):,} ({100*len(night_sub)/n_orders:.1f}%) · Day {len(day_sub):,}"
            aov_sub = f"Night ₹{night_sub['gmv'].mean():.0f} vs Day ₹{day_sub['gmv'].mean():.0f}"
            cm_sub = f"Night ₹{n_cm_sub:+.2f} vs Day ₹{d_cm_sub:+.2f}"
            ot_sub = f"Night {100*night_sub['on_time'].mean():.1f}% vs Day {100*day_sub['on_time'].mean():.1f}%"
        elif len(night_sub) > 0:
            ord_sub = "Night window (00:00–04:00 IST)"
            aov_sub = f"Disc ₹{filtered['discount'].mean():.1f} · Fee ₹{filtered['delivery_fee'].mean():.1f}"
            cm_sub = f"Var ₹{total_var_cm/n_orders:+.2f} · Store -₹{total_store_cost/n_orders:.2f}"
            ot_sub = f"{int(filtered['on_time'].sum()):,} within {filtered['promised_minutes'].mean():.0f}m SLA"
        else:
            ord_sub = "Day window (04:00–24:00 IST)"
            aov_sub = f"Disc ₹{filtered['discount'].mean():.1f} · Fee ₹{filtered['delivery_fee'].mean():.1f}"
            cm_sub = f"Total CM {fmt_inr_compact(total_full_cm)}"
            ot_sub = f"{int(filtered['on_time'].sum()):,} within {filtered['promised_minutes'].mean():.0f}m SLA"

        # Step 1: Key Metrics
        st.markdown('<div class="step-header">Step 1 · Headline Performance</div>', unsafe_allow_html=True)
        k1, k2, k3, k4, k5, k6 = st.columns(6)
        k1.markdown(kpi_html("Delivered Orders", f"{n_orders:,}", ord_sub, delay_ms=0), unsafe_allow_html=True)
        k2.markdown(kpi_html("Net GMV", fmt_inr_compact(net_gmv), f"Gross {fmt_inr_compact(gross_gmv)} · Ref {fmt_inr_compact(refund_gmv)}", delay_ms=45), unsafe_allow_html=True)
        k3.markdown(kpi_html("AOV (GMV)", f"₹{aov:,.2f}", aov_sub, delay_ms=90), unsafe_allow_html=True)
        cm_tone = "pos" if cm_per_order >= 0 else "neg"
        k4.markdown(kpi_html("Margin / Order", f"₹{cm_per_order:+,.2f}", cm_sub, tone=cm_tone, delay_ms=135), unsafe_allow_html=True)
        k5.markdown(kpi_html("Night Repeat Rate", night_rep_val, night_rep_sub, delay_ms=180), unsafe_allow_html=True)
        k6.markdown(kpi_html("On-Time %", f"{ontime_pct:.1f}%", ot_sub, delay_ms=225), unsafe_allow_html=True)

        st.markdown('<div class="step-header" style="margin-top:1.1rem">Step 2 · Where Margin Comes From &amp; Where It Leaks</div>', unsafe_allow_html=True)
        c_left, c_right = st.columns([1.05, 1.0])

        with c_left:
            st.markdown('<div class="step-title">Margin Build-Up Waterfall (Per Order)</div>', unsafe_allow_html=True)
            wf_slice_opt = "Filtered Slice"
            if len(night_sub) > 0 and len(day_sub) > 0:
                wf_slice_opt = st.radio(
                    "Waterfall slice",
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
            disc_o = float(wf_src["discount"].mean())
            gm22_o = float((0.22 * (wf_src["gmv"] - wf_src["discount"])).mean())
            fee_o = float(wf_src["delivery_fee"].mean())
            net_rev_o = gm22_o + fee_o
            rider_o = float(wf_src["rider_cost_per_order"].mean())
            pkg_o = float(wf_src["packaging_cost"].mean())
            cm_o = net_rev_o - rider_o - pkg_o - wf_store_ord

            wf_steps = [
                ("1. 22% Margin", 0.0, gm22_o, gm22_o, "Positive"),
                ("2. +Deliv Fee", gm22_o, net_rev_o, fee_o, "Positive"),
                ("3. Net Revenue", 0.0, net_rev_o, net_rev_o, "Subtotal"),
                ("4. -Rider Pay", net_rev_o - rider_o, net_rev_o, -rider_o, "Cost"),
                ("5. -Packaging", net_rev_o - rider_o - pkg_o, net_rev_o - rider_o, -pkg_o, "Cost"),
                ("6. -Store Cost", cm_o, net_rev_o - rider_o - pkg_o, -wf_store_ord, "Cost"),
                ("7. Margin/Ord", min(0.0, cm_o), max(0.0, cm_o), cm_o, "Positive" if cm_o >= 0 else "Negative"),
            ]
            wf_df = pd.DataFrame(wf_steps, columns=["Step", "y0", "y1", "Delta", "Type"])
            wf_df["Label"] = wf_df["Delta"].map(lambda x: f"₹{x:+.1f}" if abs(x) < 10 else f"₹{x:+.0f}")
            wf_df["y_top"] = wf_df[["y0", "y1"]].max(axis=1)
            wf_df["zero"] = 0.0

            y_min_val = min(-35.0, float(wf_df["y0"].min()) - 18.0)
            y_max_val = max(155.0, float(wf_df["y1"].max()) + 22.0)

            color_scale = alt.Scale(
                domain=["Subtotal", "Positive", "Cost", "Negative"],
                range=[pal["bar_subtotal"], pal["pos"], pal["neg"], pal["neg"]],
            )
            hover_wf = alt.selection_point(on="pointerover", fields=["Step"], empty=False)
            wf_base = alt.Chart(wf_df)
            bars = wf_base.mark_bar(cornerRadius=4, size=32).encode(
                x=alt.X("Step:N", sort=None, title="", axis=alt.Axis(labelAngle=-18, labelOverlap=False, labelLimit=130)),
                y=alt.Y("y0:Q", title="₹ per Order", scale=alt.Scale(domain=[y_min_val, y_max_val])),
                y2="y1:Q",
                color=alt.Color("Type:N", scale=color_scale, legend=None),
                opacity=alt.condition(hover_wf, alt.value(1.0), alt.value(0.88)),
                tooltip=["Step", alt.Tooltip("Delta:Q", format="+.2f", title="₹ / Order")],
            ).add_params(hover_wf)
            txt = wf_base.mark_text(dy=-8, fontSize=11, fontWeight="bold", color=pal["text"]).encode(
                x=alt.X("Step:N", sort=None),
                y="y_top:Q",
                text="Label:N",
            )
            zero_ln = wf_base.mark_rule(color=pal["muted"], strokeDash=[3, 3]).encode(y="zero:Q")
            wf_chart = style_altair((bars + txt + zero_ln).properties(height=305), pal)
            wf_spec = wf_chart.to_dict()
            wf_spec.pop("datasets", None)
            wf_spec["data"] = {"values": wf_df.to_dict(orient="records")}
            for layer in wf_spec.get("layer", []):
                layer.pop("data", None)
            wf_key = f"wf_{dark_mode}_{wf_slice_opt}_{n_orders}_{sel_exp_group}_{'-'.join(sel_cities)}"
            st.vega_lite_chart(wf_spec, use_container_width=True, key=wf_key)
            st.markdown(
                f'<div class="note-strip"><b>Takeaway:</b> Avg GMV ₹{gmv_o:.2f} − Discount ₹{disc_o:.2f} yields ₹{gm22_o:.2f} goods margin (+ ₹{fee_o:.2f} fee = <b>₹{net_rev_o:.2f} net rev</b>). After rider (₹{rider_o:.0f}) and bag (₹{pkg_o:.0f}), variable margin is <b>₹{net_rev_o - rider_o - pkg_o:+.2f}</b>; store fixed cost (-₹{wf_store_ord:.2f}) brings net margin to <b>₹{cm_o:+.2f}/order</b>.</div>',
                unsafe_allow_html=True,
            )

        with c_right:
            st.markdown('<div class="step-title">Margin / Order by City × Hour Band</div>', unsafe_allow_html=True)
            hm_grp = (
                filtered.groupby(["city", "hour_band"], as_index=False)
                .agg(orders=("order_id", "count"), var_cm=("cm_variable", "sum"))
            )
            city_sc = store_ctx.groupby("city", as_index=False)["total_store_cost"].sum()
            hm_grp = hm_grp.merge(city_sc, on="city", how="left")
            hm_grp["sc_band"] = np.where(hm_grp["hour_band"].str.startswith("00-04"), hm_grp["total_store_cost"], 0.0)
            hm_grp["cm_per_order"] = (hm_grp["var_cm"] - hm_grp["sc_band"]) / hm_grp["orders"]
            hm_grp["cm_lbl"] = hm_grp["cm_per_order"].map(lambda v: f"₹{v:+.1f}")
            short_band = {
                "00-04 Night (₹58)": "00–04 Night",
                "04-06 Early AM (₹42)": "04–06 AM",
                "06-22 Day (₹34)": "06–22 Day",
                "22-24 Late Eve (₹42)": "22–24 Eve",
            }
            hm_grp["Band"] = hm_grp["hour_band"].map(lambda b: short_band.get(b, b))
            band_order = [b for b in ["00–04 Night", "04–06 AM", "06–22 Day", "22–24 Eve"] if b in hm_grp["Band"].values]

            hover_hm = alt.selection_point(on="pointerover", fields=["city", "Band"], empty=False)
            hm_base = alt.Chart(hm_grp).encode(
                x=alt.X("Band:N", sort=band_order, title="Rider Tiers: 00–04 (₹58) · 06–22 (₹34) · 22–24 (₹42)", axis=alt.Axis(labelAngle=0, labelOverlap=False, labelLimit=120)),
                y=alt.Y("city:N", sort=["Bengaluru", "Mumbai", "Gurugram", "Hyderabad"], title=""),
            )
            hm_rect = hm_base.mark_rect(cornerRadius=5, stroke=pal["surface"], strokeWidth=2).encode(
                color=alt.Color(
                    "cm_per_order:Q",
                    title="Margin / Order (₹)",
                    scale=alt.Scale(domainMid=0, domain=[-60, 110], range=[pal["neg"], pal["hm_mid"], pal["pos"]]),
                    legend=alt.Legend(orient="bottom", direction="horizontal", gradientLength=210),
                ),
                opacity=alt.condition(hover_hm, alt.value(1.0), alt.value(0.92)),
                tooltip=["city", "hour_band", "orders", alt.Tooltip("cm_per_order:Q", format="+.2f", title="Margin / Order (₹)")],
            ).add_params(hover_hm)
            hm_text = hm_base.mark_text(fontSize=12, fontWeight="bold").encode(
                text="cm_lbl:N",
                color=alt.condition(
                    "datum.cm_per_order < -18 || datum.cm_per_order > 55",
                    alt.value("#FFFFFF"),
                    alt.value(pal["text"]),
                ),
            )
            hm_key = f"hm_{dark_mode}_{n_orders}_{sel_hour_opt}_{sel_exp_group}"
            st.altair_chart(style_altair((hm_rect + hm_text).properties(height=345), pal), use_container_width=True, key=hm_key)
            st.markdown(
                '<div class="note-strip"><b>Takeaway:</b> Day orders (+₹98/order) are profitable across every city. At night, Bengaluru (-₹1.8) and Mumbai (-₹9.4) are near break-even, whereas Hyderabad (-₹52.1) and Gurugram (-₹50.7) generate 84% of losses.</div>',
                unsafe_allow_html=True,
            )

        with st.expander("Methodology & Formula Breakdown (M2 Unit Economics & Refund Sensitivity)"):
            n_ue = ue["overall"]["Night"]
            d_ue = ue["overall"]["Day"]
            st.markdown(
                f"- **Cost Sheet Formula:** `Net Revenue = 22% × (GMV − Discount) + Delivery Fee`, minus rider pay (`₹58` 00–04h / `₹42` 22–24h / `₹34` 06–22h), packaging (`₹7`), and night store cost (`₹2,300` per night-enabled store-night, including zero-order nights).\n"
                f"- **Post-Launch Totals:** Night (`29,343` orders) = **₹{n_ue['full_cm_per_order']:+.2f}/order** (`₹{n_ue['total_full_cm_inr']:,.0f}` total); Day (`144,383` orders) = **₹{d_ue['full_cm_per_order']:+.2f}/order** (`₹{d_ue['total_full_cm_inr']:,.0f}` total).\n"
                f"- **Refund Sensitivity on Night Margin:** Cost-sheet standard **₹{n_ue['full_cm_per_order']:.2f}** → 22% refund margin loss **₹{n_ue['full_cm_adj22_per_order']:.2f}** → conservative 100% refund hit **₹{n_ue['full_cm_adj100_per_order']:.2f}**."
            )

        # Step 3: City -> Store Drill-Down (100% Theme-consistent HTML tables)
        st.markdown('<div class="step-header" style="margin-top:1.1rem">Step 3 · City &amp; Store Drill-Down</div>', unsafe_allow_html=True)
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

        city_tbl = (
            store_tbl.groupby("city", as_index=False)
            .agg(
                Night_Stores=("night_enabled_bool", "sum"),
                Orders=("Orders", "sum"),
                Net_GMV=("Net_GMV", "sum"),
                Zero_Order_Nights=("zero_order_nights", "sum"),
                Total_Store_Cost=("total_store_cost", "sum"),
                Var_CM=("Var_CM", "sum"),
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
        city_show = city_tbl[[
            "city", "Night_Stores", "Orders", "Net_GMV", "Zero_Order_Nights",
            "Total_Store_Cost", "Margin/Order", "On-Time %",
        ]].rename(columns={
            "city": "City",
            "Night_Stores": "Night Stores",
            "Net_GMV": "Net GMV (₹)",
            "Zero_Order_Nights": "0-Ord Nights",
            "Total_Store_Cost": "Store Cost (₹)",
        }).sort_values("Margin/Order", ascending=False)

        render_html_table(
            city_show,
            pal,
            formats={
                "Night Stores": "{:,}",
                "Orders": "{:,}",
                "Net GMV (₹)": "₹{:,.0f}",
                "0-Ord Nights": "{:,}",
                "Store Cost (₹)": "₹{:,.0f}",
                "Margin/Order": "₹{:+.2f}",
                "On-Time %": "{:.1f}%",
            },
            margin_cols=["Margin/Order"],
            right_align_cols=["Night Stores", "Orders", "Net GMV (₹)", "0-Ord Nights", "Store Cost (₹)", "On-Time %"],
        )

        with st.expander("Expand Store-Level Breakdown (All 28 Stores · Click to Inspect)", expanded=False):
            sc1, sc2 = st.columns(2)
            with sc1:
                drill_city = st.selectbox("Filter by City", ["All Cities (28 Stores)"] + sel_cities, key="drill_city_sel")
            with sc2:
                sort_opt = st.selectbox(
                    "Sort Stores By",
                    ["City & Store ID", "Margin/Order (Worst First)", "Margin/Order (Best First)", "Orders (High to Low)", "On-Time % (High to Low)"],
                    key="drill_sort_sel",
                )
            st_sub = store_tbl if drill_city.startswith("All") else store_tbl[store_tbl["city"] == drill_city]
            if sel_hour_opt.startswith("Night") or sel_hour_opt.startswith("00-04"):
                st_sub = st_sub[st_sub["night_enabled_bool"] | (st_sub["Orders"] > 0)]

            st_show = st_sub[[
                "store_id", "city", "Night Enabled", "Orders", "Net_GMV",
                "zero_order_nights", "total_store_cost", "Margin/Order", "On_Time_Pct",
            ]].rename(columns={
                "store_id": "Store ID",
                "city": "City",
                "Night Enabled": "Night",
                "Net_GMV": "Net GMV (₹)",
                "zero_order_nights": "0-Ord Nights",
                "total_store_cost": "Store Cost (₹)",
                "On_Time_Pct": "On-Time %",
            })

            if sort_opt == "Margin/Order (Worst First)":
                st_show = st_show.sort_values("Margin/Order", ascending=True)
            elif sort_opt == "Margin/Order (Best First)":
                st_show = st_show.sort_values("Margin/Order", ascending=False)
            elif sort_opt == "Orders (High to Low)":
                st_show = st_show.sort_values("Orders", ascending=False)
            elif sort_opt == "On-Time % (High to Low)":
                st_show = st_show.sort_values("On-Time %", ascending=False)
            else:
                st_show = st_show.sort_values(["City", "Store ID"])

            render_html_table(
                st_show,
                pal,
                formats={
                    "Orders": "{:,}",
                    "Net GMV (₹)": "₹{:,.0f}",
                    "0-Ord Nights": "{:,}",
                    "Store Cost (₹)": "₹{:,.0f}",
                    "Margin/Order": "₹{:+.2f}",
                    "On-Time %": "{:.1f}%",
                },
                margin_cols=["Margin/Order"],
                right_align_cols=["Orders", "Net GMV (₹)", "0-Ord Nights", "Store Cost (₹)", "On-Time %"],
                scrollable=True,
            )

# ==============================================================================
# TAB 2: EXPERIMENT & NOVELTY (M4)
# ==============================================================================
elif active_tab == TAB_OPTIONS[1]:
    rand = exp_out["randomization"]
    st.markdown('<div class="step-header">Step 1 · Randomization &amp; Balance Integrity</div>', unsafe_allow_html=True)
    st.markdown(
        f"""
        <div class="srm-badge">
          <span>Randomization Passed · {rand['share_free_delivery_pct']:.2f}% free_delivery ({rand['n_free_delivery']:,}) vs {100-rand['share_free_delivery_pct']:.2f}% control ({rand['n_control']:,})</span>
          <span>SRM p = {rand['srm_p_value']:.4f} · City χ² p = {rand['city_p_value']:.4f} · CUPED Verified</span>
        </div>
        """,
        unsafe_allow_html=True,
    )

    with st.expander("Inspect Pre-Launch Covariate Balance & CUPED Adjustment Details"):
        bal_rows = []
        for k, v in rand["balance_metrics"].items():
            bal_rows.append(
                f"<tr><td><b>{k}</b></td><td class='num-cell'>{v['control_mean']:.4f}</td><td class='num-cell'>{v['treatment_mean']:.4f}</td>"
                f"<td class='num-cell'>{v['smd']:+.4f}</td><td class='num-cell'>{v['p_value']:.4f}</td></tr>"
            )
        st.markdown(
            '<div class="tbl-wrap"><table class="clean-tbl"><thead><tr><th>Pre-Launch Metric</th><th class="num-cell">Control</th><th class="num-cell">Free Delivery</th><th class="num-cell">SMD</th><th class="num-cell">p-value</th></tr></thead><tbody>'
            + "".join(bal_rows)
            + "</tbody></table></div>",
            unsafe_allow_html=True,
        )
        cup = bonus["cuped_ols"]
        st.caption(
            f"OLS/CUPED adjustment for pre-orders, pre-active, tenure, and city leaves treatment effects unchanged: "
            f"night orders/user = {cup['night_orders']['adj_diff']:+.4f} (p={cup['night_orders']['p_value']:.2e}), "
            f"day orders/user = {cup['day_orders']['adj_diff']:+.4f} (p={cup['day_orders']['p_value']:.4f})."
        )

    st.markdown('<div class="step-header" style="margin-top:0.85rem">Step 2 · Treatment Effects (Intent-to-Treat, Weeks 9–16)</div>', unsafe_allow_html=True)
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
    exp_html_rows = []
    for name, d, mult, fmt_s in rows_exp:
        p = d["p_value"]
        diff = d["abs_diff"] * mult
        if p >= 0.05:
            badge_html = '<span class="pill-neu">Not Significant</span>'
        elif "CM" in name and diff < 0:
            badge_html = '<span class="pill-neg">Sig. Margin Loss</span>'
        elif diff > 0:
            badge_html = '<span class="pill-pos">Sig. Lift</span>'
        else:
            badge_html = '<span class="pill-neg">Sig. Drop</span>'
        lift_disp = "n/a (neg base)" if d["control_mean"] < 0 else f"{d['rel_lift_pct']:+.2f}%"
        exp_html_rows.append(
            f"<tr>"
            f"<td><b>{html_lib.escape(name)}</b></td>"
            f"<td class='num-cell'>{fmt_s.format(d['control_mean']*mult)}</td>"
            f"<td class='num-cell'>{fmt_s.format(d['treatment_mean']*mult)}</td>"
            f"<td class='num-cell'><b>{lift_disp}</b></td>"
            f"<td class='num-cell'>[{d['ci_95_low']*mult:+.3f}, {d['ci_95_high']*mult:+.3f}]</td>"
            f"<td class='num-cell'>{p:.3e}</td>"
            f"<td>{badge_html}</td>"
            f"</tr>"
        )
    st.markdown(
        '<div class="tbl-wrap"><table class="clean-tbl"><thead><tr>'
        '<th>Metric</th><th class="num-cell">Control</th><th class="num-cell">Free Delivery</th><th class="num-cell">% Lift</th>'
        '<th class="num-cell">95% CI (Diff)</th><th class="num-cell">p-value</th><th>Status</th>'
        '</tr></thead><tbody>' + "".join(exp_html_rows) + "</tbody></table></div>",
        unsafe_allow_html=True,
    )

    st.markdown('<div class="step-header" style="margin-top:0.85rem">Step 3 · Novelty Decay &amp; City Profitability</div>', unsafe_allow_html=True)
    c_e1, c_e2 = st.columns([1.15, 1.0])
    with c_e1:
        st.markdown('<div class="step-title">Weekly Night Orders / User (Weeks 9–16)</div>', unsafe_allow_html=True)
        wk_nov = pd.DataFrame(exp_out["weekly_novelty"]["rows"])
        wk_long = pd.concat([
            wk_nov[["week_num", "control_orders_per_user"]].rename(columns={"control_orders_per_user": "Orders_Per_User"}).assign(Group="control (₹25 fee)"),
            wk_nov[["week_num", "treat_orders_per_user"]].rename(columns={"treat_orders_per_user": "Orders_Per_User"}).assign(Group="free_delivery (₹0 fee)"),
        ], ignore_index=True)
        ch_nov = (
            alt.Chart(wk_long)
            .mark_line(point=alt.OverlayMarkDef(size=65), strokeWidth=2.6)
            .encode(
                x=alt.X("week_num:O", title="Week (Weeks 9–16 Post-Launch)", axis=alt.Axis(labelAngle=0, labelOverlap=False)),
                y=alt.Y("Orders_Per_User:Q", title="Night Orders / Assigned User", scale=alt.Scale(domain=[0.06, 0.12])),
                color=alt.Color(
                    "Group:N",
                    scale=alt.Scale(domain=["free_delivery (₹0 fee)", "control (₹25 fee)"], range=[pal["neg"], pal["pos"]]),
                    legend=alt.Legend(orient="bottom", title=None),
                ),
                tooltip=["week_num", "Group", alt.Tooltip("Orders_Per_User:Q", format=".4f")],
            )
            .properties(height=310)
        )
        st.altair_chart(style_altair(ch_nov, pal), use_container_width=True, key=f"ab_nov_{dark_mode}")
        st.markdown(
            f'<div class="note-strip"><b>Novelty decay:</b> Week 9\'s +36.57% spike faded linearly at <b>{exp_out["weekly_novelty"]["lift_slope_pct_per_week"]:.2f}%/week</b> (p={exp_out["weekly_novelty"]["lift_trend_p_value"]:.4f}) down to <b>-0.03% by Week 16 (p=0.994)</b>.</div>',
            unsafe_allow_html=True,
        )

    with c_e2:
        st.markdown('<div class="step-title">Night Full CM / User by City</div>', unsafe_allow_html=True)
        cs_rows = []
        for c in ["Bengaluru", "Mumbai", "Gurugram", "Hyderabad"]:
            d = exp_out["city_subgroups"][c]["night_full_cm"]
            cs_rows.append({"City": c, "Group": "control (₹25 fee)", "Full CM / User (₹)": d["control_mean"], "zero": 0.0})
            cs_rows.append({"City": c, "Group": "free_delivery (₹0 fee)", "Full CM / User (₹)": d["treatment_mean"], "zero": 0.0})
        cs_df = pd.DataFrame(cs_rows)
        hover_cs = alt.selection_point(on="pointerover", fields=["City", "Group"], empty=False)
        cs_base = alt.Chart(cs_df)
        ch_cs = cs_base.mark_bar(cornerRadius=4).encode(
            x=alt.X("City:N", sort=["Bengaluru", "Mumbai", "Gurugram", "Hyderabad"], title="", axis=alt.Axis(labelAngle=0, labelOverlap=False)),
            y=alt.Y("Full CM / User (₹):Q", title="Night Full CM / Assigned User (₹)"),
            color=alt.Color(
                "Group:N",
                scale=alt.Scale(domain=["control (₹25 fee)", "free_delivery (₹0 fee)"], range=[pal["pos"], pal["neg"]]),
                legend=alt.Legend(orient="bottom", title=None),
            ),
            xOffset="Group:N",
            opacity=alt.condition(hover_cs, alt.value(1.0), alt.value(0.88)),
            tooltip=["City", "Group", alt.Tooltip("Full CM / User (₹):Q", format="+.2f")],
        ).add_params(hover_cs)
        zero_e = cs_base.mark_rule(color=pal["muted"], strokeDash=[3, 3]).encode(y="zero:Q")
        st.altair_chart(style_altair((ch_cs + zero_e).properties(height=310), pal), use_container_width=True, key=f"ab_city_{dark_mode}")
        st.markdown(
            '<div class="note-strip"><b>City split:</b> At the ₹25 delivery fee (control), <b>Bengaluru (+₹7.03/user)</b> and <b>Mumbai (+₹2.80/user)</b> are already profitable; free delivery turns all 4 cities negative.</div>',
            unsafe_allow_html=True,
        )

# ==============================================================================
# TAB 3: DATA AUDIT & 12 QUESTIONS (M1 & M3)
# ==============================================================================
elif active_tab == TAB_OPTIONS[2]:
    st.markdown('<div class="step-header">Step 1 · Data Cleaning Reconciliation (M1)</div>', unsafe_allow_html=True)
    f_cols = st.columns(6)
    funnel_items = [
        (f"{dq_audit['raw_total_rows']:,}", "Raw orders.csv"),
        (f"-{dq_audit['test_order_rows_removed']:,}", "Test Orders Removed"),
        (f"-{dq_audit['nontest_duplicate_rows_removed']:,}", "Non-Test Dups (3,702 raw)"),
        (f"{dq_audit['raw_utc_rows_legacy_pos']:,}", "UTC → IST (+05:30)"),
        (f"-{dq_audit['unique_refund_rows_linked_to_parent']:,} / -{dq_audit['unique_cancelled_rows_excluded']:,}", "Refunds / Cancelled"),
        (f"{dq_audit['final_cleaned_delivered_orders']:,}", "Final Clean Delivered"),
    ]
    for col, (num, lbl) in zip(f_cols, funnel_items):
        col.markdown(f'<div class="funnel-step"><div class="funnel-num">{num}</div><div class="funnel-lbl">{lbl}</div></div>', unsafe_allow_html=True)

    with st.expander("View Issue-by-Issue Audit & Verification Proofs (6 Issues)", expanded=True):
        dq_rows = [
            ("1. Test / QA orders", f"{dq_audit['test_order_rows_removed']:,}", "is_test='True', customer_id='C_TEST_QA', gmv=1.0", "Removed all 917 test rows (17 overlapped duplicates)"),
            ("2. Mixed UTC vs IST", f"{dq_audit['raw_utc_rows_legacy_pos']:,}", "100% of legacy_pos rows end in 'Z'; caused 3,438 phantom pre-launch night orders", "Converted UTC → IST (+05:30); pre-launch night orders drop to 0"),
            ("3. City typos & spaces", f"{dq_audit['raw_noncanonical_city_rows']:,}", "9 variants (Bombay, BLR, Hyd, 'bengaluru ', etc.)", "Trimmed & mapped to 4 canonical cities (0 mismatches vs stores)"),
            ("4. Duplicate order_ids", f"{dq_audit['raw_order_id_duplicates_total']:,}", "1,133 exact + 2,569 differing only in city typo / UTC format", "Normalized city & IST first, verified identical fields, removed 3,685 non-test dups"),
            ("5. Negative refund rows", f"{dq_audit['unique_refund_rows_linked_to_parent']:,}", "status='REFUNDED', IDs end in '-R'; 1,357 night refunds stamped in day (+6h)", "Stripped '-R' & joined onto parent DELIVERED order"),
            ("6. Cancelled orders", f"{dq_audit['unique_cancelled_rows_excluded']:,}", "status='CANCELLED', delivered_minutes NULL", "Excluded per 'delivered orders only' definition"),
        ]
        dq_html = "".join(
            f"<tr><td><b>{i}</b></td><td class='num-cell'><b>{r}</b></td><td>{p}</td><td>{fx}</td></tr>"
            for i, r, p, fx in dq_rows
        )
        st.markdown(
            '<div class="tbl-wrap"><table class="clean-tbl"><thead><tr><th>Issue</th><th class="num-cell">Raw Rows</th><th>Detection Proof</th><th>Fix Applied</th></tr></thead><tbody>'
            + dq_html
            + "</tbody></table></div>",
            unsafe_allow_html=True,
        )

    st.markdown('<div class="step-header" style="margin-top:0.85rem">Step 2 · The 12 Benchmark Questions (M3 Answer Table &amp; SQL)</div>', unsafe_allow_html=True)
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
    q_html = "".join(
        f"<tr><td><b>{qid}</b></td><td>{html_lib.escape(qt)}</td><td><b>{html_lib.escape(ans)}</b></td></tr>"
        for qid, qt, ans in q_summaries
    )
    st.markdown(
        '<div class="tbl-wrap"><table class="clean-tbl"><thead><tr><th style="width:55px">#</th><th>Question</th><th>Verified Answer</th></tr></thead><tbody>'
        + q_html
        + "</tbody></table></div>",
        unsafe_allow_html=True,
    )

    with st.expander("Inspect SQLite Query & Raw Output by Question (Q1–Q12)", expanded=False):
        sel_q = st.selectbox("Select Question", list(q1_12.keys()), key="sql_q_sel")
        st.code(q1_12[sel_q]["sql"], language="sql")
        q_df = pd.DataFrame(q1_12[sel_q]["rows"])
        fm, rc, mc = sql_df_formats(q_df)
        render_html_table(q_df, pal, formats=fm, right_align_cols=rc, margin_cols=mc)

# ==============================================================================
# TAB 4: BONUS LAB (+30 PTS) & ASK THE DATA
# ==============================================================================
else:
    st.markdown('<div class="step-header">Step 1 · Daytime Halo Check &amp; 4-Week Night Forecast</div>', unsafe_allow_html=True)
    b_left, b_right = st.columns(2)

    with b_left:
        st.markdown('<div class="step-title">Daytime Halo Test (Pre vs. Post Daytime Orders / User)</div>', unsafe_allow_html=True)
        halo = bonus["halo_analysis"]
        na = halo["naive_and_did"]["night_adopters"]
        nn = halo["naive_and_did"]["non_night_users"]
        period_order = ["Pre-Launch (Wk 1–8)", "Post-Launch (Wk 9–16)"]
        halo_df = pd.DataFrame([
            {"Segment": "Night Owl Users", "Period": "Pre-Launch (Wk 1–8)", "Day Orders / User": na["pre_day_orders_per_user"]},
            {"Segment": "Night Owl Users", "Period": "Post-Launch (Wk 9–16)", "Day Orders / User": na["post_day_orders_per_user"]},
            {"Segment": "Non-Night Users", "Period": "Pre-Launch (Wk 1–8)", "Day Orders / User": nn["pre_day_orders_per_user"]},
            {"Segment": "Non-Night Users", "Period": "Post-Launch (Wk 9–16)", "Day Orders / User": nn["post_day_orders_per_user"]},
        ])
        hover_h = alt.selection_point(on="pointerover", fields=["Segment", "Period"], empty=False)
        ch_halo = (
            alt.Chart(halo_df)
            .mark_bar(cornerRadius=4, size=48)
            .encode(
                x=alt.X("Segment:N", sort=["Night Owl Users", "Non-Night Users"], title="", axis=alt.Axis(labelAngle=0, labelOverlap=False)),
                y=alt.Y("Day Orders / User:Q", scale=alt.Scale(domain=[0, 4.0])),
                color=alt.Color(
                    "Period:N",
                    sort=period_order,
                    scale=alt.Scale(domain=period_order, range=[pal["bar_neutral"], pal["accent"]]),
                    legend=alt.Legend(orient="bottom", title=None),
                ),
                xOffset=alt.XOffset("Period:N", sort=period_order),
                opacity=alt.condition(hover_h, alt.value(1.0), alt.value(0.88)),
                tooltip=["Segment", "Period", alt.Tooltip("Day Orders / User:Q", format=".3f")],
            )
            .add_params(hover_h)
            .properties(height=295)
        )
        st.altair_chart(style_altair(ch_halo, pal), use_container_width=True, key=f"bonus_halo_{dark_mode}")
        st.markdown(
            f'<div class="note-strip"><b>Takeaway:</b> DiD = <b>{halo["did_day_orders_diff"]:+.4f} orders/user (p={halo["did_day_orders_p_value"]:.4f})</b>. Night adopters dipped slightly (-0.015) while non-night users grew (+0.038): no daytime habit halo.</div>',
            unsafe_allow_html=True,
        )

    with b_right:
        st.markdown('<div class="step-title">4-Week Night Demand Forecast (Weeks 17–20)</div>', unsafe_allow_html=True)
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
            .mark_area(opacity=0.18, color=pal["accent"])
            .encode(x=alt.X("week_num:O", title="Week"), y="CI_Low:Q", y2="CI_High:Q")
        )
        line_hist = (
            alt.Chart(wk_fc_plot[wk_fc_plot["Series"].str.startswith("Historical")])
            .mark_line(point=alt.OverlayMarkDef(size=60), strokeWidth=2.5, color=pal["pos"])
            .encode(
                x=alt.X("week_num:O", title="Week", axis=alt.Axis(labelAngle=0, labelOverlap=False)),
                y=alt.Y("Orders:Q", title="Weekly Night Orders", scale=alt.Scale(domain=[2800, 4200])),
                tooltip=["week_num", alt.Tooltip("Orders:Q", format=",.0f")],
            )
        )
        line_fut = (
            alt.Chart(wk_fc_plot[wk_fc_plot["Series"].str.startswith("Forecast")])
            .mark_line(point=alt.OverlayMarkDef(size=60), strokeWidth=2.5, strokeDash=[5, 4], color=pal["accent"])
            .encode(x=alt.X("week_num:O"), y="Orders:Q", tooltip=["week_num", alt.Tooltip("Orders:Q", format=",.0f")])
        )
        st.altair_chart(style_altair((band_fc + line_hist + line_fut).properties(height=295), pal), use_container_width=True, key=f"bonus_fc_{dark_mode}")
        st.markdown(
            f'<div class="note-strip"><b>Takeaway:</b> Best model (<i>14d Level + Day-of-Week</i>, <b>{fc_meta["backtest_14d"][fc_meta["selected_model"]]["mape_pct"]:.2f}%</b> 14d backtest MAPE) forecasts <b>{fc_meta["total_4w_forecast_orders"]:,.0f}</b> night orders over Weeks 17–20 (~3,552/wk).</div>',
            unsafe_allow_html=True,
        )

    with st.expander("View Halo Tier Stratification & Forecast Backtest Comparison"):
        col_ex1, col_ex2 = st.columns(2)
        with col_ex1:
            st.markdown("**Daytime Orders Stratified by Pre-Launch Tier**")
            tier_df = pd.DataFrame(halo["stratified_by_pre_tier"])[[
                "pre_tier", "adopter_post_day_orders", "non_adopter_post_day_orders", "diff", "p_value"
            ]].rename(columns={
                "pre_tier": "Pre-Launch Tier",
                "adopter_post_day_orders": "Night Adopters",
                "non_adopter_post_day_orders": "Non-Night",
                "diff": "Diff",
                "p_value": "p-value",
            })
            render_html_table(
                tier_df,
                pal,
                formats={"Night Adopters": "{:.3f}", "Non-Night": "{:.3f}", "Diff": "{:+.3f}", "p-value": "{:.4f}"},
                right_align_cols=["Night Adopters", "Non-Night", "Diff", "p-value"],
            )
        with col_ex2:
            st.markdown("**14-Day Holdout Backtest**")
            bt_df = pd.DataFrame([{"Model": k, **v} for k, v in fc_meta["backtest_14d"].items()]).rename(
                columns={"mae": "MAE", "rmse": "RMSE", "mape_pct": "MAPE %"}
            )
            render_html_table(
                bt_df,
                pal,
                formats={"MAE": "{:.2f}", "RMSE": "{:.2f}", "MAPE %": "{:.2f}%"},
                right_align_cols=["MAE", "RMSE", "MAPE %"],
            )

    st.markdown('<div class="step-header" style="margin-top:0.95rem">Step 2 · Ask the Data (Live SQLite Query Assistant)</div>', unsafe_allow_html=True)
    if "chat_history" not in st.session_state:
        st.session_state.chat_history = []

    p_cols = st.columns(3)
    clicked = None
    for idx, q_text in enumerate(STARTER_QUESTIONS):
        if p_cols[idx % 3].button(q_text, key=f"qbtn_{idx}", use_container_width=True):
            clicked = q_text

    user_q = st.chat_input("Ask a question (e.g. 'Which city had the highest refund rate at night?') or write a SELECT SQL query...")
    active_q = clicked or user_q

    if active_q:
        conn = get_sqlite_conn()
        res = generate_sql_and_answer(active_q, conn)
        st.session_state.chat_history.append({"question": active_q, "result": res})

    for c_idx, item in enumerate(reversed(st.session_state.chat_history)):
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
                fm, rc, mc = sql_df_formats(df_ans)
                render_html_table(df_ans, pal, formats=fm, right_align_cols=rc, margin_cols=mc)
                if res.get("chart") and len(df_ans) > 1:
                    xc, yc, ctype = res["chart"]
                    if xc in df_ans.columns and yc in df_ans.columns:
                        if ctype == "line":
                            ch_q = alt.Chart(df_ans).mark_line(point=alt.OverlayMarkDef(size=60), strokeWidth=2.4, color=pal["accent"]).encode(
                                x=alt.X(f"{xc}:O", axis=alt.Axis(labelAngle=0, labelOverlap=False)),
                                y=f"{yc}:Q",
                                tooltip=list(df_ans.columns),
                            )
                        else:
                            sort_arg = alt.EncodingSortField(field=yc, order="descending") if xc in ("city", "store_id", "promo_code") else None
                            ch_q = alt.Chart(df_ans).mark_bar(color=pal["accent"], cornerRadius=4).encode(
                                x=alt.X(f"{xc}:N", sort=sort_arg, axis=alt.Axis(labelAngle=0, labelOverlap=False)),
                                y=f"{yc}:Q",
                                tooltip=list(df_ans.columns),
                            )
                        st.altair_chart(style_altair(ch_q.properties(height=225), pal), use_container_width=True, key=f"chat_ch_{dark_mode}_{c_idx}")
