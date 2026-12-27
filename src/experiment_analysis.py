"""
M4 Experiment Readout:
- Randomization / SRM check & pre-launch covariate balance
- Post-launch ITT effects (conversion, frequency, AOV, GMV, CM, day halo) with p-values & 95% CIs
- Weekly novelty effect analysis (Weeks 9..16)
- Subgroup heterogeneity by City & Pre-launch frequency tier
"""
import json
from pathlib import Path
import numpy as np
import pandas as pd
from scipy import stats

RAW_DIR = Path("1797833337810-zippto_night_owl_v1.1(1)")
PROC_DIR = Path("data/processed")
LAUNCH_TS = pd.Timestamp("2026-09-28 00:00:00")


def diff_means_stats(treat: np.ndarray, ctrl: np.ndarray, is_prop: bool = False):
    n_t, n_c = len(treat), len(ctrl)
    m_t, m_c = float(np.mean(treat)), float(np.mean(ctrl))
    diff = m_t - m_c
    lift_pct = 100.0 * diff / m_c if m_c != 0 else np.nan

    if is_prop:
        p_pool = (np.sum(treat) + np.sum(ctrl)) / (n_t + n_c)
        se_pool = np.sqrt(p_pool * (1 - p_pool) * (1 / n_t + 1 / n_c))
        z = diff / se_pool if se_pool > 0 else 0.0
        p_val = float(2 * (1 - stats.norm.cdf(abs(z))))
        se_unpooled = np.sqrt(m_t * (1 - m_t) / n_t + m_c * (1 - m_c) / n_c)
        ci_low = diff - 1.96 * se_unpooled
        ci_high = diff + 1.96 * se_unpooled
    else:
        t_stat, p_val = stats.ttest_ind(treat, ctrl, equal_var=False)
        p_val = float(p_val)
        v_t = np.var(treat, ddof=1)
        v_c = np.var(ctrl, ddof=1)
        se = np.sqrt(v_t / n_t + v_c / n_c)
        ci_low = diff - 1.96 * se
        ci_high = diff + 1.96 * se

    pooled_sd = np.sqrt((np.var(treat, ddof=1) + np.var(ctrl, ddof=1)) / 2.0)
    smd = diff / pooled_sd if pooled_sd > 0 else 0.0

    return {
        "control_mean": m_c,
        "treatment_mean": m_t,
        "abs_diff": diff,
        "ci_95_low": float(ci_low),
        "ci_95_high": float(ci_high),
        "rel_lift_pct": float(lift_pct),
        "p_value": p_val,
        "smd": float(smd),
    }


