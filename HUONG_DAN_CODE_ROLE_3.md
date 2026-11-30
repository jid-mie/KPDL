# Đọc code Role 3

## Đọc bản hiện tại

Bắt đầu từ hàm `main()` của mỗi file để theo thứ tự chạy. Trong IDE, tìm theo tên hàm để đến phần cần giải thích.

| Câu hỏi vấn đáp | Vị trí trong code hiện tại |
|---|---|
| Hai tầng học gì? | [modeling.py](modeling.py) → `train_two_stage`. Tầng một học nhãn có bán; tầng hai chỉ học trên các ngày bán dương. |
| Đổi ngưỡng ngày sang 60% ở đâu? | Đặt `SALE_THRESHOLDS = [0.60]` ở đầu modeling.py. Hàm `score_two_stage` thử từng ngưỡng trên validation. |
| Chọn mô hình thắng ở đâu? | Trong `main` của modeling.py, tìm `best = min(results`. Khóa so sánh là MAE validation. Hàm `metrics` tính bốn điểm, hàm `save_predictions` lưu dự báo. |
| Vì sao tuần này chỉ dùng được lượng bán của tuần trước? | [weekly_forecasting.py](weekly_forecasting.py) → `build_weekly_panel`. Tìm `grp.shift(1)` để xem cách tạo dữ liệu trễ. Hàm `evaluate_weekly_models` huấn luyện, chấm điểm và chọn mô hình theo WAPE validation. |
| Croston và SBA dùng chung đoạn nào? | [intermittent_models.py](intermittent_models.py) → `croston_forecast` tính dự báo; `select_croston_alpha` thử các hệ số và chọn theo WAPE validation. Đối số `sba=True` bật hiệu chỉnh SBA. |
| Nhập thừa hoặc thiếu thì tính tiền thế nào? | [inventory_cost.py](inventory_cost.py) → `select_stock_policy` thử lượng nhập và tính chi phí trên validation. `calculate_inventory_cost` tổng hợp chi phí và mức đáp ứng khi đánh giá. |

**Ví dụ đọc công thức.** Trong `select_stock_policy`, nếu thực bán 10 và chuẩn bị 7 thì `shortage` bằng 3, `surplus` bằng 0. Khi mỗi đơn vị thiếu tốn 5, dòng đó đóng góp 15 vào `cost`.

## Bản chú giải trước refactor

Các đoạn mã, số dòng và bài tập bên dưới ghi lại phiên bản trước refactor. Dùng bảng trên để tìm vị trí tương ứng trong bản hiện tại.

Mỗi đoạn chép nguyên văn từ file Python. Số dòng tính từ đầu file gốc. Các dấu đóng ngoặc hoàn tất câu lệnh phía trên. Dòng trống phân cách các bước.

**Cách đọc Python.** Dấu `=` gán giá trị bên phải cho tên bên trái. `df["cột"]` lấy một cột trong bảng. `df[điều_kiện]` chọn các hàng thỏa điều kiện. `X` là dữ liệu dùng để đoán, `y` là đáp án. `.fit(X, y)` học từ ví dụ, `.predict(X)` trả về dự báo. Trong mảng NumPy, phép so sánh và phép nhân áp dụng riêng cho từng dòng.

## modeling.py

**Dòng 1–7.** Dòng 1 mô tả bài toán. Dòng 2 hoãn xử lý chú thích kiểu. Dòng 3 ghi báo cáo JSON, dòng 4 xử lý đường dẫn, dòng 5 tính trên mảng số, dòng 6 xử lý bảng và dòng 7 vẽ hình.

```python
"""Demand forecasting baselines and model comparison on chronological splits."""
from __future__ import annotations
import json
from pathlib import Path
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
```

**Dòng 8–17.** Lần lượt nhập bộ biến đổi theo nhóm cột, bộ điền giá trị thiếu, công cụ nối các bước xử lý, bộ mã hóa nhãn và chuẩn hóa số. Dòng 12–13 nhập các thuật toán dự báo. Dòng 14 nhập các hàm chấm điểm. Dòng 15 tạo bản sao cấu hình chưa huấn luyện, dòng 16 lấy hàm ghi thông tin nhận dạng dữ liệu và tệp dự báo.

```python
from sklearn.compose import ColumnTransformer
from sklearn.impute import SimpleImputer
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler
from sklearn.linear_model import LinearRegression
from sklearn.ensemble import RandomForestRegressor, HistGradientBoostingRegressor
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score
from sklearn.base import clone
from prediction_artifacts import prediction_artifact
```

**Dòng 18–22.** ROOT là thư mục chứa script. Dòng 19 lập ba đường dẫn cho dữ liệu, báo cáo, dự báo. Dòng 20 đặt tên cột cần đoán. Dòng 21 liệt kê cột loại khỏi đầu vào, gồm đáp án, thông tin cùng ngày và thống kê sản phẩm tính trên cả kỳ. Ví dụ nếu đưa DailyDemand_Log vào, mô hình có thể suy ra đáp án từ chính biến này.

```python
ROOT=Path(__file__).resolve().parent
DATA=ROOT/'data/model'; REPORT=ROOT/'reports'; PRED=ROOT/'data/model/predictions'
TARGET='DailyDemand'
DROP={TARGET,'Date','StockCode','UnitPrice','InvoiceCount','DailyDemand_Log','DailyDemand_Sqrt','DailyDemand_Category','DailyDemand_Class','DailyDemand_IsHigh','IsOutlierDemand','ProductClusterName','TotalActiveDays','TotalQuantitySold','AvgUnitPrice','ProductCluster'}
```

**Dòng 23–25.** Khai báo hàm chạy chính. Dòng 24 tạo thư mục nếu cần. Dòng 25 đọc ba bảng Parquet vào bộ nhớ, lần lượt để học, chọn và đánh giá.

```python
def main():
    REPORT.mkdir(exist_ok=True); PRED.mkdir(parents=True,exist_ok=True)
    train=pd.read_parquet(DATA/'train.parquet'); val=pd.read_parquet(DATA/'val.parquet'); test=pd.read_parquet(DATA/'test.parquet')
```

**Dòng 26–31.** Hai dòng chú thích giải thích việc lấy mẫu. Dòng 28 bỏ dòng thiếu lượng bán hôm trước rồi sao chép bảng. Dòng 29 đặt cờ ban đầu. Dòng 30 kiểm tra kích thước sau lọc. Dòng 31 lấy ngẫu nhiên đúng 250.000 dòng với hạt giống 42 để lặp lại kết quả, sắp theo chỉ mục rồi bật cờ. Muốn đổi giới hạn phải sửa cả dòng 30 và 31.

```python
    # Deterministic training sample can overweight rare/high-demand dates; use
    # chronologically ordered simple random sampling for comparable metrics.
    train=train.dropna(subset=['Lag_1']).copy()
    sampled=False
    if len(train)>250_000:
        train=train.sample(n=250_000,random_state=42).sort_index(); sampled=True
```

**Dòng 32–34.** Duyệt từng tên cột, giữ cột có ở cả ba bảng và ngoài DROP. Dòng 33 tìm biến phân loại ProductCluster trong các cột còn lại. Vì dòng 21 đã loại cột này nên cat hiện rỗng. Dòng 34 xếp các cột còn lại vào nhóm số.

```python
    features=[c for c in train.columns if c not in DROP and c in val.columns and c in test.columns]
    cat=[c for c in ['ProductCluster'] if c in features]
    numeric=[c for c in features if c not in cat]
```

**Dòng 35–38.** Dòng 36 điền số thiếu bằng trung vị rồi chuẩn hóa. Dòng 37 mô tả cách điền nhãn thiếu bằng nhãn phổ biến nhất rồi biến nhãn thành cột 0/1. Dòng 38 bỏ các cột ngoài hai nhóm. Những phép biến đổi này được học khi gọi fit trên train.

```python
    transformer=ColumnTransformer([
        ('num',make_pipeline(SimpleImputer(strategy='median'),StandardScaler()),numeric),
        ('cat',make_pipeline(SimpleImputer(strategy='most_frequent'),OneHotEncoder(handle_unknown='ignore')),cat),
    ],remainder='drop')
```

**Dòng 39–44.** Tạo bảng tên → mô hình. Dòng 40 thử hồi quy tuyến tính. Dòng 41 thử rừng 120 cây, mỗi lá cần ít nhất 3 mẫu, mỗi lần chia xét 80% số biến. Dòng 42 thử mô hình tăng cường cây, tối ưu sai số tuyệt đối. Dòng 43 giữ chỗ cho mô hình hai tầng sẽ huấn luyện riêng.

```python
    estimators={
        'LinearRegression':LinearRegression(),
        'RandomForest':RandomForestRegressor(n_estimators=120,min_samples_leaf=3,max_features=0.8,n_jobs=-1,random_state=42),
        'HistGradientBoosting':HistGradientBoostingRegressor(loss='absolute_error',max_iter=250,max_leaf_nodes=31,l2_regularization=2.0,random_state=42),
        'TwoStageDemand':None,
    }
```

**Dòng 45–48.** Chú thích gọi XGBoost là tùy chọn, nhưng dòng 46 thực hiện import trực tiếp nên chạy file ngày cần có thư viện này. Dòng 47 thêm mô hình 250 cây, độ sâu tối đa 7, tốc độ học 0,05. Dòng 48 tạo danh sách điểm và từ điển giữ mô hình đã học.

```python
    # Optional XGBoost if already installed; no hard dependency.
    from xgboost import XGBRegressor
    estimators['XGBoost']=XGBRegressor(n_estimators=250,max_depth=7,learning_rate=0.05,subsample=.8,colsample_bytree=.8,objective='reg:squarederror',n_jobs=-1,random_state=42)
    results=[]; fitted={}
```

**Dòng 49–52.** Chú thích mô tả hai tầng. Dòng 50 nhập thuật toán phân loại. Dòng 51 ghép bộ xử lý với bộ đoán có bán. Dòng 52 tạo pipeline độc lập cho bộ đoán số lượng, dùng sai số tuyệt đối.

```python
    # Hurdle model: first classify sale/no-sale, then estimate positive demand.
    from sklearn.ensemble import HistGradientBoostingClassifier
    hurdle_classifier=make_pipeline(clone(transformer),HistGradientBoostingClassifier(max_iter=180,max_leaf_nodes=31,l2_regularization=2.0,random_state=42))
    hurdle_regressor=make_pipeline(clone(transformer),HistGradientBoostingRegressor(loss='absolute_error',max_iter=250,max_leaf_nodes=31,l2_regularization=2.0,random_state=42))
```

