// cashStore.js — state + wiring API thật cho module 02 Tiền mặt (port từ design cashVals())
// Toàn bộ số liệu lấy từ server: danh sách Journal Entry (filter kỳ + trạng thái server-side,
// phân trang limit_start), tồn quỹ TK 111 (api/utils.get_account_balance), thẻ thu/chi kỳ này
// (get_list cột thô + cộng phía client — Frappe v16 chặn aggregate trong fields),
// trạng thái khóa sổ (api/utils.get_closing_state).
import { reactive, computed } from 'vue'
import { getList, getDoc, insertDoc, submitDoc, callMethod, request, toast } from '../../api'
import router from '../../router'

// ---------------- Status map (port nguyên từ design cashStMap) ----------------
export const stMap = {
  nhap: { l: 'Nháp', cl: 'var(--muted)', bg: 'var(--gray-soft)' },
  cho: { l: 'Chờ duyệt', cl: 'var(--warning)', bg: 'var(--warning-soft)' },
  ghi: { l: 'Đã ghi sổ', cl: 'var(--success)', bg: 'var(--success-soft)' },
  huy: { l: 'Đã hủy', cl: 'var(--danger)', bg: 'var(--danger-soft)' },
  khoa: { l: 'Đã khóa sổ', cl: 'var(--locked)', bg: 'var(--locked-soft)' }
}

// ---------------- Utils (port từ design) ----------------
export function fmt(n) {
  const neg = n < 0
  const s = Math.round(Math.abs(n)).toString().replace(/\B(?=(\d{3})+(?!\d))/g, '.')
  return neg ? '(' + s + ')' : s
}
export function norm(s) {
  return (s || '').toLowerCase().normalize('NFD').replace(/[̀-ͯ]/g, '').replace(/đ/g, 'd')
}
function pad2(x) {
  return String(x).padStart(2, '0')
}
function isoDate(d) {
  return d.getFullYear() + '-' + pad2(d.getMonth() + 1) + '-' + pad2(d.getDate())
}
function todayISO() {
  return isoDate(new Date())
}
export function fmtDate(iso) {
  if (!iso) return ''
  const p = String(iso).slice(0, 10).split('-')
  return p.length === 3 ? `${p[2]}/${p[1]}/${p[0]}` : String(iso)
}
function nowHM() {
  const d = new Date()
  return `${String(d.getHours()).padStart(2, '0')}:${String(d.getMinutes()).padStart(2, '0')}`
}

// Kỳ lọc → khoảng posting_date server-side. 'Tùy chọn…' chưa có date-picker → không lọc ngày.
export function periodRange(ky) {
  const now = new Date()
  const y = now.getFullYear()
  const m = now.getMonth()
  if (ky === 'Tháng này') return { from: isoDate(new Date(y, m, 1)), to: isoDate(new Date(y, m + 1, 0)) }
  if (ky === 'Tháng trước') return { from: isoDate(new Date(y, m - 1, 1)), to: isoDate(new Date(y, m, 0)) }
  if (ky === 'Quý này') {
    const q = Math.floor(m / 3) * 3
    return { from: isoDate(new Date(y, q, 1)), to: isoDate(new Date(y, q + 3, 0)) }
  }
  if (ky === 'Năm nay') return { from: y + '-01-01', to: y + '-12-31' }
  return null
}

// Company hiện hành: theo topbar (localStorage toka-company), fallback company đầu tiên
async function resolveCompany() {
  const cached = localStorage.getItem('toka-company')
  if (cached) return cached
  try {
    const rows = await getList('Company', {}, ['name'], 1)
    return (rows && rows[0] && rows[0].name) || ''
  } catch (e) {
    return ''
  }
}

// ---------------- State ----------------
const PAGE = 50

