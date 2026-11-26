# Cẩm nang ôn tập và vấn đáp đồ án KPDL

Đề tài khai phá dữ liệu giao dịch bán lẻ Online Retail II và dự báo lượng bán theo sản phẩm/ngày. Số liệu dùng trong tài liệu thuộc lượt chạy ngày 26/11/2026. Xem [báo cáo đối chiếu đề cương](REVIEW_REPORT.md) và [hướng dẫn chạy](README.md).

## 1. Trình bày luồng dự án

```text
online_retail_II.xlsx
  └─ preprocess.py → giao dịch sạch và bảng sản phẩm/ngày
      ├─ eda.py → thống kê theo thời gian, mã hàng, khách hàng, quốc gia
      ├─ mining.py → Apriori và các cờ bất thường
      ├─ feature_engineering.py → train, validation và test
      │   ├─ clustering.py → hồ sơ K-Means trên tập train
      │   └─ modeling.py → chọn mô hình ngày và ghi dự báo test
      ├─ weekly_forecasting.py → mô hình dự báo đầu tuần và đối chứng rolling từ mô hình ngày
      └─ intermittent_models.py → Croston, SBA và TSB
          └─ inventory_cost.py → mô phỏng chi phí từ dự báo ngày và TSB
```

Khi chạy toàn bộ, tạo các tập ngày và dự báo ngày trước khi đánh giá đối chứng tuần hoặc mô hình gián đoạn. Chạy mô phỏng tồn kho sau khi tạo dự báo ngày và TSB.

## 2. Tiền xử lý và EDA

**Làm sạch thế nào?** Đọc hai sheet, chuẩn hóa tên cột, mã hàng, mô tả và thời gian. Loại hóa đơn hủy, số lượng âm, giá không dương, bản ghi trùng và các dòng thiếu trường bắt buộc. Điền mô tả còn thiếu theo mô tả phổ biến nhất của cùng mã hàng khi có dữ liệu. Giữ nguyên mã khách hàng chưa ghi nhận.

| Chỉ số | Kết quả |
|---|---:|
| Dòng gốc | 1.067.371 |
| Dòng bị loại theo quy tắc chất lượng | 59.458 |
| Giao dịch sạch | 1.007.913 |
| Giao dịch trong nhánh hàng hóa | 1.003.246 |
| Sản phẩm trong bảng trước khi lọc tần suất | 4.721 |
| Dòng sản phẩm/ngày | 3.488.819 |
| Tỷ lệ dòng sản phẩm/ngày có lượng bán bằng 0 | 84,81% |

**Vì sao cần ngoại lệ mã hàng?** Quy tắc chữ số bỏ sót hai mã túi tiệc `DCGSSBOY` và `DCGSSGIRL`, đồng thời giữ nhầm một số mã vận chuyển, đóng gói, voucher, điều chỉnh và mã thử. Bảng ngoại lệ đã được đối chiếu với mô tả giao dịch và quy tắc được dùng chung cho bảng nhu cầu, giỏ hàng và bất thường cấp sản phẩm.

**Ngày có lượng bán 0 nghĩa là gì?** Bảng sinh đủ cặp mã hàng và ngày. Ngày không ghi nhận giao dịch có `DailyDemand = 0`, `InvoiceCount = 0` và giá trống. Dữ liệu giao dịch không chứa tình trạng hàng sẵn có.

**EDA cho biết điều gì?** Phân tích theo thời gian, mã giao dịch, khách hàng và quốc gia. Báo cáo bao phủ 43 quốc gia. Bảng xếp hạng theo mã dùng toàn bộ giao dịch sạch, nên có thể chứa mã dịch vụ. Đọc phạm vi đó khi diễn giải tỷ trọng doanh thu. [Báo cáo EDA](reports/eda_report.json)

## 3. Đặc trưng và kiểm định theo thời gian

| Tập | Khoảng ngày | Số dòng |
|---|---|---:|
| Train | 01/12/2009 đến 30/11/2010 | 1.192.820 |
| Validation | 01/12/2010 đến 28/02/2011 | 294.120 |
| Test | 01/03/2011 đến 09/12/2011 | 928.112 |

Chỉ dùng train để lọc mã có ít nhất 10 ngày bán. Giữ 3.268 mã và 2.415.052 dòng cho ba tập. `features_full.parquet` có cùng cấu trúc cột với ba tập. Dự báo ngày sử dụng 19 đặc trưng gồm lịch, số ngày từ lần bán gần nhất, lag, trung bình và thống kê trượt, giá trễ và số hóa đơn trễ.

