"""
Zippto Night Owl — Minimalist Rounded Bento Dashboard
- Rounded squircle & pill geometry throughout (no boxy edges)
- Strict 3-color semantic psychology: Red (bad/loss), White/Neutral (baseline/neutral), Green (good/profit/lift)
- Zero purple fluff or decorative emojis
- Full Light Mode & Dark Mode parity across all cards, controls, tables, and Vega-Lite charts
- Micro-animations on cards, pills, and chart containers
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
    "Overview",
    "Experiment",
    "Data Audit & 12 Qs",
    "Bonus & Ask Data",
]


def get_palette(dark: bool) -> dict:
    if dark:
        return {
            "bg": "#09090B",
            "surface": "#131317",
            "surface_alt": "#1C1C22",
            "border": "rgba(255, 255, 255, 0.08)",
            "border_hex": "#26262E",
            "text": "#FAFAFA",
            "muted": "#9CA3AF",
            "grid": "rgba(255, 255, 255, 0.06)",
            "axis": "#9CA3AF",
            "neutral": "#F4F4F5",
            "neutral_soft": "#52525B",
            "neutral_text": "#FAFAFA",
            "inv_bg": "#FFFFFF",
            "inv_text": "#09090B",
            "pos": "#4ADE80",
            "pos_bg": "rgba(74, 222, 128, 0.14)",
            "pos_text": "#4ADE80",
            "neg": "#F87171",
            "neg_bg": "rgba(248, 113, 113, 0.14)",
            "neg_text": "#FCA5A5",
            "shadow": "0 4px 20px rgba(0, 0, 0, 0.35)",
            "shadow_hover": "0 10px 30px rgba(0, 0, 0, 0.55)",
        }
    return {
        "bg": "#F3F4F6",
        "surface": "#FFFFFF",
        "surface_alt": "#F4F4F6",
        "border": "rgba(15, 23, 42, 0.08)",
        "border_hex": "#E4E4E7",
        "text": "#09090B",
        "muted": "#6B7280",
        "grid": "rgba(15, 23, 42, 0.06)",
        "axis": "#6B7280",
        "neutral": "#18181B",
        "neutral_soft": "#E4E4E7",
        "neutral_text": "#27272A",
        "inv_bg": "#18181B",
        "inv_text": "#FFFFFF",
        "pos": "#16A34A",
        "pos_bg": "#DCFCE7",
        "pos_text": "#15803D",
        "neg": "#DC2626",
        "neg_bg": "#FEE2E2",
        "neg_text": "#B91C1C",
        "shadow": "0 4px 18px rgba(15, 23, 42, 0.04)",
        "shadow_hover": "0 10px 26px rgba(15, 23, 42, 0.08)",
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
            --neutral: {p['neutral']};
            --inv-bg: {p['inv_bg']};
            --inv-text: {p['inv_text']};
            --pos: {p['pos']};
            --neg: {p['neg']};
        }}
        @keyframes fadeSlideUp {{
            from {{ opacity: 0; transform: translateY(10px); }}
            to   {{ opacity: 1; transform: translateY(0); }}
        }}
        @keyframes chartReveal {{
            from {{ opacity: 0; transform: translateY(8px) scale(0.992); }}
            to   {{ opacity: 1; transform: translateY(0) scale(1); }}
        }}
        .stApp, [data-testid="stAppViewContainer"], [data-testid="stMain"] {{
            background-color: var(--bg) !important;
            color: var(--text) !important;
        }}
        header[data-testid="stHeader"] {{
            background: transparent !important;
            height: 2.4rem !important;
        }}
        [data-testid="stMainBlockContainer"] {{
            padding-top: 3.3rem !important;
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
        /* Rounded Pill Inputs, Selectboxes & Bottom Chat Bar — Cloud & Local Parity */
        div[data-testid="stSelectbox"] [data-baseweb="select"],
        div[data-testid="stSelectbox"] [data-baseweb="select"] > div,
        div[data-testid="stSelectbox"] [data-baseweb="select"] > div > div,
        div[data-testid="stMultiSelect"] [data-baseweb="select"],
        div[data-testid="stMultiSelect"] [data-baseweb="select"] > div,
        div[data-testid="stMultiSelect"] [data-baseweb="select"] > div > div,
        [data-baseweb="select"],
        [data-baseweb="select"] > div,
        [data-baseweb="select"] > div > div,
        [data-baseweb="input"] > div {{
            background: var(--surface) !important;
            background-color: var(--surface) !important;
            border-color: {p['border_hex']} !important;
            color: var(--text) !important;
            border-radius: 14px !important;
            transition: border-color 0.2s ease, box-shadow 0.2s ease;
        }}
        [data-testid="stBottom"],
        [data-testid="stBottom"] > div,
        [data-testid="stBottomBlockContainer"],
        [data-testid="stChatInput"],
        [data-testid="stChatInput"] form {{
            background-color: var(--bg) !important;
            border-top-color: var(--border) !important;
        }}
        [data-testid="stChatInput"] > div {{
            background-color: var(--surface) !important;
            border: 1px solid var(--border) !important;
            border-radius: 16px !important;
        }}
        [data-testid="stChatInput"] textarea {{
            background-color: transparent !important;
            color: var(--text) !important;
            -webkit-text-fill-color: var(--text) !important;
        }}
        [data-testid="stChatInput"] textarea::placeholder {{
            color: var(--muted) !important;
            -webkit-text-fill-color: var(--muted) !important;
            opacity: 1 !important;
        }}
        [data-testid="stChatInputSubmitButton"],
        [data-testid="stChatInput"] button {{
            background-color: var(--surface-alt) !important;
            color: var(--text) !important;
            border: 1px solid var(--border) !important;
            border-radius: 12px !important;
        }}
        [data-testid="stChatInput"] button svg {{
            fill: var(--text) !important;
            color: var(--text) !important;
        }}
        [data-baseweb="select"] > div:hover {{
            border-color: var(--muted) !important;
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
        div[data-testid="stMultiSelect"] [data-baseweb="tag"],
        span[data-baseweb="tag"],
        [data-baseweb="tag"] {{
            background: var(--surface-alt) !important;
            background-color: var(--surface-alt) !important;
            border: 1px solid {p['border_hex']} !important;
            border-radius: 999px !important;
            color: var(--text) !important;
        }}
        div[data-testid="stMultiSelect"] [data-baseweb="tag"] *,
        [data-baseweb="tag"] span,
        [data-baseweb="tag"] svg {{
            color: var(--text) !important;
            fill: var(--text) !important;
            background: transparent !important;
            background-color: transparent !important;
        }}
        [data-baseweb="popover"],
        [data-baseweb="popover"] > div,
        [data-baseweb="menu"],
        [data-baseweb="menu"] ul {{
            background-color: var(--surface) !important;
            color: var(--text) !important;
            border: 1px solid var(--border) !important;
            border-radius: 14px !important;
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
            color: var(--pos) !important;
        }}
        /* Rounded Expanders */
        [data-testid="stExpander"] {{
            background-color: var(--surface) !important;
            border: 1px solid var(--border) !important;
            border-radius: 18px !important;
            margin-top: 0.55rem;
            overflow: hidden;
            box-shadow: {p['shadow']};
        }}
        [data-testid="stExpander"] details,
        [data-testid="stExpander"] summary,
        [data-testid="stExpander"] summary:focus,
        [data-testid="stExpander"] summary:active {{
            background-color: var(--surface) !important;
            color: var(--text) !important;
            font-weight: 600 !important;
            padding: 0.7rem 1rem !important;
        }}
        [data-testid="stExpander"] summary:hover {{
            background-color: var(--surface-alt) !important;
            color: var(--text) !important;
        }}
        [data-testid="stExpander"] summary svg {{
            fill: var(--text) !important;
            color: var(--text) !important;
        }}
        /* Pill Navigation Buttons */
        button[kind="primary"] {{
            background-color: var(--inv-bg) !important;
            color: var(--inv-text) !important;
            border: 1px solid var(--inv-bg) !important;
            border-radius: 999px !important;
            font-weight: 600 !important;
            padding: 0.45rem 1rem !important;
            transition: transform 0.18s ease, box-shadow 0.18s ease;
        }}
        button[kind="primary"] p, button[kind="primary"] span {{
            color: var(--inv-text) !important;
        }}
        button[kind="secondary"] {{
            background-color: var(--surface) !important;
            color: var(--muted) !important;
            border: 1px solid var(--border) !important;
            border-radius: 999px !important;
            font-weight: 500 !important;
            padding: 0.45rem 1rem !important;
            transition: transform 0.18s ease, border-color 0.18s ease, color 0.18s ease, background-color 0.18s ease;
        }}
        button[kind="secondary"]:hover {{
            color: var(--text) !important;
            border-color: var(--muted) !important;
            background-color: var(--surface-alt) !important;
            transform: translateY(-1px);
        }}
        [data-testid="stRadio"] label span, [data-testid="stRadio"] p {{
            color: var(--text) !important;
        }}
        div[data-testid="stRadio"] [data-baseweb="radio"] > div:first-child,
        div[data-testid="stRadio"] label > div:first-child {{
            background-color: var(--surface) !important;
            border: 2px solid var(--muted) !important;
        }}
        div[data-testid="stRadio"] [data-baseweb="radio"]:has(input:checked) > div:first-child,
        div[data-testid="stRadio"] label:has(input:checked) > div:first-child {{
            background-color: var(--inv-bg) !important;
            border-color: var(--inv-bg) !important;
        }}
        div[data-testid="stRadio"] [data-baseweb="radio"]:has(input:checked) > div:first-child > div,
        div[data-testid="stRadio"] label:has(input:checked) > div:first-child > div {{
            background-color: var(--inv-text) !important;
        }}
        [data-testid="stCode"], pre, code {{
            background-color: var(--surface-alt) !important;
            color: var(--text) !important;
            border-color: var(--border) !important;
            border-radius: 14px !important;
        }}
        [data-testid="stChatMessage"] {{
            background-color: var(--surface) !important;
            border: 1px solid var(--border) !important;
            border-radius: 18px !important;
            padding: 0.8rem 1.05rem !important;
        }}
        /* Rounded Bento Chart Containers */
        [data-testid="stVegaLiteChart"] {{
            animation: chartReveal 0.45s cubic-bezier(0.22, 1, 0.36, 1) both;
            background: var(--surface);
            border: 1px solid var(--border);
            border-radius: 22px;
            padding: 0.85rem 0.9rem 0.45rem 0.9rem;
            box-shadow: {p['shadow']};
            overflow: hidden !important;
            box-sizing: border-box !important;
            transition: box-shadow 0.25s ease, transform 0.25s ease;
        }}
        [data-testid="stVegaLiteChart"]:hover {{
            box-shadow: {p['shadow_hover']};
        }}
        [data-testid="stElementToolbar"],
        [data-testid="stElementToolbar"] > div {{
            background-color: var(--surface-alt) !important;
            border: 1px solid var(--border) !important;
            border-radius: 999px !important;
        }}
        [data-testid="stElementToolbar"] {{
            top: 8px !important;
            right: 8px !important;
        }}
        [data-testid="stElementToolbar"] button,
        [data-testid="stElementToolbar"] svg {{
            color: var(--text) !important;
            fill: var(--text) !important;
        }}
        /* Rounded Bento Typography & Cards */
        .top-title {{
            font-size: 1.55rem;
            font-weight: 700;
            letter-spacing: -0.028em;
            color: var(--text);
            margin: 0;
            line-height: 1.25;
        }}
        .top-meta {{ font-size: 0.84rem; color: var(--muted); margin-top: 3px; }}
        .verdict-bento {{
            background: var(--surface);
            border: 1px solid var(--border);
            border-radius: 20px;
            padding: 0.85rem 1.15rem;
            margin: 0.65rem 0 0.9rem 0;
            font-size: 0.88rem;
            line-height: 1.5;
            color: var(--text);
            box-shadow: {p['shadow']};
            animation: fadeSlideUp 0.35s ease both;
            display: flex;
            align-items: center;
            justify-content: space-between;
            gap: 1rem;
            flex-wrap: wrap;
        }}
        .verdict-pill-tag {{
            display: inline-block;
            background: {p['neg_bg']};
            color: {p['neg_text']};
            font-weight: 700;
            font-size: 0.74rem;
            padding: 4px 11px;
            border-radius: 999px;
            white-space: nowrap;
        }}
        .step-header {{
            font-size: 0.72rem;
            font-weight: 700;
            text-transform: uppercase;
            letter-spacing: 0.08em;
            color: var(--muted);
            margin: 0.55rem 0 0.5rem 0;
        }}
        .step-title {{ font-size: 1.02rem; font-weight: 600; color: var(--text); margin: 0 0 0.4rem 0; }}
        .kpi-bento {{
            background: var(--surface);
            border: 1px solid var(--border);
            border-radius: 20px;
            padding: 0.95rem 1.05rem;
            min-height: 128px;
            height: 128px;
            display: flex;
            flex-direction: column;
            justify-content: space-between;
            box-shadow: {p['shadow']};
            animation: fadeSlideUp 0.42s cubic-bezier(0.22, 1, 0.36, 1) both;
            transition: transform 0.22s ease, box-shadow 0.22s ease, border-color 0.22s ease;
        }}
        .kpi-bento:hover {{
            transform: translateY(-3px);
            box-shadow: {p['shadow_hover']};
            border-color: var(--muted);
        }}
        .kpi-top {{
            display: flex;
            align-items: center;
            justify-content: space-between;
            gap: 6px;
        }}
        .kpi-label {{
            font-size: 0.74rem;
            font-weight: 600;
            color: var(--muted);
            white-space: nowrap;
        }}
        .kpi-dot {{
            width: 24px; height: 24px; border-radius: 999px;
            display: inline-flex; align-items: center; justify-content: center;
            border: 1px solid var(--border);
            font-size: 0.72rem; font-weight: 700; color: var(--muted);
        }}
        .kpi-main {{
            display: flex;
            align-items: baseline;
            justify-content: space-between;
            gap: 6px;
            margin: 0.35rem 0 0.2rem 0;
            flex-wrap: wrap;
        }}
        .kpi-value {{
            font-size: 1.38rem;
            font-weight: 700;
            letter-spacing: -0.02em;
            color: var(--text);
            line-height: 1.15;
            white-space: nowrap;
        }}
        .delta-pill {{
            display: inline-flex;
            align-items: center;
            font-size: 0.71rem;
            font-weight: 700;
            padding: 3px 8px;
            border-radius: 999px;
            white-space: nowrap;
        }}
        .delta-pos {{ background: {p['pos_bg']}; color: {p['pos_text']}; }}
        .delta-neg {{ background: {p['neg_bg']}; color: {p['neg_text']}; }}
        .delta-neu {{ background: var(--surface-alt); color: var(--muted); border: 1px solid var(--border); }}
        .kpi-sub {{
            font-size: 0.72rem;
            color: var(--muted);
            line-height: 1.25;
            white-space: nowrap;
            overflow: hidden;
            text-overflow: ellipsis;
        }}
        .note-inline {{
            font-size: 0.81rem;
            color: var(--muted);
            margin-top: 0.35rem;
            padding: 0 0.25rem;
            line-height: 1.45;
        }}
        .note-inline b {{ color: var(--text); }}
        .meter-card {{
            background: var(--surface);
            border: 1px solid var(--border);
            border-radius: 22px;
            padding: 1.05rem 1.2rem;
            box-shadow: {p['shadow']};
            animation: chartReveal 0.45s cubic-bezier(0.22, 1, 0.36, 1) both;
        }}
        .meter-row {{
            margin-bottom: 0.92rem;
        }}
        .meter-row:last-child {{ margin-bottom: 0.15rem; }}
        .meter-head {{
            display: flex; justify-content: space-between; align-items: baseline;
            margin-bottom: 0.35rem; font-size: 0.85rem;
        }}
        .meter-city {{ font-weight: 600; color: var(--text); }}
        .meter-meta {{ font-size: 0.78rem; color: var(--muted); font-variant-numeric: tabular-nums; }}
        .meter-segs {{
            display: grid; grid-template-columns: repeat(12, 1fr); gap: 5px;
        }}
        .meter-seg {{
            height: 10px; border-radius: 999px;
            transition: transform 0.2s ease, opacity 0.2s ease;
        }}
        .meter-seg:hover {{ transform: scaleY(1.25); }}
        .srm-pill {{
            display: flex;
            align-items: center;
            justify-content: space-between;
            flex-wrap: wrap;
            gap: 0.5rem;
            background: {p['pos_bg']};
            border: 1px solid {p['pos']};
            color: {p['pos_text']};
            border-radius: 18px;
            padding: 0.7rem 1.05rem;
            font-size: 0.85rem;
            font-weight: 600;
            margin-bottom: 0.9rem;
            animation: fadeSlideUp 0.35s ease both;
        }}
        .funnel-bento {{
            background: var(--surface);
            border: 1px solid var(--border);
            border-radius: 18px;
            padding: 0.75rem 0.6rem;
            text-align: center;
            min-height: 86px;
            display: flex;
            flex-direction: column;
            justify-content: center;
            box-shadow: {p['shadow']};
            transition: transform 0.2s ease, border-color 0.2s ease;
        }}
        .funnel-bento:hover {{ transform: translateY(-2px); border-color: var(--muted); }}
        .funnel-num {{ font-size: 1.08rem; font-weight: 700; color: var(--text); white-space: nowrap; }}
        .funnel-lbl {{ font-size: 0.71rem; font-weight: 500; color: var(--muted); margin-top: 4px; line-height: 1.25; }}
        .tbl-wrap {{
            width: 100%;
            overflow-x: auto;
            border: 1px solid var(--border);
            border-radius: 18px;
            background: var(--surface);
            margin-bottom: 0.9rem;
            box-shadow: {p['shadow']};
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
            font-size: 0.72rem;
            text-transform: uppercase;
            letter-spacing: 0.04em;
            padding: 9px 10px;
            text-align: left;
            border-bottom: 1px solid var(--border);
            white-space: nowrap;
            z-index: 1;
        }}
        table.clean-tbl td {{
            padding: 8px 10px;
            border-bottom: 1px solid var(--border);
            color: var(--text);
            vertical-align: top;
            transition: background-color 0.15s ease;
        }}
        table.clean-tbl tr:hover td {{ background-color: var(--surface-alt); }}
        table.clean-tbl tr:last-child td {{ border-bottom: none; }}
        .num-cell {{ text-align: right !important; font-variant-numeric: tabular-nums; white-space: nowrap; }}
        .pill-pos {{ display: inline-block; background: {p['pos_bg']}; color: {p['pos_text']}; font-weight: 600; font-size: 0.75rem; padding: 3px 10px; border-radius: 999px; white-space: nowrap; }}
        .pill-neg {{ display: inline-block; background: {p['neg_bg']}; color: {p['neg_text']}; font-weight: 600; font-size: 0.75rem; padding: 3px 10px; border-radius: 999px; white-space: nowrap; }}
        .pill-neu {{ display: inline-block; background: var(--surface-alt); color: var(--muted); border: 1px solid var(--border); font-weight: 500; font-size: 0.75rem; padding: 3px 10px; border-radius: 999px; white-space: nowrap; }}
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
            domainColor=p["border_hex"],
            tickColor=p["border_hex"],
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
    import gc
    order_cols = [
        "customer_id", "store_id", "city", "ist_date", "ist_hour", "hour_band",
        "week_num", "is_night", "since_launch", "gmv", "discount", "delivery_fee",
        "refund_amount", "net_gmv", "promised_minutes", "on_time",
        "rider_cost_per_order", "packaging_cost", "night_store_cost_allocated",
        "cm_variable", "experiment_group",
    ]
    orders = pd.read_parquet(PROC_DIR / "orders_delivered.parquet", columns=order_cols)
    orders["order_id"] = np.arange(len(orders), dtype=np.int32)
    for icol in ["ist_hour", "week_num", "promised_minutes"]:
        orders[icol] = orders[icol].astype(np.int16)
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
    gc.collect()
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


def fmt_signed_inr(val: float, decimals: int = 2) -> str:
    sign = "+" if val > 0 else ("-" if val < 0 else "")
    return f"{sign}₹{abs(val):,.{decimals}f}"


def kpi_bento_html(label: str, value: str, pill_txt: str, sub: str, pill_tone: str = "neu", delay_ms: int = 0) -> str:
    pill_cls = f"delta-pill delta-{pill_tone}"
    arrow = "▲ " if pill_tone == "pos" else ("▼ " if pill_tone == "neg" else "")
    return (
        f'<div class="kpi-bento" style="animation-delay:{delay_ms}ms">'
        f'  <div class="kpi-top">'
        f'    <span class="kpi-label">{label}</span>'
        f'    <span class="kpi-dot">↗</span>'
        f'  </div>'
        f'  <div class="kpi-main">'
        f'    <span class="kpi-value">{value}</span>'
        f'    <span class="{pill_cls}">{arrow}{pill_txt}</span>'
        f'  </div>'
        f'  <div class="kpi-sub">{sub}</div>'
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
        elif any(k in cl for k in ["total_full_cm", "net_gmv", "gross_gmv", "refunded_gmv", "total_store_cost"]):
            fmt_map[col] = "₹{:,.0f}"
            right_cols.append(col)
            if "cm" in cl:
                margin_cols.append(col)
        elif any(k in cl for k in ["gmv", "aov", "discount", "cm", "rev", "cost", "fee", "loss", "margin"]):
            fmt_map[col] = "₹{:,.2f}"
            right_cols.append(col)
            if "cm" in cl:
                margin_cols.append(col)
    return fmt_map, right_cols, margin_cols


orders_df, store_nights_df, stores_dim, forecast_daily, dq_audit, q1_12, ue, exp_out, bonus = load_all_data()

# --- Top Header + Light/Dark Mode Switch ---
h_left, h_right = st.columns([5.2, 1.0])
with h_right:
    dark_mode = st.toggle("Dark Mode", value=True, key="dark_mode_toggle")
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

# --- Persistent Rounded Pill Navigation (4 sections) ---
if "active_tab" not in st.session_state:
    st.session_state["active_tab"] = TAB_OPTIONS[0]

nav_cols = st.columns(4)
for idx, tab_lbl in enumerate(TAB_OPTIONS):
    is_active = st.session_state["active_tab"] == tab_lbl
    if nav_cols[idx].button(
        tab_lbl,
        key=f"nav_btn_{idx}",
        type="primary" if is_active else "secondary",
        use_container_width=True,
    ):
        st.session_state["active_tab"] = tab_lbl
        st.rerun()

active_tab = st.session_state["active_tab"]

st.markdown(
    """
    <div class="verdict-bento">
      <div><b>CFO &amp; Growth Summary:</b> Variable night margins are positive (<b>+₹48.71/order</b>), yet Night Owl loses <b>-₹21.52/order (-₹6.32 L / 8w)</b> due to <b>₹0 free delivery</b> (lift decayed to -0.03% by Week 16, zero daytime halo) and <b>low volume in Gurugram &amp; Hyderabad</b>. Keep <b>Bengaluru &amp; Mumbai</b> open at the ₹25 fee (already profitable in Control) and pause/consolidate Gurugram &amp; Hyderabad.</div>
      <span class="verdict-pill-tag">Night Loss: -₹21.52 / ord</span>
    </div>
    """,
    unsafe_allow_html=True,
)

# --- Persistent 4-Filter Rounded Bar ---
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

# ==============================================================================
# TAB 1: OVERVIEW (M5 + M2)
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
            night_rep_pill = f"{int((nc_counts >= 2).sum()):,} repeat"
            night_rep_tone = "pos" if night_rep_pct >= 50 else "neu"
            night_rep_sub = f"of {len(nc_counts):,} night buyers (2+ orders)"
        else:
            night_rep_val = "—"
            night_rep_pill = "Day only"
            night_rep_tone = "neu"
            night_rep_sub = "Overall post-launch: 85.7%"

        if len(night_sub) > 0 and len(day_sub) > 0:
            n_cm_sub = (float(night_sub["cm_variable"].sum()) - total_store_cost) / len(night_sub)
            d_cm_sub = float(day_sub["cm_variable"].mean())
            ord_pill, ord_tone = f"{100*len(night_sub)/n_orders:.1f}% night", "neu"
            ord_sub = f"Night {len(night_sub):,} · Day {len(day_sub):,}"
            gmv_pill, gmv_tone = f"{100*refund_gmv/gross_gmv:.1f}% ref", "neu"
            aov_pill, aov_tone = f"Night ₹{night_sub['gmv'].mean():.0f}", "neu"
            aov_sub = f"Day ₹{day_sub['gmv'].mean():.0f} (-₹{day_sub['gmv'].mean()-night_sub['gmv'].mean():.0f} gap)"
            cm_pill = f"Night {fmt_signed_inr(n_cm_sub, 2)}"
            cm_tone = "pos" if n_cm_sub >= 0 else "neg"
            cm_sub = f"Day {fmt_signed_inr(d_cm_sub, 2)} · Night {fmt_signed_inr(n_cm_sub, 2)}"
            ot_n, ot_d = 100 * night_sub["on_time"].mean(), 100 * day_sub["on_time"].mean()
            ot_pill, ot_tone = f"Night {ot_n:.0f}%", "pos" if ot_n >= 75 else "neg"
            ot_sub = f"Day {ot_d:.1f}% vs Night {ot_n:.1f}%"
        elif len(night_sub) > 0:
            ord_pill, ord_tone = "100% night", "neu"
            ord_sub = "00:00–04:00 IST window"
            gmv_pill, gmv_tone = f"{100*refund_gmv/gross_gmv:.2f}% ref", "neg"
            aov_pill, aov_tone = f"Disc ₹{filtered['discount'].mean():.0f}", "neu"
            aov_sub = f"Avg delivery fee ₹{filtered['delivery_fee'].mean():.2f}"
            cm_pill = "Profitable" if cm_per_order >= 0 else "Loss"
            cm_tone = "pos" if cm_per_order >= 0 else "neg"
            cm_sub = f"Var {fmt_signed_inr(total_var_cm/n_orders, 2)} · Store -₹{total_store_cost/n_orders:.2f}"
            ot_pill = "SLA Met" if ontime_pct >= 75 else "Below SLA"
            ot_tone = "pos" if ontime_pct >= 75 else "neg"
            ot_sub = f"{int(filtered['on_time'].sum()):,} within {filtered['promised_minutes'].mean():.0f}m"
        else:
            ord_pill, ord_tone = "100% day", "neu"
            ord_sub = "04:00–24:00 IST window"
            gmv_pill, gmv_tone = f"{100*refund_gmv/gross_gmv:.2f}% ref", "neu"
            aov_pill, aov_tone = f"Disc ₹{filtered['discount'].mean():.0f}", "neu"
            aov_sub = f"Avg delivery fee ₹{filtered['delivery_fee'].mean():.2f}"
            cm_pill = "Profitable" if cm_per_order >= 0 else "Loss"
            cm_tone = "pos" if cm_per_order >= 0 else "neg"
            cm_sub = f"Total CM {fmt_inr_compact(total_full_cm)}"
            ot_pill = "SLA Met" if ontime_pct >= 75 else "Below SLA"
            ot_tone = "pos" if ontime_pct >= 75 else "neg"
            ot_sub = f"{int(filtered['on_time'].sum()):,} within {filtered['promised_minutes'].mean():.0f}m"

        # Step 1: 6 Rounded Bento KPI Cards
        st.markdown('<div class="step-header">Step 1 · Headline Performance</div>', unsafe_allow_html=True)
        k1, k2, k3, k4, k5, k6 = st.columns(6)
        k1.markdown(kpi_bento_html("Delivered Orders", f"{n_orders:,}", ord_pill, ord_sub, ord_tone, 0), unsafe_allow_html=True)
        k2.markdown(kpi_bento_html("Net GMV", fmt_inr_compact(net_gmv), gmv_pill, f"Gross {fmt_inr_compact(gross_gmv)}", gmv_tone, 45), unsafe_allow_html=True)
        k3.markdown(kpi_bento_html("AOV (GMV)", f"₹{aov:,.0f}", aov_pill, aov_sub, aov_tone, 90), unsafe_allow_html=True)
        k4.markdown(kpi_bento_html("Margin / Order", fmt_signed_inr(cm_per_order, 2), cm_pill, cm_sub, cm_tone, 135), unsafe_allow_html=True)
        k5.markdown(kpi_bento_html("Night Repeat", night_rep_val, night_rep_pill, night_rep_sub, night_rep_tone, 180), unsafe_allow_html=True)
        k6.markdown(kpi_bento_html("On-Time SLA", f"{ontime_pct:.1f}%", ot_pill, ot_sub, ot_tone, 225), unsafe_allow_html=True)

        # Step 2: Rounded Bento Charts (Red / Neutral White / Green)
        st.markdown('<div class="step-header" style="margin-top:1.15rem">Step 2 · Unit Economics Build-Up &amp; City Heatmap</div>', unsafe_allow_html=True)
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
                ("1. 22% Margin", 0.0, gm22_o, gm22_o, "Good"),
                ("2. +Deliv Fee", gm22_o, net_rev_o, fee_o, "Good"),
                ("3. Net Revenue", 0.0, net_rev_o, net_rev_o, "Neutral"),
                ("4. -Rider Pay", net_rev_o - rider_o, net_rev_o, -rider_o, "Bad"),
                ("5. -Packaging", net_rev_o - rider_o - pkg_o, net_rev_o - rider_o, -pkg_o, "Bad"),
                ("6. -Store Cost", cm_o, net_rev_o - rider_o - pkg_o, -wf_store_ord, "Bad"),
                ("7. Margin/Ord", min(0.0, cm_o), max(0.0, cm_o), cm_o, "Good" if cm_o >= 0 else "Bad"),
            ]
            wf_df = pd.DataFrame(wf_steps, columns=["Step", "y0", "y1", "Delta", "Tone"])
            wf_df["Label"] = wf_df["Delta"].map(lambda x: f"₹{x:+.1f}" if abs(x) < 10 else f"₹{x:+.0f}")
            wf_df["y_top"] = wf_df[["y0", "y1"]].max(axis=1)
            wf_df["zero"] = 0.0

            y_min_val = min(-35.0, float(wf_df["y0"].min()) - 18.0)
            y_max_val = max(155.0, float(wf_df["y1"].max()) + 22.0)

            color_scale = alt.Scale(
                domain=["Neutral", "Good", "Bad"],
                range=[pal["neutral"], pal["pos"], pal["neg"]],
            )
            hover_wf = alt.selection_point(on="pointerover", fields=["Step"], empty=False)
            wf_base = alt.Chart(wf_df)
            bars = wf_base.mark_bar(cornerRadius=7, size=26).encode(
                x=alt.X(
                    "Step:N",
                    sort=None,
                    title="",
                    scale=alt.Scale(paddingInner=0.28, paddingOuter=0.28),
                    axis=alt.Axis(labelAngle=-18, labelOverlap=False, labelLimit=130),
                ),
                y=alt.Y("y0:Q", title="₹ per Order", scale=alt.Scale(domain=[y_min_val, y_max_val])),
                y2="y1:Q",
                color=alt.Color("Tone:N", scale=color_scale, legend=None),
                opacity=alt.condition(hover_wf, alt.value(1.0), alt.value(0.88)),
                tooltip=["Step", alt.Tooltip("Delta:Q", format="+.2f", title="₹ / Order")],
            ).add_params(hover_wf)
            txt = wf_base.mark_text(dy=-8, fontSize=11, fontWeight="bold", color=pal["text"]).encode(
                x=alt.X("Step:N", sort=None),
                y="y_top:Q",
                text="Label:N",
            )
            zero_ln = wf_base.mark_rule(color=pal["muted"], strokeDash=[3, 3]).encode(y="zero:Q")
            wf_chart = style_altair((bars + txt + zero_ln).properties(height=300), pal)
            wf_spec = wf_chart.to_dict()
            wf_spec.pop("datasets", None)
            wf_spec["data"] = {"values": wf_df.to_dict(orient="records")}
            for layer in wf_spec.get("layer", []):
                layer.pop("data", None)
            wf_key = f"wf_{dark_mode}_{wf_slice_opt}_{n_orders}_{sel_exp_group}_{'-'.join(sel_cities)}"
            st.vega_lite_chart(wf_spec, use_container_width=True, key=wf_key)
            st.markdown(
                f'<div class="note-inline"><b>Takeaway:</b> Avg GMV ₹{gmv_o:.2f} − Disc ₹{disc_o:.2f} yields ₹{gm22_o:.2f} goods margin + ₹{fee_o:.2f} fee = <b>₹{net_rev_o:.2f} net rev</b>. Variable margin is <b>₹{net_rev_o - rider_o - pkg_o:+.2f}</b>; store fixed cost (-₹{wf_store_ord:.2f}) leaves <b>₹{cm_o:+.2f}/order</b>.</div>',
                unsafe_allow_html=True,
            )

        with c_right:
            st.markdown('<div class="step-title">City Profitability &amp; Break-Even</div>', unsafe_allow_html=True)
            city_view_opt = st.radio(
                "City view",
                ["Night vs Day", "Break-Even Meter", "All Rider Tiers"],
                horizontal=True,
                index=0,
                label_visibility="collapsed",
                key="city_chart_mode",
            )

            # Build clean city-level metrics
            city_night_df = (
                filtered[filtered["is_night"]]
                .groupby("city", as_index=False)
                .agg(orders=("order_id", "count"), var_cm=("cm_variable", "sum"))
            )
            city_sc = store_ctx.groupby("city", as_index=False)["total_store_cost"].sum()
            city_night_df = city_night_df.merge(city_sc, on="city", how="left").fillna({"total_store_cost": 0.0})
            city_night_df["Margin"] = (city_night_df["var_cm"] - city_night_df["total_store_cost"]) / city_night_df["orders"]
            city_night_df["Window"] = "Night (00–04)"

            city_day_df = (
                filtered[~filtered["is_night"]]
                .groupby("city", as_index=False)
                .agg(orders=("order_id", "count"), var_cm=("cm_variable", "sum"))
            )
            city_day_df["Margin"] = city_day_df["var_cm"] / city_day_df["orders"]
            city_day_df["Window"] = "Day (04–24)"

            if city_view_opt == "Break-Even Meter":
                # Segmented pill gauge inspired by modern SaaS cards (vs 37.1 orders/store-night Control break-even)
                post_wks = max(1, len([w for w in sel_weeks if w >= 9]))
                nights_cnt = post_wks * 7
                meter_rows_html = []
                night_only_src = filtered[filtered["is_night"]]
                for c in ["Bengaluru", "Mumbai", "Gurugram", "Hyderabad"]:
                    if c not in sel_cities:
                        continue
                    sub_c = night_only_src[night_only_src["city"] == c]
                    n_c = len(sub_c)
                    n_stores_c = max(1, int(stores_dim[(stores_dim["city"] == c) & (stores_dim["night_enabled_bool"])].shape[0]))
                    ord_sn = n_c / (n_stores_c * nights_cnt)
                    be_target = 37.1  # Break-even at ₹25 delivery fee (Control Var CM ₹61.99)
                    pct_be = min(120.0, 100.0 * ord_sn / be_target)
                    filled_segs = max(1, min(12, int(round(12 * ord_sn / 50.0)))) if n_c > 0 else 0
                    seg_color = pal["pos"] if ord_sn >= be_target else (pal["neutral"] if ord_sn >= 32 else pal["neg"])
                    segs_html = "".join(
                        f'<div class="meter-seg" style="background:{seg_color if i < filled_segs else pal["neutral_soft"]};opacity:{1.0 if i < filled_segs else 0.55}"></div>'
                        for i in range(12)
                    )
                    status_lbl = f"+{ord_sn - be_target:.1f} vs break-even" if ord_sn >= be_target else f"{ord_sn - be_target:.1f} vs break-even"
                    meter_rows_html.append(
                        f'<div class="meter-row">'
                        f'  <div class="meter-head">'
                        f'    <span class="meter-city">{c} · {ord_sn:.1f} orders/store-night</span>'
                        f'    <span class="meter-meta" style="color:{seg_color};font-weight:600">{status_lbl}</span>'
                        f'  </div>'
                        f'  <div class="meter-segs">{segs_html}</div>'
                        f'</div>'
                    )
                st.markdown(
                    f'<div class="meter-card">'
                    f'<div style="font-size:0.76rem;color:{pal["muted"]};margin-bottom:0.85rem">Target: <b>37.1 orders/store-night</b> to break even at ₹25 fee (Green = clears break-even · Red = below)</div>'
                    + "".join(meter_rows_html)
                    + '</div>',
                    unsafe_allow_html=True,
                )
                st.markdown(
                    '<div class="note-inline"><b>Takeaway:</b> <b>Bengaluru (45.0)</b> &amp; <b>Mumbai (40.1)</b> already clear the 37.1 paid break-even threshold, while <b>Gurugram (23.4)</b> &amp; <b>Hyderabad (22.6)</b> sit at ~61% of break-even density.</div>',
                    unsafe_allow_html=True,
                )

            elif city_view_opt == "All Rider Tiers":
                hb_grp = (
                    filtered.groupby(["city", "hour_band"], as_index=False)
                    .agg(orders=("order_id", "count"), var_cm=("cm_variable", "sum"))
                )
                hb_grp = hb_grp.merge(city_sc, on="city", how="left").fillna({"total_store_cost": 0.0})
                hb_grp["sc_band"] = np.where(hb_grp["hour_band"].str.startswith("00-04"), hb_grp["total_store_cost"], 0.0)
                hb_grp["Margin"] = (hb_grp["var_cm"] - hb_grp["sc_band"]) / hb_grp["orders"]
                short_band = {
                    "00-04 Night (₹58)": "00–04 Night (₹58)",
                    "04-06 Early AM (₹42)": "04–06 AM (₹42)",
                    "06-22 Day (₹34)": "06–22 Day (₹34)",
                    "22-24 Late Eve (₹42)": "22–24 Eve (₹42)",
                }
                hb_grp["Band"] = hb_grp["hour_band"].map(lambda b: short_band.get(b, b))
                band_order = [b for b in ["00–04 Night (₹58)", "04–06 AM (₹42)", "06–22 Day (₹34)", "22–24 Eve (₹42)"] if b in hb_grp["Band"].values]
                tier_base = alt.Chart(hb_grp).encode(
                    x=alt.X("Band:N", sort=band_order, title="", axis=alt.Axis(labelAngle=0, labelOverlap=False)),
                    y=alt.Y("Margin:Q", title="Margin / Order (₹)", scale=alt.Scale(domain=[-65, 115])),
                    color=alt.Color("city:N", scale=alt.Scale(domain=["Bengaluru", "Mumbai", "Gurugram", "Hyderabad"], range=[pal["pos"], pal["neutral"], pal["muted"], pal["neg"]]), legend=alt.Legend(orient="bottom", title=None)),
                    tooltip=["city", "Band", "orders", alt.Tooltip("Margin:Q", format="+.2f")],
                )
                tier_line = tier_base.mark_line(interpolate="monotone", point=alt.OverlayMarkDef(size=75), strokeWidth=2.5)
                tier_zero = alt.Chart(pd.DataFrame({"y": [0]})).mark_rule(color=pal["muted"], strokeDash=[3, 3]).encode(y="y:Q")
                st.altair_chart(style_altair((tier_line + tier_zero).properties(height=300), pal), use_container_width=True, key=f"tier_curve_{dark_mode}_{n_orders}")
                st.markdown(
                    '<div class="note-inline"><b>Takeaway:</b> All 4 cities earn ~₹90–98/order in daytime bands and diverge sharply only in the <b>00–04 Night</b> band.</div>',
                    unsafe_allow_html=True,
                )

            else:
                # Default: Clean Diverging Horizontal Pill Bars (Night vs Day by City — zero boxy grid!)
                div_df = pd.concat([city_night_df, city_day_df], ignore_index=True)
                div_df["zero"] = 0.0
                div_df["lbl"] = div_df["Margin"].map(lambda v: f"₹{v:+.1f}")
                city_order = (
                    city_night_df.sort_values("Margin", ascending=True)["city"].tolist()
                    if len(city_night_df) > 0
                    else sorted(sel_cities)
                )
                hover_div = alt.selection_point(on="pointerover", fields=["city", "Window"], empty=False)
                div_base = alt.Chart(div_df)
                div_bars = div_base.mark_bar(cornerRadius=8, height=18).encode(
                    y=alt.Y("city:N", sort=city_order, title="", axis=alt.Axis(labelFontWeight="bold")),
                    x=alt.X(
                        "Margin:Q",
                        title="Contribution Margin / Order (₹)",
                        scale=alt.Scale(domain=[-82, 138]),
                        axis=alt.Axis(values=[-60, -30, 0, 30, 60, 90, 120]),
                    ),
                    yOffset=alt.YOffset("Window:N", sort=["Night (00–04)", "Day (04–24)"]),
                    color=alt.Color(
                        "Window:N",
                        sort=["Night (00–04)", "Day (04–24)"],
                        scale=alt.Scale(domain=["Night (00–04)", "Day (04–24)"], range=[pal["neg"], pal["pos"]]),
                        legend=alt.Legend(orient="bottom", title=None),
                    ),
                    opacity=alt.condition(hover_div, alt.value(1.0), alt.value(0.88)),
                    tooltip=["city", "Window", "orders", alt.Tooltip("Margin:Q", format="+.2f", title="Margin / Order (₹)")],
                ).add_params(hover_div)
                div_txt_pos = div_base.transform_filter("datum.Margin >= 0").mark_text(align="left", dx=5, fontSize=11, fontWeight="bold", color=pal["text"]).encode(
                    y=alt.Y("city:N", sort=city_order),
                    yOffset=alt.YOffset("Window:N", sort=["Night (00–04)", "Day (04–24)"]),
                    x="Margin:Q",
                    text="lbl:N",
                )
                div_txt_neg = div_base.transform_filter("datum.Margin < 0").mark_text(align="right", dx=-5, fontSize=11, fontWeight="bold", color=pal["text"]).encode(
                    y=alt.Y("city:N", sort=city_order),
                    yOffset=alt.YOffset("Window:N", sort=["Night (00–04)", "Day (04–24)"]),
                    x="Margin:Q",
                    text="lbl:N",
                )
                div_zero = div_base.mark_rule(color=pal["muted"], strokeDash=[3, 3]).encode(x="zero:Q")
                div_spec = style_altair((div_bars + div_txt_pos + div_txt_neg + div_zero).properties(height=300), pal).to_dict()
                div_spec.pop("datasets", None)
                div_spec["data"] = {"values": div_df.to_dict(orient="records")}
                for layer in div_spec.get("layer", []):
                    layer.pop("data", None)
                div_key = f"div_{dark_mode}_{n_orders}_{sel_hour_opt}_{sel_exp_group}"
                st.vega_lite_chart(div_spec, use_container_width=True, key=div_key)
                st.markdown(
                    '<div class="note-inline"><b>Takeaway:</b> Day orders earn <b>+₹98/order</b> in every city. At night, <b>Hyderabad (-₹52.1)</b> &amp; <b>Gurugram (-₹50.7)</b> drive 84% of losses while <b>Bengaluru (-₹1.8)</b> is nearly break-even.</div>',
                    unsafe_allow_html=True,
                )

        with st.expander("Methodology & Formula Breakdown (M2 Unit Economics & Refund Sensitivity)"):
            n_ue = ue["overall"]["Night"]
            d_ue = ue["overall"]["Day"]
            st.markdown(
                f"- **Formula:** `Net Revenue = 22% × (GMV − Discount) + Delivery Fee`, minus rider pay (`₹58` 00–04h / `₹42` 22–24h / `₹34` 06–22h), packaging (`₹7`), and night store cost (`₹2,300` per night-enabled store-night, including zero-order nights).\n"
                f"- **Post-Launch Totals:** Night (`29,343` orders) = **₹{n_ue['full_cm_per_order']:+.2f}/order** (`₹{n_ue['total_full_cm_inr']:,.0f}` total); Day (`144,383` orders) = **₹{d_ue['full_cm_per_order']:+.2f}/order** (`₹{d_ue['total_full_cm_inr']:,.0f}` total).\n"
                f"- **Refund Sensitivity on Night Margin:** Cost-sheet standard **₹{n_ue['full_cm_per_order']:.2f}** → 22% refund margin loss **₹{n_ue['full_cm_adj22_per_order']:.2f}** → conservative 100% refund hit **₹{n_ue['full_cm_adj100_per_order']:.2f}**."
            )

        # Step 3: City -> Store Drill-Down
        st.markdown('<div class="step-header" style="margin-top:1.15rem">Step 3 · City &amp; Store Drill-Down</div>', unsafe_allow_html=True)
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
# TAB 2: EXPERIMENT (M4)
# ==============================================================================
elif active_tab == TAB_OPTIONS[1]:
    rand = exp_out["randomization"]
    st.markdown('<div class="step-header">Step 1 · Randomization &amp; Balance Integrity</div>', unsafe_allow_html=True)
    st.markdown(
        f"""
        <div class="srm-pill">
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
            badge_html = '<span class="pill-neu">Neutral (Not Sig.)</span>'
        elif "CM" in name and diff < 0:
            badge_html = '<span class="pill-neg">Sig. Loss</span>'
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
            .mark_line(interpolate="monotone", point=True, strokeWidth=2.8)
            .encode(
                x=alt.X("week_num:O", title="Week (Weeks 9–16 Post-Launch)", axis=alt.Axis(labelAngle=0, labelOverlap=False)),
                y=alt.Y("Orders_Per_User:Q", title="Night Orders / Assigned User", scale=alt.Scale(domain=[0.065, 0.118])),
                color=alt.Color(
                    "Group:N",
                    scale=alt.Scale(domain=["free_delivery (₹0 fee)", "control (₹25 fee)"], range=[pal["neg"], pal["neutral"]]),
                    legend=alt.Legend(orient="bottom", title=None),
                ),
                tooltip=["week_num", "Group", alt.Tooltip("Orders_Per_User:Q", format=".4f")],
            )
            .properties(height=305)
        )
        st.altair_chart(style_altair(ch_nov, pal), use_container_width=True, key=f"ab_nov_{dark_mode}")
        st.markdown(
            f'<div class="note-inline"><b>Novelty decay:</b> Week 9\'s +36.57% spike faded linearly at <b>{exp_out["weekly_novelty"]["lift_slope_pct_per_week"]:.2f}%/week</b> (p={exp_out["weekly_novelty"]["lift_trend_p_value"]:.4f}) down to <b>-0.03% by Week 16 (p=0.994)</b>.</div>',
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
        ch_cs = cs_base.mark_bar(cornerRadius=7).encode(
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
        st.altair_chart(style_altair((ch_cs + zero_e).properties(height=305), pal), use_container_width=True, key=f"ab_city_{dark_mode}")
        st.markdown(
            '<div class="note-inline"><b>City split:</b> At the ₹25 delivery fee (control), <b>Bengaluru (+₹7.03/user)</b> and <b>Mumbai (+₹2.80/user)</b> are green; free delivery turns all 4 cities red.</div>',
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
        col.markdown(f'<div class="funnel-bento"><div class="funnel-num">{num}</div><div class="funnel-lbl">{lbl}</div></div>', unsafe_allow_html=True)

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

    st.markdown('<div class="step-header" style="margin-top:0.95rem">Step 3 · CFO Decision Memo &amp; AI Judgment Log (M6 &amp; M7)</div>', unsafe_allow_html=True)
    with st.expander("M6 · 1-Page Executive CFO Memo (Decision, 3 Proofs & Risks)", expanded=False):
        st.markdown(
            "**Decision:** **Keep Night Owl open in Bengaluru & Mumbai at a ₹25 delivery fee (drop ₹0 free delivery immediately), and pause Gurugram & Hyderabad night operations** until store density exceeds the **37.1 orders/store-night** break-even threshold.\n\n"
            "**3 Quantitative Proofs:**\n"
            "1. **Fixed store rent + free delivery create the loss:** Night variable margin is positive (**+₹48.71/order**), yet allocating **₹20.61 L** of fixed store-night rent (`₹2,300 × 896 store-nights`, `-₹70.23/order`) flips night Contribution Margin to **-₹21.52/order** (`-₹6.32 L` net loss over 8 weeks).\n"
            "2. **City divergence is structural:** **Hyderabad (-₹52.14/order)** and **Gurugram (-₹50.65/order)** generate 84% of night losses at only **22.6–23.4 orders/store-night**, whereas **Bengaluru (-₹1.77/order at 45.0 orders/store-night)** and **Mumbai (-₹9.41/order at 40.1 orders/store-night)** already turn profitable in the paid Control arm (**+₹7.03** and **+₹2.80 CM/user**).\n"
            "3. **Free delivery burns margin without building habit:** Waiving the ₹25 fee generated a **+14.85% lift** overall, but the lift decayed from **+34.03% (Wk 9)** to **-0.03% (Wk 16)**, deepened losses by **-₹22.25/user**, and produced zero daytime halo (**DiD = -0.0530 orders/user, p = 0.0889**).\n\n"
            "**Risks & Mitigations:** Customer churn upon sunsetting free delivery (mitigate with targeted `NIGHT15` / ₹399+ MOV basket threshold); lower night coverage if Gurugram/Hyderabad pause (consolidate to 1–2 hub stores instead of all 4); and refund leakage (`2.72%` night vs `1.81%` day, adding up to `-₹10.02/order` worst-case exposure)."
        )

    with st.expander("M7 · AI Judgment (Where AI Helped, Verification & Caught Mistake)", expanded=False):
        st.markdown(
            "- **Where AI Helped:** Accelerated cross-table SQLite reconciliation (`orders` + `store_nights` + `experiment_assignment`), parametric Bootstrap & Welch tests, chart templating, and the deterministic NL-to-SQL query router.\n"
            "- **How Every Metric Was Checked:** All 12 KPIs were independently cross-verified across both Pandas (`src/verify_12_questions.py`) and read-only SQLite (`sql/12_questions.sql`), asserting exact balance against `340,249` raw rows and `896` post-launch store-nights.\n"
            "- **Real AI Mistake Caught:** Initial naive timestamp parsing treated `legacy_pos` UTC strings (`'Z'`) as IST and didn't link `-R` negative refund rows (`+6h` offset) back to parent orders—creating **3,438 phantom pre-launch night orders** and misclassifying `1,357` night refunds into daytime windows before explicit `+05:30` IST normalization and ID normalization were enforced."
        )

# ==============================================================================
# TAB 4: BONUS & ASK DATA (+30 PTS)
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
            .mark_bar(cornerRadius=7, size=46)
            .encode(
                x=alt.X("Segment:N", sort=["Night Owl Users", "Non-Night Users"], title="", axis=alt.Axis(labelAngle=0, labelOverlap=False)),
                y=alt.Y("Day Orders / User:Q", scale=alt.Scale(domain=[0, 4.0])),
                color=alt.Color(
                    "Period:N",
                    sort=period_order,
                    scale=alt.Scale(domain=period_order, range=[pal["neutral_soft"], pal["neutral"]]),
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
            f'<div class="note-inline"><b>Takeaway:</b> DiD = <b>{halo["did_day_orders_diff"]:+.4f} orders/user (p={halo["did_day_orders_p_value"]:.4f})</b>. Night adopters dipped slightly (-0.015) while non-night users grew (+0.038): no daytime habit halo.</div>',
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
            .mark_area(interpolate="monotone", opacity=0.14, color=pal["pos"])
            .encode(x=alt.X("week_num:O", title="Week"), y="CI_Low:Q", y2="CI_High:Q")
        )
        line_hist = (
            alt.Chart(wk_fc_plot[wk_fc_plot["Series"].str.startswith("Historical")])
            .mark_line(interpolate="monotone", point=alt.OverlayMarkDef(size=60, color=pal["neutral"], filled=True), strokeWidth=2.5, color=pal["neutral"])
            .encode(
                x=alt.X("week_num:O", title="Week", axis=alt.Axis(labelAngle=0, labelOverlap=False)),
                y=alt.Y("Orders:Q", title="Weekly Night Orders", scale=alt.Scale(domain=[2800, 4200])),
                tooltip=["week_num", alt.Tooltip("Orders:Q", format=",.0f")],
            )
        )
        line_fut = (
            alt.Chart(wk_fc_plot[wk_fc_plot["Series"].str.startswith("Forecast")])
            .mark_line(interpolate="monotone", point=alt.OverlayMarkDef(size=60, color=pal["pos"], filled=True), strokeWidth=2.5, strokeDash=[5, 4], color=pal["pos"])
            .encode(x=alt.X("week_num:O"), y="Orders:Q", tooltip=["week_num", alt.Tooltip("Orders:Q", format=",.0f")])
        )
        st.altair_chart(style_altair((band_fc + line_hist + line_fut).properties(height=295), pal), use_container_width=True, key=f"bonus_fc_{dark_mode}")
        st.markdown(
            f'<div class="note-inline"><b>Takeaway:</b> Best model (<i>14d Level + Day-of-Week</i>, <b>{fc_meta["backtest_14d"][fc_meta["selected_model"]]["mape_pct"]:.2f}%</b> 14d backtest MAPE) forecasts <b>{fc_meta["total_4w_forecast_orders"]:,.0f}</b> night orders over Weeks 17–20 (~3,552/wk).</div>',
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

    for c_idx, item in enumerate(st.session_state.chat_history):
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
                            ch_q = alt.Chart(df_ans).mark_line(interpolate="monotone", point=alt.OverlayMarkDef(size=60, color=pal["neutral"], filled=True), strokeWidth=2.5, color=pal["neutral"]).encode(
                                x=alt.X(f"{xc}:O", axis=alt.Axis(labelAngle=0, labelOverlap=False)),
                                y=f"{yc}:Q",
                                tooltip=list(df_ans.columns),
                            )
                        else:
                            sort_dir = "ascending" if res.get("chart_sort") == "asc" else "descending"
                            sort_arg = alt.EncodingSortField(field=yc, order=sort_dir) if xc in ("city", "store_id", "promo_code", "component") else None
                            ch_q = alt.Chart(df_ans).mark_bar(color=pal["neutral"], cornerRadius=7).encode(
                                x=alt.X(f"{xc}:N", sort=sort_arg, axis=alt.Axis(labelAngle=0, labelOverlap=False)),
                                y=f"{yc}:Q",
                                tooltip=list(df_ans.columns),
                            )
                        st.altair_chart(style_altair(ch_q.properties(height=225), pal), use_container_width=True, key=f"chat_ch_{dark_mode}_{c_idx}")
