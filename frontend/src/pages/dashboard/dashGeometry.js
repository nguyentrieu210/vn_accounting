// dashGeometry.js — dựng HÌNH HỌC SVG cho Dashboard (chart cột + đường, donut)
// từ SỐ LIỆU THẬT do API trả về. Thay thế designData.js: chỉ giữ logic vẽ +
// bảng màu design, KHÔNG chứa bất kỳ số liệu mẫu nào.
import { viShort } from '../../lib/format.js'

export const COST_COLOR = '#94A3B8'

// Bảng màu segment donut — đúng thứ tự màu design (dòng 3040-3056)
export const DONUT_PALETTE = ['var(--primary)', '#5C80FF', 'var(--locked)', 'var(--warning)', 'var(--faint)']

// Màu 4 bucket tuổi nợ — đúng design (dòng 3059-3076)
export const AGING_COLORS = ['var(--success)', 'var(--warning)', '#F97066', 'var(--danger)']

// niceCeil — làm tròn LÊN về mốc "đẹp" (1/1.5/2/2.5/3/4/5/6/8 ×10^k) cho trục Y
export function niceCeil(x) {
  if (!(x > 0)) return 0
  const e = Math.pow(10, Math.floor(Math.log10(x)))
  for (const m of [1, 1.5, 2, 2.5, 3, 4, 5, 6, 8, 10]) {
    if (m * e >= x - 1e-9) return m * e
  }
  return 10 * e
}

function tickLabel(v, unitLabel) {
  if (Math.abs(v) < 1e-9) return '0'
  const s = (Math.round(v * 100) / 100).toString().replace('.', ',')
  return s + ' ' + unitLabel
}

// buildChart — nhận series THẬT [{month:'T7/2025', revenue, expense, profit}] (đơn vị VND)
// → geometry {chartBars, chartDots, chartLine, chartTicks, unitLabel} như design (dòng 3007-3038).
// Trả về null nếu cả kỳ không có phát sinh (caller hiển thị empty-state).
export function buildChart(series) {
  if (!Array.isArray(series) || !series.length) return null
  const vals = series.flatMap((p) => [p.revenue || 0, p.expense || 0, p.profit || 0])
  const maxV = Math.max(...vals)
  const minV = Math.min(...vals)
  if (Math.abs(maxV) < 0.005 && Math.abs(minV) < 0.005) return null

  const scaleAbs = Math.max(Math.abs(maxV), Math.abs(minV))
  const unit = scaleAbs >= 1e9 ? { div: 1e9, label: 'tỷ' } : scaleAbs >= 1e6 ? { div: 1e6, label: 'tr' } : { div: 1e3, label: 'k' }

  const L = 44
  const T = 8
  const W = 756
  const H = 232
  const B = 24
  const yMax = niceCeil(maxV / unit.div) || 1
  const yMin = minV < 0 ? -niceCeil(-minV / unit.div) : 0
  const py = (v) => T + (1 - (v - yMin) / (yMax - yMin || 1)) * (H - T - B)
  const step = (W - L) / series.length
  const y0 = py(0)

  const chartBars = series.map((p, i) => {
    const cx = L + i * step + step / 2
    const r = (p.revenue || 0) / unit.div
    const c = (p.expense || 0) / unit.div
    const label = String(p.month || '').split('/')[0]
    return {
      xr: (cx - 14).toFixed(1),
      yr: Math.min(y0, py(r)).toFixed(1),
      hr: Math.abs(y0 - py(r)).toFixed(1),
      tipR: p.month + ' · Doanh thu ' + viShort(p.revenue || 0),
      xc: (cx + 1).toFixed(1),
      yc: Math.min(y0, py(c)).toFixed(1),
      hc: Math.abs(y0 - py(c)).toFixed(1),
      tipC: p.month + ' · Chi phí ' + viShort(p.expense || 0),
      lx: cx.toFixed(1),
      label
    }
  })
  const chartDots = series.map((p, i) => {
    const cx = L + i * step + step / 2
    return {
      x: cx.toFixed(1),
      y: py((p.profit || 0) / unit.div).toFixed(1),
      tip: p.month + ' · Lợi nhuận ' + viShort(p.profit || 0)
    }
  })
  const chartLine = chartDots.map((d) => d.x + ',' + d.y).join(' ')
  const chartTicks = []
  for (let i = 0; i <= 4; i++) {
    const v = yMin + ((yMax - yMin) * i) / 4
    chartTicks.push({
      y: py(v).toFixed(1),
      ty: (py(v) + 3).toFixed(1),
      label: tickLabel(v, unit.label),
      dash: Math.abs(v) < 1e-9 ? '0' : '3 4'
    })
  }
  return { chartBars, chartDots, chartLine, chartTicks, unitLabel: unit.label }
}

// donut — geometry vòng donut từ items [{label, value, cl, pct}] (pct đã tính) — port design (dòng 3040-3045)
export function donutGeometry(title, center, sub, items) {
  const C = 2 * Math.PI * 52
  let cum = 0
  const segs = items.map((it) => {
    const seg = {
      cl: it.cl,
      label: it.label,
      val: it.val,
      pctTxt: it.pct + '%',
      da: Math.max((it.pct * C) / 100 - 2, 0.1).toFixed(1) + ' ' + C.toFixed(1),
      off: (-((cum * C) / 100)).toFixed(1),
      tip: it.label + ' · ' + it.pct + '%'
    }
    cum += it.pct
    return seg
  })
  return { title, center, sub, segs }
}

// buildDonut — nhóm dữ liệu THẬT [{label, value}] thành donut: lấy top 4 + gộp "Khác",
// chỉ nhận giá trị dương; trả null nếu không có phát sinh (caller hiển thị empty-state).
export function buildDonut(title, sub, rows) {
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
  const withPct = items.map((r, i) => ({
    label: r.label,
    val: viShort(r.value),
    pct: Math.max(1, Math.round((r.value / total) * 100)),
    cl: DONUT_PALETTE[i % DONUT_PALETTE.length]
  }))
  return donutGeometry(title, viShort(total), sub, withPct)
}
