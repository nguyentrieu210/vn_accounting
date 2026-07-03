// payByInvoiceStore.js — WIRE THẬT "Trả tiền theo hóa đơn" / "Thu tiền theo hóa đơn".
// MISA AMIS: chọn đối tượng (NCC/KH) → liệt kê hóa đơn còn nợ (outstanding) → tick +
// phân bổ số tiền → tạo Payment Entry allocate vào đúng các hóa đơn đó (thay cho việc
// nhập tay Nợ 331 / Có 111 không đối trừ được công nợ chi tiết).
//
// Backend: vn_accounting.api.payment.get_outstanding_invoices / create_payment_against_invoices.
import { reactive } from 'vue'
import { callMethod, getList, toast } from '../../api.js'
import { isoDate } from '../../lib/format.js'
import { resolveCompany } from '../gl/glUtil.js'

export const pbi = reactive({
  open: false,
  company: '',
  partyType: 'Supplier', // 'Supplier' = trả NCC (Pay) | 'Customer' = thu KH (Receive)
  mode: 'cash', // 'cash' = tiền mặt (TK 111) | 'bank' = chuyển khoản (TK 112)
  // Danh mục
  partyLoading: false,
  parties: [], // [{name, label}]
  party: '',
  // Hóa đơn còn nợ + phân bổ
  invLoading: false,
  invError: '',
  invoices: [], // [{name, posting_date, grand_total, outstanding, sel, alloc}]
  // Nhập chung
  postingDate: isoDate(new Date()),
  referenceNo: '',
  saving: false
})

export const isPay = () => pbi.partyType === 'Supplier'
export const pbiTitle = () =>
  isPay() ? 'Trả tiền theo hóa đơn (chi cho NCC)' : 'Thu tiền theo hóa đơn (thu của KH)'

const partyNameField = () => (isPay() ? 'supplier_name' : 'customer_name')

// Tổng đã phân bổ (chỉ dòng đang tick) — hiển thị footer + gửi lên server.
export function allocatedTotal() {
  return pbi.invoices.reduce((s, r) => s + (r.sel ? Number(r.alloc) || 0 : 0), 0)
}
export function selectedCount() {
  return pbi.invoices.filter((r) => r.sel).length
}

async function loadParties() {
  pbi.partyLoading = true
  try {
    const rows = await getList(pbi.partyType, {}, ['name', partyNameField()], 500)
    pbi.parties = (Array.isArray(rows) ? rows : []).map((p) => ({
      name: p.name,
      label: p[partyNameField()] || p.name
    }))
  } catch (e) {
    pbi.parties = []
    toast('Không tải được danh mục đối tượng: ' + (e.message || ''), 'danger')
  } finally {
    pbi.partyLoading = false
  }
}

// Tải hóa đơn còn nợ của đối tượng đang chọn (gọi khi đổi party).
export async function loadInvoices() {
  pbi.invoices = []
  pbi.invError = ''
  if (!pbi.party) return
  pbi.invLoading = true
  try {
    const rows = await callMethod(
      'vn_accounting.api.payment.get_outstanding_invoices',
      { company: pbi.company, party_type: pbi.partyType, party: pbi.party }
    )
    pbi.invoices = (Array.isArray(rows) ? rows : []).map((r) => {
      const outstanding = Number(r.outstanding_amount) || 0
      return {
        name: r.name,
        posting_date: r.posting_date,
        due_date: r.due_date,
        grand_total: Number(r.grand_total) || 0,
        outstanding,
        sel: true, // mặc định tick hết
        alloc: outstanding // mặc định phân bổ = số còn nợ
      }
    })
  } catch (e) {
    pbi.invError = e.message || 'Không tải được danh sách hóa đơn còn nợ'
  } finally {
    pbi.invLoading = false
  }
}

// Đổi loại đối tượng NCC/KH — tải lại danh mục + xóa hóa đơn cũ.
export async function setPartyType(t) {
  const next = t === 'Customer' ? 'Customer' : 'Supplier'
  if (pbi.partyType === next) return
  pbi.partyType = next
  pbi.party = ''
  pbi.invoices = []
  pbi.invError = ''
  await loadParties()
}

// Khi user tick/bỏ tick 1 hóa đơn — bỏ tick thì alloc về 0 hiển thị mờ (nhưng giữ số cũ).
export function toggleInvoice(row) {
  row.sel = !row.sel
  if (row.sel && !(Number(row.alloc) > 0)) row.alloc = row.outstanding
}

// Chuẩn hóa số phân bổ: không âm, không vượt số còn nợ.
export function clampAlloc(row) {
  let v = Number(row.alloc) || 0
  if (v < 0) v = 0
  if (v > row.outstanding) v = row.outstanding
  row.alloc = v
  if (v > 0) row.sel = true
}

export async function openPayByInvoice(partyType) {
  pbi.open = true
  pbi.saving = false
  pbi.partyType = partyType === 'Customer' ? 'Customer' : 'Supplier'
  pbi.mode = 'cash'
  pbi.party = ''
  pbi.invoices = []
  pbi.invError = ''
  pbi.referenceNo = ''
  pbi.postingDate = isoDate(new Date())
  if (!pbi.company) pbi.company = await resolveCompany()
  await loadParties()
}

export function closePayByInvoice() {
  if (pbi.saving) return
  pbi.open = false
}

// Tạo + ghi sổ Payment Entry allocate theo các hóa đơn đã tick.
export async function savePayByInvoice(onSaved) {
  if (pbi.saving) return null
  if (!pbi.party) {
    toast('Chọn ' + (isPay() ? 'nhà cung cấp' : 'khách hàng') + ' trước khi cất', 'warning')
    return null
  }
  const allocations = pbi.invoices
    .filter((r) => r.sel && Number(r.alloc) > 0)
    .map((r) => ({ invoice: r.name, amount: Number(r.alloc) }))
  if (!allocations.length) {
    toast('Chọn ít nhất một hóa đơn và nhập số tiền phân bổ > 0', 'warning')
    return null
  }
  if (pbi.mode === 'bank' && !(pbi.referenceNo || '').trim()) {
    toast('Chuyển khoản cần Số UNC / tham chiếu', 'warning')
    return null
  }
  pbi.saving = true
  try {
    const res = await callMethod(
      'vn_accounting.api.payment.create_payment_against_invoices',
      {
        company: pbi.company,
        party_type: pbi.partyType,
        party: pbi.party,
        mode: pbi.mode,
        allocations,
        posting_date: pbi.postingDate,
        reference_no: (pbi.referenceNo || '').trim() || undefined
      }
    )
    const name = (res && res.name) || ''
    toast(
      (isPay() ? 'Đã ghi sổ chứng từ chi ' : 'Đã ghi sổ chứng từ thu ') +
        name +
        ' — đối trừ ' +
        allocations.length +
        ' hóa đơn',
      'success'
    )
    pbi.open = false
    if (typeof onSaved === 'function') onSaved(name)
    return name
  } catch (e) {
    toast('Không cất được chứng từ thanh toán: ' + (e.message || ''), 'danger')
    return null
  } finally {
    pbi.saving = false
  }
}
