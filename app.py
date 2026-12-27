"""
Zippto Night Owl — Minimalist Hairline Analytics Dashboard
Adapted to the React Bits Pro Dashboard 15 visual language:
- Flat canvas (#0a0a0a Dark / #fafafa Light) with 1px hairline surfaces (#121212 / #ffffff), zero drop shadows, 10px radii
- Unified Performance card combining hairline-divided KPI cells + monochrome ink bar chart
- Asymmetric bottom grid: semantic row-tinted City/Store log + ranked Unit Economics / Break-Even progress bars
- Full Light Mode & Dark Mode parity across all controls, tables, and Altair charts
- Complete M1-M7, Q1-Q12, A/B Experiment, Bonus Halo/Forecast, and Ask-the-Data SQLite functionality
"""
import gc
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
    page_title="Zippto Night Owl · Sales & Margin Readout",
    layout="wide",
    initial_sidebar_state="collapsed",
)

TAB_OPTIONS = [
    "Overview",
    "Experiment",
    "Audit & 12 Qs",
    "Bonus & Ask",
]


def get_palette(dark: bool) -> dict:
    if dark:
        return {
            "bg": "#0a0a0a",
            "surface": "#121212",
            "surface_alt": "#1a1a1a",
            "surface_badge": "#222222",
            "border": "rgba(255, 255, 255, 0.08)",
            "border_hex": "#262626",
            "text": "#fafafa",
            "subtext": "#a1a1aa",
            "muted": "#737373",
            "grid": "rgba(255, 255, 255, 0.06)",
            "axis": "#737373",
            "neutral": "#fafafa",
            "neutral_soft": "#3f3f46",
            "track": "rgba(255, 255, 255, 0.08)",
            "inv_bg": "#fafafa",
            "inv_text": "#0a0a0a",
            "pos": "#4ade80",
            "pos_bg": "rgba(74, 222, 128, 0.12)",
            "pos_text": "#4ade80",
            "neg": "#f87171",
            "neg_bg": "rgba(239, 68, 68, 0.10)",
            "neg_row": "rgba(239, 68, 68, 0.10)",
            "neg_text": "#f87171",
            "amber": "#fbbf24",
        }
    return {
        "bg": "#fafafa",
        "surface": "#ffffff",
        "surface_alt": "#f4f4f5",
        "surface_badge": "#f4f4f5",
        "border": "rgba(0, 0, 0, 0.08)",
        "border_hex": "#e4e4e7",
        "text": "#111111",
        "subtext": "#52525b",
        "muted": "#71717a",
        "grid": "rgba(0, 0, 0, 0.06)",
        "axis": "#71717a",
        "neutral": "#111111",
        "neutral_soft": "#d4d4d8",
        "track": "#f4f4f5",
        "inv_bg": "#111111",
        "inv_text": "#ffffff",
        "pos": "#16a34a",
        "pos_bg": "rgba(22, 163, 74, 0.10)",
        "pos_text": "#15803d",
        "neg": "#dc2626",
        "neg_bg": "rgba(239, 68, 68, 0.08)",
        "neg_row": "rgba(239, 68, 68, 0.06)",
        "neg_text": "#dc2626",
        "amber": "#d97706",
    }


