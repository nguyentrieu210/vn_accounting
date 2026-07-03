// advanceSettleStore.js — WIRE THẬT "Quyết toán tạm ứng nhân viên" (MISA AMIS).
// Nghiệp vụ: nhân viên nộp chứng từ chi tiêu → kế toán quyết toán số đã tạm ứng (TK 141):
//   Nợ TK chi phí (627/641/642) / Có 141 (party Employee) phần đã chi;
//   nếu chi < tạm ứng (thừa) → thu hồi tiền: Nợ 111 / Có 141 (party Employee).
// Tổng Có 141 = tổng chi phí + tiền thu hồi = số tạm ứng được tất toán.
//
// Backend: vn_accounting.api.advance.get_employee_advance_defaults /
// get_employee_advance_balance / settle_advance.
import { reactive } from 'vue'
import { callMethod, toast } from '../../api.js'
import { isoDate } from '../../lib/format.js'
import { resolveCompany } from '../gl/glUtil.js'

export const adv = reactive({
  open: false,
  company: '',
  // Danh mục (nạp 1 lần khi mở modal)
  loadingDefaults: false,
  employees: [], // [{name, employee_name}]
  expenseAccounts: [], // [{name, account_number, account_name}]
  refundAccounts: [], // [{name, account_number, account_name}] (TK 111)
  costCenters: [], // [{name}]
  defaultRefundAccount: '',
  defaultCostCenter: '',
  advanceAccount: '', // TK 141 (chỉ để hiển thị định khoản)
  // Nhập
  employee: '',
  settleDate: isoDate(new Date()),
  balance: 0, // số dư tạm ứng còn lại của NV đang chọn
  balanceLoading: false,
  lines: [], // [{account, amount, cost_center, description}]
  refundAmount: 0,
  refundAccount: '',
  saving: false
})

// Tổng chi phí đã nhập (chỉ dòng có amount > 0).
export function expenseTotal() {
  return adv.lines.reduce((s, r) => s + (Number(r.amount) > 0 ? Number(r.amount) : 0), 0)
}
// Tổng quyết toán = tổng chi phí + tiền thu hồi (chính là tổng Có TK 141).
export function settledTotal() {
  return expenseTotal() + (Number(adv.refundAmount) > 0 ? Number(adv.refundAmount) : 0)
}
// Chênh lệch so với số dư tạm ứng (>0: quyết toán vẫn còn dư; <0: quyết toán vượt số tạm ứng).
export function remaining() {
  return Number(adv.balance || 0) - settledTotal()
}

function blankLine() {
  return {
    account: adv.expenseAccounts.length ? adv.expenseAccounts[0].name : '',
    amount: 0,
    cost_center: adv.defaultCostCenter || '',
    description: ''
  }
}

export function addLine() {
  adv.lines.push(blankLine())
}
export function removeLine(idx) {
  adv.lines.splice(idx, 1)
  if (!adv.lines.length) adv.lines.push(blankLine())
}

async function loadDefaults() {
  adv.loadingDefaults = true
  try {
    const d = await callMethod('vn_accounting.api.advance.get_employee_advance_defaults', {
      company: adv.company
    })
    adv.employees = Array.isArray(d?.employees) ? d.employees : []
    adv.expenseAccounts = Array.isArray(d?.expense_accounts) ? d.expense_accounts : []
    adv.refundAccounts = Array.isArray(d?.refund_accounts) ? d.refund_accounts : []
    adv.costCenters = Array.isArray(d?.cost_centers) ? d.cost_centers : []
    adv.defaultRefundAccount = d?.default_refund_account || ''
    adv.defaultCostCenter = d?.default_cost_center || ''
    adv.advanceAccount = d?.advance_account || ''
    adv.refundAccount = adv.defaultRefundAccount
    adv.lines = [blankLine()]
  } catch (e) {
    toast('Không tải được danh mục quyết toán tạm ứng: ' + (e.message || ''), 'danger')
    adv.employees = []
    adv.expenseAccounts = []
    adv.lines = [blankLine()]
  } finally {
    adv.loadingDefaults = false
  }
}

// Tải số dư tạm ứng còn lại của nhân viên đang chọn (gọi khi đổi NV).
export async function loadBalance() {
  adv.balance = 0
  if (!adv.employee) return
  adv.balanceLoading = true
  try {
    const r = await callMethod('vn_accounting.api.advance.get_employee_advance_balance', {
      company: adv.company,
      employee: adv.employee
    })
    adv.balance = Number(r?.balance) || 0
  } catch (e) {
    toast('Không tải được số dư tạm ứng: ' + (e.message || ''), 'danger')
  } finally {
    adv.balanceLoading = false
  }
}

export async function openSettle() {
  adv.open = true
  adv.saving = false
  adv.employee = ''
  adv.balance = 0
  adv.refundAmount = 0
  adv.settleDate = isoDate(new Date())
  if (!adv.company) adv.company = await resolveCompany()
  await loadDefaults()
}

export function closeSettle() {
  if (adv.saving) return
  adv.open = false
}

// Tạo + ghi sổ Journal Entry quyết toán tạm ứng.
export async function doSettle(onSaved) {
  if (adv.saving) return null
  if (!adv.employee) {
    toast('Chọn nhân viên cần quyết toán', 'warning')
    return null
  }
  const expense_lines = adv.lines
    .filter((r) => r.account && Number(r.amount) > 0)
    .map((r) => ({
      account: r.account,
      amount: Number(r.amount),
      cost_center: r.cost_center || undefined,
      description: (r.description || '').trim() || undefined
    }))
  const refund = Number(adv.refundAmount) > 0 ? Number(adv.refundAmount) : 0
  if (!expense_lines.length && refund <= 0) {
    toast('Nhập ít nhất một khoản chi phí hoặc tiền thu hồi > 0', 'warning')
    return null
  }
  if (refund > 0 && !adv.refundAccount) {
    toast('Chọn tài khoản (TK 111) nhận tiền thu hồi', 'warning')
    return null
  }
  adv.saving = true
  try {
    const res = await callMethod('vn_accounting.api.advance.settle_advance', {
      company: adv.company,
      employee: adv.employee,
      settle_date: adv.settleDate,
      expense_lines,
      refund_amount: refund,
      refund_account: refund > 0 ? adv.refundAccount : undefined
    })
    const name = (res && res.journal_entry) || ''
    toast('Đã ghi sổ quyết toán tạm ứng ' + name, 'success')
    adv.open = false
    if (typeof onSaved === 'function') onSaved(name)
    return name
  } catch (e) {
    toast('Không quyết toán được tạm ứng: ' + (e.message || ''), 'danger')
    return null
  } finally {
    adv.saving = false
  }
}
