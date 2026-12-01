"""API cho giao diện demo React (thư mục web/).

Chạy:   uv run python api.py        → mở http://localhost:8000
(Lần đầu cần build giao diện: cd web && npm install && npm run build)

Mỗi endpoint đọc đúng file mà pipeline sinh ra. /api/forecast/predict dùng lại đúng mô hình
TwoStageDemand của modeling.py (cùng mẫu, cùng seed) — được huấn luyện sẵn khi server khởi động.
"""

from __future__ import annotations

import ast
import json
import math
import os
import subprocess
import sys
import threading
from datetime import datetime
from functools import cache
from pathlib import Path

import numpy as np
import pandas as pd
import uvicorn
from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from feature_engineering import FEATURES, MIN_ACTIVE_DAYS, TRAIN_END, VAL_END

ROOT = Path(__file__).resolve().parent
REPORT = ROOT / "reports"
PROCESSED = ROOT / "data" / "processed"
MODEL = ROOT / "data" / "model"
WEB = ROOT / "web" / "dist"

PIPELINE = [
    {"script": "preprocess.py", "title": "Tiền xử lý", "page": "preprocess",
     "reads": ["online_retail_II.xlsx"], "writes": ["transactions_clean.parquet", "product_daily_demand.parquet", "preprocessing_report.json"]},
    {"script": "eda.py", "title": "Khám phá dữ liệu (EDA)", "page": "eda",
     "reads": ["transactions_clean.parquet"], "writes": ["monthly_sales.csv", "weekly_sales.csv", "product_summary.csv", "country_summary.csv", "eda_report.json"]},
    {"script": "feature_engineering.py", "title": "Đặc trưng & chia tập", "page": "features",
     "reads": ["product_daily_demand.parquet"], "writes": ["train.parquet", "val.parquet", "test.parquet", "feature_engineering_report.json"]},
    {"script": "clustering.py", "title": "K-Means phân cụm", "page": "mining",
     "reads": ["train.parquet"], "writes": ["product_clusters.csv", "clustering_report.json"]},
    {"script": "mining.py", "title": "Apriori & bất thường", "page": "mining",
     "reads": ["transactions_clean.parquet", "product_daily_demand.parquet"], "writes": ["association_rules.csv", "daily_anomalies.csv", "anomaly_report.json"]},
    {"script": "modeling.py", "title": "Dự báo ngày", "page": "forecast",
     "reads": ["train.parquet", "val.parquet", "test.parquet"], "writes": ["test_predictions.parquet", "modeling_report.json"]},
    {"script": "weekly_forecasting.py", "title": "Dự báo tuần", "page": "extensions",
     "reads": ["product_daily_demand.parquet", "test_predictions.parquet"], "writes": ["weekly_modeling_report.json"]},
    {"script": "intermittent_models.py", "title": "Croston / TSB", "page": "extensions",
     "reads": ["train / val / test", "test_predictions.parquet"], "writes": ["intermittent_test_predictions.parquet", "intermittent_models_report.json"]},
    {"script": "inventory_cost.py", "title": "Chi phí tồn kho", "page": "extensions",
     "reads": ["train / val / test", "test_predictions.parquet", "intermittent_test_predictions.parquet"], "writes": ["inventory_cost_report.json"]},
]
FILE_PATHS = {
    "online_retail_II.xlsx": "online_retail_II.xlsx",
    "transactions_clean.parquet": "data/processed/transactions_clean.parquet",
    "product_daily_demand.parquet": "data/processed/product_daily_demand.parquet",
    "product_clusters.csv": "data/processed/product_clusters.csv",
    "train.parquet": "data/model/train.parquet", "val.parquet": "data/model/val.parquet", "test.parquet": "data/model/test.parquet",
    "test_predictions.parquet": "data/model/predictions/test_predictions.parquet",
    "intermittent_test_predictions.parquet": "data/model/predictions/intermittent_test_predictions.parquet",
}

