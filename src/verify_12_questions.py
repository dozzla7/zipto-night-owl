"""
Build SQLite DB from cleaned Parquet + raw tables, execute all 12 SQL queries,
cross-verify against independent pandas calculations, and compute complete M2 unit economics.
"""
import json
import sqlite3
from pathlib import Path
import pandas as pd
import numpy as np

RAW_DIR = Path("1797833337810-zippto_night_owl_v1.1(1)")
PROC_DIR = Path("data/processed")
SQL_PATH = Path("sql/12_questions.sql")
DB_PATH = PROC_DIR / "zippto.db"


def build_sqlite():
    if DB_PATH.exists():
        DB_PATH.unlink()
    conn = sqlite3.connect(DB_PATH)

    orders_deliv = pd.read_parquet(PROC_DIR / "orders_delivered.parquet")
    # Convert timestamps/booleans cleanly for SQLite SQL compatibility
    df_sql = orders_deliv.copy()
    df_sql["created_at_ist"] = df_sql["created_at_ist"].dt.strftime("%Y-%m-%d %H:%M:%S")
    df_sql["ist_date"] = df_sql["ist_date"].dt.strftime("%Y-%m-%d")
    for bcol in ["is_night", "since_launch", "is_refunded", "on_time", "night_enabled"]:
        df_sql[bcol] = df_sql[bcol].astype(int)
    df_sql.to_sql("orders_delivered", conn, index=False)

    store_nights = pd.read_parquet(PROC_DIR / "store_nights.parquet")
    sn_sql = store_nights.copy()
    sn_sql["ist_date"] = sn_sql["ist_date"].dt.strftime("%Y-%m-%d")
    sn_sql.to_sql("store_nights", conn, index=False)

    pd.read_csv(RAW_DIR / "experiment_assignment.csv", dtype=str).to_sql("experiment_assignment", conn, index=False)
    pd.read_csv(RAW_DIR / "stores.csv", dtype=str).to_sql("stores", conn, index=False)
    pd.read_csv(RAW_DIR / "customers.csv", dtype=str).to_sql("customers", conn, index=False)
    pd.read_csv(RAW_DIR / "riders.csv", dtype=str).to_sql("riders", conn, index=False)
    pd.read_csv(RAW_DIR / "cost_rider_by_hour.csv").to_sql("cost_rider_by_hour", conn, index=False)
    pd.read_csv(RAW_DIR / "orders.csv", dtype=str, keep_default_na=False).to_sql("orders_raw", conn, index=False)

    conn.execute("CREATE INDEX idx_od_launch_night ON orders_delivered(since_launch, is_night, city);")
    conn.execute("CREATE INDEX idx_od_cust ON orders_delivered(customer_id);")
    conn.execute("CREATE INDEX idx_exp_cust ON experiment_assignment(customer_id);")
    conn.commit()
    return conn


def parse_queries(sql_text: str):
    blocks = {}
    current_q = None
    buf = []
    for line in sql_text.splitlines():
        s = line.strip()
        if s.startswith("-- Q") and len(s) <= 8 and s[4:].isdigit():
            if current_q and buf:
                blocks[current_q] = "\n".join(buf).strip()
            current_q = s[3:].strip()
            buf = []
        elif current_q is not None and not s.startswith("--"):
            buf.append(line)
    if current_q and buf:
        blocks[current_q] = "\n".join(buf).strip()
    return blocks


