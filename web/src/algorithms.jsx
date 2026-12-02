/**
 * Nội dung popup thuật toán.
 * code: đoạn code thật, lấy qua /api/snippet theo nội dung (không theo số dòng).
 *   marks: { from, to?, step } — các dòng từ dòng chứa `from` tới dòng chứa `to` thuộc bước `step`.
 */

const Calc = ({ children }) => <div className="algo-calc">{children}</div>

export const ALGOS = [
  {
    id: 'clean', icon: '🧹', name: 'Làm sạch dữ liệu', where: 'preprocess.py · main() → remove()', page: 'preprocess',
    idea: 'Loại các dòng không phải giao dịch bán hợp lệ bằng 7 quy tắc chạy lần lượt; mỗi quy tắc ghi lại đã loại bao nhiêu dòng.',
    remember: 'Hủy → Đặt rồi hủy 24h → Âm → Giá ≤ 0 → Trùng → Không rõ mã → Thiếu trường',
    steps: [
      ['Hàm remove(mask, tên)', 'Đếm số dòng khớp điều kiện, ghi vào nhật ký removals, rồi bỏ các dòng đó. Mọi quy tắc đều đi qua hàm này.'],
      ['Hóa đơn hủy', 'Số hóa đơn bắt đầu bằng “C” → bỏ 19.494 dòng.'],
      ['Đơn đặt rồi hủy trong 24 giờ', 'Dòng bán có dòng hủy cùng khách, cùng mã, cùng số lượng trong 24 giờ sau → bỏ 1.410 dòng (gồm đơn 74.215 và 80.995 cái hủy sau 16 và 12 phút). Hủy muộn hơn coi là trả hàng, giữ lại.'],
      ['Số lượng âm', 'Quantity < 0 (trả hàng, điều chỉnh kho) → bỏ 3.457 dòng.'],
      ['Giá ≤ 0', 'UnitPrice ≤ 0 (quà tặng, ghi sai) → bỏ 2.750 dòng.'],
      ['Trùng hoàn toàn', 'Hai dòng giống hệt mọi cột → giữ dòng đầu, bỏ 33.704 dòng.'],
      ['Mô tả thiếu', 'Điền bằng mô tả phổ biến nhất của cùng mã; mã không xác định được thì bỏ (thực tế 0 dòng).'],
    ],
    code: [{ file: 'preprocess.py', find: '    def remove(mask', n: 21, marks: [
      { from: 'def remove', to: 'clean = clean.loc', step: 1 },
      { from: 'reversed_sale = ', step: 3 }, { from: 'startswith("C"', step: 2 }, { from: 'sale_cancelled_within_24h', step: 3 },
      { from: '.lt(0)', step: 4 }, { from: '.le(0)', step: 5 },
      { from: 'duplicate_mask', to: 'exact_duplicate', step: 6 }, { from: 'Fill missing descriptions', to: 'description_by_code', step: 7 },
    ] }],
    example: <Calc>1.067.371 dòng gốc − 60.815 dòng lỗi = <b>1.006.556</b> giao dịch sạch (loại 5,70%).<br />Các bước chạy <b>tuần tự</b>: mỗi bước chỉ xét những dòng còn lại sau bước trước, nên tổng số dòng bị loại không bị đếm trùng.</Calc>,
    qa: [
      ['Vì sao các quy tắc chạy theo thứ tự?', 'Để mỗi dòng chỉ bị tính ở một quy tắc. Nhật ký cộng lại đúng bằng tổng số dòng bị loại, dễ kiểm tra.'],
      ['CustomerID thiếu 22,7% sao không điền?', 'Bài toán dự báo theo mã hàng, không dùng khách hàng làm đầu vào. Điền mã khách là bịa dữ liệu.'],
    ],
  },
  {
    id: 'grid', icon: '🧮', name: 'Hóa đơn → lưới mã × ngày', where: 'preprocess.py · main()', page: 'preprocess',
    idea: 'Gom giao dịch theo (mã, ngày), rồi tạo đủ mọi cặp mã × ngày; ngày không có giao dịch thì lượng bán = 0.',
    remember: 'Gom → Lấp lưới → Điền 0 (giá để trống)',
    steps: [
      ['Gom theo (mã, ngày)', 'Cộng số lượng, lấy giá trung bình, đếm số hóa đơn khác nhau.'],
      ['Tạo lưới đầy đủ', 'Tích của mọi mã với mọi ngày trong kỳ: 4.716 mã × 739 ngày = 3.485.124 ô.'],
      ['Điền 0', 'Ô không có giao dịch → DailyDemand = 0, InvoiceCount = 0.'],
      ['Giá để trống', 'Ngày không bán thì không có giá → UnitPrice trống, không bịa giá.'],
      ['Thêm cột lịch', 'Năm, tháng, ngày, thứ trong tuần, tuần trong năm.'],
    ],
    code: [
      { file: 'preprocess.py', find: 'product_transactions.groupby(["StockCode", "Date"]', n: 7, marks: [{ from: 'groupby', to: ')', step: 1 }] },
      { file: 'preprocess.py', find: 'if not daily.empty:', n: 16, marks: [
        { from: 'all_dates', to: 'complete_index', step: 2 }, { from: 'reindex', step: 3 },
        { from: '"DailyDemand"].fillna(0)', to: '"InvoiceCount"].fillna(0)', step: 3 },
        { from: 'Price is undefined', step: 4 }, { from: 'daily["Year"]', to: 'WeekOfYear', step: 5 },
      ] },
    ],
    example: <Calc>Mã 85123A tuần 02–08/05/2011: 60 dòng hóa đơn → 7 dòng mỗi ngày.<br />T2 02/05 (nghỉ lễ UK) và T7 07/05 không có hóa đơn → lượng bán <b>0</b>, giá <b>trống</b>.<br />Trên toàn bảng: <b>84,81%</b> ô bằng 0 → dữ liệu rất thưa.</Calc>,
    qa: [
      ['Vì sao phải điền 0?', 'Nếu bỏ qua ngày không bán, mô hình tưởng mã nào cũng bán mỗi ngày; Lag_1, trung bình 7 ngày… đều sai.'],
      ['84,81% ô bằng 0 ảnh hưởng gì?', 'Đây là lý do chọn mô hình hai tầng (có bán không → bán bao nhiêu) và thử Croston/TSB.'],
    ],
  },
  {
    id: 'features', icon: '⏪', name: 'Đặc trưng Lag & Rolling', where: 'feature_engineering.py · build_history_features()', page: 'features',
    idea: 'Đặc trưng của ngày t chỉ tính từ lượng bán các ngày trước t: lượng bán k ngày trước, trung bình/tổng/độ lệch trượt và số ngày từ lần bán gần nhất.',
    remember: '“Lùi trước, cuộn sau”: shift(1) rồi mới rolling',
    steps: [
      ['Tách theo mã', 'groupby(StockCode) để chuỗi của mã này không lẫn sang mã khác.'],
      ['Lag', 'Lag_k = shift(k): lượng bán ngày t−1, t−7, t−14, t−28.'],
      ['Lùi 1 ngày rồi mới trượt', 'Chuỗi _s = shift(1), sau đó rolling 7/14/28 → cửa sổ là t−w … t−1, không chứa ngày t.'],
      ['Tổng và độ lệch', 'RollingSum_7 (tổng tuần trước), RollingStd_28 (mức thất thường).'],
      ['Ngày từ lần bán gần nhất', 'Lấy ngày có bán, điền xuôi rồi lùi 1 ngày → DaysSinceLastSale.'],
    ],
    code: [{ file: 'feature_engineering.py', find: 'demand = df.groupby(g)["DailyDemand"]', n: 24, marks: [
      { from: 'demand = df.groupby', step: 1 }, { from: 'df["Lag_1"]', to: 'df["Lag_28"]', step: 2 },
      { from: 'df["_s"] = demand.shift(1)', to: 'RollingMean_', step: 3 }, { from: 'RollingSum_7', to: 'RollingStd_28', step: 4 },
      { from: 'df["_sd"]', to: 'DaysSinceLastSale', step: 5 },
    ] }],
    example: <Calc>Mã 85123A, ngày t = 11/05/2011 (đáp án y = 108, <b>không</b> được dùng):<br />Lag_1 = 161 (ngày 10/05) · Lag_7 = 85 (ngày 04/05)<br />RollingSum_7 = 1.204 → RollingMean_7 = 1.204 / 7 = <b>172</b><br />Trang “3 · Đặc trưng” tính lại 10/10 đặc trưng từ quá khứ: đều khớp file.</Calc>,
    qa: [
      ['Rò rỉ dữ liệu là gì? Sao biết dự án không bị?', 'Là khi đặc trưng chứa thông tin của chính ngày cần đoán. Mọi đặc trưng đều shift ≥ 1; giao diện tính lại từ quá khứ và khớp 100%.'],
      ['Sao tính trên chuỗi 2 năm rồi mới chia tập?', 'Để đầu tập validation vẫn có Lag_7 lấy từ cuối train — đó là quá khứ thật, ngoài đời cũng biết được.'],
    ],
  },
  {
    id: 'split', icon: '✂️', name: 'Lọc mã & chia tập theo thời gian', where: 'feature_engineering.py · filter_low_frequency(), main()', page: 'features',
    idea: 'Chỉ giữ mã có ít nhất 10 ngày bán trong giai đoạn train, rồi cắt theo ngày: train → validation → test, không xáo trộn.',
    remember: 'Học quá khứ · chọn ở giữa · chấm tương lai',
    steps: [
      ['Đếm ngày bán trong train', 'Chỉ nhìn các ngày ≤ 30/11/2010 có lượng bán > 0.'],
      ['Giữ mã đủ dày', '≥ 10 ngày bán → giữ 3.268 / 4.716 mã.'],
      ['Cắt theo ngày', 'Train ≤ 30/11/2010 < Validation ≤ 28/02/2011 < Test.'],
      ['Vai trò mỗi tập', 'Train để học · Validation để chọn mô hình và ngưỡng · Test chỉ chấm điểm một lần.'],
    ],
    code: [
      { file: 'feature_engineering.py', find: 'def filter_low_frequency', n: 12, marks: [
        { from: 'train_active = (', to: '.nunique()', step: 1 }, { from: 'keep =', to: 'isin(keep)', step: 2 }] },
      { file: 'feature_engineering.py', find: 'train = df[df["Date"] <= TRAIN_END]', n: 3, marks: [{ from: 'train =', to: 'test =', step: 3 }] },
    ],
    example: <Calc>Train <b>1.192.820</b> dòng (12 tháng) · Validation <b>294.120</b> (3 tháng) · Test <b>928.112</b> (9 tháng).</Calc>,
    qa: [
      ['Sao không chia ngẫu nhiên 80/20?', 'Chia ngẫu nhiên làm dữ liệu tương lai lọt vào train → điểm đẹp giả, không đúng khi dùng thật.'],
      ['Sao chọn mã theo train?', 'Quyết định chỉ dựa vào thông tin có trước khi dự báo. Đếm trên cả 2 năm là dùng tương lai để chọn mã.'],
    ],
  },
  {
    id: 'kmeans', icon: '🧩', name: 'K-Means phân cụm sản phẩm', where: 'clustering.py · fit_product_kmeans()', page: 'mining',
    idea: 'Mô tả mỗi mã bằng 4 chỉ số trên train, chuẩn hóa, rồi chia thành k nhóm sao cho mỗi mã gần tâm nhóm của mình nhất.',
    remember: '4 chỉ số → chuẩn hóa → thử k = 2..8 → chọn k = 3 → đánh số lại',
    steps: [
      ['4 chỉ số mỗi mã', 'Lượng bán TB/ngày, số ngày có bán, giá TB, độ lệch chuẩn lượng bán (chỉ trên train).'],
      ['Chuẩn hóa z-score', 'z = (x − trung bình) / độ lệch chuẩn → các chỉ số khác đơn vị có tầm ảnh hưởng ngang nhau.'],
      ['Thử k = 2 … 8', 'Tính inertia (Elbow) và Silhouette cho từng k.'],
      ['Chạy K-Means k = 3', 'Lặp: gán mỗi mã vào tâm gần nhất → tính lại tâm = trung bình nhóm, đến khi ổn định. Thử 10 lần khởi tạo, lấy lần tốt nhất.'],
      ['Đánh số lại cụm', 'Sắp theo lượng bán TB tăng dần: 0 = phổ thông, 1 = bán chạy, 2 = chủ lực.'],
    ],
    code: [
      { file: 'clustering.py', find: 'product_statistics = (', n: 10, marks: [{ from: 'AvgDailyDemand=', to: 'DemandStd=', step: 1 }] },
      { file: 'clustering.py', find: '    scaler = StandardScaler()', n: 27, marks: [
        { from: 'scaler = StandardScaler', to: 'fit_transform', step: 2 }, { from: 'evaluate_k_range', step: 3 },
        { from: 'kmeans = KMeans', to: 'fit_predict', step: 4 }, { from: 'cluster_order = (', to: 'final_labels', step: 5 }] },
    ],
    example: <Calc>Phổ thông <b>2.546</b> mã (bán TB 1,73/ngày) · Bán chạy <b>675</b> (11,79) · Chủ lực <b>47</b> (58,09).<br />Silhouette: k = 2 → 0,6073 · k = 3 → 0,5473 · k = 4 → 0,5542.</Calc>,
    qa: [
      ['Sao phải chuẩn hóa?', 'Số ngày bán cỡ hàng trăm, giá cỡ vài £. Không chuẩn hóa thì khoảng cách gần như chỉ do số ngày bán quyết định.'],
      ['k = 2 silhouette cao hơn, sao chọn 3?', 'k = 2 chỉ tách “bán chạy / không”. k = 3 tách được 47 mã chủ lực cần quản lý riêng. Đây là đánh đổi có ghi rõ.'],
    ],
  },
  {
    id: 'apriori', icon: '🛒', name: 'Apriori — luật mua cùng', where: 'mining.py · apriori_rules()', page: 'mining',
    idea: 'Mỗi hóa đơn là một giỏ hàng; tìm các cặp mã hay xuất hiện cùng nhau rồi sinh luật “mua A thì hay mua B”.',
    remember: 'Giỏ → mã phổ biến → cặp phổ biến → luật (support, confidence, lift)',
    steps: [
      ['Tạo giỏ', 'Mỗi hóa đơn → tập (set) các mã; một mã chỉ đếm một lần trong giỏ. 39.398 giỏ.'],
      ['Mã phổ biến', 'Đếm số giỏ chứa từng mã; giữ mã có support ≥ 0,5%.'],
      ['Cặp phổ biến', 'Chỉ ghép cặp từ mã phổ biến (tính chất Apriori: tập con của tập phổ biến cũng phổ biến) rồi đếm trong từng giỏ.'],
      ['Sinh luật', 'confidence = support(A∪B) / support(A) ≥ 15%; lift = confidence / support(B).'],
    ],
    code: [
      { file: 'mining.py', find: '    baskets = [', n: 19, marks: [
        { from: 'baskets = [', to: 'invoice_count = len', step: 1 }, { from: 'single_item_counts = {}', to: 'support.update', step: 2 }] },
      { file: 'mining.py', find: 'if itemset_size == 2:', n: 8, marks: [{ from: 'if itemset_size', to: 'counts[candidate] += 1', step: 3 }] },
      { file: 'mining.py', find: '    for itemset, itemset_support in support.items():', n: 20, marks: [
        { from: 'for itemset', to: 'right = itemset - left', step: 4 }, { from: 'confidence = ', to: 'consequent_support', step: 4 }, { from: '"lift"', step: 4 }] },
    ],
    example: <Calc>Luật 22746 → 22745 (bộ đồ chơi Poppy’s Playhouse):<br />support = 461 / 39.398 = <b>1,17%</b><br />confidence = 461 / 564 = <b>81,74%</b><br />lift = 0,8174 / (703 / 39.398) = <b>45,81</b> → khách mua 22746 có khả năng mua 22745 cao gấp ~46 lần bình thường.</Calc>,
    qa: [
      ['Support, confidence, lift khác nhau thế nào?', 'Support: luật xảy ra thường không. Confidence: mua A thì bao nhiêu % mua B. Lift: hơn ngẫu nhiên bao nhiêu lần (> 1 mới có ý nghĩa).'],
      ['Sao chỉ xét cặp 2 mã?', 'max_len = 2 đủ cho gợi ý mua kèm; tập 3 mã có support rất thấp, ít giá trị.'],
    ],
  },
  {
    id: 'anomaly', icon: '🚨', name: 'Phát hiện ngày bất thường', where: 'mining.py · detect_anomalies()', page: 'mining',
    idea: 'So mỗi ngày với trung vị 28 ngày giao dịch trước đó; gấp ≥ 3 lần hoặc ≤ 1/3 thì gắn cờ. Cấp mã dùng hàng rào Tukey Q3 + 1,5 × IQR.',
    remember: 'So với chính quá khứ của mình: ×3 hoặc ÷3',
    steps: [
      ['Tổng theo ngày', 'Tổng số lượng, doanh thu, số hóa đơn mỗi ngày.'],
      ['Mốc so sánh', 'Trung vị 28 ngày có giao dịch trước đó; shift(1) để không dùng chính ngày đang xét.'],
      ['Gắn cờ', 'Tỷ lệ = giá trị / trung vị; ≥ 3 hoặc ≤ 0,33 → bất thường.'],
      ['Cấp sản phẩm', 'Q1, Q3 của tối đa 90 lần bán trước (cần ≥ 12); lượng bán > Q3 + 1,5 × (Q3 − Q1) → cờ.'],
    ],
    code: [
      { file: 'mining.py', find: '        transactions.groupby("Date")', n: 8, marks: [{ from: 'groupby("Date")', to: 'InvoiceCount=', step: 1 }] },
      { file: 'mining.py', find: '    daily["QuantityRollingMedian28"] = (', n: 14, marks: [
        { from: 'QuantityRollingMedian28', to: 'RevenueRollingMedian28', step: 2 }, { from: 'ratio =', to: 'fillna(False)', step: 3 }] },
      { file: 'mining.py', find: '    def _robust_positive_flags', n: 9, marks: [{ from: 'positive =', to: 'flags = ', step: 4 }] },
    ],
    example: <Calc>Ngày 27/09/2010: 123.421 đơn vị / trung vị 14.522 = <b>8,50 ≥ 3</b> → cờ.<br />Truy vết: hóa đơn sỉ 524174 (khách 13687) có <b>87.167</b> đơn vị, chiếm 70,6% lượng cả ngày.<br />Tổng cộng: 27 ngày cờ số lượng, 27 ngày cờ doanh thu; 41.026 / 529.456 ngày bán của các mã (7,75%).<br /><i>Trước khi lọc đơn hủy, ngày 09/12/2011 cũng bị cờ vì đơn 80.995 cái — đơn này bị hủy sau 12 phút, nay đã loại ở bước làm sạch. Cờ bất thường đã giúp phát hiện lỗi dữ liệu này.</i></Calc>,
    qa: [
      ['Sao dùng trung vị mà không dùng trung bình?', 'Trung bình bị kéo lệch bởi chính các ngày đột biến; trung vị gần như không đổi.'],
      ['Gắn cờ xong có xóa dữ liệu không?', 'Không. Cờ nghĩa là “cần xem lại”; dữ liệu được giữ nguyên.'],
    ],
  },
  {
    id: 'twostage', icon: '🔮', name: 'TwoStageDemand — mô hình hai tầng', where: 'modeling.py · train_two_stage(), score_two_stage()', page: 'forecast',
    idea: 'Tầng 1 đoán “ngày mai có bán không” (xác suất P); tầng 2 đoán “nếu bán thì bao nhiêu” (Q). Dự báo = Q nếu P ≥ 0,80, ngược lại 0.',
    remember: 'Có bán không? → Bán bao nhiêu? → Qua ngưỡng mới tính',
    steps: [
      ['Tầng 1: phân loại', 'HistGradientBoostingClassifier học nhãn “lượng bán > 0” trên mẫu 250.000 dòng train.'],
      ['Tầng 2: hồi quy', 'HistGradientBoostingRegressor (sai số tuyệt đối) chỉ học trên các dòng có bán.'],
      ['Tính P và Q', 'Cho mọi dòng validation: P = xác suất có bán, Q = lượng nếu bán.'],
      ['Dò ngưỡng', 'Thử 0,10 → 0,90; giữ ngưỡng có MAE validation thấp nhất → 0,80.'],
      ['Chấm test', 'ŷ = (P ≥ 0,80) × Q trên tập test — chỉ một lần.'],
    ],
    code: [
      { file: 'modeling.py', find: '    hurdle_classifier = make_pipeline(', n: 23, marks: [
        { from: 'hurdle_classifier = make_pipeline', to: 'max_iter=180', step: 1 }, { from: 'hurdle_classifier.fit', step: 1 },
        { from: 'hurdle_regressor = make_pipeline', to: 'random_state=42,', step: 2 }, { from: 'positive_train =', to: 'hurdle_regressor.fit', step: 2 }] },
      { file: 'modeling.py', find: '    sale_probability = classifier.predict_proba', n: 18, marks: [
        { from: 'sale_probability =', to: 'positive_quantity =', step: 3 }, { from: 'for threshold in', to: 'best_threshold =', step: 4 }] },
      { file: 'modeling.py', find: '    if best == "TwoStageDemand":', n: 4, marks: [{ from: 'if best', to: 'regressor.predict', step: 5 }] },
    ],
    example: <Calc>Mã 22423, ngày 08/12/2011: P = <b>98,54%</b> ≥ 0,80 → ŷ = Q = <b>44,42</b>; thực tế 31.<br />Validation MAE: hai tầng 2,87 · HistGB một tầng 3,05 · LinearRegression 5,54 · XGBoost 5,70 · RandomForest 6,03.<br />Test WAPE: <b>0,9045</b> &lt; “luôn đoán 0” 1,0 &lt; Lag-1 1,454.</Calc>,
    qa: [
      ['Sao không dùng một mô hình hồi quy?', '82–85% ô bằng 0: một mô hình phải học cùng lúc “có bán không” và “bao nhiêu” nên bị kéo về 0. Tách tầng giảm MAE từ 3,05 xuống 2,87.'],
      ['Sao ngưỡng cao tới 0,80?', 'Vì chọn theo MAE: dữ liệu nhiều 0 thì đoán 0 nhiều cho MAE thấp. Hệ quả: tổng dự báo chỉ ~25% thực tế (dự báo thấp).'],
    ],
  },
  {
    id: 'metrics', icon: '📏', name: 'Thang đo: MAE, RMSE, WAPE, R²', where: 'modeling.py · metrics()', page: 'forecast',
    idea: 'WAPE = tổng sai số tuyệt đối / tổng lượng bán thật: bao nhiêu phần trăm lượng bán bị đoán sai.',
    remember: 'WAPE < 1 mới hơn “đoán toàn 0”',
    steps: [
      ['MAE', 'Trung bình |thực − dự báo| — sai bao nhiêu đơn vị mỗi dòng.'],
      ['RMSE', 'Căn của trung bình bình phương sai số — phạt nặng lỗi lớn.'],
      ['WAPE', 'Σ|thực − dự báo| / Σ thực. Đoán toàn 0 thì WAPE = 1.'],
      ['R²', '1 − SS_res / SS_tot — phần biến động giải thích được.'],
    ],
    code: [{ file: 'modeling.py', find: 'def metrics(actual, pred):', n: 13, marks: [
      { from: '"MAE"', step: 1 }, { from: '"RMSE"', step: 2 }, { from: 'denom =', step: 3 }, { from: '"WAPE"', step: 3 }, { from: '"R2"', step: 4 }] }],
    example: <Calc>Thực tế y = [0, 0, 5, 10], dự báo ŷ = [0, 2, 3, 10] → |sai số| = [0, 2, 2, 0]<br />MAE = 4 / 4 = <b>1</b> · WAPE = 4 / 15 = <b>0,267</b><br />Đoán toàn 0: Σ|sai số| = 15 → WAPE = 15 / 15 = <b>1</b>.</Calc>,
    qa: [
      ['Sao không dùng MAPE?', 'MAPE chia cho từng giá trị thực; 85% ô bằng 0 → chia cho 0.'],
      ['Sao R² chỉ 0,10?', 'R² dùng bình phương nên bị vài đơn đột biến rất lớn chi phối; WAPE phản ánh đúng hơn với dữ liệu thưa.'],
    ],
  },
  {
    id: 'croston', icon: '📦', name: 'Croston — nhu cầu gián đoạn', where: 'intermittent_models.py · croston_forecast()', page: 'extensions',
    idea: 'Tách chuỗi thưa thành hai phần: lượng mỗi lần bán z và khoảng cách giữa hai lần bán p; dự báo mỗi ngày = z / p, chỉ cập nhật khi có bán.',
    remember: 'Bán bao nhiêu ÷ bao lâu bán một lần',
    steps: [
      ['Khởi tạo', 'Ở lần bán đầu tiên: z = lượng bán, p = vị trí ngày đó + 1.'],
      ['Dự báo', 'Mỗi ngày dự báo q = z / p; giữ nguyên qua các ngày không bán.'],
      ['Cập nhật khi có bán', 'z ← α·y + (1−α)·z; p ← α·(khoảng cách) + (1−α)·p.'],
      ['Chọn α', 'Thử nhiều α trên validation, giữ α có WAPE thấp nhất (α = 0,05).'],
    ],
    code: [{ file: 'intermittent_models.py', find: '    first_nz = nz_indices[0]', n: 15, marks: [
      { from: 'first_nz =', to: 'q = z / p', step: 1 }, { from: 'forecast[t] = q', step: 2 }, { from: 'if y_t > 0', to: 't_prev = t', step: 3 }] }],
    example: <Calc>Ví dụ tay, α = 0,5, chuỗi y = [0, 3, 0, 0, 6, 0]:<br />Lần bán đầu (ngày 2): z = 3, p = 2 → q = <b>1,5</b>; ngày 3, 4, 5 dự báo 1,5.<br />Ngày 5 bán 6: z = 0,5·6 + 0,5·3 = 4,5; p = 0,5·3 + 0,5·2 = 2,5 → q = <b>1,8</b>.</Calc>,
    qa: [
      ['Sao WAPE test 1,54 (thua đoán 0)?', 'Sau lần bán đầu, Croston luôn dự báo số dương; mọi ngày bán 0 (82% test) đều bị tính là sai.'],
    ],
  },
  {
    id: 'tsb', icon: '📉', name: 'TSB — xác suất có bán', where: 'intermittent_models.py · tsb_forecast()', page: 'extensions',
    idea: 'Thay khoảng cách p bằng xác suất có bán p và cập nhật mỗi ngày (cả ngày không bán), nên mã lâu không bán thì dự báo giảm dần về 0.',
    remember: 'Croston chỉ cập nhật khi bán · TSB cập nhật mỗi ngày',
    steps: [
      ['Khởi tạo', 'z = lượng lần bán đầu; p = 1 / (vị trí lần bán đầu + 1).'],
      ['Dự báo', 'Mỗi ngày dự báo p × z.'],
      ['Ngày có bán', 'p ← β + (1−β)·p (tăng); z ← α·y + (1−α)·z.'],
      ['Ngày không bán', 'p ← (1−β)·p (giảm dần).'],
    ],
    code: [{ file: 'intermittent_models.py', find: '    p = 1.0 / float(first_nz + 1)', n: 10, marks: [
      { from: 'p = 1.0 /', step: 1 }, { from: 'forecast[t] = p * z', step: 2 }, { from: 'if y_t > 0', to: 'z = alpha * y_t', step: 3 },
      { from: 'else:', to: 'p = (1.0 - beta) * p', step: 4 }] }],
    example: <Calc>Cùng chuỗi y = [0, 3, 0, 0, 6, 0], α = β = 0,5:<br />Ngày 3 dự báo 1,5 → 0,75 → 0,375 (giảm dần qua ngày không bán; Croston giữ 1,5).<br />Ngày 5 bán 6: p = 0,5625, z = 4,5 → ngày 6 dự báo <b>2,53</b>.<br />Dự án chọn α = 0,2, β = 0,4 trên validation; WAPE test 1,26.</Calc>,
    qa: [
      ['TSB tốt hơn Croston vì sao?', 'Dự báo giảm dần khi mã lâu không bán, ít sai ở các ngày 0. Nhưng vẫn thua “luôn đoán 0”, nên chỉ dùng làm phương án so sánh ở bước tồn kho.'],
    ],
  },
  {
    id: 'newsvendor', icon: '💰', name: 'Chi phí tồn kho (Newsvendor)', where: 'inventory_cost.py · calculate_inventory_cost(), select_stock_policy()', page: 'extensions',
    idea: 'Đổi dự báo thành lượng hàng chuẩn bị; chi phí = Cu × hàng thiếu + Co × hàng thừa. Mức chuẩn bị tối ưu là phân vị τ = Cu / (Cu + Co).',
    remember: 'Thiếu càng đắt → càng nên chuẩn bị dư: τ = Cu / (Cu + Co)',
    steps: [
      ['Thiếu và thừa', 'e = thực − chuẩn bị; thiếu = max(0, e), thừa = max(0, −e).'],
      ['Chi phí', 'Tổng = Cu·Σ thiếu + Co·Σ thừa (Cu, Co là giả định theo kịch bản).'],
      ['Hurdle-Newsvendor', 'Chuẩn bị = (P ≥ ngưỡng) × phân vị lượng bán (0,5 / 0,75 / 0,9) × hệ số.'],
      ['Chọn chính sách', 'Thử mọi tổ hợp phân vị × ngưỡng × hệ số; giữ tổ hợp chi phí validation thấp nhất, rồi áp lên test.'],
    ],
    code: [
      { file: 'inventory_cost.py', find: '    err = y_true - y_pred', n: 7, marks: [
        { from: 'err =', to: 'overage_qty', step: 1 }, { from: 'total_underage_cost', to: 'total_cost =', step: 2 }] },
      { file: 'inventory_cost.py', find: '    for quantile, (validation_quantity, test_quantity)', n: 16, marks: [
        { from: 'for quantile', to: 'stock =', step: 3 }, { from: 'shortage =', to: 'best_test_pred', step: 4 }] },
    ],
    example: <Calc>Kịch bản bán lẻ Cu = 3, Co = 1 → τ = 3 / 4 = <b>0,75</b>.<br />Chuẩn bị 10, bán 14 → thiếu 4 → chi phí 12 · bán 7 → thừa 3 → chi phí 3.<br />Trên test: Hurdle-Newsvendor <b>7.533.849</b> so với Lag-1 9.680.793 → rẻ hơn <b>22,18%</b>.</Calc>,
    qa: [
      ['Sao Quantile 0,75 có fill rate ≈ 0?', '~82% ngày bán 0 → phân vị 75% của lượng bán gần như luôn bằng 0 → không chuẩn bị hàng. Vì vậy cần tách “có bán” và “bao nhiêu”.'],
      ['Chi phí có phải tiền thật không?', 'Không. Cu, Co là giả định để so sánh tương đối giữa các phương án.'],
    ],
  },
]

export const ALGO = Object.fromEntries(ALGOS.map((a) => [a.id, a]))