**Chống rò rỉ thế nào?** Cần dự báo ngày $t$ từ lịch và dữ liệu quan sát đến hết ngày $t-1$. Ví dụ, `Lag_7` là lượng bán ngày $t-7$, còn trung bình trượt bảy ngày tính từ $t-7$ đến $t-1$. Giá được điền xuôi từ quan sát đã có rồi dịch một ngày. Các biến đổi mục tiêu, lượng bán, giá và số hóa đơn cùng ngày chỉ dùng cho báo cáo hoặc làm đích.

**Vì sao bỏ nhãn cụm và tổng toàn kỳ khỏi dự báo?** Khi gán thống kê toàn kỳ train vào từng ngày train, thuộc tính có thể chứa lượng bán của chính ngày đó và các ngày về sau. Bản hiện tại dùng thống kê đó và K-Means để phân tích sản phẩm. Đây là điểm điều chỉnh so với bảng đặc trưng trong đề cương gốc.

## 4. K-Means, Apriori và bất thường

**K-Means chọn bao nhiêu cụm?** Chuẩn hóa trung bình lượng bán, số ngày có bán, giá trung bình và độ lệch chuẩn lượng bán trên train. Vẽ Elbow và tính silhouette cho $k$ từ 2 đến 8. Chọn $k=3$ để mô tả ba nhóm nhu cầu, với số mã lần lượt 2.545, 676, 47. Silhouette của $k=3$ là 0,5468. Giá trị cao hơn ở $k=2$ là 0,6224. [Biểu đồ chọn cụm](reports/figures/cluster_selection.png)

**Apriori dùng giỏ hàng nào?** Mỗi hóa đơn sau khi lọc hàng hóa là một giỏ, không lặp mã trong cùng giỏ. Có 39.516 hóa đơn và 5.187 luật với support tối thiểu 0,5% và confidence tối thiểu 15%. Support đo tỷ lệ hóa đơn có cả hai vế. Confidence là xác suất có vế phải trong các hóa đơn có vế trái. Lift là confidence chia cho support của vế phải. Lift lớn hơn 1 mô tả mức đồng xuất hiện cao hơn tỷ lệ nền. [Các luật có tên mặt hàng](reports/association_interpretation.md)

**Bất thường có phải giao dịch sai?** Cờ dùng để chọn điểm cần xem xét. Ở cấp tổng hợp, dùng mọi giao dịch sạch và so lượng bán hoặc doanh thu với trung vị của tối đa 28 ngày có giao dịch trước đó, tối thiểu 7 ngày. Có 30 cờ lượng bán và 29 cờ doanh thu. Ở cấp sản phẩm, dùng nhánh hàng hóa và ngưỡng Tukey trên tối đa 90 ngày có bán trước đó, tối thiểu 12 ngày. Có 41.138 cờ trên 529.790 dòng có bán. [Báo cáo bất thường](reports/anomaly_report.json)

## 5. Dự báo ngày

Các ứng viên được huấn luyện trên 250.000 dòng lấy mẫu cố định từ train. Chọn mô hình bằng MAE trên validation. `TwoStageDemand` phân loại có bán và hồi quy lượng bán khi có bán bằng hai pipeline độc lập. Ngưỡng xác suất chọn trên validation là 0,75.

| Ứng viên | MAE validation | WAPE validation |
|---|---:|---:|
| TwoStageDemand | 2,87232 | 0,93655 |
| LinearRegression | 5,59472 | 1,82422 |
| RandomForest | 6,06941 | 1,97900 |
| HistGradientBoosting | 3,06125 | 0,99815 |
| XGBoost | 5,62660 | 1,83461 |

| Phương pháp | WAPE validation | WAPE test | MAE test |
|---|---:|---:|---:|
| TwoStageDemand | 0,93655 | 0,90050 | 3,24388 |
| Luôn dự báo 0 | 1,00000 | 1,00000 | 3,60232 |
| Lag-1 | 1,50938 | 1,45429 | 5,23882 |

**Đọc các chỉ số thế nào?** MAE là trung bình sai số tuyệt đối. RMSE nhạy hơn với sai số lớn. WAPE là tổng sai số tuyệt đối chia tổng lượng bán thực tế. Luôn dự báo 0 cho WAPE bằng 1 khi tổng lượng bán dương, nên đây là mốc quan trọng trên dữ liệu thưa. R² cho biết mức giảm sai số bình phương so với dự báo bằng trung bình trên mẫu được chấm. Mô hình ngày có RMSE test 25,27408 và R² 0,10117. [Báo cáo dự báo ngày](reports/modeling_report.json)

## 6. Dự báo tuần

