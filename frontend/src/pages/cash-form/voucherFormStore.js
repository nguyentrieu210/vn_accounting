// voucherFormStore.js — state + wiring API THẬT cho màn 03 Form phiếu thu/chi
// (port từ design "Toka Kế Toán.dc.html" dòng 599-816 + chiVals() dòng 3305-3396)
// Mọi số liệu đều lấy từ backend: series preview, khóa sổ, bằng chữ, đính kèm,
// audit trail (Version), options loại phiếu (docfield vn_voucher_purpose).
import { reactive, computed, watch } from 'vue'
import { getList, getDoc, insertDoc, callMethod, toast } from '../../api'
import { updateDoc, deleteDoc, uploadFile } from './voucher-api'
import router from '../../router'
import { fmt, norm, docSo, accName, toISODate, fromISODate, toDMYHM, stripHtml } from './voucher-utils'
import { resolveCompany } from '../gl/glUtil'

// ---------------- Danh mục loại phiếu ----------------
// Nhãn tĩnh (config, KHÔNG phải số liệu) — trùng NGUYÊN VĂN options thật của
// docfield Journal Entry.vn_voucher_purpose (setup/fields_cash_bank.py:
// RECEIPT_PURPOSES/PAYMENT_PURPOSES port từ design). Dùng làm fallback khi user
// không có quyền đọc Custom Field; bản chính đọc từ meta thật (loadPurposeOptions).
export const CHI_TYPES = [
  '1. Trả tiền nhà cung cấp',
  '2. Tạm ứng cho nhân viên',
  '3. Chi mua ngoài có hóa đơn',
  '4. Chi mua ngoài không có hóa đơn',
  '5. Trả lương nhân viên',
  '6. Nộp bảo hiểm xã hội',
  '7. Nộp thuế GTGT',
  '8. Nộp thuế khác',
  '9. Trả nợ vay',
  '10. Nộp thuế TNDN tạm tính'
]
export const THU_TYPES = [
  '1. Thu tiền khách hàng',
  '2. Thu hoàn tạm ứng',
  '3. Thu tiền vay',
  '4. Rút tiền gửi về quỹ',
  '5. Thu khác'
]

// Định khoản mặc định theo số thứ tự loại — design loaiMap dòng 3313 (chi) +
// cashGL dòng 3156-3161 (thu). Là RULE nghiệp vụ tĩnh, không phải số liệu.
const LOAI_NO_CHI = { 1: '331', 2: '141', 3: '642', 4: '642', 5: '334', 6: '3383', 7: '33311', 8: '3339', 9: '341', 10: '3334' }
const LOAI_CO_THU = { 1: '131', 2: '141', 3: '341', 4: '112', 5: '711' }

// modeMeta — series/print là config backend thật (fields_cash_bank.py
// NAMING_SERIES_ADDITIONS); số kế tiếp đọc từ get_series_preview (state.nextNo).
export const MODE_META = {
  pc: { title: 'Phiếu chi', bc: 'Tiền mặt', soL: 'Số phiếu chi', pre: 'PC', kind: 'Phiếu chi', series: 'PC-.#####', print: 'Phieu Chi 02-TT' },
  pt: { title: 'Phiếu thu', bc: 'Tiền mặt', soL: 'Số phiếu thu', pre: 'PT', kind: 'Phiếu thu', series: 'PT-.#####', print: 'Phieu Thu 01-TT' }
}

function todayDMY() {
  const d = new Date()
  return `${String(d.getDate()).padStart(2, '0')}/${String(d.getMonth() + 1).padStart(2, '0')}/${d.getFullYear()}`
}

function newRow(mode) {
  // design chiClearRows dòng 3370: {dg:'', no:'331', co:'111'} — phiếu thu đảo lại Nợ 111
  return mode === 'pt'
    ? { dg: '', no: '111', co: '131', tien: 0, dt: '', km: '' }
    : { dg: '', no: '331', co: '111', tien: 0, dt: '', km: '' }
}

