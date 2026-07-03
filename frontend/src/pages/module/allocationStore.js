// allocationStore.js — WIRE THẬT màn "Phân bổ chi phí kỳ này" (CCDC + Chi phí trả trước).
// Backend đã có sẵn: get_pending_allocations gom khoản chờ phân bổ + Vietnam Tool
// Allocation Entry (submit → JE Nợ chi phí / Có 242). Trước đây chỉ chạy được ở Frappe
// desk / scheduler; nay có màn SPA để kế toán chủ động phân bổ hàng kỳ.
import { reactive } from 'vue'
import { callMethod, insertDoc, submitDoc, toast } from '../../api.js'
import { isoDate } from '../../lib/format.js'
import { resolveCompany } from '../gl/glUtil.js'

const GET_PENDING =
  'vn_accounting.vn_accounting.doctype.vietnam_tool_allocation_entry.vietnam_tool_allocation_entry.get_pending_allocations'

export const al = reactive({
  open: false,
  company: '',
  postingDate: isoDate(new Date()),
  loading: false,
  error: '',
  rows: [], // [{source_type, source_doctype, source_document, amount, debit_account, credit_account, cost_center}]
  saving: false
})

export const alTotal = () => al.rows.reduce((a, r) => a + (Number(r.amount) || 0), 0)

async function loadPending() {
  al.loading = true
  al.error = ''
  al.rows = []
  try {
    if (!al.company) al.company = await resolveCompany()
    const rows = await callMethod(GET_PENDING, {
      company: al.company,
      posting_date: al.postingDate
    })
    al.rows = Array.isArray(rows) ? rows : []
  } catch (e) {
    al.error = e.message || 'Không tải được khoản chờ phân bổ'
  } finally {
    al.loading = false
  }
}
export function reloadPending() {
  return loadPending()
}

export async function openAllocation() {
  al.open = true
  al.saving = false
  al.error = ''
  al.postingDate = isoDate(new Date())
  await loadPending()
}
export function closeAllocation() {
  if (al.saving) return
  al.open = false
}

export async function saveAllocation(onSaved) {
  if (al.saving) return
  if (!al.rows.length) {
    toast('Không có khoản CCDC / chi phí trả trước nào chờ phân bổ kỳ này', 'warning')
    return
  }
  al.saving = true
  try {
    const doc = {
      doctype: 'Vietnam Tool Allocation Entry',
      company: al.company,
      posting_date: al.postingDate,
      // rows đã đúng field của child Vietnam Tool Allocation Line
      allocations: al.rows.map((r) => ({ ...r }))
    }
    const inserted = await insertDoc(doc)
    let name = (inserted && inserted.name) || ''
    const sub = await submitDoc({ ...inserted })
    name = (sub && sub.name) || name
    const je = (sub && sub.journal_entry) || ''
    toast(
      'Đã ghi sổ phân bổ chi phí ' + name + (je ? ' — bút toán ' + je + ' (Nợ chi phí / Có 242)' : ''),
      'success'
    )
    al.open = false
    if (typeof onSaved === 'function') onSaved()
  } catch (e) {
    toast('Không ghi sổ được phân bổ: ' + (e.message || ''), 'danger')
  } finally {
    al.saving = false
  }
}
