"""Mục đích của từng file output — dùng cho mục "Mục đích file" trong project_map.html.

Nguyên tắc: mỗi file được tạo ra phải trả lời một câu hỏi và dẫn tới một quyết định
hoặc được một bước sau đọc lại. File nào không làm được điều đó bị đánh dấu để xử lý.

Mỗi mục:
  role     – noi (nối sang bước sau) | bang_chung (bằng chứng cho quyết định thiết kế)
             | ket_qua (kết quả cuối) | truy_vet (kiểm tra / truy vết)
  question – file trả lời câu hỏi gì
  decision – nó dẫn tới quyết định / hành động gì trong dự án
  status   – dung (đang có mục đích rõ) | yeu (có mục đích nhưng chưa khai thác hết)
             | thua (không ai đọc, không gắn quyết định)
  todo     – đề xuất cho file yeu / thua
  figs     – biểu đồ minh họa được vẽ từ file này
Người đọc lại (script nào đọc file) được lấy tự động từ STEPS trong build_project_map.py.
"""

from __future__ import annotations

ROLES = {
    "noi": "Nối bước",
    "bang_chung": "Bằng chứng thiết kế",
    "ket_qua": "Kết quả",
    "truy_vet": "Truy vết",
}

STATUS = {
    "dung": "Có mục đích",
    "yeu": "Chưa khai thác hết",
    "thua": "Dư thừa",
}