// ---------------- State ----------------
export const state = reactive({
  loading: false,
  loadError: '', // lỗi tải chứng từ → màn error + nút thử lại
  saving: false,
  mode: 'pc', // 'pc' | 'pt' (UNC thuộc module Tiền gửi — không đi route này)
  name: null, // Journal Entry name khi sửa chứng từ đã có
  docstatus: 0,
  company: '',
  closingDate: null, // ISO — Company.vn_closing_date từ get_closing_state
  origPostingISO: null, // posting_date đã lưu của chứng từ đang mở (xét khóa sổ)
  nextNo: '', // số chứng từ kế tiếp từ get_series_preview
  nextNoState: 'loading', // 'loading' | 'ok' | 'error'
  so: '',
  ncc: '',
  ten: '',
  diachi: '',
  nguoiNhan: '',
  lydo: '',
  kemTheo: '',
  loai: CHI_TYPES[0],
  ngayHT: todayDMY(),
  ngayCT: todayDMY(),
  rows: [newRow('pc')],
  showTK: true,
  hoverRow: null,
  menuOpen: null, // 'mLk' | 'mLoai' | 'mSave' | null
  picker: null, // { i, field: 'no'|'co'|'km' } — picker đang mở ở ô lưới nào
  leaveModal: false,
  quickAdd: null, // { name, saving } — mini-form thêm nhanh đối tượng (F9)
  dirty: false,
  bangChu: 'Không đồng', // từ api/utils.money_in_words (fallback client khi offline)
  accounts: [], // getList Account (company, is_group:0)
  parties: [], // getList Supplier/Customer cho lookup mã đối tượng
  employee: '', // đối tượng Nhân viên cho dòng TK 141 (tạm ứng) / 334 (phải trả NLĐ)
  employees: [], // getList Employee (status Active) — [{name, employee_name}]
  expenseItems: [], // getList Vietnam Expense Item — picker cột Khoản mục CP
  thuOpts: THU_TYPES.slice(), // options thật từ docfield vn_voucher_purpose
  chiOpts: CHI_TYPES.slice(),
  files: [], // File đính kèm thật của chứng từ
  filesState: 'idle', // 'idle' | 'loading' | 'ok' | 'error' — trạng thái tải danh sách đính kèm
  filesError: '', // thông báo lỗi tải danh sách đính kèm (cho nút thử lại)
  uploading: false, // đang upload tệp lên server
  pendingFiles: [], // tệp chọn trước khi Cất — upload ngay sau khi có name
  docInfo: null // { owner, creation } cho audit trail
})

export const meta = computed(() => MODE_META[state.mode] || MODE_META.pc)
// Khóa sổ THẬT: chứng từ đã lưu có posting_date <= Company.vn_closing_date
export const lockedByClosing = computed(
  () => !!(state.closingDate && state.name && state.origPostingISO && state.origPostingISO <= state.closingDate)
)
export const locked = computed(() => lockedByClosing.value || state.docstatus > 0)
export const loaiOpts = computed(() => (state.mode === 'pt' ? state.thuOpts : state.chiOpts))
// Có dòng nào hạch toán TK 141 (tạm ứng) / 334 (phải trả NLĐ) không → hiện ô Nhân viên.
// JE bắt buộc party cho các TK này (Receivable/Payable) nên cần chọn Nhân viên.
export const hasEmpRow = computed(() =>
  state.rows.some((r) => {
    const no = String(r.no || '')
    const co = String(r.co || '')
    return no.indexOf('141') === 0 || no.indexOf('334') === 0 || co.indexOf('141') === 0 || co.indexOf('334') === 0
  })
)
export const tong = computed(() => state.rows.reduce((a, r) => a + (r.tien || 0), 0))
export const bangChu = computed(() => state.bangChu)
export const closingDMY = computed(() => fromISODate(state.closingDate || ''))

function mark() {
  state.dirty = true
}

// ---------------- "Bằng chữ" — api/utils.money_in_words ----------------
// Debounce theo tổng tiền; fallback thuật toán client (docSo — tính trên số
// THẬT đang nhập, không phải số mẫu) CHỈ khi gọi server thất bại vì mất mạng.
let bangChuTimer = null
let bangChuSeq = 0
watch(tong, (v) => {
  if (bangChuTimer) clearTimeout(bangChuTimer)
  const seq = ++bangChuSeq
  if (!v) {
    state.bangChu = 'Không đồng'
    return
  }
  bangChuTimer = setTimeout(async () => {
    try {
      const s = await callMethod('vn_accounting.api.utils.money_in_words', { amount: v })
      if (seq === bangChuSeq) state.bangChu = String(s || '')
    } catch (e) {
      if (seq === bangChuSeq) state.bangChu = docSo(v)
    }
  }, 350)
})

// ---------------- Số kế tiếp — api/utils.get_series_preview ----------------
async function loadSeriesPreview() {
  state.nextNoState = 'loading'
  state.nextNo = ''
  try {
    const r = await callMethod('vn_accounting.api.utils.get_series_preview', {
      doctype: 'Journal Entry',
      series: meta.value.series
    })
    state.nextNo = (r && r.preview) || ''
    state.nextNoState = state.nextNo ? 'ok' : 'error'
  } catch (e) {
    state.nextNoState = 'error'
  }
}

