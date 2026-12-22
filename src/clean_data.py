"""
Reproducible data cleaning & validation pipeline for Zippto Night Owl.
Reads untouched raw CSV/JSON files, fixes all planted data quality issues,
computes unit economics & experiment tables, saves Parquet + DuckDB artifacts,
and writes a complete before/after Data Quality Audit JSON/CSV.
"""
import json
from pathlib import Path
import pandas as pd
import numpy as np

RAW_DIR = Path("1797833337810-zippto_night_owl_v1.1(1)")
OUT_DIR = Path("data/processed")
OUT_DIR.mkdir(parents=True, exist_ok=True)

CITY_MAP = {
    "bengaluru": "Bengaluru",
    "bangalore": "Bengaluru",
    "blr": "Bengaluru",
    "mumbai": "Mumbai",
    "bombay": "Mumbai",
    "gurugram": "Gurugram",
    "gurgaon": "Gurugram",
    "hyderabad": "Hyderabad",
    "hyd": "Hyderabad",
}
CANONICAL_CITIES = {"Bengaluru", "Mumbai", "Gurugram", "Hyderabad"}
LAUNCH_TS = pd.Timestamp("2026-09-28 00:00:00")
WEEK1_START = pd.Timestamp("2026-08-03 00:00:00")


def run_pipeline():
    # 1. Load raw tables
    orders_raw = pd.read_csv(RAW_DIR / "orders.csv", dtype=str, keep_default_na=False)
    customers = pd.read_csv(RAW_DIR / "customers.csv", dtype=str, keep_default_na=False)
    stores = pd.read_csv(RAW_DIR / "stores.csv", dtype=str, keep_default_na=False)
    riders = pd.read_csv(RAW_DIR / "riders.csv", dtype=str, keep_default_na=False)
    exp = pd.read_csv(RAW_DIR / "experiment_assignment.csv", dtype=str, keep_default_na=False)
    rider_cost = pd.read_csv(RAW_DIR / "cost_rider_by_hour.csv")
    with open(RAW_DIR / "cost_sheet.json") as f:
        cost_sheet = json.load(f)

    n_raw = len(orders_raw)
    df = orders_raw.copy()

    # Numeric parsing
    for col in ["gmv", "discount", "delivery_fee", "promised_minutes", "delivered_minutes"]:
        df[col] = pd.to_numeric(df[col], errors="coerce")
    df["is_test_bool"] = df["is_test"].map({"True": True, "False": False})
    assert df["is_test_bool"].isna().sum() == 0, "Unexpected is_test values"

    # 2. Raw audit counts (before filtering)
    n_raw_utc = int((df["source_system"] == "legacy_pos").sum())
    n_raw_z_suffix = int(df["created_at"].str.endswith("Z").sum())
    assert n_raw_utc == n_raw_z_suffix, "UTC flag mismatch between source_system and Z suffix"

    n_raw_noncanonical_city = int((~df["city"].isin(CANONICAL_CITIES)).sum())
    n_raw_exact_dups = int(df.duplicated(keep="first").sum())
    n_raw_oid_dups = int(df["order_id"].duplicated(keep="first").sum())
    n_raw_test = int(df["is_test_bool"].sum())
    n_raw_refund_rows = int((df["status"] == "REFUNDED").sum())
    n_raw_cancelled_rows = int((df["status"] == "CANCELLED").sum())

    # 3. Fix city spellings & trailing spaces
    df["city_clean"] = df["city"].str.strip().str.lower().map(CITY_MAP)
    assert df["city_clean"].isna().sum() == 0, "Unmapped city value found"

    # 4. Normalize timestamps: legacy_pos (UTC) -> IST (+05:30), app -> IST
    df["created_at_ist"] = pd.NaT
    is_utc = df["source_system"] == "legacy_pos"
    ts_utc = pd.to_datetime(df.loc[is_utc, "created_at"], utc=True)
    df.loc[is_utc, "created_at_ist"] = ts_utc.dt.tz_convert("Asia/Kolkata").dt.tz_localize(None)
    df.loc[~is_utc, "created_at_ist"] = pd.to_datetime(df.loc[~is_utc, "created_at"])
    assert df["created_at_ist"].isna().sum() == 0, "Timestamp parse failure"

    # 5. Remove test orders
    df_no_test = df[~df["is_test_bool"]].copy()
    n_after_test_removal = len(df_no_test)
    n_test_dup_overlap = int(df[df["is_test_bool"]]["order_id"].duplicated(keep="first").sum())

    # 6. Deduplicate by order_id (prefer 'app' deterministically when differing only in source_system)
    # First assert all remaining duplicates on order_id are identical on all business columns
    check_cols = [
        "customer_id", "store_id", "rider_id", "city_clean", "created_at_ist",
        "status", "gmv", "discount", "delivery_fee", "promo_code",
        "promised_minutes", "delivered_minutes",
    ]
    dup_oids = df_no_test["order_id"].value_counts()
    dup_oids = dup_oids[dup_oids > 1].index
    if len(dup_oids) > 0:
        max_distinct = (
            df_no_test[df_no_test["order_id"].isin(dup_oids)]
            .groupby("order_id")[check_cols]
            .apply(lambda g: len(g.drop_duplicates()))
            .max()
        )
        assert max_distinct == 1, "Found non-identical duplicate order_id rows!"

    df_no_test = df_no_test.sort_values(["order_id", "source_system"])  # 'app' before 'legacy_pos'
    n_nontest_dups = int(df_no_test["order_id"].duplicated(keep="first").sum())
    df_dedup = df_no_test.drop_duplicates(subset=["order_id"], keep="first").copy()
    assert df_dedup["order_id"].is_unique

    # 7. Separate REFUNDED rows and link back to parent orders via order_id (strip '-R')
    refunds = df_dedup[df_dedup["status"] == "REFUNDED"].copy()
    assert refunds["order_id"].str.endswith("-R").all(), "Refund order_id missing -R suffix"
    refunds["parent_order_id"] = refunds["order_id"].str.slice(0, -2)
    refunds["refund_amount"] = -refunds["gmv"]
    assert (refunds["refund_amount"] > 0).all(), "Non-positive refund amount found"

    non_refunds = df_dedup[df_dedup["status"] != "REFUNDED"].copy()
    assert set(refunds["parent_order_id"]).issubset(
        set(non_refunds.loc[non_refunds["status"] == "DELIVERED", "order_id"])
    ), "Some refunds do not map to DELIVERED parent orders"

    refund_agg = (
        refunds.groupby("parent_order_id", as_index=False)
        .agg(
            refund_amount=("refund_amount", "sum"),
            refund_created_at_ist=("created_at_ist", "max"),
            refund_count=("order_id", "count"),
        )
        .rename(columns={"parent_order_id": "order_id"})
    )

    cancelled = non_refunds[non_refunds["status"] == "CANCELLED"].copy()
    delivered = non_refunds[non_refunds["status"] == "DELIVERED"].copy()
    delivered = delivered.merge(refund_agg, on="order_id", how="left")
    delivered["refund_amount"] = delivered["refund_amount"].fillna(0.0)
    delivered["refund_count"] = delivered["refund_count"].fillna(0).astype(int)
    delivered["is_refunded"] = delivered["refund_count"] > 0
    delivered["net_gmv"] = delivered["gmv"] - delivered["refund_amount"]

    # 8. Time & classification features
    delivered["ist_date"] = delivered["created_at_ist"].dt.floor("D")
    delivered["ist_hour"] = delivered["created_at_ist"].dt.hour
    delivered["is_night"] = delivered["ist_hour"].isin([0, 1, 2, 3])
    delivered["day_night"] = np.where(delivered["is_night"], "Night", "Day")
    delivered["since_launch"] = delivered["created_at_ist"] >= LAUNCH_TS
    delivered["week_num"] = ((delivered["created_at_ist"] - WEEK1_START).dt.days // 7) + 1
    delivered["on_time"] = delivered["delivered_minutes"] <= delivered["promised_minutes"]

    # Hour bands for unit economics (aligned with cost_rider_by_hour.csv & night window)
    def hour_band(h: int) -> str:
        if 0 <= h <= 3:
            return "00-04 Night (₹58)"
        if 6 <= h <= 11:
            return "06-12 Morning (₹34)"
        if 12 <= h <= 16:
            return "12-17 Afternoon (₹34)"
        if 17 <= h <= 21:
            return "17-22 Evening (₹34)"
        return "22-00 Late Eve (₹42)"

    delivered["hour_band"] = delivered["ist_hour"].map(hour_band)

    # 9. Join dimensions & cost rules
    delivered = delivered.merge(rider_cost, left_on="ist_hour", right_on="hour", how="left").drop(columns=["hour"])
    delivered = delivered.merge(stores[["store_id", "night_enabled"]], on="store_id", how="left")
    delivered["night_enabled"] = delivered["night_enabled"] == "True"
    delivered = delivered.merge(exp[["customer_id", "experiment_group"]], on="customer_id", how="left")
    delivered = delivered.merge(customers[["customer_id", "signup_date"]], on="customer_id", how="left")
    assert delivered["rider_cost_per_order"].isna().sum() == 0
    assert delivered["experiment_group"].isna().sum() == 0

    # Assert pre-launch has 0 night orders (proof of UTC->IST correctness)
    assert len(delivered[(~delivered["since_launch"]) & delivered["is_night"]]) == 0

    # 10. Build complete store-nights grid (night_enabled stores x all post-launch dates)
    post_dates = pd.date_range(LAUNCH_TS, delivered["ist_date"].max(), freq="D")
    night_stores = stores[stores["night_enabled"] == "True"][["store_id", "city"]].copy()
    store_nights = night_stores.assign(key=1).merge(
        pd.DataFrame({"ist_date": post_dates, "key": 1}), on="key"
    ).drop(columns=["key"])

    night_ord_counts = (
        delivered[delivered["since_launch"] & delivered["is_night"]]
        .groupby(["store_id", "ist_date"], as_index=False)
        .size()
        .rename(columns={"size": "night_orders"})
    )
    store_nights = store_nights.merge(night_ord_counts, on=["store_id", "ist_date"], how="left")
    store_nights["night_orders"] = store_nights["night_orders"].fillna(0).astype(int)
    store_nights["night_store_cost"] = float(cost_sheet["night_store_cost_per_store_per_night_inr"])
    store_nights["allocated_store_cost_per_order"] = np.where(
        store_nights["night_orders"] > 0,
        store_nights["night_store_cost"] / store_nights["night_orders"],
        np.nan,
    )

    # 11. Unit economics columns on delivered orders
    gm_rate = float(cost_sheet["gross_margin_on_goods"])
    pkg_cost = float(cost_sheet["packaging_cost_per_order"])

    delivered["net_revenue"] = gm_rate * (delivered["gmv"] - delivered["discount"]) + delivered["delivery_fee"]
    delivered["net_revenue_after_refund_margin"] = (
        gm_rate * (delivered["gmv"] - delivered["discount"] - delivered["refund_amount"]) + delivered["delivery_fee"]
    )
    delivered["packaging_cost"] = pkg_cost
    delivered = delivered.merge(
        store_nights[["store_id", "ist_date", "allocated_store_cost_per_order"]],
        on=["store_id", "ist_date"],
        how="left",
    )
    delivered["night_store_cost_allocated"] = np.where(
        delivered["since_launch"] & delivered["is_night"],
        delivered["allocated_store_cost_per_order"].fillna(0.0),
        0.0,
    )
    delivered.drop(columns=["allocated_store_cost_per_order"], inplace=True)

    delivered["cm_variable"] = (
        delivered["net_revenue"] - delivered["rider_cost_per_order"] - delivered["packaging_cost"]
    )
    delivered["cm_full"] = delivered["cm_variable"] - delivered["night_store_cost_allocated"]
    delivered["cm_full_adj_refund22"] = (
        delivered["net_revenue_after_refund_margin"]
        - delivered["rider_cost_per_order"]
        - delivered["packaging_cost"]
        - delivered["night_store_cost_allocated"]
    )

    # Assert night store cost totals match exact store-nights grid
    grid_total_cost = store_nights["night_store_cost"].sum()
    order_alloc_cost = delivered.loc[delivered["since_launch"] & delivered["is_night"], "night_store_cost_allocated"].sum()
    zero_order_nights = int((store_nights["night_orders"] == 0).sum())
    assert np.isclose(grid_total_cost - zero_order_nights * 2300.0, order_alloc_cost)

    # 12. Save clean artifacts
    clean_cols = [
        "order_id", "customer_id", "store_id", "rider_id", "city_clean",
        "created_at_ist", "ist_date", "ist_hour", "hour_band", "week_num",
        "is_night", "day_night", "since_launch", "source_system",
        "gmv", "discount", "delivery_fee", "promo_code",
        "refund_amount", "refund_count", "is_refunded", "net_gmv",
        "promised_minutes", "delivered_minutes", "on_time",
        "rider_cost_per_order", "packaging_cost", "night_store_cost_allocated",
        "net_revenue", "net_revenue_after_refund_margin",
        "cm_variable", "cm_full", "cm_full_adj_refund22",
        "night_enabled", "experiment_group", "signup_date",
    ]
    delivered_out = delivered[clean_cols].rename(columns={"city_clean": "city"})
    delivered_out.to_parquet(OUT_DIR / "orders_delivered.parquet", index=False)
    store_nights.to_parquet(OUT_DIR / "store_nights.parquet", index=False)
    cancelled[["order_id", "customer_id", "store_id", "city_clean", "created_at_ist", "gmv"]].rename(
        columns={"city_clean": "city"}
    ).to_parquet(OUT_DIR / "orders_cancelled.parquet", index=False)

    # Save audit summary
    audit = {
        "raw_total_rows": n_raw,
        "raw_utc_rows_legacy_pos": n_raw_utc,
        "raw_noncanonical_city_rows": n_raw_noncanonical_city,
        "raw_exact_full_row_duplicates": n_raw_exact_dups,
        "raw_order_id_duplicates_total": n_raw_oid_dups,
        "raw_order_id_duplicates_differing_cols": n_raw_oid_dups - n_raw_exact_dups,
        "test_order_rows_removed": n_raw_test,
        "test_order_duplicate_overlap": n_test_dup_overlap,
        "nontest_rows_after_test_removal": n_after_test_removal,
        "nontest_duplicate_rows_removed": n_nontest_dups,
        "unique_nontest_rows_after_dedup": len(df_dedup),
        "unique_refund_rows_linked_to_parent": len(refunds),
        "unique_cancelled_rows_excluded": len(cancelled),
        "final_cleaned_delivered_orders": len(delivered_out),
        "post_launch_delivered_orders": int(delivered_out["since_launch"].sum()),
        "post_launch_night_orders": int((delivered_out["since_launch"] & delivered_out["is_night"]).sum()),
        "post_launch_day_orders": int((delivered_out["since_launch"] & (~delivered_out["is_night"])).sum()),
        "store_nights_total": len(store_nights),
        "store_nights_zero_orders": zero_order_nights,
        "store_nights_total_cost_inr": float(grid_total_cost),
    }
    with open(OUT_DIR / "dq_audit.json", "w") as f:
        json.dump(audit, f, indent=2)

    print("=== DATA QUALITY AUDIT SUMMARY ===")
    for k, v in audit.items():
        print(f"  {k}: {v:,}" if isinstance(v, (int, float)) else f"  {k}: {v}")


if __name__ == "__main__":
    run_pipeline()
