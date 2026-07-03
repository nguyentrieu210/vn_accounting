// ccdcStore.js — state + wiring API THẬT cho phân hệ CCDC (Vietnam Tool and Supplies).
// Nguồn danh mục: vn_accounting.api.asset_ccdc.get_ccdc_defaults / list_ccdc.
// Ghi: insertDoc + submitDoc "Vietnam Tool and Supplies" (ghi tăng CCDC — TK 242).
// Nhân bản khuôn stockStore.js (tab Nhập/Xuất kho): defLoading/defError, listLoading/listError,
// saving; toast kết quả THẬT.
import { reactive, computed } from 'vue'
import { callMethod, insertDoc, submitDoc, toast } from '../../api.js'
import { isoDate } from '../../lib/format.js'
import { resolveCompany } from '../gl/glUtil.js'

export const cc = reactive({
  open: false,
  company: '',
  // Danh mục dựng form (get_ccdc_defaults)
  defLoading: false,
  defError: '',
  sourceAccounts: [], // [{name, account_number, account_name}] — TK 242
  expenseAccounts: [], // [{name, account_number, account_name}] — 627/641/642
  costCenters: [], // [{name}]
  // Giá trị nhập
  postingDate: isoDate(new Date()),
  toolName: '',
  quantity: 1,
  rate: 0,
  allocationPeriods: 12,
  sourceAccount: '',
  expenseAccount: '',
  costCenter: '',
  saving: false,
  // Danh sách CCDC (list_ccdc) — dùng ở tab "Danh sách CCDC"
  listLoading: false,
  listError: '',
  rows: []
})

// total_value tự tính = quantity × rate (server tự tính lại khi cất — đây chỉ để hiển thị)
export const ccTotal = computed(() => (Number(cc.quantity) || 0) * (Number(cc.rate) || 0))

// ---------------- Danh sách CCDC (list_ccdc) ----------------
export async function loadCcdc() {
  cc.listLoading = true
  cc.listError = ''
  try {
    if (!cc.company) cc.company = await resolveCompany()
    const rows = await callMethod('vn_accounting.api.asset_ccdc.list_ccdc', {
      company: cc.company,
      limit: 50
    })
    cc.rows = Array.isArray(rows) ? rows : []
  } catch (e) {
    cc.rows = []
    cc.listError = e.message || 'Không tải được danh sách CCDC'
  } finally {
    cc.listLoading = false
  }
}

// ---------------- Danh mục dựng form (get_ccdc_defaults) ----------------
async function loadDefaults() {
  cc.defLoading = true
  cc.defError = ''
  try {
    if (!cc.company) cc.company = await resolveCompany()
    const res = await callMethod('vn_accounting.api.asset_ccdc.get_ccdc_defaults', {
      company: cc.company
    })
    cc.sourceAccounts = (res && res.source_accounts) || []
    cc.expenseAccounts = (res && res.expense_accounts) || []
    cc.costCenters = (res && res.cost_centers) || []
    // Gợi ý: TK 242 đầu tiên (default_source_account), cost center mặc định công ty
    if (!cc.sourceAccount) {
      cc.sourceAccount =
        (res && res.default_source_account) ||
        (cc.sourceAccounts[0] && cc.sourceAccounts[0].name) ||
        ''
    }
    if (!cc.expenseAccount) {
      cc.expenseAccount = (cc.expenseAccounts[0] && cc.expenseAccounts[0].name) || ''
    }
    if (!cc.costCenter) {
      cc.costCenter =
        (res && res.default_cost_center) ||
        (cc.costCenters[0] && cc.costCenters[0].name) ||
        ''
    }
  } catch (e) {
    cc.sourceAccounts = []
    cc.expenseAccounts = []
    cc.costCenters = []
    cc.defError = e.message || 'Không tải được danh mục tài khoản / trung tâm chi phí'
  } finally {
    cc.defLoading = false
  }
}

// ---------------- Mở / đóng modal ----------------
export async function openCcdc() {
  cc.open = true
  cc.saving = false
  cc.postingDate = isoDate(new Date())
  cc.toolName = ''
  cc.quantity = 1
  cc.rate = 0
  cc.allocationPeriods = 12
  cc.sourceAccount = ''
  cc.expenseAccount = ''
  cc.costCenter = ''
  cc.defError = ''
  await loadDefaults()
}

export function closeCcdc() {
  if (cc.saving) return
  cc.open = false
}

// ---------------- Dựng doc Vietnam Tool and Supplies ----------------
function buildDoc() {
  const name = (cc.toolName || '').trim()
  if (!name) {
    toast('Nhập tên công cụ dụng cụ trước khi cất', 'warning')
    return null
  }
  if (!(Number(cc.quantity) > 0)) {
    toast('Số lượng phải lớn hơn 0', 'warning')
    return null
  }
  if (!(Number(cc.rate) > 0)) {
    toast('Đơn giá phải lớn hơn 0', 'warning')
    return null
  }
  if (!(Number(cc.allocationPeriods) > 0)) {
    toast('Số kỳ phân bổ phải lớn hơn 0', 'warning')
    return null
  }
  if (!cc.sourceAccount) {
    toast('Chọn tài khoản nguồn (TK 242) trước khi cất', 'warning')
    return null
  }
  if (!cc.expenseAccount) {
    toast('Chọn tài khoản chi phí (627/641/642) trước khi cất', 'warning')
    return null
  }
  const doc = {
    doctype: 'Vietnam Tool and Supplies',
    company: cc.company,
    posting_date: cc.postingDate,
    tool_name: name,
    quantity: Number(cc.quantity) || 0,
    rate: Number(cc.rate) || 0,
    total_value: ccTotal.value,
    allocation_periods: Number(cc.allocationPeriods) || 0,
    source_account: cc.sourceAccount,
    expense_account: cc.expenseAccount
  }
  if (cc.costCenter) doc.cost_center = cc.costCenter
  return doc
}

// ---------------- Cất (insert) / Cất và ghi sổ (insert + submit) ----------------
export async function saveCcdc(alsoSubmit) {
  if (cc.saving) return null
  const doc = buildDoc()
  if (!doc) return null
  cc.saving = true
  try {
    const res = await insertDoc(doc)
    let name = (res && res.name) || ''
    if (alsoSubmit && name) {
      try {
        const sub = await submitDoc({ ...res })
        name = (sub && sub.name) || name
        toast('Đã cất và ghi sổ ghi tăng CCDC ' + name, 'success')
      } catch (e) {
        toast('Đã cất nháp ' + name + ' nhưng ghi sổ lỗi: ' + (e.message || ''), 'danger')
        await loadCcdc()
        return name
      }
    } else {
      toast('Đã cất nháp ghi tăng CCDC ' + name, 'success')
    }
    await loadCcdc()
    cc.open = false
    return name
  } catch (e) {
    toast('Không cất được CCDC: ' + (e.message || ''), 'danger')
    return null
  } finally {
    cc.saving = false
  }
}