**Dòng 53–53.** So sánh lượng bán với 0 rồi đổi đúng/sai thành 1/0. Tầng 1 học trên cả ngày có bán lẫn ngày bằng 0.

```python
    hurdle_classifier.fit(train[features],(train[TARGET]>0).astype('int8'))
```

**Dòng 54–54.** Chỉ giữ dòng có lượng bán dương trong train.

```python
    positive_train=train[train[TARGET]>0]
```

**Dòng 55–55.** Tầng 2 học từ các dòng vừa lọc. Đáp án là số đơn vị bán, ví dụ 6 chiếc.

```python
    hurdle_regressor.fit(positive_train[features],positive_train[TARGET])
```

**Dòng 56–56.** Lưu hai mô hình thành một cặp để dùng chung khi dự báo test.

```python
    fitted['TwoStageDemand']=(hurdle_classifier,hurdle_regressor)
```

**Dòng 57–57.** predict_proba trả về hai cột xác suất. [:,1] lấy cột có bán cho tất cả hàng validation.

```python
    p_sale=hurdle_classifier.predict_proba(val[features])[:,1]
```

**Dòng 58–58.** Dự báo số lượng giả sử có bán. maximum so từng kết quả với 0 để chặn giá trị âm.

```python
    pos_hat=np.maximum(0,hurdle_regressor.predict(val[features]))
```

**Dòng 59–60.** Hai dòng chú thích giới thiệu việc thử ngưỡng và cách so với dự báo lấy xác suất nhân số lượng.

```python
    # Tune the sale-probability cutoff on validation only. The thresholded
    # hurdle forecast is compared alongside the probabilistic expectation.
```

**Dòng 61–62.** Thử ngưỡng từ 0,10 đến 0,90 với bước 0,05. Đối số cuối là bước nhảy. Dòng 62 chuẩn bị danh sách lưu kết quả.

```python
    threshold_grid=np.arange(0.10,0.91,0.05)
    threshold_scores=[]
```

**Dòng 63–65.** Với mỗi ngưỡng, dòng 64 tạo mặt nạ đúng/sai. Ví dụ xác suất 0,40, lượng dự kiến 6: ngưỡng 0,30 cho 6, ngưỡng 0,50 cho 0. Dòng 65 lưu cả ngưỡng lẫn điểm của toàn bộ dự báo validation.

```python
    for threshold in threshold_grid:
        candidate=(p_sale>=threshold)*pos_hat
        threshold_scores.append({'threshold':round(float(threshold),2),'metrics':metrics(val[TARGET],candidate)})
```

**Dòng 66–66.** Tìm phần tử có MAE nhỏ nhất rồi lấy ngưỡng của phần tử đó. Nếu đồng điểm, min giữ phần tử đầu gặp.

```python
    best_threshold=min(threshold_scores,key=lambda x:x['metrics']['MAE'])['threshold']
```

**Dòng 67–69.** Áp dụng ngưỡng đã chọn. Dòng 68 ghi điểm hai cách dự báo, gồm cả phương án p_sale nhân pos_hat. Dòng 69 in điểm vừa ghi.

```python
    hurdle_pred=(p_sale>=best_threshold)*pos_hat
    results.append({'model':'TwoStageDemand','validation':metrics(val[TARGET],hurdle_pred),'sale_probability_threshold':best_threshold,'probabilistic_expected_demand_validation':metrics(val[TARGET],p_sale*pos_hat)})
    print('TwoStageDemand',results[-1]['validation'])
```

**Dòng 70–77.** Duyệt các ứng viên. Dòng 71 bỏ qua mục None vì hai tầng đã học xong. Dòng 72 ghép bộ xử lý mới với thuật toán. Dòng 73 huấn luyện. Dòng 74 giữ lại mô hình. Dòng 75 đoán validation và chặn số âm. Dòng 76 lưu điểm, dòng 77 in ra.

```python
    for name, estimator in estimators.items():
        if estimator is None: continue
        model=make_pipeline(clone(transformer),estimator)
        model.fit(train[features],train[TARGET])
        fitted[name]=model
        pred=np.maximum(0,model.predict(val[features]))
        results.append({'model':name,'validation':metrics(val[TARGET],pred)})
        print(name,results[-1]['validation'])
```

**Dòng 78–84.** Chú thích quy tắc chọn. Dòng 79 chọn tên có MAE validation thấp nhất. Dòng 80 kiểm tra có phải mô hình hai tầng. Dòng 81 lấy hai thành phần và dùng ngưỡng đã chốt trên test. Dòng 82–83 xử lý trường hợp mô hình một tầng thắng. Dòng 84 chấm dự báo cuối.

```python
    # Choose by validation MAE, then evaluate once on held-out test.
    best=min(results,key=lambda x:x['validation']['MAE'])['model']
    if best=='TwoStageDemand':
        clf,reg=fitted[best]; test_pred=(clf.predict_proba(test[features])[:,1]>=best_threshold)*np.maximum(0,reg.predict(test[features]))
    else:
        test_pred=np.maximum(0,fitted[best].predict(test[features]))
    test_result=metrics(test[TARGET],test_pred)
```

**Dòng 85–88.** Sao chép mã, ngày, lượng thật rồi thêm cột dự báo. Dòng 86 chọn nơi lưu. Dòng 87 ghi toàn bộ bảng. Dòng 88 ghi riêng 2.000 dòng đầu để xem nhanh.

```python
    out=test[['StockCode','Date',TARGET]].copy(); out['PredictedDemand']=test_pred
    prediction_path = PRED / 'test_predictions.parquet'
    out.to_parquet(prediction_path,index=False)
    out.head(2000).to_csv(PRED/'test_predictions_sample.csv',index=False,encoding='utf-8-sig')
```

**Dòng 89–91.** Chú thích lý do gộp. Dòng 90 cộng lượng thật và dự báo theo ngày, trên tất cả sản phẩm. Dòng 91 tạo hình, vẽ hai đường, đặt tiêu đề và nhãn, chỉnh bố cục, lưu PNG rồi đóng hình.

```python
    # Aggregate a readable sample plot to avoid rendering nearly a million points.
    plot_daily=out.groupby('Date')[[TARGET,'PredictedDemand']].sum()
    fig,ax=plt.subplots(figsize=(12,5)); plot_daily.plot(ax=ax); ax.set(title=f'Daily demand: actual vs {best}',ylabel='Quantity',xlabel='Date'); fig.tight_layout(); fig.savefig(REPORT/'figures/demand_forecast_test.png',dpi=160); plt.close(fig)
```

**Dòng 92–96.** Chú thích giới thiệu mốc so sánh. Dòng 93 và 94 lấy lượng bán hôm qua làm dự báo cho test và validation, điền 0 khi thiếu. Dòng 95 và 96 chấm phương án luôn đoán 0 trên từng tập.

```python
    # Persist validation comparison and final test metric; baseline is last observed daily demand.
    baseline=np.maximum(0,test['Lag_1'].fillna(0).to_numpy())
    baseline_val=np.maximum(0,val['Lag_1'].fillna(0).to_numpy())
    zero_val=metrics(val[TARGET],np.zeros(len(val)))
    zero_test=metrics(test[TARGET],np.zeros(len(test)))
```

**Dòng 97–100.** Bắt đầu báo cáo với tên đích, danh sách biến và kích thước các tập. Dòng 98 ghi điểm các ứng viên, ngưỡng của mô hình hai tầng nếu thắng, điểm test và các mốc. Dòng 99 lưu tên đầy đủ chỉ số. Dòng 100 ghi các quyết định phương pháp.

```python
    report={'target':TARGET,'feature_count':len(features),'features':features,'train_rows_used':len(train),'train_sampled':sampled,'validation_rows':len(val),'test_rows':len(test),
      'validation_metrics':results,'selected_model':best,'sale_probability_threshold':best_threshold if best=='TwoStageDemand' else None,'threshold_search_validation':threshold_scores if best=='TwoStageDemand' else [],'test_metrics':test_result,'zero_baseline_validation_metrics':zero_val,'zero_baseline_test_metrics':zero_test,'lag1_baseline_validation_metrics':metrics(val[TARGET],baseline_val),'lag1_baseline_test_metrics':metrics(test[TARGET],baseline),
      'metrics_definition':{'MAE':'mean absolute error','RMSE':'root mean squared error','WAPE':'sum absolute error / sum actual','R2':'coefficient of determination'},
      'notes':['Target-derived transformations, contemporaneous price and invoice count, full-training product aggregates, cluster labels, and outlier flags are excluded from predictors.','TwoStageDemand predicts sale probability and positive demand separately, then applies a validation-selected probability threshold.','Validation selects the model; test is evaluated once after selection.','Negative direct demand forecasts are clipped to zero.','WAPE above 1 means aggregate absolute error is larger than aggregate actual demand.']}
```

**Dòng 101–104.** Gắn thông tin nhận dạng tệp và tập chia để phần sau kiểm tra tính tương thích. Dòng 102 ghi JSON với thụt lề. Dòng 103 in mô hình thắng và điểm test.

```python
    report['prediction_artifact'] = prediction_artifact(prediction_path, DATA)
    (REPORT/'modeling_report.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
    print(json.dumps({'selected_model':best,'test_metrics':test_result},indent=2))
```

**Dòng 105–109.** Khai báo hàm chấm dự báo. Dòng 106 đổi đầu vào thành hai mảng số thực. Dòng 107 tính mẫu số cho WAPE. Dòng 108 trả MAE (độ lệch tuyệt đối trung bình), RMSE (lấy căn của trung bình sai số bình phương), WAPE (tổng lệch tuyệt đối chia tổng lượng thực tuyệt đối) và R² (so với mốc dùng trung bình). Nếu mẫu số WAPE bằng 0 thì trả None.

```python
def metrics(actual,pred):
    actual=np.asarray(actual,dtype=float); pred=np.asarray(pred,dtype=float)
    denom=np.abs(actual).sum()
    return {'MAE':round(float(mean_absolute_error(actual,pred)),5),'RMSE':round(float(np.sqrt(mean_squared_error(actual,pred))),5),'WAPE':round(float(np.abs(actual-pred).sum()/denom),5) if denom else None,'R2':round(float(r2_score(actual,pred)),5)}
```

