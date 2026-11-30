"""Create reproducible descriptive tables and plots for Online Retail II."""

import json
from pathlib import Path

import matplotlib.pyplot as plt
import pandas as pd


ROOT = Path(__file__).resolve().parent
REPORT = ROOT / "reports"
FIG = REPORT / "figures"


def main():
    REPORT.mkdir(exist_ok=True)
    FIG.mkdir(exist_ok=True)

    # Đọc toàn bộ giao dịch sạch, bao gồm các mã phí và dịch vụ được giữ lại.
    transactions = pd.read_parquet(
        ROOT / "data/processed/transactions_clean.parquet"
    )
    transactions["Date"] = pd.to_datetime(transactions["Date"])

    # Tổng hợp theo ngày, tháng và tuần kết thúc vào thứ Hai.
    daily = (
        transactions.groupby("Date")
        .agg(
            Quantity=("Quantity", "sum"),
            Revenue=("Revenue", "sum"),
            Invoices=("InvoiceNo", "nunique"),
        )
        .sort_index()
    )
    monthly = daily.resample("MS").sum()
    weekly = daily.resample("W-MON").sum()

    # Xếp hạng các mã theo tổng doanh thu.
    products = (
        transactions.groupby("StockCode")
        .agg(
            Transactions=("InvoiceNo", "nunique"),
            Quantity=("Quantity", "sum"),
            Revenue=("Revenue", "sum"),
        )
        .sort_values("Revenue", ascending=False)
    )
    top_product_count = int(max(1, round(len(products) * 0.1)))
    top_product_revenue_share = (
        products.head(top_product_count)["Revenue"].sum()
        / products["Revenue"].sum()
    )

    # Phân tích khách hàng trên các giao dịch có mã khách hàng.
    identified_transactions = transactions.dropna(subset=["CustomerID"]).copy()
    customers = (
        identified_transactions.groupby("CustomerID")
        .agg(
            InvoiceCount=("InvoiceNo", "nunique"),
            Quantity=("Quantity", "sum"),
            Revenue=("Revenue", "sum"),
            FirstPurchase=("Date", "min"),
            LastPurchase=("Date", "max"),
        )
        .sort_values("Revenue", ascending=False)
    )

    # Tổng hợp theo quốc gia và tính tỷ trọng doanh thu.
    countries = (
        transactions.groupby("Country")
        .agg(
            Transactions=("InvoiceNo", "nunique"),
            Customers=("CustomerID", "nunique"),
            Quantity=("Quantity", "sum"),
            Revenue=("Revenue", "sum"),
        )
        .sort_values("Revenue", ascending=False)
    )
    countries["RevenueShare"] = (
        countries["Revenue"] / countries["Revenue"].sum()
    )

    quantity_peak_month = pd.Timestamp(str(monthly["Quantity"].idxmax()))
    revenue_peak_month = pd.Timestamp(str(monthly["Revenue"].idxmax()))
    quantity_statistics = transactions["Quantity"].describe(
        percentiles=[0.5, 0.9, 0.95, 0.99]
    )
    unit_price_statistics = transactions["UnitPrice"].describe(
        percentiles=[0.5, 0.9, 0.95, 0.99]
    )
    customer_revenue_quantiles = customers["Revenue"].quantile(
        [0, 0.25, 0.5, 0.75, 0.9, 0.99, 1]
    )

    # Tạo các chỉ số dùng trong báo cáo JSON.
    report = {
        "rows": len(transactions),
        "products": int(transactions["StockCode"].nunique()),
        "customers": int(transactions["CustomerID"].nunique()),
        "countries": int(transactions["Country"].nunique()),
        "date_range": [
            transactions["Date"].min().strftime("%Y-%m-%d"),
            transactions["Date"].max().strftime("%Y-%m-%d"),
        ],
        "quantity_distribution": {
            key: float(value)
            for key, value in quantity_statistics.to_dict().items()
        },
        "unit_price_distribution": {
            key: float(value)
            for key, value in unit_price_statistics.to_dict().items()
        },
        "top_10_products_by_revenue": (
            products.head(10).reset_index().to_dict("records")
        ),
        "top_10pct_products_revenue_share": float(top_product_revenue_share),
        "customer_id_missing_pct": float(
            transactions["CustomerID"].isna().mean()
        ),
        "identified_customer_count": int(len(customers)),
        "customer_revenue_quantiles": {
            key: float(value)
            for key, value in customer_revenue_quantiles.items()
        },
        "top_10_customers_by_revenue": (
            customers.head(10).reset_index().to_dict("records")
        ),
        "country_top_10_by_revenue": (
            countries.head(10).reset_index().to_dict("records")
        ),
        "country_revenue_concentration_top_3": float(
            countries.head(3)["RevenueShare"].sum()
        ),
        "monthly_rows": len(monthly),
        "weekly_rows": len(weekly),
        "monthly_quantity_peak": {
            "period": quantity_peak_month.strftime("%Y-%m"),
            "quantity": int(monthly["Quantity"].max()),
        },
        "monthly_revenue_peak": {
            "period": revenue_peak_month.strftime("%Y-%m"),
            "revenue": float(monthly["Revenue"].max()),
        },
    }

    # Xuất báo cáo và các bảng chi tiết.
    (REPORT / "eda_report.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2, default=str),
        encoding="utf-8",
    )
    monthly.to_csv(REPORT / "monthly_sales.csv", encoding="utf-8-sig")
    weekly.to_csv(REPORT / "weekly_sales.csv", encoding="utf-8-sig")
    products.to_csv(REPORT / "product_summary.csv", encoding="utf-8-sig")
    customers.to_csv(REPORT / "customer_summary.csv", encoding="utf-8-sig")
    countries.to_csv(REPORT / "country_summary.csv", encoding="utf-8-sig")

    # Vẽ lượng bán và doanh thu theo thời gian.
    fig, ax = plt.subplots(figsize=(12, 5))
    monthly["Quantity"].plot(ax=ax)
    ax.set(title="Monthly quantity sold", ylabel="Quantity", xlabel="Month")
    fig.tight_layout()
    fig.savefig(str(FIG / "monthly_quantity.png"), dpi=160)
    plt.close(fig)

    fig, ax = plt.subplots(figsize=(12, 5))
    monthly["Revenue"].plot(ax=ax, color="darkorange")
    ax.set(title="Monthly revenue", ylabel="Revenue", xlabel="Month")
    fig.tight_layout()
    fig.savefig(str(FIG / "monthly_revenue.png"), dpi=160)
    plt.close(fig)

    fig, ax = plt.subplots(figsize=(12, 5))
    weekly["Quantity"].plot(ax=ax, color="seagreen")
    ax.set(title="Weekly quantity sold", ylabel="Quantity", xlabel="Week")
    fig.tight_layout()
    fig.savefig(str(FIG / "weekly_quantity.png"), dpi=160)
    plt.close(fig)

    # Vẽ 10 quốc gia có doanh thu cao nhất.
    fig, ax = plt.subplots(figsize=(12, 6))
    countries.head(10).sort_values("Revenue")["Revenue"].plot.barh(
        ax=ax, color="slateblue"
    )
    ax.set(
        title="Top 10 countries by revenue", xlabel="Revenue", ylabel="Country"
    )
    fig.tight_layout()
    fig.savefig(str(FIG / "country_revenue_top10.png"), dpi=160)
    plt.close(fig)

    # Giới hạn giá trị hiển thị ở P99 để nhìn rõ phân phối khách hàng.
    revenue_cap = float(customers["Revenue"].quantile(0.99))
    fig, ax = plt.subplots(figsize=(12, 5))
    customers["Revenue"].clip(upper=revenue_cap).hist(bins=50, ax=ax)
    ax.set(
        title="Customer revenue distribution (clipped at P99)",
        xlabel="Revenue per identified customer",
        ylabel="Customers",
    )
    fig.tight_layout()
    fig.savefig(str(FIG / "customer_revenue_distribution.png"), dpi=160)
    plt.close(fig)

    summary_keys = [
        "rows",
        "products",
        "customers",
        "countries",
        "top_10pct_products_revenue_share",
    ]
    print(json.dumps({key: report[key] for key in summary_keys}, indent=2))


if __name__ == "__main__":
    main()
