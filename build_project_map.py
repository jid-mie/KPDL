"""Sinh trang project_map.html: sơ đồ trực quan cách vận hành dự án KPDL.

Chỉ dùng thư viện chuẩn. Chạy lại sau mỗi lần cập nhật code/báo cáo:

    python build_project_map.py

Trang nhúng sẵn nội dung các file (code, JSON, CSV xem trước, Markdown) nên chỉ cần
mở project_map.html bằng trình duyệt. Ảnh biểu đồ được tham chiếu theo đường dẫn tương đối.
"""

from __future__ import annotations

import csv
import json
import re
from pathlib import Path

from project_map_docs import build_docs
from project_map_purpose import FIG_NOTES, PURPOSE, ROLES, STATUS, USES

ROOT = Path(__file__).resolve().parent
OUT = ROOT / "project_map.html"
CSV_PREVIEW_ROWS = 120
JSON_MAX_LINES = 600

# ---------------------------------------------------------------------------
# Mô tả các bước pipeline (nội dung lấy từ HUONG_DAN_VAN_DAP.md, lượt chạy 26/11/2026)
# ---------------------------------------------------------------------------
STEPS = [
    {
        "id": "preprocess", "file": "preprocess.py", "order": 1, "col": 1, "group": "core",
        "title": "Tiền xử lý",
        "short": "Làm sạch giao dịch, dựng bảng sản phẩm × ngày",
        "purpose": "Biến file Excel thô thành giao dịch sạch và một bảng nhu cầu đều đặn: mỗi mã hàng có đủ mọi ngày, ngày không bán thì lượng bán = 0.",
        "how": [
            "Đọc 2 sheet của workbook, chuẩn hóa tên cột, mã hàng, mô tả, thời gian.",
            "Loại hóa đơn hủy, số lượng âm, giá ≤ 0, dòng trùng, dòng thiếu trường bắt buộc.",
            "Điền mô tả thiếu bằng mô tả phổ biến nhất của cùng mã; giữ nguyên khách chưa định danh.",
            "Tách nhánh <b>hàng hóa</b> bằng quy tắc chữ số + bảng ngoại lệ (giữ DCGSSBOY/DCGSSGIRL; loại C2, voucher 22016, ADJUST2, TEST…).",
            "Sinh đủ cặp (StockCode, Date): ngày không có giao dịch → DailyDemand = 0, InvoiceCount = 0.",
        ],
        "inputs": ["online_retail_II.xlsx"],
        "outputs": [
            "data/processed/transactions_clean.parquet",
            "data/processed/product_daily_demand.parquet",
            "reports/preprocessing_report.json",
        ],
        "figures": [],
        "metrics": [
            ["Dòng gốc", "1.067.371"], ["Bị loại", "59.458"], ["Giao dịch sạch", "1.007.913"],
            ["Dòng sản phẩm × ngày", "3.488.819"], ["Tỷ lệ ngày bán = 0", "84,81%"],
        ],
        "anchors": ["is_merchandise_code", "load_workbook", "main"],
    },
    {
        "id": "eda", "file": "eda.py", "order": 2, "col": 2, "group": "core",
        "title": "EDA – Khám phá dữ liệu",
        "short": "Thống kê theo thời gian, mã, khách, quốc gia",
        "purpose": "Mô tả bức tranh kinh doanh: doanh thu theo tháng/tuần, mức tập trung doanh thu theo mã, phân bố khách hàng và quốc gia.",
        "how": [
            "Gom giao dịch sạch theo ngày → resample tháng (MS) và tuần (W-MON).",
            "Xếp hạng mã theo doanh thu; tính tỷ trọng của 10% mã đứng đầu.",
            "Thống kê khách đã định danh và 43 quốc gia.",
            "Lưu ý: bảng theo mã dùng <b>toàn bộ</b> giao dịch sạch nên có thể chứa mã phí (vd. M = Manual).",
        ],
        "inputs": ["data/processed/transactions_clean.parquet"],
        "outputs": [
            "reports/eda_report.json", "reports/monthly_sales.csv", "reports/weekly_sales.csv",
            "reports/product_summary.csv", "reports/country_summary.csv",
        ],
        "figures": [
            "reports/figures/monthly_revenue.png", "reports/figures/monthly_quantity.png",
            "reports/figures/weekly_quantity.png", "reports/figures/country_revenue_top10.png",
            "reports/figures/customer_revenue_distribution.png",
        ],
        "metrics": [["Quốc gia", "43"], ["Top 10% mã chiếm", "63,17% doanh thu"], ["Đỉnh doanh thu", "11/2011"]],
        "anchors": ["main"],
    },
    {
        "id": "mining", "file": "mining.py", "order": 5, "col": 2, "group": "core",
        "title": "Apriori & Bất thường",
        "short": "Luật đồng mua + gắn cờ ngày/sản phẩm bất thường",
        "purpose": "Tìm các mặt hàng thường được mua cùng nhau và đánh dấu các ngày/sản phẩm có lượng bán khác thường để xem xét.",
        "how": [
            "<b>Apriori:</b> mỗi hóa đơn hàng hóa là một giỏ (không lặp mã). support ≥ 0,5%, confidence ≥ 15%.",
            "Ví dụ luật 22746 → 22745: support 1,17%, confidence 81,74%, lift 45,95.",
            "<b>Bất thường cấp ngày:</b> so tổng lượng/doanh thu với trung vị tối đa 28 ngày có giao dịch trước đó; cờ khi tỷ lệ ≥ 3 hoặc ≤ 0,33.",
            "<b>Bất thường cấp sản phẩm:</b> ngưỡng Tukey Q3 + 1,5·IQR trên tối đa 90 ngày có bán trước đó.",
            "Isolation Forest dùng bổ sung để phân tích hồi cứu.",
        ],
        "inputs": ["data/processed/transactions_clean.parquet", "data/processed/product_daily_demand.parquet"],
        "outputs": [
            "reports/association_rules.csv", "reports/association_rules.json",
            "reports/daily_anomalies.csv", "reports/anomaly_report.json",
            "reports/product_demand_anomalies.parquet",
        ],
        "figures": [
            "reports/figures/association_rules_support_lift.png",
            "reports/figures/daily_quantity_anomalies.png", "reports/figures/daily_revenue_anomalies.png",
        ],
        "metrics": [
            ["Số giỏ (hóa đơn)", "39.516"], ["Số luật", "5.187"], ["Cờ lượng bán / doanh thu", "30 / 29"],
            ["Cờ cấp sản phẩm", "41.138 / 529.790"],
        ],
        "anchors": ["apriori_rules", "detect_anomalies", "main"],
    },
    {
        "id": "feature_engineering", "file": "feature_engineering.py", "order": 3, "col": 2, "group": "core",
        "title": "Đặc trưng & chia tập",
        "short": "Lag, rolling, giá trễ; chia train/val/test theo thời gian",
        "purpose": "Tạo đặc trưng chỉ dùng dữ liệu quá khứ (≤ t−1) để dự báo ngày t, rồi chia tập theo đúng thứ tự thời gian.",
        "how": [
            "Chỉ dùng train để lọc mã có ≥ 10 ngày bán → giữ 3.268 mã.",
            "Đặc trưng lịch (năm, tháng, thứ, tuần, ngày lễ UK).",
            "Lag_1/7/14/28, RollingMean_7/14/28, RollingSum_7, RollingStd_28, DaysSinceLastSale.",
            "Giá điền xuôi rồi dịch 1 ngày (PriceLag_1, PriceChange); số hóa đơn trễ.",
            "<b>Chống rò rỉ:</b> nhãn cụm và thống kê toàn kỳ train chỉ để mô tả, không đưa vào mô hình.",
        ],
        "inputs": ["data/processed/product_daily_demand.parquet"],
        "outputs": [
            "data/model/train.parquet", "data/model/val.parquet", "data/model/test.parquet",
            "reports/feature_engineering_report.json",
        ],
        "figures": [],
        "metrics": [["Mã được giữ", "3.268"], ["Tổng dòng", "2.415.052"], ["Số đặc trưng", "19"]],
        "anchors": ["filter_low_frequency", "build_history_features", "build_price_features", "main"],
    },
    {
        "id": "clustering", "file": "clustering.py", "order": 4, "col": 3, "group": "core",
        "title": "K-Means phân cụm sản phẩm",
        "short": "3 nhóm nhu cầu trên tập train",
        "purpose": "Phân nhóm sản phẩm theo hành vi bán để mô tả (không dùng làm đặc trưng dự báo).",
        "how": [
            "4 đặc trưng/mã trên train: AvgDailyDemand, ActiveDays, AvgUnitPrice, DemandStd → chuẩn hóa z-score.",
            "Thử k = 2..8, vẽ Elbow (inertia) và Silhouette.",
            "Chọn k = 3 để mô tả 3 nhóm (silhouette 0,5468; k = 2 cao hơn: 0,6224 — có báo cả hai).",
        ],
        "inputs": ["data/model/train.parquet"],
        "outputs": ["data/processed/product_clusters.csv", "reports/clustering_report.json"],
        "figures": ["reports/figures/cluster_selection.png"],
        "metrics": [["k được chọn", "3"], ["Số mã mỗi cụm", "2.545 / 676 / 47"], ["Silhouette", "0,5468"]],
        "anchors": ["build_clustering_features", "evaluate_k_range", "fit_product_kmeans", "run_clustering"],
    },
    {
        "id": "modeling", "file": "modeling.py", "order": 6, "col": 3, "group": "core",
        "title": "Dự báo ngày (bài toán chính)",
        "short": "So 5 mô hình, chọn TwoStageDemand",
        "purpose": "Dự báo lượng bán ngày t cho từng mã. Chọn mô hình theo MAE trên validation, chấm cuối cùng trên test.",
        "how": [
            "Huấn luyện trên 250.000 dòng lấy mẫu cố định từ train.",
            "Ứng viên: LinearRegression, RandomForest, HistGradientBoosting, XGBoost, TwoStageDemand.",
            "<b>TwoStageDemand</b> = phân loại “có bán?” + hồi quy “bán bao nhiêu khi có bán”; ngưỡng xác suất 0,75 chọn trên validation.",
            "So với baseline: luôn dự báo 0 (WAPE = 1) và Lag-1.",
            "Ghi dấu vân tay (sha256) của tệp dự báo + tập chia để các bước sau kiểm tra.",
        ],
        "inputs": ["data/model/train.parquet", "data/model/val.parquet", "data/model/test.parquet"],
        "outputs": [
            "data/model/predictions/test_predictions.parquet",
            "data/model/predictions/test_predictions_sample.csv",
            "reports/modeling_report.json",
        ],
        "figures": ["reports/figures/demand_forecast_test.png"],
        "metrics": [["WAPE test", "0,9005"], ["Luôn dự báo 0", "1,0000"], ["Lag-1", "1,4543"], ["MAE test", "3,244"]],
        "anchors": ["main", "metrics"],
    },
    {
        "id": "weekly_forecasting", "file": "weekly_forecasting.py", "order": 7, "col": 4, "group": "ext",
        "title": "Dự báo tuần (mở rộng)",
        "short": "Gom Thứ Hai–Chủ nhật, chọn TwoStageWeekly",
        "purpose": "Dự báo phát hành đầu tuần cho từng mã. Đối chứng với Lag-1W, trung bình 8 tuần và tổng rolling từ mô hình ngày.",
        "how": [
            "Gom tuần đủ 7 ngày (loại tuần thiếu) trước khi tạo lag; tuần mục tiêu phải nằm trọn trong tập.",
            "Giá chỉ ffill + shift(1), không bfill qua ranh giới tập.",
            "Ứng viên: Ridge, RF, XGBoost, HistGB_L1, TwoStageWeekly; chọn theo WAPE validation.",
        ],
        "inputs": [
            "data/processed/product_daily_demand.parquet", "data/model/test.parquet",
            "data/model/predictions/test_predictions.parquet", "reports/modeling_report.json",
        ],
        "outputs": [
            "reports/weekly_modeling_report.json",
        ],
        "figures": ["reports/figures/weekly_model_comparison.png"],
        "metrics": [["WAPE test", "0,6387"], ["Trung bình 8 tuần", "0,7276"], ["Lag-1W", "0,8563"]],
        "anchors": ["evaluate_metrics", "main"],
    },
    {
        "id": "intermittent_models", "file": "intermittent_models.py", "order": 8, "col": 4, "group": "ext",
        "title": "Nhu cầu gián đoạn (mở rộng)",
        "short": "Croston, SBA, TSB",
        "purpose": "Các mô hình chuyên cho chuỗi nhiều số 0: dự báo từng bước rồi cập nhật sau khi thấy giá trị thật.",
        "how": [
            "Croston: làm mượt lượng bán dương và khoảng cách giữa các lần bán.",
            "SBA: Croston + hệ số hiệu chỉnh chệch.",
            "TSB: cập nhật xác suất có bán mỗi ngày, kể cả ngày bằng 0.",
        ],
        "inputs": [
            "data/model/train.parquet", "data/model/val.parquet", "data/model/test.parquet",
            "data/model/predictions/test_predictions.parquet", "reports/modeling_report.json",
        ],
        "outputs": [
            "data/model/predictions/intermittent_test_predictions.parquet",
            "reports/intermittent_models_report.json", "reports/intermittent_predictions_sample.csv",
        ],
        "figures": ["reports/figures/intermittent_models_comparison.png"],
        "metrics": [["WAPE Croston", "1,5439"], ["WAPE SBA", "1,6123"], ["WAPE TSB", "1,2579"]],
        "anchors": ["croston_forecast", "tsb_forecast", "evaluate_predictions", "main"],
    },
    {
        "id": "inventory_cost", "file": "inventory_cost.py", "order": 9, "col": 5, "group": "ext",
        "title": "Mô phỏng chi phí tồn kho",
        "short": "Newsvendor: chi phí thiếu vs thừa",
        "purpose": "Đổi dự báo thành lượng chuẩn bị q, tính chi phí C<sub>u</sub>·max(0, y−q) + C<sub>o</sub>·max(0, q−y) cho 4 kịch bản chi phí giả định.",
        "how": [
            "So các phương án: Lag-1, TSB, TwoStageDemand, Quantile 0,75/0,90, Hurdle_Newsvendor_Opt.",
            "Hurdle chọn ngưỡng, phân vị, hệ số trên validation cho từng kịch bản.",
            "Thêm thước đo tỷ lệ đáp ứng sản lượng (fill rate) và service level.",
        ],
        "inputs": [
            "data/model/train.parquet", "data/model/val.parquet", "data/model/test.parquet",
            "data/model/predictions/test_predictions.parquet",
            "data/model/predictions/intermittent_test_predictions.parquet",
            "reports/modeling_report.json", "reports/intermittent_models_report.json",
        ],
        "outputs": ["reports/inventory_cost_report.json"],
        "figures": ["reports/figures/inventory_cost_scenarios.png", "reports/figures/service_level_tradeoff.png"],
        "metrics": [["Balanced", "Hurdle · 3,00 triệu"], ["Retail Standard", "Hurdle · 7,57 triệu"],
                    ["Premium", "Quantile 0,90 · 16,45 triệu"], ["High Holding", "Hurdle · 3,17 triệu"]],
        "anchors": ["calculate_inventory_cost", "main"],
    },
]

