"""Giải thích chi tiết từng file cho project_map.html (dùng bởi build_project_map.py).

Mỗi mục trong DOCS mô tả một file:
  what     – file này là gì (HTML)
  steps    – quy trình tạo ra; mỗi bước có thể gắn đoạn code thật: (script, chuỗi cần tìm, số dòng)
  columns  – ý nghĩa từng cột / khóa
  example  – hàm sinh ví dụ tính tay từ dữ liệu thật (chạy lúc build)
  read     – lưu ý khi đọc
Đoạn code được tìm theo nội dung (không theo số dòng) nên vẫn đúng khi code dịch chuyển.
"""

from __future__ import annotations

import csv
import json
import statistics
from pathlib import Path

ROOT = Path(__file__).resolve().parent


# ---------------------------------------------------------------------------
# Tiện ích
# ---------------------------------------------------------------------------
def vn(x: float, d: int = 0) -> str:
    """Định dạng số kiểu Việt Nam: 1.234.567,89"""
    s = f"{x:,.{d}f}"
    return s.replace(",", "§").replace(".", ",").replace("§", ".")


def pct(x: float, d: int = 2) -> str:
    return vn(x * 100, d) + "%"


def rows(path: str) -> list[dict]:
    with (ROOT / path).open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def js(path: str) -> dict:
    return json.loads((ROOT / path).read_text(encoding="utf-8-sig"))


def table(header: list[str], body: list[list], num_cols: set[int] | None = None) -> str:
    num_cols = num_cols or set()
    h = "".join(f"<th{' class=n' if i in num_cols else ''}>{c}</th>" for i, c in enumerate(header))
    b = "".join("<tr>" + "".join(f"<td{' class=n' if i in num_cols else ''}>{c}</td>" for i, c in enumerate(r)) + "</tr>" for r in body)
    return f'<table class="t"><thead><tr>{h}</tr></thead><tbody>{b}</tbody></table>'


def calc(lines: list[str]) -> str:
    return '<div class="calc">' + "".join(f"<div>{l}</div>" for l in lines) + "</div>"


def bar_svg(values: list[float], labels: list[str], highlight: int | None = None, hlines=(), w=660, h=190) -> str:
    """Biểu đồ cột nhỏ (SVG) với các đường ngang tham chiếu."""
    top = max(max(values), *(v for v, _, _ in hlines)) * 1.08 if hlines else max(values) * 1.08
    pad_l, pad_b, pad_t = 8, 34, 10
    bw = (w - pad_l * 2) / len(values)
    y = lambda v: pad_t + (h - pad_b - pad_t) * (1 - v / top)
    out = [f'<svg viewBox="0 0 {w} {h}" class="mini" role="img">']
    for i, v in enumerate(values):
        x = pad_l + i * bw
        cls = "hb" if i == highlight else "b"
        out.append(f'<rect class="{cls}" x="{x + 1:.1f}" y="{y(v):.1f}" width="{bw - 2:.1f}" height="{h - pad_b - y(v):.1f}"><title>{labels[i]}: {vn(v)}</title></rect>')
        if i == highlight or i % 7 == 0:
            out.append(f'<text x="{x + bw / 2:.1f}" y="{h - pad_b + 13}" text-anchor="middle" class="ax">{labels[i]}</text>')
    for v, name, cls in hlines:
        out.append(f'<line x1="{pad_l}" x2="{w - pad_l}" y1="{y(v):.1f}" y2="{y(v):.1f}" class="{cls}"/>'
                   f'<text x="{w - pad_l - 4}" y="{y(v) - 4:.1f}" text-anchor="end" class="lbl {cls}">{name}</text>')
    out.append("</svg>")
    return "".join(out)


def line_svg(series: dict[str, list[float]], bars: list[float] | None = None, w=660, h=200) -> str:
    n = len(bars or next(iter(series.values())))
    # Khai báo rõ kiểu để Pylance biết max() trả về số thực dùng cho trục tung.
    plot_values: list[float] = [*(bars or []), *(v for s in series.values() for v in s)]
    top = max(plot_values) * 1.08
    pad, pad_b = 8, 18
    x = lambda i: pad + (w - 2 * pad) * i / max(1, n - 1)
    y = lambda v: pad + (h - pad - pad_b) * (1 - v / top)
    out = [f'<svg viewBox="0 0 {w} {h}" class="mini" role="img">']
    if bars:
        bw = (w - 2 * pad) / n
        for i, v in enumerate(bars):
            if v > 0:
                out.append(f'<rect class="b" x="{x(i) - bw / 2:.1f}" y="{y(v):.1f}" width="{max(1, bw - 0.5):.1f}" height="{h - pad_b - y(v):.1f}"/>')
    for k, (name, vals) in enumerate(series.items()):
        pts = " ".join(f"{x(i):.1f},{y(v):.1f}" for i, v in enumerate(vals))
        out.append(f'<polyline class="s{k}" points="{pts}"/>')
    out.append("</svg>")
    leg = "".join(f'<span><i class="s{k}"></i>{name}</span>' for k, name in enumerate(series))
    return "".join(out) + f'<div class="mini-leg">{"<span><i class=b></i>Lượng bán thật</span>" if bars else ""}{leg}</div>'


# ---------------------------------------------------------------------------
# Ví dụ tính tay (chạy lúc build, dùng dữ liệu thật)
# ---------------------------------------------------------------------------
def ex_daily_anomalies() -> str:
    data = rows("reports/daily_anomalies.csv")
    idx = next(i for i, r in enumerate(data) if r["Date"] == "2011-12-09")
    win = data[idx - 28: idx]
    q = [float(r["TotalQuantity"]) for r in win]
    med = statistics.median(q)
    t = data[idx]
    tq, tr = float(t["TotalQuantity"]), float(t["TotalRevenue"])
    rmed = float(t["RevenueRollingMedian28"])
    s = sorted(q)
    sorted_html = " ".join(
        f'<span class="tok{" mid" if i in (13, 14) else ""}">{vn(v)}</span>' for i, v in enumerate(s))
    low = next(r for r in data if r["Date"] == "2009-12-23")
    lq, lm = float(low["TotalQuantity"]), float(low["QuantityRollingMedian28"])
    lpos = next(i for i, r in enumerate(data) if r["Date"] == "2009-12-23")
    return (
        "<p><b>Ví dụ 1 – Ngày 09/12/2011 bị gắn cờ “cao bất thường”.</b> Lấy 28 dòng (= 28 ngày <i>có giao dịch</i>) ngay trước ngày này:</p>"
        + bar_svg(q + [tq], [r["Date"][5:] for r in win] + ["09/12"], highlight=28,
                  hlines=[(med, f"trung vị = {vn(med)}", "med"), (3 * med, f"3 × trung vị = {vn(3 * med)}", "thr")])
        + f"<p>Sắp xếp 28 giá trị, trung vị là trung bình của giá trị thứ 14 và 15:</p><div class='toks'>{sorted_html}</div>"
        + calc([
            f"QuantityRollingMedian28 = ({vn(s[13])} + {vn(s[14])}) / 2 = <b>{vn(med, 1)}</b> &nbsp;(khớp cột trong file: {vn(float(t['QuantityRollingMedian28']), 1)})",
            f"Tỷ lệ lượng bán = {vn(tq)} / {vn(med, 1)} = <b>{vn(tq / med, 2)}</b> ≥ 3 → <span class='flag'>QuantityAnomaly = True</span>",
            f"Tỷ lệ doanh thu = {vn(tr, 2)} / {vn(rmed, 2)} = <b>{vn(tr / rmed, 2)}</b> ≥ 3 → <span class='flag'>RevenueAnomaly = True</span>",
            f"IsolationForestAnomaly = {t['IsolationForestAnomaly']} (log của lượng, doanh thu, số hóa đơn = {t['InvoiceCount']} đều lệch khỏi phần đông)",
        ])
        + "<p>Truy về giao dịch gốc: một dòng mã <code>23843</code> có 80.995 đơn vị (~86% lượng cả ngày) — đây là lý do nhóm <b>giữ cờ để kiểm tra</b> chứ không tự xóa.</p>"
        + f"<p><b>Ví dụ 2 – Ngày 23/12/2009 bị gắn cờ “thấp bất thường”.</b> Đây mới là dòng thứ {lpos + 1} nên cửa sổ chỉ có {lpos} ngày trước (đủ tối thiểu 7).</p>"
        + calc([f"Tỷ lệ = {vn(lq)} / {vn(lm, 1)} = <b>{vn(lq / lm, 3)}</b> ≤ 0,33 → <span class='flag'>QuantityAnomaly = True</span> (ngày cận Giáng sinh, ít đơn)"])
        + "<p class='small'>7 dòng đầu file có trung vị trống vì chưa đủ 7 ngày lịch sử → cờ mặc định False.</p>"
    )


def ex_removals() -> str:
    data = rows("reports/preprocessing_removals.csv")
    total = 1_067_371
    cur = total
    body = []
    for r in data:
        n = int(r["removed_rows"])
        body.append(
            f'<div class="wf"><span>{r["step"]}</span><div class="trk"><div class="fill" style="width:{cur / total * 100:.2f}%"></div>'
            f'<div class="cut" style="left:{(cur - n) / total * 100:.2f}%;width:{n / total * 100:.2f}%"></div></div>'
            f'<span class="n">−{vn(n)}</span><span class="n">{vn(cur - n)}</span></div>')
        cur -= n
    return ("<p>Các bước loại chạy <b>tuần tự</b>: mỗi bước chỉ xét những dòng còn sót lại sau bước trước, nên tổng số dòng bị loại không bị đếm trùng.</p>"
            '<div class="wfhead"><span>Bước</span><span></span><span class="n">Loại</span><span class="n">Còn lại</span></div>'
            + "".join(body)
            + calc([f"{vn(total)} − {vn(total - cur)} = <b>{vn(cur)}</b> giao dịch sạch",
                    f"percent_of_source của exact_duplicate = 33.757 / {vn(total)} × 100 = {vn(33757 / total * 100, 4)}%"]))


