// bankVoucherStore.js — WIRE THẬT chứng từ tiền gửi (Ủy nhiệm chi / Báo có / Chuyển nội bộ).
// Sửa lỗi cũ: nút "Thu/Chi tiền gửi" điều hướng NHẦM sang form phiếu thu/chi TIỀN MẶT
// (Journal Entry định khoản 111). Nay tạo đúng chứng từ qua ngân hàng:
//
//   Loại lý do CHI (UNC — 10 loại) và THU (Báo có — 4 loại) theo danh mục
//   Payment Entry.vn_voucher_purpose (setup/fields_cash_bank.py: BANK_PURPOSE_OPTIONS).
//   Định khoản theo bảng map loại→TK (UNC_PURPOSES/BC_PURPOSES bên dưới):
//     • Lý do gắn công nợ chuẩn (1. Trả NCC → 331 / 1. Thu KH → 131): tạo
//       PAYMENT ENTRY (payment_type Pay/Receive, party Supplier/Customer) để còn
//       cấn trừ hóa đơn — Nợ 331/Có 112 hoặc Nợ 112/Có 131.
//     • Các lý do còn lại (vay 341, tạm ứng 141, lương 334, thuế 3334, nội bộ 1368,
//       cho vay 1288, chi/thu khác): tạo JOURNAL ENTRY (voucher_type Bank Entry)
//       Nợ <TK lý do>/Có 112 (chi) hoặc Nợ 112/Có <TK lý do> (thu); TK Receivable/
//       Payable (141/334/341-leaf/131) gắn party đúng (Employee/Supplier/Customer).
//   Cả hai đều gắn vn_voucher_purpose + vn_payment_method; cất là ghi sổ ngay (MISA).
//   Chuyển tiền nội bộ (nb): Payment Entry Internal Transfer 112→112, không party.
import { reactive } from 'vue'
import { getList, insertDoc, submitDoc, toast } from '../../api.js'
import { isoDate } from '../../lib/format.js'
import { resolveCompany } from '../gl/glUtil.js'

// Danh mục 10 loại lý do CHI (UNC) — map loại → TK Nợ + đối tượng (party doctype).
// Khớp UNC_PAYMENT_PURPOSES trong setup/fields_cash_bank.py (đúng thứ tự/nguyên văn).
// pe=true ⇒ dùng Payment Entry (cấn trừ công nợ); còn lại ⇒ Journal Entry.
const UNC_PURPOSES = [
  { code: '1. Trả tiền nhà cung cấp (không theo hóa đơn)', acc: '331', party: 'Supplier', pe: true },
  { code: '2. Trả các khoản vay', acc: '341', party: 'Supplier' },
  { code: '3. Tạm ứng cho nhân viên', acc: '141', party: 'Employee' },
  { code: '4. Chi mua ngoài có hóa đơn', acc: '642' },
  { code: '5. Trả lương tạm ứng cho nhân viên', acc: '334', party: 'Employee' },
  { code: '6. Trả lương nhân viên', acc: '334', party: 'Employee' },
  { code: '7. Chuyển tiền cho chi nhánh khác', acc: '1368' },
  { code: '8. Chi cho vay', acc: '1288' },
  { code: '9. Chi khác', acc: '642' },
  { code: '10. Nộp thuế TNDN tạm tính', acc: '3334' }
]

// Danh mục 4 loại lý do THU (Báo có) — map loại → TK Có + đối tượng.
const BC_PURPOSES = [
  { code: '1. Thu tiền khách hàng', acc: '131', party: 'Customer', pe: true },
  { code: '2. Thu hoàn tạm ứng', acc: '141', party: 'Employee' },
  { code: '3. Thu tiền vay', acc: '341', party: 'Supplier' },
  { code: '4. Thu khác', acc: '711' }
]

const PAYMENT_METHODS = ['Ủy nhiệm chi', 'Séc', 'Tiền mặt', 'Khác']