**Dòng 110–110.** Chạy main khi gọi trực tiếp file. Import DROP từ file khác sẽ chỉ nạp định nghĩa.

```python
if __name__=='__main__': main()
```

## weekly_forecasting.py

**Dòng 1–18.** Phần mô tả đầu file. Dòng 4–9 nêu cách chọn sản phẩm, xử lý tuần đủ ngày, dùng giá lịch sử và so sánh mô hình. Dòng 12–16 liệt kê ba tập dữ liệu, báo cáo và hình kết quả.

```python
"""Weekly Demand Aggregation, Feature Engineering, and Forecasting Pipeline.

Remediated for strict QA compliance:
  1. Uses the same training-based product selection as the daily pipeline.
  2. Strict non-overlapping 7-day weeks within each split (WeekEnd <= split end) — zero boundary leakage
     and no partial 5-day final week distortion.
  3. Zero future price leakage (.ffill() + shift(1) only; no .bfill() across splits).
  4. Includes TwoStageWeekly (Hurdle) and L1 HistGradientBoosting alongside Ridge, RF, and XGBoost,
     plus a rolling reference from the selected daily model, when available.

Outputs:
  - data/model/weekly_train.parquet
  - data/model/weekly_val.parquet
  - data/model/weekly_test.parquet
  - reports/weekly_modeling_report.json
  - reports/figures/weekly_model_comparison.png
"""
```

**Dòng 19–38.** Bật chú thích kiểu trì hoãn. Dòng 21–25 nạp công cụ JSON, đường dẫn, vẽ, tính mảng và xử lý bảng. Dòng 26–36 nạp công cụ tiền xử lý, sao chép cấu hình, ba mô hình cây, điền thiếu, Ridge, pipeline, mã hóa nhãn và chuẩn hóa. Dòng 37 dùng khóa sản phẩm/ngày và hàm kiểm tra dự báo đã lưu.

```python
from __future__ import annotations

import json
from pathlib import Path
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.base import clone
from sklearn.ensemble import (
    HistGradientBoostingClassifier,
    HistGradientBoostingRegressor,
    RandomForestRegressor,
)
from sklearn.impute import SimpleImputer
from sklearn.linear_model import Ridge
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler
from prediction_artifacts import KEYS, read_aligned_predictions
```

**Dòng 39–52.** Lần lượt xác định thư mục gốc, dữ liệu đã xử lý, tập mô hình, dự báo, báo cáo và hình. Dòng 46–49 xác định biên thời gian, dòng 50 yêu cầu ít nhất 10 ngày bán trong train.

```python
ROOT = Path(__file__).resolve().parent
DATA_PROCESSED = ROOT / "data" / "processed"
DATA_MODEL = ROOT / "data" / "model"
PRED_DIR = DATA_MODEL / "predictions"
REPORT_DIR = ROOT / "reports"
FIGURE_DIR = REPORT_DIR / "figures"

TRAIN_END = pd.Timestamp("2010-11-30")
VAL_START = pd.Timestamp("2010-12-01")
VAL_END = pd.Timestamp("2011-02-28")
TEST_START = pd.Timestamp("2011-03-01")
MIN_ACTIVE_DAYS = 10
```

**Dòng 53–69.** Hàm nhận mảng thực tế và dự báo. Dòng 55 lấy trung bình trị tuyệt đối của sai số. Dòng 56 bình phương sai số, lấy trung bình rồi căn. Dòng 57 cộng lượng thực. Dòng 58 chia tổng sai lệch tuyệt đối cho tổng đó, trả NaN nếu tổng bằng 0. Dòng 59 tính tổng bình phương độ lệch quanh trung bình, dòng 60 tính tổng bình phương sai số dự báo. Dòng 61 dùng hai tổng để tính R². Dòng 62–67 trả bốn số đã làm tròn.

```python
def evaluate_metrics(y_true: np.ndarray, y_pred: np.ndarray) -> dict[str, float]:
    """Calculate MAE, RMSE, WAPE, and R2."""
    mae = float(np.mean(np.abs(y_true - y_pred)))
    rmse = float(np.sqrt(np.mean((y_true - y_pred) ** 2)))
    sum_actual = float(np.sum(y_true))
    wape = float(np.sum(np.abs(y_true - y_pred)) / sum_actual) if sum_actual > 0 else float("nan")
    ss_tot = float(np.sum((y_true - np.mean(y_true)) ** 2))
    ss_res = float(np.sum((y_true - y_pred) ** 2))
    r2 = float(1.0 - ss_res / ss_tot) if ss_tot > 0 else 0.0
    return {
        "MAE": round(mae, 4),
        "RMSE": round(rmse, 4),
        "WAPE": round(wape, 4),
        "R2": round(r2, 4),
    }
```

**Dòng 70–83.** Hàm chạy chính. Dòng 71–73 tạo thư mục đầu ra. Dòng 75–76 xác định tệp dự báo ngày và khởi tạo giá trị trống. Dòng 77–82 nếu có tệp thì kiểm tra nó với báo cáo, khóa, lượng bán thật của tập test và tên cột dự báo ngày.

```python
def main():
    REPORT_DIR.mkdir(exist_ok=True, parents=True)
    FIGURE_DIR.mkdir(exist_ok=True, parents=True)
    DATA_MODEL.mkdir(exist_ok=True, parents=True)

    daily_prediction_path = PRED_DIR / "test_predictions.parquet"
    daily_reference = None
    if daily_prediction_path.exists():
        daily_reference, daily_report = read_aligned_predictions(
            daily_prediction_path, REPORT_DIR / "modeling_report.json", DATA_MODEL,
            pd.read_parquet(DATA_MODEL / "test.parquet", columns=KEYS + ["DailyDemand"]),
            "PredictedDemand", "modeling.py",
        )
```

**Dòng 84–93.** In tiến độ. Dòng 85 chọn tệp ngày. Dòng 86–89 đọc năm cột cần dùng. Dòng 90 đổi sang kiểu ngày. Dòng 91–92 dừng nếu một sản phẩm có hai dòng cho cùng ngày.

```python
    print("Loading product daily demand...")
    daily_file = DATA_PROCESSED / "product_daily_demand.parquet"
    daily_df = pd.read_parquet(
        daily_file,
        columns=["StockCode", "Date", "DailyDemand", "UnitPrice", "InvoiceCount"],
    )
    daily_df["Date"] = pd.to_datetime(daily_df["Date"])
    if daily_df.duplicated(KEYS).any():
        raise ValueError("Duplicate product/date keys in product_daily_demand.parquet. Run preprocess.py again.")
```

**Dòng 94–102.** Dòng 95–99 chọn ngày trong train có bán, nhóm theo mã và đếm ngày riêng biệt. Dòng 100 lấy danh sách mã đạt ngưỡng. Dòng 101 lọc toàn bộ lịch sử theo danh sách đó.

```python
    # 1. Filter to exact same modeling cohort (MIN_ACTIVE_DAYS >= 10 in training window)
    train_active = (
        daily_df.loc[(daily_df["Date"] <= TRAIN_END) & (daily_df["DailyDemand"] > 0)]
        .groupby("StockCode")["Date"]
        .nunique()
    )
    keep_products = set(train_active[train_active >= MIN_ACTIVE_DAYS].index)
    daily_df = daily_df[daily_df["StockCode"].isin(keep_products)].copy()
```

**Dòng 103–106.** Dòng 104 lùi mỗi ngày về thứ Hai tương ứng. Ví dụ thứ Tư lùi 2 ngày. Dòng 105 cộng 6 ngày từ thứ Hai để ra Chủ nhật.

```python
    # Align Date to Monday of each week and keep only complete 7-day weeks
    daily_df["WeekStart"] = daily_df["Date"] - pd.to_timedelta(daily_df["Date"].dt.dayofweek, unit="D")
    daily_df["WeekEnd"] = daily_df["WeekStart"] + pd.Timedelta(days=6)
```

**Dòng 107–119.** In số mã. Dòng 108–110 gom theo mã và tuần. Dòng 111 cộng lượng bán, 112 lấy trung bình giá, 113 cộng số hóa đơn, 114 đếm số ngày bán dương, 115 đếm tất cả dòng ngày kể cả ngày bán 0. Dòng 117–118 sắp theo mã và thời gian rồi đánh lại chỉ mục.

```python
    print(f"Aggregating {len(keep_products)} modeled products to complete 7-day weeks...")
    weekly_df = (
        daily_df.groupby(["StockCode", "WeekStart", "WeekEnd"], as_index=False)
        .agg(
            WeeklyDemand=("DailyDemand", "sum"),
            UnitPrice=("UnitPrice", "mean"),
            InvoiceCount=("InvoiceCount", "sum"),
            ActiveDaysInWeek=("DailyDemand", lambda x: int(np.sum(x > 0))),
            ObservedDays=("Date", "size"),
        )
        .sort_values(["StockCode", "WeekStart"], kind="stable")
        .reset_index(drop=True)
    )
```

**Dòng 120–124.** Giữ tuần có đủ 7 dòng ngày và bỏ cột đếm. Dòng 121 lấy khoảng cách giữa hai tuần kế tiếp trong mỗi mã. Dòng 122–123 dừng nếu khoảng cách khác 7 ngày, vì khi ấy lùi một dòng sẽ gặp sai tuần.

```python
    weekly_df = weekly_df.loc[weekly_df["ObservedDays"].eq(7)].drop(columns="ObservedDays").copy()
    week_gaps = weekly_df.groupby("StockCode")["WeekStart"].diff().dropna()
    if week_gaps.ne(pd.Timedelta(days=7)).any():
        raise ValueError("Complete weeks must be consecutive per product. Rebuild the daily demand panel.")
```

**Dòng 125–129.** Dòng 126 điền giá trống bằng giá gần nhất trước đó của cùng sản phẩm. Dòng 127 lùi một tuần để tại đầu tuần chỉ thấy giá đã biết. Dòng 128 xóa cột tạm.

```python
    # Forward-fill UnitPrice strictly forward in time (NEVER bfill across future splits!)
    weekly_df["_pf"] = weekly_df.groupby("StockCode")["UnitPrice"].ffill()
    weekly_df["PriceLag_1W"] = weekly_df.groupby("StockCode")["_pf"].shift(1)
    weekly_df.drop(columns=["_pf"], inplace=True)
```

