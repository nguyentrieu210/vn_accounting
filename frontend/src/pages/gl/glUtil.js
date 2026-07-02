// glUtil.js — helper dùng chung cho module 05 Tổng hợp (Khóa sổ + Kết chuyển)
import { getList } from '../../api.js'

// fmt — copy nguyên từ design (dấu chấm ngăn cách nghìn, số âm bọc ngoặc)
export function fmt(n) {
  const v = Number(n) || 0
  const neg = v < 0
  const s = Math.round(Math.abs(v))
    .toString()
    .replace(/\B(?=(\d{3})+(?!\d))/g, '.')
  return neg ? '(' + s + ')' : s
}

function pad(x) {
  return String(x).padStart(2, '0')
}

// ISO 'yyyy-mm-dd' -> 'dd/mm/yyyy'
export function toDMY(iso) {
  if (!iso) return ''
  const p = String(iso).slice(0, 10).split('-')
  if (p.length !== 3) return String(iso)
  return pad(p[2]) + '/' + pad(p[1]) + '/' + p[0]
}

// 'dd/mm/yyyy' -> ISO 'yyyy-mm-dd' (null nếu không hợp lệ)
export function fromDMY(s) {
  const m = /^(\d{1,2})\/(\d{1,2})\/(\d{4})$/.exec((s || '').trim())
  if (!m) return null
  return m[3] + '-' + pad(m[2]) + '-' + pad(m[1])
}

// Datetime Frappe 'yyyy-mm-dd hh:mm:ss' -> 'dd/mm/yyyy hh:mm'
export function toDMYHM(dt) {
  if (!dt) return ''
  const s = String(dt)
  const d = toDMY(s.slice(0, 10))
  const hm = s.length >= 16 ? s.slice(11, 16) : ''
  return hm ? d + ' ' + hm : d
}

export function addDaysISO(iso, n) {
  if (!iso) return null
  const d = new Date(String(iso).slice(0, 10) + 'T00:00:00')
  if (isNaN(d)) return null
  d.setDate(d.getDate() + n)
  return d.getFullYear() + '-' + pad(d.getMonth() + 1) + '-' + pad(d.getDate())
}

// Tên Account Frappe dạng '511 - Doanh thu bán hàng - TK' -> số hiệu TK '511'
export function accNo(name) {
  const head = String(name || '').split(' - ')[0].trim()
  return head || String(name || '')
}

// Company hiện hành: theo topbar (localStorage toka-company), fallback company đầu tiên
export async function resolveCompany() {
  const cached = localStorage.getItem('toka-company')
  if (cached) return cached
  try {
    const rows = await getList('Company', {}, ['name'], 1)
    return (rows && rows[0] && rows[0].name) || ''
  } catch (e) {
    return ''
  }
}
