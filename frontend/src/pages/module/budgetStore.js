// budgetStore.js — state + wiring API THẬT cho phân hệ Ngân sách (Budget ERPNext).
// Nguồn danh mục: vn_accounting.api.budget.get_budget_defaults (fiscal year, cost center
// leaf, TK chi phí leaf, project, Monthly Distribution). Ghi: vn_accounting.api.budget
// .create_budget — server-side insert + submit (Frappe v16 chặn field Budget qua client
// API nên KHÔNG dùng insertDoc trực tiếp). Nhân bản khuôn ccdcStore.js / stockStore.js:
// defLoading/defError, saving; toast kết quả THẬT.
import { reactive, computed } from 'vue'
import { callMethod, toast } from '../../api.js'
import { resolveCompany } from '../gl/glUtil.js'

// Áp ngân sách theo — value ERPNext + nhãn tiếng Việt (đồng bộ AGAINST_VI của gmLoaders)
export const BG_AGAINST = [
  { value: 'Cost Center', label: 'Trung tâm chi phí' },
  { value: 'Project', label: 'Dự án' }
]

// Hành động khi vượt ngân sách — options docfield Budget của ERPNext
export const BG_ACTIONS = [
  { value: 'Warn', label: 'Cảnh báo' },
  { value: 'Stop', label: 'Chặn (không cho ghi sổ)' },
  { value: 'Ignore', label: 'Bỏ qua' }
]

function newLine() {
  return { account: '', budget_amount: 0 }
}

export const bg = reactive({
  open: false,
  company: '',
  // Danh mục dựng form (get_budget_defaults)
  defLoading: false,
  defError: '',
  fiscalYears: [], // [{name, year_start_date, year_end_date}]
  costCenters: [], // [{name, cost_center_name}]
  projects: [], // [{name, project_name}]
  expenseAccounts: [], // [{name, account_number, account_name}] — leaf Expense
  distributions: [], // [{name, fiscal_year}] — Monthly Distribution
  submittable: true, // Budget có submit được không (meta server trả về)
  // Giá trị nhập
  fiscalYear: '',
  against: 'Cost Center', // 'Cost Center' | 'Project'
  costCenter: '',
  project: '',
  actionAnnual: 'Warn',
  actionMonthly: 'Warn',
  distribution: '', // Monthly Distribution (tùy chọn)
  lines: [newLine()],
  saving: false
})

// Tổng ngân sách các dòng TK chi phí
export const bgTotal = computed(() =>
  bg.lines.reduce((a, l) => a + (Number(l.budget_amount) || 0), 0)
)

// Danh sách đối tượng theo "Áp theo" đang chọn
export const bgTargets = computed(() =>
  bg.against === 'Project' ? bg.projects : bg.costCenters
)

// Monthly Distribution khớp năm tài chính đang chọn (hoặc không gắn năm)
export const bgDistributions = computed(() =>
  bg.distributions.filter((d) => !d.fiscal_year || d.fiscal_year === bg.fiscalYear)
)

// ---------------- Danh mục dựng form (get_budget_defaults) ----------------
async function loadDefaults() {
  bg.defLoading = true
  bg.defError = ''
  try {
    if (!bg.company) bg.company = await resolveCompany()
    const res = await callMethod('vn_accounting.api.budget.get_budget_defaults', {
      company: bg.company
    })
    bg.fiscalYears = (res && res.fiscal_years) || []
    bg.costCenters = (res && res.cost_centers) || []
    bg.projects = (res && res.projects) || []
    bg.expenseAccounts = (res && res.expense_accounts) || []
    bg.distributions = (res && res.monthly_distributions) || []
    bg.submittable = !res || res.is_submittable !== false
    // Gợi ý: năm tài chính chứa hôm nay + cost center mặc định của công ty
    if (!bg.fiscalYear) {
      bg.fiscalYear =
        (res && res.default_fiscal_year) ||
        (bg.fiscalYears[0] && bg.fiscalYears[0].name) ||
        ''
    }
    if (!bg.costCenter) {
      bg.costCenter =
        (res && res.default_cost_center) ||
        (bg.costCenters[0] && bg.costCenters[0].name) ||
        ''
    }
  } catch (e) {
    bg.fiscalYears = []
    bg.costCenters = []
    bg.projects = []
    bg.expenseAccounts = []
    bg.distributions = []
    bg.defError = e.message || 'Không tải được danh mục năm tài chính / trung tâm chi phí'
  } finally {
    bg.defLoading = false
  }
}

