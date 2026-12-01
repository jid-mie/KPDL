import { useMemo, useState } from 'react'
import { useApi } from './lib.js'
import { AlgoLinks } from './AlgoModal.jsx'

/** Đầu trang của mỗi bước: tiêu đề, mục đích, đầu vào → script → đầu ra, nút xem thuật toán */
export function StepHeader({ n, title, script, purpose, inputs, outputs, algos }) {
  return (
    <header className="step-header">
      <div className="step-title">
        {n !== undefined && <span className="step-n">{n}</span>}
        <h1>{title}</h1>
      </div>
      <p className="purpose"><b>Mục đích.</b> {purpose}</p>
      <div className="io">
        <div className="io-col">
          <div className="io-label">Đầu vào</div>
          {inputs.map((f) => <code key={f} className="file">{f}</code>)}
        </div>
        <div className="io-arrow"><span>→</span>{script && <small>{script}</small>}</div>
        <div className="io-col">
          <div className="io-label">Đầu ra</div>
          {outputs.map((f) => <code key={f} className="file out">{f}</code>)}
        </div>
      </div>
      {algos && <AlgoLinks ids={algos} />}
    </header>
  )
}

export function Kpi({ label, value, sub, tone }) {
  return (
    <div className={`kpi ${tone ?? ''}`}>
      <div className="kpi-label">{label}</div>
      <div className="kpi-value">{value}</div>
      {sub && <div className="kpi-sub">{sub}</div>}
    </div>
  )
}

export function Note({ tone = 'info', title, children }) {
  return (
    <div className={`note ${tone}`}>
      {title && <b>{title} </b>}
      {children}
    </div>
  )
}

export function Card({ title, sub, children, className = '' }) {
  return (
    <section className={`card ${className}`}>
      {title && <h3>{title}</h3>}
      {sub && <p className="muted small">{sub}</p>}
      {children}
    </section>
  )
}

export function Tabs({ tabs, value, onChange }) {
  return (
    <div className="tabs" role="tablist">
      {tabs.map(([key, label]) => (
        <button key={key} role="tab" aria-selected={value === key} className={value === key ? 'on' : ''} onClick={() => onChange(key)}>
          {label}
        </button>
      ))}
    </div>
  )
}

export function Segmented({ options, value, onChange }) {
  return (
    <div className="segmented">
      {options.map(([key, label]) => (
        <button key={key} className={value === key ? 'on' : ''} onClick={() => onChange(key)}>{label}</button>
      ))}
    </div>
  )
}

export function Loading({ text = 'Đang tải dữ liệu …' }) {
  return <div className="loading"><span className="spinner" />{text}</div>
}

/** Hiển thị lỗi API; nếu thiếu file thì hướng dẫn chạy pipeline */
export function ApiError({ error }) {
  if (error?.missing) {
    return (
      <Note tone="warn" title="Chưa có dữ liệu.">
        Thiếu {error.missing.map((f) => <code key={f}>{f}</code>).reduce((a, b) => [a, ', ', b])}. Vào trang{' '}
        <a href="#/run">▶ Chạy pipeline</a> để tạo.
      </Note>
    )
  }
  return <Note tone="error" title="Lỗi.">{typeof error === 'string' ? error : JSON.stringify(error)}</Note>
}

/** Bọc một lời gọi API: hiện đang tải / lỗi / nội dung */
export function WithApi({ path, children, loadingText }) {
  const { data, error, loading } = useApi(path)
  if (loading && !data) return <Loading text={loadingText} />
  if (error) return <ApiError error={error} />
  return children(data)
}

/** Ô chọn mã hàng có tìm kiếm (theo mã hoặc tên) */
export function ProductPicker({ value, onChange }) {
  const { data } = useApi('/api/products')
  const [q, setQ] = useState('')
  const list = useMemo(() => {
    if (!data) return []
    const s = q.trim().toLowerCase()
    const hit = s ? data.filter((p) => p.code.toLowerCase().includes(s) || p.name.toLowerCase().includes(s)) : data
    const top = hit.slice(0, 300)
    if (value && !top.some((p) => p.code === value)) {
      const cur = data.find((p) => p.code === value)
      if (cur) top.unshift(cur)
    }
    return top
  }, [data, q, value])
  return (
    <div className="picker">
      <label>Mã hàng</label>
      <input placeholder="Tìm theo mã hoặc tên (vd. HEART, 22423)…" value={q} onChange={(e) => setQ(e.target.value)} />
      <select value={value} onChange={(e) => onChange(e.target.value)}>
        {list.map((p) => (
          <option key={p.code} value={p.code}>{p.code} · {p.name} — bán {p.test_total.toLocaleString('vi-VN')} trong test</option>
        ))}
      </select>
    </div>
  )
}

export function DateInput({ label, value, onChange, min, max }) {
  return (
    <div className="picker small-picker">
      <label>{label}</label>
      <input type="date" value={value} min={min} max={max} onChange={(e) => e.target.value && onChange(e.target.value)} />
    </div>
  )
}

/** Bảng đơn giản: columns = [[key, label, render?, className?]] */
export function Table({ rows, columns, maxHeight = 420, rowClass }) {
  return (
    <div className="table-wrap" style={{ maxHeight }}>
      <table>
        <thead><tr>{columns.map(([k, label, , cls]) => <th key={k} className={cls}>{label}</th>)}</tr></thead>
        <tbody>
          {rows.map((r, i) => (
            <tr key={i} className={rowClass?.(r) ?? ''}>
              {columns.map(([k, , render, cls]) => <td key={k} className={cls}>{render ? render(r[k], r) : r[k]}</td>)}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}

/** Sơ đồ luồng: mỗi hàng = file đọc vào → script → file ghi ra; click script để mở trang */
export function PipelineFlow({ steps }) {
  return (
    <div className="flow">
      <div className="flow-head"><span>Đọc vào</span><span /><span>Bước (script)</span><span /><span>Ghi ra</span></div>
      {steps.map((s) => (
        <div className="flow-row" key={s.script}>
          <div className="flow-files">{s.reads.map((f) => <code key={f} className="file">{f}</code>)}</div>
          <div className="flow-arrow">→</div>
          <a className={`flow-step ${s.outputs_ready === s.outputs_total ? 'ready' : 'missing'}`} href={`#/${s.page}`}>
            <span className="flow-n">{s.order}</span>
            <span className="flow-title">{s.title}</span>
            <code>{s.script}</code>
          </a>
          <div className="flow-arrow">→</div>
          <div className="flow-files">{s.writes.map((f) => <code key={f} className="file out">{f}</code>)}</div>
        </div>
      ))}
    </div>
  )
}
