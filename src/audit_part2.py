from pathlib import Path
import pandas as pd
import numpy as np

RAW_DIR = Path("1797833337810-zippto_night_owl_v1.1(1)")
orders = pd.read_csv(RAW_DIR / "orders.csv", dtype=str, keep_default_na=False)
customers = pd.read_csv(RAW_DIR / "customers.csv", dtype=str, keep_default_na=False)
stores = pd.read_csv(RAW_DIR / "stores.csv", dtype=str, keep_default_na=False)
riders = pd.read_csv(RAW_DIR / "riders.csv", dtype=str, keep_default_na=False)
exp = pd.read_csv(RAW_DIR / "experiment_assignment.csv", dtype=str, keep_default_na=False)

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
clean["ist_hour"] = clean["created_at_ist"].dt.hour
clean["ist_date"] = clean["created_at_ist"].dt.date

print("=== 1. DATE RANGES BY STATUS ===")
print(clean.groupby("status")["created_at_ist"].agg(["min", "max", "count"]))

deliv = clean[clean["status"] == "DELIVERED"].copy()
launch = pd.Timestamp("2026-09-28 00:00:00")
post_deliv = deliv[deliv["created_at_ist"] >= launch].copy()
post_deliv["is_night"] = post_deliv["ist_hour"].isin([0, 1, 2, 3])

print("\n=== 2. RIDER CITY & VALUE RANGES ===")
m_rider = deliv.merge(riders, on="rider_id", suffixes=("_ord", "_rider"))
print("Rider city != order city:", (m_rider["city_clean"] != m_rider["city_rider"]).sum())
for c in ["gmv", "discount", "delivery_fee", "promised_minutes", "delivered_minutes"]:
    print(f"DELIVERED {c}: min={deliv[c].min()}, max={deliv[c].max()}")
print("Discount > GMV:", (deliv["discount"] > deliv["gmv"]).sum())

print("\n=== 3. PROMO CODES & DELIVERY FEE ===")
print("Post-launch promo codes by is_night:")
print(pd.crosstab(post_deliv["is_night"], post_deliv["promo_code"]))

post_exp = post_deliv.merge(exp, on="customer_id", how="left")
print("\nUnmatched exp customers in post_deliv:", post_exp["experiment_group"].isna().sum())
print("Night delivery_fee by experiment_group:")
print(post_exp[post_exp["is_night"]].groupby("experiment_group")["delivery_fee"].value_counts())
print("Day delivery_fee by experiment_group:")
print(post_exp[~post_exp["is_night"]].groupby("experiment_group")["delivery_fee"].value_counts())

print("\n=== 4. POST-LAUNCH NIGHT DATES & STORE-NIGHTS ===")
night_dates = sorted(post_deliv[post_deliv["is_night"]]["ist_date"].unique())
all_post_dates = sorted(post_deliv["ist_date"].unique())
print(f"Distinct post-launch dates (all): {len(all_post_dates)} ({all_post_dates[0]} .. {all_post_dates[-1]})")
print(f"Distinct post-launch night dates: {len(night_dates)} ({night_dates[0]} .. {night_dates[-1]})")
night_stores = stores[stores["night_enabled"] == "True"]
print(f"Night-enabled stores: {len(night_stores)}")
grid_pairs = len(night_stores) * len(all_post_dates)
active_pairs = post_deliv[post_deliv["is_night"]].groupby(["store_id", "ist_date"]).ngroups
print(f"Total possible store-nights ({len(night_stores)} x {len(all_post_dates)}): {grid_pairs}, active store-nights with >=1 order: {active_pairs}, zero-order store-nights: {grid_pairs - active_pairs}")

print("\n=== 5. WEEKLY COUNTS (WEEK 1..16) ===")
start_date = pd.Timestamp("2026-08-03 00:00:00")
deliv["week_num"] = ((deliv["created_at_ist"] - start_date).dt.days // 7) + 1
deliv["is_night"] = deliv["ist_hour"].isin([0, 1, 2, 3])
print(deliv.groupby(["week_num", "is_night"]).size().unstack(fill_value=0))

print("\n=== 6. REFUND DETAILS ON NIGHT ORDERS ===")
refs = clean[clean["status"] == "REFUNDED"].copy()
refs["parent_order_id"] = refs["order_id"].str.slice(0, -2)
m_ref = refs.merge(deliv, left_on="parent_order_id", right_on="order_id", suffixes=("_ref", "_par"))
print("Refunds total:", len(m_ref))
print("Full refunds (-gmv_ref == gmv_par):", np.isclose(-m_ref["gmv_ref"], m_ref["gmv_par"]).sum())
print("Refunds where -gmv_ref == (gmv_par - discount_par):", np.isclose(-m_ref["gmv_ref"], m_ref["gmv_par"] - m_ref["discount_par"]).sum())
print("Sample 10 joined refunds:")
print(m_ref[["order_id_par", "gmv_par", "discount_par", "delivery_fee_par", "gmv_ref", "ist_hour_par"]].head(10).to_string())
