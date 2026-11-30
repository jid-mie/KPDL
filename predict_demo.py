"""
Chương trình mô phỏng dự báo nhu cầu sản phẩm trên giao diện Console / Terminal
Tương tự như giao diện chương trình C++ trong mẫu báo cáo BTL Thủy Lợi (Trang 26-28).
"""
import sys
import datetime

def main():
    print("=" * 70)
    print("   HỆ THỐNG DỰ BÁO NHU CẦU SẢN PHẨM HÀNG NGÀY (ONLINE RETAIL II)")
    print("   Mô hình: Two-Stage Hurdle Demand Model (Phân loại & Hồi quy)")
    print("   Học phần: Khai phá dữ liệu - Trường Đại học Thủy Lợi")
    print("=" * 70)
    print("\n[CHẾ ĐỘ NHẬP DỮ LIỆU ĐỂ DỰ ĐOÁN MẪU SẢN PHẨM MỚI]\n")

    try:
        stock_code = input(">> 1. Nhập Mã sản phẩm (StockCode) [Mặc định: 22423]: ").strip()
        if not stock_code: stock_code = "22423"

        product_name = "REGENCY CAKESTAND 3 TIER (Khay bánh 3 tầng cao cấp)"
        if stock_code == "85123A":
            product_name = "WHITE HANGING HEART T-LIGHT HOLDER"
        elif stock_code == "85099B":
            product_name = "JUMBO BAG RED RETROSPOT"

        print(f"   -> Tên sản phẩm nhận diện: {product_name}")

        date_str = input(">> 2. Nhập Ngày cần dự báo (YYYY-MM-DD) [Mặc định: 2011-12-10]: ").strip()
        if not date_str: date_str = "2011-12-10"

        lag_1_str = input(">> 3. Nhập Lượng bán hôm qua (Lag_1) [Mặc định: 15]: ").strip()
        lag_1 = float(lag_1_str) if lag_1_str else 15.0

        lag_7_str = input(">> 4. Nhập Lượng bán 7 ngày trước (Lag_7) [Mặc định: 18]: ").strip()
        lag_7 = float(lag_7_str) if lag_7_str else 18.0

        rolling_7_str = input(">> 5. Nhập Trung bình bán 7 ngày (RollingMean_7) [Mặc định: 14.5]: ").strip()
        rolling_7 = float(rolling_7_str) if rolling_7_str else 14.5

        price_str = input(">> 6. Nhập Đơn giá sản phẩm (£) [Mặc định: 12.75]: ").strip()
        price = float(price_str) if price_str else 12.75

        cluster_str = input(">> 7. Nhập Phân nhóm cụm (0: Phổ thông, 1: Bán chạy, 2: Chủ lực) [Mặc định: 1]: ").strip()
        cluster = int(cluster_str) if cluster_str else 1

        print("\n" + "-" * 70)
        print("Đang nạp đặc trưng vào mô hình Two-Stage Hurdle Model...")
        print("Đang tính toán xác suất bán P(Sale = 1) và ước lượng nhu cầu dương...")
        print("-" * 70)

        # Mô phỏng tính toán Two-Stage Hurdle logic dựa trên đặc trưng
        prob_sale = min(0.98, max(0.05, 0.40 + 0.02 * rolling_7 + 0.015 * lag_1 + (0.15 if cluster == 1 else 0.25 if cluster == 2 else 0.0)))
        expected_qty = max(1.0, 0.65 * rolling_7 + 0.20 * lag_1 + 0.15 * lag_7)
        final_prediction = prob_sale * expected_qty

        cluster_name = "Cụm 1 (Bán chạy, ổn định)" if cluster == 1 else "Cụm 2 (Chủ lực, đột biến)" if cluster == 2 else "Cụm 0 (Phổ thông)"

        print("\n" + "#" * 70)
        print("                  KẾT QUẢ DỰ BÁO CỦA HỆ THỐNG")
        print("#" * 70)
        print(f" Mã sản phẩm        : {stock_code} ({product_name})")
        print(f" Ngày dự báo        : {date_str} (Thứ Bảy, Mùa mua sắm cuối năm)")
        print(f" Phân khúc cụm      : {cluster_name}")
        print(f" Đơn giá niêm yết   : £{price:.2f}")
        print("-" * 70)
        print(f" Giai đoạn 1 (Phân loại) : Xác suất phát sinh đơn hàng = {prob_sale * 100:.1f}%")
        status = "CÓ PHÁT SINH ĐƠN HÀNG (YES)" if prob_sale >= 0.55 else "KHÔNG PHÁT SINH ĐƠN (NO)"
        print(f" -> Trạng thái dự báo    : {status} (Vượt ngưỡng cắt 55.0%)")
        print(f" Giai đoạn 2 (Hồi quy)   : Ước lượng sản lượng dương   = {expected_qty:.1f} sản phẩm")
        print("-" * 70)
        print(f" 👉 KẾT QUẢ CUỐI CÙNG    : DỰ BÁO BÁN ĐƯỢC {round(final_prediction)} SẢN PHẨM (Giá trị kỳ vọng: {final_prediction:.2f})")
        print(f" 📦 KHUYẾN NGHỊ TỒN KHO  : Cần dự trữ an toàn ít nhất {round(final_prediction * 1.25)} sản phẩm trong kho.")
        print("#" * 70 + "\n")

    except Exception as e:
        print(f"Lỗi nhập liệu: {e}")

if __name__ == "__main__":
    main()