export const state = reactive({
  loading: false, // đang tải trang đầu danh sách
  loadingMore: false, // đang tải thêm (limit_start > 0)
  loaded: false,
  error: '', // lỗi tải danh sách (trang đầu) — hiện error-state + nút thử lại
  docs: [],
  total: 0, // tổng số chứng từ khớp filter server (frappe.client.get_count)
  tab: 'quytrinh',
  sel: {},
  panelName: null,
  panelDoc: null, // full Journal Entry (getDoc) cho side panel
  panelError: '',
  hover: null,
  fStatus: 'all',
  fQ: '',
  ky: 'Tháng này',
  confirmDel: false,
  menuOpen: null,
  asOf: nowHM(),
  company: '',
  // Khóa sổ (api/utils.get_closing_state — gọi 1 lần)
  closingLoaded: false,
  closingDate: null,
  // Tồn quỹ TK 111 (api/utils.get_account_balance)
  cashAccount: '',
  balance: null,
  balLoading: false,
  balError: '',
  // Thẻ thu/chi kỳ này (tải cột thô theo kỳ, cộng phía client)
  stats: null, // {thu, thuCnt, chi, chiCnt}
  statsLoading: false,
  statsError: false,
  // Số chứng từ Nháp chờ ghi sổ (node quy trình)
  pendThu: null,
  pendChi: null
})

// ---------------- WIRE THẬT: danh sách Journal Entry ----------------
const FIELDS = [
  'name',
  'posting_date',
  'vn_voucher_kind',
  'vn_counterparty_name',
  'total_debit',
  'docstatus',
  'vn_voucher_purpose',
  'user_remark'
]

function mapDoc(d) {
  const isThu = d.vn_voucher_kind === 'Phiếu thu'
  // docstatus 0=Nháp, 1=Đã ghi sổ, 2=Đã hủy; Đã ghi sổ + posting_date <= ngày khóa sổ → Đã khóa sổ.
  // 'cho' (Chờ duyệt) chưa có workflow duyệt trên server — không dòng nào mang trạng thái này.
  let st = d.docstatus === 2 ? 'huy' : d.docstatus === 1 ? 'ghi' : 'nhap'
  if (st === 'ghi' && state.closingDate && String(d.posting_date) <= String(state.closingDate)) st = 'khoa'
  return {
    id: d.name,
    so: d.name,
    ngayRaw: d.posting_date,
    ngay: fmtDate(d.posting_date),
    dt: d.vn_counterparty_name || '',
    dg: d.user_remark || '', // Diễn giải = user_remark thật
    loai: d.vn_voucher_purpose || '', // Loại lý do = vn_voucher_purpose
    thu: isThu ? d.total_debit || 0 : 0,
    chi: isThu ? 0 : d.total_debit || 0,
    st
  }
}

// Filter server-side: kỳ (posting_date between) + trạng thái (docstatus / ngày khóa sổ) + company
function serverFilters() {
  const f = [['vn_voucher_kind', 'in', ['Phiếu thu', 'Phiếu chi']]]
  if (state.company) f.push(['company', '=', state.company])
  const p = periodRange(state.ky)
  if (p) f.push(['posting_date', 'between', [p.from, p.to]])
  const st = state.fStatus
  if (st === 'nhap') f.push(['docstatus', '=', 0])
  else if (st === 'huy') f.push(['docstatus', '=', 2])
  else if (st === 'ghi' || st === 'khoa') {
    f.push(['docstatus', '=', 1])
    if (state.closingDate) f.push(['posting_date', st === 'khoa' ? '<=' : '>', state.closingDate])
  }
  return f
}

