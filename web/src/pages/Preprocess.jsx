import { useState } from 'react'
import { Bar, BarChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'
import { Card, DateInput, Note, ProductPicker, StepHeader, Table, WithApi } from '../ui.jsx'
import { COLORS, num, pct, vn } from '../lib.js'

const WEEKDAY = ['CN', 'T2', 'T3', 'T4', 'T5', 'T6', 'T7']

export default function Preprocess() {
  const [code, setCode] = useState('85123A')
  const [start, setStart] = useState('2011-05-02')
  return (
    <>
      <StepHeader n="1" title="Tiền xử lý" script="preprocess.py"
        purpose={<>Làm sạch hóa đơn thô và dựng <b>bảng nhu cầu đều</b>: mỗi mã có đủ mọi ngày, ngày không bán = 0.</>}
        inputs={['online_retail_II.xlsx (2 sheet)']}
        outputs={['transactions_clean.parquet', 'product_daily_demand.parquet', 'preprocessing_report.json']} algos={['clean', 'grid']} />

      <WithApi path="/api/preprocess">
        {(d) => (
          <>
            <h2>Bước làm sạch — mỗi quy tắc loại bao nhiêu dòng</h2>
            <div className="grid2">
              <Card>
                <ResponsiveContainer width="100%" height={260}>
                  <BarChart data={d.steps} layout="vertical" margin={{ left: 40, right: 20 }}>
                    <CartesianGrid horizontal={false} stroke="#eef1f5" />
                    <XAxis type="number" tickFormatter={(v) => vn(v)} />
                    <YAxis type="category" dataKey="step" width={190} tick={{ fontSize: 12.5 }} />
                    <Tooltip formatter={(v) => vn(v)} />
                    <Bar dataKey="removed" name="Bị loại" fill={COLORS.red} radius={[0, 5, 5, 0]} />
                  </BarChart>
                </ResponsiveContainer>
              </Card>
              <div className="stack">
                <Table rows={d.steps} maxHeight={260} columns={[
                  ['step', 'Quy tắc (theo thứ tự)'], ['removed', 'Bị loại', (v) => vn(v), 'n'], ['remaining', 'Còn lại', (v) => vn(v), 'n']]} />
                <Note tone="success">
                  {vn(d.source_rows)} dòng gốc → <b>{vn(d.clean_rows)}</b> giao dịch sạch → <b>{vn(d.grid_rows)}</b> dòng mã × ngày.
                </Note>
              </div>
            </div>

            <h2>Hóa đơn → lưới mã × ngày (ví dụ thật)</h2>
            <p className="muted">Chọn một mã và một tuần: bên trái là các dòng hóa đơn gốc, bên phải là cách chúng được gom thành <b>một dòng mỗi ngày</b>.</p>
            <div className="row">
              <ProductPicker value={code} onChange={setCode} />
              <DateInput label="Tuần bắt đầu từ" value={start} onChange={setStart} min="2009-12-01" max="2011-12-03" />
            </div>
            <WithApi path={`/api/preprocess/week?code=${encodeURIComponent(code)}&start=${start}`}>
              {(w) => (
                <div className="grid2" style={{ marginTop: 14 }}>
                  <Card title={`${w.lines.length} dòng hóa đơn trong tuần`}>
                    <Table rows={w.lines} maxHeight={340} columns={[
                      ['InvoiceNo', 'Hóa đơn'], ['InvoiceDate', 'Thời điểm'], ['Quantity', 'SL', (v) => vn(v), 'n'],
                      ['UnitPrice', 'Giá', (v) => vn(v, 2), 'n'], ['Country', 'Quốc gia']]} />
                  </Card>
                  <Card title="→ 7 dòng trong bảng mã × ngày">
                    <Table rows={w.grid} maxHeight={340} rowClass={(r) => (r.DailyDemand === 0 ? 'flag' : '')} columns={[
                      ['Date', 'Ngày', (v) => `${WEEKDAY[new Date(v).getDay()]} ${v.slice(8, 10)}/${v.slice(5, 7)}`],
                      ['DailyDemand', 'Lượng bán', (v) => vn(v), 'n'], ['InvoiceCount', 'Số hóa đơn', (v) => vn(v), 'n'],
                      ['UnitPrice', 'Giá TB', (v) => num(v), 'n']]} />
                    <p className="muted small">Dòng tô đỏ: không có hóa đơn → lượng bán = 0, <b>giá để trống</b> (không bán thì không có giá). Bước đặc trưng sẽ dùng giá của lần bán gần nhất, lùi 1 ngày.</p>
                  </Card>
                </div>
              )}
            </WithApi>
            <div style={{ marginTop: 16 }}>
              <Note tone="info">Trên toàn bảng, <b>{pct(d.zero_share, 2)}</b> ô mã × ngày có lượng bán = 0 → dữ liệu rất thưa. Đây là lý do dự án dùng mô hình hai tầng và thử thêm Croston/TSB.</Note>
            </div>
          </>
        )}
      </WithApi>
    </>
  )
}
