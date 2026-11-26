# Báo cáo review dự án KPDL

Ngày 26/11/2026. Đã chạy lại từ workbook với môi trường khóa trong `uv.lock`, gồm nhánh chính, dự báo tuần, Croston/SBA/TSB và mô phỏng chi phí. [Tài liệu vấn đáp cập nhật](HUONG_DAN_VAN_DAP.md)

## Kết quả theo đề cương

| Mục | Đánh giá | Minh chứng |
|---|---|---|
| M1 · Tiền xử lý | Đạt | 1.067.371 dòng nguồn, 59.458 dòng loại theo chất lượng, 1.007.913 dòng sạch. [JSON tiền xử lý](reports/preprocessing_report.json) |
| M2 · Bảng sản phẩm/ngày | Đạt theo quy tắc mã đã kiểm tra | 1.003.246 dòng giao dịch hàng hóa. Bảng ngày có 3.488.819 dòng trên 4.721 mã và khóa duy nhất. Số 0 thể hiện không ghi nhận lượng bán. |
| M3 · EDA bốn hướng | Đạt cốt lõi | Phân tích thời gian, mã hàng, khách hàng, quốc gia. Bảng doanh thu theo mã lấy từ toàn bộ giao dịch sạch và có thể bao gồm mã phí. [JSON EDA](reports/eda_report.json) |
| M4 · K-Means | Đạt | 3.268 mã chia thành ba cụm gồm 2.545, 676, 47 mã. Chọn ba cụm để diễn giải. Silhouette $k=3$ đạt 0,5468, so với 0,6224 ở $k=2$. [Hình chọn cụm](reports/figures/cluster_selection.png) |
| M5 · Apriori | Đạt | 5.187 luật từ 39.516 hóa đơn hàng hóa. Thứ tự đồng hạng có tiêu chí phân định bằng hai vế luật. [Bảng luật có diễn giải](reports/association_interpretation.md) |
| M6 · Bất thường | Đạt ở mức phát hiện | Có 30 cờ lượng bán và 29 cờ doanh thu trên toàn bộ giao dịch sạch. Bất thường cấp sản phẩm chỉ dùng giao dịch hàng hóa, có 41.138 cờ trên 529.790 dòng có bán. [JSON bất thường](reports/anomaly_report.json) |
| M7 · Đặc trưng | Đạt yêu cầu thời điểm, có điều chỉnh so với đề cương | Lịch, lag, thống kê trượt, giá và số hóa đơn trễ dùng thông tin đã có. Các thống kê toàn kỳ train và nhãn K-Means chỉ dùng để mô tả, nên nhóm đặc trưng sản phẩm trong đề cương không được đưa đầy đủ vào mô hình. Log và căn bậc hai được tạo cho phân tích, chưa có so sánh mô hình huấn luyện trên đích biến đổi. [Đề cương](KPDL.md) |
| M8 · So sánh dự báo | Đạt trên lần chia theo thời gian hiện tại | Đối chứng đủ Linear Regression, Random Forest, XGBoost và baseline. Mô hình ngày chọn bằng MAE validation. [JSON mô hình ngày](reports/modeling_report.json) |
| M9 · Trực quan hóa | Đạt cốt lõi | Có hình EDA, Elbow/Silhouette, luật, bất thường và các kết quả dự báo trong `reports/figures/`. [Cách chạy](README.md) |

## Dự báo ngày và tuần

Ba tập ngày có 1.192.820, 294.120 và 928.112 dòng, cùng 3.268 mã. Tập đầy đủ có 2.415.052 dòng và cùng cấu trúc cột. Các ứng viên ngày huấn luyện trên 250.000 dòng lấy mẫu cố định.

| Cấp dự báo | Phương pháp | WAPE test | MAE test |
|---|---|---:|---:|
| Ngày | TwoStageDemand | 0,90050 | 3,24388 |
| Ngày | Luôn 0 | 1,00000 | 3,60232 |
| Ngày | Lag-1 | 1,45429 | 5,23882 |
| Tuần | TwoStageWeekly | 0,6387 | 15,9068 |
| Tuần | Bình quân tám tuần trước | 0,7276 | 18,1196 |
| Tuần | Lag-1W | 0,8563 | 21,3255 |