**Dòng 130–132.** Tính tỷ lệ các dòng sản phẩm–tuần có lượng bán 0 rồi in số dòng và tỷ lệ phần trăm.

```python
    zero_ratio = float((weekly_df["WeeklyDemand"] == 0).mean())
    print(f"Weekly dataset total rows: {len(weekly_df)}, zero demand ratio: {zero_ratio * 100:.2f}%")
```

**Dòng 133–137.** Dòng 134 lấy năm, 135 lấy tháng, 136 lấy số thứ tự tuần ISO từ ngày đầu tuần. Danh sách ở dòng 172 quyết định cột thực sự dùng.

```python
    # Calendar features
    weekly_df["Year"] = weekly_df["WeekStart"].dt.year
    weekly_df["Month"] = weekly_df["WeekStart"].dt.month
    weekly_df["WeekOfYear"] = weekly_df["WeekStart"].dt.isocalendar().week.astype(int)
```

**Dòng 138–144.** Dòng 139 tách chuỗi lượng bán cho từng sản phẩm. Dòng 140–143 lùi lần lượt 1, 2, 4, 8 tuần. Ví dụ Lag_2W của tuần 10 là lượng bán tuần 8.

```python
    # Lag and rolling features (strictly shifted >= 1 week)
    grp = weekly_df.groupby("StockCode")["WeeklyDemand"]
    weekly_df["Lag_1W"] = grp.shift(1)
    weekly_df["Lag_2W"] = grp.shift(2)
    weekly_df["Lag_4W"] = grp.shift(4)
    weekly_df["Lag_8W"] = grp.shift(8)
```

**Dòng 145–152.** Dịch trước một tuần và nhóm lại theo mã. Dòng 147–150 tính trung bình 4 tuần, trung bình 8 tuần, độ lệch chuẩn 4 tuần và tổng 4 tuần từ chuỗi đã dịch. min_periods=1 cho phép dùng lịch sử ngắn hơn cửa sổ. Dòng 149 điền 0 nếu chưa tính được độ lệch chuẩn. Dòng 151 bỏ cột tạm.

```python
    weekly_df["_s"] = grp.shift(1)
    s_grp = weekly_df.groupby("StockCode")["_s"]
    weekly_df["RollingMean_4W"] = s_grp.transform(lambda s: s.rolling(4, min_periods=1).mean())
    weekly_df["RollingMean_8W"] = s_grp.transform(lambda s: s.rolling(8, min_periods=1).mean())
    weekly_df["RollingStd_4W"] = s_grp.transform(lambda s: s.rolling(4, min_periods=1).std()).fillna(0.0)
    weekly_df["RollingSum_4W"] = s_grp.transform(lambda s: s.rolling(4, min_periods=1).sum())
    weekly_df.drop(columns=["_s"], inplace=True)
```

**Dòng 153–156.** Lấy số hóa đơn tuần trước. Dòng 155 bỏ tuần chưa có lịch sử một tuần.

```python
    weekly_df["InvoiceCountLag_1W"] = weekly_df.groupby("StockCode")["InvoiceCount"].shift(1)

    weekly_df = weekly_df.dropna(subset=["Lag_1W"]).copy()
```

**Dòng 157–171.** Dòng 158 giữ tuần kết thúc trong train. Dòng 159 yêu cầu cả hai đầu tuần nằm trong validation. Dòng 160 giữ tuần bắt đầu từ đầu test. Dòng 162–164 tạo ba bảng theo điều kiện tương ứng. Dòng 166 in kích thước, dòng 168–170 ghi ba tệp.

```python
    # Strict non-overlapping split boundaries: neither start nor end of a week may cross a split boundary
    train_mask = weekly_df["WeekEnd"] <= TRAIN_END
    val_mask = (weekly_df["WeekStart"] >= VAL_START) & (weekly_df["WeekEnd"] <= VAL_END)
    test_mask = weekly_df["WeekStart"] >= TEST_START

    train_df = weekly_df[train_mask].copy()
    val_df = weekly_df[val_mask].copy()
    test_df = weekly_df[test_mask].copy()

    print(f"Strict Weekly Splits: Train={len(train_df)}, Val={len(val_df)}, Test={len(test_df)}")

    train_df.to_parquet(DATA_MODEL / "weekly_train.parquet", index=False)
    val_df.to_parquet(DATA_MODEL / "weekly_val.parquet", index=False)
    test_df.to_parquet(DATA_MODEL / "weekly_test.parquet", index=False)
```

**Dòng 172–179.** Dòng 173 chọn biến lịch. Dòng 174 chọn các tuần trễ. Dòng 175 chọn thống kê trượt. Dòng 176 chọn giá và hóa đơn trễ. Dòng 178 đặt danh sách biến phân loại rỗng.

```python
    feature_cols = [
        "Month", "WeekOfYear",
        "Lag_1W", "Lag_2W", "Lag_4W", "Lag_8W",
        "RollingMean_4W", "RollingMean_8W", "RollingStd_4W", "RollingSum_4W",
        "PriceLag_1W", "InvoiceCountLag_1W",
    ]
    cat_cols = []
```

**Dòng 180–195.** Dòng 181 điền trung vị và chuẩn hóa cột số. Dòng 182 khai báo xử lý nhãn nếu có. Dòng 183 bỏ cột ngoài danh sách. Dòng 185–192 lấy đầu vào X và đáp án y cho train, validation và test. Đích là tổng bán cả tuần. Dòng 194 tạo nơi lưu điểm.

```python
    transformer = ColumnTransformer([
        ("num", make_pipeline(SimpleImputer(strategy="median"), StandardScaler()), feature_cols),
        ("cat", make_pipeline(SimpleImputer(strategy="most_frequent"), OneHotEncoder(handle_unknown="ignore")), cat_cols),
    ], remainder="drop")

    X_train = train_df[feature_cols + cat_cols]
    y_train = train_df["WeeklyDemand"].to_numpy(dtype=np.float64)

    X_val = val_df[feature_cols + cat_cols]
    y_val = val_df["WeeklyDemand"].to_numpy(dtype=np.float64)

    X_test = test_df[feature_cols + cat_cols]
    y_test = test_df["WeeklyDemand"].to_numpy(dtype=np.float64)

    results = {}
```

**Dòng 196–207.** Dòng 197–198 lấy lượng tuần liền trước làm dự báo. Dòng 199–202 chấm validation và test. Dòng 203–206 chấm mốc lấy trung bình tối đa tám tuần trước trên cùng các hàng.

```python
    # 1. Baseline Lag-1W
    lag1_val_pred = val_df["Lag_1W"].to_numpy(dtype=np.float64)
    lag1_test_pred = test_df["Lag_1W"].to_numpy(dtype=np.float64)
    results["Lag1W_Baseline"] = {
        "val": evaluate_metrics(y_val, lag1_val_pred),
        "test": evaluate_metrics(y_test, lag1_test_pred),
    }
    results["RollingMean8W_Baseline"] = {
        "val": evaluate_metrics(y_val, val_df["RollingMean_8W"].to_numpy(dtype=np.float64)),
        "test": evaluate_metrics(y_test, test_df["RollingMean_8W"].to_numpy(dtype=np.float64)),
    }
```

**Dòng 208–221.** Dòng 209 báo tiến độ. Dòng 210–213 ghép bản sao bộ xử lý với bộ phân loại. Dòng 214–217 ghép bản sao khác với bộ hồi quy tối ưu độ lệch tuyệt đối. Dòng 218 học nhãn tuần có bán. Dòng 219 đánh dấu tuần bán dương. Dòng 220 chỉ học số lượng trên các tuần này.

```python
    # 2. TwoStageWeekly (Hurdle Classifier + L1 Regressor)
    print("Training TwoStageWeekly (Hurdle) on weekly dataset...")
    w_clf = make_pipeline(
        clone(transformer),
        HistGradientBoostingClassifier(max_iter=180, max_leaf_nodes=31, l2_regularization=2.0, random_state=42),
    )
    w_reg = make_pipeline(
        clone(transformer),
        HistGradientBoostingRegressor(loss="absolute_error", max_iter=250, max_leaf_nodes=31, l2_regularization=2.0, random_state=42),
    )
    w_clf.fit(X_train, (y_train > 0).astype(int))
    pos_mask = y_train > 0
    w_reg.fit(X_train.loc[pos_mask], y_train[pos_mask])
```

**Dòng 222–232.** Lấy xác suất có bán trên validation. Dòng 223 lấy lượng dự báo dương hoặc 0. Dòng 224–225 đặt ngưỡng khởi tạo và sai số vô cùng lớn. Dòng 226 thử các ngưỡng. Dòng 227 giữ lượng dự báo khi xác suất đủ cao. Dòng 228 chấm. Dòng 229–231 chỉ cập nhật ngưỡng khi MAE validation giảm.

```python
    p_val = w_clf.predict_proba(X_val)[:, 1]
    pos_val = np.maximum(0.0, w_reg.predict(X_val))
    best_th = 0.50
    best_th_mae = float("inf")
    for th in np.arange(0.20, 0.85, 0.05):
        cand = (p_val >= th) * pos_val
        m = evaluate_metrics(y_val, cand)
        if m["MAE"] < best_th_mae:
            best_th_mae = m["MAE"]
            best_th = round(float(th), 2)
```

**Dòng 233–242.** Áp dụng ngưỡng tốt nhất trên validation. Dòng 234–236 tính xác suất, lượng và dự báo cho test. Dòng 237–241 lưu điểm từng tập cùng ngưỡng.

```python
    hurdle_val_pred = (p_val >= best_th) * pos_val
    p_test = w_clf.predict_proba(X_test)[:, 1]
    pos_test = np.maximum(0.0, w_reg.predict(X_test))
    hurdle_test_pred = (p_test >= best_th) * pos_test
    results["TwoStageWeekly"] = {
        "val": evaluate_metrics(y_val, hurdle_val_pred),
        "test": evaluate_metrics(y_test, hurdle_test_pred),
        "sale_probability_threshold": best_th,
    }
```

**Dòng 243–255.** Dòng 244 thử hồi quy tuyến tính có phạt Ridge. Dòng 245 thử rừng cây. Dòng 246 thử boosting với sai số tuyệt đối, dòng 247 với sai số bình phương. Dòng 250–254 thêm XGBoost nếu import được.

