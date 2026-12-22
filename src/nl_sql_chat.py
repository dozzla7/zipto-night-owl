"""
Safe, zero-hallucination Natural Language -> SQLite analytics engine for "Ask the Data".
Builds a fast in-memory SQLite connection from lean Parquet/CSV columns (~1-2s),
and executes CTE-optimized read-only SELECT queries (<0.3s each).
"""
import re
import sqlite3
from pathlib import Path
from typing import Tuple
import pandas as pd

PROC_DIR = Path("data/processed")
RAW_DIR = Path("1797833337810-zippto_night_owl_v1.1(1)")

STARTER_QUESTIONS = [
    "Which city had the highest refund rate at night?",
    "What is the contribution margin per night order by city?",
    "Compare control vs free_delivery night orders and margin per user",
    "Which store has the highest and lowest night orders?",
    "What is the impact of NIGHT15 promo code on night margin?",
    "Show weekly night orders and margin since launch",
]


def build_analytics_sqlite_conn() -> sqlite3.Connection:
    conn = sqlite3.connect(":memory:", check_same_thread=False)
    cols = [
        "order_id", "customer_id", "store_id", "city", "ist_hour", "hour_band",
        "week_num", "is_night", "day_night", "since_launch", "gmv", "discount",
        "delivery_fee", "promo_code", "refund_amount", "net_gmv", "on_time",
        "net_revenue", "cm_variable", "night_store_cost_allocated", "cm_full",
        "experiment_group",
    ]
    df_sql = pd.read_parquet(PROC_DIR / "orders_delivered.parquet", columns=cols)
    for bcol in ["is_night", "since_launch", "on_time"]:
        df_sql[bcol] = df_sql[bcol].astype(int)
    df_sql.to_sql("orders_delivered", conn, index=False, chunksize=50000)

    sn = pd.read_parquet(PROC_DIR / "store_nights.parquet")
    sn["ist_date"] = sn["ist_date"].astype(str)
    sn.to_sql("store_nights", conn, index=False)

    pd.read_csv(RAW_DIR / "experiment_assignment.csv", dtype=str).to_sql("experiment_assignment", conn, index=False)
    pd.read_csv(RAW_DIR / "stores.csv", dtype=str).to_sql("stores", conn, index=False)

    conn.execute("CREATE INDEX idx_exp_cust ON experiment_assignment(customer_id);")
    conn.commit()
    return conn


def _extract_filters(q: str) -> Tuple[list, list]:
    ql = q.lower()
    wheres = []
    notes = []

    if "pre-launch" in ql or "before launch" in ql or "weeks 1-8" in ql or "week 1-8" in ql:
        wheres.append("o.since_launch = 0")
        notes.append("Pre-launch (Weeks 1-8)")
    elif "all 16" in ql or "all weeks" in ql:
        notes.append("All 16 weeks")
    else:
        wheres.append("o.since_launch = 1")
        notes.append("Since launch (Weeks 9-16)")

    if "night" in ql and "day" not in ql:
        wheres.append("o.is_night = 1")
        notes.append("Night (00-04 IST)")
    elif "day" in ql and "night" not in ql:
        wheres.append("o.is_night = 0")
        notes.append("Day (06-23 IST)")

    cities = [c for c in ["Bengaluru", "Mumbai", "Gurugram", "Hyderabad"] if c.lower() in ql]
    if cities:
        c_list = ", ".join(f"'{c}'" for c in cities)
        wheres.append(f"o.city IN ({c_list})")
        notes.append(f"Cities: {', '.join(cities)}")

    if "free_delivery" in ql or "free delivery" in ql:
        if "control" not in ql and "compare" not in ql and "vs" not in ql:
            wheres.append("o.experiment_group = 'free_delivery'")
            notes.append("Group: free_delivery")
    elif "control" in ql and "vs" not in ql and "compare" not in ql:
        wheres.append("o.experiment_group = 'control'")
        notes.append("Group: control")

    wk_match = re.search(r"week\s*(\d{1,2})", ql)
    if wk_match:
        wk = int(wk_match.group(1))
        if 1 <= wk <= 16:
            wheres = [w for w in wheres if "since_launch" not in w]
            wheres.append(f"o.week_num = {wk}")
            notes.append(f"Week {wk}")

    return wheres, notes