// ---------------- Khóa sổ — api/utils.get_closing_state ----------------
async function loadClosingState() {
  state.closingDate = null
  if (!state.company) return
  try {
    const r = await callMethod('vn_accounting.api.utils.get_closing_state', { company: state.company })
    state.closingDate = (r && r.closing_date) || null
  } catch (e) {
    // không đọc được trạng thái khóa sổ — backend vẫn chặn khi Cất
    state.closingDate = null
  }
}

// ---------------- Options loại phiếu — đọc docfield thật (1 call, cache) ---
let purposePromise = null
async function loadPurposeOptions() {
  try {
    if (!purposePromise) {
      purposePromise = getList(
        'Custom Field',
        { dt: 'Journal Entry', fieldname: 'vn_voucher_purpose' },
        ['options'],
        1
      )
    }
    const rows = await purposePromise
    const lines = String((rows && rows[0] && rows[0].options) || '')
      .split('\n')
      .map((s) => s.trim())
      .filter(Boolean)
    // Options backend: 5 Thu (đánh số 1-5) rồi 10 Chi (đánh số lại từ 1) rồi
    // options legacy không đánh số — tách 2 nhóm theo chỗ số thứ tự reset về 1.
    const numbered = lines.filter((l) => /^\d+\.\s/.test(l))
    const thu = []
    const chi = []
    let group = thu
    let last = 0
    for (const l of numbered) {
      const n = parseInt(l, 10)
      if (group === thu && n <= last) group = chi
      group.push(l)
      last = n
    }
    if (thu.length && chi.length) {
      state.thuOpts = thu
      state.chiOpts = chi
    }
  } catch (e) {
    // user thường không có quyền đọc Custom Field → giữ nhãn tĩnh (trùng
    // nguyên văn options backend — xem chú thích CHI_TYPES/THU_TYPES)
    purposePromise = null
  }
}

// ---------------- Account index ----------------
function accNoFromName(fullName) {
  const a = state.accounts.find((x) => x.name === fullName)
  if (a && a.account_number) return String(a.account_number)
  return String(fullName || '').split(' - ')[0].trim()
}
function fullNameOf(no) {
  const s = String(no || '').trim()
  if (!s) return null
  const a =
    state.accounts.find((x) => String(x.account_number) === s) ||
    state.accounts.find((x) => x.name.split(' - ')[0].trim() === s)
  return a ? a.name : null
}
// Tên TK hiện ở tooltip ô lưới: ưu tiên Account thật đã load, fallback map design
export function accTitle(no) {
  const s = String(no || '').trim()
  if (!s) return ''
  const a =
    state.accounts.find((x) => String(x.account_number) === s) ||
    state.accounts.find((x) => x.name.split(' - ')[0].trim() === s)
  return a ? s + ' — ' + (a.account_name || a.name) : accName(s)
}

// Danh sách gợi ý cho account picker (tìm theo số hiệu + tên, không dấu)
export function accountMatches(q) {
  const n = norm(String(q || '').trim())
  const list = state.accounts
  const out = !n
    ? list
    : list.filter((a) => norm(String(a.account_number || '') + ' ' + (a.account_name || '') + ' ' + a.name).indexOf(n) >= 0)
  return out.slice(0, 8)
}

// Picker Khoản mục CP — getList Vietnam Expense Item (dimension thật)
export function expenseMatches(q) {
  const n = norm(String(q || '').trim())
  const list = state.expenseItems
  const out = !n
    ? list
    : list.filter((it) => norm(String(it.name) + ' ' + (it.item_name || '')).indexOf(n) >= 0)
  return out.slice(0, 8)
}

// ---------------- Lookup đối tượng (Supplier/Customer) ----------------
function partyDoctype() {
  return state.mode === 'pt' ? 'Customer' : 'Supplier'
}
function partyNameField() {
  return state.mode === 'pt' ? 'customer_name' : 'supplier_name'
}

export const lkItems = computed(() => {
  const q = norm(state.ncc.trim())
  return state.parties
    .filter((p) => !q || norm(p.code + ' ' + p.name).indexOf(q) >= 0)
    .slice(0, 5)
})

async function loadParties() {
  try {
    const rows = await getList(partyDoctype(), {}, ['name', partyNameField()], 50)
    state.parties = (Array.isArray(rows) ? rows : []).map((r) => ({
      code: r.name,
      name: r[partyNameField()] || r.name
    }))
  } catch (e) {
    state.parties = []
    toast('Không tải được danh mục ' + (state.mode === 'pt' ? 'khách hàng' : 'nhà cung cấp') + ': ' + (e.message || ''), 'danger')
  }
}

