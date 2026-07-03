// openingImportStore.js — wizard 4 bước nhập SỐ DƯ BAN ĐẦU từ Excel (CÓ HOÀN TÁC).
// Gọi API THẬT vn_accounting.api.import_opening.* (đọc shape trả về từ
// C:/Toka/vn_accounting/vn_accounting/api/import_opening.py — KHÔNG đoán):
//   get_opening_template → preview_opening → validate_opening_rows
//   → import_opening_balances (1 Journal Entry is_opening) → undo_opening_import.
import { reactive } from 'vue'
import { callMethod, toast } from '../../api.js'
import { isoDate } from '../../lib/format.js'
import { uploadXlsx } from '../import/wizardApi.js'
import { resolveCompany } from '../gl/glUtil.js'

const BASE = 'vn_accounting.api.import_opening.'

// Field hệ thống cho bước ghép cột — bám OPENING_FIELDS backend
export const OPENING_FIELD_OPTIONS = [
  { fieldname: 'account', label: 'Số tài khoản', reqd: 1 },
  { fieldname: 'party_type', label: 'Loại đối tượng' },
  { fieldname: 'party', label: 'Mã đối tượng' },
  { fieldname: 'opening_debit', label: 'Dư Nợ' },
  { fieldname: 'opening_credit', label: 'Dư Có' },
  { fieldname: 'remark', label: 'Diễn giải' }
]

export const oi = reactive({
  open: false,
  step: 1, // 1 tệp | 2 ghép cột | 3 kiểm tra | 4 ghi sổ/kết quả
  company: '',
  busy: false,
  error: '',
  // bước 1
  fileUrl: '',
  fileName: '',
  // bước 2 (preview_opening)
  columns: [],
  rows: [],
  totalRows: 0,
  mapping: {}, // {tên cột Excel → fieldname}
  // bước 3 (validate_opening_rows)
  check: null, // {rows, total, ok, error, total_debit, total_credit, difference, counter_account}
  // bước 4 (import_opening_balances)
  postingDate: isoDate(new Date()),
  result: null, // {journal_entry, total_debit, total_credit, line_count, counter_account, counter_amount}
  undone: false
})

export async function openOpeningImport() {
  oi.open = true
  oi.step = 1
  oi.busy = false
  oi.error = ''
  oi.fileUrl = ''
  oi.fileName = ''
  oi.columns = []
  oi.rows = []
  oi.totalRows = 0
  oi.mapping = {}
  oi.check = null
  oi.postingDate = isoDate(new Date())
  oi.result = null
  oi.undone = false
  if (!oi.company) {
    try {
      oi.company = await resolveCompany()
    } catch (e) {
      oi.error = e.message || 'Không xác định được công ty'
    }
  }
}

export function closeOpeningImport() {
  if (oi.busy) return
  oi.open = false
}

// Bước 1a — tải file Excel mẫu thật từ backend
export async function downloadTemplate() {
  if (oi.busy) return
  oi.busy = true
  try {
    const res = await callMethod(BASE + 'get_opening_template', {})
    if (res && res.file_url) window.open(res.file_url, '_blank', 'noopener')
  } catch (e) {
    toast('Không tải được file mẫu: ' + (e.message || ''), 'danger')
  } finally {
    oi.busy = false
  }
}

// Bước 1b — upload .xlsx + xem trước + gợi ý mapping → sang bước 2
export async function pickFile(file) {
  if (!file || oi.busy) return
  oi.busy = true
  oi.error = ''
  try {
    const up = await uploadXlsx(file)
    oi.fileUrl = (up && up.file_url) || ''
    oi.fileName = (up && up.file_name) || file.name
    const pv = await callMethod(BASE + 'preview_opening', { file_url: oi.fileUrl, limit: 8 })
    oi.columns = (pv && pv.columns) || []
    oi.rows = (pv && pv.rows) || []
    oi.totalRows = (pv && pv.total_rows) || 0
    oi.mapping = { ...((pv && pv.suggested_mapping) || {}) }
    oi.step = 2
  } catch (e) {
    oi.error = e.message || 'Không đọc được file Excel'
  } finally {
    oi.busy = false
  }
}

// Bước 2 → 3 — kiểm tra toàn bộ dòng (KHÔNG ghi DB)
export async function runValidate() {
  if (oi.busy) return
  const mapped = Object.values(oi.mapping).filter(Boolean)
  if (!mapped.includes('account')) {
    toast('Chưa ghép cột bắt buộc: Số tài khoản', 'warning')
    return
  }
  if (!mapped.includes('opening_debit') && !mapped.includes('opening_credit')) {
    toast('Chưa ghép cột Dư Nợ / Dư Có', 'warning')
    return
  }
  oi.busy = true
  oi.error = ''
  try {
    oi.check = await callMethod(BASE + 'validate_opening_rows', {
      company: oi.company,
      file_url: oi.fileUrl,
      mapping: oi.mapping
    })
    oi.step = 3
  } catch (e) {
    oi.error = e.message || 'Không kiểm tra được file'
  } finally {
    oi.busy = false
  }
}

// Bước 3 → 4 — ghi sổ: tạo 1 Journal Entry is_opening='Yes'
export async function runImport(onSaved) {
  if (oi.busy) return
  if (!oi.check || oi.check.error > 0) {
    toast('File còn dòng lỗi — sửa file rồi kiểm tra lại trước khi ghi sổ', 'warning')
    return
  }
  oi.busy = true
  oi.error = ''
  try {
    oi.result = await callMethod(BASE + 'import_opening_balances', {
      company: oi.company,
      file_url: oi.fileUrl,
      mapping: oi.mapping,
      posting_date: oi.postingDate
    })
    oi.undone = false
    oi.step = 4
    toast('Đã ghi số dư ban đầu — bút toán ' + ((oi.result && oi.result.journal_entry) || ''), 'success')
    if (typeof onSaved === 'function') onSaved()
  } catch (e) {
    oi.error = e.message || 'Không ghi được số dư ban đầu'
  } finally {
    oi.busy = false
  }
}

// Hoàn tác — hủy + xóa Journal Entry vừa tạo
export async function runUndo(onSaved) {
  if (oi.busy || !oi.result || oi.undone) return
  oi.busy = true
  try {
    await callMethod(BASE + 'undo_opening_import', { journal_entry: oi.result.journal_entry })
    oi.undone = true
    toast('Đã hoàn tác bút toán mở sổ ' + oi.result.journal_entry, 'success')
    if (typeof onSaved === 'function') onSaved()
  } catch (e) {
    toast('Không hoàn tác được: ' + (e.message || ''), 'danger')
  } finally {
    oi.busy = false
  }
}