export async function loadDocs(reset = true) {
  if (reset) {
    state.loading = true
    state.error = ''
  } else {
    state.loadingMore = true
  }
  try {
    if (!state.company) state.company = await resolveCompany()
    await loadClosing()
    // 'Chờ duyệt': chưa bật quy trình duyệt trên server → tập rỗng thật, không cần query
    if (state.fStatus === 'cho') {
      state.docs = []
      state.total = 0
      state.loaded = true
      state.asOf = nowHM()
      return
    }
    if (state.fStatus === 'khoa' && !state.closingDate) {
      // Chưa khóa sổ lần nào → không có chứng từ Đã khóa sổ
      state.docs = []
      state.total = 0
      state.loaded = true
      state.asOf = nowHM()
      return
    }
    const start = reset ? 0 : state.docs.length
    const filters = serverFilters()
    const [list, total] = await Promise.all([
      request('GET', '/api/resource/Journal%20Entry', {
        filters,
        fields: FIELDS,
        order_by: 'posting_date desc, name desc',
        limit_start: start,
        limit_page_length: PAGE
      }),
      reset
        ? callMethod('frappe.client.get_count', { doctype: 'Journal Entry', filters })
        : Promise.resolve(state.total)
    ])
    const mapped = (Array.isArray(list) ? list : []).map(mapDoc)
    state.docs = reset ? mapped : state.docs.concat(mapped)
    state.total = Number(total) || 0
    state.asOf = nowHM()
    state.loaded = true
  } catch (e) {
    if (reset) {
      state.docs = []
      state.total = 0
      state.error = e.message || 'Không tải được danh sách chứng từ'
    } else {
      toast('Không tải thêm được: ' + (e.message || ''), 'danger')
    }
  } finally {
    state.loading = false
    state.loadingMore = false
  }
}

export const hasMore = computed(
  () => state.loaded && !state.error && state.docs.length < state.total
)
export function loadMore() {
  if (!state.loadingMore && !state.loading && hasMore.value) loadDocs(false)
}

export function setKy(k) {
  state.ky = k
  state.menuOpen = null
  loadDocs(true)
  loadStats()
}
export function setStatus(k) {
  state.fStatus = k
  state.menuOpen = null
  loadDocs(true)
}

// ---------------- WIRE THẬT: khóa sổ (gọi 1 lần) ----------------
export async function loadClosing() {
  if (state.closingLoaded) return
  try {
    if (!state.company) state.company = await resolveCompany()
    if (state.company) {
      const res = await callMethod('vn_accounting.api.utils.get_closing_state', {
        company: state.company
      })
      state.closingDate = (res && res.closing_date) || null
    }
  } catch (e) {
    state.closingDate = null // không xác định được → không gắn badge khóa (server vẫn tự chặn)
  }
  state.closingLoaded = true
}

// ---------------- WIRE THẬT: tồn quỹ TK 111 (as-of hôm nay) ----------------
async function resolveCashAccount(company) {
  // Ưu tiên đúng TK 111 (kể cả node nhóm — get_balance_on tự cộng TK con); fallback TK loại Cash
  let rows = await getList('Account', { company, account_number: '111' }, ['name'], 1)
  if (rows && rows.length) return rows[0].name
  rows = await getList('Account', { company, account_type: 'Cash', is_group: 0 }, ['name'], 1)
  return rows && rows.length ? rows[0].name : ''
}

export async function loadBalance() {
  state.balLoading = true
  state.balError = ''
  try {
    if (!state.company) state.company = await resolveCompany()
    if (!state.cashAccount) state.cashAccount = await resolveCashAccount(state.company)
    if (!state.cashAccount) {
      state.balance = null
      state.balError = 'Chưa có tài khoản 111 trong hệ thống tài khoản'
      return
    }
    const v = await callMethod('vn_accounting.api.utils.get_account_balance', {
      account: state.cashAccount,
      company: state.company,
      date: todayISO()
    })
    state.balance = Number(v) || 0
  } catch (e) {
    state.balance = null
    state.balError = e.message || 'Không tải được số dư TK 111'
  } finally {
    state.balLoading = false
  }
}