// Gõ mã → getDoc Supplier/Customer tự điền tên + địa chỉ
export async function fillParty(code, silent) {
  if (!code) return
  try {
    const doc = await getDoc(partyDoctype(), code)
    state.ncc = doc.name
    state.ten = doc[partyNameField()] || doc.name
    state.diachi = stripHtml(doc.primary_address) || state.diachi
    state.menuOpen = null
    if (!silent) toast('Đã điền tên, địa chỉ, người nhận từ danh mục', 'success')
  } catch (e) {
    if (!silent) toast('Không tìm thấy "' + code + '" trong danh mục — F9 để thêm nhanh', 'warning')
  }
}

// Enter/blur ở ô mã: nếu trùng đúng 1 kết quả thì tự điền
export function resolveNcc() {
  const q = state.ncc.trim()
  if (!q) return
  const exact = state.parties.find((p) => p.code.toLowerCase() === q.toLowerCase())
  const items = lkItems.value
  const hit = exact || (items.length === 1 ? items[0] : null)
  if (hit) fillParty(hit.code)
}

// ---------------- Thêm nhanh đối tượng (F9) — insertDoc thật ----------------
export function openQuickAdd() {
  if (locked.value) return
  state.menuOpen = null
  state.quickAdd = { name: state.ncc.trim(), saving: false }
}
export function closeQuickAdd() {
  state.quickAdd = null
}
export async function quickAddSave() {
  if (!state.quickAdd || state.quickAdd.saving) return
  const nm = (state.quickAdd.name || '').trim()
  const isThu = state.mode === 'pt'
  if (!nm) {
    toast('Nhập tên ' + (isThu ? 'khách hàng' : 'nhà cung cấp') + ' trước khi thêm', 'warning')
    return
  }
  state.quickAdd.saving = true
  try {
    const doc = await insertDoc(
      isThu ? { doctype: 'Customer', customer_name: nm } : { doctype: 'Supplier', supplier_name: nm }
    )
    state.parties.unshift({ code: doc.name, name: nm })
    state.quickAdd = null
    await fillParty(doc.name, true)
    mark()
    toast('Đã thêm nhanh ' + doc.name + ' vào danh mục — không rời form', 'success')
  } catch (e) {
    state.quickAdd.saving = false
    toast('Không thêm được danh mục: ' + (e.message || ''), 'danger')
  }
}

// ---------------- Accounts (picker) ----------------
async function loadAccounts() {
  try {
    const rows = await getList(
      'Account',
      { company: state.company, is_group: 0 },
      ['name', 'account_number', 'account_name'],
      300
    )
    state.accounts = Array.isArray(rows) ? rows : []
  } catch (e) {
    state.accounts = []
    toast('Không tải được danh mục tài khoản: ' + (e.message || ''), 'danger')
  }
}

async function loadExpenseItems() {
  try {
    const rows = await getList('Vietnam Expense Item', { disabled: 0 }, ['name', 'item_name'], 200)
    state.expenseItems = Array.isArray(rows) ? rows : []
  } catch (e) {
    state.expenseItems = []
  }
}

// Danh sách Nhân viên cho ô đối tượng TK 141/334 (JE bắt buộc party cho account
// Receivable/Payable — 141→Receivable, 334→Payable do setup.coa_party_types).
async function loadEmployees() {
  try {
    const rows = await getList('Employee', { status: 'Active' }, ['name', 'employee_name'], 200)
    state.employees = Array.isArray(rows) ? rows : []
  } catch (e) {
    state.employees = []
  }
}

// ---------------- Đính kèm — upload_file + getList File thật ----------------
async function loadFiles(name) {
  state.filesState = 'loading'
  state.filesError = ''
  try {
    const rows = await getList(
      'File',
      { attached_to_doctype: 'Journal Entry', attached_to_name: name },
      ['name', 'file_name', 'file_url', 'file_size'],
      50
    )
    state.files = Array.isArray(rows) ? rows : []
    state.filesState = 'ok'
  } catch (e) {
    state.files = []
    state.filesState = 'error'
    state.filesError = e.message || 'Không tải được danh sách đính kèm'
  }
}

// Nút "thử lại" ở khối đính kèm khi tải danh sách File thất bại
export function retryFiles() {
  if (state.name) loadFiles(state.name)
}

