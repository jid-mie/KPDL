import { useEffect, useRef, useState } from 'react'
import { Note, Table, WithApi } from '../ui.jsx'

export default function Run() {
  const [start, setStart] = useState('preprocess.py')
  const [only, setOnly] = useState(false)
  const [st, setSt] = useState(null)
  const [err, setErr] = useState(null)
  const [tick, setTick] = useState(0)
  const logRef = useRef(null)
  const running = st?.running === true

  useEffect(() => {
    let alive = true
    const poll = async () => {
      const s = await fetch('/api/run/status').then((r) => r.json()).catch(() => null)
      if (!alive || !s) return
      setSt(s)
      if (s.running) setTimeout(poll, 1000)
      else setTick((t) => t + 1)
    }
    poll()
    return () => { alive = false }
  }, [running])

  useEffect(() => { if (logRef.current) logRef.current.scrollTop = logRef.current.scrollHeight }, [st?.log?.length])

  const run = async () => {
    setErr(null)
    const r = await fetch('/api/run', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ start, only }) })
    const body = await r.json()
    if (!r.ok) setErr(body.error)
    else setSt({ running: true, current: null, done: [], failed: null, log: [], queue: body.started })
  }

  const stepState = (script) => {
    if (!st?.queue?.includes(script)) return null
    if (st.failed === script) return <span className="badge fail">lỗi</span>
    if (st.done.includes(script)) return <span className="badge ok">xong</span>
    if (st.current === script) return <span className="badge run">đang chạy…</span>
    return <span className="badge wait">chờ</span>
  }

  return (
    <>
      <header className="step-header">
        <div className="step-title"><span className="step-n">▶</span><h1>Chạy pipeline</h1></div>
        <p className="purpose">Chạy lại từng script đúng thứ tự — mỗi bước đọc file do bước trước tạo. Toàn bộ mất khoảng <b>4 phút</b> (đọc file Excel ~40 giây).</p>
      </header>
      <WithApi path={`/api/overview?t=${tick}`}>
        {(d) => (
          <>
            <Table rows={d.pipeline} maxHeight={480} columns={[
              ['order', '#', null, 'n'], ['script', 'Script', (v) => <code>{v}</code>], ['title', 'Bước'],
              ['outputs_ready', 'File đầu ra', (v, r) => `${v}/${r.outputs_total}`, 'n'], ['updated', 'Cập nhật lần cuối', (v) => v ?? '—'],
              ['page', 'Trạng thái lần chạy này', (_, r) => stepState(r.script)]]} />
            <div className="row" style={{ marginTop: 16, alignItems: 'center' }}>
              <div className="picker small-picker" style={{ minWidth: 300 }}>
                <label>Chạy từ bước</label>
                <select value={start} onChange={(e) => setStart(e.target.value)}>
                  {d.pipeline.map((p) => <option key={p.script} value={p.script}>{p.order} · {p.script}</option>)}
                </select>
              </div>
              <label style={{ display: 'flex', gap: 8, alignItems: 'center' }}>
                <input type="checkbox" checked={only} onChange={(e) => setOnly(e.target.checked)} /> Chỉ chạy bước này
              </label>
              <button className="btn" disabled={st?.running} onClick={run}>{st?.running ? 'Đang chạy…' : '▶ Chạy'}</button>
            </div>
          </>
        )}
      </WithApi>
      {err && <div style={{ marginTop: 12 }}><Note tone="error">{String(err)}</Note></div>}
      {st && st.queue && !st.running && (
        <div style={{ marginTop: 12 }}>
          {st.failed
            ? <Note tone="error">{st.failed} bị lỗi — xem log bên dưới.</Note>
            : <Note tone="success">Xong {st.done.length} bước. Dữ liệu ở các trang đã được làm mới.</Note>}
        </div>
      )}
      {st?.log?.length > 0 && <pre className="log" ref={logRef}>{st.log.join('\n')}</pre>}
    </>
  )
}