def ex_assoc_csv() -> str:
    data = js("reports/association_rules.json")
    N = data["invoice_count"]
    r = next(x for x in data["rules"] if x["antecedent"] == ["22746"] and x["consequent"] == ["22745"])
    n_ab = round(r["support"] * N)
    n_a = round(n_ab / r["confidence"])
    n_b = round(r["confidence"] / r["lift"] * N)
    rev = next(x for x in data["rules"] if x["antecedent"] == ["22745"] and x["consequent"] == ["22746"])
    return (
        f"<p>Dòng <code>['22746'] → ['22745']</code> (bộ phòng khách → bộ phòng ngủ Poppy’s Playhouse). Tổng số giỏ N = {vn(N)}. "
        "Từ 3 cột trong file có thể suy ngược ra số đếm:</p>"
        + table(["Ký hiệu", "Ý nghĩa", "Giá trị"], [
            ["N", "số hóa đơn (giỏ)", vn(N)],
            ["n<sub>AB</sub>", "giỏ có cả 22746 và 22745 = support × N", vn(n_ab)],
            ["n<sub>A</sub>", "giỏ có 22746 = n<sub>AB</sub> / confidence", vn(n_a)],
            ["n<sub>B</sub>", "giỏ có 22745 = confidence / lift × N", vn(n_b)],
        ], {2})
        + calc([
            f"support = n<sub>AB</sub> / N = {n_ab} / {vn(N)} = <b>{pct(n_ab / N)}</b>",
            f"confidence = n<sub>AB</sub> / n<sub>A</sub> = {n_ab} / {n_a} = <b>{pct(n_ab / n_a)}</b>",
            f"lift = confidence / (n<sub>B</sub>/N) = {vn(n_ab / n_a, 4)} / {vn(n_b / N, 4)} = <b>{vn((n_ab / n_a) / (n_b / N), 2)}</b>",
            f"Đảo chiều 22745 → 22746: confidence = {n_ab}/{n_b} = {pct(rev['confidence'])}, support và lift giữ nguyên ({vn(rev['lift'], 2)})",
        ])
        + "<p>File sắp xếp theo lift giảm dần, nên dòng đầu là cặp có lift lớn nhất (thường support rất nhỏ — đọc lift <b>cùng</b> support).</p>")


def ex_assoc_json() -> str:
    d = js("reports/association_rules.json")
    fmt = lambda r: [f"{','.join(r['antecedent'])} → {','.join(r['consequent'])}", pct(r["support"]), pct(r["confidence"]), vn(r["lift"], 2)]
    return (f"<p>{vn(d['rule_count'])} luật đạt ngưỡng; chỉ {vn(d['interpretable_rule_count_support_at_least_1pct'])} luật có support ≥ 1% được dùng để xếp hạng diễn giải.</p>"
            "<p><b>top_by_lift</b> (3 dòng đầu):</p>" + table(["Luật", "Support", "Confidence", "Lift"], [fmt(r) for r in d["top_by_lift"][:3]], {1, 2, 3})
            + "<p><b>top_by_support</b> (3 dòng đầu):</p>" + table(["Luật", "Support", "Confidence", "Lift"], [fmt(r) for r in d["top_by_support"][:3]], {1, 2, 3}))


def ex_anomaly_report() -> str:
    d = js("reports/anomaly_report.json")
    data = rows("reports/daily_anomalies.csv")
    cnt = lambda c: sum(r[c] == "True" for r in data)
    return calc([
        f"days = số dòng của daily_anomalies.csv = <b>{len(data)}</b>",
        f"quantity_rule_anomalies = số dòng QuantityAnomaly = True = <b>{cnt('QuantityAnomaly')}</b>",
        f"revenue_rule_anomalies = <b>{cnt('RevenueAnomaly')}</b> · isolation_forest_anomalies = <b>{cnt('IsolationForestAnomaly')}</b> (≈ 2% × {len(data)})",
        f"product_demand_anomaly_pct = {vn(d['product_demand_anomalies'])} / {vn(d['product_demand_positive_rows'])} × 100 = <b>{vn(d['product_demand_anomaly_pct_of_positive_days'], 3)}%</b>",
    ])


def ex_monthly() -> str:
    data = rows("reports/monthly_sales.csv")
    pk = max(data, key=lambda r: float(r["Revenue"]))
    vals = [float(r["Revenue"]) for r in data]
    return (bar_svg(vals, [r["Date"][2:7] for r in data], highlight=data.index(pk))
            + calc([f"Mỗi dòng = tổng của mọi giao dịch sạch trong tháng. Dòng {pk['Date'][:7]} có doanh thu cao nhất: <b>{vn(float(pk['Revenue']), 0)}</b>, {vn(int(pk['Invoices']))} hóa đơn.",
                    f"Dòng cuối ({data[-1]['Date'][:7]}) chỉ có dữ liệu tới 09/12/2011 nên thấp — không phải sụt giảm thật."]))


def ex_weekly_sales() -> str:
    data = rows("reports/weekly_sales.csv")
    return calc([
        "<code>resample('W-MON')</code> = tuần <b>kết thúc vào thứ Hai</b>, nhãn là ngày thứ Hai cuối tuần.",
        f"Dòng đầu <b>{data[0]['Date']}</b> gồm các ngày 01/12/2009 (thứ Ba) → 07/12/2009 (thứ Hai): {vn(int(data[0]['Quantity']))} đơn vị.",
        f"Dòng tiếp {data[1]['Date']} gồm 08/12 → 14/12/2009.",
        "Lưu ý: khác với weekly_forecasting.py (tuần thứ Hai → Chủ nhật). File này chỉ dùng cho EDA.",
    ])


def ex_product_summary() -> str:
    data = rows("reports/product_summary.csv")
    tot = sum(float(r["Revenue"]) for r in data)
    topn = round(len(data) * 0.1)
    top = sum(float(r["Revenue"]) for r in data[:topn])
    return (table(["StockCode", "Transactions", "Quantity", "Revenue"],
                  [[r["StockCode"], vn(int(r["Transactions"])), vn(int(r["Quantity"])), vn(float(r["Revenue"]), 2)] for r in data[:5]], {1, 2, 3})
            + calc([f"Dòng đầu là <code>M</code> (Manual – điều chỉnh thủ công), không phải hàng hóa: bảng này dùng <b>mọi</b> giao dịch sạch.",
                    f"10% mã đầu = round({len(data)} × 0,1) = {topn} mã; tổng doanh thu của chúng / tổng = {vn(top, 0)} / {vn(tot, 0)} = <b>{pct(top / tot)}</b>"]))


def ex_customer() -> str:
    data = rows("reports/customer_summary.csv")
    r = data[0]
    e = js("reports/eda_report.json")
    return calc([f"Khách {r['CustomerID']}: {r['InvoiceCount']} hóa đơn, {vn(int(r['Quantity']))} đơn vị, doanh thu {vn(float(r['Revenue']), 2)}, mua từ {r['FirstPurchase']} đến {r['LastPurchase']}.",
                 f"Chỉ có {vn(len(data))} khách đã định danh; {pct(e['customer_id_missing_pct'])} dòng giao dịch không có CustomerID nên không vào bảng này."])


def ex_country() -> str:
    data = rows("reports/country_summary.csv")
    r = data[0]
    tot = sum(float(x["Revenue"]) for x in data)
    return calc([f"RevenueShare({r['Country']}) = {vn(float(r['Revenue']), 0)} / {vn(tot, 0)} = <b>{pct(float(r['RevenueShare']))}</b>",
                 f"3 nước đầu cộng lại = {pct(sum(float(x['RevenueShare']) for x in data[:3]))} doanh thu.",
                 "Transactions = số hóa đơn khác nhau; Customers = số CustomerID khác nhau (khách ẩn danh không được đếm)."])


def ex_clusters() -> str:
    data = rows("data/processed/product_clusters.csv")
    feats = ["AvgDailyDemand", "ActiveDays", "AvgUnitPrice", "DemandStd"]
    stats = {}
    for f in feats:
        v = [float(r[f]) for r in data]
        stats[f] = (statistics.fmean(v), statistics.pstdev(v))
    r = data[0]
    rep = js("reports/clustering_report.json")["cluster_profiles"]
    body = [[f, vn(float(r[f]), 3), vn(stats[f][0], 3), vn(stats[f][1], 3), f"<b>{vn((float(r[f]) - stats[f][0]) / stats[f][1], 2)}</b>"] for f in feats]
    prof = [[f"{k[-1]} · {p['name']}", vn(p["product_count"]), vn(p["metrics"]["AvgDailyDemand"]["mean"], 2),
             vn(p["metrics"]["ActiveDays"]["mean"], 1), vn(p["metrics"]["DemandStd"]["mean"], 1)] for k, p in rep.items()]
    return (f"<p>Mã <code>{r['StockCode']}</code> trên 365 ngày train: trung bình {vn(float(r['AvgDailyDemand']), 1)} đơn vị/ngày, có bán {r['ActiveDays']} ngày. "
            "Trước K-Means, mỗi đặc trưng được chuẩn hóa z = (x − μ) / σ (μ, σ tính trên cả 3.268 mã):</p>"
            + table(["Đặc trưng", "x", "μ", "σ", "z"], body, {1, 2, 3, 4})
            + f"<p>Điểm z này gần tâm cụm <b>{r['ProductCluster']} – {r['ClusterName']}</b> nhất. Hồ sơ trung bình 3 cụm:</p>"
            + table(["Cụm", "Số mã", "TB lượng/ngày", "TB ngày có bán", "TB độ lệch chuẩn"], prof, {1, 2, 3, 4})
            + "<p class='small'>Số hiệu cụm được đánh lại theo AvgDailyDemand tăng dần (0 = thấp nhất) để dễ đọc.</p>")


