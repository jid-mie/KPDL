# Checklist sau lần chạy lại

Chi tiết và kết quả từng nhánh nằm trong [báo cáo review](REVIEW_REPORT.md).

| Điều kiện | Trạng thái | Bằng chứng từ lần chạy 26/11/2026 |
|---|---|---|
| Hai sheet, chuẩn hóa và làm sạch | Đạt | 1.067.371 dòng nguồn, 1.007.913 dòng sạch |
| Tách hàng hóa khỏi phí và các mã ngoại lệ | Đạt theo quy tắc đã kiểm tra | 1.003.246 dòng hàng hóa, ngoại lệ ghi trong JSON tiền xử lý |
| Bảng sản phẩm/ngày | Đạt | 3.488.819 dòng, khóa duy nhất |
| Chia thời gian và đồng bộ schema | Đạt | 1.192.820 / 294.120 / 928.112 dòng, 3.268 mã |
| Đặc trưng theo thời điểm | Đạt chống nhìn trước, có điều chỉnh đề cương | 19 đặc trưng ngày. Nhãn cụm và thống kê toàn kỳ chỉ dùng để mô tả |
| EDA và ba kỹ thuật khai phá | Đạt phần cốt lõi | K-Means, 5.187 luật Apriori, 30/29 cờ tổng hợp |
| Dự báo ngày | Đạt thực nghiệm | TwoStageDemand, WAPE test 0,9005, mốc luôn dự báo 0 là 1,0000 |
| Dự báo tuần | Đạt thực nghiệm | Tuần đủ ngày trước khi tạo lag. TwoStageWeekly, WAPE test 0,6387 |
| So sánh gián đoạn và mô phỏng chi phí | Đã chạy lại | TSB WAPE 1,2579, ghép dự báo theo khóa, chi phí theo giả định |
| Dự báo phục vụ vận hành tồn kho thực tế | Chưa xác nhận | Kiểm định hiện tại dùng một lần chia thời gian và thiếu dữ liệu tồn kho, chi phí thực |
| Báo cáo và vấn đáp | Đã cập nhật | [Cẩm nang vấn đáp](HUONG_DAN_VAN_DAP.md) và các JSON trong `reports/` |