SOURCE_NODE = {
    "id": "source", "file": "online_retail_II.xlsx", "order": 0, "col": 0, "group": "data",
    "title": "Dữ liệu gốc", "short": "Online Retail II · 2 sheet · 1,07 triệu dòng",
}

EDGES = [
    ("source", "preprocess"),
    ("preprocess", "eda"), ("preprocess", "mining"), ("preprocess", "feature_engineering"),
    ("preprocess", "weekly_forecasting"),
    ("feature_engineering", "clustering"), ("feature_engineering", "modeling"),
    ("feature_engineering", "intermittent_models"), ("feature_engineering", "inventory_cost"),
    ("modeling", "weekly_forecasting"), ("modeling", "intermittent_models"), ("modeling", "inventory_cost"),
    ("intermittent_models", "inventory_cost"),
]

FILE_NOTES = {
    "online_retail_II.xlsx": "Workbook gốc (~45 MB) gồm 2 sheet: Year 2009-2010 và Year 2010-2011. Cột: Invoice, StockCode, Description, Quantity, InvoiceDate, Price, Customer ID, Country. File quá lớn để nhúng — mở bằng Excel.",
    "prediction_artifacts.py": "Module dùng chung: tính sha256 tệp dự báo và các tập chia, rồi kiểm tra khóa (StockCode, Date), độ phủ và lượng bán trước khi ghép dự báo. Được gọi bởi modeling, weekly_forecasting, intermittent_models, inventory_cost.",
    "HUONG_DAN_VAN_DAP.md": "Cẩm nang ôn tập và vấn đáp — nguồn số liệu của trang này.",
}


def rel(p: Path) -> str:
    return p.relative_to(ROOT).as_posix()


def outline(code: str) -> list[dict]:
    items = []
    for i, line in enumerate(code.splitlines(), 1):
        m = re.match(r"^(\s*)(def|class)\s+(\w+)", line)
        if m:
            items.append({"name": m.group(3), "line": i, "kind": m.group(2), "nested": bool(m.group(1))})
    return items


def read_text(p: Path) -> str:
    return p.read_text(encoding="utf-8-sig", errors="replace")


def load_file(path: str) -> dict:
    p = ROOT / path
    ext = p.suffix.lower()
    info: dict = {"path": path, "ext": ext.lstrip("."), "exists": p.exists()}
    if path in FILE_NOTES:
        info["note"] = FILE_NOTES[path]
    if not p.exists():
        return info
    info["size"] = p.stat().st_size
    if ext == ".py":
        code = read_text(p)
        info.update(kind="code", content=code, outline=outline(code))
    elif ext in {".md", ".toml", ".txt"}:
        info.update(kind="markdown" if ext == ".md" else "text", content=read_text(p))
    elif ext == ".json":
        text = read_text(p)
        try:
            text = json.dumps(json.loads(text), ensure_ascii=False, indent=2)
        except json.JSONDecodeError:
            pass
        lines = text.splitlines()
        info.update(kind="json", content="\n".join(lines[:JSON_MAX_LINES]),
                    truncated=len(lines) > JSON_MAX_LINES, total_lines=len(lines))
    elif ext == ".csv":
        with p.open(encoding="utf-8-sig", newline="") as f:
            rows = list(csv.reader(f))
        info.update(kind="csv", header=rows[0] if rows else [],
                    rows=rows[1:CSV_PREVIEW_ROWS + 1], total_rows=max(len(rows) - 1, 0))
    elif ext in {".png", ".jpg", ".svg"}:
        info.update(kind="image")
    else:
        info.update(kind="binary")
    return info


def collect() -> dict:
    paths: set[str] = set()
    for step in STEPS:
        paths.update([step["file"], *step["inputs"], *step["outputs"], *step["figures"]])
    for p in ROOT.rglob("*"):
        if p.is_file() and not any(part.startswith(".") or part == "__pycache__" for part in p.relative_to(ROOT).parts):
            if p.name in {"uv.lock", OUT.name} or p.suffix == ".pyc":
                continue
            paths.add(rel(p))
    docs = build_docs()
    paths.update(docs)
    files = {path: load_file(path) for path in sorted(paths)}
    for path, doc in docs.items():
        files[path]["doc"] = doc
    # Mục đích: mọi output (không tính biểu đồ) phải có mục trong PURPOSE
    for step in STEPS:
        for o in step["outputs"]:
            if o not in PURPOSE:
                print(f"CẢNH BÁO: {o} (sinh bởi {step['file']}) chưa khai báo mục đích trong project_map_purpose.py")
    for path, pur in PURPOSE.items():
        files.setdefault(path, load_file(path))["purpose"] = pur
        for fig in pur.get("figs", []):
            if fig in files:
                files[fig]["figOf"] = path
    for step in STEPS:
        for fig in step["figures"]:
            if fig not in FIG_NOTES:
                print(f"CẢNH BÁO: biểu đồ {fig} chưa có nhận xét trong FIG_NOTES")
    for fig, notes in FIG_NOTES.items():
        if fig in files:
            files[fig]["notes"] = notes
    # Dòng dõi: file nào do bước nào sinh ra / được bước nào đọc
    for step in STEPS:
        for o in step["outputs"] + step["figures"]:
            files[o].setdefault("producedBy", []).append(step["id"])
        for i in step["inputs"]:
            files[i].setdefault("usedBy", []).append(step["id"])
    for path, info in files.items():
        if not info["exists"]:
            prod = info.get("producedBy", [])
            info["note"] = ("File trung gian lớn, không lưu trong git (.gitignore). "
                            "Sẽ xuất hiện sau khi chạy " + ", ".join(f"{s}.py" for s in prod) + ".")
        elif info["ext"] == "parquet":
            info.setdefault("note", "File nhị phân Parquet. Xem bản CSV tương đương cùng thư mục nếu có.")
    return {
        "root": ROOT.as_posix(),
        "steps": STEPS, "source": SOURCE_NODE, "edges": EDGES, "files": files,
        "roles": ROLES, "status": STATUS, "uses": USES,
    }


def main() -> None:
    data = json.dumps(collect(), ensure_ascii=False).replace("</", "<\\/")
    html = TEMPLATE.replace("__DATA__", data)
    OUT.write_text(html, encoding="utf-8")
    print(f"Wrote {rel(OUT)} ({OUT.stat().st_size / 1024:.0f} KB)")