def ex_clustering_report() -> str:
    d = js("reports/clustering_report.json")
    ks = list(d["elbow_inertias"])
    return table(["k", "Inertia (Elbow)", "Silhouette"],
                 [[("<b>3 (chọn)</b>" if k == "3" else k), vn(d["elbow_inertias"][k], 0), vn(d["silhouette_scores"][k], 4)] for k in ks], {1, 2}) \
        + "<p>Inertia luôn giảm khi tăng k (càng nhiều cụm càng sát). Silhouette cao nhất ở k=2 nhưng nhóm chọn k=3 để có 3 nhóm nhu cầu dễ diễn giải và báo rõ đánh đổi.</p>"


def ex_test_pred_sample() -> str:
    data = rows("data/model/predictions/test_predictions_sample.csv")
    y = [float(r["DailyDemand"]) for r in data]
    p = [float(r["PredictedDemand"]) for r in data]
    err = sum(abs(a - b) for a, b in zip(y, p))
    first = data[0]["StockCode"]
    sub = [r for r in data if r["StockCode"] == first]
    pos_pred = sum(v > 0 for v in p)
    show = [r for r in sub if float(r["DailyDemand"]) > 0 or float(r["PredictedDemand"]) > 0][:8]
    return ("<p><b>Mỗi dòng = một cặp (mã hàng, ngày) trong tập test.</b> PredictedDemand = 0 nếu xác suất có bán &lt; 0,75, ngược lại = lượng dự báo khi có bán. Vì vậy dự báo hoặc bằng 0, hoặc là một số dương.</p>"
            + table(["StockCode", "Date", "DailyDemand (thật)", "PredictedDemand", "|sai số|"],
                    [[r["StockCode"], r["Date"], r["DailyDemand"], vn(float(r["PredictedDemand"]), 2), vn(abs(float(r["DailyDemand"]) - float(r["PredictedDemand"])), 2)] for r in show], {2, 3, 4})
            + calc([f"Trong {vn(len(data))} dòng mẫu: {vn(sum(v > 0 for v in y))} dòng thật sự có bán, mô hình dự báo dương ở {vn(pos_pred)} dòng.",
                    f"WAPE trên mẫu = Σ|sai số| / Σ thật = {vn(err, 1)} / {vn(sum(y))} = <b>{vn(err / sum(y), 4)}</b> (WAPE toàn test = 0,9005)"])
            + "<p class='small'>Đây chỉ là 2.000 dòng đầu (vài mã đầu tiên theo thứ tự StockCode, Date) của test_predictions.parquet — file đầy đủ có 928.112 dòng.</p>")


def ex_intermittent_sample() -> str:
    data = rows("reports/intermittent_predictions_sample.csv")
    code = data[0]["StockCode"]
    sub = [r for r in data if r["StockCode"] == code][:120]
    g = lambda c: [float(r[c]) for r in sub]
    hp = js("reports/intermittent_models_report.json")["best_hyperparameters"]
    return (f"<p>120 ngày test đầu của mã <code>{code}</code>: cột xám là lượng bán thật, 3 đường là dự báo một bước của từng mô hình.</p>"
            + line_svg({"Croston": g("Croston_Pred"), "SBA": g("SBA_Pred"), "TSB": g("TSB_Pred")}, bars=g("DailyDemand"))
            + calc([f"Croston (α = {hp['croston']['alpha']}): chỉ cập nhật khi có bán → đường <b>nằm ngang</b> qua các chuỗi ngày 0.",
                    f"SBA (α = {hp['sba']['alpha']}): Croston × (1 − α/2) = × {hp['sba']['bias_correction']} → luôn thấp hơn Croston cùng α.",
                    f"TSB (α = {hp['tsb']['alpha']}, β = {hp['tsb']['beta']}): mỗi ngày 0 thì p ← (1−β)·p → dự báo <b>giảm dần</b>; ngày có bán thì p ← β + (1−β)·p và z ← α·y + (1−α)·z."]))


def ex_modeling_report() -> str:
    d = js("reports/modeling_report.json")
    ts = d["threshold_search_validation"]
    vals = [t["metrics"]["MAE"] for t in ts]
    best = min(range(len(ts)), key=lambda i: vals[i])
    vm = d["validation_metrics"]
    return ("<p><b>threshold_search_validation</b>: thử ngưỡng xác suất 0,10 → 0,90 trên validation, chọn ngưỡng có MAE thấp nhất:</p>"
            + bar_svg(vals, [f"{t['threshold']:.2f}" for t in ts], highlight=best, h=160)
            + table(["Mô hình", "MAE val", "WAPE val"], [[m["model"], vn(m["validation"]["MAE"], 4), vn(m["validation"]["WAPE"], 4)] for m in vm], {1, 2})
            + calc([f"selected_model = mô hình MAE val thấp nhất = <b>{d['selected_model']}</b>, ngưỡng {d['sale_probability_threshold']}",
                    f"test_metrics: MAE {vn(d['test_metrics']['MAE'], 4)} · RMSE {vn(d['test_metrics']['RMSE'], 2)} · WAPE <b>{vn(d['test_metrics']['WAPE'], 4)}</b> · R² {vn(d['test_metrics']['R2'], 4)}",
                    f"So mốc: luôn 0 → WAPE {vn(d['zero_baseline_test_metrics']['WAPE'], 4)}; Lag-1 → {vn(d['lag1_baseline_test_metrics']['WAPE'], 4)}",
                    "prediction_artifact = sha256 của tệp dự báo + 3 tập chia → bước sau so khớp để chắc chắn không dùng dự báo cũ."]))


def ex_weekly_report() -> str:
    d = js("reports/weekly_modeling_report.json")
    mp = d["models_performance"]
    body = [[("<b>" + k + "</b>" if k == d["selected_best_model_by_val_wape"] else k),
             vn(v["val"]["WAPE"], 4) if v.get("val") else "—", vn(v["test"]["WAPE"], 4), vn(v["test"]["MAE"], 2)] for k, v in mp.items()]
    s = d["weekly_dataset_summary"]
    return (table(["Phương pháp", "WAPE val", "WAPE test", "MAE test"], body, {1, 2, 3})
            + calc([f"Chọn theo WAPE validation → <b>{d['selected_best_model_by_val_wape']}</b>.",
                    f"Dòng Daily_…_SummedToWeekly không có val: chỉ là tham chiếu (cộng 7 dự báo ngày, mỗi ngày đã thấy dữ liệu đến hôm trước).",
                    f"Train/val/test: {vn(s['train_rows'])} / {vn(s['val_rows'])} / {vn(s['test_rows'])} dòng (mã × tuần); {vn(s['test_zero_demand_percentage'], 2)}% tuần test bán = 0."]))


def ex_intermittent_report() -> str:
    d = js("reports/intermittent_models_report.json")
    return (table(["Mô hình", "WAPE val", "WAPE test", "MAE test"],
                  [[k, vn(d["validation_wape"].get(k.lower(), float("nan")), 4) if k.lower() in d["validation_wape"] else "—", vn(v["WAPE"], 4), vn(v["MAE"], 3)] for k, v in d["test_metrics"].items()], {1, 2, 3})
            + calc([f"Tham số tốt nhất (lưới α ∈ {{0,05…0,30}}, β ∈ {{0,05…0,40}}, chọn theo WAPE val): {json.dumps(d['best_hyperparameters'], ensure_ascii=False)}"]))


def ex_inventory() -> str:
    d = js("reports/inventory_cost_report.json")
    sc = "Retail Standard (Cu=3.0, Co=1.0)"
    res = d["evaluation_results"][sc]
    best = d["lowest_test_cost_model_by_scenario"][sc]
    body = [[("<b>" + m + "</b>" if m == best else m), vn(v["total_cost"], 0), vn(v["total_underage_cost"], 0), vn(v["total_overage_cost"], 0), vn(v["volume_fill_rate_pct"], 2) + "%"]
            for m, v in sorted(res.items(), key=lambda kv: kv[1]["total_cost"])]
    pol = d["hurdle_newsvendor_validation_policies"][sc]
    return ("<p><b>Ví dụ một ô (mã, ngày)</b> với kịch bản Retail Standard (C<sub>u</sub> = 3, C<sub>o</sub> = 1):</p>"
            + calc(["Bán thật y = 10, chuẩn bị q = 6 → thiếu 4 → chi phí = 3 × 4 = <b>12</b>",
                    "Bán thật y = 10, chuẩn bị q = 14 → thừa 4 → chi phí = 1 × 4 = <b>4</b>",
                    "→ thiếu đắt gấp 3 lần thừa, nên nên chuẩn bị dư: phân vị tối ưu = C<sub>u</sub>/(C<sub>u</sub>+C<sub>o</sub>) = 0,75"])
            + f"<p>Cộng chi phí trên toàn bộ {vn(d['test_rows'])} ô test:</p>"
            + table(["Phương án", "Tổng chi phí", "Do thiếu", "Do thừa", "Fill rate"], body, {1, 2, 3, 4})
            + calc([f"Hurdle chọn trên validation: phân vị điều kiện {pol['conditional_quantile']}, ngưỡng xác suất {pol['prob_threshold']}, hệ số {pol['scale']} → q = 1[p ≥ {pol['prob_threshold']}] × {pol['scale']} × Q<sub>{pol['conditional_quantile']}</sub>(y | có bán)",
                    "Fill rate = 1 − Σ thiếu / Σ thật (tỷ lệ đơn vị được đáp ứng)."]))