```python
    models = {
        "Ridge": Ridge(alpha=10.0),
        "RandomForest": RandomForestRegressor(n_estimators=80, min_samples_leaf=5, max_features=0.8, n_jobs=1, random_state=42),
        "HistGB_L1": HistGradientBoostingRegressor(loss="absolute_error", max_iter=250, max_leaf_nodes=31, l2_regularization=2.0, random_state=42),
        "HistGB_L2": HistGradientBoostingRegressor(loss="squared_error", max_iter=200, max_leaf_nodes=31, l2_regularization=2.0, random_state=42),
    }

    try:
        from xgboost import XGBRegressor
        models["XGBoost"] = XGBRegressor(n_estimators=200, max_depth=6, learning_rate=0.05, subsample=0.8, colsample_bytree=0.8, n_jobs=1, random_state=42)
    except ImportError:
        pass
```

**Dòng 256–266.** Duyệt từng mô hình. Dòng 257 in tên, 258 nối bộ xử lý, 259 học trên train, 260–261 dự báo hai tập và chặn âm, 262–265 lưu điểm.

```python
    for name, est in models.items():
        print(f"Training {name} on weekly dataset...")
        pipe = make_pipeline(clone(transformer), est)
        pipe.fit(X_train, y_train)
        val_pred = np.maximum(0.0, pipe.predict(X_val))
        test_pred = np.maximum(0.0, pipe.predict(X_test))
        results[name] = {
            "val": evaluate_metrics(y_val, val_pred),
            "test": evaluate_metrics(y_test, test_pred),
        }
```

**Dòng 267–269.** Loại các mốc đơn giản khỏi danh sách ứng viên. Dòng 268 chọn mô hình có WAPE validation thấp nhất. Phân biệt dòng 229 chọn ngưỡng của riêng mô hình hai tầng bằng MAE.

```python
    candidate_models = [name for name in results if not name.endswith("_Baseline")]
    best_model_name = min(candidate_models, key=lambda m: results[m]["val"]["WAPE"])
```

**Dòng 270–279.** Ban đầu chưa có tên mô hình ngày. Dòng 271–275 nếu có dự báo ngày hợp lệ thì đọc tên và xác định thứ Hai của mỗi ngày. Dòng 276–279 gom từng sản phẩm–tuần, cộng dự báo, cộng lượng thật và đếm ngày.

```python
    daily_model = None
    if daily_reference is not None:
        daily_model = daily_report["selected_model"]
        daily_reference["WeekStart"] = daily_reference["Date"] - pd.to_timedelta(
            daily_reference["Date"].dt.dayofweek, unit="D"
        )
        d_weekly = (
            daily_reference.groupby(["StockCode", "WeekStart"], as_index=False)
            .agg(DailySumPred=("PredictedDemand", "sum"), DailySumActual=("DailyDemand", "sum"), Days=("Date", "size"))
        )
```

**Dòng 280–289.** Ghép tổng ngày vào từng tuần test theo mã và ngày đầu tuần, kiểm tra quan hệ một–một. Dòng 283–284 dừng nếu thiếu ngày hoặc tổng thực không khớp. Dòng 285–288 chỉ ghi điểm test đối chứng. Dự báo ngày giữa tuần có thể dùng thông tin mới hơn dự báo phát hành đầu tuần.

```python
        merged_test = test_df[["StockCode", "WeekStart", "WeeklyDemand"]].merge(
            d_weekly, on=["StockCode", "WeekStart"], how="left", validate="one_to_one"
        )
        if not (merged_test["Days"].eq(7) & merged_test["DailySumActual"].eq(merged_test["WeeklyDemand"])).all():
            raise ValueError("Daily predictions do not cover the current weekly test data. Rebuild daily splits and run modeling.py.")
        results[f"Daily_{daily_model}_SummedToWeekly"] = {
            "val": {},
            "test": evaluate_metrics(merged_test["WeeklyDemand"].to_numpy(), merged_test["DailySumPred"].to_numpy()),
        }
```

**Dòng 290–315.** Dòng 291 mô tả phạm vi. Dòng 292–297 ghi số mã, số dòng và kích thước ba tập. Dòng 298–300 ghi khoảng ngày mỗi tập. Dòng 301–302 ghi tỷ lệ bán 0 toàn bảng và test. Dòng 304–307 ghi mô hình thắng, tên đối chứng ngày, lưu ý thời điểm dự báo và toàn bộ điểm. Dòng 308–314 ghi các quyết định kiểm tra dữ liệu.

```python
    report = {
        "description": f"Weekly demand forecasting on {len(keep_products)} training-selected products and complete 7-day weeks",
        "weekly_dataset_summary": {
            "modeled_products": len(keep_products),
            "total_rows": len(weekly_df),
            "train_rows": len(train_df),
            "val_rows": len(val_df),
            "test_rows": len(test_df),
            "train_week_range": [str(train_df["WeekStart"].min().date()), str(train_df["WeekEnd"].max().date())],
            "val_week_range": [str(val_df["WeekStart"].min().date()), str(val_df["WeekEnd"].max().date())],
            "test_week_range": [str(test_df["WeekStart"].min().date()), str(test_df["WeekEnd"].max().date())],
            "zero_demand_percentage": round(float(zero_ratio * 100), 2),
            "test_zero_demand_percentage": round(float((test_df["WeeklyDemand"] == 0).mean() * 100), 2),
        },
        "selected_best_model_by_val_wape": best_model_name,
        "daily_reference_model": daily_model,
        "daily_sum_comparison_note": "Daily one-step forecasts may use observations from earlier days of the same week; this is a rolling-update reference, not an equal-information start-of-week forecast.",
        "models_performance": results,
        "qa_remediations_applied": [
            f"Selected {len(keep_products)} products with >= {MIN_ACTIVE_DAYS} active training days.",
            "Excluded partial weeks before constructing lags. Each scored target week lies entirely within its split.",
            "Removed .bfill() on UnitPrice to prevent future price leakage into training weeks.",
            "Removed raw Year feature to avoid out-of-range extrapolation drift on 2011 test data.",
        ],
    }
```

**Dòng 316–325.** Chọn đường dẫn báo cáo. Dòng 317 mở tệp để ghi, 318 xuất JSON, 319 in đường dẫn. Dòng 321 chọn mô hình có điểm test. Dòng 322–324 lấy WAPE, R², MAE theo cùng thứ tự.

```python
    report_file = REPORT_DIR / "weekly_modeling_report.json"
    with open(report_file, "w") as f:
        json.dump(report, f, indent=2)
    print(f"Weekly report saved to {report_file}")

    plot_models = [m for m in results.keys() if results[m]["test"]]
    test_wapes = [results[m]["test"]["WAPE"] for m in plot_models]
    test_r2s = [results[m]["test"]["R2"] for m in plot_models]
    test_maes = [results[m]["test"]["MAE"] for m in plot_models]
```

**Dòng 326–353.** Dựng ba ô hình và chọn màu. Dòng 329–333 vẽ WAPE, đặt tiêu đề, tên trục, đường tham chiếu 1 và xoay nhãn. Dòng 335–338 vẽ R². Dòng 340–343 vẽ MAE. Dòng 345 chỉnh bố cục, 346 chọn đường dẫn, 347 lưu hình, 348 đóng, 349 báo xong. Dòng 352–353 chạy main khi gọi trực tiếp.

```python
    fig, axes = plt.subplots(1, 3, figsize=(16, 4.8))
    colors = ["#94a3b8", "#10b981", "#38bdf8", "#818cf8", "#34d399", "#f59e0b", "#ec4899", "#6366f1", "#64748b"][:len(plot_models)]

    axes[0].bar(plot_models, test_wapes, color=colors)
    axes[0].set_title("Weekly Test WAPE (Lower is Better)")
    axes[0].set_ylabel("WAPE")
    axes[0].axhline(1.0, color="r", linestyle="--", alpha=0.6)
    axes[0].tick_params(axis="x", rotation=30)

    axes[1].bar(plot_models, test_r2s, color=colors)
    axes[1].set_title("Weekly Test R2 (Higher is Better)")
    axes[1].set_ylabel("R2 Score")
    axes[1].tick_params(axis="x", rotation=30)

    axes[2].bar(plot_models, test_maes, color=colors)
    axes[2].set_title("Weekly Test MAE (Lower is Better)")
    axes[2].set_ylabel("MAE")
    axes[2].tick_params(axis="x", rotation=30)

    plt.tight_layout()
    fig_path = FIGURE_DIR / "weekly_model_comparison.png"
    plt.savefig(fig_path, dpi=180)
    plt.close()
    print("Done.")


if __name__ == "__main__":
    main()
```

## intermittent_models.py

**Dòng 1–20.** Tên ba phương pháp cho sản phẩm có nhiều ngày bán 0. Dòng 4 mô tả tập so sánh. Dòng 6–9 liệt kê bảng dự báo, báo cáo, mẫu CSV và hình. Dòng 12–19 nhập công cụ kiểu dữ liệu, JSON, đường dẫn, vẽ, tính mảng, xử lý bảng và kiểm tra dữ liệu chung.

```python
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
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from prediction_artifacts import KEYS, prediction_artifact, read_aligned_predictions
```

**Dòng 21–32.** Dòng 21–25 dựng đường dẫn gốc, dữ liệu, dự báo, báo cáo và hình. Dòng 27–30 khai báo các mốc ngày. Việc chấm validation và test bên dưới dùng VAL_START, VAL_END và TEST_START.

```python
ROOT = Path(__file__).resolve().parent
DATA_MODEL = ROOT / "data" / "model"
PRED_DIR = DATA_MODEL / "predictions"
REPORT_DIR = ROOT / "reports"
FIGURE_DIR = REPORT_DIR / "figures"

TRAIN_END = pd.Timestamp("2010-11-30")
VAL_START = pd.Timestamp("2010-12-01")
VAL_END = pd.Timestamp("2011-02-28")
TEST_START = pd.Timestamp("2011-03-01")
```

**Dòng 33–44.** Khai báo Croston dùng chuỗi lượng bán của một mã, hệ số học alpha và cờ bật SBA. Dòng 34–38 mô tả hệ số hiệu chỉnh. Dòng 39 đếm số ngày, 40 tạo mảng kết quả bằng 0, 41 tìm vị trí bán dương. Dòng 42–43 trả toàn 0 nếu chưa từng bán.

```python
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
```

