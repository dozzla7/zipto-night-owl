"""
Bonus Analyses + CUPED Robustness Check:
1. CUPED / OLS covariate-adjusted treatment effect (robustness against slight pre_active/tenure imbalance)
2. Bonus 1: Do night users order more during the day too? (Naive vs Pre-Post DiD vs Causal RCT)
3. Bonus 2: 4-week (28-day) Night Demand Forecast (overall & by city) with 14-day backtest
"""
import json
from pathlib import Path
import numpy as np
import pandas as pd
from scipy import stats
from sklearn.linear_model import LinearRegression

PROC_DIR = Path("data/processed")


def run_cuped_and_ols(users: pd.DataFrame) -> dict:
    # OLS with treatment indicator + centered covariates
    df = users.copy()
    df["treat"] = (df["experiment_group"] == "free_delivery").astype(float)
    cov_cols = ["pre_orders", "pre_active", "tenure_days_at_launch"]
    city_dummies = pd.get_dummies(df["city"], drop_first=True, dtype=float)
    X = pd.concat([df[["treat"] + cov_cols], city_dummies], axis=1)
    X_mat = np.column_stack([np.ones(len(X)), X.to_numpy()])

    results = {}
    for target in ["night_orders", "night_var_cm", "day_orders"]:
        y = df[target].to_numpy()
        # OLS closed form
        beta = np.linalg.lstsq(X_mat, y, rcond=None)[0]
        resid = y - X_mat @ beta
        # HC1 robust SE
        n, k = X_mat.shape
        xtx_inv = np.linalg.inv(X_mat.T @ X_mat)
        meat = (X_mat * (resid[:, None] ** 2)).T @ X_mat
        cov_hc1 = (n / (n - k)) * (xtx_inv @ meat @ xtx_inv)
        se_treat = float(np.sqrt(cov_hc1[1, 1]))
        coef_treat = float(beta[1])
        p_val = float(2 * (1 - stats.norm.cdf(abs(coef_treat / se_treat))))
        results[target] = {
            "adj_diff": coef_treat,
            "hc1_se": se_treat,
            "ci_95_low": coef_treat - 1.96 * se_treat,
            "ci_95_high": coef_treat + 1.96 * se_treat,
            "p_value": p_val,
        }
    return results


def run_halo_analysis(users: pd.DataFrame) -> dict:
    u = users.copy()
    u["is_night_adopter"] = u["night_orders"] >= 1
    u["day_orders_delta"] = u["day_orders"] - u["pre_orders"]
    u["day_gmv_delta"] = u["day_gmv"] - u["pre_gmv"]
    u["day_cm_delta"] = u["day_cm"] - u["pre_cm"]

    naive = {}
    for grp_flag, label in [(True, "night_adopters"), (False, "non_night_users")]:
        sub = u[u["is_night_adopter"] == grp_flag]
        naive[label] = {
            "users": int(len(sub)),
            "pre_day_orders_per_user": float(sub["pre_orders"].mean()),
            "post_day_orders_per_user": float(sub["day_orders"].mean()),
            "delta_day_orders": float(sub["day_orders_delta"].mean()),
            "pre_day_gmv_per_user": float(sub["pre_gmv"].mean()),
            "post_day_gmv_per_user": float(sub["day_gmv"].mean()),
            "delta_day_gmv": float(sub["day_gmv_delta"].mean()),
            "pre_day_cm_per_user": float(sub["pre_cm"].mean()),
            "post_day_cm_per_user": float(sub["day_cm"].mean()),
            "delta_day_cm": float(sub["day_cm_delta"].mean()),
        }

    # DiD test on day_orders_delta between night adopters and non-adopters
    a = u.loc[u["is_night_adopter"], "day_orders_delta"].to_numpy()
    b = u.loc[~u["is_night_adopter"], "day_orders_delta"].to_numpy()
    t_did, p_did = stats.ttest_ind(a, b, equal_var=False)
    did_diff = float(np.mean(a) - np.mean(b))

    # Stratify by pre-launch order frequency tier to isolate selection vs habit
    strat_rows = []
    for tier, grp in u.groupby("pre_tier", observed=False):
        na = grp[grp["is_night_adopter"]]
        nn = grp[~grp["is_night_adopter"]]
        t_s, p_s = stats.ttest_ind(na["day_orders"], nn["day_orders"], equal_var=False)
        strat_rows.append({
            "pre_tier": str(tier),
            "n_night_adopters": int(len(na)),
            "n_non_night": int(len(nn)),
            "adopter_post_day_orders": float(na["day_orders"].mean()),
            "non_adopter_post_day_orders": float(nn["day_orders"].mean()),
            "diff": float(na["day_orders"].mean() - nn["day_orders"].mean()),
            "p_value": float(p_s),
        })

    return {
        "naive_and_did": naive,
        "did_day_orders_diff": did_diff,
        "did_day_orders_p_value": float(p_did),
        "stratified_by_pre_tier": strat_rows,
    }


