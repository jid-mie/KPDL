import { Kpi, Note, PipelineFlow, WithApi } from '../ui.jsx'
import { vn } from '../lib.js'

export default function Overview() {
  return (
    <WithApi path="/api/overview">
      {(d) => (
        <>
          <div className="hero">
            <h1>Dự báo nhu cầu bán lẻ — Online Retail II</h1>
            <p>
              Từ ~1 triệu dòng hóa đơn của một cửa hàng bán lẻ trực tuyến ở UK (12/2009 – 12/2011), <b>dự báo lượng bán
              ngày mai của từng mã hàng</b>. Kèm theo: khai phá dữ liệu (phân cụm sản phẩm, luật đồng mua, phát hiện ngày
              bất thường) và đánh giá quyết định nhập hàng bằng chi phí tồn kho.
            </p>
          </div>
          {d.kpi && (
            <div className="kpis">
              <Kpi label="Dòng giao dịch gốc" value={vn(d.kpi.source_rows)} />
              <Kpi label="Giao dịch sạch" value={vn(d.kpi.clean_rows)} sub={`loại ${vn(d.kpi.removed)} dòng lỗi`} />
              <Kpi label="Mã hàng được dự báo" value={vn(d.kpi.products)} sub={`${vn(d.kpi.grid_rows)} dòng mã × ngày`} />
              <Kpi tone="blue" label="WAPE test · dự báo ngày" value={vn(d.kpi.daily_wape, 4)} sub={`mốc “luôn đoán 0” = ${vn(d.kpi.zero_wape, 1)}`} />
              <Kpi tone="green" label="WAPE test · dự báo tuần" value={vn(d.kpi.weekly_wape, 4)} sub="gom tuần giảm nhiễu" />
            </div>
          )}

          <h2>Luồng xử lý — 9 bước</h2>
          <p className="muted small">Mỗi hàng: file đọc vào → script → file ghi ra (xanh). Click vào một bước để xem chi tiết. Viền nét đứt = bước chưa có đủ file đầu ra.</p>
          <PipelineFlow steps={d.pipeline} />

          <h2>4 ý chính</h2>
          <div className="grid4">
            <Note title="1 · Hóa đơn → lưới mã × ngày.">Gom giao dịch theo (mã, ngày); ngày không bán điền 0 → ~85% ô bằng 0.</Note>
            <Note title="2 · Chỉ nhìn quá khứ.">Đặc trưng của ngày t chỉ dùng dữ liệu đến t−1 (Lag, trung bình trượt…) để chống rò rỉ.</Note>
            <Note title="3 · Chia theo thời gian.">Train 12/2009–11/2010 · Validation 12/2010–2/2011 · Test 3/2011–12/2011.</Note>
            <Note title="4 · Mô hình hai tầng.">“Có bán không?” × “bán bao nhiêu?”. Chấm bằng WAPE, phải thắng mốc “luôn đoán 0”.</Note>
          </div>
        </>
      )}
    </WithApi>
  )
}
