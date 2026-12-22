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

# Timestamp conversion: legacy_pos is UTC (ends with Z), app is IST naive
ts_utc = pd.to_datetime(orders.loc[orders["source_system"] == "legacy_pos", "created_at"], utc=True)
ts_ist_from_utc = ts_utc.dt.tz_convert("Asia/Kolkata").dt.tz_localize(None)
ts_app = pd.to_datetime(orders.loc[orders["source_system"] == "app", "created_at"])

orders["created_at_ist"] = pd.NaT
orders.loc[orders["source_system"] == "legacy_pos", "created_at_ist"] = ts_ist_from_utc
orders.loc[orders["source_system"] == "app", "created_at_ist"] = ts_app

print("=== 1. DUPLICATES AFTER NORMALIZING CITY + IST ===")
dup_oids = orders["order_id"].value_counts()
dup_oids = dup_oids[dup_oids > 1].index
dups = orders[orders["order_id"].isin(dup_oids)]
cols_check = [c for c in orders.columns if c not in ["city", "created_at", "source_system"]]
diff_after = []
for oid, grp in dups.groupby("order_id"):
    if len(grp[cols_check].drop_duplicates()) > 1:
        diff_after.append(oid)
print(f"Duplicate order_ids still differing after normalizing city & IST (ignoring source_system): {len(diff_after)}")
print("Breakdown of 3,702 duplicate rows:")
print("  is_test=True dups:", orders[orders["is_test"] == "True"]["order_id"].duplicated().sum())
print("  is_test=False dups:", orders[orders["is_test"] == "False"]["order_id"].duplicated().sum())
print("  status breakdown of duplicate extra rows (keep='first'):")
print(orders[orders["order_id"].duplicated(keep="first")].groupby(["is_test", "status"]).size())

# Check if raw UTC count (Q11) overlaps with duplicates / test orders
print("\n=== 2. UTC / TIMESTAMP CHECKS ===")
print("Raw rows with legacy_pos / Z:", (orders["source_system"] == "legacy_pos").sum())
print("Of those, is_test=True:", ((orders["source_system"] == "legacy_pos") & (orders["is_test"] == "True")).sum())
print("Of those, duplicate order_id (extra rows):", orders[orders["order_id"].duplicated(keep="first")]["source_system"].value_counts().to_dict())
print("created_at_ist min & max (all):", orders["created_at_ist"].min(), "->", orders["created_at_ist"].max())

# Check pre-launch night orders BEFORE and AFTER UTC->IST
orders["raw_hour"] = pd.to_datetime(orders["created_at"].str.replace("Z", "", regex=False).str.replace("T", " ", regex=False)).dt.hour
orders["ist_hour"] = orders["created_at_ist"].dt.hour
launch = pd.Timestamp("2026-09-28 00:00:00")
non_test_deliv = orders[(orders["is_test"] == "False") & (orders["status"] == "DELIVERED")].drop_duplicates(subset=["order_id"])
print("\nPre-launch DELIVERED orders by raw_hour (0..5):")
print(non_test_deliv[non_test_deliv["created_at_ist"] < launch]["raw_hour"].value_counts().sort_index().loc[0:5])
print("Pre-launch DELIVERED orders by ist_hour (0..5):")
print(non_test_deliv[non_test_deliv["created_at_ist"] < launch]["ist_hour"].value_counts().sort_index().reindex(range(6), fill_value=0))
print("Post-launch DELIVERED orders by ist_hour (0..23):")
print(non_test_deliv[non_test_deliv["created_at_ist"] >= launch]["ist_hour"].value_counts().sort_index())

# Check exact 04:00:00 boundary orders
at_4 = non_test_deliv[(non_test_deliv["ist_hour"] == 4) & (non_test_deliv["created_at_ist"].dt.minute == 0) & (non_test_deliv["created_at_ist"].dt.second == 0)]
print(f"Orders at exact 04:00:00 IST: {len(at_4)}")
print("Post-launch promised_minutes & delivery_fee by ist_hour (0..5):")
print(non_test_deliv[non_test_deliv["created_at_ist"] >= launch].groupby("ist_hour")[["promised_minutes", "delivery_fee"]].agg(["min", "max", "mean"]).loc[0:5])

