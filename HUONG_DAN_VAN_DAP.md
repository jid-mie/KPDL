# Cẩm nang ôn tập và vấn đáp đồ án KPDL

Đề tài khai phá dữ liệu giao dịch bán lẻ Online Retail II và dự báo lượng bán theo sản phẩm/ngày. Dự báo tuần, nhu cầu gián đoạn và mô phỏng chi phí tồn kho là các phần mở rộng. Số liệu dùng trong tài liệu thuộc lượt chạy ngày 26/11/2026.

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
      └─ intermittent_models.py → Croston và TSB
          └─ inventory_cost.py → mô phỏng chi phí từ dự báo ngày và TSB
```

Khi chạy toàn bộ, tạo các tập ngày và dự báo ngày trước khi đánh giá đối chứng tuần hoặc mô hình gián đoạn. Chạy mô phỏng tồn kho sau khi tạo dự báo ngày và TSB.

### Cài đặt và chạy lại

Chạy từ thư mục gốc của dự án với `uv` và Python 3.14. File nguồn là `online_retail_II.xlsx`. Môi trường được khóa trong `uv.lock`.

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

Xem dữ liệu đã xử lý trong `data/processed/`, các tập chia và dự báo trong `data/model/`, bảng và biểu đồ trong `reports/`. Sau khi dựng lại tập chia, chạy lại các bước dự báo theo thứ tự trên để các tệp dự báo khớp với dữ liệu.

## 2. Tiền xử lý và EDA

**Làm sạch thế nào?** Đọc hai sheet, chuẩn hóa tên cột, mã hàng, mô tả và thời gian. Loại hóa đơn hủy, các đơn bán bị hủy hoàn toàn trong 24 giờ (cùng khách, cùng mã, cùng số lượng; 1.410 dòng, gồm hai đơn 74.215 và 80.995 cái hủy sau 16 và 12 phút), số lượng âm, giá không dương, bản ghi trùng và các dòng thiếu trường bắt buộc. Điền mô tả còn thiếu theo mô tả phổ biến nhất của cùng mã hàng khi có dữ liệu. Giữ nguyên mã khách hàng chưa ghi nhận.

| Chỉ số | Kết quả |
|---|---:|
| Dòng gốc | 1.067.371 |
| Dòng bị loại theo quy tắc chất lượng | 60.815 |
| Giao dịch sạch | 1.006.556 |
| Giao dịch trong nhánh hàng hóa | 1.001.968 |
| Sản phẩm trong bảng trước khi lọc tần suất | 4.716 |
| Dòng sản phẩm/ngày | 3.485.124 |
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

Chỉ dùng train để lọc mã có ít nhất 10 ngày bán. Giữ 3.268 mã và 2.415.052 dòng cho ba tập. Dự báo ngày sử dụng 19 đặc trưng gồm lịch, số ngày từ lần bán gần nhất, lag, trung bình và thống kê trượt, giá trễ và số hóa đơn trễ.

**Chống rò rỉ thế nào?** Cần dự báo ngày $t$ từ lịch và dữ liệu quan sát đến hết ngày $t-1$. Ví dụ, `Lag_7` là lượng bán ngày $t-7$, còn trung bình trượt bảy ngày tính từ $t-7$ đến $t-1$. Giá được điền xuôi từ quan sát đã có rồi dịch một ngày. Các biến đổi mục tiêu, lượng bán, giá và số hóa đơn cùng ngày chỉ dùng cho báo cáo hoặc làm đích.

**Vì sao bỏ nhãn cụm và tổng toàn kỳ khỏi dự báo?** Khi gán thống kê toàn kỳ train vào từng ngày train, thuộc tính có thể chứa lượng bán của chính ngày đó và các ngày về sau. Bản hiện tại dùng thống kê đó và K-Means để phân tích sản phẩm. Đây là điểm điều chỉnh so với bảng đặc trưng trong đề cương gốc.

## 4. K-Means, Apriori và bất thường

**K-Means chọn bao nhiêu cụm?** Chuẩn hóa trung bình lượng bán, số ngày có bán, giá trung bình và độ lệch chuẩn lượng bán trên train. Vẽ Elbow và tính silhouette cho $k$ từ 2 đến 8. Chọn $k=3$ để mô tả ba nhóm nhu cầu, với số mã lần lượt 2.546, 675, 47. Silhouette của $k=3$ là 0,5473. Giá trị cao hơn ở $k=2$ là 0,6073. [Biểu đồ chọn cụm](reports/figures/cluster_selection.png)

**Apriori dùng giỏ hàng nào?** Mỗi hóa đơn sau khi lọc hàng hóa là một giỏ, không lặp mã trong cùng giỏ. Có 39.398 hóa đơn và 5.223 luật với support tối thiểu 0,5% và confidence tối thiểu 15%. Support đo tỷ lệ hóa đơn có cả hai vế. Confidence là xác suất có vế phải trong các hóa đơn có vế trái. Lift là confidence chia cho support của vế phải. Lift lớn hơn 1 mô tả mức đồng xuất hiện cao hơn tỷ lệ nền. [Bảng luật đầy đủ](reports/association_rules.csv) · [Thống kê và xếp hạng luật](reports/association_rules.json)

Ví dụ, luật `22746 → 22745` đi từ bộ phòng khách Poppy’s Playhouse đến bộ phòng ngủ cùng dòng, với support 1,17%, confidence 81,74% và lift 45,81. Đọc lift cùng support để xét cả độ mạnh của liên hệ và mức phổ biến của cặp. Quan hệ đồng mua trong dữ liệu này chỉ cho thấy hai sản phẩm thường xuất hiện cùng nhau.

**Bất thường có phải giao dịch sai?** Cờ dùng để chọn điểm cần xem xét. Ở cấp tổng hợp, dùng mọi giao dịch sạch và so lượng bán hoặc doanh thu với trung vị của tối đa 28 ngày có giao dịch trước đó, tối thiểu 7 ngày. Có 27 cờ lượng bán và 27 cờ doanh thu. Ở cấp sản phẩm, dùng nhánh hàng hóa và ngưỡng Tukey trên tối đa 90 ngày có bán trước đó, tối thiểu 12 ngày. Có 41.026 cờ trên 529.456 dòng có bán. [Báo cáo bất thường](reports/anomaly_report.json)

## 5. Dự báo ngày

Các ứng viên được huấn luyện trên 250.000 dòng lấy mẫu cố định từ train. Chọn mô hình bằng MAE trên validation. `TwoStageDemand` phân loại có bán và hồi quy lượng bán khi có bán bằng hai pipeline độc lập. Ngưỡng xác suất chọn trên validation là 0,80.

| Ứng viên | MAE validation | WAPE validation |
|---|---:|---:|
| TwoStageDemand | 2,87168 | 0,93847 |
| LinearRegression | 5,53774 | 1,80975 |
| RandomForest | 6,02558 | 1,96917 |
| HistGradientBoosting | 3,05428 | 0,99815 |
| XGBoost | 5,70147 | 1,86325 |

| Phương pháp | WAPE validation | WAPE test | MAE test |
|---|---:|---:|---:|
| TwoStageDemand | 0,93847 | 0,90448 | 3,24477 |
| Luôn dự báo 0 | 1,00000 | 1,00000 | 3,58743 |
| Lag-1 | 1,51019 | 1,45371 | 5,21507 |

**Đọc các chỉ số thế nào?** MAE là trung bình sai số tuyệt đối. RMSE nhạy hơn với sai số lớn. WAPE là tổng sai số tuyệt đối chia tổng lượng bán thực tế. Luôn dự báo 0 cho WAPE bằng 1 khi tổng lượng bán dương, nên đây là mốc quan trọng trên dữ liệu thưa. R² cho biết mức giảm sai số bình phương so với dự báo bằng trung bình trên mẫu được chấm. Mô hình ngày có RMSE test 25,27408 và R² 0,10117. [Báo cáo dự báo ngày](reports/modeling_report.json)

## 6. Dự báo tuần

Gom từng mã từ thứ Hai đến Chủ nhật. Loại tuần thiếu ngày trước khi tính lag. Chỉ chấm những tuần mục tiêu nằm trọn trong tập tương ứng. Tuần đủ ngày đầu tiên làm lịch sử để tạo lag. Sau bước này, train, validation và test có 163.400, 39.216 và 127.452 dòng.

| Phương pháp | WAPE validation | WAPE test | MAE test |
|---|---:|---:|---:|
| HistGB_L1 (được chọn) | 0,8056 | 0,6402 | 15,8732 |
| TwoStageWeekly | 0,8096 | 0,6411 | 15,8949 |
| RollingMean8W_Baseline | 1,2430 | 0,7277 | 18,0425 |
| Lag1W_Baseline | 1,0681 | 0,8571 | 21,2510 |

**Có thể so trực tiếp WAPE ngày và tuần không?** Hai chỉ số tương ứng hai đơn vị và hai thời điểm ra quyết định. Cộng dự báo một ngày lên tuần dùng quan sát mới giữa tuần. Đây là tham chiếu rolling. So sánh mô hình phát hành đầu tuần với Lag-1W và bình quân tám tuần trên cùng các tuần test. [Báo cáo dự báo tuần](reports/weekly_modeling_report.json)

## 7. Phần mở rộng về nhu cầu gián đoạn và chi phí

**Croston và TSB khác nhau thế nào?** Croston làm mượt lượng bán dương và khoảng cách giữa các lần bán, chỉ cập nhật khi có bán. TSB cập nhật xác suất có bán mỗi ngày, kể cả ngày bán bằng 0, nên dự báo giảm dần khi mã lâu không bán. Cả hai dự báo từng bước rồi cập nhật sau khi quan sát giá trị thật. WAPE test của Croston và TSB lần lượt là 1,54388 và 1,25784, đều thua mốc “luôn đoán 0”. [Báo cáo nhu cầu gián đoạn](reports/intermittent_models_report.json)

**Mô phỏng tồn kho tính gì?** Với lượng chuẩn bị $q$ và lượng bán quan sát $y$, chi phí là $C_u \max(0,y-q) + C_o \max(0,q-y)$. Chi phí thiếu và thừa mỗi đơn vị do kịch bản giả định. Thước đo bổ sung là tỷ lệ đáp ứng sản lượng. Mô hình Hurdle chọn ngưỡng, phân vị và hệ số trên validation cho từng kịch bản.

| Kịch bản | Phương án chi phí thấp nhất trên test | Chi phí mô phỏng | Tỷ lệ đáp ứng sản lượng |
|---|---|---:|---:|
| Balanced | Hurdle_Newsvendor_Opt | 2.988.345,33 | 17,90% |
| Retail Standard | Hurdle_Newsvendor_Opt | 7.533.848,62 | 37,51% |
| Premium / High Loyalty | Quantile_0.90 | 16.361.668,88 | 61,69% |
| High Holding Cost | Hurdle_Newsvendor_Opt | 3.154.224,19 | 10,23% |

**Vì sao kiểm tra tệp dự báo trước khi ghép?** Các bước sau kiểm tra dấu vân tay của các tập dữ liệu và tệp dự báo, khóa mã hàng/ngày, độ phủ và lượng bán quan sát. Nhờ đó việc chạy lại không ghép nhầm dự báo cũ với tập mới. [Báo cáo mô phỏng tồn kho](reports/inventory_cost_report.json)

## 8. Trả lời ngắn khi bảo vệ

1. **Bài toán chính là gì?** Dự báo lượng bán ngày tiếp theo cho từng mã hàng, kết hợp phân cụm, luật đồng mua và phát hiện bất thường.
2. **Kết quả nổi bật là gì?** TwoStageDemand đạt WAPE test 0,9045, so với 1,0000 của mốc luôn dự báo 0. Ở phần mở rộng theo tuần, HistGB_L1 đạt 0,6402 (TwoStageWeekly gần ngang, 0,6411), so với 0,7277 của bình quân tám tuần.
3. **Giới hạn nào ảnh hưởng đến kết luận?** Có 81,85% dòng test ngày với lượng bán bằng 0. Dữ liệu thiếu trạng thái tồn kho. Kết quả dự báo lấy từ một lần chia theo thời gian và mô phỏng chi phí dựa trên giả định. Để sử dụng trong vận hành cần số liệu tồn kho, chi phí thực và kiểm định trên nhiều mốc thời gian.

## 9. Phân công bảo vệ cho ba thành viên

Mốc tập là **12 phút trình bày**, mỗi người khoảng 4 phút. Phương án gồm 9 slide chính. Slide dự phòng để sau phần kết luận, dùng khi hội đồng hỏi. Thay Người 1, Người 2 và Người 3 bằng tên thành viên khi chốt slide.

### Khối lượng chuẩn bị của Người 1 và Người 2

| Đầu việc | Người 1 | Người 2 |
|---|---|---|
| Làm và trình bày 3 slide chính | Đối soát dữ liệu, bất thường, đặc trưng theo thời gian | EDA, K-Means, Apriori |
| Chuẩn bị 1 phép tính từ dữ liệu thật | Tính tỷ lệ so với trung vị và truy về hóa đơn ngày 27/09/2010 | Tính support, confidence và lift từ số đếm của một luật |
| Làm 1 slide dự phòng | So sánh hai cách gắn cờ ở cấp ngày và cấp sản phẩm, kèm ngưỡng và ví dụ đọc cờ | So sánh hai kịch bản tồn kho Retail và Premium, kèm chi phí mô phỏng và tỷ lệ đáp ứng |
| Tập 5 câu vấn đáp | Quy tắc dữ liệu, bất thường và chống rò rỉ | Phạm vi EDA, chọn cụm, luật đồng mua và diễn giải mô phỏng |
| Kiểm tra chéo 1 ví dụ | Đối chiếu số giỏ và cách tính luật của Người 2 | Đối chiếu tổng lượng, trung vị và giao dịch gốc của Người 1 |

Mỗi người tự làm slide của mình, chuẩn bị hình hoặc bảng từ báo cáo và tập nói đúng 4 phút. Phép tính minh họa nằm trong 3 slide chính của mỗi người.

### Người 1 · Kiểm định dữ liệu, bất thường và chống rò rỉ

**Chuẩn bị.** Phụ trách `preprocess.py`, `feature_engineering.py` và nhánh phát hiện bất thường trong `mining.py`. Chuẩn bị bảng đối soát số dòng và khóa `(StockCode, Date)`, đồ thị bất thường kèm một giao dịch gốc và trục thời gian minh họa cách tính đặc trưng. Sẵn sàng giải thích phép kiểm tra thay đổi dữ liệu tại ngày đích.

| Slide | Thời lượng | Nội dung trình bày |
|---|---:|---|
| 1 · Bài toán và đối soát dữ liệu | 0:55 | Nêu biến đích là lượng bán ngày tiếp theo theo mã hàng. Tóm tắt từ 1.067.371 dòng gốc đến 1.006.556 giao dịch sạch, 1.001.968 dòng hàng hóa và 3.485.124 dòng sản phẩm–ngày. Nêu quy tắc loại đơn đặt rồi hủy trong 24 giờ. Dùng một ví dụ mã vận chuyển hoặc túi tiệc để giải thích vì sao cần ngoại lệ. |
| 2 · Phát hiện và truy vết bất thường | 1:30 | Trình bày 27 cờ lượng bán và 27 cờ doanh thu. Tính lại tỷ lệ ngày 27/09/2010 ngay trên slide: tổng lượng bán 123.421 so với trung vị 14.522, khoảng 8,50 lần, vượt ngưỡng 3. Truy về hóa đơn sỉ 524174 (khách 13687, 45 dòng, 87.167 đơn vị, 70,6% lượng bán ngày). Nhắc thêm: trước khi lọc, ngày 09/12/2011 bị cờ vì đơn 80.995 cái hủy sau 12 phút — nay đã được loại ở bước làm sạch. |
| 3 · Chia tập và chứng minh đặc trưng dùng quá khứ | 1:35 | Giải thích tiêu chí ít nhất 10 ngày bán trong train, tập 3.268 mã và thứ tự train → validation → test. Minh họa `Lag_7`, trung bình trượt và giá trễ tại ngày $t$. Nêu cách kiểm tra bằng việc thay đổi lượng bán, giá hoặc số hóa đơn tại ngày $t$ rồi đối chiếu các đặc trưng lịch sử của chính ngày đó. |

**Vấn đáp chính.** Người 1 trả lời về quy tắc dữ liệu, cách tính và truy vết cờ bất thường, chia tập và dữ liệu có sẵn tại thời điểm dự báo.

- **Ngày bằng 0 nói lên điều gì?** Ngày đó không ghi nhận lượng bán. Workbook thiếu trạng thái tồn kho, nên còn thiếu căn cứ để phân biệt không có nhu cầu với hết hàng.
- **Vì sao dùng trung vị và khi nào gắn cờ?** Trung vị ít bị kéo bởi vài ngày bán cực lớn. Cấp tổng hợp dùng tối đa 28 ngày có giao dịch trước đó, tối thiểu 7 ngày. Gắn cờ khi tỷ lệ so với trung vị từ 3 trở lên hoặc từ 0,33 trở xuống. Với cấp sản phẩm, chỉ xét hàng hóa có bán và áp dụng ngưỡng trên Tukey từ tối đa 90 ngày có bán trước đó, tối thiểu 12 ngày.
- **Có loại giao dịch bị gắn cờ không?** Nhóm giữ cờ để truy vết và đối chiếu. Ví dụ, ngày 27/09/2010 có hóa đơn 524174 chiếm 70,6% lượng bán ngày. Con số đó giúp tìm giao dịch cần kiểm tra; trường hợp đơn hủy ngay (09/12/2011) đã được xử lý ở bước làm sạch.
- **Tại sao chọn sản phẩm theo train?** Để tập mã được xác định bằng lịch sử trước validation và test. Ngưỡng 10 ngày giúp giữ chuỗi có đủ quan sát để học, đồng thời giới hạn kết luận với các mã có lịch sử bán.
- **Làm sao biết đặc trưng không nhìn trước?** Khi dự báo ngày $t$, `Lag_7` lấy từ $t-7$ và trung bình trượt bảy ngày lấy từ $t-7$ đến $t-1$. Nếu thay lượng bán ngày $t$, các giá trị lịch sử dùng dự báo ngày đó phải giữ nguyên. Nhãn cụm và thống kê được tính trên cả kỳ train chỉ dùng để mô tả, vì khi gán vào các ngày đầu kỳ chúng có thể mang thông tin phát sinh sau ngày dự báo.

**Câu chuyển.** “Sau khi giải thích cách dựng và kiểm tra dữ liệu, nhóm sẽ nhìn vào doanh thu, các nhóm sản phẩm và những mặt hàng thường xuất hiện cùng nhau.”

### Người 2 · EDA, phân cụm sản phẩm và luật đồng mua

**Chuẩn bị.** Phụ trách `eda.py`, `clustering.py`, nhánh Apriori trong `mining.py` và slide phụ lục chi phí. Chuẩn bị một biểu đồ EDA, đồ thị Elbow/Silhouette kèm hồ sơ ba cụm, và bảng số đếm của một luật đồng mua. Chốt bảng chi phí với Người 3 để sẵn sàng giải thích nếu được hỏi.

| Slide | Thời lượng | Nội dung trình bày |
|---|---:|---|
| 4 · EDA và phạm vi dữ liệu | 0:55 | Dùng biểu đồ doanh thu tháng và nêu đỉnh tháng 11/2011. Khoảng 10% mã đứng đầu chiếm 63,17% doanh thu trong bảng EDA theo mã. Bảng này tính từ toàn bộ giao dịch sạch và có thể bao gồm mã phí. |
| 5 · K-Means và hồ sơ cụm | 1:30 | Nêu bốn đặc trưng đã chuẩn hóa. Giải thích lựa chọn ba cụm có 2.546, 675 và 47 mã dù silhouette của $k=2$ cao hơn. Dùng lượng bán trung bình và độ biến động để phân biệt nhóm Bán chạy và Chủ lực. |
| 6 · Apriori và diễn giải một luật | 1:35 | Nêu 5.223 luật từ 39.398 hóa đơn. Với luật `22746 → 22745`, dùng số đếm 564 giỏ có vế trái, 703 giỏ có vế phải và 461 giỏ có cả hai để diễn giải support 1,17%, confidence 81,74% và lift 45,81. |

**Vấn đáp chính.** Người 2 trả lời về phạm vi EDA, cách chọn và đọc cụm, cách diễn giải luật đồng mua và ý nghĩa kinh doanh của mô phỏng chi phí.

- **Vì sao số liệu EDA và Apriori có phạm vi khác nhau?** EDA mô tả doanh thu từ toàn bộ giao dịch sạch. Apriori chỉ lấy hóa đơn có hàng hóa sau khi lọc để phân tích những mã mua cùng nhau.
- **Vì sao chọn $k=3$ khi silhouette thấp hơn $k=2$?** Điểm lần lượt là 0,5473 và 0,6073. Nhóm chọn 3 để trình bày ba nhóm theo mức bán và vẫn báo cả hai điểm để hội đồng thấy đánh đổi.
- **Lift 45,81 có nghĩa gì?** Trong dữ liệu, tỷ lệ có `22745` khi giỏ có `22746` gấp 45,81 lần tỷ lệ nền của `22745`. Đây là liên hệ đồng mua. Cần đọc cùng support để biết mức phổ biến của cặp.
- **Đảo chiều luật thì sao?** Support và lift giữ nguyên. Confidence đổi từ $461/564=81,74\%$ thành $461/703=65,58\%$ vì số giỏ có vế trái thay đổi.
- **Có thể kết luận tiết kiệm chi phí thực tế không?** Bảng dùng chi phí thiếu và thừa giả định. Hurdle thấp nhất ở ba kịch bản, Quantile 0,90 thấp nhất ở Premium. Muốn kiểm chứng hiệu quả thực tế cần thêm dữ liệu tồn kho và chi phí vận hành.

**Câu chuyển.** “Phân cụm cho thấy các nhóm có mức bán và độ biến động khác nhau. Phần tiếp theo sẽ kiểm tra mô hình dự báo ngày và tuần so với các mốc đối chứng.”

### Người 3 · Dự báo, kiểm định và kết luận

**Chuẩn bị.** Phụ trách `modeling.py`, `weekly_forecasting.py`, `intermittent_models.py` và phương pháp tính trong `inventory_cost.py`. Làm hai bảng kết quả ngày và tuần. Gửi bảng chi phí cho Người 2 chuẩn bị slide dự phòng. Chuẩn bị một slide phụ lục về mô hình gián đoạn và phép kiểm tra khóa dự báo.

| Slide | Thời lượng | Nội dung trình bày |
|---|---:|---|
| 7 · Dự báo ngày | 1:40 | Giải thích hai giai đoạn có bán và lượng bán khi có bán. Chọn bằng MAE validation. Trên test, `TwoStageDemand` đạt WAPE 0,9045, so với luôn 0 là 1,0000 và Lag-1 là 1,4537. |
| 8 · Dự báo tuần | 1:35 | Giải thích tuần đủ bảy ngày trước khi tạo lag và lịch sử có sẵn lúc đầu tuần. `HistGB_L1` được chọn bằng WAPE validation và đạt WAPE test 0,6402 (`TwoStageWeekly` gần ngang, 0,6411), so với 0,7277 của bình quân tám tuần. |
| 9 · Kết luận | 0:45 | Chốt mô hình ngày và tuần đều vượt các mốc so sánh tương ứng. Nêu ba giới hạn gồm một lần chia theo thời gian, mức dự báo dương trên ngày thực sự có bán còn thấp và thiếu dữ liệu tồn kho. |

**Vấn đáp chính.** Người 3 trả lời về mô hình, baseline, cách chấm, thời điểm phát hành dự báo và cách kiểm tra tệp dự báo.

- **Vì sao dùng mốc luôn dự báo 0?** Test ngày có 81,85% dòng không ghi nhận bán. Mốc 0 có WAPE 1,0000 khi tổng lượng bán dương. Vượt mốc này cho thấy mức giảm sai số tuyệt đối trên toàn tập.
- **WAPE 0,9045 có phải độ chính xác 90,45% không?** WAPE là tổng sai số tuyệt đối trên tổng lượng bán thực tế. Giá trị càng thấp càng tốt. Mô hình dự báo dương trên 19,43% số dòng test thực sự có bán, nên vẫn có hạn chế về độ bao phủ.
- **Có thể so trực tiếp WAPE ngày với tuần không?** Mỗi cấp đo một đại lượng và thời điểm ra quyết định riêng. So mô hình tuần với baseline tuần trên cùng tập. Dự báo ngày cộng lên tuần có thể dùng quan sát giữa tuần nên chỉ là đối chứng cập nhật theo ngày.
- **Dùng test để chọn ngưỡng hay mô hình không?** Chọn mô hình và ngưỡng trên validation, sau đó chấm trên test. Trước khi mô-đun khác dùng dự báo, kiểm tra dấu vân tay tệp, khóa `(StockCode, Date)`, độ phủ và lượng bán thực tế.

### Phối hợp khi hội đồng hỏi

Người phụ trách trả lời trước trong khoảng 20–40 giây, nêu kết luận và một số liệu hoặc ví dụ. Với câu hỏi về **cờ bất thường hoặc rò rỉ**, Người 1 trả lời trước. Nếu câu hỏi liên quan đến ảnh hưởng lên điểm dự báo, Người 3 bổ sung. Với câu hỏi về **nhập kho**, Người 2 giải thích kết quả và giới hạn, rồi Người 3 bổ sung công thức hoặc cách kiểm định khi được hỏi. Cả ba cần nhớ số mã dự báo, hai mô hình được chọn, hai mốc WAPE chính và giới hạn về dữ liệu tồn kho.

## 10. Bảng chú thích viết tắt, thuật ngữ và ký hiệu

| Nhóm | Ký hiệu hoặc thuật ngữ | Tên tiếng Anh | Ý nghĩa trong đồ án |
|---|---|---|---|
| Dữ liệu | **SKU**, `StockCode` | Stock Keeping Unit, Stock Code | Mã nhận diện sản phẩm. Mỗi điểm trong K-Means đại diện cho một mã. |
| Dữ liệu | **SKU–day**, `DailyDemand` | SKU–day, Daily Demand | Một cặp sản phẩm–ngày và tổng lượng bán ghi nhận của mã trong ngày đó. Giá trị 0 nghĩa là ngày đó không ghi nhận lượng bán. |
| Dữ liệu | **EDA** | Exploratory Data Analysis | Phân tích khám phá dữ liệu, chẳng hạn xem phân bố, biến động theo thời gian và mức tập trung doanh thu. |
| Dữ liệu | **Train**, **Val**, **Test** | Training, Validation, Test Set | Train để học, validation để chọn mô hình và ngưỡng, test để chấm phương án đã chọn. Các tập được chia theo thứ tự thời gian. |
| Dữ liệu | $t$, **Lag-7**, **Rolling Mean** | Forecast Time, Lag, Rolling Mean | $t$ là ngày đích. `Lag_7` lấy giá trị ngày $t-7$. Trung bình trượt 7 ngày dùng các giá trị từ $t-7$ đến $t-1$. |
| Dữ liệu | **Data Leakage** | Data Leakage | Dùng thông tin chưa có tại thời điểm dự báo để tạo đặc trưng hoặc chọn mô hình. |
| K-Means | **K-Means**, $k$, **Centroid** | K-Means Clustering, Cluster Centroid | $k$ là số cụm. Tâm cụm là trung bình từng đặc trưng của các điểm trong cụm. Thuật toán lặp giữa gán điểm vào tâm gần nhất và cập nhật tâm. |
| K-Means | $x,\mu,\sigma,z$ | Value, Mean, Standard Deviation, Z-score | $z=(x-\mu)/\sigma$ chuẩn hóa một đặc trưng. $x$ là giá trị gốc, $\mu$ là trung bình và $\sigma$ là độ lệch chuẩn của đặc trưng. |
| K-Means | **Inertia**, **WCSS** | Within-Cluster Sum of Squares | Tổng bình phương khoảng cách từ mỗi điểm đến tâm cụm của nó. |
| K-Means | **Elbow** | Elbow Method | So đồ thị inertia theo $k$ để tìm điểm mà việc tăng số cụm bắt đầu đem lại ít cải thiện. |
| K-Means | **Silhouette** | Silhouette Score | Đo mức một điểm gần cụm của mình so với cụm khác gần nhất. Điểm cao hơn thường cho thấy mức tách cụm rõ hơn. |
| Apriori | **Basket**, **Itemset** | Transaction Basket, Itemset | Basket là giỏ hàng của một hóa đơn. Itemset là nhóm mặt hàng đang được xét, chẳng hạn cặp $\{A,B\}$. |
| Apriori | **Apriori** | Apriori Algorithm | Tìm tập mặt hàng đủ phổ biến rồi sinh luật. Nếu $A$ không đạt ngưỡng support thì mọi tập mặt hàng chứa $A$ cũng không đạt. |
| Apriori | $A\to B$ | Association Rule | $A$ là vế điều kiện (*antecedent*) và $B$ là vế kết quả (*consequent*). Mũi tên cho biết chiều đọc luật. |
| Apriori | $N,n_A,n_B,n_{AB}$ | Basket Counts | $N$ là số giỏ. $n_A$ và $n_B$ lần lượt là số giỏ có $A$ và có $B$. $n_{AB}$ là số giỏ có cả hai. |
| Apriori | **Support** | Support | $n_{AB}/N$. Tỷ lệ hóa đơn có cả hai mặt hàng trên toàn bộ giỏ. |
| Apriori | **Confidence** | Confidence | $n_{AB}/n_A$ cho luật $A\to B$. Trong số giỏ đã có $A$, đây là tỷ lệ giỏ có thêm $B$. |
| Apriori | **Lift** | Lift | $(n_{AB}/n_A)/(n_B/N)$. So sánh confidence với tỷ lệ nền của $B$. Lift trên 1 cho thấy cặp xuất hiện cùng nhau nhiều hơn mức kỳ vọng nếu độc lập. |
| Bất thường | **Anomaly Flag**, $r_t$ | Anomaly Flag, Ratio to Baseline | Cờ đánh dấu quan sát cần xem xét. Trong nhánh tổng hợp, $r_t$ là tỷ lệ lượng bán hoặc doanh thu của ngày đích so với trung vị của tối đa 28 ngày có giao dịch trước đó. |
| Bất thường | $Q_1,Q_3$, **IQR** | First Quartile, Third Quartile, Interquartile Range | $Q_1$ và $Q_3$ là phân vị 25% và 75%. $IQR=Q_3-Q_1$ đo độ rộng của nửa giữa phân bố. |
| Bất thường | $Q_3+1,5\,IQR$ | Tukey Upper Fence | Ngưỡng gắn cờ khi lượng bán theo mã/ngày vượt mức này. Ngưỡng dùng tối đa 90 ngày có bán trước đó của riêng mã đó. |
| Dự báo | **Baseline**, **Hurdle** | Baseline, Hurdle Model | Baseline là mốc đối chứng. Mô hình Hurdle ước lượng xác suất có bán và lượng bán khi có bán, sau đó kết hợp hai phần theo ngưỡng. |
| Dự báo | **MAE**, **RMSE** | Mean Absolute Error, Root Mean Squared Error | MAE là trung bình sai số tuyệt đối. RMSE là căn bậc hai của trung bình sai số bình phương, nhạy hơn với sai số lớn. |
| Dự báo | **WAPE**, $R^2$ | Weighted Absolute Percentage Error, Coefficient of Determination | WAPE là tổng sai số tuyệt đối chia tổng lượng bán thực tế. $R^2$ so sánh sai số bình phương với mốc dự báo trung bình trên tập được chấm và có thể âm. |
| Dự báo | **TSB** | Teunter–Syntetos–Babai | Mô hình cho nhu cầu gián đoạn, cải tiến từ Croston. TSB cập nhật xác suất có bán kể cả ở ngày bằng 0. |
| Tồn kho | **Newsvendor**, $y,q,C_u,C_o$ | Newsvendor Model, Observed Sales, Prepared Quantity, Underage Cost, Overage Cost | $y$ là lượng bán quan sát và $q$ là lượng chuẩn bị. $C_u$ và $C_o$ là chi phí giả định cho một đơn vị thiếu và thừa. |
| Tồn kho | **Quantile 0.90** | 90th Percentile | Phương án dự báo phân vị 90% của lượng bán. Trong báo cáo, phương án này có chi phí mô phỏng thấp nhất ở kịch bản Premium. |
| Tồn kho | **Volume Fill Rate**, **Service Level** | Volume Fill Rate, Service Level | Fill Rate đo tỷ lệ **số đơn vị** được đáp ứng. Service Level đo tỷ lệ **dòng sản phẩm–ngày** được đáp ứng đủ trong mô phỏng. |

**Khi vấn đáp**, phân biệt ba cặp hay nhầm. Support chia cho toàn bộ hóa đơn, còn confidence chia cho hóa đơn có vế trái. Cửa sổ 28 ngày ở cấp tổng hợp đếm ngày có giao dịch, còn cửa sổ 90 ngày ở cấp mã đếm ngày mã đó có bán. Fill Rate tính theo sản lượng, còn Service Level tính theo số dòng sản phẩm–ngày.

## 11. Đối chiếu phạm vi và kiểm định

- Phạm vi chính gồm làm sạch giao dịch, tạo bảng sản phẩm–ngày, EDA, K-Means, Apriori, phát hiện bất thường và so sánh dự báo ngày với các baseline. Nhãn K-Means và thống kê toàn kỳ train dùng để mô tả. Đây là điều chỉnh so với đề cương để tránh dùng thông tin tương lai khi dự báo các ngày đầu kỳ.
- Lượt kiểm tra trên bản sao sạch đã cài phụ thuộc và chạy đủ chín bước từ Excel. Báo cáo dự báo tái lập WAPE test 0,9045 ở cấp ngày và 0,6402 ở cấp tuần. Nhóm review đã đối chiếu khóa dự báo, tính lại điểm từ dự báo ngày và TSB, và kiểm tra kết quả mô phỏng theo từng kịch bản.
- Giới hạn của kết quả gồm một lần chia theo thời gian và thiếu dữ liệu trạng thái tồn kho cũng như chi phí thực. Mô hình ngày đưa ra dự báo dương trên 19,43% số dòng test thực sự có bán. [Kết quả dự báo ngày](reports/modeling_report.json) · [Kết quả dự báo tuần](reports/weekly_modeling_report.json)