PURPOSE: dict[str, dict] = {
    # ------------------------------------------------------------ preprocess
    "data/processed/transactions_clean.parquet": {
        "role": "noi", "status": "dung",
        "question": "Giao dịch nào đủ tin cậy để phân tích?",
        "decision": "Nguồn chung cho EDA (thống kê kinh doanh) và Apriori (giỏ hàng theo hóa đơn).",
    },
    "data/processed/product_daily_demand.parquet": {
        "role": "noi", "status": "dung",
        "question": "Mỗi mã bán bao nhiêu mỗi ngày, kể cả ngày bán 0?",
        "decision": "Đầu vào của tạo đặc trưng, phát hiện bất thường cấp sản phẩm và dự báo tuần.",
    },
    "reports/preprocessing_report.json": {
        "role": "bang_chung", "status": "dung",
        "question": "Làm sạch loại bao nhiêu dòng, vì sao? Dữ liệu sau làm sạch thưa đến mức nào?",
        "decision": "84,81% ô sản phẩm × ngày bằng 0 → chọn TwoStageDemand (có bán? + bán bao nhiêu) và thử thêm Croston/SBA/TSB.",
    },
    # ------------------------------------------------------------------- eda
    "reports/eda_report.json": {
        "role": "bang_chung", "status": "dung",
        "question": "Quy mô dữ liệu, mức tập trung doanh thu, thời điểm đỉnh doanh thu?",
        "decision": "Đỉnh 11/2011 → thêm Month, WeekOfYear, IsHoliday làm đặc trưng.",
    },
    "reports/monthly_sales.csv": {
        "role": "bang_chung", "status": "yeu",
        "question": "Có mùa vụ và xu hướng theo tháng không?",
        "decision": "Cơ sở để thêm đặc trưng lịch (Month, IsHoliday) và chọn mốc chia train/val/test theo năm.",
        "todo": "Chỉ dùng để vẽ biểu đồ. Nên tính độ mạnh mùa vụ (STL) và tháng đỉnh rồi ghi số vào eda_report.json.",
        "figs": ["reports/figures/monthly_revenue.png", "reports/figures/monthly_quantity.png"],
    },
    "reports/weekly_sales.csv": {
        "role": "bang_chung", "status": "yeu",
        "question": "Có chu kỳ tuần không? Tuần nào bị gián đoạn (vd. tuần Giáng sinh chỉ 67 hóa đơn)?",
        "decision": "Cơ sở cho Lag_7/RollingMean_7 và cho việc mở rộng sang dự báo tuần.",
        "todo": "Chưa bước nào đọc lại. Nên làm baseline seasonal-naive cấp tổng và đối chiếu với tổng dự báo của weekly_forecasting.",
        "figs": ["reports/figures/weekly_quantity.png"],
    },
    "reports/product_summary.csv": {
        "role": "bang_chung", "status": "yeu",
        "question": "Doanh thu có tập trung vào ít mã không (Pareto)?",
        "decision": "Top 10% mã chiếm 63,17% doanh thu → sai số ở nhóm mã đầu đáng quan tâm hơn.",
        "todo": "Chưa dùng trong đánh giá. Nên báo WAPE riêng cho nhóm top 10% và nhóm đuôi trong modeling.",
    },
    "reports/country_summary.csv": {
        "role": "bang_chung", "status": "yeu",
        "question": "Doanh thu đến từ những quốc gia nào?",
        "decision": "UK chiếm 85% doanh thu → hợp lý khi gộp mọi quốc gia, dùng ngày lễ UK.",
        "todo": "Quyết định này chưa được ghi ở đâu — nên ghi vào eda_report.json / tài liệu vấn đáp.",
        "figs": ["reports/figures/country_revenue_top10.png"],
    },
    # ---------------------------------------------------------------- mining
    "reports/association_rules.csv": {
        "role": "ket_qua", "status": "dung",
        "question": "Mặt hàng nào thường được mua cùng nhau?",
        "decision": "Gợi ý bán kèm / xếp hàng cạnh nhau (vd. 22746 → 22745, lift 45,95).",
        "figs": ["reports/figures/association_rules_support_lift.png"],
    },
    "reports/association_rules.json": {
        "role": "ket_qua", "status": "yeu",
        "question": "Như association_rules.csv, kèm tham số chạy (min_support, min_confidence).",
        "decision": "Ghi lại cấu hình Apriori để tái lập.",
        "todo": "Trùng danh sách luật với bản CSV — có thể chỉ giữ phần tham số trong JSON.",
    },
    "reports/daily_anomalies.csv": {
        "role": "truy_vet", "status": "dung",
        "question": "Ngày nào tổng lượng bán / doanh thu khác thường?",
        "decision": "Truy vết nguyên nhân (vd. 09/12/2011 do một đơn 80.995 cái), không tự động loại khỏi dữ liệu.",
        "figs": ["reports/figures/daily_quantity_anomalies.png", "reports/figures/daily_revenue_anomalies.png"],
    },
    "reports/anomaly_report.json": {
        "role": "truy_vet", "status": "dung",
        "question": "Có bao nhiêu cờ bất thường, theo phương pháp nào?",
        "decision": "Tóm tắt để trình bày; chứng minh ngưỡng chỉ dùng dữ liệu quá khứ.",
    },
    "reports/product_demand_anomalies.parquet": {
        "role": "truy_vet", "status": "yeu",
        "question": "Mã nào, ngày nào bán vượt ngưỡng Tukey so với lịch sử của chính nó?",
        "decision": "Hiện chỉ để xem.",
        "todo": "Nên dùng để đánh giá lại mô hình khi loại ngày bất thường, hoặc làm cờ trễ (t−1) cho mô hình.",
    },
    # ------------------------------------------------------- feature eng.
    "data/model/train.parquet": {
        "role": "noi", "status": "dung",
        "question": "Dữ liệu nào để học?",
        "decision": "Huấn luyện mô hình, phân cụm, ước lượng tham số Croston/TSB.",
    },
    "data/model/val.parquet": {
        "role": "noi", "status": "dung",
        "question": "Dữ liệu nào để chọn mô hình / ngưỡng?",
        "decision": "Chọn mô hình theo MAE, ngưỡng xác suất 0,75, tham số newsvendor.",
    },
    "data/model/test.parquet": {
        "role": "noi", "status": "dung",
        "question": "Dữ liệu nào để chấm điểm cuối?",
        "decision": "Chỉ dùng một lần để báo kết quả cuối.",
    },
    "reports/feature_engineering_report.json": {
        "role": "bang_chung", "status": "dung",
        "question": "Lọc bao nhiêu mã, chia tập thế nào, dùng những đặc trưng nào?",
        "decision": "Chứng minh chống rò rỉ dữ liệu: danh sách đặc trưng chỉ dùng thông tin đến t−1.",
    },
    # ------------------------------------------------------------ clustering
    "data/processed/product_clusters.csv": {
        "role": "ket_qua", "status": "yeu",
        "question": "Mỗi mã thuộc nhóm nhu cầu nào?",
        "decision": "Chỉ để mô tả — không làm đặc trưng (tránh rò rỉ).",
        "todo": "Nên báo WAPE theo từng cụm để biết mô hình yếu ở nhóm nào.",
    },
    "reports/clustering_report.json": {
        "role": "bang_chung", "status": "dung",
        "question": "Nên chia mấy cụm?",
        "decision": "Chọn k = 3 theo Elbow + Silhouette (có báo đánh đổi với k = 2).",
        "figs": ["reports/figures/cluster_selection.png"],
    },
    # -------------------------------------------------------------- modeling
    "data/model/predictions/test_predictions.parquet": {
        "role": "noi", "status": "dung",
        "question": "Dự báo ngày của mô hình chính cho từng (mã, ngày) test.",
        "decision": "Mốc so sánh cho dự báo tuần, Croston/TSB và đầu vào mô phỏng tồn kho.",
    },
    "data/model/predictions/test_predictions_sample.csv": {
        "role": "truy_vet", "status": "dung",
        "question": "Vài dòng dự báo để mở nhanh bằng Excel.",
        "decision": "Kiểm tra bằng mắt; file parquet đầy đủ không lưu trong git.",
    },
    "reports/modeling_report.json": {
        "role": "ket_qua", "status": "dung",
        "question": "Mô hình nào tốt nhất và tốt hơn baseline bao nhiêu?",
        "decision": "Chọn TwoStageDemand (WAPE test 0,9005 < 1,0 của “luôn 0”); các bước sau đọc dấu vân tay để kiểm tra.",
        "figs": ["reports/figures/demand_forecast_test.png"],
    },
    # ------------------------------------------------------------- weekly
    "reports/weekly_modeling_report.json": {
        "role": "ket_qua", "status": "dung",
        "question": "Dự báo theo tuần có tốt hơn trung bình 8 tuần / Lag-1W không?",
        "decision": "TwoStageWeekly WAPE 0,6387 → dự báo tuần khả thi hơn dự báo ngày cho kế hoạch nhập hàng.",
        "figs": ["reports/figures/weekly_model_comparison.png"],
    },
    # -------------------------------------------------------- intermittent
    "data/model/predictions/intermittent_test_predictions.parquet": {
        "role": "noi", "status": "dung",
        "question": "Dự báo Croston/SBA/TSB cho từng (mã, ngày) test.",
        "decision": "Phương án TSB được đưa vào mô phỏng tồn kho.",
    },
    "reports/intermittent_predictions_sample.csv": {
        "role": "truy_vet", "status": "dung",
        "question": "Vài dòng dự báo Croston/TSB để xem nhanh.",
        "decision": "Kiểm tra bằng mắt.",
    },
    "reports/intermittent_models_report.json": {
        "role": "ket_qua", "status": "dung",
        "question": "Mô hình chuyên cho nhu cầu gián đoạn có thắng mô hình chính không?",
        "decision": "Không (TSB 1,26 > 0,90) → giữ TwoStageDemand; TSB chỉ làm phương án so sánh.",
        "figs": ["reports/figures/intermittent_models_comparison.png"],
    },
    # ---------------------------------------------------------- inventory
    "reports/inventory_cost_report.json": {
        "role": "ket_qua", "status": "dung",
        "question": "Dùng dự báo nào để chuẩn bị hàng thì tổng chi phí thiếu + thừa thấp nhất?",
        "decision": "Chọn Hurdle_Newsvendor ở 3/4 kịch bản, Quantile 0,90 khi chi phí thiếu hàng cao.",
        "figs": ["reports/figures/inventory_cost_scenarios.png", "reports/figures/service_level_tradeoff.png"],
    },
}


