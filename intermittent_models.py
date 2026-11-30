"""Croston, SBA (Syntetos-Boylan Approximation), and TSB (Teunter-Syntetos-Babai)
intermittent demand forecasting models.

Evaluated on the modeling cohort from the chronological splits of Online Retail II.
Outputs:
  - data/model/predictions/intermittent_test_predictions.parquet
  - reports/intermittent_models_report.json
  - reports/intermittent_predictions_sample.csv
  - reports/figures/intermittent_models_comparison.png
"""

from __future__ import annotations

import json
from pathlib import Path
from forecast_console import show_scores, step
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from prediction_artifacts import KEYS, prediction_artifact, read_aligned_predictions

ROOT = Path(__file__).resolve().parent
DATA_MODEL = ROOT / "data" / "model"
PRED_DIR = DATA_MODEL / "predictions"
REPORT_DIR = ROOT / "reports"
FIGURE_DIR = REPORT_DIR / "figures"

TRAIN_END = pd.Timestamp("2010-11-30")
VAL_START = pd.Timestamp("2010-12-01")
VAL_END = pd.Timestamp("2011-02-28")
TEST_START = pd.Timestamp("2011-03-01")


def croston_forecast(series: np.ndarray, alpha: float = 0.1, sba: bool = False) -> np.ndarray:
    """Croston (1972) and Syntetos-Boylan Approximation (SBA, 2001) for intermittent demand.

    When sba=True, applies the bias-correction factor (1 - alpha / 2) proven by
    Syntetos & Boylan (2001) to correct Croston's positive inversion bias E[z/p] != E[z]/E[p].
    """
    n = len(series)
    forecast = np.zeros(n, dtype=np.float64)
    nz_indices = np.where(series > 0)[0]
    if len(nz_indices) == 0:
        return forecast

    bias_factor = (1.0 - alpha / 2.0) if sba else 1.0
    first_nz = nz_indices[0]
    z = float(series[first_nz])
    p = float(first_nz + 1)
    q = bias_factor * (z / p)

    t_prev = first_nz
    for t in range(first_nz + 1, n):
        forecast[t] = q
        y_t = series[t]
        if y_t > 0:
            z = alpha * y_t + (1.0 - alpha) * z
            p = alpha * float(t - t_prev) + (1.0 - alpha) * p
            q = bias_factor * (z / p) if p > 0 else 0.0
            t_prev = t
    return forecast


def tsb_forecast(series: np.ndarray, alpha: float = 0.1, beta: float = 0.1) -> np.ndarray:
    """Teunter-Syntetos-Babai (TSB, 2011) method for intermittent demand.

    Updates demand probability p_t at every time step (including zero-demand periods),
    allowing the forecast to decay toward zero when a product becomes obsolete/inactive.
    """
    n = len(series)
    forecast = np.zeros(n, dtype=np.float64)
    nz_indices = np.where(series > 0)[0]
    if len(nz_indices) == 0:
        return forecast

    first_nz = nz_indices[0]
    z = float(series[first_nz])
    p = 1.0 / float(first_nz + 1)

    for t in range(first_nz + 1, n):
        forecast[t] = p * z
        y_t = series[t]
        if y_t > 0:
            p = beta * 1.0 + (1.0 - beta) * p
            z = alpha * y_t + (1.0 - alpha) * z
        else:
            p = (1.0 - beta) * p
    return forecast


def evaluate_predictions(y_true: np.ndarray, y_pred: np.ndarray) -> dict[str, float]:
    """Calculate MAE, RMSE, WAPE, and R2."""
    mae = float(np.mean(np.abs(y_true - y_pred)))
    rmse = float(np.sqrt(np.mean((y_true - y_pred) ** 2)))
    sum_actual = float(np.sum(y_true))
    wape = float(np.sum(np.abs(y_true - y_pred)) / sum_actual) if sum_actual > 0 else float("nan")
    ss_tot = float(np.sum((y_true - np.mean(y_true)) ** 2))
    ss_res = float(np.sum((y_true - y_pred) ** 2))
    r2 = float(1.0 - ss_res / ss_tot) if ss_tot > 0 else 0.0
    return {
        "MAE": round(mae, 5),
        "RMSE": round(rmse, 5),
        "WAPE": round(wape, 5),
        "R2": round(r2, 5),
    }


def select_croston_alpha(grouped_series, val_slices, actual, alpha_grid, *, sba):
    """Thử từng alpha cho Croston hoặc SBA và giữ WAPE validation thấp nhất."""
    best_alpha = alpha_grid[0]
    best_wape = float("inf")
    for alpha in alpha_grid:
        predictions = []
        for demand, validation_days in zip(grouped_series, val_slices):
            forecast = croston_forecast(demand, alpha=alpha, sba=sba)
            predictions.append(forecast[validation_days])
        score = evaluate_predictions(actual, np.concatenate(predictions))["WAPE"]
        if score < best_wape:
            best_alpha = alpha
            best_wape = score
    return best_alpha, best_wape


