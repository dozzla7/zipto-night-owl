"""
Generate publication-grade matplotlib figures and HTML source files for:
- Full Analytical Report (including Page 1 CFO Memo, M1-M4, M7, Bonus)
- Standalone 1-Page CFO Memo (M6)
Ready to convert to crisp PDFs via headless Chrome/Edge.
"""
import html
import json
from pathlib import Path
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
import matplotlib.dates as mdates

PROC_DIR = Path("data/processed")
REP_DIR = Path("reports")
FIG_DIR = REP_DIR / "figures"
FIG_DIR.mkdir(parents=True, exist_ok=True)

plt.rcParams.update({
    "font.family": "DejaVu Sans",
    "font.size": 10,
    "axes.titlesize": 11.5,
    "axes.titleweight": "bold",
    "axes.spines.top": False,
    "axes.spines.right": False,
    "axes.grid": True,
    "grid.alpha": 0.25,
})


def make_figures(ue, exp_out, bonus, scenarios, forecast_df):
    # Figure 1: City Night Breakeven vs Actual Volume + Control vs Free Delivery CM
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(10.5, 3.35), dpi=220)

    cities = ["Bengaluru", "Mumbai", "Gurugram", "Hyderabad"]
    actual_sn = [ue["breakeven_store_night"][c]["actual_orders_per_store_night"] for c in cities]
    be_curr = [ue["breakeven_store_night"][c]["breakeven_orders_per_store_night"] for c in cities]
    # Break-even under ₹25 fee (Control VarCM ~ ₹61.99)
    be_paid = [2300.0 / 61.99 for _ in cities]

    x = np.arange(len(cities))
    w = 0.26
    ax1.bar(x - w, actual_sn, width=w, label="Actual Orders / Store-Night", color="#0284c7")
    ax1.bar(x, be_curr, width=w, label="Break-Even (Current Mix)", color="#dc2626")
    ax1.bar(x + w, be_paid, width=w, label="Break-Even (₹25 Paid Fee)", color="#0f766e")
    for i, v in enumerate(actual_sn):
        ax1.text(i - w, v + 1.0, f"{v:.1f}", ha="center", fontsize=8.5, fontweight="bold")
    ax1.set_xticks(x)
    ax1.set_xticklabels(cities)
    ax1.set_ylabel("Orders / Store-Night")
    ax1.set_title("Night Volume Density vs. Break-Even Threshold")
    ax1.set_ylim(0, 58)
    ax1.legend(fontsize=8, loc="upper right")

    # Right panel: Margin waterfall Night vs Day
    labels = ["Net Rev", "Rider", "Packaging", "Store Cost", "Full CM"]
    n_u = ue["overall"]["Night"]
    d_u = ue["overall"]["Day"]
    n_vals = [n_u["net_revenue_per_order"], -n_u["rider_cost_per_order"], -n_u["packaging_cost_per_order"], -n_u["night_store_cost_per_order"], n_u["full_cm_per_order"]]
    d_vals = [d_u["net_revenue_per_order"], -d_u["rider_cost_per_order"], -d_u["packaging_cost_per_order"], 0.0, d_u["full_cm_per_order"]]
    x2 = np.arange(len(labels))
    ax2.bar(x2 - 0.18, n_vals, width=0.35, label="Night (00-04 IST)", color="#7c3aed")
    ax2.bar(x2 + 0.18, d_vals, width=0.35, label="Day (06-23 IST)", color="#0284c7")
    ax2.axhline(0, color="black", linewidth=0.8)
    for i in range(len(labels)):
        ax2.text(i - 0.18, n_vals[i] + (3 if n_vals[i] >= 0 else -9), f"₹{n_vals[i]:.0f}", ha="center", fontsize=8)
        ax2.text(i + 0.18, d_vals[i] + (3 if d_vals[i] >= 0 else -9), f"₹{d_vals[i]:.0f}", ha="center", fontsize=8)
    ax2.set_xticks(x2)
    ax2.set_xticklabels(labels)
    ax2.set_ylabel("₹ per Delivered Order")
    ax2.set_title("Unit Economics Build-Up: Night vs. Day")
    ax2.set_ylim(-90, 160)
    ax2.legend(fontsize=8)

    fig.tight_layout()
    fig.savefig(FIG_DIR / "fig1_unit_economics.png")
    plt.close(fig)

    # Figure 2: Novelty Decay + City Subgroup Profit
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(10.5, 3.9), dpi=220)
    wk_df = pd.DataFrame(exp_out["weekly_novelty"]["rows"])
    pw = wk_df["post_week"].to_numpy()
    lift = wk_df["orders_lift_pct"].to_numpy()
    ci_lo = 100.0 * wk_df["orders_ci_low"].to_numpy() / wk_df["control_orders_per_user"].to_numpy()
    ci_hi = 100.0 * wk_df["orders_ci_high"].to_numpy() / wk_df["control_orders_per_user"].to_numpy()

    ax1.fill_between(pw, ci_lo, ci_hi, color="#7c3aed", alpha=0.18, label="95% CI")
    ax1.plot(pw, lift, marker="o", color="#7c3aed", linewidth=2.2, label="Observed % Lift")
    ax1.axhline(0, color="#dc2626", linestyle="--", linewidth=1.1)
    for x_i, y_i in zip(pw, lift):
        ax1.text(x_i, y_i + 2.5, f"{y_i:+.1f}%", ha="center", fontsize=8)
    ax1.set_xticks(pw)
    ax1.set_xticklabels([f"W{w}\n(P{w-8})" for w in wk_df["week_num"]])
    ax1.set_ylabel("Night Orders Lift vs. Control (%)")
    ax1.set_title("Free-Delivery Novelty Trend (Slope: -4.26%/wk, p=0.002)")
    ax1.set_ylim(-14, 48)
    ax1.legend(fontsize=8, loc="upper right")

    cf_cities = scenarios["by_city"]
    ctrl_only_cm = [cf_cities[c]["scaled_full_cm_per_user"] for c in cities]
    treat_cm = [exp_out["city_subgroups"][c]["night_full_cm"]["treatment_mean"] for c in cities]
    xc = np.arange(len(cities))
    ax2.bar(xc - 0.18, ctrl_only_cm, width=0.35, label="Control-Only Scaled (Full Store Cost)", color="#0f766e")
    ax2.bar(xc + 0.18, treat_cm, width=0.35, label="Free Delivery (Shared Store Cost)", color="#dc2626")
    ax2.axhline(0, color="black", linewidth=0.8)
    for i in range(len(cities)):
        ax2.text(i - 0.18, ctrl_only_cm[i] + (1.5 if ctrl_only_cm[i] >= 0 else -4.5), f"₹{ctrl_only_cm[i]:+.1f}", ha="center", fontsize=8)
        ax2.text(i + 0.18, treat_cm[i] - 4.5, f"₹{treat_cm[i]:+.1f}", ha="center", fontsize=8)
    ax2.set_xticks(xc)
    ax2.set_xticklabels(cities)
    ax2.set_ylabel("Night Full CM / Assigned User (₹)")
    ax2.set_title("Control-Only vs. Free Deliv CM / User", fontsize=10.8)
    ax2.set_ylim(-58, 22)
    ax2.legend(fontsize=7.2, loc="upper right")

    fig.tight_layout()
    fig.savefig(FIG_DIR / "fig2_experiment_novelty.png")
    plt.close(fig)

    # Figure 3: Bonus Halo vs Selection + 4-Week Demand Forecast
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(10.5, 3.8), dpi=220)
    tiers = [r["pre_tier"] for r in bonus["halo_analysis"]["stratified_by_pre_tier"]]
    ad_day = [r["adopter_post_day_orders"] for r in bonus["halo_analysis"]["stratified_by_pre_tier"]]
    nn_day = [r["non_adopter_post_day_orders"] for r in bonus["halo_analysis"]["stratified_by_pre_tier"]]
    xt = np.arange(len(tiers))
    ax1.bar(xt - 0.18, ad_day, width=0.35, label="Night Adopters", color="#7c3aed")
    ax1.bar(xt + 0.18, nn_day, width=0.35, label="Non-Night Users", color="#94a3b8")
    ax1.set_xticks(xt)
    ax1.set_xticklabels(tiers)
    ax1.set_ylabel("Post-Launch Day Orders / User")
    ax1.set_title("Daytime Halo Test Stratified by Pre-Launch Tier")
    ax1.legend(fontsize=8)

    fc = forecast_df.copy()
    fc["ist_date"] = pd.to_datetime(fc["ist_date"])
    act = fc[fc["kind"] == "Actual"]
    fut = fc[fc["kind"] == "Forecast"]
    ax2.plot(act["ist_date"], act["orders"], color="#0f766e", linewidth=1.8, label="Actual (Weeks 9-16)")
    ax2.plot(fut["ist_date"], fut["orders"], color="#0284c7", linewidth=2.0, linestyle="--", label="Forecast (Weeks 17-20)")
    ax2.fill_between(fut["ist_date"], fut["ci95_low"], fut["ci95_high"], color="#0284c7", alpha=0.2, label="95% Prediction Interval")
    ax2.xaxis.set_major_formatter(mdates.DateFormatter("%d %b"))
    ax2.tick_params(axis="x", rotation=25)
    ax2.set_ylabel("Daily Night Orders")
    ax2.set_title("4-Week Night Demand Forecast (14,210 Orders)")
    ax2.legend(fontsize=8, loc="upper right")

    fig.tight_layout()
    fig.savefig(FIG_DIR / "fig3_bonus_halo_forecast.png")
    plt.close(fig)