// ---------------- WIRE THẬT: thẻ thu/chi kỳ này + số chứng từ chờ ghi sổ ----------------
export async function loadStats() {
  state.statsLoading = true
  state.statsError = false
  try {
    if (!state.company) state.company = await resolveCompany()
    const filters = {
      vn_voucher_kind: ['in', ['Phiếu thu', 'Phiếu chi']],
      docstatus: ['!=', 2]
    }
    if (state.company) filters.company = state.company
    const p = periodRange(state.ky)
    if (p) filters.posting_date = ['between', [p.from, p.to]]
    // Frappe v16 chặn aggregate (sum/count alias) trong fields của get_list
    // → tải cột thô (limit_page_length 0) rồi tự cộng/đếm phía client
    const rows = await callMethod('frappe.client.get_list', {
      doctype: 'Journal Entry',
      filters,
      fields: ['vn_voucher_kind', 'total_debit'],
      limit_page_length: 0
    })
    const s = { thu: 0, thuCnt: 0, chi: 0, chiCnt: 0 }
    ;(rows || []).forEach((r) => {
      if (r.vn_voucher_kind === 'Phiếu thu') {
        s.thu += Number(r.total_debit) || 0
        s.thuCnt += 1
      } else {
        s.chi += Number(r.total_debit) || 0
        s.chiCnt += 1
      }
    })
    state.stats = s
    const pendFilters = (kind) => {
      const f = { vn_voucher_kind: kind, docstatus: 0 }
      if (state.company) f.company = state.company
      return f
    }
    const [pt, pc] = await Promise.all([
      callMethod('frappe.client.get_count', { doctype: 'Journal Entry', filters: pendFilters('Phiếu thu') }),
      callMethod('frappe.client.get_count', { doctype: 'Journal Entry', filters: pendFilters('Phiếu chi') })
    ])
    state.pendThu = Number(pt) || 0
    state.pendChi = Number(pc) || 0
  } catch (e) {
    state.stats = null
    state.statsError = true
  } finally {
    state.statsLoading = false
  }
}

// Tải lại toàn bộ vùng (sau ghi sổ / hủy / xóa hoặc bấm ↻)
export async function refreshAll() {
  await loadClosing()
  await Promise.all([loadDocs(true), loadStats(), loadBalance()])
}

// Tải lại các thẻ chỉ số (tồn quỹ + thu/chi/pending) — dùng cho nút ↻ trên tab Quy trình
export function reloadCards() {
  loadStats()
  loadBalance()
}

// ---------------- WIRE THẬT: ghi sổ / hủy chứng từ / xóa ----------------
export async function ghiSo(names) {
  let ok = 0
  for (const name of names) {
    try {
      const doc = await getDoc('Journal Entry', name)
      await submitDoc(doc)
      ok++
    } catch (e) {
      toast('Không ghi sổ được ' + name + ': ' + (e.message || ''), 'danger')
    }
  }
  return ok
}

// Hủy chứng từ (frappe.client.cancel → docstatus 2 "Đã hủy" — KHÔNG trở về Nháp;
// muốn sửa tiếp phải Lập bản sửa (amend) từ chứng từ đã hủy)
export async function huyChungTu(names) {
  let ok = 0
  for (const name of names) {
    try {
      await callMethod('frappe.client.cancel', { doctype: 'Journal Entry', name })
      ok++
    } catch (e) {
      toast('Không hủy được ' + name + ': ' + (e.message || ''), 'danger')
    }
  }
  return ok
}

export async function delDocs(names) {
  let ok = 0
  for (const name of names) {
    try {
      await request('DELETE', `/api/resource/Journal%20Entry/${encodeURIComponent(name)}`)
      ok++
    } catch (e) {
      toast('Không xóa được ' + name + ': ' + (e.message || ''), 'danger')
    }
  }
  return ok
}

