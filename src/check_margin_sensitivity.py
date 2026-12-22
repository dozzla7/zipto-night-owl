import json
from pathlib import Path
import pandas as pd
import numpy as np

RAW_DIR = Path("1797833337810-zippto_night_owl_v1.1(1)")
orders = pd.read_csv(RAW_DIR / "orders.csv", dtype=str, keep_default_na=False)
stores = pd.read_csv(RAW_DIR / "stores.csv", dtype=str, keep_default_na=False)
exp = pd.read_csv(RAW_DIR / "experiment_assignment.csv", dtype=str, keep_default_na=False)
rider_cost = pd.read_csv(RAW_DIR / "cost_rider_by_hour.csv")
with open(RAW_DIR / "cost_sheet.json") as f:
    cs = json.load(f)

city_map = {
    "bengaluru": "Bengaluru", "bangalore": "Bengaluru", "blr": "Bengaluru",
    "mumbai": "Mumbai", "bombay": "Mumbai",
    "gurugram": "Gurugram", "gurgaon": "Gurugram",
    "hyderabad": "Hyderabad", "hyd": "Hyderabad",
}
orders["city_clean"] = orders["city"].str.strip().str.lower().map(city_map)
for c in ["gmv", "discount", "delivery_fee", "promised_minutes", "delivered_minutes"]:
    orders[c] = pd.to_numeric(orders[c], errors="coerce")

ts_utc = pd.to_datetime(orders.loc[orders["source_system"] == "legacy_pos", "created_at"], utc=True)
orders["created_at_ist"] = pd.NaT
orders.loc[orders["source_system"] == "legacy_pos", "created_at_ist"] = ts_utc.dt.tz_convert("Asia/Kolkata").dt.tz_localize(None)
orders.loc[orders["source_system"] == "app", "created_at_ist"] = pd.to_datetime(orders.loc[orders["source_system"] == "app", "created_at"])

clean = orders[orders["is_test"] == "False"].drop_duplicates(subset=["order_id"]).copy()
refs = clean[clean["status"] == "REFUNDED"].copy()
refs["parent_order_id"] = refs["order_id"].str.slice(0, -2)
ref_agg = refs.groupby("parent_order_id", as_index=False)["gmv"].sum().rename(columns={"parent_order_id": "order_id", "gmv": "refund_gmv_neg"})

deliv = clean[clean["status"] == "DELIVERED"].merge(ref_agg, on="order_id", how="left")
deliv["refund_abs"] = (-deliv["refund_gmv_neg"]).fillna(0.0)
deliv["ist_hour"] = deliv["created_at_ist"].dt.hour
deliv["ist_date"] = deliv["created_at_ist"].dt.date
deliv = deliv.merge(rider_cost, left_on="ist_hour", right_on="hour", how="left")

launch = pd.Timestamp("2026-09-28 00:00:00")
post = deliv[deliv["created_at_ist"] >= launch].copy()
post["is_night"] = post["ist_hour"].isin([0, 1, 2, 3])
post["net_gmv"] = post["gmv"] - post["refund_abs"]
post["on_time"] = post["delivered_minutes"] <= post["promised_minutes"]

# 3 refund variants for net revenue
post["rev_A_no_refund"] = 0.22 * (post["gmv"] - post["discount"]) + post["delivery_fee"]
post["rev_B_22pct_net_gmv"] = 0.22 * (post["gmv"] - post["discount"] - post["refund_abs"]) + post["delivery_fee"]
post["rev_C_full_refund_hit"] = 0.22 * (post["gmv"] - post["discount"]) + post["delivery_fee"] - post["refund_abs"]

# Store-night cost
night_stores = stores[stores["night_enabled"] == "True"]["store_id"].unique()
n_nights = post["ist_date"].nunique()
total_night_store_cost = len(night_stores) * n_nights * 2300.0
print(f"Night stores={len(night_stores)}, nights={n_nights}, total_night_store_cost={total_night_store_cost:,.0f}")

# Night orders per store-night summary by city
sn = post[post["is_night"]].groupby(["city_clean", "store_id", "ist_date"]).size().reset_index(name="n_ord")
print("\nOrders per store-night by city:")
print(sn.groupby("city_clean")["n_ord"].describe())

for rev_col in ["rev_A_no_refund", "rev_B_22pct_net_gmv", "rev_C_full_refund_hit"]:
    post["cm_var"] = post[rev_col] - post["rider_cost_per_order"] - 7.0
    night_cm_total = post.loc[post["is_night"], "cm_var"].sum() - total_night_store_cost
    night_cm_per_ord = night_cm_total / post["is_night"].sum()
    day_cm_per_ord = post.loc[~post["is_night"], "cm_var"].mean()
    print(f"\n[{rev_col}]")
    print(f"  Night CM/order = {night_cm_per_ord:.4f}, Day CM/order = {day_cm_per_ord:.4f}")
    # By city (night)
    for city, grp in post[post["is_night"]].groupby("city_clean"):
        n_city_stores = stores[(stores["city"] == city) & (stores["night_enabled"] == "True")].shape[0]
        city_store_cost = n_city_stores * n_nights * 2300.0
        c_cm = (grp["cm_var"].sum() - city_store_cost) / len(grp)
        print(f"    {city}: orders={len(grp)}, CM/night_ord={c_cm:.4f}")

print("\n=== OTHER KEY METRICS ===")
print("Q1 total delivered (16 wks):", len(deliv))
print("Q2 Net GMV by city since launch:")
print(post.groupby("city_clean")["net_gmv"].sum().sort_values(ascending=False))
print("Q3 Night share (%):", 100.0 * post["is_night"].mean())
print("Q4 AOV night vs day:", post.groupby("is_night")["gmv"].mean().to_dict())
print("Q5 On-time % night vs day:", (100.0 * post.groupby("is_night")["on_time"].mean()).to_dict())
cust_night = post[post["is_night"]].groupby("customer_id").size()
print("Q8 Night repeat rate (%):", 100.0 * (cust_night >= 2).mean(), f"({(cust_night >= 2).sum()} / {len(cust_night)})")
print("Q9 Refund rate (% of GMV) night vs day:", (100.0 * post.groupby("is_night")["refund_abs"].sum() / post.groupby("is_night")["gmv"].sum()).to_dict())
exp_m = exp.merge(post[post["is_night"]].groupby("customer_id").size().reset_index(name="night_orders"), on="customer_id", how="left")
exp_m["night_orders"] = exp_m["night_orders"].fillna(0)
print("Q12 Night orders per assigned user:")
print(exp_m.groupby("experiment_group")["night_orders"].agg(["count", "sum", "mean"]))
