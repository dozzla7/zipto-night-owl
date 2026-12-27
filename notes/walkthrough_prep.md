# Walkthrough Preparation Cheat Sheet

The evaluation brief specifically notes:
> *"Walkthrough will ask about: a cleaning decision, how you computed margin, and whether the experiment result could be wrong."*

Here are your crisp, exact, defensible answers grounded in the actual files and numbers:

---

### 1. A Specific Cleaning Decision (Why Order & Method Matter)
* **Pick either the Duplicate Normalization or Refund Linkage — both are killer stories:**
  * **Option A — Deduplicating `order_id` AFTER normalizing city & UTC→IST (`3,702` vs `1,133`):**
    * Raw `orders.csv` has `340,249` rows, `336,547` unique `order_id`s (`3,702` duplicate rows).
    * Calling `df.drop_duplicates()` naively removes only **`1,133`** exact duplicates and leaves **`2,569`** duplicates behind! Why? Because the duplicate pair was logged once from `app` (IST, sometimes lowercase/typo city like `mumbai`) and once from `legacy_pos` (UTC `Z`, canonical `Mumbai`).
    * By normalizing `city` (`.strip().lower()`) and converting `legacy_pos` (`102,224` rows) UTC → IST (`+05:30`) **first**, I verified that all `2,569` differing pairs match identically on every business column (`customer_id`, `gmv`, `discount`, `delivery_fee`, `status`, `delivered_minutes`), then deduplicated cleanly by `order_id` (`3,685` non-test + `17` test duplicates = `3,702`).
    * *Proof UTC→IST is right:* Before conversion, pre-launch Weeks 1–8 had `3,438` phantom orders in `00:00–03:59`; after conversion, pre-launch `00:00–05:59 IST` drops to **exactly `0`**.
  * **Option B — Linking `REFUNDED` rows via `-R` suffix to parent `DELIVERED` order:**
    * All `10,005` unique refund rows have IDs ending in `-R` (`O0306630-R`) and map 100% to `DELIVERED` parent orders (`66` full, `9,939` partial).
    * Crucially, **`1,357` night-order refunds have daytime timestamps** (+6 hours after order) and **`33` pre-launch orders have post-launch refund timestamps**. Attributing refunds to the parent order's timestamp prevents night refund rate from artificially dropping to ~0%.

---

### 2. How You Computed Contribution Margin (M2 & Q6)
* **Exact formula from `cost_sheet.json` & `cost_rider_by_hour.csv`:**
  $$\text{Net Revenue} = 0.22 \times (\text{GMV} - \text{Discount}) + \text{Delivery Fee}$$
  $$\text{Variable CM} = \text{Net Revenue} - \text{Rider Pay (₹58 night / ₹42 at 22–23h / ₹34 day)} - \text{Packaging (₹7)}$$
  $$\text{Full Night CM} = \text{Variable CM} - \text{Night Store Cost}$$
* **Night store fixed cost allocation (including zero-order store-nights):**
  * Built an explicit Cartesian grid of `16 night_enabled stores × 56 post-launch dates = 896 store-nights × ₹2,300 = ₹20,60,800`. (In this dataset, every store-night had ≥10 orders, so 0 store-nights had zero orders, though the SQL `store_nights` table handles zero-order nights structurally.)
  * Overall Night (`29,343` orders): Net Rev `₹113.71` - Rider `₹58.00` - Pkg `₹7.00` = **+₹48.71 Variable CM** - Store Cost `₹70.23` = **-₹21.52 Full CM/order** (`-₹6,31,513` total).
  * Overall Day (`144,383` orders): Net Rev `₹138.99` - Rider `₹34.81` - Pkg `₹7.00` = **+₹97.17 CM/order** (`+₹1,40,30,314` total).
* **Refund Sensitivity Check (proves robustness):**
  * Cost sheet literally excludes refunds from `Net Revenue` (`-₹21.52`). If 22% margin is lost on refunds, Night CM is **-₹24.36/order**; if 100% of refunds are absorbed, **-₹34.44/order**. Either way, Hyderabad (`-₹52.14`) is worst and Bengaluru (`-₹1.77`) is nearest break-even.

---

### 3. Could the Experiment Result Be Wrong? (M4 Threats to Validity)
* **Headline vs. Reality:** Over 8 weeks, `free_delivery` (`n=21,098`) placed `+14.85%` more night orders/user than `control` (`n=20,902`, `0.7467` vs `0.6501`, `p = 1.66e-10`). Could that result be misleading or wrong? **Yes, in 4 concrete ways:**
  1. **Novelty Effect (Strong Fade — Needs Confirmation):** Weekly lift faded from **+36.6%** (Post-Week 1) → **+27.2%** (Wk 2) → **+7.5%** (Wk 7) → **-0.03% (p = 0.994)** in Week 8 (slope `-4.26%/wk`, `p = 0.0022`). Lift is about zero in the final week; more weeks are needed to confirm. An 8-week average mistakes a fading launch promotion bump for permanent steady-state lift.
  2. **SUTVA / Rider-Supply Interference:** Both arms share the same 240 riders and 16 stores. In Weeks 1–2 when Treatment demand surged +37%, Treatment orders could slightly crowd out Control SLAs (cannibalizing rider availability), though observed on-time % was virtually identical (`80.36%` vs `80.26%`, `p = 0.82`). Also, scaling free delivery from 50% → 100% of users doubles night volume surge, potentially degrading SLA.
  3. **Slight Baseline Covariate Imbalance:** While SRM (`50.23% vs 49.77%`, `p = 0.34`) and `pre_orders` (`p = 0.83`) pass, `pre_active` (`86.82% vs 85.77%`, `p = 0.0017`, SMD `0.031`) and `tenure` (`p = 0.0088`) show tiny imbalances. I ran an **OLS/CUPED robustness regression** controlling for `pre_orders`, `pre_active`, `tenure`, and `city` — adjusted night order diff was `+0.0969` (vs `+0.0966` raw), proving the imbalance did not drive the result.
  4. **Unit-Economic Blind Spot & Fixed-Cost Dilution:** Measuring *orders/user* alone makes the test look like a "win (+14.85%)", whereas measuring **contribution margin/user** shows Treatment *lost* **-30.96% Variable CM/user** (`₹27.82` vs `₹40.30`). Moreover, raw per-order store-cost allocation splits `₹2,300/store-night` across *both* arms, so free-delivery volume made Control's share cheaper. Scaling each city's Control arm alone to 100% of users minus full city store cost (simple scale-up assuming unchanged behaviour and no cross-city order shifts) gives **Bengaluru `+₹75,430` (`42.6`/store-night)**, **Mumbai `-₹6,086` (`36.7`/store-night — borderline)**, **Gurugram `-₹2,26,502` (`21.1`/store-night)**, and **Hyderabad `-₹2,10,871` (`21.5`/store-night)**!