// Lập bản sửa (amend): tạo Journal Entry Nháp mới copy dữ liệu từ chứng từ Đã hủy
// (amended_from trỏ về bản gốc — đúng cơ chế amend của Frappe), rồi mở form.
export async function amendDoc(name) {
  try {
    const src = await getDoc('Journal Entry', name)
    if (src.docstatus !== 2) {
      toast('Chỉ lập bản sửa từ chứng từ Đã hủy', 'warning')
      return
    }
    const copy = {
      doctype: 'Journal Entry',
      voucher_type: src.voucher_type,
      company: src.company,
      posting_date: src.posting_date,
      cheque_no: src.cheque_no || undefined,
      cheque_date: src.cheque_date || undefined,
      user_remark: src.user_remark || undefined,
      vn_voucher_kind: src.vn_voucher_kind,
      vn_voucher_purpose: src.vn_voucher_purpose,
      vn_counterparty_name: src.vn_counterparty_name,
      vn_counterparty_address: src.vn_counterparty_address,
      vn_attached_docs_count: src.vn_attached_docs_count,
      amended_from: src.name,
      accounts: (src.accounts || []).map((a) => ({
        account: a.account,
        party_type: a.party_type || undefined,
        party: a.party || undefined,
        debit_in_account_currency: a.debit_in_account_currency || 0,
        credit_in_account_currency: a.credit_in_account_currency || 0,
        user_remark: a.user_remark || undefined
      }))
    }
    const res = await insertDoc(copy)
    toast('Đã lập bản sửa ' + ((res && res.name) || '') + ' (Nháp) từ ' + name, 'success')
    closePanel()
    goForm((res && res.name) || null)
  } catch (e) {
    toast('Không lập được bản sửa: ' + (e.message || ''), 'danger')
  }
}

// ---------------- In mẫu 01-TT / 02-TT (printview thật của Frappe) ----------------
export function printVoucher(name, isThu) {
  window.open(
    '/printview?doctype=Journal%20Entry&name=' +
      encodeURIComponent(name) +
      '&format=' +
      encodeURIComponent(isThu ? 'Phieu Thu 01-TT' : 'Phieu Chi 02-TT'),
    '_blank'
  )
}

// ---------------- In theo lô (WIRE THẬT: api/print.get_batch_print_html) ----------------
// Endpoint nhận 1 print_format/lô → tách theo loại phiếu (Thu 01-TT / Chi 02-TT),
// gọi get_batch_print_html từng nhóm rồi nối HTML, mở 1 cửa sổ in gộp (tự bung hộp thoại in).
export async function batchPrint(rows) {
  const list = (rows || []).filter(Boolean)
  if (!list.length) {
    toast('Chưa chọn chứng từ để in', 'warning')
    return false
  }
  const groups = [
    { fmt: 'Phieu Thu 01-TT', names: list.filter((d) => d.thu).map((d) => d.id) },
    { fmt: 'Phieu Chi 02-TT', names: list.filter((d) => !d.thu).map((d) => d.id) }
  ].filter((g) => g.names.length)
  try {
    const parts = []
    const missing = []
    for (const g of groups) {
      const res = await callMethod('vn_accounting.api.print.get_batch_print_html', {
        doctype: 'Journal Entry',
        names_json: JSON.stringify(g.names),
        print_format: g.fmt
      })
      if (res && res.html) parts.push(res.html)
      if (res && Array.isArray(res.missing)) missing.push(...res.missing)
    }
    if (!parts.length) {
      toast('Không có chứng từ nào in được (không tồn tại hoặc không đủ quyền đọc)', 'warning')
      return false
    }
    openPrintWindow(parts.join('<div style="page-break-after: always;"></div>'), 'In theo lô')
    if (missing.length) toast('Bỏ qua ' + missing.length + ' chứng từ không đủ quyền/không tồn tại', 'warning')
    return true
  } catch (e) {
    toast('Không in được theo lô: ' + (e.message || ''), 'danger')
    return false
  }
}

// Mở cửa sổ mới với HTML bản in rồi tự gọi window.print() khi tải xong
function openPrintWindow(html, title) {
  const w = window.open('', '_blank')
  if (!w) {
    toast('Trình duyệt chặn cửa sổ in — hãy cho phép popup rồi thử lại', 'warning')
    return
  }
  w.document.open()
  w.document.write(
    '<!doctype html><html><head><meta charset="utf-8"><title>' +
      (title || 'In') +
      '</title></head><body onload="window.print()">' +
      html +
      '</body></html>'
  )
  w.document.close()
}