def main():
    orders = pd.read_parquet(PROC_DIR / "orders_delivered.parquet")
    store_nights = pd.read_parquet(PROC_DIR / "store_nights.parquet")
    customers = pd.read_csv(RAW_DIR / "customers.csv", dtype=str)
    exp = pd.read_csv(RAW_DIR / "experiment_assignment.csv", dtype=str)

    users = exp.merge(customers, on="customer_id", how="left")
    users["signup_dt"] = pd.to_datetime(users["signup_date"])
    users["tenure_days_at_launch"] = (LAUNCH_TS - users["signup_dt"]).dt.days

    # 1. SRM Check
    grp_counts = users["experiment_group"].value_counts()
    n_t = int(grp_counts["free_delivery"])
    n_c = int(grp_counts["control"])
    n_total = n_t + n_c
    chi2_srm, p_srm = stats.chisquare([n_t, n_c], f_exp=[n_total / 2, n_total / 2])

    # City balance check
    ct_city = pd.crosstab(users["experiment_group"], users["city"])
    chi2_city, p_city, _, _ = stats.chi2_contingency(ct_city)

    # Pre-launch per-user aggregates (Weeks 1..8)
    pre = orders[~orders["since_launch"]]
    pre_user = pre.groupby("customer_id", as_index=False).agg(
        pre_orders=("order_id", "count"),
        pre_gmv=("gmv", "sum"),
        pre_cm=("cm_variable", "sum"),
        pre_discount=("discount", "sum"),
    )
    users = users.merge(pre_user, on="customer_id", how="left")
    for c in ["pre_orders", "pre_gmv", "pre_cm", "pre_discount"]:
        users[c] = users[c].fillna(0.0)
    users["pre_active"] = (users["pre_orders"] > 0).astype(float)

    # Post-launch per-user aggregates (Weeks 9..16)
    post = orders[orders["since_launch"]]
    post_night = post[post["is_night"]].groupby("customer_id", as_index=False).agg(
        night_orders=("order_id", "count"),
        night_gmv=("gmv", "sum"),
        night_net_gmv=("net_gmv", "sum"),
        night_net_rev=("net_revenue", "sum"),
        night_var_cm=("cm_variable", "sum"),
        night_full_cm=("cm_full", "sum"),
        night_deliv_fee=("delivery_fee", "sum"),
        night_refund=("refund_amount", "sum"),
        night_on_time_cnt=("on_time", "sum"),
    )
    post_day = post[~post["is_night"]].groupby("customer_id", as_index=False).agg(
        day_orders=("order_id", "count"),
        day_gmv=("gmv", "sum"),
        day_net_rev=("net_revenue", "sum"),
        day_cm=("cm_variable", "sum"),
    )
    users = users.merge(post_night, on="customer_id", how="left").merge(post_day, on="customer_id", how="left")
    fill_cols = [
        "night_orders", "night_gmv", "night_net_gmv", "night_net_rev",
        "night_var_cm", "night_full_cm", "night_deliv_fee", "night_refund", "night_on_time_cnt",
        "day_orders", "day_gmv", "day_net_rev", "day_cm",
    ]
    for c in fill_cols:
        users[c] = users[c].fillna(0.0)

    users["night_converted"] = (users["night_orders"] >= 1).astype(float)
    users["night_repeat_2plus"] = (users["night_orders"] >= 2).astype(float)
    users["total_orders_post"] = users["night_orders"] + users["day_orders"]
    users["total_gmv_post"] = users["night_gmv"] + users["day_gmv"]
    users["total_cm_post"] = users["night_full_cm"] + users["day_cm"]
    users["total_var_cm_post"] = users["night_var_cm"] + users["day_cm"]

    t_mask = users["experiment_group"] == "free_delivery"
    c_mask = users["experiment_group"] == "control"

    # Balance checks
    balance_metrics = {}
    for col, is_p in [
        ("tenure_days_at_launch", False),
        ("pre_active", True),
        ("pre_orders", False),
        ("pre_gmv", False),
        ("pre_cm", False),
    ]:
        balance_metrics[col] = diff_means_stats(
            users.loc[t_mask, col].to_numpy(),
            users.loc[c_mask, col].to_numpy(),
            is_prop=is_p,
        )

    # ITT treatment effects
    itt_metrics = {}
    for col, is_p in [
        ("night_converted", True),
        ("night_repeat_2plus", True),
        ("night_orders", False),
        ("night_gmv", False),
        ("night_net_rev", False),
        ("night_var_cm", False),
        ("night_full_cm", False),
        ("day_orders", False),
        ("day_gmv", False),
        ("day_cm", False),
        ("total_orders_post", False),
        ("total_gmv_post", False),
        ("total_var_cm_post", False),
        ("total_cm_post", False),
    ]:
        itt_metrics[col] = diff_means_stats(
            users.loc[t_mask, col].to_numpy(),
            users.loc[c_mask, col].to_numpy(),
            is_prop=is_p,
        )

    # Order-level / conditional metrics (explicitly flagged as conditional!)
    post_night_orders = post[post["is_night"]]
    cond_aov = diff_means_stats(
        post_night_orders.loc[post_night_orders["experiment_group"] == "free_delivery", "gmv"].to_numpy(),
        post_night_orders.loc[post_night_orders["experiment_group"] == "control", "gmv"].to_numpy(),
    )
    cond_ontime = diff_means_stats(
        post_night_orders.loc[post_night_orders["experiment_group"] == "free_delivery", "on_time"].astype(float).to_numpy(),
        post_night_orders.loc[post_night_orders["experiment_group"] == "control", "on_time"].astype(float).to_numpy(),
        is_prop=True,
    )
    cond_freq = diff_means_stats(
        users.loc[t_mask & (users["night_orders"] > 0), "night_orders"].to_numpy(),
        users.loc[c_mask & (users["night_orders"] > 0), "night_orders"].to_numpy(),
    )
    cond_repeat = diff_means_stats(
        (users.loc[t_mask & (users["night_orders"] > 0), "night_orders"] >= 2).astype(float).to_numpy(),
        (users.loc[c_mask & (users["night_orders"] > 0), "night_orders"] >= 2).astype(float).to_numpy(),
        is_prop=True,
    )

    # Weekly Novelty Analysis (Weeks 9..16)
    weekly_rows = []
    for wk in range(9, 17):
        wk_night = post[(post["week_num"] == wk) & (post["is_night"])].groupby("customer_id").agg(
            wk_orders=("order_id", "count"),
            wk_var_cm=("cm_variable", "sum"),
        )
        u_wk = users[["customer_id", "experiment_group"]].merge(wk_night, on="customer_id", how="left").fillna(0.0)
        u_wk["wk_conv"] = (u_wk["wk_orders"] >= 1).astype(float)
        tm = u_wk["experiment_group"] == "free_delivery"
        cm_ = u_wk["experiment_group"] == "control"
        s_ord = diff_means_stats(u_wk.loc[tm, "wk_orders"].to_numpy(), u_wk.loc[cm_, "wk_orders"].to_numpy())
        s_conv = diff_means_stats(u_wk.loc[tm, "wk_conv"].to_numpy(), u_wk.loc[cm_, "wk_conv"].to_numpy(), is_prop=True)
        weekly_rows.append({
            "week_num": wk,
            "post_week": wk - 8,
            "control_orders_per_user": s_ord["control_mean"],
            "treat_orders_per_user": s_ord["treatment_mean"],
            "orders_lift_pct": s_ord["rel_lift_pct"],
            "orders_diff": s_ord["abs_diff"],
            "orders_ci_low": s_ord["ci_95_low"],
            "orders_ci_high": s_ord["ci_95_high"],
            "orders_p_value": s_ord["p_value"],
            "control_conv_pct": 100.0 * s_conv["control_mean"],
            "treat_conv_pct": 100.0 * s_conv["treatment_mean"],
            "conv_lift_pct": s_conv["rel_lift_pct"],
            "conv_p_value": s_conv["p_value"],
        })
    weekly_df = pd.DataFrame(weekly_rows)
    # Linear regression of lift % on post_week to test decay
    slope_lift, intercept_lift, r_lift, p_trend_lift, _ = stats.linregress(
        weekly_df["post_week"], weekly_df["orders_lift_pct"]
    )

    # Subgroup by City
    city_subgroups = {}
    for city, u_city in users.groupby("city"):
        tm = u_city["experiment_group"] == "free_delivery"
        cm_ = u_city["experiment_group"] == "control"
        city_subgroups[city] = {
            "n_control": int(cm_.sum()),
            "n_treat": int(tm.sum()),
            "night_orders": diff_means_stats(u_city.loc[tm, "night_orders"].to_numpy(), u_city.loc[cm_, "night_orders"].to_numpy()),
            "night_conv": diff_means_stats(u_city.loc[tm, "night_converted"].to_numpy(), u_city.loc[cm_, "night_converted"].to_numpy(), is_prop=True),
            "night_var_cm": diff_means_stats(u_city.loc[tm, "night_var_cm"].to_numpy(), u_city.loc[cm_, "night_var_cm"].to_numpy()),
            "night_full_cm": diff_means_stats(u_city.loc[tm, "night_full_cm"].to_numpy(), u_city.loc[cm_, "night_full_cm"].to_numpy()),
            "day_orders": diff_means_stats(u_city.loc[tm, "day_orders"].to_numpy(), u_city.loc[cm_, "day_orders"].to_numpy()),
        }

    # Subgroup by pre-launch activity tier
    users["pre_tier"] = pd.cut(
        users["pre_orders"],
        bins=[-0.1, 0.5, 3.5, 8.5, 1000],
        labels=["0 orders", "1-3 orders", "4-8 orders", "9+ orders"],
    )
    tier_subgroups = {}
    for tier, u_tier in users.groupby("pre_tier", observed=False):
        tm = u_tier["experiment_group"] == "free_delivery"
        cm_ = u_tier["experiment_group"] == "control"
        tier_subgroups[str(tier)] = {
            "n_users": int(len(u_tier)),
            "night_orders": diff_means_stats(u_tier.loc[tm, "night_orders"].to_numpy(), u_tier.loc[cm_, "night_orders"].to_numpy()),
            "night_var_cm": diff_means_stats(u_tier.loc[tm, "night_var_cm"].to_numpy(), u_tier.loc[cm_, "night_var_cm"].to_numpy()),
        }

    # Counterfactual: scale each city's Control arm to 100% of assigned users
    # Simple scale-up assuming unchanged behaviour and no orders moving between cities.
    post_night_all = post[post["is_night"]]
    actual_night_full_cm_8w = float(
        post_night_all["cm_variable"].sum() - store_nights["night_store_cost"].sum()
    )
    ctrl_all_users = users[c_mask]
    overall_ctrl_orders = float(ctrl_all_users["night_orders"].sum())
    overall_ctrl_var_cm = float(ctrl_all_users["night_var_cm"].sum())
    overall_ctrl_var_cm_per_order = overall_ctrl_var_cm / overall_ctrl_orders
    overall_breakeven_sn = 2300.0 / overall_ctrl_var_cm_per_order

    city_recs = {
        "Bengaluru": "Keep Open · Charge ₹25 Fee",
        "Mumbai": "Borderline · Review Date / Target >37.1",
        "Gurugram": "Pause Night",
        "Hyderabad": "Pause Night",
    }
    cf_cities = {}
    for city in ["Bengaluru", "Mumbai", "Gurugram", "Hyderabad"]:
        u_city = users[users["city"] == city]
        ctrl_city = u_city[u_city["experiment_group"] == "control"]
        n_all = int(len(u_city))
        n_ctrl = int(len(ctrl_city))
        scale = n_all / n_ctrl
        ctrl_ord = float(ctrl_city["night_orders"].sum())
        ctrl_vcm = float(ctrl_city["night_var_cm"].sum())
        sc_ord = ctrl_ord * scale
        sc_vcm = ctrl_vcm * scale
        c_sn = int((store_nights["city"] == city).sum())
        c_cost = float(store_nights.loc[store_nights["city"] == city, "night_store_cost"].sum())
        sc_fcm = sc_vcm - c_cost
        vcm_per_ord = ctrl_vcm / ctrl_ord if ctrl_ord > 0 else 0.0
        cf_cities[city] = {
            "n_all_users": n_all,
            "n_control_users": n_ctrl,
            "scale_factor": float(scale),
            "control_orders": ctrl_ord,
            "control_var_cm": ctrl_vcm,
            "scaled_orders": float(sc_ord),
            "store_nights": c_sn,
            "store_cost_inr": c_cost,
            "orders_per_store_night": float(sc_ord / c_sn),
            "control_var_cm_per_order": float(vcm_per_ord),
            "breakeven_orders_per_store_night": float(2300.0 / vcm_per_ord) if vcm_per_ord > 0 else None,
            "scaled_var_cm_inr": float(sc_vcm),
            "scaled_full_cm_inr": float(sc_fcm),
            "scaled_full_cm_per_user": float(sc_fcm / n_all),
            "scaled_full_cm_per_order": float(sc_fcm / sc_ord) if sc_ord > 0 else 0.0,
            "recommendation": city_recs[city],
        }

    def build_scenario(city_list: list) -> dict:
        prof = float(sum(cf_cities[c]["scaled_full_cm_inr"] for c in city_list))
        swing = prof - actual_night_full_cm_8w
        ord_8w = float(sum(cf_cities[c]["scaled_orders"] for c in city_list))
        return {
            "cities": city_list,
            "projected_orders_8w": ord_8w,
            "profit_8w_inr": prof,
            "swing_vs_actual_8w_inr": swing,
            "annualized_profit_inr": prof * (52.0 / 8.0),
            "annualized_swing_inr": swing * (52.0 / 8.0),
        }

    counterfactual = {
        "methodology_note": (
            "Simple scale-up of each city's control arm to 100% of users (all_users / control_users) "
            "minus full city night store cost; assumes unchanged behaviour and no orders moving between cities."
        ),
        "actual_all_cities_8w": {
            "orders": int(len(post_night_all)),
            "full_cm_inr": actual_night_full_cm_8w,
            "store_cost_inr": float(store_nights["night_store_cost"].sum()),
        },
        "overall_control_var_cm_per_order": float(overall_ctrl_var_cm_per_order),
        "overall_breakeven_orders_per_store_night": float(overall_breakeven_sn),
        "by_city": cf_cities,
        "scenarios": {
            "bengaluru_only": build_scenario(["Bengaluru"]),
            "bengaluru_and_mumbai": build_scenario(["Bengaluru", "Mumbai"]),
            "all_four_cities_paid_only": build_scenario(["Bengaluru", "Mumbai", "Gurugram", "Hyderabad"]),
        },
    }

    out = {
        "randomization": {
            "n_free_delivery": n_t,
            "n_control": n_c,
            "share_free_delivery_pct": 100.0 * n_t / n_total,
            "srm_chi2": float(chi2_srm),
            "srm_p_value": float(p_srm),
            "city_chi2": float(chi2_city),
            "city_p_value": float(p_city),
            "city_crosstab": ct_city.to_dict(),
            "balance_metrics": balance_metrics,
        },
        "itt_metrics": itt_metrics,
        "conditional_metrics": {
            "night_aov_gmv": cond_aov,
            "night_ontime_pct": cond_ontime,
            "night_orders_per_converter": cond_freq,
            "night_repeat_rate_among_converters": cond_repeat,
        },
        "weekly_novelty": {
            "rows": weekly_rows,
            "lift_slope_pct_per_week": float(slope_lift),
            "lift_trend_p_value": float(p_trend_lift),
            "lift_r2": float(r_lift ** 2),
        },
        "city_subgroups": city_subgroups,
        "tier_subgroups": tier_subgroups,
        "counterfactual_control_only": counterfactual,
    }

    with open(PROC_DIR / "experiment_readout.json", "w") as f:
        json.dump(out, f, indent=2)
    with open(PROC_DIR / "scenarios.json", "w") as f:
        json.dump(counterfactual, f, indent=2)
    users.to_parquet(PROC_DIR / "experiment_users.parquet", index=False)

    print("=== 1. RANDOMIZATION & SRM ===")
    print(f"Split: free_delivery={n_t} ({100*n_t/n_total:.2f}%), control={n_c} ({100*n_c/n_total:.2f}%), SRM p={p_srm:.4f}, City chi2 p={p_city:.4f}")
    for k, v in balance_metrics.items():
        print(f"  Balance {k}: ctrl={v['control_mean']:.4f}, treat={v['treatment_mean']:.4f}, p={v['p_value']:.4f}, SMD={v['smd']:.4f}")

    print("\n=== 2. ITT TREATMENT EFFECTS (PER ASSIGNED USER) ===")
    for k, v in itt_metrics.items():
        print(f"  {k:22s}: ctrl={v['control_mean']:.4f}, treat={v['treatment_mean']:.4f}, "
              f"lift={v['rel_lift_pct']:+6.2f}%, 95%CI=[{v['ci_95_low']:+.4f}, {v['ci_95_high']:+.4f}], p={v['p_value']:.4g}")

    print("\n=== 3. CONDITIONAL METRICS (AMONG NIGHT ORDERS / CONVERTERS) ===")
    for k, v in out["conditional_metrics"].items():
        print(f"  {k:34s}: ctrl={v['control_mean']:.4f}, treat={v['treatment_mean']:.4f}, lift={v['rel_lift_pct']:+6.2f}%, p={v['p_value']:.4g}")

    print("\n=== 4. WEEKLY NOVELTY TREND (WEEKS 9..16) ===")
    print(weekly_df[["post_week", "control_orders_per_user", "treat_orders_per_user", "orders_lift_pct", "orders_p_value", "conv_lift_pct"]].to_string(index=False))
    print(f"Lift slope={slope_lift:.2f}%/wk, R2={r_lift**2:.3f}, p={p_trend_lift:.4f}")

    print("\n=== 5. CITY SUBGROUP ITT ===")
    for c, d in city_subgroups.items():
        o = d["night_orders"]
        vc = d["night_var_cm"]
        fc = d["night_full_cm"]
        print(f"  {c:10s}: orders lift={o['rel_lift_pct']:+6.2f}% (p={o['p_value']:.4g}), "
              f"varCM/user ctrl={vc['control_mean']:.2f} vs treat={vc['treatment_mean']:.2f} (p={vc['p_value']:.4g}), "
              f"fullCM/user ctrl={fc['control_mean']:.2f} vs treat={fc['treatment_mean']:.2f}")

    print("\n=== 6. COUNTERFACTUAL CONTROL-ONLY SCALE-UP (100% PAID @ ₹25 FEE) ===")
    for c, cf in cf_cities.items():
        print(f"  {c:10s}: scaled_ord={cf['scaled_orders']:,.1f} ({cf['orders_per_store_night']:.2f}/sn, BE={cf['breakeven_orders_per_store_night']:.2f}), "
              f"fullCM=₹{cf['scaled_full_cm_inr']:+,.0f} (₹{cf['scaled_full_cm_per_user']:+.2f}/u)")
    for sname, sdata in counterfactual["scenarios"].items():
        print(f"  Scenario {sname:26s}: 8w=₹{sdata['profit_8w_inr']:+,.0f}, swing=₹{sdata['swing_vs_actual_8w_inr']:+,.0f}, "
              f"ann_swing=₹{sdata['annualized_swing_inr']:+,.0f}")


if __name__ == "__main__":
    main()
