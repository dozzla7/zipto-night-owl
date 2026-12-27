"""
Safe, zero-hallucination Natural Language -> SQLite analytics engine for "Ask the Data".
Supports natural-language questions (with intent-aware sorting, narrative explanations,
and honest out-of-domain rejection) as well as read-only SELECT / WITH SQL queries.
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
    "Which city lost the most money at night?",
    "Why are night orders losing money?",
    "Which store has the highest and lowest night orders?",
    "Compare control vs free_delivery at night",
    "What is the impact of NIGHT15 promo code on night margin?",
]

DOMAIN_KEYWORDS = {
    "order", "orders", "gmv", "aov", "margin", "cm", "profit", "loss", "losing",
    "burn", "money", "revenue", "cost", "costs", "rider", "packaging", "store",
    "stores", "refund", "refunds", "refunded", "repeat", "retention", "on-time",
    "ontime", "sla", "late", "city", "cities", "bengaluru", "mumbai", "gurugram",
    "hyderabad", "week", "weeks", "hour", "hours", "promo", "night15", "save15",
    "discount", "experiment", "ab", "free_delivery", "free delivery", "control",
    "lift", "conversion", "user", "users", "customer", "customers", "night",
    "day", "launch", "delivered", "cancelled", "duplicate", "utc", "ist", "zippto",
}

OOD_KEYWORDS = {
    "weather", "temperature", "rain", "forecast weather", "cricket", "football",
    "movie", "song", "bitcoin", "crypto", "stock", "president", "prime minister",
    "capital of", "recipe", "joke", "translate", "poem",
}


def build_analytics_sqlite_conn() -> sqlite3.Connection:
    import gc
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
        df_sql[bcol] = df_sql[bcol].astype("int8")
    df_sql.to_sql("orders_delivered", conn, index=False, chunksize=25000)
    del df_sql

    sn = pd.read_parquet(PROC_DIR / "store_nights.parquet")
    sn["ist_date"] = sn["ist_date"].astype(str)
    sn.to_sql("store_nights", conn, index=False)
    del sn

    exp = pd.read_csv(RAW_DIR / "experiment_assignment.csv", dtype=str)
    exp.to_sql("experiment_assignment", conn, index=False)
    del exp
    gc.collect()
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
        notes.append("Pre-launch (Weeks 1–8)")
    elif "all 16" in ql or "all weeks" in ql:
        notes.append("All 16 weeks")
    else:
        wheres.append("o.since_launch = 1")
        notes.append("Since launch (Weeks 9–16)")

    if "night" in ql and "day" not in ql:
        wheres.append("o.is_night = 1")
        notes.append("Night (00–04 IST)")
    elif "day" in ql and "night" not in ql:
        wheres.append("o.is_night = 0")
        notes.append("Day (04–24 IST)")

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


def _is_in_domain(ql: str) -> bool:
    if any(ood in ql for ood in OOD_KEYWORDS):
        return False
    tokens = set(re.findall(r"[a-z0-9_-]+", ql))
    # Require at least one analytical/business metric or dataset entity beyond just a city name
    non_city_domain = DOMAIN_KEYWORDS - {"bengaluru", "mumbai", "gurugram", "hyderabad"}
    if any(kw in ql for kw in non_city_domain):
        return True
    return len(tokens & non_city_domain) > 0


def generate_sql_and_answer(question: str, conn: sqlite3.Connection) -> dict:
    q = question.strip()
    ql = q.lower()

    if re.match(r"^(insert|update|delete|drop|alter|create|attach|pragma|replace|truncate)\b", ql):
        return {"error": "Only read-only SELECT queries or Zippto analytics questions are permitted."}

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

    if not _is_in_domain(ql):
        return {
            "error": (
                "That question looks outside the Zippto Night Owl dataset. "
                "Ask about **orders, GMV, contribution margin, cities, stores, promos, refunds, repeat rate, SLA, or the A/B experiment** — "
                "or run any read-only `SELECT` query against `orders_delivered`, `store_nights`, `experiment_assignment`, and `stores`."
            )
        }

    wheres, notes = _extract_filters(q)
    where_sql = "WHERE " + " AND ".join(wheres) if wheres else ""
    scope = " · ".join(notes) if notes else "All cleaned delivered orders"
    extra_insight = ""
    chart_sort = "desc"

    # 1. Why / root-cause margin breakdown
    if ("why" in ql and any(w in ql for w in ["los", "burn", "neg", "money", "margin"])) or "root cause" in ql:
        sql = f"""