Gom từng mã từ thứ Hai đến Chủ nhật. Loại tuần thiếu ngày trước khi tính lag. Chỉ chấm những tuần mục tiêu nằm trọn trong tập tương ứng. Tuần đủ ngày đầu tiên làm lịch sử để tạo lag. Sau bước này, train, validation và test có 163.400, 39.216 và 127.452 dòng.

| Phương pháp | WAPE validation | WAPE test | MAE test |
|---|---:|---:|---:|
| TwoStageWeekly | 0,7973 | 0,6387 | 15,9068 |
| HistGB_L1 | 0,7993 | 0,6397 | 15,9307 |
| RollingMean8W_Baseline | 1,2454 | 0,7276 | 18,1196 |
| Lag1W_Baseline | 1,0686 | 0,8563 | 21,3255 |

**Có thể so trực tiếp WAPE ngày và tuần không?** Hai chỉ số tương ứng hai đơn vị và hai thời điểm ra quyết định. Cộng dự báo một ngày lên tuần dùng quan sát mới giữa tuần. Đây là tham chiếu rolling. So sánh mô hình phát hành đầu tuần với Lag-1W và bình quân tám tuần trên cùng các tuần test. [Báo cáo dự báo tuần](reports/weekly_modeling_report.json)

## 7. Phần mở rộng về nhu cầu gián đoạn và chi phí

**Croston, SBA và TSB khác nhau thế nào?** Croston làm mượt lượng bán dương và khoảng cách giữa các lần bán. SBA thêm hệ số hiệu chỉnh chệch. TSB cập nhật xác suất có bán mỗi ngày, kể cả ngày bán bằng 0. Các mô hình dự báo từng bước rồi cập nhật sau khi quan sát giá trị thật. WAPE test của Croston, SBA và TSB lần lượt là 1,54387, 1,61232 và 1,25794. [Báo cáo nhu cầu gián đoạn](reports/intermittent_models_report.json)

**Mô phỏng tồn kho tính gì?** Với lượng chuẩn bị $q$ và lượng bán quan sát $y$, chi phí là $C_u \max(0,y-q) + C_o \max(0,q-y)$. Chi phí thiếu và thừa mỗi đơn vị do kịch bản giả định. Thước đo bổ sung là tỷ lệ đáp ứng sản lượng. Mô hình Hurdle chọn ngưỡng, phân vị và hệ số trên validation cho từng kịch bản.

| Kịch bản | Phương án chi phí thấp nhất trên test | Chi phí mô phỏng | Tỷ lệ đáp ứng sản lượng |
|---|---|---:|---:|
| Balanced | Hurdle_Newsvendor_Opt | 3.001.639,52 | 17,74% |
| Retail Standard | Hurdle_Newsvendor_Opt | 7.574.237,60 | 37,26% |
| Premium / High Loyalty | Quantile_0.90 | 16.454.455,86 | 61,53% |
| High Holding Cost | Hurdle_Newsvendor_Opt | 3.169.697,48 | 10,09% |

**Vì sao kiểm tra tệp dự báo trước khi ghép?** Các bước sau kiểm tra dấu vân tay của các tập dữ liệu và tệp dự báo, khóa mã hàng/ngày, độ phủ và lượng bán quan sát. Nhờ đó việc chạy lại không ghép nhầm dự báo cũ với tập mới. [Báo cáo mô phỏng tồn kho](reports/inventory_cost_report.json)

## 8. Trả lời ngắn khi bảo vệ

1. **Bài toán chính là gì?** Dự báo lượng bán ngày tiếp theo cho từng mã hàng, kết hợp phân cụm, luật đồng mua và phát hiện bất thường.
2. **Kết quả nổi bật là gì?** TwoStageDemand đạt WAPE test 0,9005, so với 1,0000 của mốc luôn dự báo 0. Ở phần mở rộng theo tuần, TwoStageWeekly đạt 0,6387, so với 0,7276 của bình quân tám tuần.
3. **Giới hạn nào ảnh hưởng đến kết luận?** Có 81,85% dòng test ngày với lượng bán bằng 0. Dữ liệu thiếu trạng thái tồn kho. Kết quả dự báo lấy từ một lần chia theo thời gian và mô phỏng chi phí dựa trên giả định. Để sử dụng trong vận hành cần số liệu tồn kho, chi phí thực và kiểm định trên nhiều mốc thời gian.

## 9. Phân công bảo vệ cho ba thành viên

Mốc tập là **12 phút trình bày**, mỗi người khoảng 4 phút. Phương án gồm 9 slide chính. Slide đối chứng Croston/SBA/TSB và bảng chi phí tồn kho để sẵn sau phần kết luận, dùng khi hội đồng hỏi. Thay Người 1, Người 2 và Người 3 bằng tên thành viên khi chốt slide.