def ex_fe_report() -> str:
    d = js("reports/feature_engineering_report.json")
    lf = d["low_frequency_filter"]
    sp = d["split"]
    return (calc([f"Lọc mã: {vn(lf['products_before'])} → <b>{vn(lf['products_after'])}</b> mã (bỏ {vn(lf['products_removed'])} mã có &lt; {lf['min_active_days_threshold']} ngày bán trong train)",
                  f"Dòng: {vn(lf['rows_before'])} → {vn(lf['rows_after'])}",
                  f"IsOutlierDemand: {vn(d['outlier_detection']['outlier_rows'])} dòng ({d['outlier_detection']['outlier_pct']}%) — chỉ để mô tả, không làm đặc trưng"])
            + table(["Tập", "Từ", "Đến", "Số dòng"], [[k, v["date_range"][0], v["date_range"][1], vn(v["rows"])] for k, v in sp.items()], {3})
            + f"<p>feature_columns ({len(d['feature_columns'])}): <code>{', '.join(d['feature_columns'])}</code></p>")


def ex_eda_report() -> str:
    d = js("reports/eda_report.json")
    return calc([f"rows = {vn(d['rows'])} giao dịch sạch · products = {vn(d['products'])} mã (gồm cả mã phí) · countries = {d['countries']}",
                 f"top_10pct_products_revenue_share = <b>{pct(d['top_10pct_products_revenue_share'])}</b>",
                 f"customer_id_missing_pct = {pct(d['customer_id_missing_pct'])} · khách định danh = {vn(d['identified_customer_count'])}",
                 f"Đỉnh tháng: lượng {d['monthly_quantity_peak']['period']}, doanh thu {d['monthly_revenue_peak']['period']} ({vn(d['monthly_revenue_peak']['revenue'], 0)})",
                 f"3 nước đầu chiếm {pct(d['country_revenue_concentration_top_3'])} doanh thu"])


def ex_preprocess_report() -> str:
    d = js("reports/preprocessing_report.json")
    ex = d["merchandise_code_exceptions"]
    return calc([f"source_rows {vn(d['source_rows'])} → clean_transaction_rows <b>{vn(d['clean_transaction_rows'])}</b> (loại {vn(d['total_removed_by_quality_steps'])})",
                 f"Tách nhánh hàng hóa: {vn(d['clean_transaction_rows'])} − {vn(d['service_or_fee_rows_excluded_from_demand_branch'])} dòng phí/dịch vụ = <b>{vn(d['product_transaction_rows'])}</b>",
                 f"Ngoại lệ được giữ: {ex['included']} · ngoại lệ bị loại: {ex['excluded']}",
                 f"daily_demand_rows_including_zero_sales = {vn(d['daily_demand_rows_including_zero_sales'])} (= số mã × số ngày trong kỳ)",
                 f"Khách thiếu ID sau làm sạch: {vn(d['missing_customer_id_after_cleaning'])} dòng — giữ nguyên, không điền."])


# ---------------------------------------------------------------------------
# Định nghĩa cột dùng chung
# ---------------------------------------------------------------------------
COLS_TX = [
    ("InvoiceNo", "Số hóa đơn (hóa đơn hủy bắt đầu bằng “C” đã bị loại)"),
    ("StockCode", "Mã hàng, đã viết hoa và bỏ khoảng trắng"),
    ("Description", "Mô tả hàng (thiếu thì điền mô tả phổ biến nhất của cùng mã)"),
    ("Quantity", "Số lượng trên dòng hóa đơn (> 0)"),
    ("InvoiceDate", "Thời điểm lập hóa đơn"),
    ("UnitPrice", "Đơn giá (> 0)"),
    ("CustomerID", "Mã khách; có thể trống (khách không định danh)"),
    ("Country", "Quốc gia của khách"),
    ("SourceSheet", "Sheet gốc trong Excel"),
    ("Revenue", "Quantity × UnitPrice"),
    ("Date", "Ngày (bỏ giờ) của InvoiceDate"),
    ("Year, Month, Day, DayOfWeek, WeekOfYear", "Thành phần lịch (DayOfWeek: 0 = thứ Hai)"),
]
COLS_DAILY = [
    ("StockCode, Date", "Khóa: một dòng cho mỗi mã hàng × mỗi ngày trong kỳ"),
    ("DailyDemand", "Tổng Quantity của mã trong ngày; <b>0</b> nếu không có giao dịch"),
    ("UnitPrice", "Đơn giá trung bình trong ngày; trống ở ngày bán = 0"),
    ("InvoiceCount", "Số hóa đơn khác nhau chứa mã trong ngày"),
    ("Year … WeekOfYear", "Thành phần lịch"),
]
COLS_SPLIT = COLS_DAILY + [
    ("IsHoliday", "1 nếu là ngày lễ ngân hàng UK (thư viện holidays)"),
    ("Lag_1 / 7 / 14 / 28", "Lượng bán ngày t−1 / t−7 / t−14 / t−28 của cùng mã"),
    ("RollingMean_7/14/28", "Trung bình lượng bán của 7/14/28 ngày <b>trước</b> t (t−w … t−1)"),
    ("RollingSum_7, RollingStd_28", "Tổng 7 ngày trước; độ lệch chuẩn 28 ngày trước"),
    ("DaysSinceLastSale", "Số ngày từ lần bán gần nhất <b>trước</b> t"),
    ("PriceLag_1, PriceChange", "Giá hôm qua (giá điền xuôi qua ngày không bán); chênh giá hôm qua − hôm kia"),
    ("InvoiceCountLag_1", "Số hóa đơn hôm qua"),
    ("DailyDemand_Log / _Sqrt / _Category / _IsHigh", "Biến đổi của mục tiêu — <b>không</b> được dùng làm đặc trưng"),
    ("IsOutlierDemand", "Cờ ngày bán vượt Q3 + 1,5·IQR của mã — chỉ mô tả"),
    ("TotalActiveDays, TotalQuantitySold, AvgUnitPrice, ProductCluster", "Thống kê toàn kỳ train + nhãn cụm — chỉ mô tả, bị loại khỏi mô hình để tránh rò rỉ"),
]
COLS_WEEKLY = [
    ("StockCode, WeekStart, WeekEnd", "Khóa: mã × tuần thứ Hai → Chủ nhật (chỉ tuần đủ 7 ngày)"),
    ("WeeklyDemand", "Tổng DailyDemand 7 ngày — mục tiêu dự báo"),
    ("UnitPrice, InvoiceCount, ActiveDaysInWeek", "Giá TB, tổng hóa đơn, số ngày có bán trong tuần (chỉ để mô tả)"),
    ("Lag_1W/2W/4W/8W", "Lượng tuần trước, 2, 4, 8 tuần trước"),
    ("RollingMean_4W/8W, RollingStd_4W, RollingSum_4W", "Thống kê trượt trên các tuần <b>trước</b>"),
    ("PriceLag_1W, InvoiceCountLag_1W", "Giá và số hóa đơn của tuần trước"),
    ("Year, Month, WeekOfYear", "Lịch của WeekStart (Year không dùng làm đặc trưng)"),
]

def fig(script: str, find: str, n: int, what: str) -> dict:
    return {"what": what, "steps": [{"t": "Đoạn code vẽ biểu đồ này:", "code": (script, find, n)}]}