export const bv = reactive({
  open: false,
  company: '',
  mode: 'unc', // 'unc' = Ủy nhiệm chi (chi) | 'bc' = Báo có (thu) | 'nb' = Chuyển tiền nội bộ
  defLoading: false,
  defError: '',
  bankAccounts: [], // [{name, account_number, account_name}] — TK 112 chi tiết
  suppliers: [],
  customers: [],
  employees: [],
  leafByNumber: {}, // { '141': 'name TK', '341': 'leaf name', ... } — TK hạch toán (is_group=0)
  // Giá trị nhập
  purpose: '', // vn_voucher_purpose (mã lý do đang chọn)
  paymentMethod: 'Ủy nhiệm chi',
  bankAccount: '', // TK 112 nguồn (chi/nội bộ) hoặc đích (thu)
  bankAccountTo: '', // TK 112 đích — chỉ Chuyển nội bộ
  party: '',
  amount: 0,
  postingDate: isoDate(new Date()),
  referenceNo: '',
  remarks: '',
  saving: false
})

export const isPay = () => bv.mode === 'unc'
export const isInternal = () => bv.mode === 'nb'

// Danh mục lý do theo chiều hiện tại (chi/thu). Nội bộ không có lý do.
export const purposeCatalog = () => (isPay() ? UNC_PURPOSES : isInternal() ? [] : BC_PURPOSES)
export const paymentMethods = () => PAYMENT_METHODS
const currentPurpose = () => purposeCatalog().find((p) => p.code === bv.purpose) || null

// Đối tượng của lý do đang chọn (Supplier/Customer/Employee) — quyết định danh sách party hiển thị.
export const purposePartyType = () => {
  const p = currentPurpose()
  return p ? p.party || '' : ''
}
export const partyOptions = () => {
  const t = purposePartyType()
  if (t === 'Supplier') return bv.suppliers
  if (t === 'Customer') return bv.customers
  if (t === 'Employee') return bv.employees
  return []
}
export const partyLabel = () => {
  const t = purposePartyType()
  return t === 'Supplier' ? 'Nhà cung cấp' : t === 'Customer' ? 'Khách hàng' : t === 'Employee' ? 'Nhân viên' : 'Đối tượng'
}

export const bvTitle = () =>
  isInternal()
    ? 'Chuyển tiền nội bộ giữa các tài khoản ngân hàng'
    : isPay()
      ? 'Ủy nhiệm chi — chi tiền gửi (Có 112)'
      : 'Báo có — thu tiền gửi (Nợ 112)'

// Định khoản dự kiến (hiển thị dưới form) theo lý do đang chọn.
export const previewEntry = () => {
  if (isInternal()) return 'Nợ 112 (nhận) / Có 112 (chuyển)'
  const p = currentPurpose()
  if (!p) return isPay() ? 'Nợ … / Có 112' : 'Nợ 112 / Có …'
  return isPay() ? `Nợ ${p.acc} / Có 112` : `Nợ 112 / Có ${p.acc}`
}

async function loadLeafAccounts(numbers) {
  // Tra TK hạch toán (is_group=0) theo số hiệu; TK tổng hợp (vd 341) → lấy leaf con đầu tiên.
  const map = {}
  for (const num of numbers) {
    let rows = await getList(
      'Account',
      { company: bv.company, account_number: num, is_group: 0 },
      ['name', 'account_number'],
      1
    )
    if ((!rows || !rows.length) && num) {
      // TK tổng hợp: lấy TK con hạch toán đầu tiên (account_number bắt đầu bằng num)
      rows = await getList(
        'Account',
        { company: bv.company, account_number: ['like', num + '%'], is_group: 0 },
        ['name', 'account_number'],
        1
      )
    }
    if (rows && rows.length) map[num] = rows[0].name
  }
  return map
}

