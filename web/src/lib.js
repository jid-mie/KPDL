import { useEffect, useState } from 'react'

export const COLORS = {
  blue: '#2f6fdb', orange: '#e07b39', green: '#2e8b57', red: '#c0392b', grey: '#9aa4af',
  light: '#d5dbe3', purple: '#7b5cd6',
}

const nf = (d) => new Intl.NumberFormat('vi-VN', { minimumFractionDigits: d, maximumFractionDigits: d })
/** Số kiểu Việt Nam: 1.234.567,89 */
export const vn = (x, d = 0) => (x === null || x === undefined || Number.isNaN(x) ? '—' : nf(d).format(x))
export const pct = (x, d = 1) => `${vn(x * 100, d)}%`
/** Số gọn để hiển thị trong bảng */
export const num = (x) => {
  if (x === null || x === undefined) return '(trống)'
  if (Number.isInteger(x)) return Math.abs(x) < 10000 ? String(x) : vn(x)
  return vn(x, 3)
}
export const shortDate = (s) => {
  const [y, m, d] = s.split('-')
  return `${d}/${m}/${y.slice(2)}`
}

/** Gọi API GET, trả { data, error, loading }. error.missing = danh sách file chưa có. */
export function useApi(path, deps = []) {
  const [state, setState] = useState({ data: null, error: null, loading: true })
  useEffect(() => {
    if (!path) return
    let alive = true
    setState((s) => ({ ...s, loading: true, error: null }))
    fetch(path)
      .then(async (r) => {
        const body = await r.json()
        if (!r.ok) throw body.error ?? body
        return body
      })
      .then((data) => alive && setState({ data, error: null, loading: false }))
      .catch((error) => alive && setState({ data: null, error, loading: false }))
    return () => { alive = false }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [path, ...deps])
  return state
}
