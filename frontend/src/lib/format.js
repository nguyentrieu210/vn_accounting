// format.js — helper format dùng chung (chuyển từ pages/dashboard/designData.js
// và pages/module/gmData.js — chỉ là logic format, KHÔNG chứa số liệu).

// fmt — format số VND kiểu design: 2845600000 → "2.845.600.000", âm → "(…)"
export function fmt(n) {
  const neg = n < 0
  const s = Math.round(Math.abs(n))
    .toString()
    .replace(/\B(?=(\d{3})+(?!\d))/g, '.')
  return neg ? '(' + s + ')' : s
}

// viShort — rút gọn kiểu VN đúng design: 320,5tr · 2,52 tỷ
export function viShort(n) {
  const a = Math.abs(n)
  if (a >= 1e9) return (n / 1e9).toFixed(2).replace('.', ',') + ' tỷ'
  if (a >= 1e6) return (n / 1e6).toFixed(1).replace('.', ',') + 'tr'
  return fmt(n)
}

// norm — bỏ dấu + lowercase để tìm kiếm như design (this.norm)
export function norm(str) {
  return String(str || '')
    .toLowerCase()
    .normalize('NFD')
    .replace(/[̀-ͯ]/g, '')
    .replace(/đ/g, 'd')
}

// fmtDate — 'YYYY-MM-DD' → 'DD/MM/YYYY'
export function fmtDate(d) {
  if (!d) return ''
  const p = String(d).slice(0, 10).split('-')
  return p.length === 3 ? p[2] + '/' + p[1] + '/' + p[0] : String(d)
}

// isoDate — Date → 'YYYY-MM-DD' theo giờ địa phương
export function isoDate(d) {
  const y = d.getFullYear()
  const m = String(d.getMonth() + 1).padStart(2, '0')
  const day = String(d.getDate()).padStart(2, '0')
  return y + '-' + m + '-' + day
}

// spark — sinh polyline sparkline (copy nguyên logic design, dòng 2997-3006)
export function spark(arr, w, h) {
  if (!Array.isArray(arr) || arr.length < 2) return { pts: '', dx: '0', dy: '0' }
  const mx = Math.max(...arr)
  const mn = Math.min(...arr)
  const pts = arr.map((v, i) => {
    const x = 2 + i * ((w - 6) / (arr.length - 1))
    const y = 3 + (1 - (v - mn) / (mx - mn || 1)) * (h - 8)
    return x.toFixed(1) + ',' + y.toFixed(1)
  })
  const last = pts[pts.length - 1].split(',')
  return { pts: pts.join(' '), dx: last[0], dy: last[1] }
}