async function loadDefaults(preselectBank) {
  bv.defLoading = true
  bv.defError = ''
  try {
    if (!bv.company) bv.company = await resolveCompany()
    const banks = await getList(
      'Account',
      { company: bv.company, account_type: 'Bank', is_group: 0, disabled: 0 },
      ['name', 'account_number', 'account_name'],
      50
    )
    bv.bankAccounts = Array.isArray(banks) ? banks : []
    if (isInternal()) {
      bv.suppliers = bv.customers = bv.employees = []
      bv.leafByNumber = {}
    } else {
      // Tải cả 3 danh mục đối tượng để đổi lý do không phải tải lại; + TK hạch toán các lý do.
      const [sup, cus, emp] = await Promise.all([
        getList('Supplier', {}, ['name', 'supplier_name'], 200),
        getList('Customer', {}, ['name', 'customer_name'], 200),
        getList('Employee', { status: 'Active' }, ['name', 'employee_name'], 200)
      ])
      bv.suppliers = (sup || []).map((p) => ({ name: p.name, label: p.supplier_name || p.name }))
      bv.customers = (cus || []).map((p) => ({ name: p.name, label: p.customer_name || p.name }))
      bv.employees = (emp || []).map((p) => ({ name: p.name, label: p.employee_name || p.name }))
      const nums = [...new Set(purposeCatalog().map((p) => p.acc))]
      bv.leafByNumber = await loadLeafAccounts(nums)
    }
    const preselectValid = preselectBank && bv.bankAccounts.some((b) => b.name === preselectBank)
    bv.bankAccount = preselectValid ? preselectBank : (bv.bankAccounts[0] && bv.bankAccounts[0].name) || ''
    if (isInternal()) {
      const other = bv.bankAccounts.find((b) => b.name !== bv.bankAccount)
      bv.bankAccountTo = other ? other.name : ''
    }
  } catch (e) {
    bv.defError = e.message || 'Không tải được danh mục tài khoản ngân hàng / đối tượng'
  } finally {
    bv.defLoading = false
  }
}

export async function openBankVoucher(mode, bankAccount) {
  bv.open = true
  bv.mode = mode === 'bc' ? 'bc' : mode === 'nb' ? 'nb' : 'unc'
  bv.saving = false
  bv.party = ''
  bv.bankAccountTo = ''
  bv.amount = 0
  bv.remarks = ''
  bv.referenceNo = ''
  bv.paymentMethod = 'Ủy nhiệm chi'
  bv.postingDate = isoDate(new Date())
  bv.defError = ''
  await loadDefaults(bankAccount)
  // Mặc định chọn lý do đầu tiên của chiều tương ứng.
  const cat = purposeCatalog()
  bv.purpose = cat.length ? cat[0].code : ''
}

export function closeBankVoucher() {
  if (bv.saving) return
  bv.open = false
}

// Khi đổi lý do: reset đối tượng đã chọn (vì loại đối tượng có thể đổi).
export function onPurposeChange() {
  bv.party = ''
}

function commonRefs(defaultPrefix) {
  return {
    reference_no: (bv.referenceNo || '').trim() || defaultPrefix + ' ' + bv.postingDate,
    reference_date: bv.postingDate
  }
}