TEMPLATE = r"""<!doctype html>
<html lang="vi">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Bản đồ dự án KPDL</title>
<link rel="stylesheet" id="hl-light" href="https://cdnjs.cloudflare.com/ajax/libs/highlight.js/11.9.0/styles/github.min.css">
<link rel="stylesheet" id="hl-dark" href="https://cdnjs.cloudflare.com/ajax/libs/highlight.js/11.9.0/styles/github-dark.min.css" disabled>
<script src="https://cdnjs.cloudflare.com/ajax/libs/highlight.js/11.9.0/highlight.min.js"></script>
<script src="https://cdnjs.cloudflare.com/ajax/libs/marked/12.0.2/marked.min.js"></script>
<style>
:root{
  --bg:#f6f7f9;--panel:#fff;--ink:#1b1f24;--muted:#5d6670;--line:#dde1e6;--soft:#eef1f4;
  --core:#2f6fdb;--core-bg:#e8f0fd;--ext:#b5651d;--ext-bg:#fbf0e4;--data:#2e8b57;--data-bg:#e6f4ec;
  --accent:#2f6fdb;--warn:#a15c00;--warn-bg:#fff4e0;--bad:#c0392b;--bad-bg:#fdecea;--shadow:0 1px 3px rgba(0,0,0,.06),0 4px 14px rgba(0,0,0,.05);
  --mono:ui-monospace,"Cascadia Code",Consolas,monospace;
}
@media (prefers-color-scheme:dark){:root:not([data-theme="light"]){
  --bg:#111418;--panel:#1a1e24;--ink:#e6e9ed;--muted:#9aa4af;--line:#2c323a;--soft:#222830;
  --core:#7aa7f5;--core-bg:#1c2a42;--ext:#e0a060;--ext-bg:#3a2a18;--data:#6cc895;--data-bg:#173326;
  --accent:#7aa7f5;--warn:#f0b357;--warn-bg:#3a2c14;--bad:#f08070;--bad-bg:#3d1f1c;--shadow:0 1px 3px rgba(0,0,0,.4);
}}
:root[data-theme="dark"]{
  --bg:#111418;--panel:#1a1e24;--ink:#e6e9ed;--muted:#9aa4af;--line:#2c323a;--soft:#222830;
  --core:#7aa7f5;--core-bg:#1c2a42;--ext:#e0a060;--ext-bg:#3a2a18;--data:#6cc895;--data-bg:#173326;
  --accent:#7aa7f5;--warn:#f0b357;--warn-bg:#3a2c14;--bad:#f08070;--bad-bg:#3d1f1c;--shadow:0 1px 3px rgba(0,0,0,.4);
}
*{box-sizing:border-box}
body{margin:0;background:var(--bg);color:var(--ink);font:15px/1.55 "Segoe UI",system-ui,sans-serif}
a{color:var(--accent)}
header.top{position:sticky;top:0;z-index:20;background:var(--panel);border-bottom:1px solid var(--line);
  display:flex;align-items:center;gap:16px;padding:10px 24px;flex-wrap:wrap}
header.top h1{font-size:17px;margin:0;font-weight:650}
nav.tabs{display:flex;gap:4px;flex-wrap:wrap}
nav.tabs a{padding:6px 12px;border-radius:8px;text-decoration:none;color:var(--muted);font-weight:500}
nav.tabs a:hover{background:var(--soft);color:var(--ink)}
.spacer{flex:1}
button.ghost{background:none;border:1px solid var(--line);color:var(--ink);border-radius:8px;padding:5px 10px;cursor:pointer;font:inherit}
main{max-width:1280px;margin:0 auto;padding:24px}
section{margin-bottom:48px;scroll-margin-top:70px}
h2{font-size:22px;margin:0 0 4px}
.lead{color:var(--muted);margin:0 0 18px;max-width:820px}
.card{background:var(--panel);border:1px solid var(--line);border-radius:14px;box-shadow:var(--shadow)}
.kpis{display:grid;grid-template-columns:repeat(auto-fit,minmax(180px,1fr));gap:12px;margin-bottom:18px}
.kpi{padding:14px 16px}
.kpi .v{font-size:24px;font-weight:700;font-variant-numeric:tabular-nums}
.kpi .l{color:var(--muted);font-size:13px}
.story{display:grid;grid-template-columns:repeat(auto-fit,minmax(230px,1fr));gap:12px}
.story .card{padding:16px}
.story .n{display:inline-grid;place-items:center;width:26px;height:26px;border-radius:50%;background:var(--core-bg);color:var(--core);font-weight:700;font-size:13px;margin-right:6px}
.story h3{margin:0 0 6px;font-size:15px;display:flex;align-items:center}
.story p{margin:0;color:var(--muted);font-size:14px}
/* mini SKU grid */
.skugrid{display:grid;grid-template-columns:64px repeat(14,1fr);gap:2px;font:11px var(--mono);margin-top:10px}
.skugrid div{height:20px;display:grid;place-items:center;border-radius:3px;background:var(--soft);color:var(--muted)}
.skugrid .h{background:none}
.skugrid .s{background:var(--core);color:#fff}
.skugrid .t{outline:2px dashed var(--ext);background:var(--ext-bg);color:var(--ext)}
.skugrid .p{background:var(--core-bg);color:var(--core)}
/* timeline */
.timeline{display:flex;height:38px;border-radius:10px;overflow:hidden;margin:10px 0 6px;font-size:13px;font-weight:600}
.timeline div{display:grid;place-items:center;color:#fff}
.tl-legend{display:flex;justify-content:space-between;font-size:12px;color:var(--muted)}
/* pipeline */
.pipe-wrap{position:relative;padding:20px;overflow-x:auto}
.pipe{position:relative;display:grid;grid-template-columns:repeat(6,minmax(150px,1fr));gap:34px;min-width:1050px}
.pipe-col{display:flex;flex-direction:column;justify-content:center;gap:16px}
.col-title{font-size:11px;text-transform:uppercase;letter-spacing:.06em;color:var(--muted);text-align:center;margin-bottom:-6px}
.node{position:relative;z-index:2;background:var(--panel);border:1.5px solid var(--line);border-left:5px solid var(--c);
  border-radius:10px;padding:9px 11px;cursor:pointer;transition:transform .12s,box-shadow .12s}
.node:hover{transform:translateY(-2px);box-shadow:var(--shadow)}
.node.sel{border-color:var(--c);box-shadow:0 0 0 3px color-mix(in srgb,var(--c) 25%,transparent)}
.node.dim{opacity:.35}
.node .fn{font:12px var(--mono);color:var(--c)}
.node .tt{font-weight:650;font-size:14px;line-height:1.25;margin:2px 0}
.node .sh{font-size:12px;color:var(--muted);line-height:1.3}
.node .ord{position:absolute;top:-9px;right:-9px;width:22px;height:22px;border-radius:50%;background:var(--c);color:#fff;
  font-size:12px;font-weight:700;display:grid;place-items:center}
.node.core{--c:var(--core)}.node.ext{--c:var(--ext)}.node.data{--c:var(--data)}
svg.edges{position:absolute;inset:0;width:100%;height:100%;z-index:1;pointer-events:none;overflow:visible}
svg.edges path{fill:none;stroke:var(--line);stroke-width:2}
svg.edges path.hot{stroke:var(--accent);stroke-width:2.6}
.legend{display:flex;gap:16px;flex-wrap:wrap;font-size:13px;color:var(--muted);padding:0 20px 16px}
.legend i{display:inline-block;width:12px;height:12px;border-radius:3px;margin-right:6px;vertical-align:-1px}
/* detail */
.detail{margin-top:16px;padding:20px 22px}
.detail-head{display:flex;gap:12px;align-items:flex-start;flex-wrap:wrap}
.detail-head h3{margin:0;font-size:19px}
.badge{font-size:12px;padding:2px 8px;border-radius:99px;font-weight:600}
.badge.core{background:var(--core-bg);color:var(--core)}.badge.ext{background:var(--ext-bg);color:var(--ext)}
.dgrid{display:grid;grid-template-columns:1.3fr 1fr;gap:22px;margin-top:14px}
.dgrid h4{margin:0 0 8px;font-size:13px;text-transform:uppercase;letter-spacing:.05em;color:var(--muted)}
.dgrid ul{margin:0;padding-left:18px}.dgrid li{margin-bottom:4px}
.io{display:grid;grid-template-columns:1fr auto 1fr;gap:10px;align-items:start;margin-top:18px}
.io .arrow{align-self:center;font-size:22px;color:var(--muted);padding-top:20px}
.chips{display:flex;flex-direction:column;gap:6px}
.chip{display:flex;align-items:center;gap:8px;padding:6px 10px;border:1px solid var(--line);border-radius:8px;cursor:pointer;
  font:12.5px var(--mono);background:var(--panel);text-align:left;color:var(--ink);word-break:break-all}
.chip:hover{border-color:var(--accent);background:var(--soft)}
.chip .ic{flex:none;width:34px;font:600 10px/1 "Segoe UI",sans-serif;text-transform:uppercase;padding:3px 0;border-radius:4px;text-align:center;
  background:var(--soft);color:var(--muted)}
.chip.missing{opacity:.65;border-style:dashed}
.chip .ic.py{background:var(--core-bg);color:var(--core)}.chip .ic.json{background:var(--ext-bg);color:var(--ext)}
.chip .ic.csv,.chip .ic.parquet,.chip .ic.xlsx{background:var(--data-bg);color:var(--data)}
.metrics{display:grid;grid-template-columns:repeat(auto-fit,minmax(140px,1fr));gap:8px}
.metric{background:var(--soft);border-radius:8px;padding:8px 10px}
.metric .v{font-weight:700;font-variant-numeric:tabular-nums}.metric .l{font-size:12px;color:var(--muted)}
.thumbs{display:grid;grid-template-columns:repeat(auto-fill,minmax(180px,1fr));gap:10px;margin-top:16px}
.thumb{cursor:pointer;border:1px solid var(--line);border-radius:8px;overflow:hidden;background:#fff}
.thumb img{width:100%;height:110px;object-fit:contain;display:block}
.thumb span{display:block;padding:4px 8px;font:11px var(--mono);color:#555;background:#f3f3f3;border-top:1px solid #e5e5e5}
.anchors{display:flex;gap:6px;flex-wrap:wrap}
.anchors button{font:12px var(--mono);border:1px solid var(--line);background:var(--soft);color:var(--ink);border-radius:6px;padding:3px 8px;cursor:pointer}
.anchors button:hover{border-color:var(--accent)}
/* results */
.results{display:grid;grid-template-columns:repeat(auto-fit,minmax(360px,1fr));gap:16px}
.results .card{padding:16px 18px}
.results h3{margin:0 0 10px;font-size:16px;display:flex;justify-content:space-between;gap:8px;align-items:baseline}
.results h3 a{font-size:12px;font-weight:500;cursor:pointer}
.bars{display:flex;flex-direction:column;gap:7px}
.bar{display:grid;grid-template-columns:150px 1fr 62px;gap:8px;align-items:center;font-size:13px}
.bar .trk{height:16px;background:var(--soft);border-radius:4px;overflow:hidden;position:relative}
.bar .fill{height:100%;border-radius:4px;background:var(--muted);opacity:.55}
.bar.best .fill{background:var(--core);opacity:1}
.bar .num{text-align:right;font-variant-numeric:tabular-nums;font-weight:600}
.bar .ref{position:absolute;top:-2px;bottom:-2px;width:2px;background:var(--ext)}
.small{font-size:12.5px;color:var(--muted);margin-top:8px}
table.t{border-collapse:collapse;width:100%;font-size:13px}
table.t th,table.t td{padding:6px 8px;border-bottom:1px solid var(--line);text-align:left}
table.t td.n{text-align:right;font-variant-numeric:tabular-nums}
/* explorer */
.explorer{display:grid;grid-template-columns:repeat(auto-fit,minmax(300px,1fr));gap:16px}
.explorer .card{padding:14px 16px}
.explorer h3{margin:0 0 8px;font:600 14px var(--mono)}
.explorer .chip{margin-bottom:6px}
.explorer .chip small{margin-left:auto;font:11px "Segoe UI",sans-serif;color:var(--muted);white-space:nowrap}
.filterbar{display:flex;gap:10px;margin-bottom:14px}
.filterbar input{flex:1;max-width:420px;padding:8px 12px;border-radius:8px;border:1px solid var(--line);background:var(--panel);color:var(--ink);font:inherit}
/* run steps */
.runlist{counter-reset:r;list-style:none;padding:0;margin:0;display:grid;gap:6px}
.runlist li{display:flex;gap:10px;align-items:center;padding:8px 12px;background:var(--panel);border:1px solid var(--line);border-radius:8px;font:13px var(--mono);cursor:pointer}
.runlist li:hover{border-color:var(--accent)}
.runlist li::before{counter-increment:r;content:counter(r);width:22px;height:22px;flex:none;border-radius:50%;display:grid;place-items:center;background:var(--soft);font:700 12px "Segoe UI",sans-serif}
/* viewer drawer */
.scrim{position:fixed;inset:0;background:rgba(0,0,0,.35);z-index:40;display:none}
.drawer{position:fixed;top:0;right:0;bottom:0;width:min(1000px,96vw);background:var(--panel);z-index:50;display:flex;flex-direction:column;
  transform:translateX(100%);transition:transform .2s ease;box-shadow:-8px 0 30px rgba(0,0,0,.2)}
.open .drawer{transform:none}.open .scrim{display:block}
.dv-head{padding:12px 18px;border-bottom:1px solid var(--line);display:flex;gap:10px;align-items:center;flex-wrap:wrap}
.dv-head .path{font:600 14px var(--mono);word-break:break-all}
.dv-head .meta{font-size:12px;color:var(--muted)}
.dv-head a.btn{font-size:13px;padding:5px 10px;border:1px solid var(--line);border-radius:7px;text-decoration:none;color:var(--ink)}
.dv-head a.btn:hover{border-color:var(--accent)}
.dv-lineage{padding:8px 18px;border-bottom:1px solid var(--line);font-size:13px;color:var(--muted);display:flex;gap:16px;flex-wrap:wrap}
.dv-lineage button{font:12px var(--mono);border:none;background:var(--soft);color:var(--accent);border-radius:5px;padding:2px 7px;cursor:pointer}
.dv-body{flex:1;display:flex;min-height:0}
.dv-outline{width:210px;flex:none;border-right:1px solid var(--line);overflow:auto;padding:10px 0;font:12.5px var(--mono)}
.dv-outline div{padding:3px 14px;cursor:pointer;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.dv-outline div:hover{background:var(--soft)}
.dv-outline .nested{padding-left:28px;color:var(--muted)}
.dv-outline .ln{color:var(--muted);font-size:11px;margin-left:4px}
.dv-content{flex:1;overflow:auto;position:relative}
.codebox{display:flex;font:12.5px/20px var(--mono);position:relative;min-width:max-content}
.codebox pre{margin:0;padding:10px 0;font:inherit}
.gutter{color:var(--muted);text-align:right;padding:10px 10px 10px 14px !important;user-select:none;border-right:1px solid var(--line);background:var(--soft)}
.codebox code{padding:0 16px !important;background:none !important;display:block}
.hlband{position:absolute;left:0;right:0;height:20px;background:color-mix(in srgb,var(--accent) 18%,transparent);pointer-events:none;transition:top .2s}
.md{padding:20px 28px;max-width:900px}
.md table{border-collapse:collapse;font-size:13px;margin:10px 0}.md th,.md td{border:1px solid var(--line);padding:5px 8px}
.md pre{background:var(--soft);padding:10px;border-radius:8px;overflow:auto}
.md code{font-family:var(--mono);font-size:.9em}
.csvwrap{padding:12px}
.csvwrap table{border-collapse:collapse;font:12px var(--mono)}
.csvwrap th{position:sticky;top:0;background:var(--soft);text-align:left}
.csvwrap th,.csvwrap td{padding:4px 10px;border-bottom:1px solid var(--line);white-space:nowrap}
.note{margin:16px;padding:12px 14px;border-radius:8px;background:var(--warn-bg);color:var(--warn);font-size:14px}
.imgview{padding:16px;text-align:center;background:#fff;min-height:100%}
.dv-tabs{display:flex;gap:2px;padding:0 18px;border-bottom:1px solid var(--line)}
.dv-tabs button{border:none;background:none;color:var(--muted);font:600 13.5px "Segoe UI",sans-serif;padding:9px 14px;cursor:pointer;border-bottom:2px solid transparent;margin-bottom:-1px}
.dv-tabs button.on{color:var(--accent);border-bottom-color:var(--accent)}
#dvBack{display:none}
.doc{padding:18px 26px 40px;max-width:980px}
.doc h4{margin:22px 0 10px;font-size:13px;text-transform:uppercase;letter-spacing:.05em;color:var(--muted)}
.doc .what{font-size:15.5px;margin:0;padding:12px 14px;background:var(--core-bg);border-radius:10px}
.flow{list-style:none;margin:0;padding:0;counter-reset:f}
.flow>li{position:relative;padding:0 0 16px 38px;counter-increment:f}
.flow>li::before{content:counter(f);position:absolute;left:0;top:0;width:24px;height:24px;border-radius:50%;background:var(--core);color:#fff;font:700 12px/24px "Segoe UI";text-align:center}
.flow>li::after{content:"";position:absolute;left:11px;top:26px;bottom:2px;width:2px;background:var(--line)}
.flow>li:last-child::after{display:none}
.excerpt{margin-top:7px;border:1px solid var(--line);border-radius:8px;overflow:hidden}
.excerpt .eh{display:flex;justify-content:space-between;align-items:center;gap:8px;padding:4px 10px;background:var(--soft);font:12px var(--mono);color:var(--muted)}
.excerpt .eh button{border:none;background:none;color:var(--accent);cursor:pointer;font:600 12px "Segoe UI";white-space:nowrap}
.excerpt .codebox{font-size:12px;line-height:18px}
.excerpt .codebox pre{padding:6px 0}
.excerpt .gutter{padding:6px 8px 6px 10px !important}
.excerpt-scroll{overflow:auto;max-height:236px}
table.cols{border-collapse:collapse;width:100%;font-size:13.5px}
table.cols td{padding:6px 8px;border-bottom:1px solid var(--line);vertical-align:top}
table.cols td:first-child{font:12.5px var(--mono);color:var(--core);width:34%}
.calc{background:var(--soft);border-left:3px solid var(--ext);border-radius:6px;padding:10px 14px;margin:10px 0;font-size:14px;display:grid;gap:5px}
.flag{background:var(--ext-bg);color:var(--ext);padding:0 5px;border-radius:4px;font-weight:600}
.toks{display:flex;flex-wrap:wrap;gap:4px;font:12px var(--mono)}
.tok{padding:2px 6px;border-radius:4px;background:var(--soft)}
.tok.mid{background:var(--core);color:#fff}
svg.mini{width:100%;height:auto;display:block;margin:6px 0}
svg.mini .b{fill:var(--muted);opacity:.35}
svg.mini .hb{fill:var(--ext)}
svg.mini .ax{font:10px "Segoe UI";fill:var(--muted)}
svg.mini line.med{stroke:var(--core);stroke-width:1.5;stroke-dasharray:4 3}
svg.mini line.thr{stroke:var(--ext);stroke-width:1.5;stroke-dasharray:4 3}
svg.mini .lbl{font:600 11px "Segoe UI"}
svg.mini text.med{fill:var(--core)} svg.mini text.thr{fill:var(--ext)}
svg.mini polyline{fill:none;stroke-width:1.6}
svg.mini .s0{stroke:#8a63d2} svg.mini .s1{stroke:var(--core)} svg.mini .s2{stroke:var(--ext)}
.mini-leg{display:flex;gap:14px;font-size:12px;color:var(--muted);flex-wrap:wrap}
.mini-leg i{display:inline-block;width:14px;height:3px;margin-right:5px;vertical-align:3px}
.mini-leg i.b{height:10px;background:var(--muted);opacity:.35;vertical-align:-1px}
.mini-leg i.s0{background:#8a63d2}.mini-leg i.s1{background:var(--core)}.mini-leg i.s2{background:var(--ext)}
.wf,.wfhead{display:grid;grid-template-columns:230px 1fr 80px 90px;gap:8px;align-items:center;font-size:13px;margin-bottom:4px}
.wfhead{color:var(--muted);font-size:12px}
.wf>span:first-child{font:12px var(--mono)}
.wf .trk{height:14px;background:var(--soft);border-radius:3px;position:relative;overflow:hidden}
.wf .fill{height:100%;background:var(--core);opacity:.55}
.wf .cut{position:absolute;top:0;bottom:0;background:var(--ext);min-width:2px}
.n{text-align:right;font-variant-numeric:tabular-nums}
.doc table.t{margin:8px 0}
.doc ul.read{margin:0;padding-left:20px}
.chip .dt{margin-left:auto;font:600 10px "Segoe UI";color:var(--core);background:var(--core-bg);padding:2px 6px;border-radius:4px;white-space:nowrap}
.explorer .chip .dt{margin-left:auto}.explorer .chip .dt+small{margin-left:6px}
@media (max-width:820px){.wf,.wfhead{grid-template-columns:1fr 60px 70px}.wf .trk,.wfhead span:nth-child(2){display:none}.doc{padding:14px}}
.imgview img{max-width:100%}
/* step diagram */
.sdiag{overflow-x:auto;border:1px solid var(--line);border-radius:12px;background:var(--soft)}
.sdiag svg{display:block;width:100%;min-width:960px;height:auto}
.dn{cursor:pointer;outline:none}
.dn rect{fill:var(--panel);stroke:var(--line);stroke-width:1.5}
.dn:hover rect,.dn:focus rect{stroke:var(--accent);stroke-width:2.2}
.dn text{font:11.5px var(--mono);fill:var(--ink)}
.dn.cur text.l1{font:600 10px var(--mono);fill:#fff;opacity:.85}
.dn text.ex{font:600 9.5px "Segoe UI",sans-serif;fill:var(--muted);text-transform:uppercase}
.dn.step rect{fill:var(--core-bg);stroke:var(--core)}.dn.step text{font:600 12px "Segoe UI",sans-serif;fill:var(--core)}
.dn.step.ext rect{fill:var(--ext-bg);stroke:var(--ext)}.dn.step.ext text{fill:var(--ext)}
.dn.data rect{fill:var(--data-bg);stroke:var(--data)}.dn.data text{font:600 12px "Segoe UI",sans-serif;fill:var(--data)}
.dn.cur rect{fill:var(--core);stroke:var(--core)}.dn.cur text{font:700 13px "Segoe UI",sans-serif;fill:#fff}
.dn.end{cursor:default}.dn.end rect{fill:none;stroke-dasharray:4 3}.dn.end text{font:12px "Segoe UI",sans-serif;fill:var(--muted)}
.dn.st-dung rect{stroke:var(--data);stroke-width:2}.dn.st-yeu rect{stroke:var(--warn);stroke-width:2}.dn.st-thua rect{stroke:var(--bad);stroke-width:2;stroke-dasharray:5 3}
.dg-e{fill:none;stroke:var(--muted);stroke-width:1.5;opacity:.45;transition:opacity .12s}
.dg-e.dead{stroke-dasharray:4 4}
.dg-e.hot{stroke:var(--accent);stroke-width:2.4;opacity:1}
.dg-ah{fill:var(--muted)}
.dg-h{font:600 11px "Segoe UI",sans-serif;fill:var(--muted);letter-spacing:.06em}
.dg-leg{display:flex;gap:16px;flex-wrap:wrap;font-size:12.5px;color:var(--muted);margin:8px 2px 0}
.dg-leg i{display:inline-block;width:14px;height:10px;border-radius:3px;border:2px solid var(--c);margin-right:6px;vertical-align:-1px}
.lg-dung{--c:var(--data)}.lg-yeu{--c:var(--warn)}.lg-thua{--c:var(--bad)}
details.iodet{margin-top:14px}
details.iodet>summary{cursor:pointer;font-size:13px;text-transform:uppercase;letter-spacing:.05em;color:var(--muted);font-weight:600}
/* figures with notes */
.figlist{display:grid;gap:14px}
.figcard{display:grid;grid-template-columns:minmax(0,1.2fr) minmax(0,1fr);gap:16px;border:1px solid var(--line);border-radius:12px;padding:12px;background:var(--panel)}
.figimg{cursor:zoom-in;background:#fff;border-radius:8px;border:1px solid var(--line);display:grid;place-items:center;overflow:hidden}
.figimg img{width:100%;height:auto;display:block}
.fnote{font-size:14px;display:grid;gap:8px;align-content:start}
.fnote p{margin:0}
.fname{font:600 12.5px var(--mono);color:var(--muted)}
.fnote .warn{padding:8px 10px;border-radius:8px;background:var(--warn-bg);color:var(--warn);font-size:13px}
@media (max-width:900px){.figcard{grid-template-columns:1fr}}
/* step flow */
.sflow{display:grid;grid-template-columns:1fr 28px 1.35fr;gap:10px;margin-top:16px;align-items:start}
.sflow h4,.detail h4.sub{margin:0 0 8px;font-size:13px;text-transform:uppercase;letter-spacing:.05em;color:var(--muted)}
.detail h4.sub{margin-top:16px}
.sarrow{align-self:center;font-size:22px;color:var(--muted);text-align:center}
.fcard{border:1px solid var(--line);border-left:4px solid var(--c,var(--line));border-radius:10px;padding:10px 12px;margin-bottom:10px;display:grid;gap:6px;font-size:13.5px;background:var(--panel)}
.fcard.dung{--c:var(--data)}.fcard.yeu{--c:var(--warn)}.fcard.thua{--c:var(--bad)}
.fcard .fh{display:flex;gap:8px;align-items:center;flex-wrap:wrap}.fcard .fh .chip{flex:1;min-width:0}
.fcard .k{display:inline-block;min-width:64px;font-size:11.5px;color:var(--muted);text-transform:uppercase;letter-spacing:.03em;margin-right:6px}
.fcard .muted{color:var(--muted)}
.fcard ul.next{margin:0;padding-left:18px;display:grid;gap:3px}
.fcard .todo{padding:6px 9px;border-radius:6px;background:var(--warn-bg);color:var(--warn);font-size:12.5px}
.fcard.thua .todo{background:var(--bad-bg);color:var(--bad)}
.sb{font:600 12px "Segoe UI",sans-serif;border:none;background:var(--soft);color:var(--accent);border-radius:5px;padding:2px 7px;cursor:pointer}
span.sb{color:var(--data);cursor:default}
@media (max-width:900px){.sflow{grid-template-columns:1fr}.sarrow{transform:rotate(90deg)}}
/* purpose overview */
.pstats{display:grid;grid-template-columns:repeat(auto-fit,minmax(150px,1fr));gap:10px;margin-bottom:14px}
.pstat{padding:12px 14px;border-left:4px solid var(--c,var(--line));cursor:pointer}
.pstat .v{font-size:22px;font-weight:700;font-variant-numeric:tabular-nums}
.pstat .l{font-size:13px;color:var(--muted)}
.pstat.dung{--c:var(--data)}.pstat.yeu{--c:var(--warn)}.pstat.thua{--c:var(--bad)}
.pbar{display:flex;gap:6px;flex-wrap:wrap;margin-bottom:12px}
.pbar button{border:1px solid var(--line);background:var(--panel);color:var(--ink);border-radius:99px;padding:4px 12px;cursor:pointer;font:13px "Segoe UI",sans-serif}
.pbar button.on{background:var(--ink);color:var(--panel);border-color:var(--ink)}
.pbar .sep{width:1px;background:var(--line);margin:0 4px}
.ptable{overflow:hidden}
.pgroup{padding:8px 16px;background:var(--soft);font-size:13px;font-weight:600;border-top:1px solid var(--line);display:flex;gap:8px;align-items:center;flex-wrap:wrap}
.pgroup button{font:12px var(--mono);border:none;background:none;color:var(--accent);cursor:pointer;padding:0}
.prow{display:grid;grid-template-columns:minmax(190px,1.1fr) 130px 1.4fr 1.7fr 140px;gap:12px;padding:10px 16px;border-top:1px solid var(--line);font-size:13.5px;align-items:start}
.prow.head{font-size:12px;color:var(--muted);text-transform:uppercase;letter-spacing:.04em;padding-top:8px;padding-bottom:8px;border-top:none}
.prow .pf{font:12.5px var(--mono);word-break:break-all;background:none;border:none;color:var(--accent);text-align:left;cursor:pointer;padding:0}
.prow .figs{display:flex;gap:4px;flex-wrap:wrap;margin-top:4px}
.prow .figs button{font:11px var(--mono);border:1px solid var(--line);background:var(--soft);color:var(--muted);border-radius:4px;padding:1px 5px;cursor:pointer}
.prow .who{font-size:12px;color:var(--muted);margin-top:4px}
.prow .who button{font:11.5px var(--mono);border:none;background:var(--soft);color:var(--accent);border-radius:4px;padding:1px 5px;cursor:pointer}
.prow .todo{margin-top:6px;padding:6px 9px;border-radius:6px;background:var(--warn-bg);color:var(--warn);font-size:12.5px}
.prow.thua .todo{background:var(--bad-bg);color:var(--bad)}
.role{font-size:12px;padding:2px 8px;border-radius:99px;background:var(--soft);color:var(--ink);white-space:nowrap;display:inline-block}
.role.noi{background:var(--core-bg);color:var(--core)}.role.ket_qua{background:var(--data-bg);color:var(--data)}
.role.bang_chung{background:var(--ext-bg);color:var(--ext)}.role.truy_vet{background:var(--soft);color:var(--muted)}
.st{font-size:12px;font-weight:600;white-space:nowrap;display:inline-flex;align-items:center;gap:6px}
.st::before{content:"";width:9px;height:9px;border-radius:50%;background:var(--c)}
.st.dung{--c:var(--data);color:var(--data)}.st.yeu{--c:var(--warn);color:var(--warn)}.st.thua{--c:var(--bad);color:var(--bad)}
.chip .sd{width:8px;height:8px;border-radius:50%;flex:none;background:var(--c)}
.chip .sd.dung{--c:var(--data)}.chip .sd.yeu{--c:var(--warn)}.chip .sd.thua{--c:var(--bad)}
.pbox{padding:10px 14px;border-radius:10px;border:1px solid var(--line);font-size:14px;color:var(--ink);display:grid;gap:4px;flex-basis:100%}
.pbox .k{font-size:12px;color:var(--muted);text-transform:uppercase;letter-spacing:.04em;margin-right:6px}
@media (max-width:980px){
  .prow{grid-template-columns:1fr auto}.prow.head{display:none}
  .prow>.c-role{grid-column:2;grid-row:1}.prow>.c-q,.prow>.c-d,.prow>.c-st{grid-column:1/-1}
}
@media (max-width:820px){
  main{padding:16px}header.top{padding:10px 16px}
  .dgrid,.io{grid-template-columns:1fr}.io .arrow{display:none}
  .dv-outline{display:none}.bar{grid-template-columns:110px 1fr 54px}
}
</style>
</head>
<body>
<header class="top">
  <h1>Bản đồ dự án KPDL · Online Retail II</h1>
  <nav class="tabs">
    <a href="#bai-toan">1 · Bài toán</a><a href="#muc-dich">2 · Mục đích file</a><a href="#luong">3 · Luồng xử lý</a>
    <a href="#ket-qua">4 · Kết quả</a><a href="#chay">5 · Cách chạy</a><a href="#file">6 · Tất cả file</a>
  </nav>
  <span class="spacer"></span>
  <button class="ghost" id="themeBtn" title="Đổi giao diện sáng/tối">◐</button>
</header>

<main>
<section id="bai-toan">
  <h2>Bài toán trong 30 giây</h2>
  <p class="lead">Từ ~1 triệu dòng hóa đơn của một cửa hàng bán lẻ trực tuyến (UK, 12/2009 – 12/2011), dự báo <b>lượng bán ngày mai của từng mã hàng</b>.
  Kèm theo: phân cụm sản phẩm, luật đồng mua, phát hiện bất thường; mở rộng sang dự báo tuần, mô hình nhu cầu gián đoạn và mô phỏng chi phí tồn kho.</p>
  <div class="kpis">
    <div class="card kpi"><div class="v">1.067.371</div><div class="l">dòng giao dịch gốc</div></div>
    <div class="card kpi"><div class="v">3.268</div><div class="l">mã hàng được dự báo</div></div>
    <div class="card kpi"><div class="v">84,81%</div><div class="l">ô sản phẩm × ngày bán = 0 (dữ liệu rất thưa)</div></div>
    <div class="card kpi"><div class="v">0,9005</div><div class="l">WAPE test ngày (mốc “luôn 0” = 1,0)</div></div>
    <div class="card kpi"><div class="v">0,6387</div><div class="l">WAPE test tuần (TB 8 tuần = 0,7276)</div></div>
  </div>
  <div class="story">
    <div class="card"><h3><span class="n">1</span>Hóa đơn → bảng đều</h3>
      <p>Mỗi hóa đơn có nhiều dòng. Gom lại thành lưới <b>mã hàng × ngày</b>; ô nào không có giao dịch thì điền 0.</p>
      <div class="skugrid" id="skugrid"></div>
      <p class="small">■ có bán &nbsp; □ bán = 0 &nbsp; <span style="color:var(--ext)">▣ ngày t cần dự báo</span></p>
    </div>
    <div class="card"><h3><span class="n">2</span>Chỉ nhìn quá khứ</h3>
      <p>Để dự báo ngày <b>t</b>, đặc trưng chỉ lấy dữ liệu đến hết <b>t−1</b>: Lag_7 = lượng bán ngày t−7, trung bình trượt 7 ngày = t−7…t−1. Đây là cách chống <i>rò rỉ dữ liệu</i>.</p>
    </div>
    <div class="card"><h3><span class="n">3</span>Chia theo thời gian</h3>
      <div class="timeline">
        <div style="flex:365;background:var(--core)">Train</div>
        <div style="flex:90;background:var(--ext)">Val</div>
        <div style="flex:284;background:var(--data)">Test</div>
      </div>
      <div class="tl-legend"><span>01/12/2009</span><span>01/12/2010</span><span>01/03/2011</span><span>09/12/2011</span></div>
      <p class="small">Train để học · Validation để chọn mô hình/ngưỡng · Test chỉ để chấm điểm cuối.</p>
    </div>
    <div class="card"><h3><span class="n">4</span>Chấm bằng WAPE</h3>
      <p>WAPE = Σ|sai số| / Σ lượng bán thật. Càng thấp càng tốt. Vì 82% ngày test bán = 0, mốc “luôn đoán 0” có WAPE = 1 — mô hình phải thắng được mốc này.</p>
    </div>
  </div>
</section>

<section id="muc-dich">
  <h2>Mục đích từng file</h2>
  <p class="lead">Mỗi file được tạo ra phải <b>trả lời một câu hỏi</b> và <b>dẫn tới một quyết định</b> hoặc được bước sau đọc lại.
    File nào không làm được việc đó bị gắn nhãn để xử lý. Click tên file để xem chi tiết, click ô thống kê hoặc nút để lọc.</p>
  <div class="pstats" id="pstats"></div>
  <div class="pbar" id="pfilter"></div>
  <div class="card ptable" id="ptable"></div>
  <p class="small">Vai trò: <b>Nối bước</b> = bước sau đọc lại · <b>Bằng chứng thiết kế</b> = lý do cho một lựa chọn (đặc trưng, mô hình, tham số)
    · <b>Kết quả</b> = câu trả lời cuối của bài toán · <b>Truy vết</b> = để kiểm tra / giải thích khi bị hỏi.
    Nội dung lấy từ <a href="#" data-open="project_map_purpose.py">project_map_purpose.py</a>.</p>
</section>

<section id="luong">
  <h2>Luồng xử lý</h2>
  <p class="lead">Mỗi ô là một script Python. Số tròn = thứ tự chạy. <b>Click một ô</b> để xem nó làm gì, đọc file nào, ghi file nào; <b>click vào tên file</b> để xem file đó được tạo ra thế nào và nội dung bên trong.</p>
  <div class="card">
    <div class="pipe-wrap"><div class="pipe" id="pipe"><svg class="edges" id="edges"></svg></div></div>
    <div class="legend">
      <span><i style="background:var(--data)"></i>Dữ liệu nguồn</span>
      <span><i style="background:var(--core)"></i>Phạm vi chính</span>
      <span><i style="background:var(--ext)"></i>Phần mở rộng</span>
      <span>Module dùng chung: <a href="#" data-open="prediction_artifacts.py">prediction_artifacts.py</a> (kiểm tra dấu vân tay tệp dự báo)</span>
    </div>
  </div>
  <div class="card detail" id="detail"></div>
</section>

<section id="ket-qua">
  <h2>Kết quả chính</h2>
  <p class="lead">Thanh màu xanh = mô hình được chọn. Vạch cam = mốc đối chứng cần vượt qua. Click “Xem báo cáo” để mở file JSON gốc.</p>
  <div class="results" id="results"></div>
</section>

<section id="chay">
  <h2>Cách chạy lại</h2>
  <p class="lead">Chạy từ thư mục gốc với <code>uv</code> và Python 3.14. Thứ tự quan trọng: các bước sau kiểm tra rằng tệp dự báo khớp với tập chia hiện tại. Click từng dòng để mở script.</p>
  <div class="card" style="padding:16px">
    <p style="margin:0 0 10px;font:13px var(--mono)">uv sync --locked</p>
    <ol class="runlist" id="runlist"></ol>
    <p class="small">Cập nhật trang này sau khi chạy lại: <code>python build_project_map.py</code></p>
  </div>
</section>

<section id="file">
  <h2>Tất cả file</h2>
  <p class="lead">Mỗi file kèm thông tin “sinh bởi / dùng bởi”. Nhãn <b style="color:var(--core)">giải thích</b> = có trang giải thích quy trình tạo ra file, ý nghĩa cột và ví dụ tính tay. File viền nét đứt là file trung gian lớn không lưu trong git.</p>
  <div class="filterbar"><input id="filter" placeholder="Lọc theo tên file… (vd: weekly, .json, figures)"></div>
  <div class="explorer" id="explorer"></div>
</section>
</main>

<div id="viewer">
  <div class="scrim" id="scrim"></div>
  <aside class="drawer" aria-label="Xem file">
    <div class="dv-head">
      <div style="flex:1;min-width:200px"><div class="path" id="dvPath"></div><div class="meta" id="dvMeta"></div></div>
      <button class="ghost" id="dvBack">← Quay lại</button>
      <a class="btn" id="dvVscode" href="#">Mở trong VS Code</a>
      <a class="btn" id="dvRaw" href="#" target="_blank">Mở file gốc</a>
      <button class="ghost" id="dvClose">✕ Đóng</button>
    </div>
    <div class="dv-lineage" id="dvLineage"></div>
    <div class="dv-tabs" id="dvTabs"></div>
    <div class="dv-body"><div class="dv-outline" id="dvOutline"></div><div class="dv-content" id="dvContent"></div></div>
  </aside>
</div>

<script type="application/json" id="data">__DATA__</script>
<script>
const D = JSON.parse(document.getElementById('data').textContent);
const STEP = Object.fromEntries(D.steps.map(s => [s.id, s]));
const NODES = [D.source, ...D.steps];
const $ = s => document.querySelector(s);
const esc = s => String(s).replace(/[&<>"]/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]));
const fmtSize = b => b == null ? '' : b > 1048576 ? (b/1048576).toFixed(1)+' MB' : b > 1024 ? (b/1024).toFixed(0)+' KB' : b+' B';

/* ---------- theme ---------- */
function applyHlTheme(){
  const t = document.documentElement.dataset.theme;
  const dark = t ? t === 'dark' : matchMedia('(prefers-color-scheme: dark)').matches;
  $('#hl-dark').disabled = !dark; $('#hl-light').disabled = dark;
}
try { const t = localStorage.getItem('kpdl-theme'); if (t) document.documentElement.dataset.theme = t; } catch(e){}
applyHlTheme();
$('#themeBtn').onclick = () => {
  const cur = document.documentElement.dataset.theme || (matchMedia('(prefers-color-scheme: dark)').matches ? 'dark' : 'light');
  const next = cur === 'dark' ? 'light' : 'dark';
  document.documentElement.dataset.theme = next;
  try { localStorage.setItem('kpdl-theme', next); } catch(e){}
  applyHlTheme();
};

/* ---------- mini SKU grid ---------- */
(function(){
  const g = $('#skugrid'); const pattern = ['22423','85123A','10002','DCGSSBOY'];
  const sales = [[3,0,5,2,0,4,6,1,0,3,5,2,4,0],[8,6,0,9,7,5,0,9,8,0,7,6,9,0],[0,0,2,0,0,0,0,4,0,0,0,1,0,0],[0,0,0,0,0,6,0,0,0,0,0,0,2,0]];
  let h = '<div class="h"></div>'; for (let d=1; d<=14; d++) h += `<div class="h">${d===14?'t':d}</div>`;
  pattern.forEach((c,i) => { h += `<div class="h" style="justify-content:start">${c}</div>`;
    sales[i].forEach((v,d) => { h += d===13 ? '<div class="t">?</div>' : `<div class="${v?'s':''}">${v}</div>`; }); });
  g.innerHTML = h;
})();

/* ---------- pipeline ---------- */
const COL_TITLES = ['Nguồn','Làm sạch','Khám phá & đặc trưng','Mô hình','Mở rộng','Ra quyết định'];
function buildPipe(){
  const pipe = $('#pipe');
  for (let c = 0; c < 6; c++){
    const col = document.createElement('div'); col.className = 'pipe-col';
    col.innerHTML = `<div class="col-title">${COL_TITLES[c]}</div>`;
    NODES.filter(n => n.col === c).sort((a,b)=>a.order-b.order).forEach(n => {
      const el = document.createElement('div');
      el.className = 'node ' + n.group; el.id = 'n-' + n.id; el.tabIndex = 0;
      el.innerHTML = (n.order ? `<span class="ord">${n.order}</span>` : '') +
        `<div class="fn">${esc(n.file)}</div><div class="tt">${esc(n.title)}</div><div class="sh">${esc(n.short)}</div>`;
      el.onclick = () => { if (n.id === 'source') return openFile(n.file); selectStep(n.id); $('#detail').scrollIntoView({behavior:'smooth', block:'start'}); };
      el.onkeydown = e => { if (e.key === 'Enter') el.click(); };
      el.onmouseenter = () => hot(n.id); el.onmouseleave = () => hot(currentStep);
      col.appendChild(el);
    });
    pipe.appendChild(col);
  }
}
function drawEdges(){
  const svg = $('#edges'), box = $('#pipe').getBoundingClientRect();
  let h = '<defs><marker id="ah" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto"><path d="M0,0L10,5L0,10z" fill="currentColor"/></marker></defs>';
  D.edges.forEach(([a,b]) => {
    const A = $('#n-'+a).getBoundingClientRect(), B = $('#n-'+b).getBoundingClientRect();
    const x1 = A.right - box.left, y1 = A.top + A.height/2 - box.top;
    const x2 = B.left - box.left - 2, y2 = B.top + B.height/2 - box.top;
    const dx = Math.max(30, (x2-x1)/2);
    h += `<path data-a="${a}" data-b="${b}" d="M${x1},${y1} C${x1+dx},${y1} ${x2-dx},${y2} ${x2},${y2}"/>`;
  });
  svg.innerHTML = h;
  hot(currentStep);
}
function hot(id){
  document.querySelectorAll('#edges path').forEach(p => p.classList.toggle('hot', !!id && (p.dataset.a === id || p.dataset.b === id)));
}
let currentStep = null;

function chip(path){
  const f = D.files[path] || {path, ext: path.split('.').pop(), exists:false};
  return `<button class="chip ${f.exists?'':'missing'}" data-open="${esc(path)}">${f.purpose ? `<span class="sd ${f.purpose.status}" title="${esc(D.status[f.purpose.status])}"></span>` : ''}<span class="ic ${f.ext}">${f.ext==='parquet'?'pq':f.ext}</span>${esc(path)}${f.doc?'<span class="dt">giải thích</span>':''}</button>`;
}
function selectStep(id){
  currentStep = id; const s = STEP[id];
  document.querySelectorAll('.node').forEach(n => n.classList.toggle('sel', n.id === 'n-'+id));
  hot(id);
  const prev = D.edges.filter(e => e[1]===id).map(e => e[0]), next = D.edges.filter(e => e[0]===id).map(e => e[1]);
  const link = i => i === 'source' ? 'Dữ liệu gốc' : `<a href="#" data-step="${i}">${esc(STEP[i].file)}</a>`;
  $('#detail').innerHTML = `
    <div class="detail-head">
      <div style="flex:1;min-width:260px">
        <span class="badge ${s.group}">Bước ${s.order} · ${s.group==='core'?'Phạm vi chính':'Mở rộng'}</span>
        <h3 style="margin-top:6px">${esc(s.title)}</h3>
        <p style="margin:4px 0 0">${s.purpose}</p>
        <p class="small">Trước: ${prev.map(link).join(', ') || '—'} &nbsp;·&nbsp; Sau: ${next.map(link).join(', ') || '— (bước cuối)'}</p>
      </div>
      <button class="chip" data-open="${s.file}" style="flex:none"><span class="ic py">py</span>Mở code ${esc(s.file)}</button>
    </div>
    <h4 class="sub">Sơ đồ bước</h4>${stepDiagram(s)}
    <details class="iodet"><summary>Chi tiết từng file vào / ra (bấm để mở: dùng để làm gì, dẫn tới quyết định nào, đề xuất)</summary>${stepFlow(s)}</details>
    ${figSection(s)}
    <div class="dgrid">
      <div><h4>Làm gì</h4><ul>${s.how.map(x=>`<li>${x}</li>`).join('')}</ul>
        <h4 style="margin-top:14px">Nhảy tới hàm trong code</h4>
        <div class="anchors">${s.anchors.map(a=>`<button data-open="${s.file}" data-fn="${a}">${a}()</button>`).join('')}</div>
      </div>
      <div><h4>Số liệu chính</h4><div class="metrics">${s.metrics.map(([l,v])=>`<div class="metric"><div class="v">${v}</div><div class="l">${l}</div></div>`).join('')}</div></div>
    </div>
  `;
}

/* Sơ đồ 5 cột: bước trước → đầu vào → bước này → đầu ra → bước sau */
function stepDiagram(s){
  const byOrder = (a,b) => (a==='source'?0:STEP[a].order) - (b==='source'?0:STEP[b].order);
  const prev = [...new Set(s.inputs.flatMap(i => (D.files[i]||{}).producedBy || ['source']))].filter(x => x !== s.id).sort(byOrder);
  const next = [...new Set(s.outputs.flatMap(o => (D.files[o]||{}).usedBy || []))].filter(x => x !== s.id).sort(byOrder);
  const W = [200, 300, 220, 300, 200], GAP = 44, RH = 46, NH = 34, TOP = 34, PAD = 14;
  const short = id => `B${STEP[id].order} · ${STEP[id].title.replace(/\s*\(.*?\)/, '').split(' – ')[0]}`;
  const X = []; W.reduce((x, w, i) => (X[i] = x, x + w + GAP), PAD);
  const counts = [prev.length, s.inputs.length, 1, s.outputs.length, Math.max(next.length, 1)];
  const H = TOP + Math.max(...counts, 2) * RH + PAD;
  const width = X[4] + W[4] + PAD;
  const ys = n => { const y0 = TOP + (H - TOP - PAD - n*RH)/2; return Array.from({length:n}, (_, i) => y0 + i*RH + (RH-NH)/2); };
  const fit = (t, w, cw=7.0) => { const m = Math.floor((w - 20) / cw); return t.length > m ? t.slice(0, m-1) + '…' : t; };
  const pos = {}; let nodes = '', edges = '';
  const node = (key, col, y, label, attrs, cls, sub='', h=NH, line2='') => {
    pos[key] = {x: X[col], y, w: W[col], h};
    nodes += `<g class="dn ${cls}" data-k="${key}" ${attrs} tabindex="0"><title>${esc(label)}</title>
      <rect x="${X[col]}" y="${y}" width="${W[col]}" height="${h}" rx="8"/>
      ${sub ? `<text class="ex" x="${X[col]+10}" y="${y+h/2+4}">${esc(sub)}</text>` : ''}
      ${line2 ? `<text class="l1" x="${X[col]+W[col]/2}" y="${y+h/2-5}" text-anchor="middle">${esc(label)}</text>
                 <text x="${X[col]+W[col]/2}" y="${y+h/2+13}" text-anchor="middle">${esc(fit(line2, W[col], 6.9))}</text>`
               : `<text x="${X[col] + (sub ? 38 : 10)}" y="${y+h/2+4}">${esc(fit(label, W[col] - (sub ? 28 : 0), sub ? 7.0 : 6.6))}</text>`}</g>`;
  };
  const stepNode = (id, col, y) => id === 'source'
    ? node('p:source', col, y, D.source.title, `data-open="${esc(D.source.file)}"`, 'data')
    : node((col===0?'p:':'n:')+id, col, y, short(id), `data-step="${id}"`, 'step ' + STEP[id].group);
  ys(prev.length).forEach((y, i) => stepNode(prev[i], 0, y));
  ys(s.inputs.length).forEach((y, i) => { const f = s.inputs[i];
    node('i:'+f, 1, y, f.split('/').pop(), `data-open="${esc(f)}"`, 'file', ext(f)); });
  const cy = ys(1)[0] - 13;
  node('cur', 2, cy, `BƯỚC ${s.order} · ${s.file}`, `data-open="${esc(s.file)}"`, 'cur', '', NH + 26, s.title.replace(/\s*\(.*?\)/, ''));
  ys(s.outputs.length).forEach((y, i) => { const f = s.outputs[i], p = (D.files[f]||{}).purpose;
    node('o:'+f, 3, y, f.split('/').pop(), `data-open="${esc(f)}"`, 'file ' + (p ? 'st-'+p.status : ''), ext(f)); });
  if (next.length) ys(next.length).forEach((y, i) => stepNode(next[i], 4, y));
  else node('end', 4, ys(1)[0], 'Bước cuối — để đọc', '', 'end');
  const edge = (a, b, cls='') => { const A = pos[a], B = pos[b]; if (!A || !B) return;
    const x1 = A.x + A.w, y1 = A.y + A.h/2, x2 = B.x - 3, y2 = B.y + B.h/2, dx = (x2-x1)/2;
    edges += `<path class="dg-e ${cls}" data-a="${a}" data-b="${b}" d="M${x1},${y1} C${x1+dx},${y1} ${x2-dx},${y2} ${x2},${y2}" marker-end="url(#dgah)"/>`; };
  s.inputs.forEach(f => { ((D.files[f]||{}).producedBy || ['source']).filter(x => x !== s.id).forEach(p => edge('p:'+p, 'i:'+f)); edge('i:'+f, 'cur'); });
  s.outputs.forEach(f => { const p = (D.files[f]||{}).purpose; edge('cur', 'o:'+f);
    const used = ((D.files[f]||{}).usedBy || []).filter(x => x !== s.id);
    if (used.length) used.forEach(u => edge('o:'+f, 'n:'+u)); else if (!next.length) edge('o:'+f, 'end', 'dead');
    else edges += ''; });
  const heads = ['BƯỚC TRƯỚC', 'ĐẦU VÀO', 'BƯỚC NÀY', 'ĐẦU RA', 'BƯỚC SAU'];
  const hd = heads.map((h, i) => `<text class="dg-h" x="${X[i] + W[i]/2}" y="18" text-anchor="middle">${h}</text>`).join('');
  return `<div class="sdiag"><svg viewBox="0 0 ${width} ${H}" role="img" aria-label="Sơ đồ bước ${esc(s.title)}">
    <defs><marker id="dgah" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="6" markerHeight="6" orient="auto"><path d="M0,0L10,5L0,10z" class="dg-ah"/></marker></defs>
    ${hd}${edges}${nodes}</svg></div>
    <div class="dg-leg"><span><i class="lg-dung"></i>Có mục đích</span><span><i class="lg-yeu"></i>Chưa khai thác hết</span><span><i class="lg-thua"></i>Dư thừa</span>
      <span>Đầu ra không nối sang bước sau = chỉ để đọc / trình bày. Rê chuột lên ô để làm nổi đường nối; click để mở.</span></div>`;
}
function ext(path){ const e = path.split('.').pop(); return e === 'parquet' ? 'pq' : e; }

/* Biểu đồ kết quả của bước, kèm nhận xét */
function figSection(s){
  if (!s.figures.length) return '';
  return `<h4 class="sub">Kết quả & nhận xét (${s.figures.length} biểu đồ)</h4><div class="figlist">${s.figures.map(f => {
    const fi = D.files[f] || {}, n = fi.notes, src = fi.figOf;
    return `<div class="figcard">
      <div class="figimg" data-open="${esc(f)}" title="Click để xem lớn"><img loading="lazy" src="${esc(f)}" alt="${esc(f.split('/').pop())}"></div>
      <div class="fnote"><div class="fname">${esc(f.split('/').pop())}${src ? ` <span>· vẽ từ <button class="sb" data-open="${esc(src)}">${esc(src.split('/').pop())}</button></span>` : ''}</div>
        ${n ? `<p><b>Thấy gì.</b> ${n.see}</p><p><b>Ý nghĩa.</b> ${n.meaning}</p>${n.warn ? `<div class="warn">⚠ ${n.warn}</div>` : ''}`
            : '<p class="small">Chưa có nhận xét.</p>'}</div></div>`;
  }).join('')}</div>`;
}

/* Tổng quan vào/ra của một bước: file đến từ đâu, dùng để làm gì; file ra để làm gì, bước nào dùng tiếp */
function stepFlow(s){
  const uses = D.uses[s.id] || {};
  const stepBtn = id => id === 'source' ? '<span class="sb">Dữ liệu gốc</span>'
    : `<button class="sb" data-step="${id}">B${STEP[id].order} · ${esc(STEP[id].title)}</button>`;
  const inCards = s.inputs.map(path => {
    const f = D.files[path] || {};
    const from = (f.producedBy||[]).map(stepBtn).join(' ') || stepBtn('source');
    return `<div class="fcard">${chip(path)}
      <div class="fl"><span class="k">Từ</span>${from}</div>
      ${uses[path] ? `<div class="fl"><span class="k">Dùng để</span>${uses[path]}</div>` : ''}</div>`;
  }).join('');
  const outCards = s.outputs.map(path => {
    const f = D.files[path] || {}, p = f.purpose;
    const next = (f.usedBy||[]).filter(u => u !== s.id).sort((a,b) => STEP[a].order - STEP[b].order);
    const nextHtml = next.length
      ? `<ul class="next">${next.map(u => `<li>${stepBtn(u)}${(D.uses[u]||{})[path] ? `<span> — ${D.uses[u][path]}</span>` : ''}</li>`).join('')}</ul>`
      : `<div class="fl muted">Không bước nào đọc lại${p && p.role !== 'noi' ? ' — dùng để đọc / trình bày' : ''}.</div>`;
    return `<div class="fcard ${p ? p.status : ''}">
      <div class="fh">${chip(path)}${p ? `<span class="role ${p.role}">${esc(D.roles[p.role])}</span>` : ''}</div>
      ${p ? `<div class="fl"><span class="k">Trả lời</span>${p.question}</div>
             <div class="fl"><span class="k">Dẫn tới</span>${p.decision}</div>` : ''}
      <div class="fl"><span class="k">Bước sau</span></div>${nextHtml}
      ${p && p.todo ? `<div class="todo">→ ${p.todo}</div>` : ''}</div>`;
  }).join('');
  const nextSteps = [...new Set(s.outputs.flatMap(o => (D.files[o]||{}).usedBy || []))].filter(u => u !== s.id)
    .sort((a,b) => STEP[a].order - STEP[b].order);
  return `<div class="sflow">
    <div><h4>Đầu vào (${s.inputs.length})</h4>${inCards}</div>
    <div class="sarrow" aria-hidden="true">→</div>
    <div><h4>Đầu ra (${s.outputs.length}) và nơi dùng tiếp</h4>${outCards}</div>
  </div>
  <p class="small">Đầu ra của bước này nối sang: ${nextSteps.map(stepBtn).join(' ') || '— (bước cuối, kết quả để đọc)'}</p>`;
}

/* ---------- results ---------- */
function barChart(rows, refVal, digits=4){
  const max = Math.max(...rows.map(r=>r[1]), refVal || 0) * 1.05;
  return `<div class="bars">${rows.map(([n,v,best]) => `
    <div class="bar ${best?'best':''}"><span>${n}</span>
      <div class="trk"><div class="fill" style="width:${v/max*100}%"></div>${refVal?`<div class="ref" style="left:${refVal/max*100}%"></div>`:''}</div>
      <span class="num">${v.toFixed(digits).replace('.',',')}</span></div>`).join('')}</div>`;
}
function buildResults(){
  const R = [
    {t:'Dự báo ngày · WAPE test', f:'reports/modeling_report.json', img:'reports/figures/demand_forecast_test.png',
     body: barChart([['TwoStageDemand',0.9005,1],['Luôn dự báo 0',1.0],['Lag-1',1.4543]],1.0) +
     '<p class="small">Mô hình giảm sai số tuyệt đối ~10% so với mốc “luôn 0”. Dự báo dương trên 24,65% dòng test thực sự có bán → độ bao phủ còn hạn chế. RMSE 25,27 · R² 0,101.</p>'},
    {t:'Chọn mô hình ngày · MAE validation', f:'reports/modeling_report.json',
     body: barChart([['TwoStageDemand',2.87232,1],['HistGradientBoosting',3.06125],['LinearRegression',5.59472],['XGBoost',5.6266],['RandomForest',6.06941]],0,3) +
     '<p class="small">Chọn theo MAE trên validation; test chỉ dùng để chấm phương án đã chọn.</p>'},
    {t:'Dự báo tuần · WAPE test', f:'reports/weekly_modeling_report.json', img:'reports/figures/weekly_model_comparison.png',
     body: barChart([['TwoStageWeekly',0.6387,1],['HistGB_L1',0.6397],['TB 8 tuần',0.7276],['Lag-1W',0.8563]],0.7276) +
     '<p class="small">Không so trực tiếp WAPE ngày với tuần — khác đơn vị và thời điểm ra quyết định.</p>'},
    {t:'Nhu cầu gián đoạn · WAPE test', f:'reports/intermittent_models_report.json', img:'reports/figures/intermittent_models_comparison.png',
     body: barChart([['TSB',1.25794,1],['Croston',1.54387],['SBA',1.61232]],1.0) +
     '<p class="small">Vạch cam = mốc “luôn 0” (1,0). Cả 3 mô hình cổ điển đều kém mốc này và kém TwoStageDemand.</p>'},
    {t:'K-Means · chọn số cụm', f:'reports/clustering_report.json', img:'reports/figures/cluster_selection.png',
     body: barChart([['k=2',0.6224],['k=3 (chọn)',0.5468,1],['k=4',0.554],['k=5',0.5327],['k=6',0.5408],['k=7',0.4348],['k=8',0.4549]],0) +
     '<p class="small">Silhouette theo k. Chọn k=3 để mô tả 3 nhóm nhu cầu (2.545 / 676 / 47 mã), có báo đánh đổi với k=2.</p>'},
    {t:'Mô phỏng tồn kho · phương án rẻ nhất', f:'reports/inventory_cost_report.json', img:'reports/figures/inventory_cost_scenarios.png',
     body: `<table class="t"><tr><th>Kịch bản</th><th>Phương án</th><th style="text-align:right">Chi phí</th><th style="text-align:right">Fill rate</th></tr>
      <tr><td>Balanced</td><td>Hurdle_Newsvendor_Opt</td><td class="n">3.001.640</td><td class="n">17,74%</td></tr>
      <tr><td>Retail Standard</td><td>Hurdle_Newsvendor_Opt</td><td class="n">7.574.238</td><td class="n">37,26%</td></tr>
      <tr><td>Premium</td><td>Quantile_0.90</td><td class="n">16.454.456</td><td class="n">61,53%</td></tr>
      <tr><td>High Holding Cost</td><td>Hurdle_Newsvendor_Opt</td><td class="n">3.169.697</td><td class="n">10,09%</td></tr></table>
      <p class="small">Chi phí thiếu/thừa là giả định theo kịch bản — không phải chi phí thực.</p>`},
    {t:'Apriori · luật ví dụ 22746 → 22745', f:'reports/association_rules.csv', img:'reports/figures/association_rules_support_lift.png',
     body: `<table class="t"><tr><th>Đại lượng</th><th>Công thức</th><th style="text-align:right">Giá trị</th></tr>
      <tr><td>Support</td><td>461 / 39.516</td><td class="n">1,17%</td></tr>
      <tr><td>Confidence</td><td>461 / 564</td><td class="n">81,74%</td></tr>
      <tr><td>Lift</td><td>0,8174 / (703 / 39.516)</td><td class="n">45,95</td></tr></table>
      <p class="small">Bộ phòng khách → bộ phòng ngủ Poppy’s Playhouse. Đảo chiều: confidence = 461/703 = 65,58%, support và lift giữ nguyên.</p>`},
    {t:'Bất thường cấp ngày', f:'reports/anomaly_report.json', img:'reports/figures/daily_quantity_anomalies.png',
     body: `<div class="metrics"><div class="metric"><div class="v">30</div><div class="l">cờ lượng bán</div></div>
      <div class="metric"><div class="v">29</div><div class="l">cờ doanh thu</div></div>
      <div class="metric"><div class="v">3,15×</div><div class="l">ngày 09/12/2011 so với trung vị</div></div></div>
      <p class="small">Ngày 09/12/2011: 93.950 đơn vị vs trung vị 29.826. Một dòng mã 23843 chiếm 80.995 đơn vị (~86%). Cờ dùng để truy vết, không tự động loại.</p>`},
  ];
  $('#results').innerHTML = R.map(r => `<div class="card"><h3>${r.t}<a data-open="${r.f}">Xem báo cáo ↗</a></h3>${r.body}
    ${r.img ? `<div class="thumbs" style="grid-template-columns:1fr"><div class="thumb" data-open="${r.img}"><img loading="lazy" src="${r.img}" alt=""><span>${r.img.split('/').pop()}</span></div></div>`:''}</div>`).join('');
}

/* ---------- purpose overview ---------- */
const pf = {status: null, role: null};
function buildPurpose(){
  const items = Object.values(D.files).filter(f => f.purpose);
  const cnt = k => items.filter(f => f.purpose.status === k).length;
  $('#pstats').innerHTML = `<div class="card pstat"><div class="v">${items.length}</div><div class="l">file output được theo dõi</div></div>` +
    Object.entries(D.status).map(([k,l]) => `<div class="card pstat ${k}"><div class="v">${cnt(k)}</div><div class="l">${esc(l)}</div></div>`).join('');
  const btn = (kind, k, l) => `<button data-pf="${kind}:${k}" class="${pf[kind]===k?'on':''}">${esc(l)}</button>`;
  $('#pfilter').innerHTML = `<button data-pf="all:" class="${!pf.status&&!pf.role?'on':''}">Tất cả</button>` +
    Object.entries(D.status).map(([k,l]) => btn('status', k, l)).join('') + '<span class="sep"></span>' +
    Object.entries(D.roles).map(([k,l]) => btn('role', k, l)).join('');
  const rows = items.filter(f => (!pf.status || f.purpose.status === pf.status) && (!pf.role || f.purpose.role === pf.role));
  let h = `<div class="prow head"><span>File</span><span class="c-role">Vai trò</span><span class="c-q">Trả lời câu hỏi</span><span class="c-d">Dẫn tới / ai đọc lại</span><span class="c-st">Trạng thái</span></div>`;
  [...D.steps].sort((a,b) => a.order-b.order).forEach(s => {
    const mine = rows.filter(f => (f.producedBy||[]).includes(s.id));
    if (!mine.length) return;
    h += `<div class="pgroup">Bước ${s.order} · ${esc(s.title)} <button data-step="${s.id}">${esc(s.file)}</button></div>`;
    h += mine.map(f => {
      const p = f.purpose, used = (f.usedBy||[]);
      const who = used.length ? `Được đọc bởi: ${used.map(u => `<button data-step="${u}">${esc(STEP[u].file)}</button>`).join(' ')}`
                              : 'Không script nào đọc lại';
      const figs = (p.figs||[]).length ? `<div class="figs">${p.figs.map(g => `<button data-open="${esc(g)}">📈 ${esc(g.split('/').pop())}</button>`).join('')}</div>` : '';
      return `<div class="prow ${p.status}">
        <div><button class="pf" data-open="${esc(f.path)}">${esc(f.path.split('/').pop())}</button>${figs}</div>
        <div class="c-role"><span class="role ${p.role}">${esc(D.roles[p.role])}</span></div>
        <div class="c-q">${p.question}</div>
        <div class="c-d">${p.decision}<div class="who">${who}</div>${p.todo ? `<div class="todo">→ ${p.todo}</div>` : ''}</div>
        <div class="c-st"><span class="st ${p.status}">${esc(D.status[p.status])}</span></div></div>`;
    }).join('');
  });
  $('#ptable').innerHTML = rows.length ? h : '<p class="small" style="padding:16px">Không có file nào khớp bộ lọc.</p>';
}
$('#pfilter').onclick = e => {
  const b = e.target.closest('[data-pf]'); if (!b) return;
  const [kind, k] = b.dataset.pf.split(':');
  if (kind === 'all'){ pf.status = pf.role = null; } else { pf[kind] = pf[kind] === k ? null : k; }
  buildPurpose();
};
$('#pstats').onclick = e => {
  const c = e.target.closest('.pstat'); if (!c) return;
  const k = Object.keys(D.status).find(k => c.classList.contains(k));
  pf.status = k && pf.status !== k ? k : null; pf.role = null; buildPurpose();
};

/* ---------- run list & explorer ---------- */
function buildRun(){
  $('#runlist').innerHTML = [...D.steps].sort((a,b)=>a.order-b.order)
    .map(s => `<li data-open="${s.file}">uv run --locked python ${s.file}<span style="margin-left:auto;font:12px 'Segoe UI';color:var(--muted)">${esc(s.title)}</span></li>`).join('');
}
function buildExplorer(q=''){
  const groups = {};
  Object.values(D.files).forEach(f => {
    if (q && !f.path.toLowerCase().includes(q.toLowerCase())) return;
    const dir = f.path.includes('/') ? f.path.slice(0, f.path.lastIndexOf('/')) : '(thư mục gốc)';
    (groups[dir] ||= []).push(f);
  });
  const order = Object.keys(groups).sort((a,b) => a.startsWith('(') ? -1 : b.startsWith('(') ? 1 : a.localeCompare(b));
  $('#explorer').innerHTML = order.map(d => `<div class="card"><h3>📁 ${esc(d)}</h3>${groups[d].map(f => {
      const by = (f.producedBy||[]).map(s=>STEP[s].file).join(', ');
      return `<button class="chip ${f.exists?'':'missing'}" data-open="${esc(f.path)}" title="${by?'Sinh bởi '+by:''}">${f.purpose ? `<span class="sd ${f.purpose.status}" title="${esc(D.status[f.purpose.status])}"></span>` : ''}<span class="ic ${f.ext}">${f.ext==='parquet'?'pq':f.ext}</span>${esc(f.path.split('/').pop())}${f.doc?'<span class="dt">giải thích</span>':''}<small>${f.exists?fmtSize(f.size):'chưa sinh'}</small></button>`;
    }).join('')}</div>`).join('') || '<p class="small">Không có file nào khớp.</p>';
}
$('#filter').oninput = e => buildExplorer(e.target.value);

/* ---------- viewer ---------- */
let lastFocus = null, viewStack = [], cur = null;
function hl(src, lang){ try { if (window.hljs) return hljs.highlight(src, {language: lang}).value; } catch(e){} return esc(src); }
function codeBox(src, lang, start=1, band=false){
  const n = src.split('\n').length;
  return `<div class="codebox"><pre class="gutter">${Array.from({length:n},(_, i)=>i+start).join('\n')}</pre><pre><code class="hljs">${hl(src, lang)}</code></pre>${band?'<div class="hlband" id="hlband" style="display:none"></div>':''}</div>`;
}
function renderDoc(f){
  const d = f.doc; let h = `<div class="doc"><p class="what">${d.what}</p>`;
  if (d.steps && d.steps.length){
    h += `<h4>${d.steps.length > 1 ? 'Quy trình tạo ra file này' : 'Được tạo ở đâu'}</h4><ol class="flow">` + d.steps.map(st => {
      let x = `<li><div>${st.t}</div>`;
      if (st.code){
        const c = st.code, end = c.start + c.n - 1;
        x += `<div class="excerpt"><div class="eh"><span>${esc(c.file)} · dòng ${c.start}${c.n>1?'–'+end:''}</span>
          <button data-open="${esc(c.file)}" data-line="${c.start}" data-n="${c.n}">xem trong file đầy đủ →</button></div>
          <div class="excerpt-scroll">${codeBox(c.src, 'python', c.start)}</div></div>`;
      }
      return x + '</li>';
    }).join('') + '</ol>';
  }
  if (d.columns) h += `<h4>Ý nghĩa từng cột / khóa</h4><table class="cols">${d.columns.map(([c,m])=>`<tr><td>${c}</td><td>${m}</td></tr>`).join('')}</table>`;
  if (d.example) h += `<h4>Ví dụ tính tay từ dữ liệu thật</h4>${d.example}`;
  if (d.read) h += `<h4>Lưu ý khi đọc</h4><ul class="read">${d.read.map(r=>`<li>${r}</li>`).join('')}</ul>`;
  if (!D.files[f.path].exists) h += `<div class="note" style="margin:16px 0 0">${esc(f.note || '')}</div>`;
  return h + '</div>';
}
function renderRaw(f){
  let html = f.note ? `<div class="note">${esc(f.note)}</div>` : '';
  if (f.kind === 'code' || f.kind === 'json' || f.kind === 'text'){
    html += codeBox(f.content, f.kind === 'code' ? 'python' : f.kind === 'json' ? 'json' : 'ini', 1, true);
    if (f.truncated) html += `<div class="note">File dài — chỉ hiển thị phần đầu. Bấm “Mở trong VS Code” để xem đầy đủ.</div>`;
  } else if (f.kind === 'markdown'){
    html += `<div class="md">${window.marked ? marked.parse(f.content) : '<pre>'+esc(f.content)+'</pre>'}</div>`;
  } else if (f.kind === 'csv'){
    html += `<div class="csvwrap"><table><thead><tr>${f.header.map(h=>`<th>${esc(h)}</th>`).join('')}</tr></thead><tbody>${
      f.rows.map(r=>`<tr>${r.map(c=>`<td>${esc(c)}</td>`).join('')}</tr>`).join('')}</tbody></table></div>`;
  } else if (f.kind === 'image'){
    html += `<div class="imgview"><img src="${esc(f.path)}" alt="${esc(f.path)}"></div>`;
  } else if (!f.note){
    html += `<div class="note">Không xem trước được loại file này.</div>`;
  }
  return html;
}
function show(state, push){
  const f = D.files[state.path]; if (!f) return;
  if (push && cur) viewStack.push(cur);
  cur = state;
  const tab = state.tab || (f.doc && !state.line && !state.fn ? 'doc' : 'raw');
  cur.tab = tab;
  $('#dvBack').style.display = viewStack.length ? '' : 'none';
  $('#dvPath').textContent = f.path;
  const meta = [f.exists ? fmtSize(f.size) : 'chưa có trên máy'];
  if (f.kind === 'csv') meta.push(`${f.total_rows.toLocaleString('vi-VN')} dòng · bảng hiển thị ${f.rows.length} dòng đầu`);
  if (f.kind === 'json' && f.truncated) meta.push(`hiển thị ${f.content.split('\n').length}/${f.total_lines} dòng`);
  $('#dvMeta').textContent = meta.join(' · ');
  $('#dvVscode').href = 'vscode://file/' + D.root + '/' + f.path;
  $('#dvRaw').href = f.path;
  const prod = (f.producedBy||[]).map(s=>`<button data-step="${s}">${STEP[s].file}</button>`).join(' ');
  const used = (f.usedBy||[]).map(s=>`<button data-step="${s}">${STEP[s].file}</button>`).join(' ');
  const stepOf = D.steps.find(s => s.file === f.path);
  $('#dvLineage').innerHTML = (prod ? `<span>Sinh bởi: ${prod}</span>` : '') + (used ? `<span>Được dùng bởi: ${used}</span>` : '')
    + (stepOf ? `<span>Bước ${stepOf.order}: ${esc(stepOf.title)} <button data-step="${stepOf.id}">xem trên sơ đồ</button></span>` : '');
  const pur = f.purpose || (f.figOf && D.files[f.figOf].purpose);
  if (pur) $('#dvLineage').innerHTML += `<div class="pbox">
      <div><span class="k">Mục đích</span>${f.figOf ? `<i>(biểu đồ của ${esc(f.figOf.split('/').pop())})</i> ` : ''}${pur.question}</div>
      <div><span class="k">Dẫn tới</span>${pur.decision}</div>
      <div><span class="k">Trạng thái</span><span class="st ${pur.status}">${esc(D.status[pur.status])}</span> · <span class="role ${pur.role}">${esc(D.roles[pur.role])}</span></div>
      ${pur.todo ? `<div><span class="k">Đề xuất</span>${pur.todo}</div>` : ''}</div>`;
  if (f.notes) $('#dvLineage').innerHTML += `<div class="pbox"><div><span class="k">Thấy gì</span>${f.notes.see}</div>
      <div><span class="k">Ý nghĩa</span>${f.notes.meaning}</div>${f.notes.warn ? `<div><span class="k">Lưu ý</span>${f.notes.warn}</div>` : ''}</div>`;
  $('#dvLineage').style.display = $('#dvLineage').innerHTML ? '' : 'none';
  $('#dvTabs').style.display = f.doc ? '' : 'none';
  $('#dvTabs').innerHTML = f.doc ? `<button data-tab="doc" class="${tab==='doc'?'on':''}">📖 Giải thích</button><button data-tab="raw" class="${tab==='raw'?'on':''}">📄 Nội dung file</button>` : '';
  const out = $('#dvContent'), ol = $('#dvOutline');
  ol.style.display = 'none'; ol.innerHTML = '';
  out.innerHTML = tab === 'doc' ? renderDoc(f) : renderRaw(f);
  out.scrollTop = state.scroll || 0; out.scrollLeft = 0;
  if (tab === 'raw' && f.outline && f.outline.length){
    ol.style.display = '';
    ol.innerHTML = '<div style="font:600 11px Segoe UI;color:var(--muted);cursor:default">HÀM / LỚP</div>' +
      f.outline.map(o => `<div class="${o.nested?'nested':''}" data-line="${o.line}">${o.kind==='class'?'◆':'ƒ'} ${o.name}<span class="ln">:${o.line}</span></div>`).join('');
  }
  if (!document.body.classList.contains('open')){ lastFocus = document.activeElement; document.body.classList.add('open'); $('#dvClose').focus(); }
  let line = state.line, n = state.n || 1;
  if (state.fn){ const o = (f.outline||[]).find(o => o.name === state.fn); if (o) line = o.line; }
  if (line && tab === 'raw') setTimeout(() => gotoLine(line, n), 60);
}
function openFile(path, fn, line, n){ show({path, fn, line: line ? +line : 0, n: n ? +n : 1}, true); }
function gotoLine(line, n=1){
  const band = $('#hlband'); if (!band) return;
  const top = 10 + (line-1)*20;
  band.style.display = ''; band.style.top = top + 'px'; band.style.height = (n*20) + 'px';
  $('#dvContent').scrollTop = Math.max(0, top - 90);
  $('#dvVscode').href = 'vscode://file/' + D.root + '/' + cur.path + ':' + line;
}
function closeViewer(){ document.body.classList.remove('open'); viewStack = []; cur = null; if (lastFocus) lastFocus.focus(); }
$('#dvClose').onclick = closeViewer; $('#scrim').onclick = closeViewer;
$('#dvBack').onclick = () => { const prev = viewStack.pop(); if (prev) show(prev, false); };
document.addEventListener('keydown', e => { if (e.key === 'Escape') closeViewer(); });
$('#dvOutline').onclick = e => { const d = e.target.closest('[data-line]'); if (d) gotoLine(+d.dataset.line); };
$('#dvTabs').onclick = e => { const b = e.target.closest('[data-tab]'); if (b && cur) show({path: cur.path, tab: b.dataset.tab}, false); };
$('#dvContent').addEventListener('scroll', () => { if (cur) cur.scroll = $('#dvContent').scrollTop; });

/* sơ đồ bước: rê chuột làm nổi đường nối */
$('#detail').addEventListener('mouseover', e => {
  const g = e.target.closest('.dn'); const k = g && g.dataset.k;
  document.querySelectorAll('#detail .dg-e').forEach(p => p.classList.toggle('hot', !!k && (p.dataset.a === k || p.dataset.b === k)));
});
$('#detail').addEventListener('keydown', e => { if (e.key === 'Enter' && e.target.closest('.dn')) e.target.closest('.dn').dispatchEvent(new MouseEvent('click', {bubbles:true})); });

/* global click delegation */
document.addEventListener('click', e => {
  const st = e.target.closest('[data-step]');
  if (st){ e.preventDefault(); closeViewer(); selectStep(st.dataset.step); (st.closest('#detail') ? $('#detail') : $('#luong')).scrollIntoView({behavior:'smooth'}); return; }
  const op = e.target.closest('[data-open]');
  if (op){ e.preventDefault(); openFile(op.dataset.open, op.dataset.fn, op.dataset.line, op.dataset.n); return; }
  const a = e.target.closest('.md a[href]');
  if (a){ const h = decodeURIComponent(a.getAttribute('href')); if (D.files[h]){ e.preventDefault(); openFile(h); } }
});

buildPipe(); buildPurpose(); buildResults(); buildRun(); buildExplorer();
selectStep('preprocess');
requestAnimationFrame(drawEdges);
const deep = decodeURIComponent(location.hash).match(/^#open=([^:]+)(?::(\w+))?$/);
if (deep && D.files[deep[1]]) { const isNum = /^\d+$/.test(deep[2]||''); openFile(deep[1], isNum ? null : deep[2], isNum ? deep[2] : 0); }
addEventListener('resize', drawEdges);
addEventListener('load', drawEdges);
</script>
</body>
</html>
"""

if __name__ == "__main__":
    main()
