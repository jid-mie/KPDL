import { useEffect, useState } from 'react'
import Overview from './pages/Overview.jsx'
import Preprocess from './pages/Preprocess.jsx'
import Eda from './pages/Eda.jsx'
import Features from './pages/Features.jsx'
import Mining from './pages/Mining.jsx'
import Forecast from './pages/Forecast.jsx'
import Extensions from './pages/Extensions.jsx'
import Run from './pages/Run.jsx'
import Algorithms from './pages/Algorithms.jsx'
import { AlgoProvider } from './AlgoModal.jsx'

const PAGES = [
  { key: 'overview', n: '0', label: 'Tổng quan', el: Overview },
  { key: 'preprocess', n: '1', label: 'Tiền xử lý', el: Preprocess },
  { key: 'eda', n: '2', label: 'Khám phá dữ liệu', el: Eda },
  { key: 'features', n: '3', label: 'Đặc trưng & chia tập', el: Features },
  { key: 'mining', n: '4', label: 'Khai phá dữ liệu', el: Mining },
  { key: 'forecast', n: '5', label: 'Dự báo ngày', el: Forecast },
  { key: 'extensions', n: '6', label: 'Mở rộng & tồn kho', el: Extensions },
  { key: 'algorithms', n: '📘', label: 'Thuật toán (ôn tập)', el: Algorithms },
  { key: 'run', n: '▶', label: 'Chạy pipeline', el: Run },
]

const current = () => {
  const key = window.location.hash.replace(/^#\/?/, '')
  return PAGES.some((p) => p.key === key) ? key : 'overview'
}

export default function App() {
  const [page, setPage] = useState(current)
  useEffect(() => {
    const on = () => { setPage(current()); window.scrollTo(0, 0) }
    window.addEventListener('hashchange', on)
    return () => window.removeEventListener('hashchange', on)
  }, [])
  const idx = PAGES.findIndex((p) => p.key === page)
  const Page = PAGES[idx].el
  const prev = PAGES[idx - 1]
  const next = PAGES[idx + 1]
  return (
    <AlgoProvider>
    <div className="app">
      <nav className="sidebar">
        <div className="brand">
          <img src="/favicon.svg" alt="" />
          <div><b>KPDL</b><span>Online Retail II</span></div>
        </div>
        <div className="nav-label">Đi theo luồng dự án</div>
        {PAGES.map((p) => (
          <a key={p.key} href={`#/${p.key}`} className={p.key === page ? 'on' : ''}>
            <span className="nav-n">{p.n}</span>{p.label}
          </a>
        ))}
        <p className="nav-foot">Mỗi trang là một bước của pipeline và đọc đúng file mà bước đó sinh ra.</p>
      </nav>
      <main>
        <Page />
        <footer className="pager">
          {prev ? <a href={`#/${prev.key}`}>← {prev.n} · {prev.label}</a> : <span />}
          {next && <a href={`#/${next.key}`} className="next">{next.n} · {next.label} →</a>}
        </footer>
      </main>
    </div>
    </AlgoProvider>
  )
}