### Người 1 · Mở đầu, dữ liệu và đặc trưng

**Chuẩn bị.** Phụ trách số liệu từ `preprocess.py`, `eda.py` và `feature_engineering.py`. Làm một sơ đồ luồng, một bảng số dòng trước và sau lọc, và một hình minh họa `Lag_7` trên trục ngày.

| Slide | Thời lượng | Nội dung trình bày |
|---|---:|---|
| 1 · Bài toán | 0:45 | Nêu mục tiêu dự báo lượng bán ngày tiếp theo theo mã hàng. Giới thiệu ba bước từ giao dịch đến khai phá và dự báo. |
| 2 · Dữ liệu và EDA | 1:30 | Đi từ 1.067.371 dòng gốc đến 1.007.913 dòng sạch và 1.003.246 dòng hàng hóa. Dùng ví dụ loại mã vận chuyển hoặc khôi phục mã túi tiệc để giải thích ngoại lệ. Nêu ý nghĩa ngày ghi nhận bán bằng 0. |
| 3 · Chia tập và chống rò rỉ | 1:45 | Giải thích tiêu chí ít nhất 10 ngày bán trong train, tập 3.268 mã, thứ tự train → validation → test và 19 đặc trưng ngày. Minh họa lượng bán ngày $t-7$ dùng cho dự báo ngày $t$. |

**Vấn đáp chính.** Người 1 trả lời về nguồn dữ liệu, định nghĩa `DailyDemand`, quy tắc lọc, chia tập và dữ liệu có sẵn tại thời điểm dự báo.

- **Ngày bằng 0 nói lên điều gì?** Ngày đó không ghi nhận lượng bán. Workbook thiếu trạng thái tồn kho, nên còn thiếu căn cứ để phân biệt không có nhu cầu với hết hàng.
- **Tại sao chọn sản phẩm theo train?** Để tập mã được xác định bằng lịch sử trước validation và test. Ngưỡng 10 ngày giúp giữ chuỗi có đủ quan sát để học, đồng thời giới hạn kết luận với các mã có lịch sử bán.
- **Vì sao nhãn cụm không vào mô hình?** Nhãn cụm và tổng lượng bán được tính trên cả kỳ train. Nếu gán chúng cho một ngày ở đầu kỳ, các giá trị đó sẽ chứa thông tin phát sinh sau ngày dự báo. Nhóm giữ chúng cho phân tích và ghi rõ điều chỉnh này so với đề cương.

**Câu chuyển.** “Từ dữ liệu đã làm sạch, nhóm tóm tắt ba kết quả khai phá về nhóm sản phẩm, giỏ hàng và các ngày bất thường.”

### Người 2 · Khai phá và diễn giải nghiệp vụ

**Chuẩn bị.** Phụ trách `clustering.py`, `mining.py`, phần hình khai phá và slide phụ lục chi phí. Chọn một đồ thị Elbow/Silhouette, một luật có tên mặt hàng và một điểm bất thường đối chiếu được với báo cáo.

| Slide | Thời lượng | Nội dung trình bày |
|---|---:|---|
| 4 · K-Means | 1:20 | Nêu bốn đầu vào đã chuẩn hóa. Giải thích vì sao chọn ba nhóm có 2.545, 676 và 47 mã dù silhouette của $k=2$ cao hơn. |
| 5 · Apriori | 1:20 | Nêu 5.187 luật từ 39.516 hóa đơn. Diễn giải một luật `22746 → 22745` với support 1,17%, confidence 81,74% và lift 45,95. |
| 6 · Bất thường | 1:20 | Trình bày 30 cờ lượng bán và 29 cờ doanh thu. Chỉ ngày 09/12/2011 trên hình và giải thích cách so với trung vị 28 ngày có giao dịch trước đó. |

**Vấn đáp chính.** Người 2 trả lời về chọn cụm, cách đọc luật đồng mua, phạm vi cờ bất thường và ý nghĩa kinh doanh của mô phỏng chi phí.

