"""Khai phá luật đồng mua bằng Apriori và gắn cờ bất thường theo ngày."""

from __future__ import annotations

import json
from pathlib import Path
from itertools import combinations

import pandas as pd
import numpy as np
import matplotlib.pyplot as plt
from sklearn.ensemble import IsolationForest

from preprocess import is_merchandise_code

ROOT = Path(__file__).resolve().parent
CLEAN = ROOT / "data/processed/transactions_clean.parquet"
DAILY = ROOT / "data/processed/product_daily_demand.parquet"
OUT = ROOT / "reports"


def apriori_rules(
    transactions: pd.DataFrame,
    min_support: float = 0.01,
    min_confidence: float = 0.20,
    max_len: int = 3,
):
    """Tìm tập mặt hàng phổ biến rồi sinh luật có đủ support và confidence."""
    # Mỗi hóa đơn là một giỏ. set giúp mỗi mã chỉ được đếm một lần trong giỏ.
    baskets = [
        set(g["StockCode"].astype(str))
        for _, g in transactions.groupby("InvoiceNo", sort=False)
    ]
    invoice_count = len(baskets)
    if not invoice_count:
        return []
    # Support là tỷ lệ giỏ chứa tập mặt hàng đang xét.
    support = {}
    single_item_counts = {}
    for basket in baskets:
        for item in basket:
            single_item_counts[item] = single_item_counts.get(item, 0) + 1
    frequent_itemsets = {
        frozenset([item]): count / invoice_count
        for item, count in single_item_counts.items()
        if count / invoice_count >= min_support
    }
    support.update(frequent_itemsets)
    # Ghép các tập phổ biến nhỏ để tạo ứng viên lớn hơn.
    # Tính chất Apriori yêu cầu mọi tập con đều đạt support tối thiểu.
    itemset_size = 2
    while frequent_itemsets and itemset_size <= max_len:
        previous_itemsets = list(frequent_itemsets)
        candidates = set()
        for left_itemset, right_itemset in combinations(previous_itemsets, 2):
            union = left_itemset | right_itemset
            if len(union) == itemset_size and all(
                frozenset(subset) in support
                for subset in combinations(union, itemset_size - 1)
            ):
                candidates.add(union)
        counts = {itemset: 0 for itemset in candidates}
        # Đếm cặp ngay trong từng giỏ, chỉ giữ mã phổ biến để giảm số tổ hợp.
        # Nhánh bên dưới cũng hỗ trợ tập từ ba mặt hàng khi max_len tăng.
        if itemset_size == 2:
            frequent_items = {next(iter(item)) for item in frequent_itemsets}
            for basket in baskets:
                present = sorted(basket & frequent_items)
                for pair in combinations(present, 2):
                    candidate = frozenset(pair)
                    if candidate in counts:
                        counts[candidate] += 1
        else:
            for basket in baskets:
                present = sorted(basket)
                for group in combinations(present, itemset_size):
                    candidate = frozenset(group)
                    if candidate in counts:
                        counts[candidate] += 1
        frequent_itemsets = {
            itemset: count / invoice_count
            for itemset, count in counts.items()
            if count / invoice_count >= min_support
        }
        support.update(frequent_itemsets)
        itemset_size += 1
    # Với luật A → B, confidence = support(A ∪ B) / support(A).
    # Lift = confidence / support(B), so mức đồng mua với tỷ lệ nền của B.
    rules = []
    for itemset, itemset_support in support.items():
        if len(itemset) < 2:
            continue
        for size in range(1, len(itemset)):
            for left_tuple in combinations(itemset, size):
                left = frozenset(left_tuple)
                right = itemset - left
                confidence = itemset_support / support.get(left, 0)
                if confidence >= min_confidence:
                    consequent_support = support.get(right, 0)
                    rules.append(
                        {
                            "antecedent": sorted(left),
                            "consequent": sorted(right),
                            "support": round(itemset_support, 6),
                            "confidence": round(confidence, 6),
                            "lift": round(confidence / consequent_support, 4)
                            if consequent_support
                            else None,
                        }
                    )
    # Xếp theo lift, confidence, support giảm dần rồi theo mã để ổn định thứ tự.
    return sorted(
        rules,
        key=lambda r: (
            -(r["lift"] or 0),
            -r["confidence"],
            -r["support"],
            r["antecedent"],
            r["consequent"],
        ),
    )