def generate_sql_and_answer(question: str, conn: sqlite3.Connection) -> dict:
    q = question.strip()
    ql = q.lower()

    if re.match(r"^(insert|update|delete|drop|alter|create|attach|pragma|replace|truncate)\b", ql):
        return {"error": "Only read-only SELECT queries or natural-language questions are permitted."}

    if ql.startswith("select ") or ql.startswith("with "):
        forbidden = re.search(r"\b(insert|update|delete|drop|alter|create|attach|pragma|replace)\b", ql)
        if forbidden:
            return {"error": f"Only read-only SELECT queries are permitted (blocked `{forbidden.group(1)}`)."}
        try:
            df = pd.read_sql_query(q, conn)
            return {
                "sql": q,
                "df": df,
                "summary": f"Executed custom SQL query — returned **{len(df)}** row(s).",
                "chart": None,
            }
        except Exception as exc:
            return {"error": f"SQL error: {exc}", "sql": q}

    wheres, notes = _extract_filters(q)
    where_sql = "WHERE " + " AND ".join(wheres) if wheres else ""

    if "promo" in ql or "night15" in ql or "save15" in ql or "discount" in ql:
        sql = f"""
SELECT
    CASE WHEN o.promo_code = '' THEN '(No Promo)' ELSE o.promo_code END AS promo_code,
    COUNT(*) AS orders,
    ROUND(AVG(o.gmv), 2) AS avg_gmv,
    ROUND(AVG(o.discount), 2) AS avg_discount,
    ROUND(AVG(o.cm_variable), 2) AS var_cm_per_order,
    ROUND(AVG(o.cm_full), 2) AS full_cm_per_order
FROM orders_delivered o
{where_sql}
GROUP BY 1
ORDER BY orders DESC;""".strip()
        chart = ("promo_code", "full_cm_per_order", "bar")

    elif "store" in ql:
        sql = f"""
SELECT
    o.city,
    o.store_id,
    COUNT(*) AS orders,
    ROUND(COUNT(*) / 56.0, 1) AS orders_per_night,
    ROUND(SUM(o.net_gmv), 0) AS net_gmv,
    ROUND(AVG(o.cm_variable), 2) AS var_cm_per_order,
    ROUND(AVG(o.cm_full), 2) AS full_cm_per_order,
    ROUND(SUM(o.cm_full), 0) AS total_full_cm_inr
FROM orders_delivered o
{where_sql}
GROUP BY o.city, o.store_id
ORDER BY full_cm_per_order DESC;""".strip()
        chart = ("store_id", "full_cm_per_order", "bar")

    elif "hour" in ql or "time of day" in ql:
        sql = f"""
SELECT
    o.ist_hour AS hour_ist,
    o.hour_band,
    COUNT(*) AS orders,
    ROUND(AVG(o.gmv), 2) AS aov_gmv,
    ROUND(100.0 * AVG(o.on_time), 2) AS on_time_pct,
    ROUND(AVG(o.cm_full), 2) AS full_cm_per_order,
    ROUND(SUM(o.cm_full), 0) AS total_full_cm_inr
FROM orders_delivered o
{where_sql}
GROUP BY o.ist_hour, o.hour_band
ORDER BY o.ist_hour;""".strip()
        chart = ("hour_ist", "full_cm_per_order", "bar")

    elif ("lift" in ql and "week" in ql) or ("novelty" in ql):
        sql = """
WITH wk_users AS (
    SELECT
        o.week_num,
        o.experiment_group,
        COUNT(*) AS night_orders
    FROM orders_delivered o
    WHERE o.since_launch = 1 AND o.is_night = 1
    GROUP BY o.week_num, o.experiment_group
),
grp_sizes AS (
    SELECT experiment_group, COUNT(*) AS n_users
    FROM experiment_assignment
    GROUP BY experiment_group
)
SELECT
    w.week_num,
    ROUND(1.0 * MAX(CASE WHEN w.experiment_group='control' THEN w.night_orders END)
        / MAX(CASE WHEN g.experiment_group='control' THEN g.n_users END), 4) AS control_orders_per_user,
    ROUND(1.0 * MAX(CASE WHEN w.experiment_group='free_delivery' THEN w.night_orders END)
        / MAX(CASE WHEN g.experiment_group='free_delivery' THEN g.n_users END), 4) AS treat_orders_per_user,
    ROUND(100.0 * (
        (1.0 * MAX(CASE WHEN w.experiment_group='free_delivery' THEN w.night_orders END)
            / MAX(CASE WHEN g.experiment_group='free_delivery' THEN g.n_users END))
        - (1.0 * MAX(CASE WHEN w.experiment_group='control' THEN w.night_orders END)
            / MAX(CASE WHEN g.experiment_group='control' THEN g.n_users END))
    ) / (1.0 * MAX(CASE WHEN w.experiment_group='control' THEN w.night_orders END)
        / MAX(CASE WHEN g.experiment_group='control' THEN g.n_users END)), 2) AS lift_pct
FROM wk_users w
JOIN grp_sizes g ON w.experiment_group = g.experiment_group
GROUP BY w.week_num
ORDER BY w.week_num;""".strip()
        chart = ("week_num", "lift_pct", "line")

    elif "week" in ql or "trend" in ql:
        sql = f"""
SELECT
    o.week_num,
    o.day_night,
    COUNT(*) AS orders,
    ROUND(SUM(o.net_gmv), 0) AS net_gmv,
    ROUND(AVG(o.gmv), 2) AS aov,
    ROUND(AVG(o.cm_full), 2) AS full_cm_per_order,
    ROUND(SUM(o.cm_full), 0) AS total_full_cm_inr
FROM orders_delivered o
{where_sql}
GROUP BY o.week_num, o.day_night
ORDER BY o.week_num, o.day_night;""".strip()
        chart = ("week_num", "orders", "line")

    elif "experiment" in ql or "free_delivery" in ql or "free delivery" in ql or "control" in ql or "ab test" in ql:
        sql = f"""
WITH cust_agg AS (
    SELECT
        o.customer_id,
        COUNT(*) AS orders,
        SUM(o.gmv) AS gmv,
        SUM(o.cm_variable) AS var_cm,
        SUM(o.cm_full) AS full_cm
    FROM orders_delivered o
    {where_sql}
    GROUP BY o.customer_id
)
SELECT
    e.experiment_group,
    COUNT(*) AS assigned_users,
    COALESCE(SUM(c.orders), 0) AS total_orders,
    ROUND(100.0 * AVG(CASE WHEN COALESCE(c.orders, 0) >= 1 THEN 1.0 ELSE 0.0 END), 2) AS conversion_pct,
    ROUND(AVG(COALESCE(c.orders, 0)), 4) AS orders_per_user,
    ROUND(AVG(COALESCE(c.gmv, 0.0)), 2) AS gmv_per_user,
    ROUND(AVG(COALESCE(c.var_cm, 0.0)), 2) AS var_cm_per_user,
    ROUND(AVG(COALESCE(c.full_cm, 0.0)), 2) AS full_cm_per_user
FROM experiment_assignment e
LEFT JOIN cust_agg c ON e.customer_id = c.customer_id
GROUP BY e.experiment_group
ORDER BY e.experiment_group DESC;""".strip()
        chart = ("experiment_group", "full_cm_per_user", "bar")

    elif "refund" in ql:
        sql = f"""
SELECT
    o.city,
    COUNT(*) AS orders,
    ROUND(SUM(o.gmv), 2) AS gross_gmv,
    ROUND(SUM(o.refund_amount), 2) AS refunded_gmv,
    ROUND(100.0 * SUM(o.refund_amount) / SUM(o.gmv), 2) AS refund_rate_pct,
    ROUND(AVG(o.cm_full), 2) AS full_cm_per_order
FROM orders_delivered o
{where_sql}
GROUP BY o.city
ORDER BY refund_rate_pct DESC;""".strip()
        chart = ("city", "refund_rate_pct", "bar")

    elif "repeat" in ql or "customer" in ql or "on-time" in ql or "ontime" in ql or "sla" in ql:
        sql = f"""
WITH cust AS (
    SELECT
        o.city,
        o.customer_id,
        COUNT(*) AS orders
    FROM orders_delivered o
    {where_sql}
    GROUP BY o.city, o.customer_id
),
rep AS (
    SELECT
        city,
        COUNT(*) AS active_customers,
        ROUND(100.0 * AVG(CASE WHEN orders >= 2 THEN 1.0 ELSE 0.0 END), 2) AS repeat_rate_pct
    FROM cust
    GROUP BY city
)
SELECT
    o.city,
    COUNT(*) AS orders,
    r.active_customers,
    r.repeat_rate_pct,
    ROUND(100.0 * AVG(o.on_time), 2) AS on_time_pct,
    ROUND(100.0 * SUM(o.refund_amount) / SUM(o.gmv), 2) AS refund_rate_pct,
    ROUND(AVG(o.cm_full), 2) AS full_cm_per_order
FROM orders_delivered o
JOIN rep r ON o.city = r.city
{where_sql}
GROUP BY o.city, r.active_customers, r.repeat_rate_pct
ORDER BY orders DESC;""".strip()
        chart = ("city", "repeat_rate_pct", "bar")

    elif "city" in ql or "cities" in ql or "where" in ql or "margin" in ql or "profit" in ql or "loss" in ql:
        sql = f"""
SELECT
    o.city,
    o.day_night,
    COUNT(*) AS orders,
    ROUND(SUM(o.net_gmv), 0) AS net_gmv,
    ROUND(AVG(o.gmv), 2) AS aov_gmv,
    ROUND(AVG(o.net_revenue), 2) AS net_rev_per_order,
    ROUND(AVG(o.cm_variable), 2) AS var_cm_per_order,
    ROUND(AVG(o.night_store_cost_allocated), 2) AS store_cost_per_order,
    ROUND(AVG(o.cm_full), 2) AS full_cm_per_order,
    ROUND(SUM(o.cm_full), 0) AS total_full_cm_inr
FROM orders_delivered o
{where_sql}
GROUP BY o.city, o.day_night
ORDER BY o.day_night DESC, full_cm_per_order DESC;""".strip()
        chart = ("city", "full_cm_per_order", "bar")

    else:
        sql = f"""
SELECT
    o.day_night,
    COUNT(*) AS orders,
    ROUND(SUM(o.net_gmv), 0) AS net_gmv,
    ROUND(AVG(o.gmv), 2) AS aov_gmv,
    ROUND(100.0 * AVG(o.on_time), 2) AS on_time_pct,
    ROUND(100.0 * SUM(o.refund_amount) / SUM(o.gmv), 2) AS refund_rate_pct,
    ROUND(AVG(o.cm_variable), 2) AS var_cm_per_order,
    ROUND(AVG(o.cm_full), 2) AS full_cm_per_order,
    ROUND(SUM(o.cm_full), 0) AS total_full_cm_inr
FROM orders_delivered o
{where_sql}
GROUP BY o.day_night
ORDER BY o.day_night DESC;""".strip()
        chart = ("day_night", "full_cm_per_order", "bar")

    df = pd.read_sql_query(sql, conn)
    scope = " · ".join(notes) if notes else "All cleaned delivered orders"
    summary = f"Scope: **{scope}** — returned **{len(df)}** row(s) directly from SQLite."
    return {"sql": sql, "df": df, "summary": summary, "chart": chart}