export async function addFiles(fileList) {
  if (locked.value) {
    toast('Chứng từ đang khóa — không thể đính kèm', 'locked')
    return
  }
  const files = Array.from(fileList || [])
  if (!files.length) return
  if (state.name) state.uploading = true
  try {
    for (const f of files) {
      if (f.size > 25 * 1024 * 1024) {
        toast('Tệp "' + f.name + '" vượt giới hạn 25MB', 'warning')
        continue
      }
      if (state.name) {
        try {
          await uploadFile(f, { doctype: 'Journal Entry', docname: state.name })
          toast('Đã đính kèm ' + f.name, 'success')
        } catch (e) {
          toast('Không tải lên được "' + f.name + '": ' + (e.message || ''), 'danger')
        }
      } else {
        // chưa có name — giữ chờ, upload ngay sau khi Cất (không toast giả thành công)
        state.pendingFiles.push(f)
      }
    }
    if (state.name) await loadFiles(state.name)
  } finally {
    state.uploading = false
  }
}

export async function removeFile(f) {
  if (locked.value) {
    toast('Chứng từ đang khóa — không thể gỡ đính kèm', 'locked')
    return
  }
  try {
    await deleteDoc('File', f.name)
    state.files = state.files.filter((x) => x.name !== f.name)
    toast('Đã gỡ ' + (f.file_name || f.name), 'info')
  } catch (e) {
    toast('Không gỡ được đính kèm: ' + (e.message || ''), 'danger')
  }
}

export function removePending(i) {
  state.pendingFiles.splice(i, 1)
}

async function uploadPendingFiles(name) {
  const pend = state.pendingFiles.splice(0)
  for (const f of pend) {
    try {
      await uploadFile(f, { doctype: 'Journal Entry', docname: name })
    } catch (e) {
      toast('Không tải lên được "' + f.name + '": ' + (e.message || ''), 'danger')
    }
  }
  if (pend.length) await loadFiles(name)
}

// ---------------- Audit trail — getList Version thật ----------------
export async function audit() {
  if (!state.name) {
    toast('Chứng từ chưa cất — chưa có lịch sử sửa đổi', 'info')
    return
  }
  try {
    const rows = await getList(
      'Version',
      { ref_doctype: 'Journal Entry', docname: state.name },
      ['name', 'owner', 'creation'],
      100
    )
    const n = Array.isArray(rows) ? rows.length : 0
    const info = state.docInfo || {}
    const created = info.creation ? 'tạo ' + toDMYHM(info.creation) + (info.owner ? ' bởi ' + info.owner : '') : ''
    const edits = n > 0 ? n + ' lần sửa, gần nhất ' + toDMYHM(rows[0].creation) + ' bởi ' + rows[0].owner : 'chưa có lần sửa nào'
    toast('Lịch sử ' + state.name + ': ' + (created ? created + ' · ' : '') + edits, 'info')
  } catch (e) {
    toast('Không tải được lịch sử sửa đổi: ' + (e.message || ''), 'danger')
  }
}

// ---------------- Init / load Journal Entry ----------------
function resetNew(mode) {
  state.name = null
  state.docstatus = 0
  state.origPostingISO = null
  state.so = ''
  state.ncc = ''
  state.ten = ''
  state.diachi = ''
  state.nguoiNhan = ''
  state.lydo = ''
  state.kemTheo = ''
  state.loai = mode === 'pt' ? state.thuOpts[0] : state.chiOpts[0]
  state.ngayHT = todayDMY()
  state.ngayCT = todayDMY()
  state.rows = [newRow(mode)]
  state.employee = ''
  state.menuOpen = null
  state.picker = null
  state.leaveModal = false
  state.quickAdd = null
  state.dirty = false
  state.files = []
  state.filesState = 'idle'
  state.filesError = ''
  state.uploading = false
  state.pendingFiles = []
  state.docInfo = null
  state.bangChu = 'Không đồng'
}

function rowsFromDoc(doc) {
  const accs = doc.accounts || []
  const val = (a, f) => a[f + '_in_account_currency'] || a[f] || 0
  const debits = accs.filter((a) => val(a, 'debit') > 0)
  const credits = accs.filter((a) => val(a, 'credit') > 0)
  if (debits.length && credits.length === 1) {
    // dạng chuẩn phiếu chi/thu: n dòng Nợ + 1 dòng Có gộp → mỗi dòng Nợ = 1 dòng lưới
    const co = accNoFromName(credits[0].account)
    return debits.map((a) => ({
      dg: a.user_remark || doc.user_remark || '',
      no: accNoFromName(a.account),
      co,
      tien: val(a, 'debit'),
      dt: a.party || '',
      km: a.vietnam_expense_item || ''
    }))
  }
  // fallback: JE tự do — mỗi dòng JE 1 dòng lưới (Nợ hoặc Có)
  return accs.map((a) => ({
    dg: a.user_remark || doc.user_remark || '',
    no: val(a, 'debit') > 0 ? accNoFromName(a.account) : '',
    co: val(a, 'credit') > 0 ? accNoFromName(a.account) : '',
    tien: val(a, 'debit') || val(a, 'credit'),
    dt: a.party || '',
    km: a.vietnam_expense_item || ''
  }))
}

