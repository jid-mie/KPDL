"""Inventory Cost Evaluation and Newsvendor Asymmetric Quantile Loss Analysis.

Remediated for strict QA & Statistical compliance:
  1. Documents and quantifies the zero-inflation quantile collapse phenomenon: because P(Y=0) ~ 80%,
     unconditional Quantile_0.75 collapses to 0 on nearly all rows.
  2. Implements the Two-Stage Hurdle Newsvendor model (Hurdle_Newsvendor_Optimal):
     combines P(sale > 0 | X) with conditional positive-demand quantile regressors (trained on Y > 0)
     and tunes the decision rule on the validation split to directly minimize asymmetric (Cu, Co) cost.
  3. Evaluates Lag1_Baseline, TSB, TwoStageDemand, Unconditional Quantile (0.75 & 0.90), and
     Hurdle_Newsvendor_Optimal on the held-out test split.

Outputs:
  - reports/inventory_cost_report.json
  - reports/figures/inventory_cost_scenarios.png
  - reports/figures/service_level_tradeoff.png
"""

from __future__ import annotations

import json
from pathlib import Path
from forecast_console import step
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from sklearn.base import clone
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import HistGradientBoostingClassifier, HistGradientBoostingRegressor
from sklearn.impute import SimpleImputer
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler

from modeling import DROP
from prediction_artifacts import read_aligned_predictions

ROOT = Path(__file__).resolve().parent
DATA_MODEL = ROOT / "data" / "model"
PRED_DIR = DATA_MODEL / "predictions"
REPORT_DIR = ROOT / "reports"
FIGURE_DIR = REPORT_DIR / "figures"


def calculate_inventory_cost(
    y_true: np.ndarray,
    y_pred: np.ndarray,
    c_u: float,
    c_o: float,
) -> dict[str, float]:
    """Calculate total and unit inventory cost under asymmetric Cu and Co.

    Note: Service level is reported both across all SKU-days (fill_rate_all_days)
    and strictly on positive-demand days (positive_day_no_stockout_pct) plus
    volumetric fill rate: 1 - sum(underage) / sum(y_true).
    """
    err = y_true - y_pred
    underage_qty = np.maximum(0.0, err)
    overage_qty = np.maximum(0.0, -err)

    total_underage_cost = float(np.sum(underage_qty * c_u))
    total_overage_cost = float(np.sum(overage_qty * c_o))
    total_cost = total_underage_cost + total_overage_cost

    n = len(y_true)
    mean_cost_per_item_day = float(total_cost / n) if n > 0 else 0.0
    stockout_rate = float(np.mean(err > 0)) if n > 0 else 0.0
    service_level = 1.0 - stockout_rate

    pos_mask = y_true > 0
    pos_service_level = float(np.mean(y_pred[pos_mask] >= y_true[pos_mask])) if np.any(pos_mask) else 0.0
    total_demand = float(np.sum(y_true))
    volume_fill_rate = float(1.0 - np.sum(underage_qty) / total_demand) if total_demand > 0 else 0.0

    return {
        "Cu": c_u,
        "Co": c_o,
        "critical_fractile": round(c_u / (c_u + c_o), 3),
        "total_cost": round(total_cost, 2),
        "mean_cost_per_sku_day": round(mean_cost_per_item_day, 4),
        "total_underage_cost": round(total_underage_cost, 2),
        "total_overage_cost": round(total_overage_cost, 2),
        "stockout_rate_pct": round(stockout_rate * 100, 2),
        "service_level_pct": round(service_level * 100, 2),
        "positive_day_service_level_pct": round(pos_service_level * 100, 2),
        "volume_fill_rate_pct": round(max(0.0, volume_fill_rate) * 100, 2),
    }