print("\n=== 3. REFUNDS DEEP CHECK ===")
clean_all = orders[orders["is_test"] == "False"].drop_duplicates(subset=["order_id"]).copy()
refs = clean_all[clean_all["status"] == "REFUNDED"].copy()
print("Unique REFUNDED rows (non-test):", len(refs))
print("All end with -R:", refs["order_id"].str.endswith("-R").all())
refs["parent_order_id"] = refs["order_id"].str.slice(0, -2)
parents = clean_all[clean_all["status"] != "REFUNDED"]
m = refs.merge(parents, left_on="parent_order_id", right_on="order_id", how="left", suffixes=("_ref", "_par"))
print("Unmatched parent_order_ids:", m["order_id_par"].isna().sum())
print("Parent statuses:", m["status_par"].value_counts().to_dict())
m["ratio_gmv"] = -m["gmv_ref"] / m["gmv_par"]
m["ratio_net"] = -m["gmv_ref"] / (m["gmv_par"] - m["discount_par"])
print("Full vs partial refunds (against gmv_par):", (np.isclose(m["ratio_gmv"], 1.0)).sum(), "full,", (m["ratio_gmv"] < 0.9999).sum(), "partial,", (m["ratio_gmv"] > 1.0001).sum(), ">1")
print("Any refund where -gmv_ref == (gmv_par - discount_par):", np.isclose(-m["gmv_ref"], m["gmv_par"] - m["discount_par"]).sum())
print("Parent created_at vs Refund created_at cross launch boundary:")
par_post = m["created_at_ist_par"] >= launch
ref_post = m["created_at_ist_ref"] >= launch
print(pd.crosstab(par_post, ref_post, rownames=["parent_post_launch"], colnames=["refund_post_launch"]))
par_night = m["ist_hour_par"].isin([0, 1, 2, 3])
ref_night = m["ist_hour_ref"].isin([0, 1, 2, 3])
print(pd.crosstab(par_night, ref_night, rownames=["parent_night"], colnames=["refund_night"]))

print("\n=== 4. STORES & RIDER CHECKS ===")
post_deliv = non_test_deliv[non_test_deliv["created_at_ist"] >= launch]
print("Night orders on night_enabled=False stores:", post_deliv[post_deliv["ist_hour"].isin([0,1,2,3])].merge(stores, on="store_id")["night_enabled"].value_counts().to_dict())
print("Rider city != order city:", (non_test_deliv.merge(riders, on="rider_id")["city_clean"] != non_test_deliv.merge(riders, on="rider_id")["city"]).sum())

print("\n=== 5. VALUE RANGES & ANOMALIES ===")
for c in ["gmv", "discount", "delivery_fee", "promised_minutes", "delivered_minutes"]:
    print(f"{c}: min={parents[c].min()}, max={parents[c].max()}")
print("Discount > GMV:", (parents["discount"] > parents["gmv"]).sum())
print("Promo codes in post-launch night vs day:")
print(pd.crosstab(post_deliv["ist_hour"].isin([0,1,2,3]), post_deliv["promo_code"], rownames=["is_night"]))

print("\n=== 6. EXPERIMENT DELIVERY FEE SANITY ===")
post_night = post_deliv[post_deliv["ist_hour"].isin([0,1,2,3])].merge(exp, on="customer_id", how="left")
print("Night delivery_fee by experiment_group:")
print(post_night.groupby("experiment_group")["delivery_fee"].value_counts())
post_day = post_deliv[~post_deliv["ist_hour"].isin([0,1,2,3])].merge(exp, on="customer_id", how="left")
print("Day delivery_fee by experiment_group:")
print(post_day.groupby("experiment_group")["delivery_fee"].value_counts())