DOCS: dict[str, dict] = {
    # ------------------------------------------------------------------ preprocess
    "data/processed/transactions_clean.parquet": {
        "what": "Bảng <b>giao dịch sạch</b>: mỗi dòng là một dòng hóa đơn hợp lệ. Là đầu vào của EDA và Apriori/bất thường.",
        "steps": [
            {"t": "Đọc cả 2 sheet Excel, gắn tên sheet nguồn.", "code": ("preprocess.py", "raw, sheet_names = load_workbook", 2)},
            {"t": "Đổi tên cột về một chuẩn chung (Invoice → InvoiceNo, Price → UnitPrice …).", "code": ("preprocess.py", "    columns = {", 11)},
            {"t": "Chuẩn hóa: cắt khoảng trắng, viết hoa mã và mô tả, ép kiểu số/ngày.", "code": ("preprocess.py", 'raw["InvoiceNo"] = raw["InvoiceNo"]', 8)},
            {"t": "Loại tuần tự: hóa đơn hủy → số lượng âm → giá ≤ 0 → dòng trùng hoàn toàn. Mỗi lần loại được ghi lại.", "code": ("preprocess.py", "    def remove(mask", 12)},
            {"t": "Điền mô tả thiếu bằng mô tả phổ biến nhất của cùng mã; loại dòng vẫn thiếu.", "code": ("preprocess.py", "description_by_code = (", 9)},
            {"t": "Tính Revenue và các cột lịch.", "code": ("preprocess.py", 'clean["Revenue"] = ', 7)},
            {"t": "Ghi ra parquet (và một bản CSV để xem).", "code": ("preprocess.py", 'clean.to_parquet(', 5)},
        ],
        "columns": COLS_TX,
        "read": ["File lớn (~1 triệu dòng) nên không lưu trong git. Chạy <code>preprocess.py</code> để sinh.",
                 "Còn chứa mã phí/dịch vụ (POST, M, DOT…). Nhánh dự báo lọc chúng bằng <code>is_merchandise_code</code>."],
    },
    "data/processed/product_daily_demand.parquet": {
        "what": "Bảng <b>nhu cầu sản phẩm × ngày</b>: mỗi mã hàng có đủ mọi ngày từ 01/12/2009 đến 09/12/2011. Đây là “xương sống” của toàn bộ phần dự báo.",
        "steps": [
            {"t": "Chỉ giữ dòng hàng hóa: mã có chữ số, cộng ngoại lệ DCGSSBOY/DCGSSGIRL, trừ C2, 22016, ADJUST2, TEST…, GIFT_…", "code": ("preprocess.py", "def is_merchandise_code", 6)},
            {"t": "Áp dụng bộ lọc lên giao dịch sạch.", "code": ("preprocess.py", "product_code = is_merchandise_code", 3)},
            {"t": "Gom theo (StockCode, Date): tổng số lượng, giá TB, số hóa đơn.", "code": ("preprocess.py", "    daily = (", 8)},
            {"t": "<b>Lấp lưới đầy đủ</b>: tạo mọi cặp mã × ngày; ô không có giao dịch → DailyDemand = 0, InvoiceCount = 0, giá để trống.", "code": ("preprocess.py", "    if not daily.empty:", 16)},
        ],
        "columns": COLS_DAILY,
        "read": ["3.488.819 dòng, trong đó 84,81% có DailyDemand = 0.",
                 "Số 0 nghĩa là <i>không ghi nhận bán</i> — dữ liệu không cho biết hết hàng hay không có nhu cầu."],
    },
    "reports/preprocessing_removals.csv": {
        "what": "Nhật ký <b>mỗi quy tắc làm sạch đã loại bao nhiêu dòng</b>, theo đúng thứ tự áp dụng.",
        "steps": [
            {"t": "Hàm <code>remove()</code> đếm số dòng khớp điều kiện, ghi vào danh sách <code>removals</code>, rồi bỏ các dòng đó.", "code": ("preprocess.py", "    def remove(mask", 5)},
            {"t": "Sáu quy tắc được gọi lần lượt.", "code": ("preprocess.py", 'remove(clean["InvoiceNo"]', 5)},
            {"t": "Danh sách được ghi ra CSV.", "code": ("preprocess.py", "pd.DataFrame(removals).to_csv", 1)},
        ],
        "columns": [("step", "Tên quy tắc"), ("removed_rows", "Số dòng bị loại ở bước này"), ("percent_of_source", "removed_rows / 1.067.371 × 100")],
        "example": ex_removals,
    },
    "reports/preprocessing_report.json": {
        "what": "Báo cáo tổng hợp tiền xử lý: số dòng qua từng giai đoạn, ngoại lệ mã hàng, giá trị thiếu.",
        "steps": [{"t": "Dict <code>report</code> được dựng ở cuối <code>main()</code> rồi ghi JSON.", "code": ("preprocess.py", "    report = {", 29)}],
        "columns": [("source_rows / clean_transaction_rows / product_transaction_rows", "Dòng gốc → sạch → nhánh hàng hóa"),
                    ("daily_demand_rows_including_zero_sales", "Số dòng của bảng sản phẩm × ngày"),
                    ("merchandise_code_exceptions", "Số dòng của từng mã ngoại lệ được giữ/loại"),
                    ("removal_steps", "Giống preprocessing_removals.csv"),
                    ("missing_values_before_cleaning", "Số và % ô trống của từng cột trước khi làm sạch")],
        "example": ex_preprocess_report,
    },
    # ------------------------------------------------------------------ eda
    "reports/monthly_sales.csv": {
        "what": "Tổng lượng bán, doanh thu và số hóa đơn <b>theo tháng</b> (từ mọi giao dịch sạch).",
        "steps": [
            {"t": "Gom giao dịch theo ngày.", "code": ("eda.py", '    daily = (', 1)},
            {"t": "Cộng dồn ngày → tháng (MS = đầu tháng) và tuần.", "code": ("eda.py", '    monthly = daily.resample("MS")', 2)},
            {"t": "Ghi CSV.", "code": ("eda.py", "monthly.to_csv", 1)},
        ],
        "columns": [("Date", "Ngày đầu tháng"), ("Quantity", "Tổng số lượng"), ("Revenue", "Tổng doanh thu"), ("Invoices", "Tổng số hóa đơn khác nhau của từng ngày, cộng lại")],
        "example": ex_monthly,
    },
    "reports/weekly_sales.csv": {
        "what": "Như monthly_sales.csv nhưng <b>theo tuần</b>.",
        "steps": [{"t": "Cộng dồn ngày → tuần kết thúc vào thứ Hai.", "code": ("eda.py", '    monthly = daily.resample("MS")', 2)},
                  {"t": "Ghi CSV.", "code": ("eda.py", "weekly.to_csv", 1)}],
        "columns": [("Date", "Ngày thứ Hai <b>cuối</b> tuần"), ("Quantity, Revenue, Invoices", "Tổng trong tuần")],
        "example": ex_weekly_sales,
    },
    "reports/product_summary.csv": {
        "what": "Xếp hạng <b>mã hàng theo doanh thu</b>.",
        "steps": [{"t": "Gom theo StockCode, sắp xếp doanh thu giảm dần.", "code": ("eda.py", '    products = (', 1)},
                  {"t": "Tính tỷ trọng doanh thu của 10% mã đầu.", "code": ("eda.py", '    top_product_count =', 1)}],
        "columns": [("StockCode", "Mã"), ("Transactions", "Số hóa đơn khác nhau chứa mã"), ("Quantity", "Tổng số lượng"), ("Revenue", "Tổng doanh thu")],
        "example": ex_product_summary,
    },
    "reports/customer_summary.csv": {
        "what": "Tổng hợp <b>theo khách hàng đã định danh</b>, sắp theo doanh thu.",
        "steps": [{"t": "Bỏ dòng không có CustomerID rồi gom theo khách.", "code": ("eda.py", '    identified_transactions =', 2)}],
        "columns": [("CustomerID", "Mã khách"), ("InvoiceCount", "Số hóa đơn"), ("Quantity, Revenue", "Tổng số lượng, doanh thu"), ("FirstPurchase, LastPurchase", "Ngày mua đầu / cuối")],
        "example": ex_customer,
    },
    "reports/country_summary.csv": {
        "what": "Tổng hợp <b>theo quốc gia</b> và tỷ trọng doanh thu.",
        "steps": [{"t": "Gom theo Country, tính RevenueShare.", "code": ("eda.py", '    countries = (', 2)}],
        "columns": [("Country", "Quốc gia"), ("Transactions", "Số hóa đơn"), ("Customers", "Số khách định danh"), ("Quantity, Revenue", "Tổng"), ("RevenueShare", "Revenue / tổng doanh thu mọi nước")],
        "example": ex_country,
    },
    "reports/eda_report.json": {
        "what": "Các con số tóm tắt của EDA: quy mô dữ liệu, phân bố số lượng/giá, top mã/khách/nước, đỉnh doanh thu.",
        "steps": [{"t": "Dict <code>report</code> gom các chỉ số.", "code": ("eda.py", '    report = {', 13)}],
        "columns": [("quantity_distribution / unit_price_distribution", "count, mean, std, min, phân vị 50/90/95/99%, max"),
                    ("top_10_*", "10 mã / khách / nước đứng đầu theo doanh thu"),
                    ("customer_revenue_quantiles", "Phân vị doanh thu mỗi khách")],
        "example": ex_eda_report,
    },
    # ------------------------------------------------------------------ mining
    "reports/daily_anomalies.csv": {
        "what": "Mỗi dòng là <b>một ngày có giao dịch</b> (604 ngày). File cho biết tổng lượng bán / doanh thu ngày đó, mức “bình thường” gần đây (trung vị), và 3 cờ bất thường.",
        "steps": [
            {"t": "Nguồn: giao dịch sạch (gồm cả mã phí). Gom theo ngày → TotalQuantity, TotalRevenue, InvoiceCount. Ngày không có giao dịch (thường là thứ Bảy) <b>không</b> có dòng.", "code": ("mining.py", '    daily = (', 2)},
            {"t": "Mức nền = <b>trung vị của 28 dòng trước đó</b> (rolling 28, cần tối thiểu 7, rồi <code>shift(1)</code> để không tính chính ngày đang xét).", "code": ("mining.py", '    daily["QuantityRollingMedian28"]', 2)},
            {"t": "Tỷ lệ = giá trị ngày / trung vị. Gắn cờ nếu tỷ lệ ≥ 3 (cao bất thường) hoặc ≤ 0,33 (thấp bất thường).", "code": ("mining.py", '    for value_column, baseline_column, flag_column in', 3)},
            {"t": "Cờ thứ ba: Isolation Forest trên log(1+x) của 3 chỉ số, contamination = 2% (≈ 2% số ngày bị gắn). Fit trên toàn kỳ → chỉ dùng hồi cứu.", "code": ("mining.py", '    anomaly_features =', 3)},
            {"t": "Gọi hàm và ghi CSV.", "code": ("mining.py", '    anomalies = detect_anomalies(transactions)', 2)},
        ],
        "columns": [
            ("Date", "Ngày có giao dịch"),
            ("TotalQuantity", "Tổng số lượng mọi dòng hóa đơn trong ngày"),
            ("TotalRevenue", "Tổng doanh thu trong ngày"),
            ("InvoiceCount", "Số hóa đơn khác nhau"),
            ("QuantityRollingMedian28", "Trung vị TotalQuantity của tối đa 28 ngày có giao dịch <b>trước</b> đó (trống nếu &lt; 7 ngày)"),
            ("RevenueRollingMedian28", "Tương tự cho doanh thu"),
            ("QuantityAnomaly", "True nếu TotalQuantity / trung vị ≥ 3 hoặc ≤ 0,33"),
            ("RevenueAnomaly", "True nếu TotalRevenue / trung vị ≥ 3 hoặc ≤ 0,33"),
            ("IsolationForestAnomaly", "True nếu Isolation Forest coi ngày này là điểm lạ"),
        ],
        "example": ex_daily_anomalies,
        "read": ["Cờ = “cần xem lại”, không phải “dữ liệu sai”. Không có dòng nào bị xóa.",
                 "Dùng trung vị thay trung bình vì trung vị ít bị kéo bởi vài ngày cực lớn.",
                 "Cửa sổ đếm theo <b>ngày có giao dịch</b>, không theo ngày lịch."],
    },
    "reports/anomaly_report.json": {
        "what": "Tóm tắt số cờ bất thường ở cấp ngày và cấp sản phẩm, kèm 10 ngày có lượng bán lớn nhất.",
        "steps": [{"t": "Đếm cờ từ bảng ngày và bảng sản phẩm.", "code": ("mining.py", "    report = {", 13)}],
        "columns": [("quantity_rule_anomalies / revenue_rule_anomalies", "Số ngày bị cờ theo quy tắc tỷ lệ"),
                    ("isolation_forest_anomalies", "Số ngày bị cờ theo Isolation Forest"),
                    ("product_demand_anomalies / product_demand_positive_rows", "Số dòng mã × ngày bị cờ / tổng dòng có bán"),
                    ("top_quantity_days", "10 ngày tổng lượng lớn nhất"), ("threshold", "Mô tả ngưỡng")],
        "example": ex_anomaly_report,
    },
    "reports/product_demand_anomalies.parquet": {
        "what": "Cờ bất thường <b>cấp sản phẩm</b>: với từng mã, ngày bán nào vượt hẳn so với các ngày bán trước của chính mã đó.",
        "steps": [
            {"t": "Chỉ lấy hàng hóa, gom (StockCode, Date) → DailyDemand. Chỉ có ngày <b>có bán</b> (không lấp 0).", "code": ("mining.py", '    product = transactions[is_merchandise_code', 2)},
            {"t": "Với mỗi mã: lấy chuỗi ngày có bán, tính Q1, Q3 của tối đa 90 lần bán trước (cần ≥ 12), cờ nếu lượng &gt; Q3 + 1,5 × (Q3 − Q1).", "code": ("mining.py", "def _robust_positive_flags", 8)},
            {"t": "Ghi parquet.", "code": ("mining.py", "product_daily.to_parquet", 1)},
        ],
        "columns": [("StockCode, Date", "Khóa"), ("DailyDemand", "Lượng bán (&gt; 0)"), ("DemandAnomaly", "True nếu vượt ngưỡng Tukey"), ("AnomalyMethod", "Mô tả phương pháp")],
        "read": ["41.138 cờ trên 529.790 dòng có bán (7,77%)."],
    },
    "reports/association_rules.csv": {
        "what": "Toàn bộ <b>5.187 luật đồng mua</b> dạng “mua A thì thường mua B”, tìm bằng Apriori trên 39.516 hóa đơn.",
        "steps": [
            {"t": "Chỉ lấy hàng hóa (bỏ mã phí) để tạo giỏ.", "code": ("mining.py", '    transactions = transactions[', 2)},
            {"t": "Mỗi hóa đơn → một <b>tập</b> mã (mua 2 lần cùng mã vẫn tính 1).", "code": ("mining.py", '    baskets = [', 2)},
            {"t": "Đếm tần suất từng mã, giữ mã có support ≥ 0,5%.", "code": ("mining.py", "for basket in baskets:\n        for item in basket:", 4)},
            {"t": "Tạo cặp ứng viên từ các mã phổ biến; đếm số giỏ chứa mỗi cặp; giữ cặp có support ≥ 0,5%. (max_len = 2 → chỉ xét cặp)", "code": ("mining.py", '        if itemset_size == 2:', 8)},
            {"t": "Sinh luật A → B và B → A từ mỗi cặp; giữ nếu confidence ≥ 15%; lift = confidence / support(B).", "code": ("mining.py", '    for itemset, itemset_support in support.items():', 16)},
            {"t": "Gọi với ngưỡng thực tế và ghi CSV.", "code": ("mining.py", '    rules = apriori_rules(', 3)},
        ],
        "columns": [("antecedent", "Vế trái A (danh sách mã)"), ("consequent", "Vế phải B"),
                    ("support", "n<sub>AB</sub> / N — tỷ lệ hóa đơn có cả A và B"),
                    ("confidence", "n<sub>AB</sub> / n<sub>A</sub> — trong giỏ có A, bao nhiêu % có B"),
                    ("lift", "confidence / (n<sub>B</sub>/N) — &gt; 1 là đi cùng nhau nhiều hơn ngẫu nhiên")],
        "example": ex_assoc_csv,
        "read": ["Luật chỉ thể hiện <b>đồng xuất hiện</b>, không phải quan hệ nhân quả."],
    },
    "reports/association_rules.json": {
        "what": "Cùng các luật như CSV, kèm tham số và 3 bảng xếp hạng (lift, confidence, support) chỉ lấy luật support ≥ 1%.",
        "steps": [{"t": "Lọc luật support ≥ 1% rồi lấy top 10 theo từng tiêu chí.", "code": ("mining.py", '    interpretable_rules = [', 4)},
                  {"t": "Dựng và ghi report.", "code": ("mining.py", '    report = {', 9)}],
        "columns": [("invoice_count", "N = số giỏ"), ("min_support, min_confidence, max_itemset_length", "Tham số Apriori"),
                    ("rules", "Toàn bộ luật"), ("top_by_lift / top_by_confidence / top_by_support", "Top 10 trong luật support ≥ 1%")],
        "example": ex_assoc_json,
    },
    # ------------------------------------------------------------------ feature engineering
    "data/model/train.parquet": {
        "what": "Tập <b>huấn luyện</b> (01/12/2009 → 30/11/2010): bảng sản phẩm × ngày của 3.268 mã, kèm đặc trưng.",
        "steps": [
            {"t": "Đọc bảng sản phẩm × ngày, sắp theo (mã, ngày).", "code": ("feature_engineering.py", "df = pd.read_parquet(INPUT_FILE)", 3)},
            {"t": "Cờ ngày lễ UK.", "code": ("feature_engineering.py", "def add_holiday_flag", 12)},
            {"t": "Chỉ giữ mã có ≥ 10 ngày bán <b>trong train</b>.", "code": ("feature_engineering.py", "def filter_low_frequency", 23)},
            {"t": "Đặc trưng lịch sử: Lag và Rolling đều tính trên chuỗi đã <code>shift(1)</code> → chỉ thấy quá khứ.", "code": ("feature_engineering.py", 'df["Lag_1"] = demand.shift(1)', 13)},
            {"t": "Số ngày từ lần bán gần nhất.", "code": ("feature_engineering.py", 'df["_sd"] =', 4)},
            {"t": "Giá: điền xuôi qua ngày không bán, rồi lùi 1 ngày.", "code": ("feature_engineering.py", 'df["_pf"] = df.groupby(g)["UnitPrice"]', 9)},
            {"t": "Cắt theo ngày: ≤ 30/11/2010 là train.", "code": ("feature_engineering.py", 'train = df[df["Date"] <= TRAIN_END]', 3)},
            {"t": "Thêm thống kê sản phẩm từ train (chỉ mô tả) và ghi file.", "code": ("feature_engineering.py", 'pd.concat([train, val, test], ignore_index=True).sort_values(', 6)},
        ],
        "columns": COLS_SPLIT,
        "read": ["1.192.820 dòng. modeling.py lấy mẫu 250.000 dòng (sau khi bỏ dòng thiếu Lag_1) để huấn luyện."],
    },
    "data/model/val.parquet": {
        "what": "Tập <b>validation</b> (01/12/2010 → 28/02/2011) — dùng để chọn mô hình, ngưỡng, tham số. Cùng cấu trúc với train.",
        "steps": [{"t": "Cắt theo ngày.", "code": ("feature_engineering.py", 'train = df[df["Date"] <= TRAIN_END]', 3)}],
        "columns": COLS_SPLIT, "read": ["294.120 dòng."],
    },
    "data/model/test.parquet": {
        "what": "Tập <b>test</b> (01/03/2011 → 09/12/2011) — chỉ dùng để chấm điểm cuối cùng. Cùng cấu trúc với train.",
        "steps": [{"t": "Cắt theo ngày.", "code": ("feature_engineering.py", 'train = df[df["Date"] <= TRAIN_END]', 3)}],
        "columns": COLS_SPLIT, "read": ["928.112 dòng; 81,85% có DailyDemand = 0."],
    },
    "data/model/features_full.parquet": {
        "what": "Gộp train + val + test thành một bảng (cùng cột), sắp theo mã và ngày — tiện để tra cứu.",
        "steps": [{"t": "Nối 3 tập và ghi.", "code": ("feature_engineering.py", 'pd.concat([train, val, test], ignore_index=True).sort_values(', 3)}],
        "columns": COLS_SPLIT,
    },
    "reports/feature_engineering_report.json": {
        "what": "Báo cáo bước đặc trưng: lọc mã, cờ ngoại lai, khoảng ngày và số dòng từng tập, phân bố lượng bán, danh sách đặc trưng.",
        "steps": [{"t": "Dựng report.", "code": ("feature_engineering.py", '"feature_columns": sorted', 6)}],
        "columns": [("low_frequency_filter", "Số mã/dòng trước và sau lọc"), ("outlier_detection", "Số dòng IsOutlierDemand"),
                    ("split", "Khoảng ngày + số dòng mỗi tập"), ("demand_distribution_by_split", "Thống kê DailyDemand từng tập"),
                    ("feature_columns", "Các cột có thể làm đặc trưng")],
        "example": ex_fe_report,
    },
    # ------------------------------------------------------------------ clustering
    "data/processed/product_clusters.csv": {
        "what": "Mỗi dòng là <b>một mã hàng</b> (3.268 mã) với 4 chỉ số tính trên train và nhãn cụm K-Means.",
        "steps": [
            {"t": "Gom train theo mã → 4 chỉ số.", "code": ("clustering.py", "def build_clustering_features", 13)},
            {"t": "Chuẩn hóa z-score (StandardScaler).", "code": ("clustering.py", "    scaler = StandardScaler()", 2)},
            {"t": "Thử k = 2..8 để vẽ Elbow/Silhouette.", "code": ("clustering.py", "def evaluate_k_range", 14)},
            {"t": "Fit K-Means k = 3, rồi <b>đánh số lại</b> cụm theo AvgDailyDemand tăng dần và gán tên.", "code": ("clustering.py", "    kmeans = KMeans(n_clusters=n_clusters", 20)},
            {"t": "Ghi parquet + CSV.", "code": ("clustering.py", "clustered_df.to_parquet", 2)},
        ],
        "columns": [("StockCode", "Mã hàng"), ("AvgDailyDemand", "Trung bình lượng bán/ngày trên train (kể cả ngày 0)"),
                    ("ActiveDays", "Số ngày có bán trong train"), ("AvgUnitPrice", "Giá trung bình (ngày có bán)"),
                    ("DemandStd", "Độ lệch chuẩn lượng bán/ngày"), ("ProductCluster", "0, 1, 2 (tăng theo mức bán)"), ("ClusterName", "Tên mô tả cụm")],
        "example": ex_clusters,
        "read": ["Nhãn cụm chỉ để <b>mô tả</b>, không đưa vào mô hình dự báo (tránh rò rỉ)."],
    },
    "data/processed/product_clusters.parquet": {
        "what": "Bản parquet của product_clusters.csv (cùng nội dung) — mở bản CSV để xem.",
        "steps": [{"t": "Ghi parquet + CSV.", "code": ("clustering.py", "clustered_df.to_parquet", 2)}],
    },
    "reports/clustering_report.json": {
        "what": "Kết quả chọn số cụm và hồ sơ từng cụm.",
        "steps": [{"t": "Hồ sơ cụm: số mã, %, và mean/std/min/max của 4 chỉ số.", "code": ("clustering.py", '        cluster_profiles[f"cluster_{cluster_id}"]', 15)},
                  {"t": "Dựng report.", "code": ("clustering.py", "    report = {", 14)}],
        "columns": [("elbow_inertias", "Tổng bình phương khoảng cách tới tâm cụm, theo k"), ("silhouette_scores", "Độ tách cụm, theo k"), ("cluster_profiles", "Hồ sơ 3 cụm")],
        "example": ex_clustering_report,
    },
    # ------------------------------------------------------------------ modeling
    "data/model/predictions/test_predictions.parquet": {
        "what": "Dự báo của mô hình ngày được chọn cho <b>mọi</b> dòng test (928.112 dòng). Là đầu vào của dự báo tuần, mô hình gián đoạn, mô phỏng tồn kho.",
        "steps": [
            {"t": "Bỏ dòng thiếu Lag_1, lấy mẫu 250.000 dòng train.", "code": ("modeling.py", '    train = train.dropna(subset=["Lag_1"])', 4)},
            {"t": "Chọn 19 đặc trưng: loại mọi cột trong DROP (mục tiêu, giá/hóa đơn cùng ngày, thống kê toàn kỳ, nhãn cụm…).", "code": ("modeling.py", 'DROP = {', 1)},
            {"t": "TwoStageDemand: một bộ phân loại “có bán?” + một bộ hồi quy “bán bao nhiêu” (chỉ học trên dòng có bán).", "code": ("modeling.py", '    hurdle_classifier = make_pipeline(', 6)},
            {"t": "Dò ngưỡng xác suất trên validation.", "code": ("modeling.py", '    for threshold in SALE_THRESHOLDS:', 8)},
            {"t": "Huấn luyện 4 mô hình còn lại, chọn mô hình MAE validation nhỏ nhất.", "code": ("modeling.py", '    for name, estimator in regression_candidates().items():', 10)},
            {"t": "Dự báo test: (p ≥ 0,75) × lượng dự báo; ghi parquet + 2.000 dòng mẫu CSV.", "code": ("modeling.py", '    if best == "TwoStageDemand":', 9)},
        ],
        "columns": [("StockCode, Date", "Khóa"), ("DailyDemand", "Lượng bán thật"), ("PredictedDemand", "Dự báo (≥ 0)")],
    },
    "data/model/predictions/test_predictions_sample.csv": {
        "what": "2.000 dòng đầu của test_predictions.parquet — để xem nhanh dự báo ngày so với thực tế.",
        "steps": [
            {"t": "Dự báo hai giai đoạn: chỉ đưa ra số dương khi xác suất có bán ≥ ngưỡng.", "code": ("modeling.py", '    if best == "TwoStageDemand":', 2)},
            {"t": "Lấy 2.000 dòng đầu ghi CSV.", "code": ("modeling.py", '    out = test[["StockCode", "Date", TARGET]]', 4)},
        ],
        "columns": [("StockCode, Date", "Khóa"), ("DailyDemand", "Lượng bán thật"), ("PredictedDemand", "Dự báo của TwoStageDemand")],
        "example": ex_test_pred_sample,
    },
    "reports/modeling_report.json": {
        "what": "Báo cáo dự báo ngày: đặc trưng, kết quả validation của mọi mô hình, ngưỡng, điểm test và các mốc đối chứng.",
        "steps": [
            {"t": "Hàm tính chỉ số MAE, RMSE, WAPE, R².", "code": ("modeling.py", "def metrics", 4)},
            {"t": "Mốc đối chứng: luôn 0 và Lag-1.", "code": ("modeling.py", '    baseline = np.maximum(0, test["Lag_1"]', 4)},
            {"t": "Ghi report + dấu vân tay tệp dự báo.", "code": ("modeling.py", '    report = {', 6)},
        ],
        "columns": [("features", "19 đặc trưng"), ("validation_metrics", "MAE/RMSE/WAPE/R² validation của từng mô hình"),
                    ("threshold_search_validation", "MAE theo từng ngưỡng xác suất"), ("test_metrics", "Điểm test của mô hình chọn"),
                    ("zero_baseline_*, lag1_baseline_*", "Điểm của mốc đối chứng"), ("prediction_artifact", "sha256 tệp dự báo + các tập chia")],
        "example": ex_modeling_report,
    },
    # ------------------------------------------------------------------ weekly
    "data/model/weekly_train.parquet": {
        "what": "Tập train <b>theo tuần</b>: mỗi dòng là một mã × một tuần thứ Hai → Chủ nhật đủ 7 ngày.",
        "steps": [
            {"t": "Giữ đúng 3.268 mã như dự báo ngày.", "code": ("weekly_forecasting.py", "    train_active = (", 7)},
            {"t": "Gắn WeekStart (thứ Hai) và WeekEnd.", "code": ("weekly_forecasting.py", 'daily_df["WeekStart"] =', 2)},
            {"t": "Cộng 7 ngày → WeeklyDemand; bỏ tuần thiếu ngày.", "code": ("weekly_forecasting.py", "    weekly_df = (", 14)},
            {"t": "Đặc trưng lag/rolling theo tuần, đều lùi ≥ 1 tuần.", "code": ("weekly_forecasting.py", 'weekly_df["Lag_1W"]', 16)},
            {"t": "Chia: tuần phải nằm <b>trọn</b> trong khoảng của tập.", "code": ("weekly_forecasting.py", "    train_mask = ", 8)},
        ],
        "columns": COLS_WEEKLY, "read": ["163.400 dòng."],
    },
    "data/model/weekly_val.parquet": {"what": "Tập validation theo tuần (39.216 dòng).", "steps": [{"t": "Chia tập.", "code": ("weekly_forecasting.py", "    train_mask = ", 8)}], "columns": COLS_WEEKLY},
    "data/model/weekly_test.parquet": {"what": "Tập test theo tuần (127.452 dòng).", "steps": [{"t": "Chia tập.", "code": ("weekly_forecasting.py", "    train_mask = ", 8)}], "columns": COLS_WEEKLY},
    "reports/weekly_modeling_report.json": {
        "what": "So sánh các mô hình dự báo tuần và mốc đối chứng.",
        "steps": [
            {"t": "Mốc: Lag-1W và trung bình 8 tuần.", "code": ("weekly_forecasting.py", 'results["Lag1W_Baseline"]', 8)},
            {"t": "TwoStageWeekly: phân loại + hồi quy, dò ngưỡng trên validation.", "code": ("weekly_forecasting.py", "    w_clf = make_pipeline", 32)},
            {"t": "Ridge, RF, HistGB, XGBoost.", "code": ("weekly_forecasting.py", "    models = {", 24)},
            {"t": "Chọn theo WAPE validation.", "code": ("weekly_forecasting.py", "candidate_models =", 2)},
            {"t": "Tham chiếu: cộng 7 dự báo ngày (kiểm tra khớp khóa trước).", "code": ("weekly_forecasting.py", '    if daily_predictions is not None:', 19)},
        ],
        "columns": [("weekly_dataset_summary", "Số dòng, khoảng tuần, % tuần bán 0"), ("models_performance", "val/test của từng phương pháp"),
                    ("selected_best_model_by_val_wape", "Mô hình được chọn"), ("qa_remediations_applied", "Các chỉnh sửa chống rò rỉ")],
        "example": ex_weekly_report,
    },
    # ------------------------------------------------------------------ intermittent
    "data/model/predictions/intermittent_test_predictions.parquet": {
        "what": "Dự báo Croston, SBA, TSB cho mọi dòng test — TSB được dùng lại trong mô phỏng tồn kho.",
        "steps": [
            {"t": "Croston/SBA: chỉ cập nhật kích cỡ z và khoảng cách p khi có bán; dự báo = z/p (SBA × (1 − α/2)).", "code": ("intermittent_models.py", "def croston_forecast", 28)},
            {"t": "TSB: cập nhật xác suất có bán p mỗi ngày; dự báo = p × z.", "code": ("intermittent_models.py", "def tsb_forecast", 25)},
            {"t": "Dò α (và β) trên validation theo WAPE.", "code": ("intermittent_models.py", 'def select_croston_alpha(', 27)},
            {"t": "Chạy trên test, kiểm tra khớp test.parquet, ghi file.", "code": ("intermittent_models.py", "test_aligned = daily_df.loc", 10)},
        ],
        "columns": [("StockCode, Date, DailyDemand", "Khóa + thật"), ("Croston_Pred, SBA_Pred, TSB_Pred", "Dự báo một bước của từng mô hình")],
    },
    "reports/intermittent_predictions_sample.csv": {
        "what": "1.000 dòng đầu của dự báo Croston/SBA/TSB (vài mã đầu, mỗi mã 284 ngày test).",
        "steps": [{"t": "Mỗi mô hình đi qua toàn bộ chuỗi train → val → test của từng mã, dự báo ngày t trước rồi mới cập nhật bằng giá trị thật.", "code": ("intermittent_models.py", "def tsb_forecast", 25)},
                  {"t": "Lấy 1.000 dòng, làm tròn 3 chữ số.", "code": ("intermittent_models.py", "sample_df = test_aligned.head(1000)", 6)}],
        "columns": [("StockCode, Date", "Khóa"), ("DailyDemand", "Thật"), ("Croston_Pred, SBA_Pred, TSB_Pred", "Dự báo")],
        "example": ex_intermittent_sample,
    },
    "reports/intermittent_models_report.json": {
        "what": "Tham số tốt nhất và điểm test của Croston, SBA, TSB, so với mô hình ngày và Lag-1.",
        "steps": [{"t": "Dựng report.", "code": ("intermittent_models.py", "    report = {", 27)}],
        "columns": [("best_hyperparameters", "α (và β) chọn trên validation"), ("validation_wape", "WAPE val tốt nhất"), ("test_metrics", "Điểm test, kèm TwoStageDemand và Lag-1 để so")],
        "example": ex_intermittent_report,
    },
    # ------------------------------------------------------------------ inventory
    "reports/inventory_cost_report.json": {
        "what": "Mô phỏng: nếu dùng dự báo làm lượng chuẩn bị thì <b>tốn bao nhiêu</b> do thiếu hàng và thừa hàng, ở 4 kịch bản chi phí giả định.",
        "steps": [
            {"t": "Hàm chi phí: thiếu × C<sub>u</sub> + thừa × C<sub>o</sub>, kèm stockout rate, service level, fill rate.", "code": ("inventory_cost.py", "def calculate_inventory_cost", 43)},
            {"t": "4 kịch bản (C<sub>u</sub>, C<sub>o</sub>).", "code": ("inventory_cost.py", "    scenarios = {", 22)},
            {"t": "Quantile 0,75 / 0,90 không điều kiện.", "code": ("inventory_cost.py", '    step(2, 5, "Huấn luyện mô hình phân vị 75% và 90%")', 14)},
            {"t": "Hurdle: xác suất có bán + phân vị lượng bán khi có bán (0,5/0,75/0,9).", "code": ("inventory_cost.py", '    step(3, 5, "Học khả năng có bán và lượng hàng cần chuẩn bị khi có bán")', 24)},
            {"t": "Mỗi kịch bản: dò (phân vị, ngưỡng, hệ số) trên validation để tối thiểu chi phí, rồi chấm mọi phương án trên test.", "code": ("inventory_cost.py", "for s_name, s_cfg in scenarios.items():", 33)},
            {"t": "Tìm phương án rẻ nhất, ghi report.", "code": ("inventory_cost.py", "    cheapest_models = {", 19)},
        ],
        "columns": [("scenarios_definition", "C<sub>u</sub>, C<sub>o</sub>, mô tả"), ("hurdle_newsvendor_validation_policies", "Chính sách Hurdle chọn trên val"),
                    ("evaluation_results", "Chi phí + chỉ số dịch vụ của từng phương án × kịch bản"), ("lowest_test_cost_model_by_scenario", "Phương án rẻ nhất")],
        "example": ex_inventory,
        "read": ["Chi phí là <b>giả định</b> — kết quả so sánh tương đối, không phải tiền thật."],
    },
}

