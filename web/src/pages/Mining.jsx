import { useState } from 'react'
import {
  CartesianGrid, ComposedChart, Legend, Line, LineChart, ResponsiveContainer, Scatter, ScatterChart, Tooltip, XAxis, YAxis, ZAxis,
} from 'recharts'
import { Card, Note, Segmented, StepHeader, Table, Tabs, WithApi } from '../ui.jsx'
import { COLORS, shortDate, vn } from '../lib.js'

const CLUSTER_COLORS = [COLORS.grey, COLORS.blue, COLORS.orange]

export default function Mining() {
  const [tab, setTab] = useState('clusters')
  return (
    <>
      <StepHeader n="4" title="Khai phá dữ liệu" script="clustering.py · mining.py"
        purpose={<>Ba kỹ thuật khai phá mô tả: <b>phân cụm</b> sản phẩm, <b>luật kết hợp</b> (hay mua cùng), <b>phát hiện ngày bất thường</b>.</>}
        inputs={['train.parquet', 'transactions_clean.parquet']}
        outputs={['product_clusters.csv', 'clustering_report.json', 'association_rules.csv', 'daily_anomalies.csv', 'anomaly_report.json']}
        algos={['kmeans', 'apriori', 'anomaly']} />
      <Tabs value={tab} onChange={setTab} tabs={[['clusters', '🧩 K-Means phân cụm'], ['rules', '🛒 Apriori — hay mua cùng'], ['anomalies', '🚨 Ngày bất thường']]} />
      {tab === 'clusters' && <Clusters />}
      {tab === 'rules' && <Rules />}
      {tab === 'anomalies' && <Anomalies />}
    </>
  )
}

function Clusters() {
  return (
    <WithApi path="/api/mining/clusters">
      {(d) => (
        <div className="stack">
          <div className="grid2">
            <Card title="Elbow — inertia theo k (càng thấp càng chặt)">
              <ResponsiveContainer width="100%" height={220}>
                <LineChart data={d.k}><CartesianGrid stroke="#eef1f5" /><XAxis dataKey="k" /><YAxis tickFormatter={(v) => vn(v)} />
                  <Tooltip formatter={(v) => vn(v, 1)} /><Line dataKey="inertia" stroke={COLORS.blue} strokeWidth={2} /></LineChart>
              </ResponsiveContainer>
            </Card>
            <Card title="Silhouette theo k (càng cao càng tách biệt)">
              <ResponsiveContainer width="100%" height={220}>
                <LineChart data={d.k}><CartesianGrid stroke="#eef1f5" /><XAxis dataKey="k" /><YAxis domain={['auto', 'auto']} tickFormatter={(v) => vn(v, 2)} />
                  <Tooltip formatter={(v) => vn(v, 4)} /><Line dataKey="silhouette" stroke={COLORS.orange} strokeWidth={2} /></LineChart>
              </ResponsiveContainer>
            </Card>
          </div>
          <Note tone="info">Chọn <b>k = {d.selected_k}</b> (silhouette {vn(d.selected_silhouette, 4)}) để mô tả 3 nhóm dễ diễn giải. k = 2 có silhouette cao hơn nhưng chỉ tách “bán chạy / không”.</Note>
          <Card title={`${vn(d.points.length)} mã hàng theo 2 chỉ số (trục dọc thang log)`} sub="Mỗi chấm là một mã. Đặc trưng tính chỉ trên train và được chuẩn hóa z-score trước khi phân cụm.">
            <ResponsiveContainer width="100%" height={420}>
              <ScatterChart margin={{ left: 10, right: 20, top: 10, bottom: 16 }}>
                <CartesianGrid stroke="#eef1f5" />
                <XAxis type="number" dataKey="ActiveDays" name="Số ngày có bán" label={{ value: 'Số ngày có bán trong train', position: 'insideBottom', offset: -4 }} height={44} />
                <YAxis type="number" dataKey="AvgDailyDemand" name="Bán TB/ngày" scale="log" domain={[0.02, 1000]} allowDataOverflow tickFormatter={(v) => vn(v, v < 1 ? 2 : 0)} />
                <ZAxis range={[18, 18]} />
                <Tooltip cursor={{ strokeDasharray: '3 3' }} formatter={(v) => vn(v, 2)} />
                <Legend verticalAlign="top" />
                {d.profiles.map((p) => (
                  <Scatter key={p.cluster} name={`${p.name} — ${vn(p.count)} mã`} data={d.points.filter((x) => x.ProductCluster === p.cluster)}
                    fill={CLUSTER_COLORS[p.cluster]} fillOpacity={0.55} isAnimationActive={false} />
                ))}
              </ScatterChart>
            </ResponsiveContainer>
          </Card>
          <Table rows={d.profiles} columns={[
            ['name', 'Cụm'], ['count', 'Số mã', (v) => vn(v), 'n'], ['pct', '%', (v) => vn(v, 1), 'n'],
            ['avg_demand', 'Bán TB/ngày', (v) => vn(v, 2), 'n'], ['active_days', 'Số ngày bán TB', (v) => vn(v, 1), 'n'], ['price', 'Giá TB', (v) => vn(v, 2), 'n']]} />
          <p className="muted small">Cụm chỉ dùng để mô tả nhóm hàng, không đưa vào mô hình dự báo.</p>
        </div>
      )}
    </WithApi>
  )
}

