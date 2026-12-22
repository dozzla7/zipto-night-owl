from pathlib import Path
import pandas as pd

RAW_DIR = Path("1797833337810-zippto_night_owl_v1.1(1)")
orders = pd.read_csv(RAW_DIR / "orders.csv", dtype=str, keep_default_na=False)
customers = pd.read_csv(RAW_DIR / "customers.csv", dtype=str, keep_default_na=False)
stores = pd.read_csv(RAW_DIR / "stores.csv", dtype=str, keep_default_na=False)

print("=== 1. EXACT CITY REPR ===")
for val, cnt in orders["city"].value_counts().items():
    print(f"  {repr(val)}: {cnt}")

print("\n=== 2. SAMPLE DIFFERING DUPLICATE ORDER_IDs ===")
oid_counts = orders["order_id"].value_counts()
dup_oids = oid_counts[oid_counts > 1].index
dups = orders[orders["order_id"].isin(dup_oids)]
diff_cols_counter = {}
examples = []
for oid, grp in dups.groupby("order_id"):
    if len(grp.drop_duplicates()) > 1:
        differing = [c for c in orders.columns if grp[c].nunique() > 1]
        key = tuple(differing)
        diff_cols_counter[key] = diff_cols_counter.get(key, 0) + 1
        if len(examples) < 10:
            examples.append((oid, differing, grp))
print("Differing column combinations across 2569 duplicate pairs:")
for k, v in sorted(diff_cols_counter.items(), key=lambda x: -x[1]):
    print(f"  {k}: {v}")
for oid, cols, grp in examples[:6]:
    print(f"\n--- Example {oid} differs in {cols} ---")
    print(grp.to_string())

print("\n=== 3. SAMPLE REFUNDED ROWS & HOW THEY LINK ===")
refs = orders[orders["status"] == "REFUNDED"]
print("First 15 REFUNDED rows:")
print(refs.head(15).to_string())
print("\nREFUNDED order_id length/format:")
print(refs["order_id"].str.len().value_counts())
print("Sample customer_ids of first 5 refunds & their other orders:")
for _, r in refs.head(5).iterrows():
    cid = r["customer_id"]
    print(f"\nRefund row: {r.to_dict()}")
    sub = orders[(orders["customer_id"] == cid) & (orders["store_id"] == r["store_id"])].sort_values("created_at")
    print(sub[["order_id", "created_at", "source_system", "status", "gmv", "discount", "delivery_fee", "promo_code"]].to_string())

print("\n=== 4. TEST ORDERS DETAILS ===")
tests = orders[orders["is_test"] == "True"]
print("Unique customer_id in test orders (top 10):", tests["customer_id"].value_counts().head(10).to_dict())
print("Orders with customer_id not in customers.csv:")
print(orders[~orders["customer_id"].isin(customers["customer_id"])].head(20).to_string())
print("Test order_ids overlapping with non-test order_ids:", len(set(tests["order_id"]) & set(orders[orders["is_test"] == "False"]["order_id"])))
print("Test orders by status:", tests["status"].value_counts().to_dict())
print("Test orders exact dups:", tests.duplicated().sum(), "order_id dups:", tests["order_id"].duplicated().sum())

print("\n=== 5. STORE / CITY CONSISTENCY ===")
city_map = {
    "bengaluru": "Bengaluru", "bangalore": "Bengaluru", "blr": "Bengaluru",
    "mumbai": "Mumbai", "bombay": "Mumbai",
    "gurugram": "Gurugram", "gurgaon": "Gurugram",
    "hyderabad": "Hyderabad", "hyd": "Hyderabad",
}
orders["city_clean"] = orders["city"].str.strip().str.lower().map(city_map)
print("Unmapped cities:", orders["city_clean"].isna().sum())
m_store = orders.merge(stores, on="store_id", suffixes=("_ord", "_store"))
print("Orders where city_clean != store city:", (m_store["city_clean"] != m_store["city_store"]).sum())
m_cust = orders.merge(customers, on="customer_id", suffixes=("_ord", "_cust"))
print("Orders where city_clean != customer city:", (m_cust["city_clean"] != m_cust["city_cust"]).sum())