# Biểu đồ
DOCS.update({
    "reports/figures/monthly_revenue.png": fig("eda.py", '    monthly["Revenue"].plot', 1, "Doanh thu theo tháng (từ monthly_sales.csv)."),
    "reports/figures/monthly_quantity.png": fig("eda.py", '    monthly["Quantity"].plot', 1, "Số lượng bán theo tháng."),
    "reports/figures/weekly_quantity.png": fig("eda.py", '    weekly["Quantity"].plot', 1, "Số lượng bán theo tuần (tuần kết thúc thứ Hai)."),
    "reports/figures/country_revenue_top10.png": fig("eda.py", '    countries.head(10).sort_values', 1, "10 quốc gia doanh thu cao nhất."),
    "reports/figures/customer_revenue_distribution.png": fig("eda.py", "revenue_cap =", 2, "Phân bố doanh thu mỗi khách, cắt ở phân vị 99% để nhìn rõ phần đông."),
    "reports/figures/association_rules_support_lift.png": fig("mining.py", '        ax.scatter(rules_df["support"]', 1, "Mỗi điểm là một luật: trục ngang support, trục dọc lift. Luật lift cao thường có support thấp."),
    "reports/figures/daily_quantity_anomalies.png": fig("mining.py", '    ax.plot(anomalies["Date"], anomalies["TotalQuantity"]', 4, "Tổng lượng bán theo ngày; chấm đỏ = QuantityAnomaly."),
    "reports/figures/daily_revenue_anomalies.png": fig("mining.py", '    ax.plot(anomalies["Date"], anomalies["TotalRevenue"]', 4, "Doanh thu theo ngày; chấm đỏ = RevenueAnomaly."),
    "reports/figures/cluster_selection.png": fig("clustering.py", '    axes[0].plot(cluster_counts', 6, "Trái: Elbow (inertia theo k). Phải: Silhouette theo k."),
    "reports/figures/demand_forecast_test.png": fig("modeling.py", '    plot_daily = out.groupby', 2, "Tổng lượng bán thật vs tổng dự báo của mọi mã, theo từng ngày test."),
    "reports/figures/weekly_model_comparison.png": fig("weekly_forecasting.py", "fig, axes = plt.subplots(1, 3, figsize=(16", 18, "WAPE, R², MAE test của từng phương pháp tuần."),
    "reports/figures/intermittent_models_comparison.png": fig("intermittent_models.py", "fig, axes = plt.subplots(1, 3, figsize=(15", 18, "WAPE, MAE, RMSE test của Croston, SBA, TSB, TwoStageDemand, Lag-1."),
    "reports/figures/inventory_cost_scenarios.png": fig("inventory_cost.py", "fig, axes = plt.subplots(2, 2", 13, "Tổng chi phí từng phương án ở 4 kịch bản; cột viền đen = rẻ nhất."),
    "reports/figures/service_level_tradeoff.png": fig("inventory_cost.py", "std_res = ", 22, "Kịch bản Retail: tổng chi phí vs fill rate — chuẩn bị nhiều hơn thì đáp ứng tốt hơn nhưng tốn chi phí thừa."),
})


