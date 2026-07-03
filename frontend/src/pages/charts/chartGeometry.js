// chartGeometry.js — HÌNH HỌC SVG thuần cho trang "Biểu đồ" từng phân hệ.
// Nhân bản khuôn của DashDonutCard/dashGeometry: bar ngang top-5 + donut + aging.
// KHÔNG thư viện ngoài; chỉ nhận rows [{label, value}] số THẬT từ module_charts.py.
import { viShort } from '../../lib/format.js'

// Bảng màu — trùng palette Dashboard để đồng bộ toàn app
export const BAR_COLOR = 'var(--primary)'
export const DONUT_PALETTE = ['var(--primary)', '#5C80FF', 'var(--locked)', 'var(--warning)', 'var(--faint)']
export const AGING_COLORS = ['var(--success)', 'var(--warning)', '#F97066', 'var(--danger)']

// buildBars — dựng list bar ngang từ rows [{label, value}] đã lọc value>0.
// Mỗi bar: { label, val (viShort), pct (0..100 so với max), cl }. Rỗng → [].
export function buildBars(rows, color = BAR_COLOR) {
  const list = (rows || []).filter((r) => (r.value || 0) > 0)
  if (!list.length) return []
  const max = Math.max(...list.map((r) => r.value))
  return list.map((r) => ({
    label: r.label,
    val: viShort(r.value),
    pct: max > 0 ? Math.max(2, Math.round((r.value / max) * 100)) : 0,
    cl: color
  }))
}

// buildDonut — donut từ rows [{label, value}]: geometry vòng + chú thích.
// Trả null nếu tổng <= 0 (caller hiển thị empty-state).
export function buildDonut(rows, palette = DONUT_PALETTE) {
  const positive = (rows || []).filter((r) => (r.value || 0) > 0)
  const total = positive.reduce((a, r) => a + r.value, 0)
  if (!(total > 0)) return null
  const sorted = [...positive].sort((a, b) => b.value - a.value)
  let items = sorted
  if (sorted.length > 5) {
    const top = sorted.slice(0, 4)
    const other = sorted.slice(4).reduce((a, r) => a + r.value, 0)
    items = [...top, { label: 'Khác', value: other }]
  }
  const C = 2 * Math.PI * 52
  let cum = 0
  const segs = items.map((r, i) => {
    const pct = Math.max(1, Math.round((r.value / total) * 100))
    const seg = {
      cl: palette[i % palette.length],
      label: r.label,
      val: viShort(r.value),
      pctTxt: pct + '%',
      da: Math.max((pct * C) / 100 - 2, 0.1).toFixed(1) + ' ' + C.toFixed(1),
      off: (-((cum * C) / 100)).toFixed(1),
      tip: r.label + ' · ' + pct + '%'
    }
    cum += pct
    return seg
  })
  return { center: viShort(total), segs }
}

// buildAging — 4 thanh tuổi nợ từ rows [{label, value}] (đúng 4 bucket).
// Trả { total (viShort), isEmpty, segs: [{label, val, pct, w, cl}] }.
export function buildAging(rows) {
  const list = rows || []
  const total = list.reduce((a, r) => a + (r.value || 0), 0)
  return {
    total: viShort(total),
    isEmpty: !(total > 0),
    segs: list.map((r, i) => ({
      label: r.label,
      val: viShort(r.value || 0),
      pct: total > 0 ? Math.round(((r.value || 0) / total) * 100) : 0,
      w: total > 0 ? Math.round(((r.value || 0) / total) * 100) : 0,
      cl: AGING_COLORS[i % AGING_COLORS.length]
    }))
  }
}