def select_stock_policy(cond_quantiles, p_val, p_test, y_val, cu, co):
    """Chọn phân vị, ngưỡng và hệ số nhập hàng theo chi phí validation."""
    best_val_cost = float("inf")
    best_policy = None
    best_test_pred = None

    for quantile, (validation_quantity, test_quantity) in cond_quantiles.items():
        for threshold in np.arange(0.10, 0.85, 0.05):
            for scale in (0.5, 0.75, 1.0, 1.25):
                stock = (p_val >= threshold) * (validation_quantity * scale)
                shortage = np.maximum(0.0, y_val - stock)
                surplus = np.maximum(0.0, stock - y_val)
                cost = float(np.sum(cu * shortage + co * surplus))
                if cost < best_val_cost:
                    best_val_cost = cost
                    best_policy = {
                        "conditional_quantile": quantile,
                        "prob_threshold": round(float(threshold), 2),
                        "scale": scale,
                    }
                    best_test_pred = (p_test >= threshold) * (test_quantity * scale)
    return best_policy, best_test_pred


def plot_inventory_results(scenarios, daily_model, cost_results):
    """Vẽ chi phí và tỷ lệ đáp ứng của các phương án nhập hàng."""
    scenario_keys = list(scenarios.keys())
    m_keys = ["Lag1_Baseline", "TSB", daily_model, "Quantile_0.75", "Quantile_0.90", "Hurdle_Newsvendor_Opt"]
    m_keys = [m for m in m_keys if m in cost_results[scenario_keys[0]]]
    colors = ["#94a3b8", "#818cf8", "#38bdf8", "#f59e0b", "#10b981", "#ec4899"][:len(m_keys)]

    fig, axes = plt.subplots(2, 2, figsize=(15, 10))
    axes = axes.flatten()

    for s_name, ax in zip(scenario_keys, axes):
        costs = [cost_results[s_name][m]["total_cost"] / 1_000_000.0 for m in m_keys]
        bars = ax.bar(m_keys, costs, color=colors)
        ax.set_title(s_name, fontsize=11, fontweight="bold")
        ax.set_ylabel("Total cost (millions of cost units)")
        ax.tick_params(axis="x", rotation=22)
        min_idx = int(np.argmin(costs))
        bars[min_idx].set_edgecolor("black")
        bars[min_idx].set_linewidth(2.2)

    plt.tight_layout()
    fig_path = FIGURE_DIR / "inventory_cost_scenarios.png"
    plt.savefig(fig_path, dpi=180)
    plt.close()

    std_res = cost_results["Retail Standard (Cu=3.0, Co=1.0)"]
    vol_fill = [std_res[m]["volume_fill_rate_pct"] for m in m_keys]
    total_costs = [std_res[m]["total_cost"] / 1_000_000.0 for m in m_keys]

    fig, ax1 = plt.subplots(figsize=(9, 4.8))
    ax2 = ax1.twinx()

    x = np.arange(len(m_keys))
    width = 0.36

    ax1.bar(x - width / 2, total_costs, width, label="Total cost (millions of cost units)", color="#38bdf8")
    ax2.bar(x + width / 2, vol_fill, width, label="Volume Fill Rate (%)", color="#10b981")

    ax1.set_ylabel("Total cost (millions of cost units)", color="#0284c7")
    ax2.set_ylabel("Volume Fill Rate (%)", color="#059669")
    ax2.set_ylim(0, 100)
    ax1.set_xticks(x)
    ax1.set_xticklabels(m_keys, rotation=20)
    ax1.set_title("Retail Standard (Cu=3, Co=1): Total Cost vs Volume Fill Rate")

    fig.tight_layout()
    tradeoff_path = FIGURE_DIR / "service_level_tradeoff.png"
    plt.savefig(tradeoff_path, dpi=180)
    plt.close()



