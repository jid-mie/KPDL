import { createContext, useContext, useEffect, useState } from 'react'
import { ALGO } from './algorithms.jsx'
import { useApi } from './lib.js'

const Ctx = createContext(() => {})
/** open(id) mở popup thuật toán ở bất kỳ đâu trong app */
export const useAlgo = () => useContext(Ctx)

export function AlgoProvider({ children }) {
  const [id, setId] = useState(null)
  useEffect(() => {
    if (!id) return
    const onKey = (e) => e.key === 'Escape' && setId(null)
    document.addEventListener('keydown', onKey)
    document.body.style.overflow = 'hidden'
    return () => { document.removeEventListener('keydown', onKey); document.body.style.overflow = '' }
  }, [id])
  return (
    <Ctx.Provider value={setId}>
      {children}
      {id && ALGO[id] && <AlgoModal algo={ALGO[id]} onClose={() => setId(null)} />}
    </Ctx.Provider>
  )
}

/** Nút mở popup, đặt trên các trang */
export function AlgoLinks({ ids }) {
  const open = useAlgo()
  return (
    <div className="algo-links">
      <span className="muted small">📘 Thuật toán ở bước này:</span>
      {ids.map((id) => (
        <button key={id} className="algo-pill" onClick={() => open(id)}>
          <span>{ALGO[id].icon}</span>{ALGO[id].name}
        </button>
      ))}
    </div>
  )
}

function AlgoModal({ algo, onClose }) {
  const [active, setActive] = useState(null)
  return (
    <div className="modal-backdrop" onClick={onClose}>
      <div className="modal" role="dialog" aria-modal="true" aria-label={algo.name} onClick={(e) => e.stopPropagation()}>
        <header className="modal-head">
          <div className="modal-icon">{algo.icon}</div>
          <div style={{ flex: 1 }}>
            <h2>{algo.name}</h2>
            <code className="muted">{algo.where}</code>
          </div>
          <button className="modal-close" onClick={onClose} aria-label="Đóng">✕</button>
        </header>
        <div className="modal-body">
          <p className="algo-idea">{algo.idea}</p>
          <div className="algo-remember"><b>💡 Nhớ nhanh:</b> {algo.remember}</div>
          <div className="algo-grid">
            <section>
              <h3>Các bước</h3>
              <ol className="algo-steps">
                {algo.steps.map(([title, detail], i) => (
                  <li key={i} className={active === i + 1 ? 'on' : ''}
                    onMouseEnter={() => setActive(i + 1)} onMouseLeave={() => setActive(null)}
                    onClick={() => setActive(active === i + 1 ? null : i + 1)}>
                    <span className="step-badge">{i + 1}</span>
                    <div><b>{title}</b><div className="muted">{detail}</div></div>
                  </li>
                ))}
              </ol>
            </section>
            <section>
              <h3>Code thực thi <span className="muted small">(rê chuột lên một bước để thấy dòng tương ứng)</span></h3>
              {algo.code.map((c, i) => <Snippet key={i} spec={c} active={active} />)}
            </section>
          </div>
          <h3>Ví dụ bằng số liệu thật</h3>
          {algo.example}
          {algo.qa?.length > 0 && (
            <>
              <h3>Câu hỏi vấn đáp hay gặp</h3>
              <div className="algo-qa">
                {algo.qa.map(([q, a], i) => (
                  <details key={i} open={i === 0}><summary>{q}</summary><p>{a}</p></details>
                ))}
              </div>
            </>
          )}
        </div>
      </div>
    </div>
  )
}

/** Gán số bước cho từng dòng code theo marks {from, to?, step} */
function stepOfLines(lines, marks) {
  const out = new Array(lines.length).fill(null)
  for (const m of marks ?? []) {
    const i = lines.findIndex((l) => l.includes(m.from))
    if (i < 0) continue
    let j = i
    if (m.to) {
      const k = lines.findIndex((l, idx) => idx >= i && l.includes(m.to))
      j = k < 0 ? i : k
    }
    for (let x = i; x <= j; x++) out[x] = m.step
  }
  return out
}

function Snippet({ spec, active }) {
  const q = `/api/snippet?file=${encodeURIComponent(spec.file)}&find=${encodeURIComponent(spec.find)}&n=${spec.n}`
  const { data, error } = useApi(q)
  if (error) return <div className="note error small">Không tải được code: {String(error)}</div>
  if (!data) return <div className="codeview loading-code">Đang tải code…</div>
  const steps = stepOfLines(data.lines, spec.marks)
  return (
    <div className="codeview">
      <div className="codeview-head">{data.file} · dòng {data.start}–{data.start + data.lines.length - 1}</div>
      <pre>
        {data.lines.map((line, i) => {
          const s = steps[i]
          const first = s !== null && steps[i - 1] !== s
          return (
            <div key={i} className={`cl ${s !== null ? 'marked' : ''} ${active && s === active ? 'hot' : ''} ${active && s !== active ? 'dim' : ''}`}>
              <span className="ln">{data.start + i}</span>
              <span className="mk">{first ? <span className="step-badge sm">{s}</span> : null}</span>
              <code dangerouslySetInnerHTML={{ __html: highlight(line) }} />
            </div>
          )
        })}
      </pre>
    </div>
  )
}

const KW = /\b(def|return|for|in|if|elif|else|while|and|or|not|lambda|import|from|True|False|None|with|as|continue|break|nonlocal)\b/
const TOKEN = /(#.*$)|("(?:[^"\\]|\\.)*"|'(?:[^'\\]|\\.)*')|\b(def|return|for|in|if|elif|else|while|and|or|not|lambda|import|from|True|False|None|with|as|continue|break|nonlocal)\b|\b(\d+(?:\.\d+)?)\b/g
const esc = (s) => s.replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;')

/** Tô màu cú pháp Python đơn giản: chú thích, chuỗi, từ khóa, số */
function highlight(line) {
  let out = ''
  let last = 0
  for (const m of line.matchAll(TOKEN)) {
    out += esc(line.slice(last, m.index))
    const cls = m[1] ? 'c' : m[2] ? 's' : m[3] && KW.test(m[3]) ? 'k' : 'n'
    out += `<span class="tk-${cls}">${esc(m[0])}</span>`
    last = m.index + m[0].length
  }
  return out + esc(line.slice(last)) || ' '
}