**Dòng 45–50.** Bật SBA thì nhân dự báo với 1 − alpha/2. Dòng 46 tìm ngày bán đầu tiên. Dòng 47 khởi tạo lượng mỗi lần bán z. Dòng 48 khởi tạo khoảng chờ p, cộng 1 vì chỉ mục bắt đầu ở 0. Dòng 49 lấy lượng chia thời gian chờ để ra lượng bình quân một ngày.

```python
    bias_factor = (1.0 - alpha / 2.0) if sba else 1.0
    first_nz = nz_indices[0]
    z = float(series[first_nz])
    p = float(first_nz + 1)
    q = bias_factor * (z / p)
```

**Dòng 51–62.** Nhớ ngày bán trước. Dòng 52 duyệt từ ngày tiếp theo. Dòng 53 ghi dự báo trước khi dòng 54 đọc lượng thật hôm nay. Dòng 55 chỉ cập nhật khi có bán. Dòng 56 pha lượng mới với ước lượng cũ. Dòng 57 làm tương tự cho khoảng cách giữa hai lần bán. Dòng 58 tính dự báo mới. Dòng 59 nhớ ngày bán, 60 trả cả chuỗi.

```python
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
```

**Dòng 63–74.** Hàm TSB có alpha cho số lượng và beta cho xác suất. Dòng 64–68 mô tả việc cập nhật cả ngày 0. Dòng 69–73 đếm ngày, tạo dự báo 0, tìm ngày dương và thoát sớm nếu không có.

```python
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
```

**Dòng 75–78.** Tìm lần bán đầu, dòng 76 lấy lượng bán làm z, dòng 77 đặt xác suất ban đầu bằng một lần bán chia số ngày đã qua. Ở đây p là xác suất.

```python
    first_nz = nz_indices[0]
    z = float(series[first_nz])
    p = 1.0 / float(first_nz + 1)
```

**Dòng 79–89.** Duyệt từng ngày sau lần bán đầu. Dòng 80 ghi xác suất nhân số lượng trước khi quan sát hôm nay. Dòng 81 lấy lượng thực. Dòng 82–84 nếu có bán, kéo p về phía 1 và cập nhật z. Dòng 85–86 nếu không bán, giảm p bằng cách nhân 1 − beta. Dòng 87 trả kết quả. Ví dụ p=0,5 và beta=0,2 thì sau một ngày 0, p còn 0,4.

```python
    for t in range(first_nz + 1, n):
        forecast[t] = p * z
        y_t = series[t]
        if y_t > 0:
            p = beta * 1.0 + (1.0 - beta) * p
            z = alpha * y_t + (1.0 - alpha) * z
        else:
            p = (1.0 - beta) * p
    return forecast
```

**Dòng 90–106.** Hàm chấm điểm. Dòng 92 tính MAE. Dòng 93 tính RMSE. Dòng 94–95 tính WAPE, trả NaN nếu tổng bán bằng 0. Dòng 96 lấy tổng độ lệch bình phương quanh trung bình, 97 lấy tổng bình phương sai số, 98 tính R². Dòng 99–104 trả từng chỉ số đã làm tròn năm chữ số.

```python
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
```

**Dòng 107–117.** Khai báo hàm chạy. Dòng 108–110 tạo thư mục. Dòng 112 thông báo. Dòng 113–116 đọc lần lượt ba bảng và chỉ lấy khóa mã/ngày cùng lượng bán.

```python
def main():
    REPORT_DIR.mkdir(exist_ok=True, parents=True)
    FIGURE_DIR.mkdir(exist_ok=True, parents=True)
    PRED_DIR.mkdir(exist_ok=True, parents=True)

    print("Loading chronological daily demand splits...")
    train_df, val_df, test_df = (
        pd.read_parquet(DATA_MODEL / f"{split}.parquet", columns=KEYS + ["DailyDemand"])
        for split in ("train", "val", "test")
    )
```

**Dòng 118–129.** Đặt đường dẫn dự báo ngày. Dòng 119–120 để trống tên và điểm đối chứng. Dòng 121–125 kiểm tra tệp nếu có. Dòng 126–128 lấy tên mô hình ngày, điểm test và điểm Lag-1 từ báo cáo tương thích.

```python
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
```

**Dòng 130–140.** Tạo tập mã test. Dòng 131–132 dừng nếu mã ở train hoặc validation khác test. Dòng 133–137 nối ba bảng theo chiều dòng, sắp theo mã và ngày rồi đánh lại chỉ mục. Dòng 138–139 dừng khi trùng khóa.

```python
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
```

**Dòng 141–150.** In kích thước và bước sắp thực hiện. Dòng 144 đặt các giá trị alpha cần thử, 145 đặt beta. Dòng 147–149 tạo ba danh sách rỗng chứa chuỗi và điều kiện chọn ngày.

```python
    print(f"Total time-series rows for {len(test_products)} modeled products: {len(daily_df)}")
    print("Tuning hyperparameters on validation split...")

    alpha_grid = [0.05, 0.10, 0.15, 0.20, 0.30]
    beta_grid = [0.05, 0.10, 0.20, 0.30, 0.40]

    grouped_series = []
    val_slices = []
    test_slices = []
```

**Dòng 151–160.** Lặp qua từng mã. Dòng 152 lấy chuỗi số lượng, 153 lấy ngày, 154 lưu chuỗi, 155 đánh dấu ngày validation, 156 đánh dấu ngày test. Dòng 158–159 ghép các lượng thực thuộc mỗi tập theo cùng thứ tự sản phẩm.

```python
    for _, group in daily_df.groupby("StockCode", sort=False):
        s = group["DailyDemand"].to_numpy(dtype=np.float64)
        g_dates = group["Date"].to_numpy()
        grouped_series.append(s)
        val_slices.append((g_dates >= VAL_START) & (g_dates <= VAL_END))
        test_slices.append(g_dates >= TEST_START)

    y_val_actual = np.concatenate([s[m] for s, m in zip(grouped_series, val_slices)])
    y_test_actual = np.concatenate([s[m] for s, m in zip(grouped_series, test_slices)])
```

**Dòng 161–169.** Đặt alpha khởi tạo và điểm tốt nhất là vô cùng lớn. Dòng 163 duyệt alpha. Dòng 164 dự báo mỗi chuỗi bằng Croston và chỉ lấy các dòng validation. Dòng 165 chấm trên tất cả mã. Dòng 166–168 nếu WAPE giảm thì lưu điểm và alpha.

```python
    best_croston_alpha = 0.05
    best_croston_wape = float("inf")
    for a in alpha_grid:
        val_preds = [croston_forecast(s, alpha=a, sba=False)[m] for s, m in zip(grouped_series, val_slices)]
        metrics = evaluate_predictions(y_val_actual, np.concatenate(val_preds))
        if metrics["WAPE"] < best_croston_wape:
            best_croston_wape = metrics["WAPE"]
            best_croston_alpha = a
```

**Dòng 170–178.** Dòng 170–177 lặp lại phép chọn alpha riêng cho SBA. Khác biệt tại dòng 173 là bật hiệu chỉnh sba=True.

```python
    best_sba_alpha = 0.05
    best_sba_wape = float("inf")
    for a in alpha_grid:
        val_preds = [croston_forecast(s, alpha=a, sba=True)[m] for s, m in zip(grouped_series, val_slices)]
        metrics = evaluate_predictions(y_val_actual, np.concatenate(val_preds))
        if metrics["WAPE"] < best_sba_wape:
            best_sba_wape = metrics["WAPE"]
            best_sba_alpha = a
```

**Dòng 179–188.** Khởi tạo cặp alpha/beta và điểm TSB. Dòng 181–182 thử từng tổ hợp. Dòng 183 tạo dự báo TSB lấy phần validation, 184 chấm, 185–187 cập nhật điểm và cặp tham số tốt nhất.

```python
    best_tsb_params = (0.10, 0.20)
    best_tsb_wape = float("inf")
    for a in alpha_grid:
        for b in beta_grid:
            val_preds = [tsb_forecast(s, alpha=a, beta=b)[m] for s, m in zip(grouped_series, val_slices)]
            metrics = evaluate_predictions(y_val_actual, np.concatenate(val_preds))
            if metrics["WAPE"] < best_tsb_wape:
                best_tsb_wape = metrics["WAPE"]
                best_tsb_params = (a, b)
```

**Dòng 189–201.** Ba dòng in các tham số và điểm validation. Dòng 193 thông báo đánh giá cuối. Dòng 194–196 dùng tham số đã chốt để lấy dự báo test của Croston, SBA và TSB. Dòng 198–200 tính điểm cho từng phương pháp.

```python
    print(f"Best Croston alpha: {best_croston_alpha} (Val WAPE: {best_croston_wape:.5f})")
    print(f"Best SBA alpha:     {best_sba_alpha} (Val WAPE: {best_sba_wape:.5f})")
    print(f"Best TSB params:    alpha={best_tsb_params[0]}, beta={best_tsb_params[1]} (Val WAPE: {best_tsb_wape:.5f})")

    print("Evaluating models on TEST split...")
    y_croston_test = np.concatenate([croston_forecast(s, alpha=best_croston_alpha, sba=False)[m] for s, m in zip(grouped_series, test_slices)])
    y_sba_test = np.concatenate([croston_forecast(s, alpha=best_sba_alpha, sba=True)[m] for s, m in zip(grouped_series, test_slices)])
    y_tsb_test = np.concatenate([tsb_forecast(s, alpha=best_tsb_params[0], beta=best_tsb_params[1])[m] for s, m in zip(grouped_series, test_slices)])

    croston_test_metrics = evaluate_predictions(y_test_actual, y_croston_test)
    sba_test_metrics = evaluate_predictions(y_test_actual, y_sba_test)
    tsb_test_metrics = evaluate_predictions(y_test_actual, y_tsb_test)
```

**Dòng 202–213.** Dòng 203 sao chép khóa và đáp án cho test. Dòng 204–206 thêm ba cột dự báo. Dòng 207–210 kiểm tra toàn bộ khóa và đáp án so với test đã sắp xếp, dừng khi lệch. Dòng 211–212 ghi bảng để nhánh tồn kho tái sử dụng.

```python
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
```

**Dòng 214–234.** Dòng 215–218 ghi mô tả, cách dự báo từng ngày, mô hình tham chiếu và dấu nhận dạng dữ liệu. Dòng 219–223 lưu tham số từng phương pháp. Dòng 224–228 ghi WAPE validation. Dòng 229–234 ghi điểm test, dấu ** đưa các mục đối chứng vào cùng bảng.

