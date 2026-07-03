// bankVoucherStore.js — WIRE THẬT chứng từ tiền gửi (Ủy nhiệm chi / Báo có).
// Sửa lỗi cũ: nút "Thu/Chi tiền gửi" điều hướng NHẦM sang form phiếu thu/chi TIỀN MẶT
// (Journal Entry định khoản 111). Nay tạo Payment Entry đúng nghiệp vụ:
//   - UNC (chi tiền gửi): payment_type=Pay, paid_from = TK 112 đã chọn, party=Supplier
//     → ERPNext tự điền TK có công nợ (331). Bút toán: Nợ 331 / Có 112.
//   - Báo có (thu tiền gửi): payment_type=Receive, paid_to = TK 112, party=Customer
//     → Nợ 112 / Có 131.
// Chứng từ là Payment Entry (đúng thiết kế ARCHITECTURE + fields_cash_bank.py: series
// UNC-.#####, vn_payment_method) nên hiện ngay trong danh sách Tiền gửi (BankPage lọc PE).
import { reactive } from 'vue'
import { getList, insertDoc, submitDoc, toast } from '../../api.js'
import { isoDate } from '../../lib/format.js'
import { resolveCompany } from '../gl/glUtil.js'

export const bv = reactive({
  open: false,
  company: '',
  mode: 'unc', // 'unc' = Ủy nhiệm chi (Pay) | 'bc' = Báo có / thu tiền gửi (Receive) | 'nb' = Chuyển tiền nội bộ (Internal Transfer)
  defLoading: false,
  defError: '',
  bankAccounts: [], // [{name, account_number, account_name}] — TK 112 chi tiết
  parties: [], // [{name, label}] — Supplier (unc) / Customer (bc)
  // Giá trị nhập
  bankAccount: '', // TK 112 nguồn (paid_from khi chi / nội bộ) hoặc đích (paid_to khi thu)
  bankAccountTo: '', // TK 112 đích — chỉ dùng khi Chuyển tiền nội bộ
  party: '',
  amount: 0,
  postingDate: isoDate(new Date()),
  referenceNo: '',
  remarks: '',
  saving: false
})

export const isPay = () => bv.mode === 'unc'
export const isInternal = () => bv.mode === 'nb'
const partyDoctype = () => (isPay() ? 'Supplier' : 'Customer')
const partyNameField = () => (isPay() ? 'supplier_name' : 'customer_name')

export const bvTitle = () =>
  isInternal()
    ? 'Chuyển tiền nội bộ giữa các tài khoản ngân hàng'
    : isPay()
      ? 'Ủy nhiệm chi — chi tiền gửi (Có 112)'
      : 'Báo có — thu tiền gửi (Nợ 112)'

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
    // Chuyển tiền nội bộ không cần đối tượng (party) — bỏ qua tải danh mục NCC/KH
    if (isInternal()) {
      bv.parties = []
    } else {
      const parties = await getList(partyDoctype(), {}, ['name', partyNameField()], 100)
      bv.parties = (Array.isArray(parties) ? parties : []).map((p) => ({
        name: p.name,
        label: p[partyNameField()] || p.name
      }))
    }
    // Ưu tiên TK ngân hàng đang lọc ở màn Tiền gửi; nếu không có thì TK 112 đầu tiên
    const preselectValid = preselectBank && bv.bankAccounts.some((b) => b.name === preselectBank)
    bv.bankAccount = preselectValid
      ? preselectBank
      : (bv.bankAccounts[0] && bv.bankAccounts[0].name) || ''
    // TK đích mặc định (nội bộ): TK 112 đầu tiên khác TK nguồn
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
  bv.postingDate = isoDate(new Date())
  bv.defError = ''
  await loadDefaults(bankAccount)
}

export function closeBankVoucher() {
  if (bv.saving) return
  bv.open = false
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

  // ---- Chuyển tiền nội bộ: Payment Entry Internal Transfer (112 → 112), không party ----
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
      reference_no: (bv.referenceNo || '').trim() || 'CTNB ' + bv.postingDate,
      reference_date: bv.postingDate,
      vn_payment_method: 'Ủy nhiệm chi',
      naming_series: 'UNC-.#####',
      remarks: bv.remarks || bvTitle()
    }
  }

  if (!bv.party) {
    toast('Chọn ' + (isPay() ? 'nhà cung cấp' : 'khách hàng') + ' trước khi cất', 'warning')
    return null
  }
  const pe = {
    doctype: 'Payment Entry',
    payment_type: isPay() ? 'Pay' : 'Receive',
    company: bv.company,
    posting_date: bv.postingDate,
    party_type: partyDoctype(),
    party: bv.party,
    paid_amount: amount,
    received_amount: amount,
    source_exchange_rate: 1,
    target_exchange_rate: 1,
    // ERPNext bắt buộc reference_no + reference_date khi chứng từ liên quan TK ngân hàng
    reference_no: (bv.referenceNo || '').trim() || 'UNC ' + bv.postingDate,
    reference_date: bv.postingDate,
    vn_payment_method: 'Ủy nhiệm chi',
    naming_series: 'UNC-.#####',
    remarks: bv.remarks || bvTitle()
  }
  // Chỉ set phía ngân hàng (TK 112 đã chọn); ERPNext tự điền phía công nợ (331/131) từ party.
  if (isPay()) pe.paid_from = bv.bankAccount
  else pe.paid_to = bv.bankAccount
  return pe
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
