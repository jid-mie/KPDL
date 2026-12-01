import { useState } from 'react'
import { Bar, BarChart, CartesianGrid, Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'
import { Card, Note, Segmented, StepHeader, WithApi } from '../ui.jsx'
import { COLORS, pct, shortDate, vn } from '../lib.js'

const METRICS = [['Revenue', 'Doanh thu'], ['Quantity', 'Số lượng'], ['Invoices', 'Số hóa đơn']]

export default function Eda() {
  const [gran, setGran] = useState('monthly')
  const [metric, setMetric] = useState('Revenue')
  return (
    <>
      <StepHeader n="2" title="Khám phá dữ liệu (EDA)" script="eda.py"
        purpose={<>Hiểu bức tranh kinh doanh để <b>ra quyết định thiết kế</b>: có mùa vụ không, doanh thu tập trung ở đâu.</>}
        inputs={['transactions_clean.parquet']}
        outputs={['monthly_sales.csv', 'weekly_sales.csv', 'product_summary.csv', 'country_summary.csv', 'eda_report.json']} />
      <WithApi path="/api/eda">
        {(d) => (
          <>
            <div className="row" style={{ justifyContent: 'space-between', alignItems: 'center' }}>
              <h2 style={{ margin: 0 }}>Doanh số theo thời gian</h2>
              <div className="row" style={{ alignItems: 'center' }}>
                <Segmented options={[['monthly', 'Theo tháng'], ['weekly', 'Theo tuần']]} value={gran} onChange={setGran} />
                <Segmented options={METRICS} value={metric} onChange={setMetric} />
              </div>
            </div>
            <Card className="mt">
              <ResponsiveContainer width="100%" height={320}>
                <LineChart data={d[gran]} margin={{ left: 20, right: 20, top: 10 }}>
                  <CartesianGrid stroke="#eef1f5" />
                  <XAxis dataKey="Date" tickFormatter={shortDate} minTickGap={30} />
                  <YAxis tickFormatter={(v) => vn(v)} width={90} />
                  <Tooltip labelFormatter={shortDate} formatter={(v) => vn(v)} />
                  <Line dataKey={metric} name={METRICS.find((m) => m[0] === metric)[1]} stroke={COLORS.blue} strokeWidth={2} dot={gran === 'monthly'} />
                </LineChart>
              </ResponsiveContainer>
            </Card>
            <div className="grid3" style={{ marginTop: 14 }}>
              <Note tone="success" title="Mùa vụ cuối năm lặp lại.">Đỉnh doanh thu {d.peak.period}; hai năm có cùng hình dạng → thêm đặc trưng Month, WeekOfYear, IsHoliday.</Note>
              <Note tone="warn" title="Điểm cuối tụt giả.">Dữ liệu dừng ở 09/12/2011 nên tháng/tuần cuối thiếu ngày — không phải doanh số giảm thật.</Note>
              <Note tone="info" title="Doanh thu tập trung.">10% mã đầu chiếm {pct(d.top10_share)} doanh thu → sai số ở nhóm mã đầu đáng quan tâm hơn.</Note>
            </div>

            <div className="grid2" style={{ marginTop: 18 }}>
              <Card title="15 mã doanh thu cao nhất" sub="Có cả mã phí (M = Manual, DOT, POST) vì bảng này dùng mọi giao dịch sạch; nhánh dự báo đã loại chúng.">
                <ResponsiveContainer width="100%" height={430}>
                  <BarChart data={d.top_products.map((p) => ({ ...p, label: `${p.StockCode} · ${(p.Name || '').slice(0, 24)}` }))} layout="vertical" margin={{ left: 10, right: 20 }}>
                    <XAxis type="number" tickFormatter={(v) => vn(v / 1000) + 'k'} />
                    <YAxis type="category" dataKey="label" width={230} tick={{ fontSize: 12 }} />
                    <Tooltip formatter={(v) => vn(v)} />
                    <Bar dataKey="Revenue" name="Doanh thu" fill={COLORS.blue} radius={[0, 5, 5, 0]} />
                  </BarChart>
                </ResponsiveContainer>
              </Card>
              <Card title="10 quốc gia doanh thu cao nhất" sub="UK chiếm ~85% → gộp mọi quốc gia vào một mô hình và dùng lịch nghỉ lễ của UK.">
                <ResponsiveContainer width="100%" height={430}>
                  <BarChart data={d.countries} layout="vertical" margin={{ left: 10, right: 30 }}>
                    <XAxis type="number" tickFormatter={(v) => pct(v, 0)} />
                    <YAxis type="category" dataKey="Country" width={120} />
                    <Tooltip formatter={(v) => pct(v)} />
                    <Bar dataKey="RevenueShare" name="Tỷ trọng doanh thu" fill={COLORS.green} radius={[0, 5, 5, 0]} />
                  </BarChart>
                </ResponsiveContainer>
              </Card>
            </div>
          </>
        )}
      </WithApi>
    </>
  )
}