```python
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
```

**Dòng 235–246.** Dòng 236 mô tả cập nhật Croston, 237 mô tả SBA, 238 chèn kết quả TSB. Dòng 241–245 bổ sung điểm mô hình ngày nếu có.

```python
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
```

**Dòng 247–256.** Chọn nơi lưu JSON. Dòng 248 mở tệp, 249 ghi, 250 in đường dẫn. Dòng 252 lấy tên mô hình. Dòng 253–255 lấy WAPE, MAE, RMSE theo thứ tự tên.

```python
    report_path = REPORT_DIR / "intermittent_models_report.json"
    with open(report_path, "w") as f:
        json.dump(report, f, indent=2)
    print(f"Report saved to {report_path}")

    models = list(report["test_metrics"])
    wapes = [report["test_metrics"][m].get("WAPE", 0) for m in models]
    maes = [report["test_metrics"][m].get("MAE", 0) for m in models]
    rmses = [report["test_metrics"][m].get("RMSE", 0) for m in models]
```

**Dòng 257–281.** Dựng ba ô hình và bảng màu. Dòng 260–265 vẽ WAPE, đặt tiêu đề và nhãn, kẻ đường WAPE=1, xoay nhãn, hiện chú giải. Dòng 267–270 vẽ MAE. Dòng 272–275 vẽ RMSE. Dòng 277–280 căn bố cục, chọn tên tệp, lưu rồi đóng hình.

```python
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
```

**Dòng 282–292.** Sao chép 1.000 dòng đầu. Dòng 283–285 làm tròn ba cột dự báo để đọc. Dòng 286 chọn đường dẫn, 287 xuất CSV, 288 báo xong. Dòng 291–292 gọi main khi chạy trực tiếp.

```python
    sample_df = test_aligned.head(1000).copy()
    sample_df["Croston_Pred"] = sample_df["Croston_Pred"].round(3)
    sample_df["SBA_Pred"] = sample_df["SBA_Pred"].round(3)
    sample_df["TSB_Pred"] = sample_df["TSB_Pred"].round(3)
    sample_path = REPORT_DIR / "intermittent_predictions_sample.csv"
    sample_df.to_csv(sample_path, index=False)
    print("Done.")


if __name__ == "__main__":
    main()
```

## inventory_cost.py

**Dòng 1–17.** Phần mô tả đặt vấn đề chọn lượng nhập khi thiếu và thừa có chi phí khác nhau. Dòng 4–5 nêu hiện tượng nhiều ngày bán 0 kéo phân vị về 0. Dòng 6–10 mô tả mô hình hai tầng và các đối chứng. Dòng 13–15 liệt kê báo cáo và hai hình.

```python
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
```

**Dòng 18–41.** Bật chú thích kiểu trì hoãn. Dòng 20–24 nhập JSON, đường dẫn, vẽ hình, mảng và bảng. Dòng 25–30 nhập công cụ tạo pipeline, mô hình cây và bộ xử lý biến. Dòng 32 dùng chung danh sách cột loại với mô hình ngày. Dòng 33 nhập hàm kiểm tra dự báo. Dòng 35–39 đặt đường dẫn.

```python
from __future__ import annotations

import json
from pathlib import Path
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
```

**Dòng 42–53.** Khai báo hàm tính chi phí. Dòng 43 là lượng thực, 44 là lượng dự kiến chuẩn bị, 45 là chi phí mỗi đơn vị thiếu, 46 là chi phí mỗi đơn vị thừa. Dòng 47 khai báo trả về bảng tên chỉ số → số. Dòng 48–53 giới thiệu ba cách đo phục vụ khách.

```python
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
```

**Dòng 54–57.** Lấy thực tế trừ dự kiến. Dòng 55 lấy phần dương làm lượng thiếu. Dòng 56 đổi dấu rồi lấy phần dương làm lượng thừa. Ví dụ cần 10, chuẩn bị 7 thì thiếu 3 và thừa 0.

```python
    err = y_true - y_pred
    underage_qty = np.maximum(0.0, err)
    overage_qty = np.maximum(0.0, -err)
```

**Dòng 58–61.** Nhân lượng thiếu với đơn giá thiếu rồi cộng toàn tập. Dòng 59 làm tương tự cho hàng thừa. Dòng 60 cộng hai khoản. Nếu Cu=3, Co=1 thì thiếu 3 đơn vị tốn 9 đơn vị chi phí mô phỏng.

```python
    total_underage_cost = float(np.sum(underage_qty * c_u))
    total_overage_cost = float(np.sum(overage_qty * c_o))
    total_cost = total_underage_cost + total_overage_cost
```

**Dòng 62–66.** Đếm số cặp mã–ngày. Dòng 63 tính chi phí trung bình mỗi cặp. Dòng 64 lấy tỷ lệ dòng có thiếu hàng. Dòng 65 lấy phần bù để ra tỷ lệ dòng đủ hàng.

```python
    n = len(y_true)
    mean_cost_per_item_day = float(total_cost / n) if n > 0 else 0.0
    stockout_rate = float(np.mean(err > 0)) if n > 0 else 0.0
    service_level = 1.0 - stockout_rate
```

**Dòng 67–71.** Đánh dấu ngày có bán. Dòng 68 chỉ xét các ngày đó và đếm tỷ lệ chuẩn bị đủ. Dòng 69 cộng tổng lượng bán. Dòng 70 lấy 1 trừ tỷ trọng số đơn vị thiếu, tức tỷ lệ đáp ứng tính theo số lượng.

```python
    pos_mask = y_true > 0
    pos_service_level = float(np.mean(y_pred[pos_mask] >= y_true[pos_mask])) if np.any(pos_mask) else 0.0
    total_demand = float(np.sum(y_true))
    volume_fill_rate = float(1.0 - np.sum(underage_qty) / total_demand) if total_demand > 0 else 0.0
```

**Dòng 72–86.** Trả kết quả. Dòng 73–74 lưu hai đơn giá. Dòng 75 tính phân vị mục tiêu lý thuyết Cu/(Cu+Co). Dòng 76–79 lưu tổng chi phí, trung bình và hai thành phần. Dòng 80–83 chuyển sang phần trăm cho tỷ lệ thiếu, đủ toàn bộ ngày, đủ trên ngày bán dương và đủ theo sản lượng.

```python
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
```

**Dòng 87–95.** Hàm chính. Dòng 88–89 tạo thư mục, 91 thông báo đọc dữ liệu. Dòng 92–94 đọc ba tập theo thời gian.

```python
def main():
    REPORT_DIR.mkdir(exist_ok=True, parents=True)
    FIGURE_DIR.mkdir(exist_ok=True, parents=True)

    print("Loading train, val, and test splits...")
    train_df = pd.read_parquet(DATA_MODEL / "train.parquet")
    val_df = pd.read_parquet(DATA_MODEL / "val.parquet")
    test_df = pd.read_parquet(DATA_MODEL / "test.parquet")
```

**Dòng 96–105.** Dòng 96–99 đọc và kiểm tra dự báo ngày theo báo cáo, tập test và tên cột. Dòng 100 lấy tên mô hình. Dòng 101–102 lấy lượng thật validation và test. Dòng 103 lấy dự báo ngày. Dòng 104 lấy lượng hôm qua làm đối chứng, thay thiếu bằng 0 và chặn âm.

```python
    pred_df, daily_report = read_aligned_predictions(
        PRED_DIR / "test_predictions.parquet", REPORT_DIR / "modeling_report.json", DATA_MODEL,
        test_df, "PredictedDemand", "modeling.py",
    )
    daily_model = daily_report["selected_model"]
    y_val = val_df["DailyDemand"].to_numpy(dtype=np.float64)
    y_test = test_df["DailyDemand"].to_numpy(dtype=np.float64)
    daily_pred = pred_df["PredictedDemand"].to_numpy(dtype=np.float64)
    lag1_pred = np.maximum(0.0, test_df["Lag_1"].fillna(0.0).to_numpy(dtype=np.float64))
```

**Dòng 106–116.** Xác định tệp dự báo gián đoạn. Dòng 107 mặc định chưa có TSB. Dòng 108–113 nếu có tệp, kiểm tra khớp test rồi lấy cột TSB. Dòng 114–115 in hướng dẫn khi thiếu tệp.

```python
    intermittent_file = PRED_DIR / "intermittent_test_predictions.parquet"
    tsb_pred = None
    if intermittent_file.exists():
        inter_df, _ = read_aligned_predictions(
            intermittent_file, REPORT_DIR / "intermittent_models_report.json", DATA_MODEL,
            test_df, "TSB_Pred", "intermittent_models.py",
        )
        tsb_pred = inter_df["TSB_Pred"].to_numpy(dtype=np.float64)
    else:
        print("TSB predictions unavailable. Run intermittent_models.py to include TSB.")
```

**Dòng 117–139.** Tạo bốn kịch bản. Mỗi mục gồm tên, Cu, Co và mô tả. Dòng 118–122 thiếu và thừa cùng giá. Dòng 123–127 thiếu đắt gấp ba. Dòng 128–132 thiếu đắt gấp chín. Dòng 133–137 thừa đắt gấp đôi. Nếu đổi số, đồng bộ tên, mô tả và phần truy xuất đích danh ở dòng 283, 301.

```python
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
```

**Dòng 140–147.** Bỏ dòng train thiếu dữ liệu hôm trước. Dòng 141–142 giới hạn 250.000 mẫu với seed cố định. Dòng 144 lọc đầu vào như mô hình ngày. Dòng 145 tìm cột phân loại, 146 lấy các cột số còn lại.

```python
    train_clean = train_df.dropna(subset=["Lag_1"]).copy()
    if len(train_clean) > 250_000:
        train_clean = train_clean.sample(n=250_000, random_state=42).sort_index()

    features = [c for c in train_clean.columns if c not in DROP and c in val_df.columns and c in test_df.columns]
    cat = [c for c in ["ProductCluster"] if c in features]
    numeric = [c for c in features if c not in cat]
```

**Dòng 148–157.** Lập bộ biến đổi. Dòng 149 điền trung vị và chuẩn hóa số. Dòng 150 khai báo điền và mã hóa nhãn. Dòng 151 bỏ cột ngoài danh sách. Dòng 153–156 tách biến đầu vào của ba tập và đáp án train.

