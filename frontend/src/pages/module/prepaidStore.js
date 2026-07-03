// prepaidStore.js — WIRE THẬT ghi tăng Chi phí trả trước (Vietnam Prepaid Expense — TK 242).
// Backend DocType đã đầy đủ (validate + apply_allocation + tham gia get_pending_allocations)
// nhưng SPA chưa có form. Dùng chung danh mục get_ccdc_defaults (TK 242 nguồn +
// 627/641/642 chi phí + cost center). Ghi: insert + submit "Vietnam Prepaid Expense".
import { reactive } from 'vue'
import { callMethod, insertDoc, submitDoc, toast } from '../../api.js'
import { isoDate } from '../../lib/format.js'
import { resolveCompany } from '../gl/glUtil.js'

export const pp = reactive({
  open: false,
  company: '',
  defLoading: false,
  defError: '',
  sourceAccounts: [], // TK 242
  expenseAccounts: [], // 627/641/642
  costCenters: [],
  // Giá trị nhập
  startDate: isoDate(new Date()),
  expenseName: '',
  totalValue: 0,
  allocationPeriods: 12,
  sourceAccount: '',
  expenseAccount: '',
  costCenter: '',
  saving: false
})

async function loadDefaults() {
  pp.defLoading = true
  pp.defError = ''
  try {
    if (!pp.company) pp.company = await resolveCompany()
    const res = await callMethod('vn_accounting.api.asset_ccdc.get_ccdc_defaults', {
      company: pp.company
    })
    pp.sourceAccounts = (res && res.source_accounts) || []
    pp.expenseAccounts = (res && res.expense_accounts) || []
    pp.costCenters = (res && res.cost_centers) || []
    if (!pp.sourceAccount) {
      pp.sourceAccount =
        (res && res.default_source_account) ||
        (pp.sourceAccounts[0] && pp.sourceAccounts[0].name) ||
        ''
    }
    if (!pp.expenseAccount) {
      pp.expenseAccount = (pp.expenseAccounts[0] && pp.expenseAccounts[0].name) || ''
    }
    if (!pp.costCenter) {
      pp.costCenter =
        (res && res.default_cost_center) ||
        (pp.costCenters[0] && pp.costCenters[0].name) ||
        ''
    }
  } catch (e) {
    pp.sourceAccounts = []
    pp.expenseAccounts = []
    pp.costCenters = []
    pp.defError = e.message || 'Không tải được danh mục tài khoản / trung tâm chi phí'
  } finally {
    pp.defLoading = false
  }
}

export async function openPrepaid() {
  pp.open = true
  pp.saving = false
  pp.startDate = isoDate(new Date())
  pp.expenseName = ''
  pp.totalValue = 0
  pp.allocationPeriods = 12
  pp.sourceAccount = ''
  pp.expenseAccount = ''
  pp.costCenter = ''
  pp.defError = ''
  await loadDefaults()
}
export function closePrepaid() {
  if (pp.saving) return
  pp.open = false
}

function buildDoc() {
  const name = (pp.expenseName || '').trim()
  if (!name) {
    toast('Nhập tên khoản chi phí trả trước trước khi cất', 'warning')
    return null
  }
  if (!(Number(pp.totalValue) > 0)) {
    toast('Tổng giá trị phải lớn hơn 0', 'warning')
    return null
  }
  if (!(Number(pp.allocationPeriods) > 0)) {
    toast('Số kỳ phân bổ phải lớn hơn 0', 'warning')
    return null
  }
  if (!pp.sourceAccount) {
    toast('Chọn tài khoản nguồn (TK 242) trước khi cất', 'warning')
    return null
  }
  if (!pp.expenseAccount) {
    toast('Chọn tài khoản chi phí (627/641/642) trước khi cất', 'warning')
    return null
  }
  const doc = {
    doctype: 'Vietnam Prepaid Expense',
    company: pp.company,
    start_date: pp.startDate,
    expense_name: name,
    total_value: Number(pp.totalValue) || 0,
    allocation_periods: Number(pp.allocationPeriods) || 0,
    source_account: pp.sourceAccount,
    expense_account: pp.expenseAccount
  }
  if (pp.costCenter) doc.cost_center = pp.costCenter
  return doc
}

export async function savePrepaid(onSaved) {
  if (pp.saving) return null
  const doc = buildDoc()
  if (!doc) return null
  pp.saving = true
  try {
    const inserted = await insertDoc(doc)
    let name = (inserted && inserted.name) || ''
    try {
      const sub = await submitDoc({ ...inserted })
      name = (sub && sub.name) || name
      toast('Đã cất và ghi sổ chi phí trả trước ' + name + ' (treo TK 242)', 'success')
    } catch (e) {
      toast('Đã cất nháp ' + name + ' nhưng ghi sổ lỗi: ' + (e.message || ''), 'danger')
      if (typeof onSaved === 'function') onSaved()
      return name
    }
    pp.open = false
    if (typeof onSaved === 'function') onSaved()
    return name
  } catch (e) {
    toast('Không cất được chi phí trả trước: ' + (e.message || ''), 'danger')
    return null
  } finally {
    pp.saving = false
  }
}