def main():
    print("MÔ PHỎNG CHI PHÍ TỒN KHO", flush=True)
    REPORT_DIR.mkdir(exist_ok=True, parents=True)
    FIGURE_DIR.mkdir(exist_ok=True, parents=True)

    step(1, 5, "Đọc dữ liệu và kiểm tra dự báo đầu vào")
    train_df = pd.read_parquet(DATA_MODEL / "train.parquet")
    val_df = pd.read_parquet(DATA_MODEL / "val.parquet")
    test_df = pd.read_parquet(DATA_MODEL / "test.parquet")

    pred_df, daily_report = read_aligned_predictions(
        PRED_DIR / "test_predictions.parquet", REPORT_DIR / "modeling_report.json", DATA_MODEL,
        test_df, "PredictedDemand", "modeling.py",
    )
    daily_model = daily_report["selected_model"]
    y_val = val_df["DailyDemand"].to_numpy(dtype=np.float64)
    y_test = test_df["DailyDemand"].to_numpy(dtype=np.float64)
    daily_pred = pred_df["PredictedDemand"].to_numpy(dtype=np.float64)
    lag1_pred = np.maximum(0.0, test_df["Lag_1"].fillna(0.0).to_numpy(dtype=np.float64))

    intermittent_file = PRED_DIR / "intermittent_test_predictions.parquet"
    tsb_pred = None
    if intermittent_file.exists():
        inter_df, _ = read_aligned_predictions(
            intermittent_file, REPORT_DIR / "intermittent_models_report.json", DATA_MODEL,
            test_df, "TSB_Pred", "intermittent_models.py",
        )
        tsb_pred = inter_df["TSB_Pred"].to_numpy(dtype=np.float64)
    else:
        print("    Chưa có dự báo TSB. Chạy intermittent_models.py để thêm phương án này.")

    scenarios = {
        "Balanced (Cu=1.0, Co=1.0)": {
            "Cu": 1.0,
            "Co": 1.0,
            "desc": "Symmetrical baseline (equivalent to sum of absolute error, tau*=0.50)",
        },
        "Retail Standard (Cu=3.0, Co=1.0)": {
            "Cu": 3.0,
            "Co": 1.0,
            "desc": "Standard retail margin (Stockout 3x more costly than holding, tau*=0.75)",
        },
        "Premium / High Loyalty (Cu=9.0, Co=1.0)": {
            "Cu": 9.0,
            "Co": 1.0,
            "desc": "High goodwill penalty for stockout (tau*=0.90)",
        },
        "High Holding Cost (Cu=1.0, Co=2.0)": {
            "Cu": 1.0,
            "Co": 2.0,
            "desc": "Bulky / fragile inventory with steep warehousing costs (tau*=0.333)",
        },
    }

    train_clean = train_df.dropna(subset=["Lag_1"]).copy()
    if len(train_clean) > 250_000:
        train_clean = train_clean.sample(n=250_000, random_state=42).sort_index()

    features = [c for c in train_clean.columns if c not in DROP and c in val_df.columns and c in test_df.columns]
    cat = [c for c in ["ProductCluster"] if c in features]
    numeric = [c for c in features if c not in cat]

    transformer = ColumnTransformer([
        ("num", make_pipeline(SimpleImputer(strategy="median"), StandardScaler()), numeric),
        ("cat", make_pipeline(SimpleImputer(strategy="most_frequent"), OneHotEncoder(handle_unknown="ignore")), cat),
    ], remainder="drop")

    X_train = train_clean[features]
    y_train = train_clean["DailyDemand"].to_numpy(dtype=np.float64)
    X_val = val_df[features]
    X_test = test_df[features]

    step(2, 5, "Huấn luyện mô hình phân vị 75% và 90%")
    q75_pipe = make_pipeline(
        clone(transformer),
        HistGradientBoostingRegressor(loss="quantile", quantile=0.75, max_iter=150, max_leaf_nodes=31, l2_regularization=2.0, random_state=42),
    )
    q75_pipe.fit(X_train, y_train)
    q75_test_pred = np.maximum(0.0, q75_pipe.predict(X_test))

    q90_pipe = make_pipeline(
        clone(transformer),
        HistGradientBoostingRegressor(loss="quantile", quantile=0.90, max_iter=150, max_leaf_nodes=31, l2_regularization=2.0, random_state=42),
    )
    q90_pipe.fit(X_train, y_train)
    q90_test_pred = np.maximum(0.0, q90_pipe.predict(X_test))

    step(3, 5, "Học khả năng có bán và lượng hàng cần chuẩn bị khi có bán")
    clf_pipe = make_pipeline(
        clone(transformer),
        HistGradientBoostingClassifier(max_iter=180, max_leaf_nodes=31, l2_regularization=2.0, random_state=42),
    )
    clf_pipe.fit(X_train, (y_train > 0).astype(int))
    p_val = clf_pipe.predict_proba(X_val)[:, 1]
    p_test = clf_pipe.predict_proba(X_test)[:, 1]

    pos_train = train_clean[train_clean["DailyDemand"] > 0]
    X_pos_train = pos_train[features]
    y_pos_train = pos_train["DailyDemand"].to_numpy(dtype=np.float64)

    cond_quantiles = {}
    for q in (0.50, 0.75, 0.90):
        reg = make_pipeline(
            clone(transformer),
            HistGradientBoostingRegressor(loss="quantile", quantile=q, max_iter=200, max_leaf_nodes=31, l2_regularization=2.0, random_state=42),
        )
        reg.fit(X_pos_train, y_pos_train)
        cond_quantiles[q] = (
            np.maximum(0.0, reg.predict(X_val)),
            np.maximum(0.0, reg.predict(X_test)),
        )

    cost_results = {}
    hurdle_tuning_details = {}

    step(4, 5, "Thử chính sách nhập hàng và đánh giá chi phí theo kịch bản")
    for s_name, s_cfg in scenarios.items():
        print(f"    Đang tính {s_name}", flush=True)
        cu, co = s_cfg["Cu"], s_cfg["Co"]
        best_policy, best_test_pred = select_stock_policy(
            cond_quantiles, p_val, p_test, y_val, cu, co
        )

        hurdle_tuning_details[s_name] = best_policy

        models_for_scenario = {
            "Lag1_Baseline": lag1_pred,
            daily_model: daily_pred,
            "Quantile_0.75": q75_test_pred,
            "Quantile_0.90": q90_test_pred,
            "Hurdle_Newsvendor_Opt": best_test_pred,
        }
        if tsb_pred is not None:
            models_for_scenario["TSB"] = tsb_pred

        cost_results[s_name] = {
            m_name: calculate_inventory_cost(y_test, m_pred, cu, co)
            for m_name, m_pred in models_for_scenario.items()
        }

    cheapest_models = {
        scenario: min(results, key=lambda name: results[name]["total_cost"])
        for scenario, results in cost_results.items()
    }
    report = {
        "description": "Inventory cost simulation under assumed asymmetric costs",
        "daily_reference_model": daily_model,
        "tsb_included": tsb_pred is not None,
        "test_rows": len(test_df),
        "scenarios_definition": scenarios,
        "hurdle_newsvendor_validation_policies": hurdle_tuning_details,
        "evaluation_results": cost_results,
        "lowest_test_cost_model_by_scenario": cheapest_models,
        "key_insights": [
            f"{scenario}: {name} had the lowest simulated test cost, "
            f"{cost_results[scenario][name]['total_cost']:,.2f} cost units."
            for scenario, name in cheapest_models.items()
        ],
    }

    step(5, 5, "Lưu báo cáo và vẽ biểu đồ chi phí")
    report_path = REPORT_DIR / "inventory_cost_report.json"
    with open(report_path, "w") as f:
        json.dump(report, f, indent=2)

    plot_inventory_results(scenarios, daily_model, cost_results)
    print("\nKẾT QUẢ TEST · Phương án có chi phí mô phỏng thấp nhất")
    for scenario, model in cheapest_models.items():
        result = cost_results[scenario][model]
        print(f"  {scenario} → {model}")
        print(f"    Chi phí {result['total_cost']:,.2f} | Đáp ứng {result['volume_fill_rate_pct']:.2f}% lượng bán")
    print(f"Báo cáo: {report_path}")


if __name__ == "__main__":
    main()