```python
    transformer = ColumnTransformer([
        ("num", make_pipeline(SimpleImputer(strategy="median"), StandardScaler()), numeric),
        ("cat", make_pipeline(SimpleImputer(strategy="most_frequent"), OneHotEncoder(handle_unknown="ignore")), cat),
    ], remainder="drop")

    X_train = train_clean[features]
    y_train = train_clean["DailyDemand"].to_numpy(dtype=np.float64)
    X_val = val_df[features]
    X_test = test_df[features]
```

**Dòng 158–172.** Thông báo bước phân vị. Dòng 159–162 tạo pipeline dự báo phân vị 75%, tức mức mà mô hình ước tính khoảng 75% kết quả nằm ở hoặc dưới đó. Dòng 163 học trên tất cả ngày train, 164 dự đoán test rồi chặn âm. Dòng 166–171 lặp lại với phân vị 90%.

```python
    print("1. Training Unconditional Quantile Regressors (tau=0.75, tau=0.90)...")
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
```

**Dòng 173–181.** Báo bước mô hình hai tầng. Dòng 174–177 ghép bộ xử lý và phân loại. Dòng 178 học nhãn có bán. Dòng 179–180 lấy xác suất có bán cho validation và test.

```python
    print("2. Training Hurdle Newsvendor components (Sale Classifier + Positive Conditional Quantiles)...")
    clf_pipe = make_pipeline(
        clone(transformer),
        HistGradientBoostingClassifier(max_iter=180, max_leaf_nodes=31, l2_regularization=2.0, random_state=42),
    )
    clf_pipe.fit(X_train, (y_train > 0).astype(int))
    p_val = clf_pipe.predict_proba(X_val)[:, 1]
    p_test = clf_pipe.predict_proba(X_test)[:, 1]
```

**Dòng 182–197.** Lọc ngày train bán dương. Dòng 183 lấy biến đầu vào của các ngày đó, 184 lấy số lượng thật. Dòng 186 tạo bảng kết quả theo phân vị. Dòng 187 lần lượt thử 50%, 75%, 90%. Dòng 188–191 tạo bộ hồi quy cho phân vị đang xét. Dòng 192 chỉ học trên ngày dương. Dòng 193–196 lưu cặp dự báo validation và test đã chặn âm.

```python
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
```

**Dòng 198–207.** Tạo nơi chứa chi phí từng phương án và quy tắc được chọn. Dòng 201 duyệt kịch bản, 202 đọc đơn giá. Dòng 203–206 chuẩn bị tìm chi phí nhỏ nhất với điểm ban đầu vô cùng lớn.

```python
    cost_results = {}
    hurdle_tuning_details = {}

    for s_name, s_cfg in scenarios.items():
        cu, co = s_cfg["Cu"], s_cfg["Co"]
        # Tune Hurdle Newsvendor policy on validation split to minimize exact (Cu, Co) loss
        best_val_cost = float("inf")
        best_policy = None
        best_test_pred = None
```

**Dòng 208–217.** Duyệt từng phân vị đã học. Dòng 209 thử ngưỡng xác suất, 210 thử hệ số nhân lượng hàng. Dòng 211 nếu xác suất thấp thì đặt 0, còn đủ ngưỡng thì lấy phân vị nhân hệ số. Dòng 212 tính tổng chi phí trên validation. Dòng 213–216 khi chi phí giảm, lưu điểm, bộ tham số và dự báo test theo quy tắc đó. Việc chọn chỉ nhìn chi phí validation.

```python
        for q, (val_q_hat, test_q_hat) in cond_quantiles.items():
            for th in np.arange(0.10, 0.85, 0.05):
                for scale in (0.5, 0.75, 1.0, 1.25):
                    cand_val = (p_val >= th) * (val_q_hat * scale)
                    c_val = float(np.sum(cu * np.maximum(0.0, y_val - cand_val) + co * np.maximum(0.0, cand_val - y_val)))
                    if c_val < best_val_cost:
                        best_val_cost = c_val
                        best_policy = {"conditional_quantile": q, "prob_threshold": round(float(th), 2), "scale": scale}
                        best_test_pred = (p_test >= th) * (test_q_hat * scale)
```

**Dòng 218–234.** Ghi quy tắc được chọn cho kịch bản. Dòng 220–226 gom dự báo của Lag-1, mô hình ngày, hai mô hình phân vị và mô hình hai tầng. Dòng 227–228 thêm TSB nếu có. Dòng 230–233 gọi hàm chi phí cho từng mô hình trên test.

```python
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
```

**Dòng 235–238.** Dòng 236 tìm tên có tổng chi phí test nhỏ nhất trong mỗi kịch bản. Dòng 237 lặp qua các kịch bản. Đây là tóm tắt kết quả mô phỏng sau đánh giá.

```python
    cheapest_models = {
        scenario: min(results, key=lambda name: results[name]["total_cost"])
        for scenario, results in cost_results.items()
    }
```

**Dòng 239–254.** Dòng 240–244 ghi mô tả, tên mô hình ngày, trạng thái có TSB, số dòng test và giả định chi phí. Dòng 245–247 lưu quy tắc đã chọn, toàn bộ kết quả và tên phương án rẻ nhất. Dòng 248–252 viết câu kết quả với số tiền mô phỏng tương ứng.

```python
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
```

**Dòng 255–264.** Xác định đường dẫn. Dòng 256 mở tệp, 257 ghi JSON, 258 in vị trí. Dòng 260 lấy tên các kịch bản. Dòng 261 đặt thứ tự mô hình, 262 giữ mô hình có kết quả, 263 chọn màu.

```python
    report_path = REPORT_DIR / "inventory_cost_report.json"
    with open(report_path, "w") as f:
        json.dump(report, f, indent=2)
    print(f"Inventory cost report saved to {report_path}")

    scenario_keys = list(scenarios.keys())
    m_keys = ["Lag1_Baseline", "TSB", daily_model, "Quantile_0.75", "Quantile_0.90", "Hurdle_Newsvendor_Opt"]
    m_keys = [m for m in m_keys if m in cost_results[scenario_keys[0]]]
    colors = ["#94a3b8", "#818cf8", "#38bdf8", "#f59e0b", "#10b981", "#ec4899"][:len(m_keys)]
```

**Dòng 265–282.** Tạo lưới 2×2 cho bốn kịch bản. Dòng 266 dàn các ô thành danh sách. Dòng 268 ghép tên kịch bản với ô vẽ. Dòng 269 đổi chi phí sang triệu, 270 vẽ cột, 271 đặt tiêu đề, 272 đặt nhãn trục, 273 xoay tên mô hình, 274 tìm cột thấp nhất, 275–276 tô viền để nhận ra. Dòng 278–281 căn bố cục, chọn tệp, lưu và đóng. Nếu thêm kịch bản thứ năm cần tăng số ô để hiện đủ.

```python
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
```

**Dòng 283–289.** Chọn kịch bản bán lẻ chuẩn theo đúng khóa. Dòng 284 lấy phần trăm đáp ứng theo số lượng. Dòng 285 lấy chi phí theo triệu. Dòng 287 dựng hình, 288 tạo trục tung thứ hai vì hai chỉ số có đơn vị khác nhau.

```python
    std_res = cost_results["Retail Standard (Cu=3.0, Co=1.0)"]
    vol_fill = [std_res[m]["volume_fill_rate_pct"] for m in m_keys]
    total_costs = [std_res[m]["total_cost"] / 1_000_000.0 for m in m_keys]

    fig, ax1 = plt.subplots(figsize=(9, 4.8))
    ax2 = ax1.twinx()
```

**Dòng 290–302.** Tạo vị trí các mô hình trên trục ngang. Dòng 291 đặt chiều rộng cột. Dòng 293 vẽ chi phí lệch trái, 294 vẽ tỷ lệ đáp ứng lệch phải. Dòng 296–297 ghi tên hai trục, 298 giới hạn trục phần trăm, 299–300 đặt vị trí và tên mô hình, 301 đặt tiêu đề.

```python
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
```

**Dòng 303–311.** Căn bố cục. Dòng 304 đặt đường dẫn, 305 lưu, 306 đóng hình, 307 thông báo hoàn thành. Dòng 310–311 gọi main khi chạy trực tiếp.

```python
    fig.tight_layout()
    tradeoff_path = FIGURE_DIR / "service_level_tradeoff.png"
    plt.savefig(tradeoff_path, dpi=180)
    plt.close()
    print("Done.")


if __name__ == "__main__":
    main()
```

## Bài tập sửa code

**1. Thử ngưỡng ngày dày hơn.** Ở modeling.py dòng 61 đổi bước 0.05 thành 0.025. Dòng 65 và dòng 66 hiện lưu rồi dùng ngưỡng đã làm tròn hai chữ số, nên hãy tăng độ chính xác lưu lên ba chữ số để ngưỡng áp dụng khớp ngưỡng thử. Kiểm tra threshold_search_validation trong báo cáo có 0.125; dùng dữ liệu validation để chọn.

**2. Thêm lượng bán tuần trước nữa.** Muốn thử lượng bán cách đây 3 tuần, ngay dưới weekly_forecasting.py dòng 141 thêm `weekly_df["Lag_3W"] = grp.shift(3)`, rồi bổ sung `"Lag_3W"` vào feature_cols ở dòng 174. Một chỗ tạo dữ liệu, một chỗ đưa nó vào mô hình. Kiểm tra một mã: giá trị ở tuần thứ tư phải bằng lượng bán tuần đầu.

**3. Đổi chi phí thiếu hàng.** Nếu thiếu một chiếc tốn 5 và thừa một chiếc tốn 1, thử trực tiếp `calculate_inventory_cost(np.array([10., 2.]), np.array([7., 4.]), 5., 1.)`. Mong đợi thiếu 3, thừa 2, tổng chi phí 17. Nếu áp dụng cho cả kịch bản thì đồng bộ cả khóa và tiêu đề như chú giải dòng 117.

**Chạy sau khi sửa.** Từ thư mục dự án đã có các tập Parquet, lệnh có dạng `uv run --locked python modeling.py`. Thay tên file tương ứng để chạy phần vừa sửa. Các script ghi kết quả vào đường dẫn trong code. Sau khi đổi dự báo ngày, chạy lại weekly_forecasting.py, intermittent_models.py rồi inventory_cost.py để cập nhật các so sánh dùng kết quả ngày.