def plot_test_scores(report):
    """So sánh sai số trên cùng các cặp sản phẩm và ngày."""
    models = list(report["test_metrics"])
    wapes = [report["test_metrics"][m].get("WAPE", 0) for m in models]
    maes = [report["test_metrics"][m].get("MAE", 0) for m in models]
    rmses = [report["test_metrics"][m].get("RMSE", 0) for m in models]

    fig, axes = plt.subplots(1, 3, figsize=(15, 4.5))
    colors = ["#94a3b8", "#38bdf8", "#60a5fa", "#818cf8", "#34d399"]

    axes[0].bar(models, wapes, color=colors)
    axes[0].set_title("Test WAPE (Lower is Better)")
    axes[0].set_ylabel("WAPE")
    axes[0].axhline(1.0, color="r", linestyle="--", alpha=0.7, label="WAPE = 1.0")
    axes[0].tick_params(axis="x", rotation=20)
    axes[0].legend()

    axes[1].bar(models, maes, color=colors)
    axes[1].set_title("Test MAE (Lower is Better)")
    axes[1].set_ylabel("MAE")
    axes[1].tick_params(axis="x", rotation=20)

    axes[2].bar(models, rmses, color=colors)
    axes[2].set_title("Test RMSE (Lower is Better)")
    axes[2].set_ylabel("RMSE")
    axes[2].tick_params(axis="x", rotation=20)

    plt.tight_layout()
    fig_path = FIGURE_DIR / "intermittent_models_comparison.png"
    plt.savefig(fig_path, dpi=180)
    plt.close()