function buildDoc() {
  if (!bv.bankAccount) {
    toast('Chọn tài khoản ngân hàng (TK 112) trước khi cất', 'warning')
    return null
  }
  const amount = Number(bv.amount) || 0
  if (!(amount > 0)) {
    toast('Số tiền phải lớn hơn 0', 'warning')
    return null
  }

  // ---- Chuyển tiền nội bộ: Payment Entry Internal Transfer (112 → 112) ----
  if (isInternal()) {
    if (!bv.bankAccountTo) {
      toast('Chọn tài khoản ngân hàng nhận (TK 112 đích) trước khi cất', 'warning')
      return null
    }
    if (bv.bankAccountTo === bv.bankAccount) {
      toast('Tài khoản nguồn và tài khoản nhận phải khác nhau', 'warning')
      return null
    }
    return {
      doctype: 'Payment Entry',
      payment_type: 'Internal Transfer',
      company: bv.company,
      posting_date: bv.postingDate,
      paid_from: bv.bankAccount,
      paid_to: bv.bankAccountTo,
      paid_amount: amount,
      received_amount: amount,
      source_exchange_rate: 1,
      target_exchange_rate: 1,
      ...commonRefs('CTNB'),
      vn_payment_method: bv.paymentMethod || 'Ủy nhiệm chi',
      naming_series: 'UNC-.#####',
      remarks: bv.remarks || bvTitle()
    }
  }

  const p = currentPurpose()
  if (!p) {
    toast('Chọn loại lý do ' + (isPay() ? 'chi' : 'thu') + ' trước khi cất', 'warning')
    return null
  }
  const needsParty = !!p.party
  if (needsParty && !bv.party) {
    toast('Chọn ' + partyLabel().toLowerCase() + ' trước khi cất', 'warning')
    return null
  }

  // ---- Lý do công nợ chuẩn (Trả NCC/Thu KH) → Payment Entry để cấn trừ hóa đơn ----
  if (p.pe) {
    const pe = {
      doctype: 'Payment Entry',
      payment_type: isPay() ? 'Pay' : 'Receive',
      company: bv.company,
      posting_date: bv.postingDate,
      party_type: p.party,
      party: bv.party,
      paid_amount: amount,
      received_amount: amount,
      source_exchange_rate: 1,
      target_exchange_rate: 1,
      ...commonRefs(isPay() ? 'UNC' : 'BC'),
      vn_payment_method: bv.paymentMethod || 'Ủy nhiệm chi',
      vn_voucher_purpose: bv.purpose,
      naming_series: 'UNC-.#####',
      remarks: bv.remarks || bvTitle()
    }
    if (isPay()) pe.paid_from = bv.bankAccount
    else pe.paid_to = bv.bankAccount
    return pe
  }

  // ---- Các lý do còn lại → Journal Entry (Bank Entry) Nợ/Có 112 ----
  const leaf = bv.leafByNumber[p.acc]
  if (!leaf) {
    toast('Không tìm thấy tài khoản hạch toán ' + p.acc + ' trong hệ thống tài khoản', 'danger')
    return null
  }
  // Dòng TK lý do (Receivable/Payable thì gắn party) + dòng TK ngân hàng 112.
  const purposeRow = { account: leaf }
  if (needsParty) {
    purposeRow.party_type = p.party
    purposeRow.party = bv.party
  }
  if (isPay()) {
    purposeRow.debit_in_account_currency = amount
  } else {
    purposeRow.credit_in_account_currency = amount
  }
  const bankRow = { account: bv.bankAccount }
  if (isPay()) bankRow.credit_in_account_currency = amount
  else bankRow.debit_in_account_currency = amount

  const refs = commonRefs(isPay() ? 'UNC' : 'BC')
  // Lý do ngân hàng ghi vào user_remark (field Select vn_voucher_purpose của Journal
  // Entry chỉ chứa bộ lý do phiếu TIỀN MẶT — không set để tránh lỗi validate + lẫn dropdown).
  return {
    doctype: 'Journal Entry',
    voucher_type: 'Bank Entry',
    company: bv.company,
    posting_date: bv.postingDate,
    cheque_no: refs.reference_no,
    cheque_date: refs.reference_date,
    vn_payment_method: bv.paymentMethod || 'Ủy nhiệm chi',
    user_remark: bv.purpose + ' — ' + (bv.remarks || bvTitle()),
    accounts: [purposeRow, bankRow]
  }
}

// Cất và ghi sổ (insert + submit) — chứng từ tiền gửi luôn ghi sổ ngay như MISA.
export async function saveBankVoucher(onSaved) {
  if (bv.saving) return null
  const doc = buildDoc()
  if (!doc) return null
  bv.saving = true
  try {
    const inserted = await insertDoc(doc)
    let name = (inserted && inserted.name) || ''
    try {
      const sub = await submitDoc({ ...inserted })
      name = (sub && sub.name) || name
      toast(
        (isInternal()
          ? 'Đã ghi sổ Chuyển tiền nội bộ '
          : isPay()
            ? 'Đã ghi sổ Ủy nhiệm chi '
            : 'Đã ghi sổ chứng từ thu tiền gửi ') + name,
        'success'
      )
    } catch (e) {
      toast('Đã cất nháp ' + name + ' nhưng ghi sổ lỗi: ' + (e.message || ''), 'danger')
      if (typeof onSaved === 'function') onSaved()
      return name
    }
    bv.open = false
    if (typeof onSaved === 'function') onSaved()
    return name
  } catch (e) {
    toast('Không cất được chứng từ tiền gửi: ' + (e.message || ''), 'danger')
    return null
  } finally {
    bv.saving = false
  }
}