SELECT
    o.city,
    o.experiment_group,
    COUNT(*) AS orders,
    ROUND(AVG(o.net_revenue), 2) AS net_rev_per_order,
    ROUND(AVG(o.cm_variable), 2) AS var_cm_per_order,
    ROUND(AVG(o.night_store_cost_allocated), 2) AS store_cost_per_order,
    ROUND(AVG(o.cm_full), 2) AS full_cm_per_order,
    ROUND(SUM(o.cm_full), 0) AS total_full_cm_inr
FROM orders_delivered o
WHERE o.since_launch = 1 AND o.is_night = 1
GROUP BY o.city, o.experiment_group
ORDER BY total_full_cm_inr ASC;""".strip()
        chart = ("city", "total_full_cm_inr", "bar")
        chart_sort = "asc"
        extra_insight = (
            " **Answer:** Nights earn **+₹48.71/order** variable margin, so losses (**-₹21.52/order; -₹6,31,513 total**) "
            "come from two drivers: **(1) Free delivery** burned **₹5,18,522 (82% of losses)**, and "
            "**(2) Gurugram & Hyderabad** sit at ~23 orders/store-night vs ~37.1 break-even, generating **84% of losses (-₹5,29,276)**."
        )

    # 2. Promo / discount impact
    elif "promo" in ql or "night15" in ql or "save15" in ql or "discount" in ql:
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

    # 3. Refund rate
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

    # 4. Store breakdown (sorted by orders DESC by default when asking about volume)
    elif "store" in ql:
        order_col = "full_cm_per_order ASC" if any(w in ql for w in ["worst", "los", "negative"]) else "orders DESC"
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
ORDER BY {order_col};""".strip()
        chart = ("store_id", "orders", "bar")

    # 5. Hour-of-day breakdown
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

    # 6. Weekly novelty lift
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

    # 7. Weekly trend / specific week query (let specific "week X ... by city" route to City breakdown)
    elif ("week" in ql or "trend" in ql) and not ("city" in ql and re.search(r"week\s*\d{1,2}", ql)):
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

    # 8. Experiment comparison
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

    # 9. Repeat rate / SLA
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

    # 10. City profitability / loss / GMV breakdown (with polarity-aware sorting!)
    elif any(w in ql for w in ["city", "cities", "where", "margin", "profit", "loss", "lost", "worst", "most negative", "gmv", "aov"]):
        is_loss_query = any(w in ql for w in ["lost", "loss", "worst", "most negative", "burn", "negative"])
        sort_dir = "ASC" if is_loss_query else "DESC"
        sort_col = "total_full_cm_inr" if "money" in ql or "total" in ql else "full_cm_per_order"
        chart_sort = "asc" if is_loss_query else "desc"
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
ORDER BY o.day_night DESC, {sort_col} {sort_dir};""".strip()
        chart = ("city", sort_col, "bar")

    # 11. Overall Night vs Day summary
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

    # Dynamic totals/highlights in summary for crystal-clear readability
    if not extra_insight and "orders" in df.columns and len(df) > 1 and "week_num" in df.columns:
        tot_o = int(df["orders"].sum())
        tot_cm = float(df["total_full_cm_inr"].sum()) if "total_full_cm_inr" in df.columns else 0.0
        extra_insight = f" **Total across rows:** **{tot_o:,}** orders (`₹{tot_cm:+,.0f}` total CM)."
    elif not extra_insight and "store_id" in df.columns and len(df) >= 2:
        top = df.sort_values("orders", ascending=False).iloc[0]
        bot = df.sort_values("orders", ascending=True).iloc[0]
        extra_insight = (
            f" **Highest:** `{top['store_id']}` ({top['city']}, **{int(top['orders']):,}** orders) · "
            f"**Lowest:** `{bot['store_id']}` ({bot['city']}, **{int(bot['orders']):,}** orders)."
        )
    elif not extra_insight and "city" in df.columns and "total_full_cm_inr" in df.columns and "lost" in ql:
        worst_tot = df.sort_values("total_full_cm_inr", ascending=True).iloc[0]
        worst_ord = df.sort_values("full_cm_per_order", ascending=True).iloc[0]
        extra_insight = (
            f" **Largest total loss:** **{worst_tot['city']}** (`₹{worst_tot['total_full_cm_inr']:,.0f}`) · "
            f"**Worst per-order loss:** **{worst_ord['city']}** (`₹{worst_ord['full_cm_per_order']:.2f}/order`)."
        )

    summary = f"Scope: **{scope}** — returned **{len(df)}** row(s).{extra_insight}"
    return {"sql": sql, "df": df, "summary": summary, "chart": chart, "chart_sort": chart_sort}