// Prefill từ AI panel qua query (?amount=&kind=&party=&remark=)
function applyPrefill(query) {
  if (!query) return
  let used = false
  if (query.party) {
    state.ncc = String(query.party)
    fillParty(state.ncc, true)
    used = true
  }
  if (query.remark) {
    state.lydo = String(query.remark)
    if (state.rows[0]) state.rows[0].dg = state.lydo
    used = true
  }
  if (query.amount) {
    const v = parseInt(String(query.amount).replace(/[^\d]/g, ''), 10)
    if (v && state.rows[0]) {
      state.rows[0].tien = v
      used = true
    }
  }
  if (used) {
    state.dirty = true
    toast('Bản nháp AI đã đổ vào form — kiểm tra rồi Cất', 'info')
  }
}

let lastInitArgs = [null, null] // cho nút "Thử lại" ở màn error

export async function init(routeName, query) {
  lastInitArgs = [routeName, query]
  state.loading = true
  state.loadError = ''
  const q = query || {}
  // ?mode=pt hoặc ?kind=pt/'Phiếu thu' (AI panel) → phiếu thu; mặc định phiếu chi
  state.mode = q.mode === 'pt' || q.kind === 'pt' || q.kind === 'Phiếu thu' ? 'pt' : 'pc'
  resetNew(state.mode)
  state.company = await resolveCompany()
  loadPurposeOptions()
  loadClosingState()
  try {
    if (routeName) {
      const doc = await getDoc('Journal Entry', routeName)
      state.name = doc.name
      state.docstatus = doc.docstatus || 0
      state.mode = doc.vn_voucher_kind === 'Phiếu thu' ? 'pt' : 'pc'
      state.so = doc.name
      state.origPostingISO = doc.posting_date || null
      state.ngayHT = fromISODate(doc.posting_date)
      state.ngayCT = fromISODate(doc.cheque_date || doc.posting_date)
      state.lydo = doc.user_remark || ''
      state.nguoiNhan = doc.vn_counterparty_name || ''
      state.diachi = doc.vn_counterparty_address || ''
      state.kemTheo = doc.vn_attached_docs_count != null ? String(doc.vn_attached_docs_count) : ''
      state.loai = doc.vn_voucher_purpose || (state.mode === 'pt' ? state.thuOpts[0] : state.chiOpts[0])
      state.docInfo = { owner: doc.owner, creation: doc.creation }
      // accounts phải có trước để đổi tên TK đầy đủ → số hiệu
      await Promise.all([loadAccounts(), loadParties(), loadExpenseItems(), loadEmployees()])
      state.rows = rowsFromDoc(doc)
      if (!state.rows.length) state.rows = [newRow(state.mode)]
      // Điền lại đối tượng đã lưu: party Employee (141/334) → ô Nhân viên;
      // party Supplier/Customer → ô mã đối tượng (fillParty).
      const empRow = (doc.accounts || []).find((a) => a.party && a.party_type === 'Employee')
      if (empRow) state.employee = empRow.party
      const withParty = (doc.accounts || []).find((a) => a.party && a.party_type !== 'Employee')
      if (withParty) await fillParty(withParty.party, true)
      loadFiles(doc.name)
      state.dirty = false
    } else {
      await Promise.all([loadAccounts(), loadParties(), loadExpenseItems(), loadEmployees()])
      loadSeriesPreview()
      applyPrefill(q)
    }
  } catch (e) {
    state.loadError = 'Không tải được chứng từ ' + (routeName || '') + ' — ' + (e.message || 'lỗi không xác định')
  } finally {
    state.loading = false
  }
}

export function retryInit() {
  return init(lastInitArgs[0], lastInitArgs[1])
}