// ---------------- Mở / đóng modal ----------------
export async function openBudget() {
  bg.open = true
  bg.saving = false
  bg.fiscalYear = ''
  bg.against = 'Cost Center'
  bg.costCenter = ''
  bg.project = ''
  bg.actionAnnual = 'Warn'
  bg.actionMonthly = 'Warn'
  bg.distribution = ''
  bg.lines = [newLine()]
  bg.defError = ''
  await loadDefaults()
}

export function closeBudget() {
  if (bg.saving) return
  bg.open = false
}

// Đổi "Áp theo" ngay trong modal → gợi ý lại đối tượng theo danh sách tương ứng
export function setAgainst(v) {
  if (bg.against === v || !BG_AGAINST.some((o) => o.value === v)) return
  bg.against = v
  if (v === 'Project') {
    if (!bg.project) bg.project = (bg.projects[0] && bg.projects[0].name) || ''
  } else if (!bg.costCenter) {
    bg.costCenter = (bg.costCenters[0] && bg.costCenters[0].name) || ''
  }
}

// ---------------- Lưới dòng TK chi phí ----------------
export function addLine() {
  bg.lines.push(newLine())
}
export function delLine(i) {
  bg.lines.splice(i, 1)
  if (!bg.lines.length) bg.lines.push(newLine())
}

// ---------------- Dựng payload create_budget ----------------
function buildPayload() {
  if (!bg.fiscalYear) {
    toast('Chọn năm tài chính trước khi cất', 'warning')
    return null
  }
  const target = bg.against === 'Project' ? bg.project : bg.costCenter
  if (!target) {
    toast(
      bg.against === 'Project'
        ? 'Chọn dự án áp ngân sách trước khi cất'
        : 'Chọn trung tâm chi phí áp ngân sách trước khi cất',
      'warning'
    )
    return null
  }
  const lines = bg.lines.filter(
    (l) => (l.account || '').trim() && Number(l.budget_amount) > 0
  )
  if (!lines.length) {
    toast('Chưa có dòng tài khoản chi phí nào có số tiền ngân sách > 0', 'warning')
    return null
  }
  const seen = {}
  for (const l of lines) {
    if (seen[l.account]) {
      toast('Tài khoản ' + l.account + ' bị trùng dòng — gộp số tiền vào một dòng', 'warning')
      return null
    }
    seen[l.account] = true
  }
  const payload = {
    company: bg.company,
    fiscal_year: bg.fiscalYear,
    budget_against: bg.against,
    action_if_annual_budget_exceeded: bg.actionAnnual,
    action_if_accumulated_monthly_budget_exceeded: bg.actionMonthly,
    accounts: lines.map((l) => ({
      account: l.account,
      budget_amount: Number(l.budget_amount) || 0
    }))
  }
  if (bg.against === 'Project') payload.project = target
  else payload.cost_center = target
  if (bg.distribution) payload.monthly_distribution = bg.distribution
  return payload
}

// ---------------- Cất nháp (submit=0) / Cất và ghi sổ (submit=1) ----------------
export async function saveBudget(alsoSubmit) {
  if (bg.saving) return null
  const payload = buildPayload()
  if (!payload) return null
  payload.submit = alsoSubmit ? 1 : 0
  bg.saving = true
  try {
    const res = await callMethod('vn_accounting.api.budget.create_budget', {
      payload: JSON.stringify(payload)
    })
    const name = (res && res.name) || ''
    // ERPNext v16: mỗi TK = 1 Budget riêng → nhiều dòng TK tạo nhiều Budget
    const count = (res && res.count) || 1
    const label = count > 1 ? count + ' ngân sách (mỗi tài khoản 1 dòng)' : 'ngân sách ' + name
    if (res && res.docstatus === 1) toast('Đã lập và ghi sổ ' + label, 'success')
    else toast('Đã cất nháp ' + label, 'success')
    bg.open = false
    return name
  } catch (e) {
    toast('Không lập được ngân sách: ' + (e.message || ''), 'danger')
    return null
  } finally {
    bg.saving = false
  }
}
