import { ALGOS } from '../algorithms.jsx'
import { useAlgo } from '../AlgoModal.jsx'

const PAGE_LABEL = { preprocess: '1 · Tiền xử lý', features: '3 · Đặc trưng', mining: '4 · Khai phá', forecast: '5 · Dự báo ngày', extensions: '6 · Mở rộng' }

export default function Algorithms() {
  const open = useAlgo()
  return (
    <>
      <header className="step-header">
        <div className="step-title"><span className="step-n">📘</span><h1>Thuật toán — code thực thi thế nào</h1></div>
        <p className="purpose">
          {ALGOS.length} thuật toán theo đúng thứ tự luồng. Bấm một thẻ để xem: ý tưởng một câu, các bước, <b>đoạn code thật</b> (bước nào ứng với dòng nào),
          ví dụ bằng số liệu thật và câu hỏi vấn đáp hay gặp. Dòng in đậm là câu cần nhớ.
        </p>
      </header>
      <div className="algo-cards">
        {ALGOS.map((a, i) => (
          <button key={a.id} className="algo-card" onClick={() => open(a.id)}>
            <div className="algo-card-top">
              <span className="algo-card-icon">{a.icon}</span>
              <span className="algo-card-n">{i + 1}</span>
            </div>
            <b className="algo-card-name">{a.name}</b>
            <span className="algo-card-remember">{a.remember}</span>
            <span className="algo-card-idea">{a.idea}</span>
            <span className="algo-card-foot"><span>{PAGE_LABEL[a.page]}</span><span>Xem code →</span></span>
          </button>
        ))}
      </div>
    </>
  )
}