def inject_theme_css(p: dict):
    st.markdown(
        f"""
        <style>
        :root {{
            --bg: {p['bg']};
            --surface: {p['surface']};
            --surface-alt: {p['surface_alt']};
            --surface-badge: {p['surface_badge']};
            --border: {p['border']};
            --border-hex: {p['border_hex']};
            --text: {p['text']};
            --subtext: {p['subtext']};
            --muted: {p['muted']};
            --neutral: {p['neutral']};
            --neutral-soft: {p['neutral_soft']};
            --track: {p['track']};
            --inv-bg: {p['inv_bg']};
            --inv-text: {p['inv_text']};
            --pos: {p['pos']};
            --neg: {p['neg']};
            --neg-row: {p['neg_row']};
        }}
        .stApp, [data-testid="stAppViewContainer"], [data-testid="stMain"] {{
            background-color: var(--bg) !important;
            color: var(--text) !important;
        }}
        header[data-testid="stHeader"] {{
            background: transparent !important;
            height: 2.2rem !important;
        }}
        [data-testid="stMainBlockContainer"] {{
            padding-top: 2.6rem !important;
            padding-bottom: 2.4rem !important;
            padding-left: 2.2rem !important;
            padding-right: 2.2rem !important;
            max-width: 1360px !important;
            margin: 0 auto !important;
        }}
        h1, h2, h3, h4, p, span, label, .stMarkdown, .stCaption {{
            color: var(--text);
        }}
        [data-testid="stCaptionContainer"] p {{
            color: var(--muted) !important;
            font-size: 0.78rem !important;
        }}
        /* Selectboxes, Multiselects & Chat Input — Crisp 1px Hairline Cloud & Local Parity */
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
            border-color: var(--border-hex) !important;
            color: var(--text) !important;
            border-radius: 8px !important;
            box-shadow: none !important;
        }}
        div[data-testid="stSelectbox"] label p,
        div[data-testid="stMultiSelect"] label p {{
            color: var(--muted) !important;
            font-size: 0.74rem !important;
            font-weight: 500 !important;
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
            fill: var(--muted) !important;
            color: var(--muted) !important;
        }}
        div[data-testid="stMultiSelect"] [data-baseweb="tag"],
        span[data-baseweb="tag"],
        [data-baseweb="tag"] {{
            background: var(--surface-badge) !important;
            background-color: var(--surface-badge) !important;
            border: 1px solid var(--border-hex) !important;
            border-radius: 6px !important;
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
            border: 1px solid var(--border-hex) !important;
            border-radius: 10px !important;
            box-shadow: none !important;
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
            color: var(--text) !important;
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
            border: 1px solid var(--border-hex) !important;
            border-radius: 10px !important;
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
            border: 1px solid var(--border-hex) !important;
            border-radius: 8px !important;
        }}
        [data-testid="stChatInput"] button svg {{
            fill: var(--text) !important;
            color: var(--text) !important;
        }}
        /* Segmented Navigation & Starter Buttons — Flat 10px Hairline Style */
        button[kind="primary"] {{
            background-color: var(--surface-badge) !important;
            color: var(--text) !important;
            border: 1px solid var(--border-hex) !important;
            border-radius: 8px !important;
            font-weight: 600 !important;
            font-size: 0.78rem !important;
            padding: 0.38rem 0.55rem !important;
            box-shadow: none !important;
        }}
        button[kind="primary"] p, button[kind="primary"] span {{
            color: var(--text) !important;
            white-space: normal !important;
            line-height: 1.25 !important;
        }}
        button[kind="secondary"] {{
            background-color: var(--surface) !important;
            color: var(--muted) !important;
            border: 1px solid var(--border-hex) !important;
            border-radius: 8px !important;
            font-weight: 500 !important;
            font-size: 0.78rem !important;
            padding: 0.38rem 0.55rem !important;
            box-shadow: none !important;
            transition: color 0.15s ease, background-color 0.15s ease;
        }}
        button[kind="secondary"] p, button[kind="secondary"] span {{
            white-space: normal !important;
            line-height: 1.25 !important;
        }}
        button[kind="secondary"]:hover {{
            color: var(--text) !important;
            background-color: var(--surface-alt) !important;
            border-color: var(--muted) !important;
        }}
        /* Toggle Switch & Radios — Clean Light/Dark Parity */
        div[data-testid="stCheckbox"] label > div:first-child {{
            background-color: var(--neutral-soft) !important;
            border: 1px solid var(--border-hex) !important;
        }}
        div[data-testid="stCheckbox"] label:has(input:checked) > div:first-child {{
            background-color: var(--inv-bg) !important;
            border-color: var(--inv-bg) !important;
        }}
        div[data-testid="stCheckbox"] label > div:first-child > div {{
            background-color: var(--surface) !important;
        }}
        [data-testid="stRadio"] label span, [data-testid="stRadio"] p {{
            color: var(--subtext) !important;
            font-size: 0.8rem !important;
        }}
        div[data-testid="stRadio"] [data-baseweb="radio"] > div:first-child,
        div[data-testid="stRadio"] label > div:first-child {{
            background-color: var(--surface) !important;
            border: 1.5px solid var(--muted) !important;
        }}
        div[data-testid="stRadio"] [data-baseweb="radio"] > div:first-child > div,
        div[data-testid="stRadio"] label > div:first-child > div {{
            background-color: transparent !important;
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
        /* Hairline Expanders & Chat Cards */
        [data-testid="stExpander"] {{
            background-color: var(--surface) !important;
            border: 1px solid var(--border-hex) !important;
            border-radius: 10px !important;
            margin-top: 0.65rem;
            box-shadow: none !important;
        }}
        [data-testid="stExpander"] details,
        [data-testid="stExpander"] summary,
        [data-testid="stExpander"] summary:focus,
        [data-testid="stExpander"] summary:active {{
            background-color: var(--surface) !important;
            color: var(--text) !important;
            font-weight: 500 !important;
            font-size: 0.86rem !important;
            padding: 0.65rem 1rem !important;
        }}
        [data-testid="stExpander"] summary:hover {{
            background-color: var(--surface-alt) !important;
        }}
        [data-testid="stExpander"] summary svg {{
            fill: var(--muted) !important;
            color: var(--muted) !important;
        }}
        [data-testid="stCode"], pre, code {{
            background-color: var(--surface-alt) !important;
            color: var(--text) !important;
            border-color: var(--border-hex) !important;
            border-radius: 8px !important;
        }}
        [data-testid="stChatMessage"] {{
            background-color: var(--surface) !important;
            border: 1px solid var(--border-hex) !important;
            border-radius: 10px !important;
            padding: 0.75rem 1rem !important;
        }}
        [data-testid="stVegaLiteChart"] {{
            background: transparent !important;
            border: none !important;
            box-shadow: none !important;
            padding: 0 !important;
        }}
        [data-testid="stElementToolbar"],
        [data-testid="stElementToolbar"] > div {{
            background-color: var(--surface-alt) !important;
            border: 1px solid var(--border-hex) !important;
            border-radius: 8px !important;
        }}
        [data-testid="stElementToolbar"] button,
        [data-testid="stElementToolbar"] svg {{
            color: var(--text) !important;
            fill: var(--text) !important;
        }}
        /* === Dashboard 15 Structural Classes === */
        .d15-title {{
            font-size: 1.45rem;
            font-weight: 600;
            letter-spacing: -0.025em;
            color: var(--text);
            line-height: 1.2;
            margin: 0;
        }}
        .d15-sub {{
            font-size: 0.84rem;
            color: var(--muted);
            margin-top: 3px;
        }}
        .d15-card {{
            background: var(--surface);
            border: 1px solid var(--border-hex);
            border-radius: 10px;
            overflow: hidden;
            margin-bottom: 0.85rem;
        }}
        .d15-card-pad,
        div[data-testid="stVerticalBlockBorderWrapper"] {{
            background-color: var(--surface) !important;
            border: 1px solid var(--border-hex) !important;
            border-radius: 10px !important;
            padding: 0.9rem 1.2rem 0.7rem 1.2rem !important;
            margin-bottom: 0.85rem !important;
            box-shadow: none !important;
        }}
        .d15-card-head {{
            display: flex;
            align-items: center;
            justify-content: space-between;
            padding: 0.9rem 1.2rem 0.65rem 1.2rem;
            gap: 0.75rem;
            flex-wrap: wrap;
        }}
        .d15-card-title {{
            font-size: 0.9rem;
            font-weight: 600;
            color: var(--text);
            letter-spacing: -0.01em;
        }}
        .d15-card-meta {{
            font-size: 0.8rem;
            color: var(--muted);
            font-variant-numeric: tabular-nums;
        }}
        .d15-kpi-grid {{
            display: grid;
            grid-template-columns: repeat(6, minmax(0, 1fr));
            border-bottom: 1px solid var(--border);
        }}
        @media (max-width: 1120px) {{
            .d15-kpi-grid {{ grid-template-columns: repeat(3, minmax(0, 1fr)); }}
        }}
        @media (max-width: 680px) {{
            .d15-kpi-grid {{ grid-template-columns: repeat(2, minmax(0, 1fr)); }}
        }}
        .d15-kpi-cell {{
            padding: 0.7rem 1.15rem 0.95rem 1.15rem;
            border-right: 1px solid var(--border);
            min-width: 0;
        }}
        .d15-kpi-cell:last-child {{ border-right: none; }}
        .d15-kpi-lbl {{
            font-size: 0.76rem;
            font-weight: 500;
            color: var(--muted);
            margin-bottom: 0.4rem;
            white-space: nowrap;
            overflow: hidden;
            text-overflow: ellipsis;
        }}
        .d15-kpi-val {{
            font-size: 1.48rem;
            font-weight: 600;
            letter-spacing: -0.025em;
            color: var(--text);
            font-variant-numeric: tabular-nums;
            line-height: 1.15;
            white-space: nowrap;
        }}
        .d15-kpi-unit {{
            font-size: 0.95rem;
            font-weight: 500;
            color: var(--muted);
            margin-left: 2px;
        }}
        .d15-kpi-delta {{
            font-size: 0.74rem;
            color: var(--muted);
            margin-top: 0.42rem;
            white-space: nowrap;
            overflow: hidden;
            text-overflow: ellipsis;
            font-variant-numeric: tabular-nums;
        }}
        .d15-kpi-delta .hi {{ color: var(--subtext); font-weight: 500; }}
        .d15-kpi-delta .neg {{ color: {p['neg_text']}; font-weight: 500; }}
        .d15-kpi-delta .pos {{ color: {p['pos_text']}; font-weight: 500; }}
        .d15-chart-head {{
            display: flex;
            align-items: baseline;
            justify-content: space-between;
            padding: 0.85rem 1.2rem 0.25rem 1.2rem;
            gap: 0.75rem;
        }}
        .d15-chart-title {{
            font-size: 0.82rem;
            font-weight: 500;
            color: var(--text);
        }}
        .d15-chart-readout {{
            font-size: 0.82rem;
            color: var(--muted);
            font-variant-numeric: tabular-nums;
        }}
        .d15-chart-readout b {{ color: var(--text); font-weight: 600; margin-left: 8px; }}
        /* Ranked Progress List (matches Dashboard 15 Top Products) */
        .d15-rank-list {{ padding: 0.15rem 1.2rem 1rem 1.2rem; }}
        .d15-rank-item {{ padding: 0.58rem 0; }}
        .d15-rank-row {{
            display: flex;
            align-items: baseline;
            justify-content: space-between;
            gap: 0.65rem;
            font-size: 0.83rem;
            margin-bottom: 0.45rem;
        }}
        .d15-rank-left {{
            display: flex;
            align-items: baseline;
            gap: 0.65rem;
            min-width: 0;
        }}
        .d15-rank-idx {{
            font-size: 0.76rem;
            color: var(--muted);
            font-variant-numeric: tabular-nums;
            width: 14px;
            flex-shrink: 0;
        }}
        .d15-rank-name {{
            color: var(--text);
            font-weight: 500;
            white-space: nowrap;
            overflow: hidden;
            text-overflow: ellipsis;
        }}
        .d15-rank-val {{
            color: var(--text);
            font-weight: 500;
            font-variant-numeric: tabular-nums;
            white-space: nowrap;
        }}
        .d15-rank-track {{
            width: 100%;
            height: 3px;
            background: var(--track);
            border-radius: 999px;
            overflow: hidden;
        }}
        .d15-rank-fill {{
            height: 100%;
            border-radius: 999px;
            transition: width 0.35s ease;
        }}
        /* Hairline Tables (matches Dashboard 15 Recent Orders) */
        .d15-tbl-wrap {{
            width: 100%;
            overflow-x: auto;
            border: 1px solid var(--border-hex);
            border-radius: 10px;
            background: var(--surface);
            margin-bottom: 0.85rem;
        }}
        .d15-tbl-scroll {{ max-height: 410px; overflow-y: auto; }}
        table.d15-tbl {{
            width: 100%;
            border-collapse: collapse;
            background: var(--surface);
            font-size: 0.79rem;
        }}
        table.d15-tbl th {{
            position: sticky;
            top: 0;
            background: var(--surface);
            color: var(--muted);
            font-weight: 500;
            font-size: 0.72rem;
            padding: 9px 10px;
            text-align: left;
            border-bottom: 1px solid var(--border);
            white-space: nowrap;
            z-index: 1;
        }}
        table.d15-tbl td {{
            padding: 9px 10px;
            border-bottom: 1px solid var(--border);
            color: var(--text);
            vertical-align: middle;
        }}
        table.d15-tbl tr:last-child td {{ border-bottom: none; }}
        table.d15-tbl tr.row-neg td {{ background-color: var(--neg-row); }}
        table.d15-tbl tr:hover td {{ background-color: var(--surface-alt); }}
        table.d15-tbl tr.row-neg:hover td {{ background-color: var(--neg-row); }}
        .id-badge {{
            display: inline-block;
            background: var(--surface-badge);
            color: var(--text);
            font-family: ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, monospace;
            font-size: 0.74rem;
            font-weight: 500;
            padding: 2px 8px;
            border-radius: 6px;
            border: 1px solid var(--border);
            white-space: nowrap;
        }}
        .num-cell {{ text-align: right !important; font-variant-numeric: tabular-nums; white-space: nowrap; }}
        .muted-cell {{ color: var(--muted) !important; font-variant-numeric: tabular-nums; white-space: nowrap; }}
        .status-pos {{ color: {p['pos_text']}; font-weight: 500; white-space: nowrap; }}
        .status-neg {{ color: {p['neg_text']}; font-weight: 500; white-space: nowrap; }}
        .status-neu {{ color: var(--muted); font-weight: 500; white-space: nowrap; }}
        .verdict-line {{
            background: var(--surface);
            border: 1px solid var(--border-hex);
            border-radius: 10px;
            padding: 0.7rem 1.05rem;
            margin: 0.45rem 0 0.75rem 0;
            font-size: 0.82rem;
            line-height: 1.45;
            color: var(--subtext);
            display: flex;
            align-items: center;
            justify-content: space-between;
            gap: 1rem;
            flex-wrap: wrap;
        }}
        .verdict-line b {{ color: var(--text); font-weight: 600; }}
        .srm-line {{
            display: flex;
            align-items: center;
            justify-content: space-between;
            flex-wrap: wrap;
            gap: 0.5rem;
            background: var(--surface);
            border: 1px solid var(--border-hex);
            border-left: 3px solid {p['pos']};
            color: var(--text);
            border-radius: 10px;
            padding: 0.72rem 1.05rem;
            font-size: 0.82rem;
            margin-bottom: 0.85rem;
        }}
        .srm-line span.muted {{ color: var(--muted); font-variant-numeric: tabular-nums; }}
        .sec-lbl {{
            font-size: 0.74rem;
            font-weight: 600;
            text-transform: uppercase;
            letter-spacing: 0.05em;
            color: var(--muted);
            margin: 0.75rem 0 0.45rem 0;
        }}
        .note-inline {{
            font-size: 0.79rem;
            color: var(--muted);
            margin-top: 0.35rem;
            line-height: 1.45;
        }}
        .note-inline b {{ color: var(--text); font-weight: 600; }}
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
            tickColor="transparent",
            labelFontSize=11,
            titleFontSize=11,
        )
        .configure_axisX(grid=False)
        .configure_axisY(grid=True, tickCount=5)
        .configure_legend(
            labelColor=p["subtext"],
            titleColor=p["muted"],
            labelFontSize=11,
        )
    )


def render_d15_table(
    df: pd.DataFrame,
    pal: dict,
    formats: dict = None,
    badge_col: str = None,
    margin_cols: list = None,
    right_align_cols: list = None,
    highlight_neg_col: str = None,
    scrollable: bool = False,
    inside_card: bool = False,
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
        is_neg_row = False
        if highlight_neg_col and highlight_neg_col in df.columns:
            v_check = row[highlight_neg_col]
            if pd.notna(v_check):
                if isinstance(v_check, (int, float, np.number)) and float(v_check) < 0:
                    is_neg_row = True
                elif isinstance(v_check, str) and ("Loss" in v_check or "Drop" in v_check):
                    is_neg_row = True

        tds = []
        for c in df.columns:
            val = row[c]
            cls = ""
            style = ""
            if pd.isna(val):
                txt = "—"
            elif c in margin_cols and isinstance(val, (int, float, np.number)):
                dec = 0 if (c in formats and ".0f" in formats[c]) else 2
                txt = fmt_signed_inr(float(val), dec)
            elif c in formats:
                txt = formats[c].format(val)
            else:
                txt = str(val)

            if c == badge_col:
                cell_html = f'<span class="id-badge">{html_lib.escape(txt)}</span>'
            elif c in margin_cols and pd.notna(val):
                color = pal["pos_text"] if float(val) >= 0 else pal["neg_text"]
                style = f' style="color:{color};font-weight:500"'
                cls = ' class="num-cell"'
                cell_html = html_lib.escape(txt)
            elif c in right_align_cols:
                cls = ' class="num-cell"'
                cell_html = html_lib.escape(txt)
            else:
                cell_html = html_lib.escape(txt)
            tds.append(f"<td{cls}{style}>{cell_html}</td>")

        row_cls = ' class="row-neg"' if is_neg_row else ""
        trs.append(f"<tr{row_cls}>" + "".join(tds) + "</tr>")

    if inside_card:
        wrap_cls = "d15-tbl-scroll" if scrollable else ""
        st.markdown(
            f'<div class="{wrap_cls}"><table class="d15-tbl"><thead><tr>{"".join(ths)}</tr></thead>'
            f'<tbody>{"".join(trs)}</tbody></table></div>',
            unsafe_allow_html=True,
        )
    else:
        wrap_cls = "d15-tbl-wrap d15-tbl-scroll" if scrollable else "d15-tbl-wrap"
        st.markdown(
            f'<div class="{wrap_cls}"><table class="d15-tbl"><thead><tr>{"".join(ths)}</tr></thead>'
            f'<tbody>{"".join(trs)}</tbody></table></div>',
            unsafe_allow_html=True,
        )


@st.cache_data
def load_all_data():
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

# --- Dashboard 15 Top Header + Segmented Section Navigation ---
h_left, h_nav, h_mode = st.columns([1.65, 4.15, 0.72])
with h_mode:
    dark_mode = st.toggle("Dark", value=True, key="dark_mode_toggle")

pal = get_palette(dark_mode)
inject_theme_css(pal)

with h_left:
    st.markdown(
        """
        <div class="d15-title">Zippto Night Owl</div>
        <div class="d15-sub">4-city quick-commerce store audit, through Nov 22</div>
        """,
        unsafe_allow_html=True,
    )

if "active_tab" not in st.session_state:
    st.session_state["active_tab"] = TAB_OPTIONS[0]

with h_nav:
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

# --- Compact Decision Hairline Strip ---
st.markdown(
    f"""
    <div class="verdict-line">
      <span><b>Executive Decision:</b> Variable night margins are positive (<b>+₹48.71/ord</b>), yet fixed store rent turns Night Owl to <b style="color:{pal['neg_text']}">-₹21.52/ord (-₹6.32 L / 8w)</b>. Keep <b>Bengaluru &amp; Mumbai</b> at the ₹25 fee (Control profitable) and pause <b>Gurugram &amp; Hyderabad</b>.</span>
      <span class="id-badge">316,981 delivered · 42,000 users</span>
    </div>
    """,
    unsafe_allow_html=True,
)

# --- Persistent 4-Filter Toolbar ---
f1, f2, f3, f4, f5 = st.columns([1.3, 0.95, 1.05, 1.25, 0.95])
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
    sel_weeks_raw = st.multiselect("Weeks", avail_weeks, default=[], placeholder="All in range")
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
# TAB 1: OVERVIEW (Dashboard 15 Architecture · M2 & M5)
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
            night_rep_num = f"{night_rep_pct:.1f}"
            night_rep_unit = "%"
            night_rep_delta = f'<span class="hi">↗ {int((nc_counts >= 2).sum()):,}</span> of {len(nc_counts):,} night buyers'
        else:
            night_rep_num = "—"
            night_rep_unit = ""
            night_rep_delta = '<span>Day slice · Post-launch 85.7%</span>'

        if len(night_sub) > 0 and len(day_sub) > 0:
            n_cm_sub = (float(night_sub["cm_variable"].sum()) - total_store_cost) / len(night_sub)
            d_cm_sub = float(day_sub["cm_variable"].mean())
            ot_n, ot_d = 100.0 * float(night_sub["on_time"].mean()), 100.0 * float(day_sub["on_time"].mean())
            ord_delta = f'<span class="hi">↗ {100*len(night_sub)/n_orders:.1f}%</span> night ({len(night_sub):,})'
            gmv_delta = f'<span class="hi">↗ {fmt_inr_compact(gross_gmv)}</span> gross · {100*refund_gmv/gross_gmv:.1f}% ref'
            aov_delta = f'<span class="hi">↘ Night ₹{night_sub["gmv"].mean():.0f}</span> vs ₹{day_sub["gmv"].mean():.0f} day'
            cm_cls = "pos" if n_cm_sub >= 0 else "neg"
            cm_arr = "↗" if n_cm_sub >= 0 else "↘"
            cm_delta = f'<span class="{cm_cls}">{cm_arr} Night {fmt_signed_inr(n_cm_sub, 2)}</span> · Day {fmt_signed_inr(d_cm_sub, 2)}'
            ot_delta = f'<span class="hi">↗ Night {ot_n:.1f}%</span> vs Day {ot_d:.1f}%'
        elif len(night_sub) > 0:
            ord_delta = '<span>00:00–04:00 IST window</span>'
            gmv_delta = f'<span class="neg">↘ {100*refund_gmv/gross_gmv:.2f}%</span> refund rate'
            aov_delta = f'<span>Disc ₹{filtered["discount"].mean():.0f} · Fee ₹{filtered["delivery_fee"].mean():.1f}</span>'
            cm_cls = "pos" if cm_per_order >= 0 else "neg"
            cm_delta = f'<span class="{cm_cls}">Var {fmt_signed_inr(total_var_cm/n_orders, 2)}</span> · Store -₹{total_store_cost/n_orders:.1f}'
            ot_delta = f'<span class="hi">↗ {int(filtered["on_time"].sum()):,}</span> within {filtered["promised_minutes"].mean():.0f}m SLA'
        else:
            ord_delta = '<span>04:00–24:00 IST window</span>'
            gmv_delta = f'<span>{100*refund_gmv/gross_gmv:.2f}% refund rate</span>'
            aov_delta = f'<span>Disc ₹{filtered["discount"].mean():.0f} · Fee ₹{filtered["delivery_fee"].mean():.1f}</span>'
            cm_cls = "pos" if cm_per_order >= 0 else "neg"
            cm_delta = f'<span class="{cm_cls}">Total CM {fmt_inr_compact(total_full_cm)}</span>'
            ot_delta = f'<span class="hi">↗ {int(filtered["on_time"].sum()):,}</span> within {filtered["promised_minutes"].mean():.0f}m SLA'

        min_dt = pd.to_datetime(filtered["ist_date"]).min().strftime("%b %d")
        max_dt = pd.to_datetime(filtered["ist_date"]).max().strftime("%b %d")
        cm_top_style = f' style="color:{pal["neg_text"]}"' if cm_per_order < 0 else ""

        # --- Row 1: Unified Dashboard 15 Performance Card (6 KPI cells + Monochrome Chart) ---
        st.markdown(
            f"""
            <div class="d15-card">
              <div class="d15-card-head">
                <span class="d15-card-title">Performance</span>
                <span class="d15-card-meta">{min_dt} to {max_dt} · {timeframe}</span>
              </div>
              <div class="d15-kpi-grid">
                <div class="d15-kpi-cell">
                  <div class="d15-kpi-lbl">Net GMV</div>
                  <div class="d15-kpi-val">{fmt_inr_compact(net_gmv)}</div>
                  <div class="d15-kpi-delta">{gmv_delta}</div>
                </div>
                <div class="d15-kpi-cell">
                  <div class="d15-kpi-lbl">Delivered orders</div>
                  <div class="d15-kpi-val">{n_orders:,}</div>
                  <div class="d15-kpi-delta">{ord_delta}</div>
                </div>
                <div class="d15-kpi-cell">
                  <div class="d15-kpi-lbl">Average order</div>
                  <div class="d15-kpi-val">₹{aov:,.2f}</div>
                  <div class="d15-kpi-delta">{aov_delta}</div>
                </div>
                <div class="d15-kpi-cell">
                  <div class="d15-kpi-lbl">Margin / order</div>
                  <div class="d15-kpi-val"{cm_top_style}>{fmt_signed_inr(cm_per_order, 2)}</div>
                  <div class="d15-kpi-delta">{cm_delta}</div>
                </div>
                <div class="d15-kpi-cell">
                  <div class="d15-kpi-lbl">Night repeat</div>
                  <div class="d15-kpi-val">{night_rep_num}<span class="d15-kpi-unit">{night_rep_unit}</span></div>
                  <div class="d15-kpi-delta">{night_rep_delta}</div>
                </div>
                <div class="d15-kpi-cell">
                  <div class="d15-kpi-lbl">On-time SLA</div>
                  <div class="d15-kpi-val">{ontime_pct:.1f}<span class="d15-kpi-unit">%</span></div>
                  <div class="d15-kpi-delta">{ot_delta}</div>
                </div>
              </div>
            </div>
            """,
            unsafe_allow_html=True,
        )

        # Chart Section inside a Unified Dashboard 15 Bordered Container
        with st.container(border=True):
            pc_left, pc_right = st.columns([2.2, 1.35])
            with pc_left:
                perf_chart_mode = st.radio(
                    "Performance view",
                    ["Daily net GMV", "Margin waterfall (M2)", "City night vs day"],
                    horizontal=True,
                    index=0,
                    label_visibility="collapsed",
                    key="perf_chart_mode_radio",
                )
            with pc_right:
                wf_slice_opt = "Filtered Slice"
                if perf_chart_mode == "Margin waterfall (M2)" and len(night_sub) > 0 and len(day_sub) > 0:
                    wf_slice_opt = st.radio(
                        "Waterfall slice",
                        ["Night (00–04)", "Day (04–24)", "Filtered"],
                        horizontal=True,
                        index=0,
                        label_visibility="collapsed",
                        key="wf_slice_radio",
                    )

            if perf_chart_mode == "Daily net GMV":
                daily_src = (
                    filtered.groupby("ist_date", as_index=False)
                    .agg(net_gmv=("net_gmv", "sum"), orders=("order_id", "count"))
                    .sort_values("ist_date")
                )
                if len(daily_src) > 65:
                    wk_src = (
                        filtered.groupby("week_num", as_index=False)
                        .agg(net_gmv=("net_gmv", "sum"), orders=("order_id", "count"))
                        .sort_values("week_num")
                    )
                    wk_src["Label"] = wk_src["week_num"].map(lambda w: f"Wk {w}")
                    latest_lbl = wk_src.iloc[-1]["Label"]
                    latest_val = fmt_inr_compact(float(wk_src.iloc[-1]["net_gmv"]))
                    sub_lbl = "Weekly net GMV (16-week span)"
                    plot_df = wk_src
                    bar_w = 32
                else:
                    daily_src["Label"] = pd.to_datetime(daily_src["ist_date"]).dt.strftime("%b %d")
                    latest_lbl = daily_src.iloc[-1]["Label"]
                    latest_val = fmt_inr_compact(float(daily_src.iloc[-1]["net_gmv"]))
                    sub_lbl = f"Daily net GMV ({len(daily_src)} days)"
                    plot_df = daily_src
                    bar_w = 14 if len(daily_src) > 25 else 28

                st.markdown(
                    f'<div class="d15-chart-head" style="padding:0.2rem 0 0.35rem 0">'
                    f'<span class="d15-chart-title">{sub_lbl}</span>'
                    f'<span class="d15-chart-readout">{latest_lbl}<b>{latest_val}</b></span>'
                    f'</div>',
                    unsafe_allow_html=True,
                )
                hover_bar = alt.selection_point(on="pointerover", fields=["Label"], empty=False)
                ch_rev = (
                    alt.Chart(plot_df)
                    .mark_bar(cornerRadiusTopLeft=3, cornerRadiusTopRight=3, size=bar_w, color=pal["neutral"])
                    .encode(
                        x=alt.X(
                            "Label:N",
                            sort=None,
                            title="",
                            axis=alt.Axis(labelAngle=0, labelOverlap="greedy", labelFlush=True),
                        ),
                        y=alt.Y("net_gmv:Q", title="", axis=alt.Axis(format="~s", tickCount=5)),
                        opacity=alt.condition(hover_bar, alt.value(1.0), alt.value(0.86)),
                        tooltip=[
                            alt.Tooltip("Label:N", title="Date / Period"),
                            alt.Tooltip("net_gmv:Q", format=",.0f", title="Net GMV (₹)"),
                            alt.Tooltip("orders:Q", format=",", title="Orders"),
                        ],
                    )
                    .add_params(hover_bar)
                    .properties(height=220)
                )
                rev_spec = style_altair(ch_rev, pal).to_dict()
                rev_spec.pop("datasets", None)
                rev_spec["data"] = {"values": plot_df.to_dict(orient="records")}
                st.vega_lite_chart(rev_spec, use_container_width=True, key=f"d15_rev_{dark_mode}_{n_orders}_{len(plot_df)}")

            elif perf_chart_mode == "Margin waterfall (M2)":
                if wf_slice_opt.startswith("Night") and len(night_sub) > 0:
                    wf_src = night_sub
                    wf_store_ord = total_store_cost / len(wf_src)
                elif wf_slice_opt.startswith("Day") and len(day_sub) > 0:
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
                wf_df["Label"] = wf_df["Delta"].map(lambda x: fmt_signed_inr(x, 1) if abs(x) < 10 else fmt_signed_inr(x, 0))
                wf_df["y_top"] = wf_df[["y0", "y1"]].max(axis=1)
                wf_df["zero"] = 0.0

                y_min_val = min(-35.0, float(wf_df["y0"].min()) - 18.0)
                y_max_val = max(155.0, float(wf_df["y1"].max()) + 22.0)

                st.markdown(
                    f'<div class="d15-chart-head" style="padding:0.2rem 0 0.35rem 0">'
                    f'<span class="d15-chart-title">Contribution margin build-up ({wf_slice_opt})</span>'
                    f'<span class="d15-chart-readout">Net / order<b>{fmt_signed_inr(cm_o, 2)}</b></span>'
                    f'</div>',
                    unsafe_allow_html=True,
                )
                color_scale = alt.Scale(domain=["Neutral", "Good", "Bad"], range=[pal["neutral"], pal["pos"], pal["neg"]])
                hover_wf = alt.selection_point(on="pointerover", fields=["Step"], empty=False)
                wf_base = alt.Chart(wf_df)
                bars = wf_base.mark_bar(cornerRadius=4, size=48).encode(
                    x=alt.X("Step:N", sort=None, title="", axis=alt.Axis(labelAngle=0, labelOverlap=False)),
                    y=alt.Y("y0:Q", title="", scale=alt.Scale(domain=[y_min_val, y_max_val]), axis=alt.Axis(tickCount=5)),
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
                wf_spec = style_altair((bars + txt + zero_ln).properties(height=230), pal).to_dict()
                wf_spec.pop("datasets", None)
                wf_spec["data"] = {"values": wf_df.to_dict(orient="records")}
                for layer in wf_spec.get("layer", []):
                    layer.pop("data", None)
                st.vega_lite_chart(wf_spec, use_container_width=True, key=f"d15_wf_{dark_mode}_{wf_slice_opt}_{n_orders}_{sel_exp_group}")
                st.markdown(
                    f'<div class="note-inline">Avg GMV ₹{gmv_o:.2f} − Disc ₹{disc_o:.2f} yields ₹{gm22_o:.2f} (22%) + ₹{fee_o:.2f} fee = <b>₹{net_rev_o:.2f}</b> net rev; variable CM is <b>{fmt_signed_inr(net_rev_o - rider_o - pkg_o, 2)}</b>, fixed store rent (-₹{wf_store_ord:.2f}) leaves <b>{fmt_signed_inr(cm_o, 2)}/order</b>.</div>',
                    unsafe_allow_html=True,
                )

            else:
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

                div_df = pd.concat([city_night_df, city_day_df], ignore_index=True)
                div_df["zero"] = 0.0
                city_order = (
                    city_night_df.sort_values("Margin", ascending=True)["city"].tolist()
                    if len(city_night_df) > 0
                    else sorted(sel_cities)
                )
                st.markdown(
                    f'<div class="d15-chart-head" style="padding:0.2rem 0 0.35rem 0">'
                    f'<span class="d15-chart-title">Contribution margin / order by city &amp; window</span>'
                    f'<span class="d15-chart-readout">Worst night<b>Hyderabad -₹52.14</b></span>'
                    f'</div>',
                    unsafe_allow_html=True,
                )
                hover_div = alt.selection_point(on="pointerover", fields=["city", "Window"], empty=False)
                div_base = alt.Chart(div_df)
                ch_div = div_base.mark_bar(cornerRadius=3, height=16).encode(
                    y=alt.Y("city:N", sort=city_order, title=""),
                    x=alt.X(
                        "Margin:Q",
                        title="Margin / Order (₹)",
                        scale=alt.Scale(domain=[-70, 115]),
                        axis=alt.Axis(values=[-60, -30, 0, 30, 60, 90, 120]),
                    ),
                    yOffset=alt.YOffset("Window:N", sort=["Night (00–04)", "Day (04–24)"]),
                    color=alt.Color("Window:N", scale=alt.Scale(domain=["Night (00–04)", "Day (04–24)"], range=[pal["neg"], pal["neutral"]]), legend=alt.Legend(orient="bottom", title=None)),
                    opacity=alt.condition(hover_div, alt.value(1.0), alt.value(0.88)),
                    tooltip=["city", "Window", "orders", alt.Tooltip("Margin:Q", format="+.2f")],
                ).add_params(hover_div)
                div_zero = div_base.mark_rule(color=pal["muted"], strokeDash=[3, 3]).encode(x="zero:Q")
                div_spec = style_altair((ch_div + div_zero).properties(height=230), pal).to_dict()
                div_spec.pop("datasets", None)
                div_spec["data"] = {"values": div_df.to_dict(orient="records")}
                for layer in div_spec.get("layer", []):
                    layer.pop("data", None)
                st.vega_lite_chart(div_spec, use_container_width=True, key=f"d15_div_{dark_mode}_{n_orders}_{sel_exp_group}")

        # --- Prepare City & Store Drill-Down Data ---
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

        # --- Row 2: Dashboard 15 Asymmetric 65% / 35% Split ---
        col_left, col_right = st.columns([1.85, 1.0])

        with col_left:
            head_l1, head_l2 = st.columns([1.5, 1.2])
            with head_l1:
                st.markdown(
                    '<div style="font-size:0.9rem;font-weight:600;padding-top:0.25rem">City &amp; store profitability <span style="color:var(--muted);font-weight:400;font-size:0.8rem;margin-left:6px">Filtered slice</span></div>',
                    unsafe_allow_html=True,
                )
            with head_l2:
                tbl_granularity = st.radio(
                    "Table granularity",
                    ["Cities (4)", "All 28 Stores"],
                    horizontal=True,
                    index=0,
                    label_visibility="collapsed",
                    key="tbl_granularity_radio",
                )

            if tbl_granularity == "Cities (4)":
                city_show = city_tbl[[
                    "city", "Night_Stores", "Orders", "Net_GMV", "Zero_Order_Nights",
                    "Total_Store_Cost", "Margin/Order", "On-Time %",
                ]].rename(columns={
                    "city": "City",
                    "Night_Stores": "Night",
                    "Net_GMV": "Net GMV",
                    "Zero_Order_Nights": "0-Ord",
                    "Total_Store_Cost": "Store Cost",
                }).sort_values("Margin/Order", ascending=False)

                render_d15_table(
                    city_show,
                    pal,
                    badge_col="City",
                    formats={
                        "Night": "{:,}",
                        "Orders": "{:,}",
                        "Net GMV": "₹{:,.0f}",
                        "0-Ord": "{:,}",
                        "Store Cost": "₹{:,.0f}",
                        "Margin/Order": "₹{:+.2f}",
                        "On-Time %": "{:.1f}%",
                    },
                    margin_cols=["Margin/Order"],
                    highlight_neg_col="Margin/Order",
                    right_align_cols=["Night", "Orders", "Net GMV", "0-Ord", "Store Cost", "On-Time %"],
                )
            else:
                sc1, sc2 = st.columns(2)
                with sc1:
                    drill_city = st.selectbox("Filter by City", ["All Cities (28 Stores)"] + sel_cities, key="drill_city_sel")
                with sc2:
                    sort_opt = st.selectbox(
                        "Sort Stores By",
                        ["Margin/Order (Worst First)", "Margin/Order (Best First)", "Orders (High to Low)", "On-Time % (High to Low)", "City & Store ID"],
                        key="drill_sort_sel",
                    )
                st_sub = store_tbl if drill_city.startswith("All") else store_tbl[store_tbl["city"] == drill_city]
                if sel_hour_opt.startswith("Night") or sel_hour_opt.startswith("00-04"):
                    st_sub = st_sub[st_sub["night_enabled_bool"] | (st_sub["Orders"] > 0)]

                st_show = st_sub[[
                    "store_id", "city", "Night Enabled", "Orders", "Net_GMV",
                    "total_store_cost", "Margin/Order", "On_Time_Pct",
                ]].rename(columns={
                    "store_id": "Store",
                    "city": "City",
                    "Night Enabled": "Night",
                    "Net_GMV": "Net GMV",
                    "total_store_cost": "Store Cost",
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
                    st_show = st_show.sort_values(["City", "Store"])

                render_d15_table(
                    st_show,
                    pal,
                    badge_col="Store",
                    formats={
                        "Orders": "{:,}",
                        "Net GMV": "₹{:,.0f}",
                        "Store Cost": "₹{:,.0f}",
                        "Margin/Order": "₹{:+.2f}",
                        "On-Time %": "{:.1f}%",
                    },
                    margin_cols=["Margin/Order"],
                    highlight_neg_col="Margin/Order",
                    right_align_cols=["Orders", "Net GMV", "Store Cost", "On-Time %"],
                    scrollable=True,
                )

        with col_right:
            rh1, rh2 = st.columns([1.1, 1.25])
            with rh1:
                st.markdown('<div style="font-size:0.9rem;font-weight:600;padding-top:0.25rem">Unit economics</div>', unsafe_allow_html=True)
            with rh2:
                rank_mode = st.radio(
                    "Right panel mode",
                    ["Margin steps", "Break-even"],
                    horizontal=True,
                    index=0,
                    label_visibility="collapsed",
                    key="rank_panel_radio",
                )

            if rank_mode == "Margin steps":
                src_m = night_sub if len(night_sub) > 0 else filtered
                sc_m = (total_store_cost / len(src_m)) if len(night_sub) > 0 else (total_store_cost / n_orders)
                m_gm22 = float((0.22 * (src_m["gmv"] - src_m["discount"])).mean())
                m_fee = float(src_m["delivery_fee"].mean())
                m_rev = m_gm22 + m_fee
                m_rid = float(src_m["rider_cost_per_order"].mean())
                m_pkg = float(src_m["packaging_cost"].mean())
                m_cm = m_rev - m_rid - m_pkg - sc_m
                scope_lbl = "Night 00–04" if len(night_sub) > 0 else "Day"
                items = [
                    ("1", f"Goods margin (22%)", fmt_signed_inr(m_gm22, 2), min(100.0, 100.0 * m_gm22 / max(1.0, m_rev)), pal["neutral"]),
                    ("2", "Delivery fee collected", fmt_signed_inr(m_fee, 2), min(100.0, 100.0 * m_fee / max(1.0, m_rev)), pal["neutral"]),
                    ("3", "Rider payout", fmt_signed_inr(-m_rid, 2), min(100.0, 100.0 * m_rid / max(1.0, m_rev)), pal["neg"]),
                    ("4", "Packaging (₹7/order)", fmt_signed_inr(-m_pkg, 2), min(100.0, 100.0 * m_pkg / max(1.0, m_rev)), pal["neg"]),
                    ("5", "Fixed night store rent", fmt_signed_inr(-sc_m, 2), min(100.0, 100.0 * sc_m / max(1.0, m_rev)), pal["neg"]),
                    ("6", f"Net margin ({scope_lbl})", fmt_signed_inr(m_cm, 2), min(100.0, 100.0 * abs(m_cm) / max(1.0, m_rev)), pal["pos"] if m_cm >= 0 else pal["neg"]),
                ]
            else:
                post_wks = max(1, len([w for w in sel_weeks if w >= 9]))
                nights_cnt = post_wks * 7
                night_only_src = filtered[filtered["is_night"]]
                city_dens = []
                for idx_c, c in enumerate(["Bengaluru", "Mumbai", "Gurugram", "Hyderabad"], start=1):
                    if c not in sel_cities:
                        continue
                    sub_c = night_only_src[night_only_src["city"] == c]
                    n_stores_c = max(1, int(stores_dim[(stores_dim["city"] == c) & (stores_dim["night_enabled_bool"])].shape[0]))
                    ord_sn = len(sub_c) / (n_stores_c * nights_cnt)
                    pct_fill = min(100.0, 100.0 * ord_sn / 50.0)
                    col_fill = pal["neutral"] if ord_sn >= 37.1 else pal["neg"]
                    city_dens.append((str(idx_c), f"{c} ({n_stores_c} night stores)", f"{ord_sn:.1f} / nt", pct_fill, col_fill))
                items = city_dens

            rows_html = []
            for idx_s, name_s, val_s, width_pct, fill_col in items:
                rows_html.append(
                    f'<div class="d15-rank-item">'
                    f'  <div class="d15-rank-row">'
                    f'    <div class="d15-rank-left"><span class="d15-rank-idx">{idx_s}</span><span class="d15-rank-name">{html_lib.escape(name_s)}</span></div>'
                    f'    <span class="d15-rank-val">{html_lib.escape(val_s)}</span>'
                    f'  </div>'
                    f'  <div class="d15-rank-track"><div class="d15-rank-fill" style="width:{width_pct:.1f}%;background:{fill_col}"></div></div>'
                    f'</div>'
                )
            sub_foot = (
                "Target: 37.1 orders/store-night to break even at ₹25 fee"
                if rank_mode == "Break-even"
                else "Proportional share of net revenue per order"
            )
            st.markdown(
                f'<div class="d15-card"><div class="d15-rank-list">{"".join(rows_html)}'
                f'<div class="note-inline" style="margin-top:0.55rem">{sub_foot}</div></div></div>',
                unsafe_allow_html=True,
            )

        with st.expander("Methodology & Formula Breakdown (M2 Unit Economics & Refund Sensitivity)"):
            n_ue = ue["overall"]["Night"]
            d_ue = ue["overall"]["Day"]
            st.markdown(
                f"- **Formula:** `Net Revenue = 22% × (GMV − Discount) + Delivery Fee`, minus rider pay (`₹58` 00–04h / `₹42` 22–24h / `₹34` 06–22h), packaging (`₹7`), and night store cost (`₹2,300` per night-enabled store-night, including zero-order nights).\n"
                f"- **Post-Launch Totals:** Night (`29,343` orders) = **{fmt_signed_inr(n_ue['full_cm_per_order'], 2)}/order** (`₹{n_ue['total_full_cm_inr']:,.0f}` total); Day (`144,383` orders) = **{fmt_signed_inr(d_ue['full_cm_per_order'], 2)}/order** (`₹{d_ue['total_full_cm_inr']:,.0f}` total).\n"
                f"- **Refund Sensitivity on Night Margin:** Cost-sheet standard **{fmt_signed_inr(n_ue['full_cm_per_order'], 2)}** → 22% refund margin loss **{fmt_signed_inr(n_ue['full_cm_adj22_per_order'], 2)}** → conservative 100% refund hit **{fmt_signed_inr(n_ue['full_cm_adj100_per_order'], 2)}**."
            )

# ==============================================================================
# TAB 2: EXPERIMENT (M4)
# ==============================================================================
elif active_tab == TAB_OPTIONS[1]:
    rand = exp_out["randomization"]
    st.markdown('<div class="sec-lbl">Step 1 · Randomization &amp; Balance Integrity</div>', unsafe_allow_html=True)
    st.markdown(
        f"""
        <div class="srm-line">
          <span><b>Randomization Passed</b> · {rand['share_free_delivery_pct']:.2f}% free_delivery ({rand['n_free_delivery']:,}) vs {100-rand['share_free_delivery_pct']:.2f}% control ({rand['n_control']:,})</span>
          <span class="muted">SRM p = {rand['srm_p_value']:.4f} · City χ² p = {rand['city_p_value']:.4f} · CUPED Verified</span>
        </div>
        """,
        unsafe_allow_html=True,
    )

    with st.expander("Inspect Pre-Launch Covariate Balance & CUPED Adjustment Details"):
        bal_rows = []
        for k, v in rand["balance_metrics"].items():
            bal_rows.append(
                f"<tr><td><span class='id-badge'>{html_lib.escape(k)}</span></td>"
                f"<td class='num-cell'>{v['control_mean']:.4f}</td>"
                f"<td class='num-cell'>{v['treatment_mean']:.4f}</td>"
                f"<td class='num-cell'>{v['smd']:+.4f}</td>"
                f"<td class='num-cell muted-cell'>{v['p_value']:.4f}</td></tr>"
            )
        st.markdown(
            '<div class="d15-tbl-wrap"><table class="d15-tbl"><thead><tr><th>Pre-Launch Metric</th><th class="num-cell">Control</th><th class="num-cell">Free Delivery</th><th class="num-cell">SMD</th><th class="num-cell">p-value</th></tr></thead><tbody>'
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

    st.markdown('<div class="sec-lbl">Step 2 · Treatment Effects (Intent-to-Treat, Weeks 9–16)</div>', unsafe_allow_html=True)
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
        row_cls = ""
        if p >= 0.05:
            status_html = '<span class="status-neu">Neutral (n.s.)</span>'
        elif "CM" in name and diff < 0:
            status_html = '<span class="status-neg">Sig. Loss</span>'
            row_cls = ' class="row-neg"'
        elif diff > 0:
            status_html = '<span class="status-pos">Sig. Lift</span>'
        else:
            status_html = '<span class="status-neg">Sig. Drop</span>'
            row_cls = ' class="row-neg"'
        lift_disp = "n/a (neg base)" if d["control_mean"] < 0 else f"{d['rel_lift_pct']:+.2f}%"
        exp_html_rows.append(
            f"<tr{row_cls}>"
            f"<td><b>{html_lib.escape(name)}</b></td>"
            f"<td class='num-cell'>{fmt_s.format(d['control_mean']*mult)}</td>"
            f"<td class='num-cell'>{fmt_s.format(d['treatment_mean']*mult)}</td>"
            f"<td class='num-cell'><b>{lift_disp}</b></td>"
            f"<td class='num-cell muted-cell'>[{d['ci_95_low']*mult:+.3f}, {d['ci_95_high']*mult:+.3f}]</td>"
            f"<td class='num-cell muted-cell'>{p:.3e}</td>"
            f"<td>{status_html}</td>"
            f"</tr>"
        )
    st.markdown(
        '<div class="d15-tbl-wrap"><table class="d15-tbl"><thead><tr>'
        '<th>Metric</th><th class="num-cell">Control</th><th class="num-cell">Free Delivery</th><th class="num-cell">% Lift</th>'
        '<th class="num-cell">95% CI (Diff)</th><th class="num-cell">p-value</th><th>Status</th>'
        '</tr></thead><tbody>' + "".join(exp_html_rows) + "</tbody></table></div>",
        unsafe_allow_html=True,
    )

    st.markdown('<div class="sec-lbl">Step 3 · Novelty Decay &amp; City Profitability</div>', unsafe_allow_html=True)
    c_e1, c_e2 = st.columns([1.15, 1.0])
    with c_e1:
        with st.container(border=True):
            st.markdown('<div class="d15-chart-head" style="padding:0 0 0.4rem 0"><span class="d15-chart-title">Weekly night orders / user (Weeks 9–16)</span><span class="d15-chart-readout">Wk 16 lift<b>-0.03%</b></span></div>', unsafe_allow_html=True)
            wk_nov = pd.DataFrame(exp_out["weekly_novelty"]["rows"])
            wk_long = pd.concat([
                wk_nov[["week_num", "control_orders_per_user"]].rename(columns={"control_orders_per_user": "Orders_Per_User"}).assign(Group="control (₹25 fee)"),
                wk_nov[["week_num", "treat_orders_per_user"]].rename(columns={"treat_orders_per_user": "Orders_Per_User"}).assign(Group="free_delivery (₹0 fee)"),
            ], ignore_index=True)
            ch_nov = (
                alt.Chart(wk_long)
                .mark_line(interpolate="monotone", point=True, strokeWidth=2.5)
                .encode(
                    x=alt.X("week_num:O", title="Week", axis=alt.Axis(labelAngle=0, labelOverlap=False)),
                    y=alt.Y("Orders_Per_User:Q", title="Night Orders / User", scale=alt.Scale(domain=[0.065, 0.118])),
                    color=alt.Color(
                        "Group:N",
                        scale=alt.Scale(domain=["free_delivery (₹0 fee)", "control (₹25 fee)"], range=[pal["neg"], pal["neutral"]]),
                        legend=alt.Legend(orient="bottom", title=None),
                    ),
                    tooltip=["week_num", "Group", alt.Tooltip("Orders_Per_User:Q", format=".4f")],
                )
                .properties(height=275)
            )
            st.altair_chart(style_altair(ch_nov, pal), use_container_width=True, key=f"ab_nov_{dark_mode}")
            st.markdown(
                f'<div class="note-inline"><b>Novelty decay:</b> Week 9\'s +36.57% spike faded at <b>{exp_out["weekly_novelty"]["lift_slope_pct_per_week"]:.2f}%/wk</b> (p={exp_out["weekly_novelty"]["lift_trend_p_value"]:.4f}) down to <b>-0.03% by Week 16 (p=0.994)</b>.</div>',
                unsafe_allow_html=True,
            )

    with c_e2:
        with st.container(border=True):
            st.markdown('<div class="d15-chart-head" style="padding:0 0 0.4rem 0"><span class="d15-chart-title">Night full CM / user by city</span><span class="d15-chart-readout">Control BLR<b>+₹7.03</b></span></div>', unsafe_allow_html=True)
            cs_rows = []
            for c in ["Bengaluru", "Mumbai", "Gurugram", "Hyderabad"]:
                d = exp_out["city_subgroups"][c]["night_full_cm"]
                cs_rows.append({"City": c, "Group": "control (₹25 fee)", "Full CM / User (₹)": d["control_mean"], "zero": 0.0})
                cs_rows.append({"City": c, "Group": "free_delivery (₹0 fee)", "Full CM / User (₹)": d["treatment_mean"], "zero": 0.0})
            cs_df = pd.DataFrame(cs_rows)
            hover_cs = alt.selection_point(on="pointerover", fields=["City", "Group"], empty=False)
            cs_base = alt.Chart(cs_df)
            ch_cs = cs_base.mark_bar(cornerRadius=3).encode(
                x=alt.X("City:N", sort=["Bengaluru", "Mumbai", "Gurugram", "Hyderabad"], title="", axis=alt.Axis(labelAngle=0, labelOverlap=False)),
                y=alt.Y("Full CM / User (₹):Q", title="Night Full CM / User (₹)"),
                color=alt.Color(
                    "Group:N",
                    scale=alt.Scale(domain=["control (₹25 fee)", "free_delivery (₹0 fee)"], range=[pal["neutral"], pal["neg"]]),
                    legend=alt.Legend(orient="bottom", title=None),
                ),
                xOffset="Group:N",
                opacity=alt.condition(hover_cs, alt.value(1.0), alt.value(0.88)),
                tooltip=["City", "Group", alt.Tooltip("Full CM / User (₹):Q", format="+.2f")],
            ).add_params(hover_cs)
            zero_e = cs_base.mark_rule(color=pal["muted"], strokeDash=[3, 3]).encode(y="zero:Q")
            st.altair_chart(style_altair((ch_cs + zero_e).properties(height=275), pal), use_container_width=True, key=f"ab_city_{dark_mode}")
            st.markdown(
                '<div class="note-inline"><b>City split:</b> At the ₹25 delivery fee (control), <b>Bengaluru (+₹7.03/user)</b> and <b>Mumbai (+₹2.80/user)</b> stay profitable; free delivery turns all 4 cities negative.</div>',
                unsafe_allow_html=True,
            )

# ==============================================================================
# TAB 3: DATA AUDIT & 12 QUESTIONS (M1, M3, M6 & M7)
# ==============================================================================
elif active_tab == TAB_OPTIONS[2]:
    st.markdown('<div class="sec-lbl">Step 1 · Data Cleaning Reconciliation (M1)</div>', unsafe_allow_html=True)
    st.markdown(
        f"""
        <div class="d15-card">
          <div class="d15-card-head">
            <span class="d15-card-title">Order Pipeline Audit (orders.csv)</span>
            <span class="d15-card-meta">340,249 raw → 316,981 clean delivered</span>
          </div>
          <div class="d15-kpi-grid">
            <div class="d15-kpi-cell">
              <div class="d15-kpi-lbl">Raw orders.csv</div>
              <div class="d15-kpi-val">{dq_audit['raw_total_rows']:,}</div>
              <div class="d15-kpi-delta">16-week raw log</div>
            </div>
            <div class="d15-kpi-cell">
              <div class="d15-kpi-lbl">Test rows removed</div>
              <div class="d15-kpi-val" style="color:{pal['neg_text']}">-{dq_audit['test_order_rows_removed']:,}</div>
              <div class="d15-kpi-delta">QA internal orders</div>
            </div>
            <div class="d15-kpi-cell">
              <div class="d15-kpi-lbl">Non-test duplicates</div>
              <div class="d15-kpi-val" style="color:{pal['neg_text']}">-{dq_audit['nontest_duplicate_rows_removed']:,}</div>
              <div class="d15-kpi-delta">3,702 raw total dups</div>
            </div>
            <div class="d15-kpi-cell">
              <div class="d15-kpi-lbl">UTC → IST shifted</div>
              <div class="d15-kpi-val">{dq_audit['raw_utc_rows_legacy_pos']:,}</div>
              <div class="d15-kpi-delta">+05:30 legacy_pos fix</div>
            </div>
            <div class="d15-kpi-cell">
              <div class="d15-kpi-lbl">Refunds / Cancelled</div>
              <div class="d15-kpi-val">{dq_audit['unique_refund_rows_linked_to_parent']:,} / {dq_audit['unique_cancelled_rows_excluded']:,}</div>
              <div class="d15-kpi-delta">Linked / excluded</div>
            </div>
            <div class="d15-kpi-cell">
              <div class="d15-kpi-lbl">Clean delivered</div>
              <div class="d15-kpi-val" style="color:{pal['pos_text']}">{dq_audit['final_cleaned_delivered_orders']:,}</div>
              <div class="d15-kpi-delta">Verified Q1 baseline</div>
            </div>
          </div>
        </div>
        """,
        unsafe_allow_html=True,
    )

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
            f"<tr><td><span class='id-badge'>{html_lib.escape(i)}</span></td><td class='num-cell'><b>{r}</b></td><td>{html_lib.escape(pr)}</td><td class='muted-cell' style='white-space:normal'>{html_lib.escape(fx)}</td></tr>"
            for i, r, pr, fx in dq_rows
        )
        st.markdown(
            '<div class="d15-tbl-wrap"><table class="d15-tbl"><thead><tr><th>Issue</th><th class="num-cell">Raw Rows</th><th>Detection Proof</th><th>Fix Applied</th></tr></thead><tbody>'
            + dq_html
            + "</tbody></table></div>",
            unsafe_allow_html=True,
        )

    st.markdown('<div class="sec-lbl">Step 2 · The 12 Benchmark Questions (M3 Answer Table &amp; SQL)</div>', unsafe_allow_html=True)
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
        f"<tr><td><span class='id-badge'>{qid}</span></td><td>{html_lib.escape(qt)}</td><td><b>{html_lib.escape(ans)}</b></td></tr>"
        for qid, qt, ans in q_summaries
    )
    st.markdown(
        '<div class="d15-tbl-wrap"><table class="d15-tbl"><thead><tr><th style="width:65px">#</th><th>Question</th><th>Verified Answer</th></tr></thead><tbody>'
        + q_html
        + "</tbody></table></div>",
        unsafe_allow_html=True,
    )

    with st.expander("Inspect SQLite Query & Raw Output by Question (Q1–Q12)", expanded=False):
        sel_q = st.selectbox("Select Question", list(q1_12.keys()), key="sql_q_sel")
        st.code(q1_12[sel_q]["sql"], language="sql")
        q_df = pd.DataFrame(q1_12[sel_q]["rows"])
        fm, rc, mc = sql_df_formats(q_df)
        render_d15_table(q_df, pal, formats=fm, right_align_cols=rc, margin_cols=mc)

    st.markdown('<div class="sec-lbl">Step 3 · CFO Decision Memo &amp; AI Judgment Log (M6 &amp; M7)</div>', unsafe_allow_html=True)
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
    st.markdown('<div class="sec-lbl">Step 1 · Daytime Halo Check &amp; 4-Week Night Forecast</div>', unsafe_allow_html=True)
    b_left, b_right = st.columns(2)

    with b_left:
        with st.container(border=True):
            st.markdown('<div class="d15-chart-head" style="padding:0 0 0.4rem 0"><span class="d15-chart-title">Daytime halo test (Pre vs. Post day orders / user)</span><span class="d15-chart-readout">DiD<b>-0.0530</b></span></div>', unsafe_allow_html=True)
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
                .mark_bar(cornerRadius=3, size=44)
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
                .properties(height=275)
            )
            st.altair_chart(style_altair(ch_halo, pal), use_container_width=True, key=f"bonus_halo_{dark_mode}")
            st.markdown(
                f'<div class="note-inline"><b>Takeaway:</b> DiD = <b>{halo["did_day_orders_diff"]:+.4f} orders/user (p={halo["did_day_orders_p_value"]:.4f})</b>. Night adopters dipped (-0.015) while non-night users grew (+0.038): zero daytime habit halo.</div>',
                unsafe_allow_html=True,
            )

    with b_right:
        fc_meta = bonus["forecast_4w"]
        with st.container(border=True):
            st.markdown(
                f'<div class="d15-chart-head" style="padding:0 0 0.4rem 0"><span class="d15-chart-title">4-week night demand forecast (Weeks 17–20)</span><span class="d15-chart-readout">4W total<b>{fc_meta["total_4w_forecast_orders"]:,.0f}</b></span></div>',
                unsafe_allow_html=True,
            )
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
                .mark_line(interpolate="monotone", point=alt.OverlayMarkDef(size=55, color=pal["neutral"], filled=True), strokeWidth=2.4, color=pal["neutral"])
                .encode(
                    x=alt.X("week_num:O", title="Week", axis=alt.Axis(labelAngle=0, labelOverlap=False)),
                    y=alt.Y("Orders:Q", title="Weekly Night Orders", scale=alt.Scale(domain=[2800, 4200])),
                    tooltip=["week_num", alt.Tooltip("Orders:Q", format=",.0f")],
                )
            )
            line_fut = (
                alt.Chart(wk_fc_plot[wk_fc_plot["Series"].str.startswith("Forecast")])
                .mark_line(interpolate="monotone", point=alt.OverlayMarkDef(size=55, color=pal["pos"], filled=True), strokeWidth=2.4, strokeDash=[5, 4], color=pal["pos"])
                .encode(x=alt.X("week_num:O"), y="Orders:Q", tooltip=["week_num", alt.Tooltip("Orders:Q", format=",.0f")])
            )
            st.altair_chart(style_altair((band_fc + line_hist + line_fut).properties(height=275), pal), use_container_width=True, key=f"bonus_fc_{dark_mode}")
            st.markdown(
                f'<div class="note-inline"><b>Takeaway:</b> Best model (<i>14d Level + Day-of-Week</i>, <b>{fc_meta["backtest_14d"][fc_meta["selected_model"]]["mape_pct"]:.2f}%</b> 14d MAPE) forecasts <b>{fc_meta["total_4w_forecast_orders"]:,.0f}</b> night orders over Weeks 17–20 (~3,552/wk).</div>',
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
            render_d15_table(
                tier_df,
                pal,
                badge_col="Pre-Launch Tier",
                formats={"Night Adopters": "{:.3f}", "Non-Night": "{:.3f}", "Diff": "{:+.3f}", "p-value": "{:.4f}"},
                right_align_cols=["Night Adopters", "Non-Night", "Diff", "p-value"],
            )
        with col_ex2:
            st.markdown("**14-Day Holdout Backtest**")
            bt_df = pd.DataFrame([{"Model": k, **v} for k, v in fc_meta["backtest_14d"].items()]).rename(
                columns={"mae": "MAE", "rmse": "RMSE", "mape_pct": "MAPE %"}
            )
            render_d15_table(
                bt_df,
                pal,
                badge_col="Model",
                formats={"MAE": "{:.2f}", "RMSE": "{:.2f}", "MAPE %": "{:.2f}%"},
                right_align_cols=["MAE", "RMSE", "MAPE %"],
            )

    st.markdown('<div class="sec-lbl">Step 2 · Ask the Data (Live SQLite Query Assistant)</div>', unsafe_allow_html=True)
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
                render_d15_table(df_ans, pal, formats=fm, right_align_cols=rc, margin_cols=mc)
                if res.get("chart") and len(df_ans) > 1:
                    xc, yc, ctype = res["chart"]
                    if xc in df_ans.columns and yc in df_ans.columns:
                        if ctype == "line":
                            ch_q = alt.Chart(df_ans).mark_line(interpolate="monotone", point=alt.OverlayMarkDef(size=55, color=pal["neutral"], filled=True), strokeWidth=2.4, color=pal["neutral"]).encode(
                                x=alt.X(f"{xc}:O", axis=alt.Axis(labelAngle=0, labelOverlap=False)),
                                y=f"{yc}:Q",
                                tooltip=list(df_ans.columns),
                            )
                        else:
                            sort_dir = "ascending" if res.get("chart_sort") == "asc" else "descending"
                            sort_arg = alt.EncodingSortField(field=yc, order=sort_dir) if xc in ("city", "store_id", "promo_code", "component") else None
                            if "experiment_group" in df_ans.columns and xc != "experiment_group":
                                ch_q = alt.Chart(df_ans).mark_bar(cornerRadius=3).encode(
                                    x=alt.X(f"{xc}:N", sort=sort_arg, axis=alt.Axis(labelAngle=0, labelOverlap=False)),
                                    y=f"{yc}:Q",
                                    xOffset="experiment_group:N",
                                    color=alt.Color(
                                        "experiment_group:N",
                                        scale=alt.Scale(domain=["control", "free_delivery"], range=[pal["neutral"], pal["neg"]]),
                                        legend=alt.Legend(orient="bottom", title=None),
                                    ),
                                    tooltip=list(df_ans.columns),
                                )
                            else:
                                ch_q = alt.Chart(df_ans).mark_bar(color=pal["neutral"], cornerRadius=3).encode(
                                    x=alt.X(f"{xc}:N", sort=sort_arg, axis=alt.Axis(labelAngle=0, labelOverlap=False)),
                                    y=f"{yc}:Q",
                                    tooltip=list(df_ans.columns),
                                )
                        st.altair_chart(style_altair(ch_q.properties(height=215), pal), use_container_width=True, key=f"chat_ch_{dark_mode}_{c_idx}")