def build_cfo_memo_section(scenarios: dict) -> str:
    cf = scenarios["by_city"]
    sc_blr = scenarios["scenarios"]["bengaluru_only"]
    sc_bm = scenarios["scenarios"]["bengaluru_and_mumbai"]
    actual_cm = scenarios["actual_all_cities_8w"]["full_cm_inr"]

    def fmt_lakh(v: float) -> str:
        s = "+" if v > 0 else ("-" if v < 0 else "")
        return f"{s}₹{abs(v)/1e5:.2f}L"

    def fmt_rs(v: float) -> str:
        s = "+" if v > 0 else ("-" if v < 0 else "")
        return f"{s}₹{abs(v):,.0f}"

    blr_c, mum_c, gur_c, hyd_c = cf["Bengaluru"], cf["Mumbai"], cf["Gurugram"], cf["Hyderabad"]
    return f"""
<div class="memo-page">
  <div class="memo-header">
    <div>
      <div class="eyebrow">EXECUTIVE DECISION MEMO · ZIPPTO NIGHT OWL (00:00–04:00 IST)</div>
      <h1>Keep Bengaluru Paid-Only; Mumbai Borderline; Pause Gurugram &amp; Hyderabad</h1>
    </div>
    <div class="memo-meta">
      <b>To:</b> Chief Financial Officer &amp; VP Growth<br>
      <b>From:</b> Data Analytics<br>
      <b>Date:</b> 27 Dec 2026 (8-Week Post-Launch Audit)
    </div>
  </div>

  <div class="decision-banner">
    <b>Decision:</b> <b>End the ₹0 night free-delivery waiver immediately</b> across all cities. <b>Keep Bengaluru open at the ₹25 delivery fee</b> ({fmt_rs(sc_blr['profit_8w_inr'])} / 8w; <b>{fmt_lakh(sc_blr['swing_vs_actual_8w_inr'])} swing</b> vs actual {fmt_lakh(actual_cm)}, <b>{fmt_lakh(sc_blr['annualized_swing_inr'])} annualized</b>). Treat <b>Mumbai as borderline</b> ({fmt_rs(mum_c['scaled_full_cm_inr'])} / 8w; BLR+MUM = <b>{fmt_rs(sc_bm['profit_8w_inr'])} / 8w</b>, {fmt_lakh(sc_bm['swing_vs_actual_8w_inr'])} swing): keep only with a target <b>&gt;37.1 orders/store-night</b> and a 4-week review date. <b>Pause Gurugram &amp; Hyderabad</b> (or test 1–2 hub stores). <i>Simple Control-only scale-up assumes unchanged behaviour and no orders moving between cities.</i>
  </div>

  <h3>Three Pieces of Quantitative Evidence</h3>
  <div class="evidence-grid">
    <div class="ev-card">
      <div class="ev-title">1 · Variable margins are healthy (+₹48.71/order); density &amp; ₹0 delivery drive losses</div>
      <p>Across 29,343 cleaned night orders, net revenue (₹113.71) covers rider pay (₹58.00) and packaging (₹7.00), yielding <b>+₹48.71 variable CM/order</b>. Losses (-₹21.52/order; -₹6.32L total) come from ₹2,300/store-night fixed rent (₹20.61L across 896 store-nights). Raw per-order cost allocation splits rent across <i>both</i> arms, making Control look cheaper due to free-delivery volume. Scaling each city's Control arm to 100% of users minus full city store cost (~<b>37.1 orders/store-night</b> break-even): <b>Bengaluru ({blr_c['orders_per_store_night']:.1f}/sn, {fmt_rs(blr_c['scaled_full_cm_inr'])})</b> clears break-even, <b>Mumbai ({mum_c['orders_per_store_night']:.1f}/sn, {fmt_rs(mum_c['scaled_full_cm_inr'])})</b> is borderline, while <b>Gurugram ({gur_c['orders_per_store_night']:.1f}/sn, {fmt_rs(gur_c['scaled_full_cm_inr'])})</b> and <b>Hyderabad ({hyd_c['orders_per_store_night']:.1f}/sn, {fmt_rs(hyd_c['scaled_full_cm_inr'])})</b> sit well below break-even (84% of actual losses).</p>
    </div>
    <div class="ev-card">
      <div class="ev-title">2 · Free delivery burns ₹5.19L (82% of losses); lift faded to about zero in Week 16</div>
      <p>In the 42,000-user RCT, <code>free_delivery</code> lifted night orders by <b>+14.85%</b> (0.7467 vs 0.6501/user, p=1.66e-10) but destroyed <b>-30.96%</b> of variable CM/user (₹27.82 vs ₹40.30, p=5.5e-48) and <b>-₹19.17/user</b> in shared-cost full CM. Weekly lift faded from <b>+36.6%</b> in Post-Week 1 (slope <b>-4.26%/week</b>, R²=0.81, p=0.002) to <b>+7.5% in Week 15</b> and <b>-0.03% in Week 16 (p=0.994)</b>; more weeks are needed to confirm. Even without the waiver, 83.3% of Control night users repeat (85.7% overall).</p>
    </div>
    <div class="ev-card">
      <div class="ev-title">3 · Growth's "daytime habit halo" is refuted by both the RCT and Difference-in-Differences</div>
      <p>Free night delivery produced no statistically significant daytime lift (<b>+0.95%</b> day orders/user, p=0.275; CUPED p=0.116) and reduced total post-launch CM by <b>-₹14.16/user (-4.34%, p=8.4e-6)</b>. Controlling for pre-launch baseline (Weeks 1–8), night adopters showed <b>zero incremental daytime growth</b> vs non-adopters (DiD = <b>-0.053</b> orders/user, p=0.089).</p>
    </div>
  </div>

  <table class="compact-tbl">
    <thead>
      <tr>
        <th>City (4 Night Stores Each)</th>
        <th>Actual Night Orders (8w)</th>
        <th>Full CM / Order (Actual)</th>
        <th>Control-Only Ord / Store-Night</th>
        <th>Control-Only 8w CM (Full Cost)</th>
        <th>Control-Only CM / User</th>
        <th>Recommended Action</th>
      </tr>
    </thead>
    <tbody>
      <tr><td><b>Bengaluru</b></td><td>10,070</td><td>-₹1.77</td><td class="pos">{blr_c['orders_per_store_night']:.1f}</td><td class="pos">{fmt_rs(blr_c['scaled_full_cm_inr'])}</td><td class="pos">{fmt_rs(blr_c['scaled_full_cm_per_user']) if abs(blr_c['scaled_full_cm_per_user'])>=100 else f"{blr_c['scaled_full_cm_per_user']:+.2f}".replace("+", "+₹").replace("-", "-₹")}</td><td><b>Keep Open · Charge ₹25 Fee</b></td></tr>
      <tr><td><b>Mumbai</b></td><td>8,973</td><td>-₹9.41</td><td>{mum_c['orders_per_store_night']:.1f}</td><td class="neg">{fmt_rs(mum_c['scaled_full_cm_inr'])}</td><td class="neg">{f"{mum_c['scaled_full_cm_per_user']:+.2f}".replace("+", "+₹").replace("-", "-₹")}</td><td><b>Borderline · Target &gt;37.1 &amp; Review Date</b></td></tr>
      <tr><td><b>Gurugram</b></td><td>5,239</td><td class="neg">-₹50.65</td><td class="neg">{gur_c['orders_per_store_night']:.1f}</td><td class="neg">{fmt_rs(gur_c['scaled_full_cm_inr'])}</td><td class="neg">{f"{gur_c['scaled_full_cm_per_user']:+.2f}".replace("+", "+₹").replace("-", "-₹")}</td><td><b>Pause Night / Test 1–2 Hub Stores</b></td></tr>
      <tr><td><b>Hyderabad</b></td><td>5,061</td><td class="neg">-₹52.14</td><td class="neg">{hyd_c['orders_per_store_night']:.1f}</td><td class="neg">{fmt_rs(hyd_c['scaled_full_cm_inr'])}</td><td class="neg">{f"{hyd_c['scaled_full_cm_per_user']:+.2f}".replace("+", "+₹").replace("-", "-₹")}</td><td><b>Pause Night / Test 1–2 Hub Stores</b></td></tr>
    </tbody>
  </table>

  <h3>Key Risks &amp; Guardrails</h3>
  <ul class="tight-list">
    <li><b>Scale-Up Assumption &amp; Churn Risk:</b> Control-only figures are a simple scale-up assuming unchanged behaviour and no orders moving between cities. Removing ₹0 delivery may trigger short-term churn (~13% based on 8-week Control vs Treatment). <i>Mitigation:</i> Offer a <b>₹599+ basket threshold</b> instead of blanket waivers, sunset <code>NIGHT15</code> (₹59.82 avg discount, eroding ₹13.16 margin/order), and hold Mumbai to a <b>&gt;37.1 orders/store-night</b> target at a 4-week review date.</li>
    <li><b>Refund Drag &amp; Rider Supply Interference (SUTVA):</b> Night refund rate is 50% higher than day (2.72% vs 1.81% GMV), pushing true night CM ~₹2.84–₹12.92/order lower; shared riders across arms can also create mild interference when scaled to 100%. <i>Mitigation:</i> Audit night picking/cold-chain QA and track Bengaluru &amp; Mumbai margin weekly for 4 weeks.</li>
    <li><b>Brand Exit Risk in Gurugram &amp; Hyderabad:</b> Demand is forecast flat at ~22–23 orders/store-night over Weeks 17–20. If presence is strategically required, test consolidating 4 stores → <b>1–2 hub stores</b> per city only if 15-min SLA (currently 80.3%) stays above 75%.</li>
  </ul>
</div>
"""