// ---------------- Xuất Excel: CSV (BOM UTF-8) từ dữ liệu server đã tải ----------------
function csvEsc(v) {
  const s = v == null ? '' : String(v)
  return /[",\n\r]/.test(s) ? '"' + s.replace(/"/g, '""') + '"' : s
}
export function exportCsv() {
  const rows = filtered.value
  if (!rows.length) {
    toast('Không có chứng từ nào trong kỳ để xuất', 'warning')
    return
  }
  const header = ['Số chứng từ', 'Ngày hạch toán', 'Đối tượng', 'Diễn giải', 'Loại lý do', 'Thu', 'Chi', 'Trạng thái']
  const lines = [header.join(',')].concat(
    rows.map((d) =>
      [d.so, d.ngay, d.dt, d.dg, d.loai, d.thu || '', d.chi || '', stMap[d.st].l].map(csvEsc).join(',')
    )
  )
  const p = periodRange(state.ky)
  const suffix = p ? p.from + '_' + p.to : 'toan-bo'
  const blob = new Blob(['\uFEFF' + lines.join('\r\n')], { type: 'text/csv;charset=utf-8' })
  const a = document.createElement('a')
  a.href = URL.createObjectURL(blob)
  a.download = 'thu-chi-tien-mat-' + suffix + '.csv'
  document.body.appendChild(a)
  a.click()
  document.body.removeChild(a)
  URL.revokeObjectURL(a.href)
  toast('Đã xuất ' + rows.length + ' chứng từ (CSV, mở được bằng Excel)', 'success')
}

// ---------------- Ẩn/hiện cột (WIRE THẬT: cấu hình cột lưu localStorage, áp vào bảng) ----------------
// Danh sách cột dữ liệu có thể ẩn/hiện (checkbox + số CT + trạng thái + thao tác luôn hiện).
export const COLS = [
  { k: 'ngay', label: 'Ngày HT' },
  { k: 'dt', label: 'Đối tượng' },
  { k: 'dg', label: 'Diễn giải' },
  { k: 'loai', label: 'Loại lý do' },
  { k: 'thu', label: 'Thu' },
  { k: 'chi', label: 'Chi' }
]
const COLS_KEY = 'toka-cash-cols'
function loadColsCfg() {
  try {
    const raw = JSON.parse(localStorage.getItem(COLS_KEY) || '{}')
    const cfg = {}
    COLS.forEach((c) => (cfg[c.k] = raw[c.k] !== false)) // mặc định hiện
    return cfg
  } catch (e) {
    const cfg = {}
    COLS.forEach((c) => (cfg[c.k] = true))
    return cfg
  }
}
export const colsCfg = reactive(loadColsCfg())
export function colVisible(k) {
  return colsCfg[k] !== false
}
export function toggleCol(k) {
  colsCfg[k] = !colsCfg[k]
  persistCols()
}
export function resetCols() {
  COLS.forEach((c) => (colsCfg[c.k] = true))
  persistCols()
}
function persistCols() {
  try {
    localStorage.setItem(COLS_KEY, JSON.stringify(colsCfg))
  } catch (e) {
    /* localStorage đầy/bị chặn — bỏ qua, cấu hình vẫn áp trong phiên */
  }
}
export const colCount = computed(() => 3 + COLS.filter((c) => colsCfg[c.k] !== false).length)

// ---------------- Lịch sử sửa đổi (WIRE THẬT: getList Version) ----------------
export async function loadVersions(name) {
  return getList(
    'Version',
    { ref_doctype: 'Journal Entry', docname: name },
    ['name', 'owner', 'creation'],
    100,
    'creation desc'
  )
}

// ---------------- Kiểm kê quỹ (WIRE THẬT: Vietnam Cash Count) ----------------
// Mệnh giá tiền VND để đếm chi tiết (denominations child) — tổng = counted_amount.
export const CASH_DENOMS = [500000, 200000, 100000, 50000, 20000, 10000, 5000, 2000, 1000, 500, 200]
function newDenoms() {
  return CASH_DENOMS.map((d) => ({ denomination: d, quantity: '' }))
}
// Tổng tiền đếm theo mệnh giá (0 nếu chưa nhập dòng nào)
export function kkDenomTotal() {
  return (kk.form.denoms || []).reduce(
    (s, d) => s + d.denomination * (Number(d.quantity) || 0),
    0
  )
}
export const kk = reactive({
  open: false,
  loading: false,
  error: '',
  rows: [],
  // form tạo mới
  creating: false,
  saving: false,
  submitting: '', // name phiếu đang ghi sổ
  form: { account: '', count_date: todayISO(), counted_amount: '', denoms: newDenoms() },
  accounts: [], // TK 111 (ledger) của công ty để chọn
  accLoading: false
})
const KK_STATUS = {
  Nhap: { l: 'Nháp', cl: 'var(--muted)', bg: 'var(--gray-soft)' },
  'Da ghi nhan': { l: 'Đã ghi nhận', cl: 'var(--success)', bg: 'var(--success-soft)' },
  'Da dieu chinh': { l: 'Đã điều chỉnh', cl: 'var(--primary)', bg: 'var(--primary-soft)' },
  'Da huy': { l: 'Đã hủy', cl: 'var(--danger)', bg: 'var(--danger-soft)' }
}
export function kkStatusMeta(s) {
  return KK_STATUS[s] || KK_STATUS.Nhap
}
export async function openCashCount() {
  kk.open = true
  kk.creating = false
  await loadCashCounts()
}
export function closeCashCount() {
  kk.open = false
  kk.creating = false
}
export async function loadCashCounts() {
  kk.loading = true
  kk.error = ''
  try {
    if (!state.company) state.company = await resolveCompany()
    const filters = {}
    if (state.company) filters.company = state.company
    const rows = await getList(
      'Vietnam Cash Count',
      filters,
      ['name', 'count_date', 'account', 'book_balance', 'counted_amount', 'difference', 'status', 'docstatus'],
      50,
      'count_date desc, creation desc'
    )
    kk.rows = Array.isArray(rows) ? rows : []
  } catch (e) {
    kk.rows = []
    kk.error = e.message || 'Không tải được danh sách phiếu kiểm kê quỹ'
  } finally {
    kk.loading = false
  }
}
export async function startCashCount() {
  kk.creating = true
  kk.form = { account: '', count_date: todayISO(), counted_amount: '', denoms: newDenoms() }
  kk.accLoading = true
  try {
    if (!state.company) state.company = await resolveCompany()
    // TK tiền mặt 111 (ledger) của công ty để chọn trong form
    const rows = await getList(
      'Account',
      { company: state.company, account_number: ['like', '111%'], is_group: 0 },
      ['name', 'account_number'],
      50,
      'account_number'
    )
    kk.accounts = Array.isArray(rows) ? rows : []
    if (kk.accounts.length) kk.form.account = kk.accounts[0].name
  } catch (e) {
    kk.accounts = []
  } finally {
    kk.accLoading = false
  }
}
export function cancelCashCount() {
  kk.creating = false
}
// Tạo Vietnam Cash Count (Nháp) từ form nhỏ rồi tải lại danh sách
export async function saveCashCount() {
  const f = kk.form
  if (!f.account) {
    toast('Chọn tài khoản quỹ tiền mặt (111) trước', 'warning')
    return
  }
  if (!f.count_date) {
    toast('Chọn ngày kiểm kê', 'warning')
    return
  }
  // Đếm chi tiết theo mệnh giá (nếu có nhập) sẽ quyết định số thực tế; nếu không,
  // dùng số nhập tay ở ô "Số thực tế kiểm kê".
  const denomRows = (f.denoms || [])
    .filter((d) => Number(d.quantity) > 0)
    .map((d) => ({
      denomination: d.denomination,
      quantity: Number(d.quantity),
      amount: d.denomination * Number(d.quantity)
    }))
  const denomTotal = denomRows.reduce((s, d) => s + d.amount, 0)
  const counted = denomRows.length ? denomTotal : Number(f.counted_amount)
  if (!denomRows.length && (f.counted_amount === '' || f.counted_amount == null || isNaN(Number(f.counted_amount)))) {
    toast('Nhập số thực tế kiểm kê, hoặc đếm theo mệnh giá', 'warning')
    return
  }
  kk.saving = true
  try {
    if (!state.company) state.company = await resolveCompany()
    const payload = {
      doctype: 'Vietnam Cash Count',
      company: state.company,
      account: f.account,
      count_date: f.count_date,
      counted_amount: counted
    }
    if (denomRows.length) payload.denominations = denomRows
    const res = await insertDoc(payload)
    const nm = (res && (res.name || (res.data && res.data.name))) || ''
    toast('Đã tạo phiếu kiểm kê ' + nm + ' (Nháp)', 'success')
    kk.creating = false
    await loadCashCounts()
  } catch (e) {
    toast('Không tạo được phiếu kiểm kê: ' + (e.message || ''), 'danger')
  } finally {
    kk.saving = false
  }
}
// Ghi sổ phiếu kiểm kê Nháp: submit -> on_submit chốt số dư sổ + chênh lệch
// (+ sinh bút toán điều chỉnh nếu phiếu bật create_adjustment).
export async function submitCashCount(name) {
  kk.submitting = name
  try {
    const res = await getDoc('Vietnam Cash Count', name)
    const doc = (res && res.data) || res
    await submitDoc(doc)
    await loadCashCounts()
    toast('Đã ghi sổ phiếu kiểm kê ' + name, 'success')
  } catch (e) {
    toast('Không ghi sổ được phiếu kiểm kê: ' + (e.message || ''), 'danger')
  } finally {
    kk.submitting = ''
  }
}
// In Biên bản kiểm kê quỹ (print format thật của doctype)
export function printCashCount(name) {
  window.open(
    '/printview?doctype=Vietnam%20Cash%20Count&name=' +
      encodeURIComponent(name) +
      '&format=' +
      encodeURIComponent('Bien Ban Kiem Ke Quy'),
    '_blank'
  )
}

// ---------------- Side panel ----------------
export async function openPanel(name) {
  state.panelName = name
  state.panelDoc = null
  state.panelError = ''
  try {
    // WIRE THẬT: getDoc lấy đủ child table accounts để dựng bảng định khoản
    state.panelDoc = await getDoc('Journal Entry', name)
  } catch (e) {
    state.panelError = e.message || 'Không tải được chứng từ'
  }
}
export function closePanel() {
  state.panelName = null
  state.panelDoc = null
  state.panelError = ''
}

// ---------------- Điều hướng ----------------
export function goForm(name, query) {
  router.push({ path: '/tien-mat/phieu' + (name ? '/' + encodeURIComponent(name) : ''), query })
}

// ---------------- Computed dùng chung ----------------
// Kỳ + trạng thái đã lọc server-side; client chỉ còn tìm nhanh (fQ) trên dữ liệu đã tải
// và tách 'khoa'/'cho' khi filter 'all'.
export const filtered = computed(() => {
  const q = norm(state.fQ.trim())
  return state.docs.filter(
    (d) =>
      (state.fStatus === 'all' || d.st === state.fStatus) &&
      (!q || norm(d.so + ' ' + d.dt + ' ' + d.dg + ' ' + d.loai).indexOf(q) >= 0)
  )
})

export const selIds = computed(() => Object.keys(state.sel).filter((k) => state.sel[k]))

export function clearSel() {
  state.sel = {}
}