def build_docs() -> dict[str, dict]:
    """Phân giải đoạn code và chạy ví dụ; trả về dict có thể JSON hóa."""
    cache: dict[str, list[str]] = {}
    out = {}
    for path, doc in DOCS.items():
        d = {k: v for k, v in doc.items() if k not in ("steps", "example")}
        steps = []
        for st in doc.get("steps", []):
            item = {"t": st["t"]}
            if "code" in st:
                script, find, n = st["code"]
                lines = cache.setdefault(script, (ROOT / script).read_text(encoding="utf-8").splitlines())
                text = "\n".join(lines)
                pos = text.find(find)
                if pos < 0:
                    raise ValueError(f"Không tìm thấy đoạn code {find!r} trong {script} (cho {path})")
                start = text.count("\n", 0, pos) + 1
                item["code"] = {"file": script, "start": start, "n": n, "src": "\n".join(lines[start - 1: start - 1 + n])}
            steps.append(item)
        d["steps"] = steps
        if "example" in doc:
            try:
                d["example"] = doc["example"]()
            except Exception as exc:  # dữ liệu chưa có → bỏ ví dụ, không làm hỏng trang
                d["example"] = f"<p class='small'>Chưa tạo được ví dụ ({exc}).</p>"
        out[path] = d
    return out