def build_full_report_html(dq, q1_12, ue, exp_out, bonus, scenarios) -> str:
    css = """
    <style>
      @page { size: A4; margin: 10.5mm 12.5mm; }
      body { font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, Arial, sans-serif; color: #0f172a; line-height: 1.38; font-size: 9.1pt; margin: 0; }
      h1 { font-size: 14.5pt; margin: 2px 0 4px 0; color: #0f172a; }
      h2 { font-size: 12.5pt; margin: 16px 0 7px 0; padding-bottom: 4px; border-bottom: 2px solid #0f766e; color: #0f172a; }
      h3 { font-size: 9.9pt; margin: 8px 0 4px 0; color: #0f766e; }
      p { margin: 3px 0 5px 0; }
      code { background: #f1f5f9; padding: 1px 4px; border-radius: 3px; font-size: 8.2pt; }
      pre { background: #f8fafc; border: 1px solid #e2e8f0; padding: 4px 6px; border-radius: 4px; font-size: 6.9pt; line-height: 1.28; white-space: pre-wrap; margin: 2px 0; }
      tr { page-break-inside: avoid; break-inside: avoid; }
      .memo-page { page-break-after: always; }
      .memo-header { display: flex; justify-content: space-between; align-items: flex-start; border-bottom: 2px solid #0f172a; padding-bottom: 6px; margin-bottom: 7px; }
      .eyebrow { font-size: 7.7pt; font-weight: 700; letter-spacing: 0.06em; color: #0f766e; }
      .memo-meta { text-align: right; font-size: 7.9pt; color: #334155; min-width: 195px; }
      .decision-banner { background: #f0fdfa; border-left: 4px solid #0f766e; padding: 6px 9px; border-radius: 4px; margin-bottom: 7px; font-size: 8.6pt; line-height: 1.36; }
      .evidence-grid { display: grid; grid-template-columns: 1fr; gap: 5px; margin-bottom: 7px; }
      .ev-card { background: #f8fafc; border: 1px solid #cbd5e1; border-radius: 5px; padding: 5px 8px; }
      .ev-card p { font-size: 8.45pt; line-height: 1.34; margin: 2px 0 1px 0; }
      .ev-title { font-weight: 700; color: #0f172a; margin-bottom: 2px; font-size: 8.9pt; }
      table { width: 100%; border-collapse: collapse; margin: 6px 0 8px 0; font-size: 8.2pt; }
      th, td { border: 1px solid #cbd5e1; padding: 3.5px 5px; text-align: left; }
      th { background: #f1f5f9; font-weight: 700; color: #0f172a; }
      .compact-tbl { font-size: 7.85pt; }
      .pos { color: #0f766e; font-weight: 700; }
      .neg { color: #dc2626; font-weight: 700; }
      .tight-list { margin: 3px 0 0 15px; padding: 0; }
      .tight-list li { margin-bottom: 3px; font-size: 8.25pt; line-height: 1.33; }
      img.fig { width: 100%; border: 1px solid #e2e8f0; border-radius: 5px; margin: 6px 0 10px 0; }
      .section-break { page-break-before: always; }
    </style>
    """

    memo_html = build_cfo_memo_section(scenarios)

    # M1 Data Quality
    m1_html = f"""
    <h2>M1 · Data Quality Audit &amp; Cleaning Reconciliation</h2>
    <p>Raw <code>orders.csv</code> contains <b>{dq['raw_total_rows']:,}</b> rows across 16 weeks (3 Aug – 22 Nov 2026). Every issue was audited and verified against dimension tables (<code>customers.csv</code>, <code>stores.csv</code>, <code>riders.csv</code>) with zero orphan foreign keys remaining:</p>
    <table>
      <thead><tr><th>Step / Issue</th><th>Rows Affected</th><th>Detection &amp; Verification</th><th>Fix Applied</th></tr></thead>
      <tbody>
        <tr><td>Raw baseline</td><td>{dq['raw_total_rows']:,}</td><td>16 weeks total (8 pre-launch, 8 post-launch)</td><td>Preserved untouched in <code>orders.csv</code></td></tr>
        <tr><td>1. Test / QA orders</td><td>{dq['test_order_rows_removed']:,}</td><td><code>is_test='True'</code>, <code>customer_id='C_TEST_QA'</code>, <code>gmv=1.0</code> (17 overlapped duplicates)</td><td>Removed all 917 test rows → {dq['nontest_rows_after_test_removal']:,} rows</td></tr>
        <tr><td>2. Mixed UTC vs IST</td><td>{dq['raw_utc_rows_legacy_pos']:,}</td><td>100% of <code>source_system='legacy_pos'</code> timestamps end in <code>Z</code>; caused 3,438 phantom pre-launch night orders</td><td>Converted UTC → IST (+05:30); pre-launch night orders drop to exactly 0</td></tr>
        <tr><td>3. City typos &amp; whitespace</td><td>{dq['raw_noncanonical_city_rows']:,}</td><td>9 non-canonical forms (<code>Bombay</code>, <code>BLR</code>, <code>Hyd</code>, <code>bengaluru </code>, etc.)</td><td>Trimmed + mapped to 4 canonical cities (0 mismatches vs stores/customers)</td></tr>
        <tr><td>4. Duplicate <code>order_id</code>s</td><td>{dq['raw_order_id_duplicates_total']:,} total ({dq['nontest_duplicate_rows_removed']:,} non-test)</td><td>1,133 exact row duplicates + 2,569 differing only in city typo / UTC-vs-IST representation</td><td>Normalized city &amp; IST first; verified 0 field discrepancies; kept 1 row per <code>order_id</code> → {dq['unique_nontest_rows_after_dedup']:,} rows</td></tr>
        <tr><td>5. Refunds as negative rows</td><td>{dq['unique_refund_rows_linked_to_parent']:,} unique (10,128 raw)</td><td><code>status='REFUNDED'</code>, IDs end in <code>-R</code>; 1,357 night refunds had daytime timestamps (+6h)</td><td>Stripped <code>-R</code>, aggregated by parent <code>order_id</code>, joined onto DELIVERED orders (66 full, 9,939 partial)</td></tr>
        <tr><td>6. Cancelled orders</td><td>{dq['unique_cancelled_rows_excluded']:,}</td><td><code>status='CANCELLED'</code>, <code>delivered_minutes</code> NULL</td><td>Excluded per delivered-orders definition → <b>{dq['final_cleaned_delivered_orders']:,}</b> final orders</td></tr>
      </tbody>
    </table>
    """

    # M2 Unit Economics
    hb_rows = ""
    for hb in sorted(ue["by_hour_band"].keys()):
        v = ue["by_hour_band"][hb]
        hb_rows += (
            f"<tr><td>{html.escape(hb)}</td><td>{v['orders']:,}</td><td>₹{v['gmv_per_order']:.2f}</td>"
            f"<td>₹{v['net_revenue_per_order']:.2f}</td><td>₹{v['rider_cost_per_order']:.2f}</td>"
            f"<td>₹{v['variable_cm_per_order']:.2f}</td><td>₹{v['night_store_cost_per_order']:.2f}</td>"
            f"<td><b>₹{v['full_cm_per_order']:.2f}</b></td><td>₹{v['total_full_cm_inr']:,.0f}</td></tr>"
        )
    m2_html = f"""
    <h2>M2 · Unit Economics Build-Up (Post-Launch)</h2>
    <p>Per <code>cost_sheet.json</code>, <code>Net Revenue = 22% × (GMV - Discount) + Delivery Fee</code>, minus rider pay (₹58 night / ₹42 late-eve / ₹34 day), packaging (₹7), and night store fixed cost (₹2,300 × 16 stores × 56 nights = ₹20,60,800 across 896 store-nights; 0 zero-order store-nights observed). Sensitivity check: including 22% refund margin drag shifts Night Full CM from <b>-₹21.52</b> to <b>-₹24.36/order</b> (or <b>-₹34.44/order</b> if 100% of refund is absorbed).</p>
    <img class="fig" src="figures/fig1_unit_economics.png" />
    <table>
      <thead><tr><th>Hour Band</th><th>Orders</th><th>AOV</th><th>Net Rev</th><th>Rider</th><th>Var CM/Ord</th><th>Store Cost/Ord</th><th>Full CM/Ord</th><th>Total CM (8w)</th></tr></thead>
      <tbody>{hb_rows}</tbody>
    </table>
    """

    # M3 12 Questions
    q_map = [
        ("Q1", "Delivered orders after cleaning (16 weeks)", f"{q1_12['Q1']['rows'][0]['delivered_orders_16w']:,}"),
        ("Q2", "Net GMV by city since launch (ranked)", "1. Bengaluru ₹3,21,23,771.74 · 2. Mumbai ₹2,91,64,027.49 · 3. Gurugram ₹1,70,17,372.66 · 4. Hyderabad ₹1,68,15,852.52"),
        ("Q3", "Share of orders since launch that are night (%)", "16.89% (29,343 / 173,726)"),
        ("Q4", "Average Order Value (GMV) since launch", "Night: ₹475.08 · Day: ₹575.30"),
        ("Q5", "On-time % (delivered ≤ promised minutes)", "Night: 80.31% · Day: 66.58%"),
        ("Q6", "Contribution margin per order since launch", "Night: -₹21.52 · Day: +₹97.17"),
        ("Q7", "City with most negative night CM per order", "Hyderabad (-₹52.14), followed by Gurugram (-₹50.65), Mumbai (-₹9.41), Bengaluru (-₹1.77)"),
        ("Q8", "Night repeat rate (2+ night orders since launch)", "85.72% (7,687 / 8,968 night customers)"),
        ("Q9", "Refund rate (refunded GMV as % of GMV)", "Night: 2.72% · Day: 1.81%"),
        ("Q10", "Duplicate order rows removed", "3,702 raw order_id duplicates (3,685 non-test + 17 in test orders; 1,133 exact + 2,569 differing raw cols)"),
        ("Q11", "Raw rows stamped in UTC", "102,224 (legacy_pos, ending in 'Z')"),
        ("Q12", "Experiment: night orders/user &amp; % lift", "Free Delivery: 0.7467 vs Control: 0.6501 (+14.85% lift, p = 1.66e-10)"),
    ]
    q_rows_html = ""
    for qid, qtxt, ans in q_map:
        sql_esc = html.escape(q1_12[qid]["sql"])
        q_rows_html += f"<tr><td><b>{qid}</b></td><td>{qtxt}</td><td><b>{ans}</b></td><td><pre>{sql_esc}</pre></td></tr>"

    m3_html = f"""
    <div class="section-break"></div>
    <h2>M3 · The 12 Business Questions (Answer Table &amp; SQL)</h2>
    <table>
      <thead><tr><th style="width:34px">#</th><th style="width:190px">Question</th><th style="width:205px">Verified Answer</th><th>SQL Query (SQLite)</th></tr></thead>
      <tbody>{q_rows_html}</tbody>
    </table>
    """

    # M4 Experiment Readout
    itt = exp_out["itt_metrics"]
    itt_items = [
        ("Night Conversion (%)", itt["night_converted"]),
        ("2+ Night Orders Rate (%)", itt["night_repeat_2plus"]),
        ("Night Orders / User", itt["night_orders"]),
        ("Night GMV / User (₹)", itt["night_gmv"]),
        ("Night Net Revenue / User (₹)", itt["night_net_rev"]),
        ("Night Variable CM / User (₹)", itt["night_var_cm"]),
        ("Night Full CM / User (₹)", itt["night_full_cm"]),
        ("Day Orders / User (Halo)", itt["day_orders"]),
        ("Total Post-Launch CM / User (₹)", itt["total_cm_post"]),
    ]
    itt_rows_html = ""
    for lbl, v in itt_items:
        lift_str = "n/a (neg base)" if v["control_mean"] < 0 else f"{v['rel_lift_pct']:+.2f}%"
        itt_rows_html += (
            f"<tr><td>{lbl}</td><td>{v['control_mean']:.4f}</td><td>{v['treatment_mean']:.4f}</td>"
            f"<td>{lift_str}</td><td>[{v['ci_95_low']:+.4f}, {v['ci_95_high']:+.4f}]</td><td>{v['p_value']:.3e}</td></tr>"
        )
    m4_html = f"""
    <div class="section-break"></div>
    <h2>M4 · Experiment Readout, Novelty &amp; Validity Checks</h2>
    <p><b>Randomization Audit:</b> 21,098 Free Delivery (50.23%) vs 20,902 Control (49.77%); SRM chi-square p=<b>0.3389</b>; city balance p=<b>0.4925</b>. Pre-launch orders/user (3.408 vs 3.414, p=0.826) and GMV/user (p=0.534) are balanced; a minor imbalance in pre-launch active share (86.8% vs 85.8%, SMD=+0.031) was verified harmless via CUPED/OLS regression (adjusted night order diff = +0.0969 vs unadjusted +0.0966, p=1.47e-10). Conditional night AOV (₹475.54 vs ₹474.54, p=0.707) and on-time % (80.36% vs 80.26%, p=0.823) were unchanged.</p>
    <img class="fig" src="figures/fig2_experiment_novelty.png" />
    <table>
      <thead><tr><th>ITT Metric (per Assigned User)</th><th>Control</th><th>Free Delivery</th><th>% Lift</th><th>95% CI (Diff)</th><th>p-value</th></tr></thead>
      <tbody>{itt_rows_html}</tbody>
    </table>
    <p><b>Could the experiment result be wrong? (Validity Threats):</b> (1) <i>Network / Rider-Supply Interference (SUTVA):</i> Control and Treatment share the same 240 riders; higher treatment demand in Weeks 1–2 could slightly congest shared riders, though on-time % was identical (~80.3%). (2) <i>Shared fixed-cost allocation:</i> Per-order store rent was split across both arms, so free-delivery volume made Control's allocated cost share cheaper; our Control-only scale-up removes that dilution (simple scale-up assuming unchanged behaviour and no orders moving between cities). (3) <i>Selection bias in conditional metrics:</i> Comparing AOV or repeat rate only among converters mixes treatment effect with compositional selection, so we rely on ITT per assigned user. (4) <i>Novelty &amp; horizon:</i> Lift faded from +36.6% (Week 9) to +7.5% (Week 15) and -0.03% (Week 16) — about zero in the final week; more weeks are needed to confirm.</p>
    """

    # Bonus + M7 AI Judgment
    bonus_m7_html = f"""
    <div class="section-break"></div>
    <h2>Bonus Analyses · Daytime Halo &amp; 4-Week Night Forecast</h2>
    <img class="fig" src="figures/fig3_bonus_halo_forecast.png" />
    <p><b>Daytime Halo vs. Selection Bias:</b> Night adopters (n=8,968) ordered 3.454 day orders pre-launch vs 3.439 post-launch (Δ = -0.015), while non-night users (n=33,032) went 3.399 → 3.437 (Δ = +0.038); DiD = <b>-0.053</b> (p=0.089). Stratifying by pre-launch tier confirms zero positive difference within every tier (p &gt; 0.15).</p>
    <p><b>4-Week Night Demand Forecast (Weeks 17–20):</b> 14-day holdout backtest selected <i>Recent 14d Level + Day-of-Week</i> (<b>2.84% MAPE</b>, MAE 13.98 orders/day) over Seasonal Naive (3.91% MAPE) and Linear Trend+DOW (4.61% MAPE), reflecting post-novelty stabilization at <b>3,552 orders/week (14,210 over 4 weeks)</b>: Bengaluru 4,794 (42.8/store-night), Mumbai 4,438 (39.6), Gurugram 2,562 (22.9), Hyderabad 2,416 (21.6).</p>

    <h2>M7 · AI Judgment: Help, Verification &amp; Where AI Was Wrong</h2>
    <table>
      <thead><tr><th>Dimension</th><th>Specific Practice in This Project</th></tr></thead>
      <tbody>
        <tr><td><b>Where AI Helped</b></td><td>Rapidly scaffolded the raw audit profiler, SQLite query templates, vectorized CUPED/HC1 robust standard error code, Streamlit multi-tab layout, and high-DPI chart scripts—cutting boilerplate build time by &gt;70%.</td></tr>
        <tr><td><b>How We Checked Every Output</b></td><td>(1) Cross-checked all 12 SQLite queries against independent pandas aggregations (asserting exact match); (2) Verified UTC→IST conversion via zero pre-launch night orders; (3) Reconciled 100% of refunds and ₹20.61L store-night fixed costs; (4) Added automated <code>AppTest</code> + query latency tests.</td></tr>
        <tr><td><b>Real AI Mistakes Caught</b></td><td><b>1. Shared Fixed-Cost Dilution:</b> Initial experiment readouts compared Control's per-user full CM after splitting ₹2,300/store-night across <i>both</i> arms, making Mumbai look profitable (+₹2.80/user). Re-modeling Control alone at 100% scale with full city store cost revealed Mumbai is actually borderline (-₹6,086 / 8w; 36.7 vs ~37.1 break-even).<br><b>2. Refund &amp; Duplicate Trap:</b> Initial assumptions expected identical <code>order_id</code>s for refunds and exact-row deduplication. Deep profiling uncovered the <code>-R</code> refund suffix (plus 1,357 night refunds timestamped in daytime!) and 2,569 non-exact duplicates differing only in raw city spelling/UTC format—preventing major errors in Q1, Q9, and Q10.</td></tr>
      </tbody>
    </table>
    """

    full_html = f"<!DOCTYPE html><html><head><meta charset='utf-8'>{css}</head><body>{memo_html}{m1_html}{m2_html}{m3_html}{m4_html}{bonus_m7_html}</body></html>"
    standalone_memo_html = f"<!DOCTYPE html><html><head><meta charset='utf-8'>{css}</head><body>{memo_html}</body></html>"

    (REP_DIR / "report.html").write_text(full_html, encoding="utf-8")
    (REP_DIR / "cfo_memo.html").write_text(standalone_memo_html, encoding="utf-8")
    print("Generated figures and HTML reports in reports/.")


def main():
    with open(PROC_DIR / "dq_audit.json") as f:
        dq = json.load(f)
    with open(PROC_DIR / "q1_12_answers.json") as f:
        q1_12 = json.load(f)
    with open(PROC_DIR / "unit_economics.json") as f:
        ue = json.load(f)
    with open(PROC_DIR / "experiment_readout.json") as f:
        exp_out = json.load(f)
    with open(PROC_DIR / "bonus_and_robustness.json") as f:
        bonus = json.load(f)
    with open(PROC_DIR / "scenarios.json") as f:
        scenarios = json.load(f)
    forecast_df = pd.read_parquet(PROC_DIR / "night_demand_forecast.parquet")

    make_figures(ue, exp_out, bonus, scenarios, forecast_df)
    build_full_report_html(dq, q1_12, ue, exp_out, bonus, scenarios)


if __name__ == "__main__":
    main()
