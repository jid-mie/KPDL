import { useState } from 'react'
import {
  Bar, BarChart, CartesianGrid, Cell, Legend, Line, LineChart, ReferenceLine, ResponsiveContainer, Tooltip, XAxis, YAxis,
} from 'recharts'
import { Card, DateInput, Kpi, Loading, Note, ProductPicker, StepHeader, Table, Tabs, WithApi, ApiError } from '../ui.jsx'
import { COLORS, num, pct, shortDate, useApi, vn } from '../lib.js'

export default function Forecast() {
  const [tab, setTab] = useState('live')
  return (
    <>
      <StepHeader n="5" title="Dự báo lượng bán ngày (bài toán chính)" script="modeling.py"
        purpose={<>So 5 mô hình trên validation, chọn <b>TwoStageDemand</b>, chấm một lần trên test.</>}
        inputs={['train.parquet', 'val.parquet', 'test.parquet']}
        outputs={['test_predictions.parquet', 'modeling_report.json']}
        algos={['twostage', 'metrics']} />
      <Tabs value={tab} onChange={setTab} tabs={[['live', '🔮 Dự báo trực tiếp một mã'], ['select', '🏁 So sánh & chọn mô hình'], ['all', '📈 Toàn bộ tập test']]} />
      {tab === 'live' && <Live />}
      {tab !== 'live' && (
        <WithApi path="/api/forecast/summary">
          {(d) => (tab === 'select' ? <Selection d={d} /> : <AllTest d={d} />)}
        </WithApi>
      )}
    </>
  )
}

function Live() {
  const [code, setCode] = useState('85123A')
  const [date, setDate] = useState('2011-11-15')
  const { data: d, error, loading } = useApi(`/api/forecast/predict?code=${encodeURIComponent(code)}&date=${date}`)
  return (
    <>
      <p className="muted">Chọn một mã và một ngày trong giai đoạn test. Server dùng <b>đúng mô hình của modeling.py</b> (huấn luyện lại cùng mẫu, cùng seed) và đi qua từng tầng để ra dự báo.</p>
      <div className="row">
        <ProductPicker value={code} onChange={setCode} />
        <DateInput label="Ngày cần dự báo" value={date} onChange={setDate} min="2011-03-01" max="2011-12-09" />
      </div>
      {loading && !d && <Loading text="Đang dự báo (lần đầu server có thể đang huấn luyện mô hình, ~20 giây) …" />}
      {error && <ApiError error={error} />}
      {d && (
        <>
          <div className="stages">
            <Kpi tone="blue" label="Tầng 1 · Xác suất có bán" value={pct(d.p_sale)} sub="HistGradientBoostingClassifier" />
            <div className="stage-arrow">→</div>
            <Kpi tone="blue" label="Tầng 2 · Nếu bán thì bao nhiêu" value={vn(d.quantity, 2)} sub="HistGradientBoostingRegressor" />
            <div className="stage-arrow">→</div>
            <Kpi tone="orange" label={`Dự báo = P ≥ ${vn(d.threshold, 2)} ? lượng : 0`} value={vn(d.forecast, 2)} sub={d.p_sale >= d.threshold ? 'P vượt ngưỡng → dùng lượng' : 'P dưới ngưỡng → đoán 0'} />
            <div className="stage-arrow">⇄</div>
            <Kpi tone="green" label="Thực tế" value={vn(d.actual)} sub={`sai số tuyệt đối ${vn(Math.abs(d.actual - d.forecast), 2)}`} />
          </div>
          {d.matches_pipeline
            ? <Note tone="success">✓ Khớp với file dự báo của pipeline: <code>test_predictions.parquet</code> = {vn(d.pipeline_value, 4)}.</Note>
            : <Note tone="error">Lệch với file pipeline ({vn(d.pipeline_value, 4)}) — hãy chạy lại modeling.py.</Note>}
          <div className="grid2" style={{ gridTemplateColumns: '2fr 3fr', marginTop: 16 }}>
            <Card title="19 đặc trưng đưa vào mô hình">
              <Table rows={d.features} maxHeight={470} columns={[
                ['feature', 'Đặc trưng', (v) => <code>{v}</code>], ['value', 'Giá trị', (v) => num(v), 'n'], ['help', 'Ý nghĩa']]} />
            </Card>
            <Card title={`Toàn bộ giai đoạn test của ${code}`} sub="Vạch đỏ = ngày đang dự báo.">
              <ResponsiveContainer width="100%" height={470}>
                <LineChart data={d.series} margin={{ left: 10, right: 10, top: 10 }}>
                  <CartesianGrid stroke="#eef1f5" />
                  <XAxis dataKey="Date" tickFormatter={shortDate} minTickGap={40} />
                  <YAxis tickFormatter={(v) => vn(v)} />
                  <Tooltip labelFormatter={shortDate} formatter={(v) => vn(v, 1)} />
                  <Legend verticalAlign="top" />
                  <Line dataKey="DailyDemand" name="Thực tế" stroke={COLORS.blue} dot={false} strokeWidth={1.2} isAnimationActive={false} />
                  <Line dataKey="PredictedDemand" name="Dự báo" stroke={COLORS.orange} dot={false} strokeWidth={1.5} isAnimationActive={false} />
                  <ReferenceLine x={date} stroke={COLORS.red} strokeWidth={2} />
                </LineChart>
              </ResponsiveContainer>
            </Card>
          </div>
        </>
      )}
    </>
  )
}