function Rules() {
  const [lift, setLift] = useState(10)
  const [conf, setConf] = useState(0.5)
  return (
    <div className="stack">
      <div className="row">
        <div className="slider"><label>Lift tối thiểu: <b>{lift}</b></label>
          <input type="range" min={1} max={100} value={lift} onChange={(e) => setLift(+e.target.value)} /></div>
        <div className="slider"><label>Confidence tối thiểu: <b>{vn(conf, 2)}</b></label>
          <input type="range" min={0.15} max={1} step={0.05} value={conf} onChange={(e) => setConf(+e.target.value)} /></div>
      </div>
      <WithApi path={`/api/mining/rules?min_lift=${lift}&min_conf=${conf}`}>
        {(d) => (
          <>
            <Note tone="info"><b>{vn(d.matched)}</b> / {vn(d.total)} luật thỏa điều kiện (hiện tối đa 150 luật lift cao nhất).</Note>
            <Table rows={d.rules} maxHeight={420} columns={[
              ['A', 'Nếu mua', (v, r) => <><code>{v}</code> {r.A_name}</>],
              ['B', '→ thì hay mua', (v, r) => <><code>{v}</code> {r.B_name}</>],
              ['support', 'Support', (v) => vn(v * 100, 2) + '%', 'n'], ['confidence', 'Confidence', (v) => vn(v * 100, 1) + '%', 'n'],
              ['lift', 'Lift', (v) => vn(v, 1), 'n']]} />
            <Card title="Toàn bộ luật: support vs lift" sub="Support = tỷ lệ hóa đơn chứa cả hai mã · Confidence = P(mua B | mua A) · Lift = confidence / P(B); lift > 1 là mua cùng nhiều hơn ngẫu nhiên.">
              <ResponsiveContainer width="100%" height={280}>
                <ScatterChart margin={{ left: 10, right: 20 }}>
                  <CartesianGrid stroke="#eef1f5" />
                  <XAxis type="number" dataKey="support" name="Support" tickFormatter={(v) => vn(v * 100, 1) + '%'} />
                  <YAxis type="number" dataKey="lift" name="Lift" />
                  <ZAxis range={[10, 10]} />
                  <Tooltip formatter={(v, n) => (n === 'Support' ? vn(v * 100, 2) + '%' : vn(v, 1))} />
                  <Scatter data={d.scatter} fill={COLORS.blue} fillOpacity={0.35} isAnimationActive={false} />
                </ScatterChart>
              </ResponsiveContainer>
            </Card>
          </>
        )}
      </WithApi>
    </div>
  )
}

function Anomalies() {
  const [col, setCol] = useState('TotalQuantity')
  const flag = col === 'TotalQuantity' ? 'QuantityAnomaly' : 'RevenueAnomaly'
  const med = col === 'TotalQuantity' ? 'QuantityRollingMedian28' : 'RevenueRollingMedian28'
  return (
    <WithApi path="/api/mining/anomalies">
      {(d) => {
        const rows = d.days.map((r) => ({ ...r, flagged: r[flag] ? r[col] : null }))
        const flagged = d.days.filter((r) => r[flag]).map((r) => ({ ...r, ratio: r[col] / r[med] })).sort((a, b) => b.ratio - a.ratio)
        return (
          <div className="stack">
            <div className="row" style={{ alignItems: 'center' }}>
              <Segmented options={[['TotalQuantity', 'Tổng số lượng / ngày'], ['TotalRevenue', 'Tổng doanh thu / ngày']]} value={col} onChange={setCol} />
              <span className="muted small">{vn(d.quantity_flags)} ngày bị cờ theo số lượng · {vn(d.revenue_flags)} theo doanh thu</span>
            </div>
            <Card>
              <ResponsiveContainer width="100%" height={340}>
                <ComposedChart data={rows} margin={{ left: 20, right: 20, top: 10 }}>
                  <CartesianGrid stroke="#eef1f5" />
                  <XAxis dataKey="Date" tickFormatter={shortDate} minTickGap={40} />
                  <YAxis tickFormatter={(v) => vn(v)} width={80} />
                  <Tooltip labelFormatter={shortDate} formatter={(v) => vn(v)} />
                  <Legend verticalAlign="top" />
                  <Line dataKey={col} name="Giá trị ngày" stroke={COLORS.grey} dot={false} strokeWidth={1} isAnimationActive={false} />
                  <Line dataKey={med} name="Trung vị 28 ngày giao dịch trước" stroke={COLORS.blue} strokeDasharray="5 4" dot={false} isAnimationActive={false} />
                  <Scatter dataKey="flagged" name="Bị gắn cờ (tỷ lệ ≥ 3 hoặc ≤ 0,33)" fill={COLORS.red} isAnimationActive={false} />
                </ComposedChart>
              </ResponsiveContainer>
            </Card>
            <Table rows={flagged} maxHeight={320} columns={[
              ['Date', 'Ngày', shortDate], [col, 'Giá trị', (v) => vn(v), 'n'], [med, 'Trung vị 28 ngày trước', (v) => vn(v), 'n'],
              ['ratio', 'Tỷ lệ', (v) => vn(v, 2), 'n'], ['InvoiceCount', 'Số hóa đơn', (v) => vn(v), 'n']]} />
            <Note tone="info">Ví dụ 27/09/2010: cao gấp ~8,5 lần bình thường vì <b>hóa đơn sỉ 524174</b> (87.167 đơn vị, 70,6% lượng cả ngày). Cờ nghĩa là “cần xem lại”, dữ liệu không bị tự xóa. Trước đây ngày 09/12/2011 cũng bị cờ vì đơn 80.995 cái — kiểm tra lại thì đơn này bị hủy sau 12 phút, nay đã được loại ở bước làm sạch.</Note>
          </div>
        )
      }}
    </WithApi>
  )
}