# Mỗi bước dùng từng file đầu vào để làm gì: USES[step_id][path] = mô tả.
# Hiển thị ở khung chi tiết bước: phía đầu vào ("dùng để") và phía đầu ra của bước trước ("bước sau dùng để").
USES: dict[str, dict[str, str]] = {
    "preprocess": {
        "online_retail_II.xlsx": "Đọc 2 sheet thô, làm sạch và dựng bảng sản phẩm × ngày.",
    },
    "eda": {
        "data/processed/transactions_clean.parquet": "Gom theo ngày → tháng/tuần, theo mã, khách và quốc gia để mô tả bức tranh kinh doanh.",
    },
    "mining": {
        "data/processed/transactions_clean.parquet": "Mỗi hóa đơn hàng hóa thành một giỏ cho Apriori; cộng tổng theo ngày để tìm ngày bất thường.",
        "data/processed/product_daily_demand.parquet": "Tính ngưỡng Tukey theo lịch sử từng mã để gắn cờ bất thường cấp sản phẩm.",
    },
    "feature_engineering": {
        "data/processed/product_daily_demand.parquet": "Lọc mã ít bán, tạo lag/rolling/giá trễ chỉ từ quá khứ, rồi chia train/val/test theo thời gian.",
    },
    "clustering": {
        "data/model/train.parquet": "Tính 4 đặc trưng tổng hợp mỗi mã (chỉ trên train) rồi chạy K-Means.",
    },
    "modeling": {
        "data/model/train.parquet": "Huấn luyện 5 mô hình ứng viên (mẫu 250.000 dòng).",
        "data/model/val.parquet": "Chọn mô hình theo MAE và chọn ngưỡng xác suất 0,75.",
        "data/model/test.parquet": "Chấm điểm cuối mô hình đã chọn và hai baseline.",
    },
    "weekly_forecasting": {
        "data/processed/product_daily_demand.parquet": "Gom ngày thành tuần Thứ Hai–Chủ nhật, tạo đặc trưng tuần.",
        "data/model/test.parquet": "Lấy lượng bán thật để kiểm tra dự báo ngày khớp khóa (mã, ngày).",
        "data/model/predictions/test_predictions.parquet": "Cộng dự báo ngày thành tổng tuần — một phương án đối chứng.",
        "reports/modeling_report.json": "Đọc dấu vân tay để chắc tệp dự báo ngày khớp tập chia hiện tại.",
    },
    "intermittent_models": {
        "data/model/train.parquet": "Khởi tạo Croston/SBA/TSB từ lịch sử bán.",
        "data/model/val.parquet": "Tiếp tục cập nhật tuần tự trước khi vào test.",
        "data/model/test.parquet": "Dự báo từng ngày test rồi cập nhật sau khi thấy giá trị thật.",
        "data/model/predictions/test_predictions.parquet": "So sánh với TwoStageDemand trên cùng các dòng.",
        "reports/modeling_report.json": "Kiểm tra dấu vân tay tệp dự báo ngày.",
    },
    "inventory_cost": {
        "data/model/train.parquet": "Huấn luyện mô hình phân vị và mô hình hurdle.",
        "data/model/val.parquet": "Chọn ngưỡng, phân vị, hệ số cho từng kịch bản chi phí.",
        "data/model/test.parquet": "Tính chi phí thiếu/thừa thật và fill rate trên test.",
        "data/model/predictions/test_predictions.parquet": "Phương án TwoStageDemand để chuẩn bị hàng.",
        "data/model/predictions/intermittent_test_predictions.parquet": "Phương án TSB để chuẩn bị hàng.",
        "reports/modeling_report.json": "Kiểm tra dấu vân tay tệp dự báo ngày.",
        "reports/intermittent_models_report.json": "Kiểm tra dấu vân tay tệp dự báo Croston/TSB.",
    },
}