function Selection({ d }) {
  const tests = [
    { name: d.selected, wape: d.test.model.WAPE },
    { name: 'Luôn đoán 0', wape: d.test.zero.WAPE },
    { name: 'Lag-1 (bán như hôm qua)', wape: d.test.lag1.WAPE },
  ]
  const val = [...d.validation].sort((a, b) => a.mae - b.mae)
  return (
    <div className="stack">
      <div className="grid2">
        <Card title="Bước 1 — chọn mô hình theo MAE validation" sub={`Huấn luyện trên mẫu ${vn(d.train_rows)} dòng train; validation dùng để chọn.`}>
          <ResponsiveContainer width="100%" height={250}>
            <BarChart data={val} layout="vertical" margin={{ left: 20, right: 30 }}>
              <XAxis type="number" tickFormatter={(v) => vn(v, 1)} />
              <YAxis type="category" dataKey="model" width={150} />
              <Tooltip formatter={(v) => vn(v, 4)} />
              <Bar dataKey="mae" name="MAE validation" radius={[0, 5, 5, 0]}>
                {val.map((m) => <Cell key={m.model} fill={m.model === d.selected ? COLORS.blue : COLORS.grey} />)}
              </Bar>
            </BarChart>
          </ResponsiveContainer>
        </Card>
        <Card title={`Bước 2 — dò ngưỡng xác suất “có bán” trên validation → ${vn(d.threshold, 2)}`} sub="Dưới ngưỡng đoán 0, đạt ngưỡng dùng lượng của tầng 2.">
          <ResponsiveContainer width="100%" height={250}>
            <LineChart data={d.threshold_search} margin={{ left: 10, right: 20 }}>
              <CartesianGrid stroke="#eef1f5" />
              <XAxis dataKey="threshold" tickFormatter={(v) => vn(v, 2)} />
              <YAxis domain={['auto', 'auto']} tickFormatter={(v) => vn(v, 2)} />
              <Tooltip formatter={(v) => vn(v, 4)} labelFormatter={(v) => `ngưỡng ${vn(v, 2)}`} />
              <Line dataKey="mae" name="MAE validation" stroke={COLORS.blue} strokeWidth={2} />
              <ReferenceLine x={d.threshold} stroke={COLORS.orange} strokeDasharray="5 4" label={{ value: 'chọn', fill: COLORS.orange, position: 'top' }} />
            </LineChart>
          </ResponsiveContainer>
        </Card>
      </div>
      <Card title="Bước 3 — chấm một lần trên test (WAPE = Σ|sai số| / Σ thực tế, càng thấp càng tốt)">
        <ResponsiveContainer width="100%" height={180}>
          <BarChart data={tests} layout="vertical" margin={{ left: 20, right: 40 }}>
            <XAxis type="number" domain={[0, 'auto']} tickFormatter={(v) => vn(v, 1)} />
            <YAxis type="category" dataKey="name" width={190} />
            <Tooltip formatter={(v) => vn(v, 4)} />
            <Bar dataKey="wape" name="WAPE test" radius={[0, 5, 5, 0]} label={{ position: 'right', formatter: (v) => vn(v, 4) }}>
              {tests.map((t, i) => <Cell key={t.name} fill={i === 0 ? COLORS.blue : COLORS.grey} />)}
            </Bar>
          </BarChart>
        </ResponsiveContainer>
      </Card>
      <Note tone="success">Mô hình giảm sai số tuyệt đối ~{vn((1 - d.test.model.WAPE) * 100, 0)}% so với “luôn đoán 0”. Vì ~82% ngày test bán = 0, đây là mốc khó vượt; Lag-1 còn tệ hơn cả đoán 0.</Note>
    </div>
  )
}

function AllTest({ d }) {
  return (
    <div className="stack">
      <Card title="Tổng lượng bán mọi mã theo ngày — thực tế vs dự báo">
        <ResponsiveContainer width="100%" height={380}>
          <LineChart data={d.daily} margin={{ left: 20, right: 20, top: 10 }}>
            <CartesianGrid stroke="#eef1f5" />
            <XAxis dataKey="Date" tickFormatter={shortDate} minTickGap={40} />
            <YAxis tickFormatter={(v) => vn(v)} width={80} />
            <Tooltip labelFormatter={shortDate} formatter={(v) => vn(v)} />
            <Legend verticalAlign="top" />
            <Line dataKey="DailyDemand" name="Thực tế" stroke={COLORS.blue} dot={false} strokeWidth={1.3} isAnimationActive={false} />
            <Line dataKey="PredictedDemand" name="Dự báo" stroke={COLORS.orange} dot={false} strokeWidth={1.5} isAnimationActive={false} />
          </LineChart>
        </ResponsiveContainer>
      </Card>
      <div className="grid2">
        <Note tone="success" title="Điểm mạnh.">Mô hình bắt đúng <b>nhịp tuần</b> (ngày nghỉ về 0) và <b>mùa vụ</b> cuối năm.</Note>
        <Note tone="warn" title="Điểm yếu.">Tổng dự báo chỉ bằng <b>{pct(d.ratio, 0)}</b> thực tế: ngưỡng {vn(d.threshold, 2)} và việc tối ưu MAE kéo dự báo về 0. Bước tồn kho dùng phương án phân vị/hurdle để bù.</Note>
      </div>
    </div>
  )
}