def main():
    print("DỰ BÁO SẢN PHẨM BÁN NGẮT QUÃNG", flush=True)
    REPORT_DIR.mkdir(exist_ok=True, parents=True)
    FIGURE_DIR.mkdir(exist_ok=True, parents=True)
    PRED_DIR.mkdir(exist_ok=True, parents=True)

    step(1, 3, "Đọc dữ liệu và đối chiếu mã sản phẩm giữa ba tập")
    train_df, val_df, test_df = (
        pd.read_parquet(DATA_MODEL / f"{split}.parquet", columns=KEYS + ["DailyDemand"])
        for split in ("train", "val", "test")
    )

    daily_prediction_path = PRED_DIR / "test_predictions.parquet"
    daily_model = None
    reference_metrics = {}
    if daily_prediction_path.exists():
        _, daily_report = read_aligned_predictions(
            daily_prediction_path, REPORT_DIR / "modeling_report.json", DATA_MODEL,
            test_df, "PredictedDemand", "modeling.py",
        )
        daily_model = daily_report["selected_model"]
        reference_metrics[daily_model] = daily_report["test_metrics"]
        reference_metrics["Lag1_Baseline"] = daily_report["lag1_baseline_test_metrics"]

    test_products = set(test_df["StockCode"].unique())
    if any(set(split["StockCode"]) != test_products for split in (train_df, val_df)):
        raise ValueError("Product cohorts differ across the daily splits. Run feature_engineering.py again.")
    daily_df = (
        pd.concat([train_df, val_df, test_df], ignore_index=True)
        .sort_values(KEYS, kind="stable")
        .reset_index(drop=True)
    )
    if daily_df.duplicated(KEYS).any():
        raise ValueError("Features contain duplicate product/date keys. Run feature_engineering.py again.")

    print(f"    {len(test_products)} mã sản phẩm, {len(daily_df)} dòng sản phẩm–ngày")
    step(2, 3, "Chọn tham số theo WAPE validation")

    alpha_grid = [0.05, 0.10, 0.15, 0.20, 0.30]
    beta_grid = [0.05, 0.10, 0.20, 0.30, 0.40]

    grouped_series = []
    val_slices = []
    test_slices = []

    for _, group in daily_df.groupby("StockCode", sort=False):
        s = group["DailyDemand"].to_numpy(dtype=np.float64)
        g_dates = group["Date"].to_numpy()
        grouped_series.append(s)
        val_slices.append((g_dates >= VAL_START) & (g_dates <= VAL_END))
        test_slices.append(g_dates >= TEST_START)

    y_val_actual = np.concatenate([s[m] for s, m in zip(grouped_series, val_slices)])
    y_test_actual = np.concatenate([s[m] for s, m in zip(grouped_series, test_slices)])

    print("    Đang thử alpha cho Croston", flush=True)
    best_croston_alpha, best_croston_wape = select_croston_alpha(
        grouped_series, val_slices, y_val_actual, alpha_grid, sba=False
    )
    print("    Đang thử alpha cho SBA", flush=True)
    best_sba_alpha, best_sba_wape = select_croston_alpha(
        grouped_series, val_slices, y_val_actual, alpha_grid, sba=True
    )

    print("    Đang thử các cặp alpha và beta cho TSB", flush=True)
    best_tsb_params = (0.10, 0.20)
    best_tsb_wape = float("inf")
    for a in alpha_grid:
        for b in beta_grid:
            val_preds = [tsb_forecast(s, alpha=a, beta=b)[m] for s, m in zip(grouped_series, val_slices)]
            metrics = evaluate_predictions(y_val_actual, np.concatenate(val_preds))
            if metrics["WAPE"] < best_tsb_wape:
                best_tsb_wape = metrics["WAPE"]
                best_tsb_params = (a, b)

    print(f"    Croston · alpha = {best_croston_alpha} (WAPE validation: {best_croston_wape:.2%})")
    print(f"    SBA · alpha = {best_sba_alpha} (WAPE validation: {best_sba_wape:.2%})")
    print(f"    TSB · alpha={best_tsb_params[0]}, beta={best_tsb_params[1]} (WAPE validation: {best_tsb_wape:.2%})")

    step(3, 3, "Chấm dự báo trên test và ghi kết quả")
    y_croston_test = np.concatenate([croston_forecast(s, alpha=best_croston_alpha, sba=False)[m] for s, m in zip(grouped_series, test_slices)])
    y_sba_test = np.concatenate([croston_forecast(s, alpha=best_sba_alpha, sba=True)[m] for s, m in zip(grouped_series, test_slices)])
    y_tsb_test = np.concatenate([tsb_forecast(s, alpha=best_tsb_params[0], beta=best_tsb_params[1])[m] for s, m in zip(grouped_series, test_slices)])

    croston_test_metrics = evaluate_predictions(y_test_actual, y_croston_test)
    sba_test_metrics = evaluate_predictions(y_test_actual, y_sba_test)
    tsb_test_metrics = evaluate_predictions(y_test_actual, y_tsb_test)

    # Save aligned test predictions for downstream inventory cost evaluation
    test_aligned = daily_df.loc[daily_df["Date"] >= TEST_START, ["StockCode", "Date", "DailyDemand"]].copy()
    test_aligned["Croston_Pred"] = y_croston_test
    test_aligned["SBA_Pred"] = y_sba_test
    test_aligned["TSB_Pred"] = y_tsb_test
    if not test_aligned[KEYS + ["DailyDemand"]].reset_index(drop=True).equals(
        test_df.sort_values(KEYS).reset_index(drop=True)
    ):
        raise ValueError("Daily demand does not match the test split. Rerun preprocess.py and feature_engineering.py.")
    prediction_path = PRED_DIR / "intermittent_test_predictions.parquet"
    test_aligned.to_parquet(prediction_path, index=False)

    report = {
        "description": "Croston, SBA, and TSB intermittent demand models benchmark (one-step-ahead rolling update)",
        "evaluation_mode": "one_step_ahead_rolling",
        "daily_reference_model": daily_model,
        "prediction_artifact": prediction_artifact(prediction_path, DATA_MODEL),
        "best_hyperparameters": {
            "croston": {"alpha": best_croston_alpha},
            "sba": {"alpha": best_sba_alpha, "bias_correction": round(1.0 - best_sba_alpha / 2.0, 4)},
            "tsb": {"alpha": best_tsb_params[0], "beta": best_tsb_params[1]},
        },
        "validation_wape": {
            "croston": best_croston_wape,
            "sba": best_sba_wape,
            "tsb": best_tsb_wape,
        },
        "test_metrics": {
            "Croston": croston_test_metrics,
            "SBA": sba_test_metrics,
            "TSB": tsb_test_metrics,
            **reference_metrics,
        },
        "discussion": [
            "Croston (1972) updates demand size and inter-demand interval only when positive sales occur, keeping forecasts flat during zero runs.",
            "SBA (Syntetos-Boylan Approximation, 2001) multiplies Croston by (1 - alpha/2) to correct inversion bias, slightly reducing over-forecasting.",
            f"TSB updates the demand probability each day and achieved test WAPE {tsb_test_metrics['WAPE']:.5f}.",
        ],
    }
    if daily_model is not None:
        report["discussion"].append(
            f"The selected daily model, {daily_model}, achieved test WAPE "
            f"{reference_metrics[daily_model]['WAPE']:.5f} on the same product/date keys."
        )

    report_path = REPORT_DIR / "intermittent_models_report.json"
    with open(report_path, "w") as f:
        json.dump(report, f, indent=2)

    plot_test_scores(report)

    sample_df = test_aligned.head(1000).copy()
    sample_df["Croston_Pred"] = sample_df["Croston_Pred"].round(3)
    sample_df["SBA_Pred"] = sample_df["SBA_Pred"].round(3)
    sample_df["TSB_Pred"] = sample_df["TSB_Pred"].round(3)
    sample_path = REPORT_DIR / "intermittent_predictions_sample.csv"
    sample_df.to_csv(sample_path, index=False)
    show_scores("KẾT QUẢ TEST · So sánh trên cùng sản phẩm và ngày", report["test_metrics"])
    print(f"Báo cáo: {report_path}")


if __name__ == "__main__":
    main()