# Nhận xét cho từng biểu đồ kết quả (viết sau khi xem ảnh thật, lượt chạy 26/11/2026).
#   see     – nhìn thấy gì trên hình
#   meaning – ý nghĩa với bài toán / quyết định rút ra
#   warn    – điểm cần cẩn thận khi đọc hoặc lỗi của chính biểu đồ (tùy chọn)
FIG_NOTES: dict[str, dict[str, str]] = {
    "reports/figures/monthly_revenue.png": {
        "see": "Hai năm có cùng một hình dạng: đi ngang quanh 0,55–0,85 triệu từ tháng 1 đến tháng 8, tăng mạnh từ tháng 9 và đạt đỉnh tháng 11 (1,46 triệu năm 2010; 1,50 triệu năm 2011).",
        "meaning": "Mùa vụ cuối năm rất rõ và lặp lại → đúng khi thêm Month, WeekOfYear, IsHoliday. Đỉnh hai năm gần như bằng nhau → xu hướng dài hạn yếu, mùa vụ mới là yếu tố chính.",
        "warn": "Điểm cuối (12/2011) tụt xuống 0,64 triệu chỉ vì dữ liệu dừng ở 09/12/2011 — không phải doanh thu giảm thật.",
    },
    "reports/figures/monthly_quantity.png": {
        "see": "Cùng hình dạng với doanh thu: đỉnh tháng 11 (725 nghìn năm 2010; 751 nghìn năm 2011), đáy khoảng tháng 2 và tháng 4/2011.",
        "meaning": "Số lượng và doanh thu đi cùng nhau → giá bán khá ổn định theo mùa; mùa cao điểm là do bán nhiều hơn, không phải do giá tăng.",
        "warn": "Tháng 12/2011 thiếu dữ liệu nên điểm cuối thấp giả.",
    },
    "reports/figures/weekly_quantity.png": {
        "see": "Dao động mạnh từ tuần này sang tuần khác (50–150 nghìn). Tuần đầu năm 2011 bằng 0 và các tuần cuối 12/2009, 12/2010 rất thấp. Đỉnh lớn nhất cuối 09/2010 (~240 nghìn).",
        "meaning": "Cửa hàng nghỉ dịp Giáng sinh – năm mới → cần cờ ngày lễ và cần loại tuần thiếu ngày khi dự báo tuần. Đường tuần mượt hơn đường ngày nhiều → lý do dự báo tuần đạt WAPE tốt hơn.",
        "warn": "Điểm cuối (~201 nghìn) gồm đơn đơn lẻ 80.995 cái ngày 09/12/2011 — một ngoại lệ, không phải xu hướng.",
    },
    "reports/figures/country_revenue_top10.png": {
        "see": "UK ~17,4 triệu, áp đảo hoàn toàn; các nước còn lại (EIRE, Hà Lan, Đức, Pháp…) mỗi nước dưới 0,7 triệu.",
        "meaning": "UK chiếm 85% doanh thu → hợp lý khi gộp mọi quốc gia vào một mô hình và dùng lịch nghỉ lễ của UK. Tách mô hình theo quốc gia không đáng công.",
    },
    "reports/figures/customer_revenue_distribution.png": {
        "see": "Lệch phải rất mạnh: đa số khách mua dưới 1.000, đuôi kéo dài tới 30.000. Cột dồn ở bên phải là các khách vượt phân vị 99% bị gom lại.",
        "meaning": "Doanh thu tập trung vào một nhóm nhỏ khách lớn (có thể là khách bán buôn). Thông tin hữu ích cho phân khúc khách, nhưng chưa được dùng cho bài toán dự báo theo mã.",
        "warn": "Cột ở mức ~29.000 là do cắt P99, không phải một nhóm khách thật.",
    },
    "reports/figures/association_rules_support_lift.png": {
        "see": "Phần lớn luật có support 0,5–1,5% và lift dưới 20. Một cụm nhỏ có lift ~140 nhưng support chỉ ~0,5%. Support càng cao thì lift càng thấp.",
        "meaning": "Luật lift rất cao thường là các bộ sản phẩm cùng dòng (cùng bộ sưu tập, khác màu/phần) → hợp để gợi ý bán kèm. Luật support cao, lift thấp phản ánh mặt hàng bán chạy chung, ít giá trị gợi ý.",
        "warn": "Lift cao + support thấp = ít hóa đơn chứng minh → nên kết hợp ngưỡng confidence khi chọn luật để dùng.",
    },
    "reports/figures/daily_quantity_anomalies.png": {
        "see": "Các chấm đỏ có hai loại: đỉnh nhọn (73–125 nghìn đơn vị/ngày, cao gấp 3–6 lần bình thường) và ngày rất thấp quanh lễ / đầu tuần.",
        "meaning": "Đỉnh nhọn thường do một vài đơn số lượng lớn (vd. 09/12/2011: một dòng 80.995 cái) → nên truy vết, không xóa. Ngày thấp chủ yếu là ngày nghỉ, không phải lỗi dữ liệu.",
        "warn": "Cờ dựa trên tỷ lệ với trung vị 28 ngày trước nên tháng 12–1 dễ bị cờ ngày thấp do mùa nghỉ.",
    },
    "reports/figures/daily_revenue_anomalies.png": {
        "see": "Ít đỉnh nhọn hơn biểu đồ số lượng; đỉnh lớn nhất là 09/12/2011 (~200 nghìn). Phần lớn cờ là ngày doanh thu thấp.",
        "meaning": "Nhiều đỉnh số lượng không thành đỉnh doanh thu → các đơn lớn là hàng giá thấp. Hai loại cờ bổ sung cho nhau.",
    },
    "reports/figures/cluster_selection.png": {
        "see": "Elbow: inertia giảm mạnh đến k = 4 rồi chậm lại. Silhouette: cao nhất ở k = 2 (0,62), k = 3 (0,547) thấp hơn một chút so với k = 4 (0,554).",
        "meaning": "Không có k “đúng” rõ ràng; k = 3 được chọn vì dễ diễn giải (2.545 / 676 / 47 mã), có báo đánh đổi với k = 2.",
        "warn": "Cả Elbow và Silhouette đều hơi nghiêng về k = 4 hơn k = 3 — nên chuẩn bị lý do diễn giải khi bị hỏi.",
    },
    "reports/figures/demand_forecast_test.png": {
        "see": "Đường dự báo (cam) bắt đúng nhịp tuần — ngày nghỉ về 0, ngày làm việc tăng — và tăng dần vào mùa cuối năm. Nhưng biên độ chỉ khoảng 1/4–1/3 đường thực tế (xanh).",
        "meaning": "Mô hình nắm được khi nào có bán (mùa vụ, ngày trong tuần) nhưng dự báo thấp có hệ thống về lượng. Đây là hệ quả của ngưỡng xác suất 0,75 (nhiều dòng bị đoán 0) và tối ưu theo MAE.",
        "warn": "Nếu dùng tổng dự báo để lên kế hoạch nhập hàng sẽ bị thiếu hàng → xem bước Tồn kho, nơi các phương án phân vị/hurdle bù cho việc này.",
    },
    "reports/figures/weekly_model_comparison.png": {
        "see": "Mọi phương án đều dưới vạch WAPE = 1. TwoStageWeekly và HistGB_L1 tốt nhất (~0,64), TB 8 tuần 0,73, Lag-1W kém nhất 0,86. R² cao nhất ~0,48.",
        "meaning": "Gom theo tuần giảm nhiễu → dự báo tuần đáng dùng hơn ngày cho kế hoạch nhập hàng. Cộng dự báo ngày thành tuần (0,74) kém hơn mô hình tuần riêng.",
        "warn": "Nhãn trục ngang bị chồng lên nhau, khó đọc tên phương án — nên sửa lại cách vẽ (xoay nhãn và căn phải, hoặc dùng biểu đồ thanh ngang).",
    },
    "reports/figures/intermittent_models_comparison.png": {
        "see": "Croston (1,54), SBA (1,61), TSB (1,26) đều trên vạch WAPE = 1; chỉ TwoStageDemand (0,90) dưới vạch. RMSE của TSB gần bằng TwoStageDemand.",
        "meaning": "Mô hình cổ điển cho nhu cầu gián đoạn thua mốc “luôn đoán 0” → giữ TwoStageDemand làm mô hình chính. TSB vẫn hữu ích làm phương án so sánh trong mô phỏng tồn kho.",
    },
    "reports/figures/inventory_cost_scenarios.png": {
        "see": "Cột viền đen là phương án rẻ nhất: Hurdle_Newsvendor ở Balanced, Retail và High Holding; Quantile 0,90 ở Premium. Quantile 0,90 lại đắt nhất khi chi phí thừa cao.",
        "meaning": "Không có phương án tốt cho mọi trường hợp — chọn theo tỷ lệ chi phí thiếu/thừa. Hurdle (chọn tham số trên validation) là lựa chọn an toàn nhất.",
        "warn": "Chi phí Cu/Co là giả định — kết luận là so sánh tương đối, không phải tiền thật.",
    },
    "reports/figures/service_level_tradeoff.png": {
        "see": "Kịch bản Retail: Quantile 0,90 có fill rate cao nhất (~62%) nhưng chi phí cao; Hurdle rẻ nhất với fill rate ~37%; TwoStageDemand chỉ ~20%.",
        "meaning": "Đáp ứng nhiều hơn thì tốn chi phí tồn kho hơn — đây là đánh đổi kinh doanh cần chọn, không phải lỗi mô hình.",
        "warn": "Quantile 0,75 có fill rate ≈ 0: với ~82% ngày bán bằng 0, phân vị 75% gần như luôn bằng 0 → không chuẩn bị hàng.",
    },
}