FEATURE_HELP = {
    "Year": "Lịch", "Month": "Lịch", "Day": "Lịch", "DayOfWeek": "Lịch (0 = thứ Hai)", "WeekOfYear": "Lịch",
    "IsHoliday": "1 nếu là ngày lễ UK", "Lag_1": "Lượng bán ngày t−1", "Lag_7": "Lượng bán ngày t−7 (cùng thứ tuần trước)",
    "Lag_14": "Lượng bán ngày t−14", "Lag_28": "Lượng bán ngày t−28", "RollingMean_7": "Trung bình t−7 … t−1",
    "RollingMean_14": "Trung bình t−14 … t−1", "RollingMean_28": "Trung bình t−28 … t−1", "RollingSum_7": "Tổng t−7 … t−1",
    "RollingStd_28": "Độ lệch chuẩn t−28 … t−1", "DaysSinceLastSale": "t − ngày bán gần nhất trước t",
    "PriceLag_1": "Giá hôm qua (điền xuôi qua ngày không bán)", "PriceChange": "Giá t−1 − giá t−2", "InvoiceCountLag_1": "Số hóa đơn ngày t−1",
}


# ---------------------------------------------------------------------------
# Đọc dữ liệu (cache trong bộ nhớ; xóa cache sau khi chạy lại pipeline)
# ---------------------------------------------------------------------------
def clean(o):
    """Chuyển kiểu numpy/pandas sang kiểu JSON; NaN → None."""
    if isinstance(o, dict):
        return {str(k): clean(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [clean(v) for v in o]
    if isinstance(o, (np.integer,)):
        return int(o)
    if isinstance(o, (np.floating, float)):
        return None if math.isnan(o) or math.isinf(o) else float(o)
    if isinstance(o, (pd.Timestamp, datetime)):
        return o.strftime("%Y-%m-%d")
    if o is pd.NA or o is pd.NaT:
        return None
    return o


def records(df: pd.DataFrame) -> list[dict]:
    return clean(df.to_dict("records"))


def require(*rel: str) -> None:
    lack = [p for p in rel if not (ROOT / p).exists()]
    if lack:
        raise HTTPException(409, detail={"missing": lack})


@cache
def report(name: str) -> dict:
    require(f"reports/{name}")
    return json.loads((REPORT / name).read_text(encoding="utf-8-sig"))


@cache
def csv(rel: str) -> pd.DataFrame:
    require(rel)
    return pd.read_csv(ROOT / rel, encoding="utf-8-sig")


@cache
def transactions() -> pd.DataFrame:
    require("data/processed/transactions_clean.parquet")
    tx = pd.read_parquet(PROCESSED / "transactions_clean.parquet",
                         columns=["InvoiceNo", "StockCode", "Description", "Quantity", "InvoiceDate", "UnitPrice", "Country", "Date"])
    tx["StockCode"] = tx["StockCode"].astype(str)
    return tx


@cache
def daily() -> pd.DataFrame:
    require("data/processed/product_daily_demand.parquet")
    d = pd.read_parquet(PROCESSED / "product_daily_demand.parquet", columns=["StockCode", "Date", "DailyDemand", "UnitPrice", "InvoiceCount"])
    d["StockCode"] = d["StockCode"].astype(str)
    return d


@cache
def split(name: str) -> pd.DataFrame:
    require(f"data/model/{name}.parquet")
    d = pd.read_parquet(MODEL / f"{name}.parquet")
    d["StockCode"] = d["StockCode"].astype(str)
    return d


@cache
def predictions() -> pd.DataFrame:
    require("data/model/predictions/test_predictions.parquet")
    p = pd.read_parquet(MODEL / "predictions" / "test_predictions.parquet")
    p["StockCode"] = p["StockCode"].astype(str)
    return p


@cache
def names() -> dict[str, str]:
    tx = transactions()
    return tx.groupby("StockCode")["Description"].agg(lambda s: s.mode().iat[0] if not s.mode().empty else "").to_dict()


_model_lock = threading.Lock()
_model = None


def model():
    """TwoStageDemand huấn luyện lại giống hệt modeling.py (cùng mẫu 250.000 dòng, seed 42)."""
    global _model
    with _model_lock:
        if _model is None:
            from sklearn.compose import ColumnTransformer
            from sklearn.impute import SimpleImputer
            from sklearn.pipeline import make_pipeline
            from sklearn.preprocessing import StandardScaler

            from modeling import MAX_TRAIN_ROWS, train_two_stage

            train = pd.read_parquet(MODEL / "train.parquet").dropna(subset=["Lag_1"])
            if len(train) > MAX_TRAIN_ROWS:
                train = train.sample(n=MAX_TRAIN_ROWS, random_state=42).sort_index()
            tf = ColumnTransformer([("num", make_pipeline(SimpleImputer(strategy="median"), StandardScaler()), list(FEATURES))], remainder="drop")
            _model = train_two_stage(train, list(FEATURES), tf)
        return _model


def reset_caches() -> None:
    global _model
    for f in (report, csv, transactions, daily, split, predictions, names):
        f.cache_clear()
    with _model_lock:
        _model = None


# ---------------------------------------------------------------------------
app = FastAPI(title="KPDL demo API")


@app.exception_handler(HTTPException)
async def http_error(_, exc: HTTPException):
    return JSONResponse(status_code=exc.status_code, content={"error": exc.detail})


@app.get("/api/overview")
def overview():
    status = []
    for i, s in enumerate(PIPELINE, 1):
        outs = [ROOT / (FILE_PATHS.get(f) or f"reports/{f}") for f in s["writes"]]
        times = [datetime.fromtimestamp(p.stat().st_mtime) for p in outs if p.exists()]
        status.append({**s, "order": i, "outputs_ready": len(times), "outputs_total": len(outs),
                       "updated": max(times).strftime("%d/%m %H:%M") if times else None})
    out = {"pipeline": status}
    try:
        pre, mod, wk, cl = report("preprocessing_report.json"), report("modeling_report.json"), report("weekly_modeling_report.json"), report("clustering_report.json")
        best_w = wk["selected_best_model_by_val_wape"]
        out["kpi"] = {
            "source_rows": pre["source_rows"], "clean_rows": pre["clean_transaction_rows"], "removed": pre["total_removed_by_quality_steps"],
            "products": cl["n_products"], "daily_wape": mod["test_metrics"]["WAPE"], "zero_wape": mod["zero_baseline_test_metrics"]["WAPE"],
            "weekly_wape": wk["models_performance"][best_w]["test"]["WAPE"], "grid_rows": pre["daily_demand_rows_including_zero_sales"],
        }
    except HTTPException:
        out["kpi"] = None
    return out


@app.get("/api/products")
def products():
    test = split("test")
    tot = test.groupby("StockCode")["DailyDemand"].sum().sort_values(ascending=False)
    nm = names()
    return [{"code": c, "name": nm.get(c, ""), "test_total": int(v)} for c, v in tot.items()]


@app.get("/api/preprocess")
def preprocess_info():
    pre = report("preprocessing_report.json")
    remain, steps = pre["source_rows"], []
    for s in pre["removal_steps"]:
        remain -= s["removed_rows"]
        steps.append({"step": s["step"], "removed": s["removed_rows"], "remaining": remain})
    d = daily()
    return {"steps": steps, "source_rows": pre["source_rows"], "clean_rows": pre["clean_transaction_rows"],
            "grid_rows": pre["daily_demand_rows_including_zero_sales"], "zero_share": float((d["DailyDemand"] == 0).mean()),
            "date_range": pre["date_range"]}


@app.get("/api/preprocess/week")
def preprocess_week(code: str, start: str):
    s = pd.Timestamp(start)
    e = s + pd.Timedelta(days=6)
    tx = transactions()
    lines = tx[(tx["StockCode"] == code) & tx["Date"].between(s, e)][["InvoiceNo", "InvoiceDate", "Quantity", "UnitPrice", "Country"]]
    lines = lines.assign(InvoiceDate=lines["InvoiceDate"].dt.strftime("%d/%m %H:%M"))
    grid = daily()
    grid = grid[(grid["StockCode"] == code) & grid["Date"].between(s, e)][["Date", "DailyDemand", "InvoiceCount", "UnitPrice"]]
    return {"lines": records(lines), "grid": records(grid)}


@app.get("/api/eda")
def eda():
    e = report("eda_report.json")
    monthly, weekly = csv("reports/monthly_sales.csv"), csv("reports/weekly_sales.csv")
    prod = csv("reports/product_summary.csv").head(15).copy()
    prod["StockCode"] = prod["StockCode"].astype(str)
    nm = names()
    prod["Name"] = prod["StockCode"].map(lambda c: nm.get(c, ""))
    return {"monthly": records(monthly), "weekly": records(weekly), "top_products": records(prod),
            "countries": records(csv("reports/country_summary.csv").head(10)),
            "peak": e["monthly_revenue_peak"], "top10_share": e["top_10pct_products_revenue_share"],
            "rows": e["rows"], "customers": e["customers"], "countries_n": e["countries"]}


def recompute(series: pd.Series, t: pd.Timestamp) -> dict[str, float]:
    past = series[series.index < t]
    out = {f"Lag_{k}": float(series.get(t - pd.Timedelta(days=k), np.nan)) for k in (1, 7, 14, 28)}
    for w in (7, 14, 28):
        out[f"RollingMean_{w}"] = float(past.tail(w).mean())
    out["RollingSum_7"] = float(past.tail(7).sum())
    out["RollingStd_28"] = float(past.tail(28).std())
    sold = past[past > 0]
    out["DaysSinceLastSale"] = float((t - sold.index.max()).days) if len(sold) else np.nan
    return out


@app.get("/api/features")
def features_info():
    fe = report("feature_engineering_report.json")
    return {"split": fe["split"], "filter": fe["low_frequency_filter"], "features": list(FEATURES), "min_active_days": MIN_ACTIVE_DAYS}


@app.get("/api/features/row")
def feature_row(code: str, date: str):
    t = pd.Timestamp(date)
    name = "train" if t <= TRAIN_END else "val" if t <= VAL_END else "test"
    df = split(name)
    row = df[(df["StockCode"] == code) & (df["Date"] == t)]
    if row.empty:
        raise HTTPException(404, detail="Không có dòng này (mã không thuộc 3.268 mã hoặc ngày đầu chuỗi).")
    row = row.iloc[0]
    series = daily().query("StockCode == @code").set_index("Date")["DailyDemand"]
    win = series[(series.index >= t - pd.Timedelta(days=35)) & (series.index <= t)].reset_index()
    win["role"] = np.where(win["Date"] == t, "target", np.where(win["Date"] >= t - pd.Timedelta(days=28), "past", "outside"))
    manual = recompute(series, t)
    table = []
    for f in FEATURES:
        v, m = row[f], manual.get(f)
        if m is None:
            ok = None
        else:
            ok = bool((pd.isna(v) and pd.isna(m)) or (not pd.isna(v) and not pd.isna(m) and abs(float(v) - m) < 1e-4))
        table.append({"feature": f, "value": clean(float(v)) if not pd.isna(v) else None,
                      "manual": None if m is None else clean(m), "match": ok, "help": FEATURE_HELP[f]})
    return {"split": name, "target": int(row["DailyDemand"]), "window": records(win), "table": table}


@app.get("/api/mining/clusters")
def clusters():
    rep = report("clustering_report.json")
    cl = csv("data/processed/product_clusters.csv").copy()
    cl["StockCode"] = cl["StockCode"].astype(str)
    return {"k": [{"k": int(k), "inertia": rep["elbow_inertias"][k], "silhouette": rep["silhouette_scores"][k]} for k in rep["elbow_inertias"]],
            "selected_k": rep["selected_k"], "selected_silhouette": rep["selected_silhouette"],
            "points": records(cl[["StockCode", "AvgDailyDemand", "ActiveDays", "AvgUnitPrice", "ProductCluster", "ClusterName"]]),
            "profiles": [{"cluster": int(k.split("_")[1]), "name": v["name"], "count": v["product_count"], "pct": v["pct_of_total"],
                          "avg_demand": v["metrics"]["AvgDailyDemand"]["mean"], "active_days": v["metrics"]["ActiveDays"]["mean"],
                          "price": v["metrics"]["AvgUnitPrice"]["mean"]} for k, v in rep["cluster_profiles"].items()]}


@cache
def rules_table() -> pd.DataFrame:
    r = csv("reports/association_rules.csv").copy()
    parse = lambda s: ", ".join(ast.literal_eval(s))
    r["A"], r["B"] = r["antecedent"].map(parse), r["consequent"].map(parse)
    nm = names() if (PROCESSED / "transactions_clean.parquet").exists() else {}
    r["A_name"], r["B_name"] = r["A"].map(lambda c: nm.get(c, "")), r["B"].map(lambda c: nm.get(c, ""))
    return r[["A", "A_name", "B", "B_name", "support", "confidence", "lift"]]


@app.get("/api/mining/rules")
def rules(min_lift: float = 10.0, min_conf: float = 0.5):
    r = rules_table()
    f = r[(r["lift"] >= min_lift) & (r["confidence"] >= min_conf)]
    return {"total": len(r), "matched": len(f), "rules": records(f.head(150)),
            "scatter": records(r[["support", "lift", "confidence"]].round(5))}


@app.get("/api/mining/anomalies")
def anomalies():
    an = csv("reports/daily_anomalies.csv")
    rep = report("anomaly_report.json")
    return {"days": records(an), "quantity_flags": rep["quantity_rule_anomalies"], "revenue_flags": rep["revenue_rule_anomalies"],
            "product_flags": rep["product_demand_anomalies"], "product_positive": rep["product_demand_positive_rows"]}


@app.get("/api/forecast/summary")
def forecast_summary():
    rep = report("modeling_report.json")
    pred = predictions()
    agg = pred.groupby("Date")[["DailyDemand", "PredictedDemand"]].sum().reset_index()
    return {"selected": rep["selected_model"], "threshold": rep["sale_probability_threshold"],
            "validation": [{"model": m["model"], "mae": m["validation"]["MAE"], "wape": m["validation"]["WAPE"]} for m in rep["validation_metrics"]],
            "threshold_search": [{"threshold": t["threshold"], "mae": t["metrics"]["MAE"]} for t in rep["threshold_search_validation"]],
            "test": {"model": rep["test_metrics"], "zero": rep["zero_baseline_test_metrics"], "lag1": rep["lag1_baseline_test_metrics"]},
            "daily": records(agg), "ratio": float(pred["PredictedDemand"].sum() / pred["DailyDemand"].sum()),
            "train_rows": rep["train_rows_used"]}


@app.get("/api/forecast/predict")
def forecast_predict(code: str, date: str):
    t = pd.Timestamp(date)
    test = split("test")
    row = test[(test["StockCode"] == code) & (test["Date"] == t)]
    if row.empty:
        raise HTTPException(404, detail="Ngày phải nằm trong giai đoạn test (01/03/2011 – 09/12/2011).")
    thr = report("modeling_report.json")["sale_probability_threshold"]
    clf, reg = model()
    X = row[list(FEATURES)]
    p = float(clf.predict_proba(X)[0, 1])
    q = float(max(0.0, reg.predict(X)[0]))
    yhat = q if p >= thr else 0.0
    pred = predictions()
    one = pred[pred["StockCode"] == code]
    pipe = one.loc[one["Date"] == t, "PredictedDemand"]
    return {"p_sale": p, "quantity": q, "threshold": thr, "forecast": yhat, "actual": int(row["DailyDemand"].iat[0]),
            "pipeline_value": float(pipe.iat[0]) if not pipe.empty else None,
            "matches_pipeline": bool(not pipe.empty and abs(float(pipe.iat[0]) - yhat) < 1e-6),
            "features": [{"feature": f, "value": clean(float(v)) if not pd.isna(v) else None, "help": FEATURE_HELP[f]} for f, v in X.iloc[0].items()],
            "series": records(one[["Date", "DailyDemand", "PredictedDemand"]])}


SNIPPET_FILES = {s["script"] for s in PIPELINE}


@app.get("/api/snippet")
def snippet(file: str, find: str, n: int = 30):
    """Đoạn code thật cho popup thuật toán: tìm dòng đầu tiên chứa `find`, trả `n` dòng từ đó."""
    if file not in SNIPPET_FILES:
        raise HTTPException(400, detail="Chỉ đọc được các script của pipeline.")
    lines = (ROOT / file).read_text(encoding="utf-8").splitlines()
    start = next((i for i, line in enumerate(lines) if find in line), None)
    if start is None:
        raise HTTPException(404, detail=f"Không tìm thấy “{find}” trong {file}.")
    n = max(1, min(n, 80))
    return {"file": file, "start": start + 1, "lines": lines[start:start + n]}


@app.get("/api/model/status")
def model_status():
    return {"ready": _model is not None}


@app.get("/api/extensions")
def extensions():
    w, i, inv = report("weekly_modeling_report.json"), report("intermittent_models_report.json"), report("inventory_cost_report.json")
    scen = {}
    for name, res in inv["evaluation_results"].items():
        first = next(iter(res.values()))
        scen[name] = {"cu": first["Cu"], "co": first["Co"], "best": inv["lowest_test_cost_model_by_scenario"][name],
                      "methods": [{"method": k, "cost": v["total_cost"], "fill_rate": v["volume_fill_rate_pct"]} for k, v in res.items()]}
    return {"weekly": {"best": w["selected_best_model_by_val_wape"],
                       "models": [{"model": k, "wape": v["test"]["WAPE"]} for k, v in w["models_performance"].items() if "test" in v]},
            "intermittent": [{"model": k, "wape": v["WAPE"]} for k, v in i["test_metrics"].items()],
            "inventory": scen}


# ---------------------------------------------------------------------------
# Chạy pipeline ở luồng nền, giao diện hỏi trạng thái mỗi giây
# ---------------------------------------------------------------------------
RUN = {"running": False, "current": None, "done": [], "failed": None, "log": []}


class RunRequest(BaseModel):
    start: str
    only: bool = False


def _run_pipeline(scripts: list[str]) -> None:
    env = {**os.environ, "PYTHONIOENCODING": "utf-8", "PYTHONUNBUFFERED": "1"}
    try:
        for script in scripts:
            RUN["current"] = script
            RUN["log"].append(f"===== {script} =====")
            proc = subprocess.Popen([sys.executable, script], cwd=ROOT, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                    text=True, encoding="utf-8", errors="replace", env=env)
            for line in proc.stdout:  # type: ignore[union-attr]
                RUN["log"].append(line.rstrip())
                del RUN["log"][:-400]
            if proc.wait() != 0:
                RUN["failed"] = script
                break
            RUN["done"].append(script)
    finally:
        RUN["running"], RUN["current"] = False, None
        reset_caches()
        threading.Thread(target=_warm, daemon=True).start()


@app.post("/api/run")
def run(req: RunRequest):
    names_ = [s["script"] for s in PIPELINE]
    if req.start not in names_:
        raise HTTPException(400, detail="Script không hợp lệ")
    if RUN["running"]:
        raise HTTPException(409, detail="Pipeline đang chạy")
    todo = [req.start] if req.only else names_[names_.index(req.start):]
    RUN.update(running=True, current=None, done=[], failed=None, log=[], queue=todo)
    threading.Thread(target=_run_pipeline, args=(todo,), daemon=True).start()
    return {"started": todo}


@app.get("/api/run/status")
def run_status():
    return RUN


# ---------------------------------------------------------------------------
# Giao diện React đã build
# ---------------------------------------------------------------------------
if WEB.exists():
    app.mount("/assets", StaticFiles(directory=WEB / "assets"), name="assets")

    @app.get("/{path:path}", include_in_schema=False)
    def spa(path: str):
        f = WEB / path
        return FileResponse(f if path and f.is_file() else WEB / "index.html")
else:
    @app.get("/", include_in_schema=False)
    def no_ui():
        return JSONResponse({"message": "Chưa build giao diện. Chạy: cd web && npm install && npm run build"})


def _warm() -> None:
    """Huấn luyện sẵn mô hình để trang Dự báo phản hồi ngay."""
    try:
        if (MODEL / "train.parquet").exists():
            model()
    except Exception as exc:  # không chặn server nếu dữ liệu chưa có
        print("Không huấn luyện sẵn được mô hình:", exc)


if __name__ == "__main__":
    threading.Thread(target=_warm, daemon=True).start()
    port = int(os.environ.get("PORT", "8000"))
    print(f"\n  Giao diện demo: http://localhost:{port}\n")
    # ws="none": API không dùng websocket, tránh phụ thuộc gói websockets.
    uvicorn.run(app, host="127.0.0.1", port=port, log_level="warning", ws="none")