// ---------------- Thao tác lưới ----------------
export function addRow() {
  // design chiAddRowDo dòng 3394: dòng mới Nợ 642 / Có 111 (chi); thu: Nợ 111 / Có 711
  state.rows.push(
    state.mode === 'pt'
      ? { dg: '', no: '111', co: '711', tien: 0, dt: '', km: '' }
      : { dg: '', no: '642', co: '111', tien: 0, dt: '', km: '' }
  )
  mark()
}
export function addNote() {
  state.rows.push({ dg: 'Ghi chú: ', no: '', co: '', tien: 0, dt: '', km: '' })
  mark()
}
export function delRow(i) {
  state.rows.splice(i, 1)
  mark()
}
export function clearRows() {
  state.rows = [newRow(state.mode)]
  mark()
}
export function updRow(i, field, val) {
  state.rows[i][field] = val
  mark()
}
export function toggleTK() {
  state.showTK = !state.showTK
  toast(
    state.showTK ? 'Đã hiện cột TK Nợ / TK Có' : 'Đã ẩn cột tài khoản — phù hợp người nhập liệu không rành kế toán',
    'info'
  )
}
export function pickLoai(label) {
  state.loai = label
  state.menuOpen = null
  const num = label.split('.')[0]
  if (state.mode === 'pt') {
    const co = LOAI_CO_THU[num] || '131'
    if (state.rows[0]) state.rows[0].co = co
    toast('Định khoản mặc định: Nợ 111 / Có ' + co, 'info')
  } else {
    const no = LOAI_NO_CHI[num] || '642'
    if (state.rows[0]) state.rows[0].no = no
    toast('Định khoản mặc định: Nợ ' + no + ' / Có 111', 'info')
  }
  mark()
}

// ---------------- Đối tượng công nợ theo tiền tố TK ----------------
// 331x/341x → Supplier (NCC / chủ nợ vay), 131x → Customer, 141x/334x → Employee
// (account_type Receivable/Payable set qua setup/coa_party_types.py — JE BẮT BUỘC
// party trên các TK này). 338x (BHXH, phải trả khác) / 1388 (phải thu khác) gắn
// party Supplier "MỀM": account_type để rỗng (3388/3381/1381 còn dùng cho bút toán
// hệ thống không party) nhưng GL/JE vẫn nhận party trên TK type rỗng, nên khi
// người dùng chọn đối tượng thì bút toán vẫn gắn được để lên sổ công nợ.
function applyParty(row, no, dt) {
  const s = String(no || '')
  if (s.indexOf('331') === 0 && (dt || state.ncc)) {
    row.party_type = 'Supplier'
    row.party = dt || state.ncc
  } else if (s.indexOf('341') === 0 && (dt || state.ncc)) {
    row.party_type = 'Supplier' // chủ nợ (ngân hàng/bên cho vay) quản lý như NCC
    row.party = dt || state.ncc
  } else if (s.indexOf('131') === 0 && (dt || state.ncc)) {
    row.party_type = 'Customer'
    row.party = dt || state.ncc
  } else if ((s.indexOf('141') === 0 || s.indexOf('334') === 0) && (dt || state.employee)) {
    row.party_type = 'Employee'
    row.party = dt || state.employee
  } else if ((s.indexOf('338') === 0 || s.indexOf('1388') === 0) && (dt || state.ncc)) {
    row.party_type = 'Supplier' // cơ quan BHXH/đối tượng phải trả-phải thu khác
    row.party = dt || state.ncc
  }
}

