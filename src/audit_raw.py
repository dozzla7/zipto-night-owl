import json
from pathlib import Path
import pandas as pd
import numpy as np

RAW_DIR = Path("1797833337810-zippto_night_owl_v1.1(1)")

def main():
    orders = pd.read_csv(RAW_DIR / "orders.csv", dtype=str, keep_default_na=False)
    customers = pd.read_csv(RAW_DIR / "customers.csv", dtype=str, keep_default_na=False)
    stores = pd.read_csv(RAW_DIR / "stores.csv", dtype=str, keep_default_na=False)
    riders = pd.read_csv(RAW_DIR / "riders.csv", dtype=str, keep_default_na=False)
    exp = pd.read_csv(RAW_DIR / "experiment_assignment.csv", dtype=str, keep_default_na=False)
    rider_cost = pd.read_csv(RAW_DIR / "cost_rider_by_hour.csv")
    with open(RAW_DIR / "cost_sheet.json") as f:
        cost_sheet = json.load(f)

    print("=== TABLE SHAPES ===")
    for name, df in [("orders", orders), ("customers", customers), ("stores", stores), ("riders", riders), ("exp", exp)]:
        print(f"{name}: {df.shape}, cols={list(df.columns)}")

    print("\n=== ORDERS: NULL/EMPTY COUNTS ===")
    for col in orders.columns:
        empty = (orders[col] == "").sum()
        print(f"  {col}: empty={empty}")

    print("\n=== ORDERS: UNIQUE CATEGORICALS ===")
    for col in ["source_system", "status", "is_test", "promo_code"]:
        print(f"\n[{col}]")
        print(orders[col].value_counts(dropna=False))

    print("\n[city raw values]")
    print(orders["city"].value_counts(dropna=False))

    print("\n=== TIMESTAMP FORMATS ===")
    has_z = orders["created_at"].str.endswith("Z")
    has_t = orders["created_at"].str.contains("T")
    has_tz_plus = orders["created_at"].str.contains(r"\+", regex=True)
    print(f"ends with Z: {has_z.sum()}")
    print(f"contains T: {has_t.sum()}")
    print(f"contains +: {has_tz_plus.sum()}")
    print("Cross-tab source_system vs ends_with_Z:")
    print(pd.crosstab(orders["source_system"], has_z))

    # Numeric conversions
    for col in ["gmv", "discount", "delivery_fee", "promised_minutes", "delivered_minutes"]:
        orders[col + "_num"] = pd.to_numeric(orders[col], errors="coerce")
        bad = orders[col + "_num"].isna() & (orders[col] != "")
        print(f"\nNumeric {col}: non-empty parse failures={bad.sum()}, empty={(orders[col]=='').sum()}")
        print(orders.groupby("status")[col + "_num"].describe())

    print("\n=== EXACT ROW DUPLICATES & ORDER_ID DUPLICATES ===")
    exact_dups = orders.duplicated(keep=False).sum()
    exact_dup_extra = orders.duplicated(keep="first").sum()
    oid_counts = orders["order_id"].value_counts()
    print(f"Exact full-row duplicates (extra rows): {exact_dup_extra} (rows involved: {exact_dups})")
    print(f"Unique order_id count: {orders['order_id'].nunique()} out of {len(orders)} rows")
    print(f"order_id frequency distribution:\n{oid_counts.value_counts()}")

    # Inspect order_ids with >1 row broken down by status
    multi_oids = oid_counts[oid_counts > 1].index
    multi = orders[orders["order_id"].isin(multi_oids)].copy()
    print("\nMulti-row order_ids by (status pattern):")
    status_patterns = multi.groupby("order_id")["status"].apply(lambda s: tuple(sorted(s))).value_counts()
    print(status_patterns)

    # Check if duplicated rows (same order_id AND same status) are identical across all columns
    same_oid_status_dups = orders.duplicated(subset=["order_id", "status"], keep="first").sum()
    print(f"Duplicates on (order_id, status): {same_oid_status_dups}")
    dup_subset = orders[orders.duplicated(subset=["order_id", "status"], keep=False)]
    if len(dup_subset) > 0:
        diff_cols = []
        for oid_st, grp in dup_subset.groupby(["order_id", "status"]):
            if len(grp.drop_duplicates()) > 1:
                diff_cols.append((oid_st, grp))
        print(f"(order_id, status) groups with differing columns: {len(diff_cols)}")
        for k, g in diff_cols[:5]:
            print("Example differing dup:", k)
            print(g)

    print("\n=== TEST ORDERS OVERLAP ===")
    print(pd.crosstab(orders["is_test"], orders["status"]))
    print("Test orders also duplicated (exact):", orders[orders["is_test"] == "True"].duplicated(keep="first").sum())
    print("Test orders also in legacy_pos:", (orders["is_test"] == "True").mul(orders["source_system"] == "legacy_pos").sum())

    print("\n=== REFUNDS ANALYSIS ===")
    refunds = orders[orders["status"] == "REFUNDED"]
    print(f"Total REFUNDED rows: {len(refunds)}")
    print("Refunded rows also exact duplicates:", refunds.duplicated(keep="first").sum())
    print("Refunded rows also is_test=True:", (refunds["is_test"] == "True").sum())
    print("Refunded rows source_system:\n", refunds["source_system"].value_counts())
    # Match refund order_ids to parent rows
    parent_statuses = orders[orders["order_id"].isin(refunds["order_id"]) & (orders["status"] != "REFUNDED")]["status"].value_counts()
    print("Parent statuses of REFUNDED order_ids:\n", parent_statuses)
    orphan_refunds = set(refunds["order_id"]) - set(orders[orders["status"] != "REFUNDED"]["order_id"])
    print(f"Orphan refund order_ids (no non-REFUNDED parent): {len(orphan_refunds)}")

    # Compare refund gmv vs parent gmv
    parents = orders[orders["status"] != "REFUNDED"].drop_duplicates(subset=["order_id"])
    m = refunds.merge(parents[["order_id", "gmv_num", "discount_num", "delivery_fee_num", "created_at", "status"]], on="order_id", suffixes=("_ref", "_par"))
    m["ratio"] = -m["gmv_num_ref"] / m["gmv_num_par"]
    print("Refund ratio (-refund_gmv / parent_gmv) summary:")
    print(m["ratio"].describe())
    print("Exact full refunds (ratio ~ 1.0):", (np.isclose(m["ratio"], 1.0)).sum(), "Partial (<1.0):", (m["ratio"] < 0.9999).sum(), ">1.0:", (m["ratio"] > 1.0001).sum())
    print("Refund discount_num unique:", refunds["discount_num"].unique()[:10])
    print("Refund delivery_fee_num unique:", refunds["delivery_fee_num"].unique()[:10])

    print("\n=== FOREIGN KEYS & DIMENSIONS ===")
    print("customers unique:", customers["customer_id"].nunique(), "city values:", customers["city"].value_counts().to_dict())
    print("exp unique:", exp["customer_id"].nunique(), "groups:", exp["experiment_group"].value_counts().to_dict(), "assigned_at:", exp["assigned_at"].value_counts().to_dict())
    print("customers == exp ids:", set(customers["customer_id"]) == set(exp["customer_id"]))
    print("orders customer_id not in customers:", len(set(orders["customer_id"]) - set(customers["customer_id"])))
    print("orders store_id not in stores:", len(set(orders["store_id"]) - set(stores["store_id"])))
    print("orders rider_id not in riders:", len(set(orders["rider_id"]) - set(riders["rider_id"])))
    print("riders per city:", riders["city"].value_counts().to_dict())

if __name__ == "__main__":
    main()
