"""Huấn luyện, so sánh và chọn mô hình dự báo lượng bán theo tập thời gian."""

from __future__ import annotations
import json
from pathlib import Path
from forecast_console import show_scores, step
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
from sklearn.compose import ColumnTransformer
from sklearn.impute import SimpleImputer
from sklearn.pipeline import Pipeline, make_pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler
from sklearn.linear_model import LinearRegression
from sklearn.ensemble import RandomForestRegressor, HistGradientBoostingRegressor
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score
from sklearn.base import clone
from prediction_artifacts import prediction_artifact

ROOT = Path(__file__).resolve().parent
DATA = ROOT / "data/model"
REPORT = ROOT / "reports"
PRED = DATA / "predictions"
TARGET = "DailyDemand"
# Đổi thành [0.60] để thử một ngưỡng cố định 60%.
SALE_THRESHOLDS = np.arange(0.10, 0.91, 0.05)
MAX_TRAIN_ROWS = 250_000
# Loại biến đích, biến cùng ngày và thống kê có thể mang thông tin tương lai.
DROP = {
    TARGET,
    "Date",
    "StockCode",
    "UnitPrice",
    "InvoiceCount",
    "DailyDemand_Log",
    "DailyDemand_Sqrt",
    "DailyDemand_Category",
    "DailyDemand_Class",
    "DailyDemand_IsHigh",
    "IsOutlierDemand",
    "ProductClusterName",
    "TotalActiveDays",
    "TotalQuantitySold",
    "AvgUnitPrice",
    "ProductCluster",
}


def train_two_stage(train, features, transformer):
    """Tầng một học khả năng có bán. Tầng hai học số lượng từ các ngày có bán."""
    from sklearn.ensemble import HistGradientBoostingClassifier

    # Mỗi mô hình có bộ tiền xử lý riêng, fit trên dữ liệu huấn luyện tương ứng.
    hurdle_classifier = make_pipeline(
        clone(transformer),
        HistGradientBoostingClassifier(
            max_iter=180, max_leaf_nodes=31, l2_regularization=2.0, random_state=42
        ),
    )
    hurdle_regressor = make_pipeline(
        clone(transformer),
        HistGradientBoostingRegressor(
            loss="absolute_error",
            max_iter=250,
            max_leaf_nodes=31,
            l2_regularization=2.0,
            random_state=42,
        ),
    )
    hurdle_classifier.fit(train[features], (train[TARGET] > 0).astype("int8"))
    # Tầng hồi quy chỉ học lượng bán từ những dòng thực sự có bán.
    positive_train = train[train[TARGET] > 0]
    hurdle_regressor.fit(positive_train[features], positive_train[TARGET])
    return hurdle_classifier, hurdle_regressor


def score_two_stage(classifier, regressor, validation, features):
    """Thử ngưỡng trên validation và giữ ngưỡng có MAE thấp nhất."""
    sale_probability = classifier.predict_proba(validation[features])[:, 1]
    positive_quantity = np.maximum(0, regressor.predict(validation[features]))
    actual = validation[TARGET]
    threshold_scores = []
    # Dưới ngưỡng thì dự báo 0, đạt ngưỡng thì dùng lượng bán dương dự báo.
    for threshold in SALE_THRESHOLDS:
        prediction = (sale_probability >= threshold) * positive_quantity
        threshold_scores.append(
            {
                "threshold": round(float(threshold), 2),
                "metrics": metrics(actual, prediction),
            }
        )
    # Chọn ngưỡng theo MAE validation để giữ tập test cho đánh giá cuối.
    best_trial = min(threshold_scores, key=lambda trial: trial["metrics"]["MAE"])
    best_threshold = best_trial["threshold"]
    prediction = (sale_probability >= best_threshold) * positive_quantity
    result = {
        "model": "TwoStageDemand",
        "validation": metrics(actual, prediction),
        "sale_probability_threshold": best_threshold,
        "probabilistic_expected_demand_validation": metrics(
            actual, sale_probability * positive_quantity
        ),
    }
    return result, threshold_scores


