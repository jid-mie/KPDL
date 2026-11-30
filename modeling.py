"""Huấn luyện, so sánh và chọn mô hình dự báo lượng bán theo tập thời gian."""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
from sklearn.compose import ColumnTransformer
from sklearn.impute import SimpleImputer
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler
from sklearn.linear_model import LinearRegression
from sklearn.ensemble import RandomForestRegressor, HistGradientBoostingRegressor
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score
from sklearn.base import clone

from prediction_artifacts import prediction_artifact

ROOT = Path(__file__).resolve().parent
DATA = ROOT / "data/model"
REPORT = ROOT / "reports"
PRED = ROOT / "data/model/predictions"
TARGET = "DailyDemand"

# Loại biến đích, biến cùng ngày và thống kê tổng hợp có thể mang thông tin tương lai.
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


def main():
    REPORT.mkdir(exist_ok=True)
    PRED.mkdir(parents=True, exist_ok=True)
    train = pd.read_parquet(DATA / "train.parquet")
    val = pd.read_parquet(DATA / "val.parquet")
    test = pd.read_parquet(DATA / "test.parquet")
    # Cần có Lag_1 để huấn luyện. Lấy mẫu ngẫu nhiên tối đa 250.000 dòng
    # với seed cố định, rồi khôi phục thứ tự chỉ mục để tái lập lần chạy.
    train = train.dropna(subset=["Lag_1"]).copy()
    sampled = False
    if len(train) > 250_000:
        train = train.sample(n=250_000, random_state=42).sort_index()
        sampled = True
    # Chỉ lấy đặc trưng được phép và cùng có trong cả ba tập.
    feature_columns = [
        column
        for column in train.columns
        if column not in DROP and column in val.columns and column in test.columns
    ]
    categorical_features = [
        column for column in ["ProductCluster"] if column in feature_columns
    ]
    numeric_features = [
        column for column in feature_columns if column not in categorical_features
    ]
    # Biến số được điền thiếu bằng trung vị rồi chuẩn hóa.
    # Biến phân loại được điền giá trị phổ biến rồi mã hóa one-hot.
    # ProductCluster hiện nằm trong DROP nên nhánh phân loại có thể rỗng.
    preprocessor = ColumnTransformer(
        [
            (
                "num",
                make_pipeline(SimpleImputer(strategy="median"), StandardScaler()),
                numeric_features,
            ),
            (
                "cat",
                make_pipeline(
                    SimpleImputer(strategy="most_frequent"),
                    OneHotEncoder(handle_unknown="ignore"),
                ),
                categorical_features,
            ),
        ],
        remainder="drop",
    )
    # Các mô hình cùng dùng bộ đặc trưng và cách đánh giá trên validation.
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
        "TwoStageDemand": None,
    }
    # XGBoost được khai báo trong pyproject.toml và được đưa vào so sánh.
    from xgboost import XGBRegressor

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
    results = []
    fitted_models = {}
    # TwoStageDemand có hai tầng. Tầng một ước lượng xác suất có bán.
    # Tầng hai học lượng bán từ các dòng có DailyDemand > 0.
    # clone tạo bộ tiền xử lý riêng cho mỗi mô hình, được fit trên dữ liệu train.
    from sklearn.ensemble import HistGradientBoostingClassifier

    hurdle_classifier = make_pipeline(
        clone(preprocessor),
        HistGradientBoostingClassifier(
            max_iter=180, max_leaf_nodes=31, l2_regularization=2.0, random_state=42
        ),
    )
    hurdle_regressor = make_pipeline(
        clone(preprocessor),
        HistGradientBoostingRegressor(
            loss="absolute_error",
            max_iter=250,
            max_leaf_nodes=31,
            l2_regularization=2.0,
            random_state=42,
        ),
    )
    hurdle_classifier.fit(train[feature_columns], (train[TARGET] > 0).astype("int8"))
    positive_train = train[train[TARGET] > 0]
    hurdle_regressor.fit(positive_train[feature_columns], positive_train[TARGET])
    fitted_models["TwoStageDemand"] = (hurdle_classifier, hurdle_regressor)
    sale_probabilities = hurdle_classifier.predict_proba(val[feature_columns])[:, 1]
    positive_demand_predictions = np.maximum(
        0, hurdle_regressor.predict(val[feature_columns])
    )
    # Thử ngưỡng xác suất từ 0,10 đến 0,90, bước 0,05 trên validation.
    # Dự báo bằng 0 khi xác suất dưới ngưỡng, bằng lượng bán dương khi đạt ngưỡng.
    # Chọn ngưỡng có MAE nhỏ nhất, đồng thời báo cáo phương án p × lượng bán dương.
    threshold_grid = np.arange(0.10, 0.91, 0.05)
    threshold_scores = []
    for threshold in threshold_grid:
        candidate_predictions = (
            sale_probabilities >= threshold
        ) * positive_demand_predictions
        threshold_scores.append(
            {
                "threshold": round(float(threshold), 2),
                "metrics": metrics(val[TARGET], candidate_predictions),
            }
        )
    best_threshold = min(threshold_scores, key=lambda x: x["metrics"]["MAE"])[
        "threshold"
    ]
    hurdle_predictions = (
        sale_probabilities >= best_threshold
    ) * positive_demand_predictions
    results.append(
        {
            "model": "TwoStageDemand",
            "validation": metrics(val[TARGET], hurdle_predictions),
            "sale_probability_threshold": best_threshold,
            "probabilistic_expected_demand_validation": metrics(
                val[TARGET], sale_probabilities * positive_demand_predictions
            ),
        }
    )
    print("TwoStageDemand", results[-1]["validation"])
    # Huấn luyện các mô hình hồi quy trực tiếp và chấm trên cùng tập validation.
    for name, estimator in estimators.items():
        if estimator is None:
            continue
        model = make_pipeline(clone(preprocessor), estimator)
        model.fit(train[feature_columns], train[TARGET])
        fitted_models[name] = model
        pred = np.maximum(0, model.predict(val[feature_columns]))
        results.append({"model": name, "validation": metrics(val[TARGET], pred)})
        print(name, results[-1]["validation"])
    # Chọn mô hình theo MAE validation, sau đó chấm mô hình đã chọn trên test.
    best_model_name = min(results, key=lambda x: x["validation"]["MAE"])["model"]
    if best_model_name == "TwoStageDemand":
        classifier, regressor = fitted_models[best_model_name]
        test_predictions = (
            classifier.predict_proba(test[feature_columns])[:, 1] >= best_threshold
        ) * np.maximum(0, regressor.predict(test[feature_columns]))
    else:
        test_predictions = np.maximum(
            0, fitted_models[best_model_name].predict(test[feature_columns])
        )
    test_result = metrics(test[TARGET], test_predictions)
    # Lưu dự báo theo khóa mã hàng/ngày để các bước tuần và tồn kho dùng lại.
    predictions = test[["StockCode", "Date", TARGET]].copy()
    predictions["PredictedDemand"] = test_predictions
    prediction_path = PRED / "test_predictions.parquet"
    predictions.to_parquet(prediction_path, index=False)
    predictions.head(2000).to_csv(
        PRED / "test_predictions_sample.csv", index=False, encoding="utf-8-sig"
    )
    # Cộng theo ngày để biểu đồ thể hiện tổng lượng thực tế và tổng dự báo.
    daily_predictions = predictions.groupby("Date")[[TARGET, "PredictedDemand"]].sum()
    fig, ax = plt.subplots(figsize=(12, 5))
    daily_predictions.plot(ax=ax)
    ax.set(
        title=f"Daily demand: actual vs {best_model_name}",
        ylabel="Quantity",
        xlabel="Date",
    )
    fig.tight_layout()
    fig.savefig(REPORT / "figures/demand_forecast_test.png", dpi=160)
    plt.close(fig)
    # Hai mốc đối chứng là lượng bán ngày trước (Lag_1) và luôn dự báo 0.
    lag1_test_predictions = np.maximum(0, test["Lag_1"].fillna(0).to_numpy())
    lag1_validation_predictions = np.maximum(0, val["Lag_1"].fillna(0).to_numpy())
    zero_validation_metrics = metrics(val[TARGET], np.zeros(len(val)))
    zero_test_metrics = metrics(test[TARGET], np.zeros(len(test)))
    report = {
        "target": TARGET,
        "feature_count": len(feature_columns),
        "features": feature_columns,
        "train_rows_used": len(train),
        "train_sampled": sampled,
        "validation_rows": len(val),
        "test_rows": len(test),
        "validation_metrics": results,
        "selected_model": best_model_name,
        "sale_probability_threshold": best_threshold
        if best_model_name == "TwoStageDemand"
        else None,
        "threshold_search_validation": threshold_scores
        if best_model_name == "TwoStageDemand"
        else [],
        "test_metrics": test_result,
        "zero_baseline_validation_metrics": zero_validation_metrics,
        "zero_baseline_test_metrics": zero_test_metrics,
        "lag1_baseline_validation_metrics": metrics(
            val[TARGET], lag1_validation_predictions
        ),
        "lag1_baseline_test_metrics": metrics(test[TARGET], lag1_test_predictions),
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
    # Lưu dấu vân tay của dự báo và tập dữ liệu để kiểm tra tính đồng bộ ở bước sau.
    report["prediction_artifact"] = prediction_artifact(prediction_path, DATA)
    (REPORT / "modeling_report.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    print(
        json.dumps(
            {"selected_model": best_model_name, "test_metrics": test_result}, indent=2
        )
    )


def metrics(actual, pred):
    """Tính MAE, RMSE, WAPE và R² từ lượng bán thật và lượng bán dự báo."""
    actual = np.asarray(actual, dtype=float)
    pred = np.asarray(pred, dtype=float)
    # WAPE = tổng sai số tuyệt đối / tổng trị tuyệt đối của lượng bán thật.
    # Tổng thực tế bằng 0 thì WAPE chưa xác định, được lưu thành None.
    actual_total = np.abs(actual).sum()
    return {
        "MAE": round(float(mean_absolute_error(actual, pred)), 5),
        "RMSE": round(float(np.sqrt(mean_squared_error(actual, pred))), 5),
        "WAPE": round(float(np.abs(actual - pred).sum() / actual_total), 5)
        if actual_total
        else None,
        "R2": round(float(r2_score(actual, pred)), 5),
    }


if __name__ == "__main__":
    main()
