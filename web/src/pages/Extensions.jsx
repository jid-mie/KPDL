import { useState } from 'react'
import { Bar, BarChart, Cell, ReferenceLine, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'
import { Card, Note, StepHeader, Tabs, WithApi } from '../ui.jsx'
import { COLORS, vn } from '../lib.js'

function HBar({ data, dataKey, nameKey, highlight, color = COLORS.blue, refX, height = 280, fmt = (v) => vn(v, 4), domain }) {
  return (
    <ResponsiveContainer width="100%" height={height}>
      <BarChart data={data} layout="vertical" margin={{ left: 20, right: 60 }}>
        <XAxis type="number" tickFormatter={(v) => (Math.abs(v) >= 100 ? vn(v) : vn(v, 1))} domain={domain ?? [0, 'auto']} />
        <YAxis type="category" dataKey={nameKey} width={240} />
        <Tooltip formatter={fmt} />
        <Bar dataKey={dataKey} radius={[0, 5, 5, 0]} label={{ position: 'right', formatter: fmt }}>
          {data.map((r) => <Cell key={r[nameKey]} fill={highlight(r) ? color : COLORS.grey} />)}
        </Bar>
        {refX !== undefined && <ReferenceLine x={refX} stroke={COLORS.orange} strokeDasharray="5 4" label={{ value: '“luôn đoán 0”', fill: COLORS.orange, position: 'top' }} />}
      </BarChart>
    </ResponsiveContainer>
  )
}

export default function Extensions() {
  const [tab, setTab] = useState('inventory')
  const [scen, setScen] = useState(null)
  return (
    <>
      <StepHeader n="6" title="Mở rộng: dự báo tuần · nhu cầu gián đoạn · chi phí tồn kho"
        script="weekly_forecasting.py · intermittent_models.py · inventory_cost.py"
        purpose={<>Kiểm tra cách tiếp cận khác có tốt hơn không, và <b>đổi dự báo thành quyết định nhập hàng</b>.</>}
        inputs={['product_daily_demand.parquet', 'train / val / test', 'test_predictions.parquet']}
        outputs={['weekly_modeling_report.json', 'intermittent_models_report.json', 'inventory_cost_report.json']}
        algos={['newsvendor', 'croston', 'tsb']} />
      <Tabs value={tab} onChange={setTab} tabs={[['inventory', '💰 Chi phí tồn kho'], ['weekly', '📅 Dự báo tuần'], ['intermittent', '🧮 Croston / TSB']]} />
      <WithApi path="/api/extensions">
        {(d) => {
          if (tab === 'weekly') {
            const rows = [...d.weekly.models].sort((a, b) => a.wape - b.wape)
            return (
              <div className="stack">
                <Card title="WAPE test của các phương án dự báo theo tuần">
                  <HBar data={rows} dataKey="wape" nameKey="model" highlight={(r) => r.model === d.weekly.best} height={340} />
                </Card>
                <Note tone="info">Gom 7 ngày thành tuần giảm nhiễu: <b>{d.weekly.best}</b> đạt WAPE {vn(rows.find((r) => r.model === d.weekly.best).wape, 4)}, tốt hơn trung bình 8 tuần và Lag-1W → hợp cho kế hoạch nhập hàng hằng tuần. (Không so trực tiếp với WAPE ngày vì khác đơn vị thời gian.)</Note>
              </div>
            )
          }
          if (tab === 'intermittent') {
            const rows = [...d.intermittent].sort((a, b) => a.wape - b.wape)
            return (
              <div className="stack">
                <Card title="WAPE test — mô hình chuyên cho nhu cầu gián đoạn">
                  <HBar data={rows} dataKey="wape" nameKey="model" highlight={(r) => r.model === 'TwoStageDemand'} refX={1} />
                </Card>
                <Note tone="info">Croston và TSB đều <b>thua mốc “luôn đoán 0”</b> (vạch cam) → giữ TwoStageDemand làm mô hình chính; TSB được dùng làm phương án so sánh ở bước tồn kho.</Note>
              </div>
            )
          }
          const names = Object.keys(d.inventory)
          const name = scen ?? names[1] ?? names[0]
          const s = d.inventory[name]
          const byCost = [...s.methods].sort((a, b) => a.cost - b.cost)
          const byFill = [...s.methods].sort((a, b) => b.fill_rate - a.fill_rate)
          return (
            <div className="stack">
              <div className="picker" style={{ maxWidth: 560 }}>
                <label>Kịch bản chi phí (Cu = phạt thiếu 1 đơn vị, Co = phạt thừa 1 đơn vị)</label>
                <select value={name} onChange={(e) => setScen(e.target.value)}>
                  {names.map((n) => <option key={n} value={n}>{n}</option>)}
                </select>
              </div>
              <div className="grid2">
                <Card title="Tổng chi phí thiếu + thừa trên test (càng thấp càng tốt)">
                  <HBar data={byCost} dataKey="cost" nameKey="method" highlight={(r) => r.method === s.best} color={COLORS.green} fmt={(v) => vn(v)} />
                </Card>
                <Card title="Fill rate — % lượng cầu được đáp ứng">
                  <HBar data={byFill} dataKey="fill_rate" nameKey="method" highlight={(r) => r.method === s.best} color={COLORS.green} fmt={(v) => vn(v, 1) + '%'} domain={[0, 100]} />
                </Card>
              </div>
              <Note tone="success">Kịch bản này, rẻ nhất là <b>{s.best}</b>. Phân vị tối ưu newsvendor = Cu / (Cu + Co) = {vn(s.cu)} / {vn(s.cu + s.co)} = <b>{vn(s.cu / (s.cu + s.co), 2)}</b> — thiếu hàng càng đắt thì càng nên chuẩn bị dư.</Note>
              <p className="muted small">Chi phí Cu, Co là giả định để so sánh tương đối giữa các phương án, không phải tiền thật.</p>
            </div>
          )
        }}
      </WithApi>
    </>
  )
}