def save_predictions(test, test_pred, best):
    """Lưu dự báo theo mã và ngày, sau đó vẽ tổng lượng bán theo ngày."""
    out = test[["StockCode", "Date", TARGET]].copy()
    out["PredictedDemand"] = test_pred
    prediction_path = PRED / "test_predictions.parquet"
    out.to_parquet(prediction_path, index=False)
    out.head(2000).to_csv(
        PRED / "test_predictions_sample.csv", index=False, encoding="utf-8-sig"
    )
    # Cộng mọi mã theo ngày để biểu đồ đọc được trên toàn tập test.
    plot_daily = out.groupby("Date")[[TARGET, "PredictedDemand"]].sum()
    fig, ax = plt.subplots(figsize=(12, 5))
    plot_daily.plot(ax=ax)
    ax.set(title=f"Daily demand: actual vs {best}", ylabel="Quantity", xlabel="Date")
    fig.tight_layout()
    fig.savefig(REPORT / "figures/demand_forecast_test.png", dpi=160)
    plt.close(fig)
    return prediction_path


def regression_candidates():
    """Các mô hình một tầng để so sánh với dự báo hai tầng."""
    from xgboost import XGBRegressor

    estimators = {
        "LinearRegression": LinearRegression(),
        "RandomForest": RandomForestRegressor(
            n_estimators=120,
            min_samples_leaf=3,
            max_features=0.8,
            n_jobs=-1,
            random_state=42,
        ),
        "HistGradientBoosting": HistGradientBoostingRegressor(
            loss="absolute_error",
            max_iter=250,
            max_leaf_nodes=31,
            l2_regularization=2.0,
            random_state=42,
        ),
    }
    estimators["XGBoost"] = XGBRegressor(
        n_estimators=250,
        max_depth=7,
        learning_rate=0.05,
        subsample=0.8,
        colsample_bytree=0.8,
        objective="reg:squarederror",
        n_jobs=-1,
        random_state=42,
    )
    return estimators