def fit_trend_dow(df_train: pd.DataFrame, df_pred: pd.DataFrame):
    def make_X(d: pd.DataFrame):
        t = d["t"].to_numpy()[:, None]
        dow = np.column_stack([(d["dow"] == k).astype(float) for k in range(1, 7)])
        return np.hstack([t, dow])

    model = LinearRegression()
    model.fit(make_X(df_train), df_train["orders"].to_numpy())
    preds = model.predict(make_X(df_pred))
    resid_std = float(np.std(df_train["orders"].to_numpy() - model.predict(make_X(df_train)), ddof=8))
    return preds, resid_std, model


def run_forecast(orders: pd.DataFrame) -> dict:
    post_night = orders[orders["since_launch"] & orders["is_night"]].copy()
    daily_all = (
        post_night.groupby("ist_date", as_index=False)
        .agg(orders=("order_id", "count"), net_gmv=("net_gmv", "sum"), var_cm=("cm_variable", "sum"))
        .sort_values("ist_date")
    )
    daily_all["t"] = np.arange(len(daily_all))
    daily_all["dow"] = daily_all["ist_date"].dt.dayofweek

    # Backtest: train first 42 days (6 weeks), test last 14 days (2 weeks)
    train = daily_all.iloc[:42].copy()
    test = daily_all.iloc[42:].copy()

    # Model 1: Seasonal Naive (same weekday from prior week, i.e., lag-7 rolled forward)
    last_wk = train.set_index("dow")["orders"].to_dict()
    naive_pred = test["dow"].map(last_wk).to_numpy()

    # Model 2: 14-day rolling mean + DOW additive factors
    dow_means = train.groupby("dow")["orders"].mean() - train["orders"].mean()
    recent_level = train.iloc[-14:]["orders"].mean()
    level_dow_pred = recent_level + test["dow"].map(dow_means).to_numpy()

    # Model 3: Linear Trend + DOW OLS
    ols_pred, _, _ = fit_trend_dow(train, test)

    def metrics(y_true, y_hat):
        err = y_true - y_hat
        return {
            "mae": float(np.mean(np.abs(err))),
            "rmse": float(np.sqrt(np.mean(err ** 2))),
            "mape_pct": float(100.0 * np.mean(np.abs(err) / y_true)),
        }

    y_test = test["orders"].to_numpy()
    backtest = {
        "seasonal_naive_lag7": metrics(y_test, naive_pred),
        "recent_14d_level_plus_dow": metrics(y_test, level_dow_pred),
        "linear_trend_plus_dow": metrics(y_test, ols_pred),
    }
    best_model = min(backtest, key=lambda k: backtest[k]["mape_pct"])

    # Refit Trend+DOW AND Level+DOW on all 56 days for 28-day forecast (Weeks 17..20)
    future_dates = pd.date_range(daily_all["ist_date"].max() + pd.Timedelta(days=1), periods=28, freq="D")
    fut = pd.DataFrame({
        "ist_date": future_dates,
        "t": np.arange(len(daily_all), len(daily_all) + 28),
        "dow": future_dates.dayofweek,
    })
    ols_fut, resid_std, ols_mod = fit_trend_dow(daily_all, fut)
    dow_means_all = daily_all.groupby("dow")["orders"].mean() - daily_all["orders"].mean()
    recent_14d_all = daily_all.iloc[-14:]["orders"].mean()
    level_fut = recent_14d_all + fut["dow"].map(dow_means_all).to_numpy()

    # Use best model from backtest as primary forecast
    if best_model == "linear_trend_plus_dow":
        fut["forecast_orders"] = ols_fut
        err_std = resid_std
    elif best_model == "recent_14d_level_plus_dow":
        fut["forecast_orders"] = level_fut
        resid_l = daily_all["orders"].to_numpy() - (daily_all["orders"].mean() + daily_all["dow"].map(dow_means_all).to_numpy())
        err_std = float(np.std(resid_l, ddof=7))
    else:
        last7 = daily_all.set_index("dow")["orders"].to_dict()
        fut["forecast_orders"] = fut["dow"].map(last7).to_numpy()
        err_std = float(np.std(daily_all["orders"].diff(7).dropna()))

    fut["ci80_low"] = np.maximum(0, fut["forecast_orders"] - 1.2816 * err_std)
    fut["ci80_high"] = fut["forecast_orders"] + 1.2816 * err_std
    fut["ci95_low"] = np.maximum(0, fut["forecast_orders"] - 1.96 * err_std)
    fut["ci95_high"] = fut["forecast_orders"] + 1.96 * err_std
    fut["week_num"] = 17 + (np.arange(28) // 7)

    # City-level 28-day forecasts using Trend+DOW per city
    city_forecasts = {}
    for city, grp in post_night.groupby("city"):
        cdaily = (
            grp.groupby("ist_date", as_index=False)
            .agg(orders=("order_id", "count"))
            .sort_values("ist_date")
        )
        cdaily["t"] = np.arange(len(cdaily))
        cdaily["dow"] = cdaily["ist_date"].dt.dayofweek
        cfut = pd.DataFrame({
            "ist_date": future_dates,
            "t": np.arange(len(cdaily), len(cdaily) + 28),
            "dow": future_dates.dayofweek,
        })
        c_ols, c_std, _ = fit_trend_dow(cdaily, cfut)
        c_dow = cdaily.groupby("dow")["orders"].mean() - cdaily["orders"].mean()
        c_lvl = cdaily.iloc[-14:]["orders"].mean() + cfut["dow"].map(c_dow).to_numpy()
        pred = c_ols if best_model == "linear_trend_plus_dow" else c_lvl
        city_forecasts[city] = {
            "total_4w_forecast_orders": float(np.sum(pred)),
            "avg_daily_orders": float(np.mean(pred)),
            "avg_orders_per_store_night": float(np.mean(pred) / 4.0),  # 4 night stores per city
        }

    # Save forecast dataframe for dashboard
    hist_out = daily_all[["ist_date", "orders"]].copy()
    hist_out["kind"] = "Actual"
    hist_out["ci95_low"] = np.nan
    hist_out["ci95_high"] = np.nan

    fut_out = fut[["ist_date", "forecast_orders", "ci95_low", "ci95_high"]].rename(columns={"forecast_orders": "orders"})
    fut_out["kind"] = "Forecast"
    pd.concat([hist_out, fut_out], ignore_index=True).to_parquet(PROC_DIR / "night_demand_forecast.parquet", index=False)

    weekly_forecast = (
        fut.groupby("week_num", as_index=False)
        .agg(
            forecast_orders=("forecast_orders", "sum"),
            ci95_low=("ci95_low", "sum"),
            ci95_high=("ci95_high", "sum"),
        )
        .to_dict(orient="records")
    )

    return {
        "backtest_14d": backtest,
        "selected_model": best_model,
        "trend_slope_orders_per_day": float(ols_mod.coef_[0]),
        "total_4w_forecast_orders": float(fut["forecast_orders"].sum()),
        "weekly_forecast": weekly_forecast,
        "city_forecasts": city_forecasts,
    }


def main():
    orders = pd.read_parquet(PROC_DIR / "orders_delivered.parquet")
    users = pd.read_parquet(PROC_DIR / "experiment_users.parquet")

    cuped = run_cuped_and_ols(users)
    halo = run_halo_analysis(users)
    forecast = run_forecast(orders)

    out = {"cuped_ols": cuped, "halo_analysis": halo, "forecast_4w": forecast}
    with open(PROC_DIR / "bonus_and_robustness.json", "w") as f:
        json.dump(out, f, indent=2)

    print("=== 1. CUPED / OLS COVARIATE-ADJUSTED CHECK ===")
    for k, v in cuped.items():
        print(f"  {k:15s}: adj_diff={v['adj_diff']:+.4f}, 95%CI=[{v['ci_95_low']:+.4f}, {v['ci_95_high']:+.4f}], p={v['p_value']:.4g}")

    print("\n=== 2. BONUS 1: HALO VS SELECTION BIAS ===")
    n_ad = halo["naive_and_did"]["night_adopters"]
    n_non = halo["naive_and_did"]["non_night_users"]
    print(f"  Night adopters (n={n_ad['users']}): pre_day={n_ad['pre_day_orders_per_user']:.3f} -> post_day={n_ad['post_day_orders_per_user']:.3f} (delta={n_ad['delta_day_orders']:+.3f})")
    print(f"  Non-night users (n={n_non['users']}): pre_day={n_non['pre_day_orders_per_user']:.3f} -> post_day={n_non['post_day_orders_per_user']:.3f} (delta={n_non['delta_day_orders']:+.3f})")
    print(f"  DiD on day orders delta = {halo['did_day_orders_diff']:+.4f} (p={halo['did_day_orders_p_value']:.4g})")
    print("  Stratified by pre-launch order tier:")
    for r in halo["stratified_by_pre_tier"]:
        print(f"    {r['pre_tier']:10s}: adopters={r['adopter_post_day_orders']:.3f}, non={r['non_adopter_post_day_orders']:.3f}, diff={r['diff']:+.3f}, p={r['p_value']:.4g}")

    print("\n=== 3. BONUS 2: 4-WEEK NIGHT FORECAST ===")
    print("  14-day backtest:", json.dumps(forecast["backtest_14d"], indent=2))
    print(f"  Selected model: {forecast['selected_model']} (trend slope={forecast['trend_slope_orders_per_day']:+.2f} orders/day)")
    print(f"  Total 4-week forecasted night orders: {forecast['total_4w_forecast_orders']:,.0f}")
    for w in forecast["weekly_forecast"]:
        print(f"    Week {w['week_num']}: {w['forecast_orders']:,.0f} orders")
    for c, cf in forecast["city_forecasts"].items():
        print(f"    {c:10s}: 4w={cf['total_4w_forecast_orders']:,.0f}, avg/day={cf['avg_daily_orders']:.1f}, orders/store-night={cf['avg_orders_per_store_night']:.1f}")


if __name__ == "__main__":
    main()
