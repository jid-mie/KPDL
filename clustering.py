"""Product clustering module using K-Means.

See HUONG_DAN_VAN_DAP.md for the product clustering methodology and results.

Features aggregated per product strictly on training set (Date <= TRAIN_END):
  1. AvgDailyDemand: Trung bình số lượng bán trong ngày
  2. ActiveDays:     Tần suất giao dịch (số ngày phát sinh giao dịch)
  3. AvgUnitPrice:   Mức giá trung bình của sản phẩm
  4. DemandStd:      Độ biến động số lượng bán

Evaluation:
  - Elbow method (Inertia / WCSS) for k = 2..8
  - Silhouette score for k = 2..8

Outputs:
  - data/processed/product_clusters.csv
  - reports/clustering_report.json
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
from sklearn.cluster import KMeans
from sklearn.metrics import silhouette_score
from sklearn.preprocessing import StandardScaler
import matplotlib.pyplot as plt

ROOT = Path(__file__).resolve().parent
TRAIN_FILE = ROOT / "data" / "model" / "train.parquet"
OUTPUT_DIR = ROOT / "data" / "processed"
REPORT_DIR = ROOT / "reports"

CLUSTER_NAMES_K3 = {
    0: "Phổ thông (Nhu cầu thấp - vừa)",
    1: "Bán chạy (Nhu cầu trung bình - cao, ổn định)",
    2: "Chủ lực (Nhu cầu đột biến, số lượng lớn)",
}


def build_clustering_features(train_df: pd.DataFrame) -> pd.DataFrame:
    """Gom bốn đặc trưng cho mỗi mã sản phẩm từ dữ liệu train."""
    # Lượng bán trung bình và độ lệch chuẩn tính cả ngày có lượng bán bằng 0.
    # ActiveDays đếm ngày có bán, AvgUnitPrice lấy trung bình giá có ghi nhận.
    product_statistics = (
        train_df.groupby("StockCode")
        .agg(
            AvgDailyDemand=("DailyDemand", "mean"),
            ActiveDays=("DailyDemand", lambda x: int((x > 0).sum())),
            AvgUnitPrice=("UnitPrice", "mean"),
            DemandStd=("DailyDemand", "std"),
        )
        .fillna(0.0)
    )
    return product_statistics


def evaluate_k_range(
    X_scaled: np.ndarray, k_range: range = range(2, 9)
) -> tuple[dict[int, float], dict[int, float]]:
    """Thử số cụm k và tính hai chỉ số để hỗ trợ chọn số cụm."""
    # Inertia là tổng bình phương khoảng cách tới tâm cụm, dùng vẽ Elbow.
    # Silhouette đánh giá độ gắn kết trong cụm và tách biệt giữa các cụm.
    inertias: dict[int, float] = {}
    silhouettes: dict[int, float] = {}

    for k in k_range:
        candidate_model = KMeans(n_clusters=k, random_state=42, n_init=10)
        labels = candidate_model.fit_predict(X_scaled)
        inertias[k] = round(float(candidate_model.inertia_), 2)
        silhouettes[k] = round(float(silhouette_score(X_scaled, labels)), 4)

    return inertias, silhouettes


def fit_product_kmeans(
    prod_features: pd.DataFrame, n_clusters: int = 3
) -> tuple[pd.DataFrame, KMeans, StandardScaler, dict[str, Any]]:
    """Chuẩn hóa, phân cụm sản phẩm và tạo hồ sơ thống kê của từng cụm."""
    feature_columns = ["AvgDailyDemand", "ActiveDays", "AvgUnitPrice", "DemandStd"]
    X = prod_features[feature_columns].values

    # Chuẩn hóa z-score để các đặc trưng khác đơn vị cùng tham gia khoảng cách.
    scaler = StandardScaler()
    X_scaled = scaler.fit_transform(X)

    inertias, silhouettes = evaluate_k_range(X_scaled)

    # random_state cố định seed, n_init=10 thử 10 lần khởi tạo tâm cụm.
    kmeans = KMeans(n_clusters=n_clusters, random_state=42, n_init=10)
    labels = kmeans.fit_predict(X_scaled)

    # Sắp lại nhãn theo lượng bán trung bình tăng dần để dễ diễn giải.
    # Nhãn 0 có mức bán trung bình thấp nhất, nhãn cuối có mức cao nhất.
    # Nhãn này thuộc bảng kết quả, mô hình trả về vẫn dùng nhãn K-Means gốc.
    products_with_raw_labels = prod_features.copy()
    products_with_raw_labels["_raw_cluster"] = labels
    cluster_order = (
        products_with_raw_labels.groupby("_raw_cluster")["AvgDailyDemand"]
        .mean()
        .sort_values()
        .index.tolist()
    )
    label_mapping = {
        original_label: ordered_label
        for ordered_label, original_label in enumerate(cluster_order)
    }
    final_labels = np.array([label_mapping[label] for label in labels], dtype=np.int32)

    result_df = prod_features.copy()
    result_df["ProductCluster"] = final_labels
    result_df["ClusterName"] = [
        CLUSTER_NAMES_K3.get(int(label), f"Cluster {label}") for label in final_labels
    ]

    # Mỗi hồ sơ có số mã, tỷ trọng và mean/std/min/max của bốn đặc trưng.
    cluster_profiles = {}
    for cluster_id in range(n_clusters):
        subset = result_df[result_df["ProductCluster"] == cluster_id]
        cluster_profiles[f"cluster_{cluster_id}"] = {
            "name": CLUSTER_NAMES_K3.get(cluster_id, f"Cluster {cluster_id}"),
            "product_count": int(len(subset)),
            "pct_of_total": round(float(len(subset) / len(result_df) * 100), 2),
            "metrics": {
                feature: {
                    "mean": round(float(subset[feature].mean()), 4),
                    "std": round(float(subset[feature].std()), 4),
                    "min": round(float(subset[feature].min()), 4),
                    "max": round(float(subset[feature].max()), 4),
                }
                for feature in feature_columns
            },
        }

    report = {
        "n_products": int(len(result_df)),
        "feature_columns": feature_columns,
        "selected_k": n_clusters,
        "elbow_inertias": {str(k): v for k, v in inertias.items()},
        "silhouette_scores": {str(k): v for k, v in silhouettes.items()},
        "selected_silhouette": silhouettes.get(n_clusters),
        "cluster_profiles": cluster_profiles,
        "notes": [
            "Features are aggregated strictly on the training partition (Date <= 2010-11-30) to prevent leakage.",
            "Features were standardized using StandardScaler prior to K-Means.",
            "Clusters are ordered monotonically by mean AvgDailyDemand.",
        ],
    }

    return result_df, kmeans, scaler, report


def run_clustering() -> pd.DataFrame:
    """Đọc train, chạy K-Means rồi xuất bảng mã hàng, báo cáo và biểu đồ."""
    if not TRAIN_FILE.exists():
        raise FileNotFoundError(
            f"Training set not found: {TRAIN_FILE}. Run feature_engineering.py first."
        )

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    REPORT_DIR.mkdir(parents=True, exist_ok=True)

    print(f"Loading training data from {TRAIN_FILE.name} …")
    train_df = pd.read_parquet(TRAIN_FILE)

    print("Computing product aggregation features …")
    prod_features = build_clustering_features(train_df)

    print("Evaluating K-Means (Elbow & Silhouette) for k in [2..8] …")
    # Chọn k=3 để diễn giải ba nhóm. Đồ thị vẫn báo điểm của k từ 2 đến 8.
    clustered_df, _, _, report = fit_product_kmeans(prod_features, n_clusters=3)

    out_csv = OUTPUT_DIR / "product_clusters.csv"
    clustered_df.to_csv(out_csv)

    report_path = REPORT_DIR / "clustering_report.json"
    report_path.write_text(
        json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    figure_dir = REPORT_DIR / "figures"
    figure_dir.mkdir(exist_ok=True)
    # So sánh số cụm qua Elbow và Silhouette trên cùng bộ đặc trưng chuẩn hóa.
    cluster_counts = [int(k) for k in report["elbow_inertias"]]
    fig, axes = plt.subplots(1, 2, figsize=(11, 4))
    axes[0].plot(cluster_counts, list(report["elbow_inertias"].values()), marker="o")
    axes[0].set(xlabel="Number of clusters", ylabel="Inertia", title="Elbow")
    axes[1].plot(cluster_counts, list(report["silhouette_scores"].values()), marker="o")
    axes[1].set(
        xlabel="Number of clusters", ylabel="Silhouette score", title="Silhouette"
    )
    fig.tight_layout()
    fig.savefig(str(figure_dir / "cluster_selection.png"), dpi=160)
    plt.close(fig)

    print(f"\nClustering completed successfully!")
    print(f"Saved: {out_csv.relative_to(ROOT)}")
    print(f"Report: {report_path.relative_to(ROOT)}")
    print(
        f"Selected k = {report['selected_k']}, Silhouette = {report['selected_silhouette']:.4f}"
    )
    for c_id, profile in report["cluster_profiles"].items():
        print(
            f"  [{c_id}] {profile['name']}: {profile['product_count']} products ({profile['pct_of_total']}%)"
        )

    return clustered_df


if __name__ == "__main__":
    run_clustering()