Mô hình ngày cải thiện WAPE 9,95% so với mốc luôn 0. Tỷ lệ không ghi nhận bán ở test là 81,85%. Mô hình tuần được chọn bằng WAPE validation 0,7973. Các tập tuần có 163.400, 39.216 và 127.452 dòng. Tuần có sáu ngày ở đầu dữ liệu và năm ngày ở cuối bị loại trước khi tính lag. Tuần đủ đầu tiên, 07/12/2009, cung cấp lịch sử cho tuần train đầu tiên, 14/12/2009. Dự báo ngày cộng lên tuần là tham chiếu rolling và có thể dùng quan sát giữa tuần. [JSON mô hình tuần](reports/weekly_modeling_report.json)

## Kiểm định các nhánh mở rộng

TSB có WAPE test 1,25794 trên cùng các khóa sản phẩm/ngày. Nhánh intermittent đọc trực tiếp ba tập chuẩn. Các mô-đun tiêu thụ dự báo kiểm tra tệp, dấu vân tay của ba tập, khóa và lượng bán thực tế trước khi tính điểm. Kiểm tra tổng dự báo ngày ở cấp tuần yêu cầu đủ bảy ngày và tổng lượng bán trùng khớp. [JSON mô hình gián đoạn](reports/intermittent_models_report.json)

| Kịch bản | Phương án chi phí thấp nhất trên test | Chi phí mô phỏng | Tỷ lệ đáp ứng sản lượng |
|---|---|---:|---:|
| Balanced | Hurdle_Newsvendor_Opt | 3.001.639,52 | 17,74% |
| Retail Standard | Hurdle_Newsvendor_Opt | 7.574.237,60 | 37,26% |
| Premium / High Loyalty | Quantile_0.90 | 16.454.455,86 | 61,53% |
| High Holding Cost | Hurdle_Newsvendor_Opt | 3.169.697,48 | 10,09% |

Bảng chỉ phản ánh các kịch bản chi phí giả định trên số lượng giao dịch đã ghi nhận. Kết luận về hiệu quả thực tế cần dữ liệu tồn kho, chi phí và nhiều mốc kiểm định. [JSON mô phỏng chi phí](reports/inventory_cost_report.json)

## Các lỗi đã sửa

- Đối chiếu ngoại lệ với mô tả trong workbook. Loại thêm 107 dòng phí, voucher, điều chỉnh và dữ liệu thử. Khôi phục 44 dòng túi tiệc. Quy tắc mã hàng dùng chung cho panel, Apriori và cờ cấp sản phẩm. Báo cáo bất thường cấp tổng hợp ghi rõ phạm vi mọi giao dịch sạch.
- Loại các tuần không đủ ngày trước khi tạo lag và chặn khoảng trống giữa các tuần đủ ngày, tránh dùng tuần cách hai kỳ như lag một kỳ.
- Đối chiếu dự báo ngày và TSB theo dấu vân tay, khóa, độ phủ và lượng bán thực tế. Kết luận mô phỏng được tính trực tiếp từ bảng theo kịch bản.
- Thêm tiêu chí sắp xếp Apriori đồng hạng, cập nhật đầu ra khi không có luật, đồng bộ kết quả và hướng dẫn vấn đáp.

## Kiểm tra độc lập bằng agency-agents

| Agent | Kết quả kiểm tra |
|---|---|
| Data Engineer | Đối soát dòng nguồn, ngoại lệ, khóa và tổng lượng bán với giao dịch đã lọc. Xác nhận ba tập cùng danh sách mã, nhãn K-Means khớp giữa các đầu ra, các chỉ số Apriori và cờ bất thường khớp phép tính độc lập. |
| Model QA Specialist | Tái dựng đặc trưng tuần cho cả ba tập và đối chiếu đủ 127.452 cặp sản phẩm–tuần test. Tính lại điểm từ dự báo ngày, Croston, SBA và TSB. Đối chiếu chi phí của các dự báo tham chiếu và phương án có chi phí thấp nhất trong bốn kịch bản. |
| Code Reviewer | Thử thiếu tệp, tệp cũ, khóa trùng, sai lượng bán, dự báo đảo thứ tự và tuần bị thiếu ở giữa chuỗi. Xác nhận Apriori giữ thứ tự giữa các lần chạy có seed hash khác nhau. Đối chiếu số liệu và liên kết trong README, checklist và hướng dẫn vấn đáp. |

Mô hình ngày phát dự báo dương trên 24,65% số dòng test thực sự có bán. Kết quả tổng thể tốt hơn baseline, nhưng mức bao phủ ngày có bán còn hạn chế. Quy tắc phân loại mã hàng dựa vào mô tả và ngoại lệ đã đối chiếu. Mã `PADS` vẫn nằm ngoài nhánh hàng hóa do thiếu chữ số và chỉ có giá danh nghĩa trong workbook.