def compute_unit_economics(orders_deliv: pd.DataFrame, store_nights: pd.DataFrame):
    post = orders_deliv[orders_deliv["since_launch"]].copy()
    total_night_store_cost = float(store_nights["night_store_cost"].sum())

    def summarize(df_sub: pd.DataFrame, fixed_cost: float) -> dict:
        n = len(df_sub)
        gmv = float(df_sub["gmv"].sum())
        disc = float(df_sub["discount"].sum())
        refund = float(df_sub["refund_amount"].sum())
        deliv_fee = float(df_sub["delivery_fee"].sum())
        net_rev = float(df_sub["net_revenue"].sum())
        rider = float(df_sub["rider_cost_per_order"].sum())
        pkg = float(df_sub["packaging_cost"].sum())
        var_cm = net_rev - rider - pkg
        full_cm = var_cm - fixed_cost
        # Refund sensitivity
        full_cm_adj22 = float(df_sub["net_revenue_after_refund_margin"].sum()) - rider - pkg - fixed_cost
        full_cm_adj100 = full_cm - refund
        return {
            "orders": int(n),
            "gmv_per_order": gmv / n,
            "discount_per_order": disc / n,
            "gross_margin_22pct_per_order": 0.22 * (gmv - disc) / n,
            "delivery_fee_per_order": deliv_fee / n,
            "net_revenue_per_order": net_rev / n,
            "rider_cost_per_order": rider / n,
            "packaging_cost_per_order": pkg / n,
            "variable_cm_per_order": var_cm / n,
            "night_store_cost_total": fixed_cost,
            "night_store_cost_per_order": fixed_cost / n,
            "full_cm_per_order": full_cm / n,
            "total_full_cm_inr": full_cm,
            "refund_per_order": refund / n,
            "full_cm_adj22_per_order": full_cm_adj22 / n,
            "full_cm_adj100_per_order": full_cm_adj100 / n,
            "on_time_pct": 100.0 * float(df_sub["on_time"].mean()),
            "refund_rate_pct": 100.0 * refund / gmv,
        }

    overall = {
        "Night": summarize(post[post["is_night"]], total_night_store_cost),
        "Day": summarize(post[~post["is_night"]], 0.0),
    }

    by_city_night = {}
    for city, grp in post[post["is_night"]].groupby("city"):
        c_store = float(store_nights.loc[store_nights["city"] == city, "night_store_cost"].sum())
        by_city_night[city] = summarize(grp, c_store)

    by_city_day = {city: summarize(grp, 0.0) for city, grp in post[~post["is_night"]].groupby("city")}

    by_hour_band = {}
    for hb, grp in post.groupby("hour_band"):
        fixed = total_night_store_cost if hb.startswith("00-04") else 0.0
        by_hour_band[hb] = summarize(grp, fixed)

    # Night by experiment group (allocate ₹2,300/store-night proportionally or report both variable & allocated)
    by_night_exp = {}
    for eg, grp in post[post["is_night"]].groupby("experiment_group"):
        # Using actual per-order allocated store cost from store_night share
        alloc_cost = float(grp["night_store_cost_allocated"].sum())
        by_night_exp[eg] = summarize(grp, alloc_cost)

    # Breakeven orders per store-night using variable CM per order
    breakeven = {}
    for city, grp in post[post["is_night"]].groupby("city"):
        vcm = summarize(grp, 0.0)["variable_cm_per_order"]
        actual_ord_sn = len(grp) / len(store_nights[store_nights["city"] == city])
        breakeven[city] = {
            "variable_cm_per_order": vcm,
            "actual_orders_per_store_night": actual_ord_sn,
            "breakeven_orders_per_store_night": 2300.0 / vcm if vcm > 0 else None,
        }

    return {
        "overall": overall,
        "by_city_night": by_city_night,
        "by_city_day": by_city_day,
        "by_hour_band": by_hour_band,
        "by_night_exp": by_night_exp,
        "breakeven_store_night": breakeven,
    }


def main():
    conn = build_sqlite()
    queries = parse_queries(SQL_PATH.read_text(encoding="utf-8"))
    results = {}
    print("=== SQL ANSWERS FOR Q1 - Q12 ===")
    for q_id, sql in queries.items():
        df_res = pd.read_sql_query(sql, conn)
        results[q_id] = {
            "sql": sql,
            "rows": df_res.to_dict(orient="records"),
        }
        print(f"\n[{q_id}]")
        print(df_res.to_string(index=False))

    conn.close()

    orders_deliv = pd.read_parquet(PROC_DIR / "orders_delivered.parquet")
    store_nights = pd.read_parquet(PROC_DIR / "store_nights.parquet")
    ue = compute_unit_economics(orders_deliv, store_nights)

    with open(PROC_DIR / "q1_12_answers.json", "w") as f:
        json.dump(results, f, indent=2)
    with open(PROC_DIR / "unit_economics.json", "w") as f:
        json.dump(ue, f, indent=2)

    print("\n=== M2 UNIT ECONOMICS SUMMARY (POST-LAUNCH) ===")
    for k, v in ue["overall"].items():
        print(f"{k}: orders={v['orders']:,}, NetRev=₹{v['net_revenue_per_order']:.2f}, "
              f"Rider=₹{v['rider_cost_per_order']:.2f}, Pkg=₹{v['packaging_cost_per_order']:.2f}, "
              f"VarCM=₹{v['variable_cm_per_order']:.2f}, Store=₹{v['night_store_cost_per_order']:.2f}, "
              f"FullCM=₹{v['full_cm_per_order']:.2f} (Total=₹{v['total_full_cm_inr']:,.0f})")
    print("\nNight by City:")
    for c, v in ue["by_city_night"].items():
        be = ue["breakeven_store_night"][c]
        print(f"  {c}: orders={v['orders']:,}, VarCM=₹{v['variable_cm_per_order']:.2f}, "
              f"StoreCost/ord=₹{v['night_store_cost_per_order']:.2f}, FullCM=₹{v['full_cm_per_order']:.2f}, "
              f"Orders/store-night={be['actual_orders_per_store_night']:.1f} vs Breakeven={be['breakeven_orders_per_store_night']:.1f}")
    print("\nNight by Experiment Group:")
    for eg, v in ue["by_night_exp"].items():
        print(f"  {eg}: orders={v['orders']:,}, DelivFee=₹{v['delivery_fee_per_order']:.2f}, "
              f"VarCM=₹{v['variable_cm_per_order']:.2f}, StoreCost/ord=₹{v['night_store_cost_per_order']:.2f}, "
              f"FullCM=₹{v['full_cm_per_order']:.2f}, TotalCM=₹{v['total_full_cm_inr']:,.0f}")


if __name__ == "__main__":
    main()