- **Vì sao chọn $k=3$ khi silhouette thấp hơn $k=2$?** Điểm lần lượt là 0,5468 và 0,6224. Nhóm chọn 3 để trình bày ba nhóm theo mức bán và vẫn báo cả hai điểm để hội đồng thấy đánh đổi.
- **Lift 45,95 có nghĩa gì?** Trong dữ liệu, tỷ lệ có `22745` khi giỏ có `22746` gấp 45,95 lần tỷ lệ nền của `22745`. Đây là liên hệ đồng mua. Cần đọc cùng support để biết mức phổ biến của cặp.
- **Có xóa giao dịch bị gắn cờ không?** Cờ dùng để truy vết và xem xét giao dịch. Cấp tổng hợp dùng mọi giao dịch sạch. Cấp sản phẩm chỉ dùng nhánh hàng hóa.
- **Có thể kết luận tiết kiệm chi phí thực tế không?** Bảng dùng chi phí thiếu và thừa giả định. Hurdle thấp nhất ở ba kịch bản, Quantile 0,90 thấp nhất ở Premium. Muốn kiểm chứng hiệu quả thực tế cần thêm dữ liệu tồn kho và chi phí vận hành.

**Câu chuyển.** “Khai phá cho thấy lượng bán khác nhau giữa các nhóm và có những ngày tăng đột biến. Phần tiếp theo kiểm tra mô hình dự báo xử lý dữ liệu đó tốt hơn các mốc đơn giản đến đâu.”

### Người 3 · Dự báo, kiểm định và kết luận

**Chuẩn bị.** Phụ trách `modeling.py`, `weekly_forecasting.py`, `intermittent_models.py` và phương pháp tính trong `inventory_cost.py`. Làm hai bảng kết quả ngày và tuần. Gửi bảng chi phí cho Người 2 chuẩn bị slide dự phòng. Chuẩn bị một slide phụ lục về mô hình gián đoạn và phép kiểm tra khóa dự báo.

| Slide | Thời lượng | Nội dung trình bày |
|---|---:|---|
| 7 · Dự báo ngày | 1:40 | Giải thích hai giai đoạn có bán và lượng bán khi có bán. Chọn bằng MAE validation. Trên test, `TwoStageDemand` đạt WAPE 0,9005, so với luôn 0 là 1,0000 và Lag-1 là 1,4543. |
| 8 · Dự báo tuần | 1:35 | Giải thích tuần đủ bảy ngày trước khi tạo lag và lịch sử có sẵn lúc đầu tuần. `TwoStageWeekly` được chọn bằng WAPE validation và đạt WAPE test 0,6387, so với 0,7276 của bình quân tám tuần. |
| 9 · Kết luận | 0:45 | Chốt mô hình ngày và tuần đều vượt các mốc so sánh tương ứng. Nêu ba giới hạn gồm một lần chia theo thời gian, mức dự báo dương trên ngày thực sự có bán còn thấp và thiếu dữ liệu tồn kho. |

**Vấn đáp chính.** Người 3 trả lời về mô hình, baseline, cách chấm, thời điểm phát hành dự báo và cách kiểm tra tệp dự báo.

- **Vì sao dùng mốc luôn dự báo 0?** Test ngày có 81,85% dòng không ghi nhận bán. Mốc 0 có WAPE 1,0000 khi tổng lượng bán dương. Vượt mốc này cho thấy mức giảm sai số tuyệt đối trên toàn tập.
- **WAPE 0,9005 có phải độ chính xác 90,05% không?** WAPE là tổng sai số tuyệt đối trên tổng lượng bán thực tế. Giá trị càng thấp càng tốt. Mô hình dự báo dương trên 24,65% số dòng test thực sự có bán, nên vẫn có hạn chế về độ bao phủ.
- **Có thể so trực tiếp WAPE ngày với tuần không?** Mỗi cấp đo một đại lượng và thời điểm ra quyết định riêng. So mô hình tuần với baseline tuần trên cùng tập. Dự báo ngày cộng lên tuần có thể dùng quan sát giữa tuần nên chỉ là đối chứng cập nhật theo ngày.
- **Dùng test để chọn ngưỡng hay mô hình không?** Chọn mô hình và ngưỡng trên validation, sau đó chấm trên test. Trước khi mô-đun khác dùng dự báo, kiểm tra dấu vân tay tệp, khóa `(StockCode, Date)`, độ phủ và lượng bán thực tế.

### Phối hợp khi hội đồng hỏi

Người phụ trách trả lời trước trong khoảng 20–40 giây, nêu kết luận và một số liệu hoặc ví dụ. Với câu hỏi về **rò rỉ và điểm số**, Người 1 giải thích dữ liệu khả dụng, rồi Người 3 bổ sung cách chọn mô hình. Với câu hỏi về **nhập kho**, Người 2 giải thích kết quả và giới hạn, rồi Người 3 bổ sung công thức hoặc cách kiểm định khi được hỏi. Cả ba cần nhớ số mã dự báo, hai mô hình được chọn, hai mốc WAPE chính và giới hạn về dữ liệu tồn kho.