def main():
    print("DỰ BÁO LƯỢNG BÁN THEO NGÀY", flush=True)
    REPORT.mkdir(exist_ok=True)
    PRED.mkdir(parents=True, exist_ok=True)
    step(1, 4, "Đọc ba tập dữ liệu và chuẩn bị biến đầu vào")
    train = pd.read_parquet(DATA / "train.parquet")
    val = pd.read_parquet(DATA / "val.parquet")
    test = pd.read_parquet(DATA / "test.parquet")
    # Cần Lag_1. Lấy mẫu tối đa MAX_TRAIN_ROWS với seed cố định để tái lập.
    train = train.dropna(subset=["Lag_1"]).copy()
    sampled = False
    if len(train) > MAX_TRAIN_ROWS:
        train = train.sample(n=MAX_TRAIN_ROWS, random_state=42).sort_index()
        sampled = True
    # Chỉ lấy đặc trưng được phép và cùng có trong cả ba tập.
    features = [
        c
        for c in train.columns
        if c not in DROP and c in val.columns and (c in test.columns)
    ]
    cat = [c for c in ["ProductCluster"] if c in features]
    numeric = [c for c in features if c not in cat]
    # Biến số được điền trung vị rồi chuẩn hóa.
    # Biến phân loại được điền giá trị phổ biến rồi mã hóa one-hot.
    # ProductCluster đang thuộc DROP nên nhánh phân loại có thể rỗng.
    transformer = ColumnTransformer(
        [
            (
                "num",
                make_pipeline(SimpleImputer(strategy="median"), StandardScaler()),
                numeric,
            ),
            (
                "cat",
                make_pipeline(
                    SimpleImputer(strategy="most_frequent"),
                    OneHotEncoder(handle_unknown="ignore"),
                ),
                cat,
            ),
        ],
        remainder="drop",
    )

    step(2, 4, "Huấn luyện và so sánh mô hình trên validation")
    print("    Đang học TwoStageDemand", flush=True)
    classifier, regressor = train_two_stage(train, features, transformer)
    result, threshold_scores = score_two_stage(classifier, regressor, val, features)
    best_threshold = result["sale_probability_threshold"]
    results = [result]
    # Chỉ lưu mô hình một tầng ở đây; hai tầng dùng classifier và regressor riêng.
    fitted: dict[str, Pipeline] = {}
    print(f"    Ngưỡng có bán của TwoStageDemand: {best_threshold:.0%}")

    # Chấm các mô hình hồi quy trực tiếp trên cùng tập validation.
    for name, estimator in regression_candidates().items():
        print(f"    Đang học {name}", flush=True)
        model = make_pipeline(clone(transformer), estimator)
        model.fit(train[features], train[TARGET])
        fitted[name] = model
        pred = np.maximum(0, model.predict(val[features]))
        results.append({"model": name, "validation": metrics(val[TARGET], pred)})
    show_scores(
        "Điểm validation · Chọn MAE thấp nhất",
        {row["model"]: row["validation"] for row in results},
    )
    # Chọn mô hình theo MAE validation, sau đó đánh giá trên test.
    best = min(results, key=lambda x: x["validation"]["MAE"])["model"]
    step(3, 4, f"Đánh giá {best} trên tập test")
    if best == "TwoStageDemand":
        test_pred = (
            classifier.predict_proba(test[features])[:, 1] >= best_threshold
        ) * np.maximum(0, regressor.predict(test[features]))
    else:
        test_pred = np.maximum(0, fitted[best].predict(test[features]))
    test_result = metrics(test[TARGET], test_pred)
    step(4, 4, "Lưu dự báo, biểu đồ và báo cáo")
    prediction_path = save_predictions(test, test_pred, best)
    # Hai mốc đối chứng là lượng bán ngày trước (Lag_1) và luôn dự báo 0.
    baseline = np.maximum(0, test["Lag_1"].fillna(0).to_numpy())
    baseline_val = np.maximum(0, val["Lag_1"].fillna(0).to_numpy())
    zero_val = metrics(val[TARGET], np.zeros(len(val)))
    zero_test = metrics(test[TARGET], np.zeros(len(test)))
    report = {
        "target": TARGET,
        "feature_count": len(features),
        "features": features,
        "train_rows_used": len(train),
        "train_sampled": sampled,
        "validation_rows": len(val),
        "test_rows": len(test),
        "validation_metrics": results,
        "selected_model": best,
        "sale_probability_threshold": best_threshold
        if best == "TwoStageDemand"
        else None,
        "threshold_search_validation": threshold_scores
        if best == "TwoStageDemand"
        else [],
        "test_metrics": test_result,
        "zero_baseline_validation_metrics": zero_val,
        "zero_baseline_test_metrics": zero_test,
        "lag1_baseline_validation_metrics": metrics(val[TARGET], baseline_val),
        "lag1_baseline_test_metrics": metrics(test[TARGET], baseline),
        "metrics_definition": {
            "MAE": "mean absolute error",
            "RMSE": "root mean squared error",
            "WAPE": "sum absolute error / sum actual",
            "R2": "coefficient of determination",
        },
        "notes": [
            "Target-derived transformations, contemporaneous price and invoice count, full-training product aggregates, cluster labels, and outlier flags are excluded from predictors.",
            "TwoStageDemand predicts sale probability and positive demand separately, then applies a validation-selected probability threshold.",
            "Validation selects the model; test is evaluated once after selection.",
            "Negative direct demand forecasts are clipped to zero.",
            "WAPE above 1 means aggregate absolute error is larger than aggregate actual demand.",
        ],
    }
    # Dấu vân tay giúp các bước sau phát hiện dự báo cũ ghép với dữ liệu mới.
    report["prediction_artifact"] = prediction_artifact(prediction_path, DATA)
    (REPORT / "modeling_report.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    show_scores(
        f"KẾT QUẢ TEST · Mô hình đã chọn: {best}",
        {
            best: test_result,
            "Luôn đoán 0": zero_test,
            "Lượng bán hôm qua": report["lag1_baseline_test_metrics"],
        },
    )
    print(f"Báo cáo: {REPORT / 'modeling_report.json'}")


def metrics(actual, pred):
    """Tính MAE, RMSE, WAPE và R² từ lượng bán thật và lượng bán dự báo."""
    actual = np.asarray(actual, dtype=float)
    pred = np.asarray(pred, dtype=float)
    # WAPE = tổng sai số tuyệt đối / tổng trị tuyệt đối lượng bán thật.
    # Tổng thực tế bằng 0 thì WAPE được ghi là None.
    denom = np.abs(actual).sum()
    return {
        "MAE": round(float(mean_absolute_error(actual, pred)), 5),
        "RMSE": round(float(np.sqrt(mean_squared_error(actual, pred))), 5),
        "WAPE": round(float(np.abs(actual - pred).sum() / denom), 5) if denom else None,
        "R2": round(float(r2_score(actual, pred)), 5),
    }


if __name__ == "__main__":
    main()