def detect_anomalies(clean: pd.DataFrame):
    """Gắn cờ ở cấp tổng ngày và sản phẩm, trả bảng ngày kèm kết quả trong attrs."""
    transactions = clean.copy()
    transactions["Date"] = pd.to_datetime(transactions["Date"])
    daily = (
        transactions.groupby("Date")
        .agg(
            TotalQuantity=("Quantity", "sum"),
            TotalRevenue=("Revenue", "sum"),
            InvoiceCount=("InvoiceNo", "nunique"),
        )
        .reset_index()
    )
    daily = daily.sort_values("Date")
    # Dùng tối đa 28 ngày có giao dịch trước đó, cần ít nhất 7 quan sát.
    # shift(1) đưa mốc so sánh về quá khứ, tránh dùng chính ngày đang xét.
    daily["QuantityRollingMedian28"] = (
        daily["TotalQuantity"].rolling(28, min_periods=7).median().shift(1)
    )
    daily["RevenueRollingMedian28"] = (
        daily["TotalRevenue"].rolling(28, min_periods=7).median().shift(1)
    )
    # Gắn cờ khi lượng bán hoặc doanh thu ≥ 3 lần hay ≤ 0,33 lần trung vị.
    for value_column, baseline_column, flag_column in [
        ("TotalQuantity", "QuantityRollingMedian28", "QuantityAnomaly"),
        ("TotalRevenue", "RevenueRollingMedian28", "RevenueAnomaly"),
    ]:
        ratio = daily[value_column] / daily[baseline_column].replace(0, np.nan)
        daily[flag_column] = ((ratio >= 3.0) | (ratio <= 0.33)).fillna(False)
    # log1p giảm chênh lệch thang đo của các tín hiệu tổng hợp.
    # Isolation Forest học trên toàn kỳ để khám phá bất thường trong lịch sử.
    # contamination=0.02 đặt tỷ lệ bất thường kỳ vọng khoảng 2%.
    anomaly_features = np.log1p(
        daily[["TotalQuantity", "TotalRevenue", "InvoiceCount"]].clip(lower=0)
    )
    labels = IsolationForest(contamination=0.02, random_state=42).fit_predict(
        anomaly_features
    )
    daily["IsolationForestAnomaly"] = labels == -1
    # Ở cấp sản phẩm, xét giao dịch hàng hóa và lưu cờ để truy vết.
    product = transactions[is_merchandise_code(transactions["StockCode"])]
    product_daily = product.groupby(["StockCode", "Date"], as_index=False).agg(
        DailyDemand=("Quantity", "sum")
    )

    # Với mỗi mã, xét tối đa 90 quan sát có bán trước đó, tối thiểu 12.
    # Ngưỡng trên Tukey là Q3 + 1,5 × IQR, với IQR = Q3 − Q1.
    def _robust_positive_flags(demand_series):
        positive = demand_series[demand_series > 0]
        first_quartile = positive.shift(1).rolling(90, min_periods=12).quantile(0.25)
        third_quartile = positive.shift(1).rolling(90, min_periods=12).quantile(0.75)
        interquartile_range = third_quartile - first_quartile
        flags = (positive > third_quartile + 1.5 * interquartile_range).reindex(
            demand_series.index, fill_value=False
        )
        return flags.astype(bool)

    product_daily["DemandAnomaly"] = (
        product_daily.groupby("StockCode")["DailyDemand"]
        .transform(_robust_positive_flags)
        .fillna(False)
    )
    product_daily["AnomalyMethod"] = (
        "positive demand; trailing 90 positive-sale observations; upper Tukey fence Q3+1.5*IQR; minimum 12 prior positive observations"
    )
    product_daily.to_parquet(OUT / "product_demand_anomalies.parquet", index=False)
    daily.attrs["product_demand_anomalies"] = int(product_daily.DemandAnomaly.sum())
    daily.attrs["product_demand_anomaly_frame"] = product_daily
    return daily


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    transactions = pd.read_parquet(CLEAN)
    # Loại hóa đơn hủy, giữ tất cả quốc gia còn lại.
    # Apriori dùng riêng hàng hóa, còn bất thường cấp ngày dùng giao dịch sạch.
    transactions = transactions[
        ~transactions["InvoiceNo"].astype(str).str.startswith("C")
    ]
    merchandise_transactions = transactions[
        is_merchandise_code(transactions["StockCode"])
    ]
    # Lần chạy chính lấy support ≥ 0,5%, confidence ≥ 15%, tối đa hai mã/tập.
    rules = apriori_rules(
        merchandise_transactions, min_support=0.005, min_confidence=0.15, max_len=2
    )
    rules_df = pd.DataFrame(
        rules, columns=["antecedent", "consequent", "support", "confidence", "lift"]
    )
    rules_df.to_csv(OUT / "association_rules.csv", index=False, encoding="utf-8-sig")
    # Bảng CSV giữ mọi luật đạt ngưỡng. Các ví dụ nổi bật cần support ≥ 1%.
    # Tạo ba danh sách để đọc luật theo lift, confidence và support.
    interpretable_rules = [
        r for r in rules if r["support"] >= 0.01 and r["lift"] is not None
    ]
    top_lift = sorted(interpretable_rules, key=lambda r: r["lift"], reverse=True)[:10]
    top_confidence = sorted(
        interpretable_rules, key=lambda r: r["confidence"], reverse=True
    )[:10]
    top_support = sorted(interpretable_rules, key=lambda r: r["support"], reverse=True)[
        :10
    ]
    report = {
        "method": "Apriori",
        "invoice_count": int(merchandise_transactions["InvoiceNo"].nunique()),
        "min_support": 0.005,
        "min_confidence": 0.15,
        "max_itemset_length": 2,
        "candidate_scope": "product-coded StockCode values in all retained transactions",
        "rules": rules,
        "rule_count": len(rules),
        "interpretable_rule_count_support_at_least_1pct": len(interpretable_rules),
        "top_by_lift": top_lift,
        "top_by_confidence": top_confidence,
        "top_by_support": top_support,
        "notes": [
            "Full rules are also exported to association_rules.csv.",
            "For narrative interpretation, rules below 1% support are excluded from the ranked examples.",
            "Association does not establish causation.",
        ],
    }
    (OUT / "association_rules.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    anomalies = detect_anomalies(transactions)
    anomalies.to_csv(OUT / "daily_anomalies.csv", index=False, encoding="utf-8-sig")
    product_flags = anomalies.attrs["product_demand_anomaly_frame"]
    product_anomaly_count = int(product_flags.DemandAnomaly.sum())
    product_positive_count = int((product_flags.DailyDemand > 0).sum())
    # Đã lấy bảng cờ sản phẩm ra, xóa attrs trước khi xếp hạng bằng pandas.
    anomalies.attrs = {}
    report = {
        "days": len(anomalies),
        "aggregate_scope": "all clean transactions",
        "product_scope": "merchandise transactions only",
        "quantity_rule_anomalies": int(anomalies["QuantityAnomaly"].sum()),
        "revenue_rule_anomalies": int(anomalies["RevenueAnomaly"].sum()),
        "isolation_forest_anomalies": int(anomalies["IsolationForestAnomaly"].sum()),
        "product_demand_anomalies": product_anomaly_count,
        "product_demand_positive_rows": product_positive_count,
        "product_demand_anomaly_pct_of_positive_days": round(
            float(product_anomaly_count / max(1, product_positive_count) * 100), 3
        ),
        "top_quantity_days": anomalies.nlargest(10, "TotalQuantity")[
            ["Date", "TotalQuantity", "TotalRevenue"]
        ]
        .assign(Date=lambda d: d.Date.dt.strftime("%Y-%m-%d"))
        .to_dict("records"),
        "threshold": "Aggregate series: trailing 28 observed transaction days, shifted by one observation; ratio >=3 or <=0.33. Product series: only positive demand can be flagged, trailing 90 positive-sale observations, upper fence Q3+1.5*IQR, at least 12 prior positive observations. IsolationForest contamination=2% is exploratory.",
    }
    (OUT / "anomaly_report.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    # Xuất biểu đồ luật đồng mua và các điểm bất thường trên chuỗi thời gian.
    figure_dir = OUT / "figures"
    figure_dir.mkdir(exist_ok=True)
    fig, ax = plt.subplots(figsize=(7, 4))
    if rules_df.empty:
        ax.text(
            0.5,
            0.5,
            "No rules reached the thresholds",
            ha="center",
            transform=ax.transAxes,
        )
    else:
        ax.scatter(rules_df["support"], rules_df["lift"], s=6, alpha=0.3)
    ax.set(xlabel="Support", ylabel="Lift", title="Association rules")
    fig.tight_layout()
    fig.savefig(figure_dir / "association_rules_support_lift.png", dpi=160)
    plt.close(fig)
    fig, ax = plt.subplots(figsize=(12, 4))
    ax.plot(anomalies["Date"], anomalies["TotalQuantity"], linewidth=0.8)
    flagged = anomalies[anomalies["QuantityAnomaly"]]
    ax.scatter(flagged["Date"], flagged["TotalQuantity"], color="crimson", s=15)
    ax.set(xlabel="Date", ylabel="Quantity", title="Daily quantity anomaly flags")
    fig.tight_layout()
    fig.savefig(figure_dir / "daily_quantity_anomalies.png", dpi=160)
    plt.close(fig)
    fig, ax = plt.subplots(figsize=(12, 4))
    ax.plot(anomalies["Date"], anomalies["TotalRevenue"], linewidth=0.8)
    flagged = anomalies[anomalies["RevenueAnomaly"]]
    ax.scatter(flagged["Date"], flagged["TotalRevenue"], color="crimson", s=15)
    ax.set(xlabel="Date", ylabel="Revenue", title="Daily revenue anomaly flags")
    fig.tight_layout()
    fig.savefig(figure_dir / "daily_revenue_anomalies.png", dpi=160)
    plt.close(fig)
    print(
        json.dumps(
            {"rules": len(rules), "anomaly_days": report["isolation_forest_anomalies"]},
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
