import { useState } from 'react'
import { Bar, BarChart, CartesianGrid, Cell, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'
import { Card, DateInput, Kpi, Note, ProductPicker, StepHeader, Table, WithApi } from '../ui.jsx'
import { COLORS, num, shortDate, vn } from '../lib.js'

const ROLE_COLOR = { past: COLORS.blue, target: COLORS.orange, outside: COLORS.light }
const SPLIT_COLOR = { train: COLORS.blue, val: COLORS.orange, test: COLORS.green }
const SPLIT_LABEL = { train: 'Train — học', val: 'Validation — chọn mô hình', test: 'Test — chấm điểm cuối' }

export default function Features() {
  const [code, setCode] = useState('85123A')
  const [date, setDate] = useState('2011-05-11')
  return (
    <>
      <StepHeader n="3" title="Tạo đặc trưng & chia tập" script="feature_engineering.py"
        purpose={<>Biến chuỗi lượng bán thành bảng <b>X (điều đã biết đến hôm qua) → y (lượng bán hôm nay)</b>, rồi chia theo thời gian.</>}
        inputs={['product_daily_demand.parquet']}
        outputs={['train.parquet', 'val.parquet', 'test.parquet', 'feature_engineering_report.json']}
        algos={['features', 'split']} />
      <WithApi path="/api/features">
        {(d) => {
          const days = Object.fromEntries(Object.entries(d.split).map(([k, v]) =>
            [k, (new Date(v.date_range[1]) - new Date(v.date_range[0])) / 864e5 + 1]))
          return (
            <>
              <h2>Chia tập theo thời gian (không xáo trộn)</h2>
              <div className="timeline">
                {['train', 'val', 'test'].map((k) => (
                  <div key={k} style={{ flex: days[k], background: SPLIT_COLOR[k] }}>{SPLIT_LABEL[k]}</div>
                ))}
              </div>
              <div className="tl-dates"><span>01/12/2009</span><span>01/12/2010</span><span>01/03/2011</span><span>09/12/2011</span></div>
              <div className="kpis">
                <Kpi label="Mã được giữ" value={vn(d.filter.products_after)} sub={`bỏ ${vn(d.filter.products_removed)} mã có < ${d.min_active_days} ngày bán trong train`} />
                <Kpi tone="blue" label="Train" value={vn(d.split.train.rows)} sub="dòng · để học" />
                <Kpi tone="orange" label="Validation" value={vn(d.split.val.rows)} sub="dòng · chọn mô hình, ngưỡng" />
                <Kpi tone="green" label="Test" value={vn(d.split.test.rows)} sub="dòng · chỉ chấm điểm cuối" />
              </div>
            </>
          )
        }}
      </WithApi>

      <h2>Soi một dòng: đặc trưng ngày t được tính thế nào?</h2>
      <p className="muted">Chọn mã và ngày t. Cột <b style={{ color: COLORS.orange }}>cam</b> = ngày t (đáp án cần đoán, <b>không được dùng</b>); cột <b style={{ color: COLORS.blue }}>xanh</b> = 28 ngày quá khứ mà đặc trưng được phép nhìn.</p>
      <div className="row">
        <ProductPicker value={code} onChange={setCode} />
        <DateInput label="Ngày t" value={date} onChange={setDate} min="2010-01-05" max="2011-12-09" />
      </div>
      <WithApi path={`/api/features/row?code=${encodeURIComponent(code)}&date=${date}`}>
        {(r) => {
          const checks = r.table.filter((x) => x.match !== null)
          const allOk = checks.every((x) => x.match)
          return (
            <>
              <Card className="mt">
                <ResponsiveContainer width="100%" height={240}>
                  <BarChart data={r.window} margin={{ left: 10, right: 10, top: 10 }}>
                    <CartesianGrid vertical={false} stroke="#eef1f5" />
                    <XAxis dataKey="Date" tickFormatter={shortDate} minTickGap={20} />
                    <YAxis tickFormatter={(v) => vn(v)} />
                    <Tooltip labelFormatter={shortDate} formatter={(v) => vn(v)} />
                    <Bar dataKey="DailyDemand" name="Lượng bán">
                      {r.window.map((w, i) => <Cell key={i} fill={ROLE_COLOR[w.role]} />)}
                    </Bar>
                  </BarChart>
                </ResponsiveContainer>
              </Card>
              <div className="grid2" style={{ gridTemplateColumns: '3fr 1fr', marginTop: 14 }}>
                <Table rows={r.table} maxHeight={600} columns={[
                  ['feature', 'Đặc trưng', (v) => <code>{v}</code>],
                  ['value', 'Giá trị trong file', (v) => num(v), 'n'],
                  ['manual', 'Tính tay từ quá khứ', (v, row) => (row.match === null ? <span className="muted">lịch biết trước</span> : num(v)), 'n'],
                  ['match', 'Khớp', (v) => (v === null ? '—' : v ? <span className="ok">✓</span> : <span className="bad">✗</span>)],
                  ['help', 'Ý nghĩa']]} />
                <div className="stack" style={{ alignContent: 'start' }}>
                  <Kpi tone="orange" label={`Đáp án y — ngày ${shortDate(date)}`} value={vn(r.target)} sub={`thuộc tập ${r.split}`} />
                  {allOk
                    ? <Note tone="success"><b>{checks.length}/{checks.length}</b> đặc trưng lịch sử tính lại chỉ từ các ngày <b>trước t</b> đều khớp file → không có thông tin của ngày t lọt vào X.</Note>
                    : <Note tone="error">{checks.filter((x) => !x.match).length} đặc trưng không khớp khi tính lại.</Note>}
                  <p className="muted small">“(trống)” = chưa đủ lịch sử (đầu chuỗi hoặc chưa bán lần nào); mô hình điền bằng trung vị.</p>
                </div>
              </div>
            </>
          )
        }}
      </WithApi>
    </>
  )
}