// ---------------- Cất (insert mới / update nháp tại chỗ) ----------------
function buildDoc() {
  const lines = state.rows.filter((r) => (r.tien || 0) > 0)
  if (!lines.length) {
    toast('Chưa có dòng hạch toán nào có số tiền', 'warning')
    return null
  }
  const jeRows = []
  const creditAgg = {} // gộp các dòng Có cùng tài khoản thành 1 dòng JE
  for (const r of lines) {
    if (!r.no || !r.co) {
      toast('Dòng hạch toán thiếu TK Nợ hoặc TK Có', 'warning')
      return null
    }
    const noName = fullNameOf(r.no)
    const coName = fullNameOf(r.co)
    if (!noName || !coName) {
      toast('Không tìm thấy tài khoản ' + (!noName ? r.no : r.co) + ' trong hệ thống tài khoản của ' + state.company, 'danger')
      return null
    }
    const row = {
      account: noName,
      debit_in_account_currency: r.tien,
      credit_in_account_currency: 0,
      user_remark: r.dg || state.lydo
    }
    // Khoản mục CP — Accounting Dimension vietnam_expense_item trên dòng Nợ
    if ((r.km || '').trim()) row.vietnam_expense_item = r.km.trim()
    // Đối tượng công nợ: 331x/341x → Supplier, 131x → Customer, 141x/334x → Employee
    // (JE bắt buộc party cho TK Receivable/Payable — 141/334/341 set qua setup.coa_party_types);
    // 338x/1388 gắn party "mềm" (account_type rỗng — GL/JE vẫn nhận Supplier) khi có đối tượng.
    applyParty(row, r.no, r.dt)
    jeRows.push(row)
    creditAgg[coName] = creditAgg[coName] || { sum: 0, no: r.co, dt: r.dt }
    creditAgg[coName].sum += r.tien
  }
  for (const [coName, agg] of Object.entries(creditAgg)) {
    const row = {
      account: coName,
      debit_in_account_currency: 0,
      credit_in_account_currency: agg.sum,
      user_remark: state.lydo
    }
    applyParty(row, agg.no, agg.dt)
    jeRows.push(row)
  }
  const m = meta.value
  return {
    doctype: 'Journal Entry',
    naming_series: m.series,
    voucher_type: 'Cash Entry',
    company: state.company,
    posting_date: toISODate(state.ngayHT),
    cheque_no: state.so || undefined,
    cheque_date: toISODate(state.ngayCT) || toISODate(state.ngayHT),
    user_remark: state.lydo,
    vn_voucher_kind: m.kind,
    vn_voucher_purpose: state.loai,
    vn_counterparty_name: state.nguoiNhan,
    vn_counterparty_address: state.diachi,
    vn_attached_docs_count: parseInt(state.kemTheo || '0', 10) || 0,
    accounts: jeRows
  }
}

export async function save(after) {
  if (locked.value) {
    toast('Kỳ đã khóa sổ — cần Bỏ khóa sổ để sửa', 'locked')
    return false
  }
  // Chặn ngay ở client khi ngày hạch toán rơi vào kỳ đã khóa (backend cũng chặn)
  const iso = toISODate(state.ngayHT)
  if (state.closingDate && iso && iso <= state.closingDate) {
    toast('Ngày hạch toán ' + state.ngayHT + ' thuộc kỳ đã khóa sổ (đến ' + closingDMY.value + ') — không thể cất', 'locked')
    return false
  }
  if (state.saving) return false
  const doc = buildDoc()
  if (!doc) return false
  state.saving = true
  state.menuOpen = null
  try {
    let res
    let verb
    if (state.name && state.docstatus === 0) {
      // Sửa nháp TẠI CHỖ: PUT /api/resource — không insert bản ghi mới
      const payload = { ...doc }
      delete payload.doctype
      delete payload.naming_series
      res = await updateDoc('Journal Entry', state.name, payload)
      verb = 'Đã cập nhật '
    } else {
      res = await insertDoc(doc)
      verb = 'Đã cất '
    }
    const newName = (res && res.name) || state.name || ''
    state.name = newName
    state.so = newName
    state.origPostingISO = (res && res.posting_date) || iso
    state.docInfo = { owner: (res && res.owner) || (state.docInfo && state.docInfo.owner), creation: (res && res.creation) || (state.docInfo && state.docInfo.creation) }
    state.dirty = false
    if (state.pendingFiles.length) await uploadPendingFiles(newName)
    const m = meta.value
    if (after === 'them') {
      toast(verb + newName + ' — tạo mới ' + m.title.toLowerCase(), 'success')
      resetNew(state.mode)
      loadSeriesPreview()
    } else if (after === 'in') {
      toast(verb + newName + ' — đang mở bản in ' + (state.mode === 'pt' ? '01-TT' : '02-TT'), 'success')
      window.open(
        '/printview?doctype=Journal%20Entry&name=' + encodeURIComponent(newName) + '&format=' + encodeURIComponent(m.print),
        '_blank'
      )
    } else if (after === 'dong') {
      toast(verb + m.title.toLowerCase() + ' ' + newName, 'success')
      router.push('/tien-mat')
    } else {
      toast(verb + m.title.toLowerCase() + ' ' + newName, 'success')
    }
    return true
  } catch (e) {
    toast('Không cất được chứng từ: ' + (e.message || ''), 'danger')
    return false
  } finally {
    state.saving = false
  }
}

// ---------------- Điều hướng ----------------
export function goList() {
  router.push('/tien-mat')
}
export function tryLeave() {
  if (locked.value || !state.dirty) {
    goList()
    return
  }
  state.leaveModal = true
}
export function leaveDiscard() {
  state.leaveModal = false
  state.dirty = false
  goList()
  toast('Đã bỏ thay đổi', 'info')
}
export async function leaveSave() {
  state.leaveModal = false
  const ok = await save()
  if (ok) goList()
}

export { fmt, mark }
