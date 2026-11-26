# KPDL — Online Retail II

Đề tài khai phá dữ liệu giao dịch và dự báo lượng bán theo sản phẩm/ngày. [Báo cáo review](REVIEW_REPORT.md) và [hướng dẫn vấn đáp](HUONG_DAN_VAN_DAP.md) dùng kết quả của lần chạy ngày 26/11/2026.

## Chạy lại

```bash
uv sync --locked
uv run --locked python preprocess.py
uv run --locked python eda.py
uv run --locked python feature_engineering.py
uv run --locked python clustering.py
uv run --locked python mining.py
uv run --locked python modeling.py
uv run --locked python weekly_forecasting.py
uv run --locked python intermittent_models.py
uv run --locked python inventory_cost.py
```

Nguồn dữ liệu là `online_retail_II.xlsx`. Các tập chia nằm trong `data/model/`, các bảng và hình nằm trong `reports/`. Chạy lại các bước dự báo sau mỗi lần dựng tập chia mới. Các bước so sánh dùng được dự báo đã khớp tệp và khóa với tập dữ liệu hiện hành.

## Kết quả lần chạy hiện tại

- 1.007.913 giao dịch sạch, trong đó có 1.003.246 dòng hàng hóa.
- 3.268 sản phẩm đủ ít nhất 10 ngày bán trong train. Ba tập ngày có 1.192.820 / 294.120 / 928.112 dòng.
- K-Means chọn ba cụm để diễn giải, silhouette 0,5468. Apriori tìm 5.187 luật. Có 30 cờ bất thường về số lượng và 29 cờ về doanh thu ở cấp tổng hợp.
- Dự báo ngày chọn TwoStageDemand, WAPE test 0,9005. Mốc luôn dự báo 0 đạt 1,0000. Mốc Lag-1 đạt 1,4543.
- Dự báo tuần chọn TwoStageWeekly, WAPE test 0,6387. Mốc bình quân tám tuần đạt 0,7276.
- Croston/SBA/TSB và Newsvendor là phần mở rộng. Chi phí Newsvendor tính theo giả định kịch bản.
