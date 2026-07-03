// payrollStore.js — state + wiring API THẬT cho phân hệ Tiền lương (Vietnam Salary Sheet).
// Nguồn danh mục: vn_accounting.api.payroll.get_payroll_defaults / get_salary_sheet.
// Ghi: insertDoc + submitDoc "Vietnam Salary Sheet" (bảng lương → JE Nợ 642 / Có 334, 338, 3335).
// Nhân bản khuôn ccdcStore.js: defLoading/defError, saving; toast kết quả THẬT.
// Tính bảo hiểm / thực lĩnh phía client MIRROR đúng logic server (vietnam_salary_sheet.py):
//   base   = insurance_base > 0 ? insurance_base : gross   (lương đóng BH bỏ trống = gross)
//   BH DN  = round2(base × insurance_company_rate / 100)   (không vào thực lĩnh — vào chi phí)
//   BH NV  = round2(base × insurance_employee_rate / 100)
//   net    = round2(gross + phụ cấp − BH NV − TNCN − khấu trừ khác)
// Server validate tính lại toàn bộ — số client chỉ để hiển thị trước.
import { reactive, computed } from 'vue'
import { callMethod, insertDoc, submitDoc, toast } from '../../api.js'
import { isoDate } from '../../lib/format.js'
import { resolveCompany } from '../gl/glUtil.js'

// ============================================================================
// THANH TOÁN bảng lương đã ghi sổ (chi trả lương + nộp BH / TNCN)
// Nguồn: vn_accounting.api.payroll.get_salary_settlement_status / pay_salary /
// pay_statutory. State + action riêng cho PaySalaryModal (mở từ nút phụ
// "Chi trả / nộp" trên màn Tiền lương). Cùng khuôn defLoading/defError + toast THẬT.
// ============================================================================
export const pay = reactive({
  open: false,
  company: '',
  // Danh sách bảng lương ĐÃ GHI SỔ để chọn (list_salary_sheets docstatus=1)
  listLoading: false,
  listError: '',
  sheets: [], // [{name, month, year, total_net, employee_count}]
  selected: '', // name bảng lương đang chọn
  // Trạng thái thanh toán bảng lương đang chọn (get_salary_settlement_status)
  statusLoading: false,
  statusError: '',
  status: null, // object trả về từ endpoint (đủ số + cờ + JE)
  cashAccounts: [], // [{name, account_number, account_name}] — 111/112 leaf
  paidFrom: '', // TK 111/112 chọn để chi/nộp
  payDate: '', // ngày nộp thực tế (posting_date của JE thanh toán) — mặc định theo bảng
  paying: '' // '' | 'salary' | 'insurance' | 'pit' — khoản đang xử lý (khóa nút)
})

// ---------------- Mở / đóng modal Chi trả / nộp ----------------
export async function openPaySalary() {
  pay.open = true
  pay.selected = ''
  pay.status = null
  pay.statusError = ''
  pay.paying = ''
  await loadSubmittedSheets()
}

export function closePaySalary() {
  if (pay.paying) return
  pay.open = false
}

// ---------------- Danh sách bảng lương đã ghi sổ ----------------
async function loadSubmittedSheets() {
  pay.listLoading = true
  pay.listError = ''
  try {
    if (!pay.company) pay.company = await resolveCompany()
    const docs = await callMethod('vn_accounting.api.payroll.list_salary_sheets', {
      company: pay.company
    })
    const list = Array.isArray(docs) ? docs : []
    // Chỉ bảng ĐÃ GHI SỔ (docstatus=1) mới thanh toán được
    pay.sheets = list.filter((d) => d.docstatus === 1)
  } catch (e) {
    pay.sheets = []
    pay.listError = e.message || 'Không tải được danh sách bảng lương đã ghi sổ'
  } finally {
    pay.listLoading = false
  }
}

// ---------------- Chọn 1 bảng → tải trạng thái thanh toán ----------------
export async function selectSheet(name) {
  pay.selected = name || ''
  pay.status = null
  pay.statusError = ''
  if (!pay.selected) return
  pay.statusLoading = true
  try {
    const res = await callMethod('vn_accounting.api.payroll.get_salary_settlement_status', {
      salary_sheet: pay.selected
    })
    pay.status = res || null
    pay.cashAccounts = (res && res.cash_accounts) || []
    pay.paidFrom = (res && res.default_paid_from) || (pay.cashAccounts[0] && pay.cashAccounts[0].name) || ''
    // Ngày nộp mặc định = ngày hạch toán bảng lương (kế toán chỉnh nếu nộp ngày khác)
    pay.payDate = (res && res.posting_date) || pay.payDate || isoDate(new Date())
  } catch (e) {
    pay.status = null
    pay.statusError = e.message || 'Không tải được trạng thái thanh toán bảng lương'
  } finally {
    pay.statusLoading = false
  }
}

// Reload trạng thái bảng đang chọn (sau khi chi/nộp thành công)
async function refreshStatus() {
  if (pay.selected) await selectSheet(pay.selected)
}

// ---------------- Chi trả lương (Nợ 334 từng NV / Có 111|112) ----------------
export async function doPaySalary() {
  if (pay.paying || !pay.selected) return
  if (!pay.paidFrom) {
    toast('Chọn tài khoản chi tiền (111 / 112) trước khi chi lương', 'warning')
    return
  }
  pay.paying = 'salary'
  try {
    const res = await callMethod('vn_accounting.api.payroll.pay_salary', {
      salary_sheet: pay.selected,
      paid_from: pay.paidFrom,
      posting_date: pay.payDate || undefined
    })
    toast(
      'Đã chi trả lương ' + pay.selected + (res && res.journal_entry ? ' — bút toán ' + res.journal_entry : ''),
      'success'
    )
    await refreshStatus()
  } catch (e) {
    toast('Không chi được lương: ' + (e.message || ''), 'danger')
  } finally {
    pay.paying = ''
  }
}

// ---------------- Nộp nghĩa vụ (kind='insurance' | 'pit' | 'kpcd') ----------------
const STATUTORY_LABEL = { insurance: 'bảo hiểm', pit: 'thuế TNCN', kpcd: 'kinh phí công đoàn' }
export async function doPayStatutory(kind) {
  if (pay.paying || !pay.selected) return
  if (!pay.paidFrom) {
    toast('Chọn tài khoản chi tiền (111 / 112) trước khi nộp', 'warning')
    return
  }
  pay.paying = kind
  const label = STATUTORY_LABEL[kind] || kind
  try {
    const res = await callMethod('vn_accounting.api.payroll.pay_statutory', {
      salary_sheet: pay.selected,
      paid_from: pay.paidFrom,
      kind,
      posting_date: pay.payDate || undefined
    })
    if (res && res.journal_entry) {
      toast('Đã nộp ' + label + ' ' + pay.selected + ' — bút toán ' + res.journal_entry, 'success')
    } else {
      toast('Bảng lương ' + pay.selected + ' không có ' + label + ' phải nộp — đã đánh dấu', 'info')
    }
    await refreshStatus()
  } catch (e) {
    toast('Không nộp được ' + label + ': ' + (e.message || ''), 'danger')
  } finally {
    pay.paying = ''
  }
}

function blankLine() {
  return { employee: '', employeeName: '', gross: 0, allowance: 0, insuranceBase: 0, pit: 0, other: 0 }
}

export const pr = reactive({
  open: false,
  company: '',
  // Danh mục dựng form (get_payroll_defaults)
  defLoading: false,
  defError: '',
  employees: [], // [{name, employee_name}] — NV Active của company
  expenseAccounts: [], // [{name, account_number, account_name}] — 642/641/627 leaf
  // Giá trị nhập
  postingDate: isoDate(new Date()),
  month: new Date().getMonth() + 1,
  year: new Date().getFullYear(),
  expenseAccount: '',
  insuranceCompanyRate: 21.5,
  insuranceEmployeeRate: 10.5,
  kpcdDnRate: 0, // KPCĐ (3382) — phần DN, mặc định 0 (OPT-IN, không trừ lương NV)
  lines: [blankLine()],
  saving: false,
  // Kết quả sau khi ghi sổ — hiện số chứng từ + JE ngay trong modal
  saved: false,
  savedName: '',
  savedJe: ''
})

const round2 = (x) => Math.round((Number(x) || 0) * 100) / 100

// Tính 1 dòng — MIRROR server: base 0/trống → lấy bằng gross
export function lineCalc(l) {
  const gross = Number(l.gross) || 0
  const allowance = Number(l.allowance) || 0
  const base = Number(l.insuranceBase) > 0 ? Number(l.insuranceBase) : gross
  const insCo = round2((base * (Number(pr.insuranceCompanyRate) || 0)) / 100)
  const insEmp = round2((base * (Number(pr.insuranceEmployeeRate) || 0)) / 100)
  // KPCĐ (3382) = lương đóng BH × tỷ lệ KPCĐ DN — chỉ vào chi phí, KHÔNG trừ net
  const kpcd = round2((base * (Number(pr.kpcdDnRate) || 0)) / 100)
  const net = round2(gross + allowance - insEmp - (Number(l.pit) || 0) - (Number(l.other) || 0))
  return { base, insCo, insEmp, kpcd, net }
}

// Tổng cột chân bảng
export const prTotals = computed(() => {
  const t = { gross: 0, allowance: 0, insCo: 0, insEmp: 0, kpcd: 0, pit: 0, other: 0, net: 0 }
  for (const l of pr.lines) {
    const c = lineCalc(l)
    t.gross += Number(l.gross) || 0
    t.allowance += Number(l.allowance) || 0
    t.insCo += c.insCo
    t.insEmp += c.insEmp
    t.kpcd += c.kpcd
    t.pit += Number(l.pit) || 0
    t.other += Number(l.other) || 0
    t.net += c.net
  }
  return t
})

export function addLine() {
  pr.lines.push(blankLine())
}

export function removeLine(i) {
  pr.lines.splice(i, 1)
  if (!pr.lines.length) pr.lines.push(blankLine())
}

// Chọn NV trên dòng → điền tên từ danh mục
export function onPickEmployee(line) {
  const emp = pr.employees.find((e) => e.name === line.employee)
  line.employeeName = (emp && emp.employee_name) || line.employee || ''
}

// ---------------- Danh mục dựng form (get_payroll_defaults) ----------------
async function loadDefaults() {
  pr.defLoading = true
  pr.defError = ''
  try {
    if (!pr.company) pr.company = await resolveCompany()
    const res = await callMethod('vn_accounting.api.payroll.get_payroll_defaults', {
      company: pr.company
    })
    pr.employees = (res && res.employees) || []
    pr.expenseAccounts = (res && res.expense_accounts) || []
    if (!pr.expenseAccount) {
      pr.expenseAccount =
        (res && res.default_expense_account) ||
        (pr.expenseAccounts[0] && pr.expenseAccounts[0].name) ||
        ''
    }
    if (res && res.insurance_company_rate != null) pr.insuranceCompanyRate = res.insurance_company_rate
    if (res && res.insurance_employee_rate != null) pr.insuranceEmployeeRate = res.insurance_employee_rate
  } catch (e) {
    pr.employees = []
    pr.expenseAccounts = []
    pr.defError = e.message || 'Không tải được danh mục nhân viên / tài khoản'
  } finally {
    pr.defLoading = false
  }
}

// ---------------- Mở / đóng modal ----------------
export async function openSalarySheet() {
  const now = new Date()
  pr.open = true
  pr.saving = false
  pr.saved = false
  pr.savedName = ''
  pr.savedJe = ''
  pr.postingDate = isoDate(now)
  pr.month = now.getMonth() + 1
  pr.year = now.getFullYear()
  pr.expenseAccount = ''
  pr.kpcdDnRate = 0
  pr.lines = [blankLine()]
  pr.defError = ''
  await loadDefaults()
}

export function closeSalarySheet() {
  if (pr.saving) return
  pr.open = false
}

// ---------------- Dựng doc Vietnam Salary Sheet ----------------
function buildDoc() {
  if (!pr.expenseAccount) {
    toast('Chọn tài khoản chi phí lương trước khi cất', 'warning')
    return null
  }
  if (!(Number(pr.month) >= 1 && Number(pr.month) <= 12)) {
    toast('Tháng lương phải nằm trong khoảng 1–12', 'warning')
    return null
  }
  const lines = []
  const seen = {}
  for (const l of pr.lines) {
    if (!l.employee) continue
    if (seen[l.employee]) {
      toast('Nhân viên ' + (l.employeeName || l.employee) + ' bị trùng dòng', 'warning')
      return null
    }
    seen[l.employee] = true
    const gross = Number(l.gross) || 0
    const allowance = Number(l.allowance) || 0
    if (gross + allowance <= 0) {
      toast('Nhập lương gross / phụ cấp cho ' + (l.employeeName || l.employee), 'warning')
      return null
    }
    if (lineCalc(l).net < 0) {
      toast('Thực lĩnh của ' + (l.employeeName || l.employee) + ' bị âm — kiểm tra khấu trừ', 'warning')
      return null
    }
    lines.push({
      employee: l.employee,
      gross_amount: gross,
      allowance_amount: allowance,
      insurance_base: Number(l.insuranceBase) || 0,
      pit_amount: Number(l.pit) || 0,
      other_deduction: Number(l.other) || 0
    })
  }
  if (!lines.length) {
    toast('Thêm ít nhất 1 dòng nhân viên có lương trước khi cất', 'warning')
    return null
  }
  return {
    doctype: 'Vietnam Salary Sheet',
    company: pr.company,
    posting_date: pr.postingDate,
    month: Number(pr.month) || 0,
    year: Number(pr.year) || 0,
    salary_expense_account: pr.expenseAccount,
    insurance_company_rate: Number(pr.insuranceCompanyRate) || 0,
    insurance_employee_rate: Number(pr.insuranceEmployeeRate) || 0,
    kpcd_dn_rate: Number(pr.kpcdDnRate) || 0,
    lines
  }
}

// ---------------- Cất (insert) / Cất & Ghi sổ (insert + submit) ----------------
export async function saveSalarySheet(alsoSubmit) {
  if (pr.saving) return null
  const doc = buildDoc()
  if (!doc) return null
  pr.saving = true
  try {
    const res = await insertDoc(doc)
    let name = (res && res.name) || ''
    if (alsoSubmit && name) {
      try {
        const sub = await submitDoc({ ...res })
        name = (sub && sub.name) || name
        pr.savedName = name
        // journal_entry được on_submit db_set — có ngay trên doc trả về; nếu
        // thiếu thì tra lại qua get_salary_sheet (không chặn luồng khi lỗi).
        pr.savedJe = (sub && sub.journal_entry) || ''
        if (!pr.savedJe) {
          try {
            const detail = await callMethod('vn_accounting.api.payroll.get_salary_sheet', { name })
            pr.savedJe = (detail && detail.journal_entry) || ''
          } catch (e) {
            /* chỉ ảnh hưởng hiển thị số JE */
          }
        }
        pr.saved = true
        toast(
          'Đã ghi sổ bảng lương ' + name + (pr.savedJe ? ' — bút toán ' + pr.savedJe : ''),
          'success'
        )
      } catch (e) {
        toast('Đã cất nháp ' + name + ' nhưng ghi sổ lỗi: ' + (e.message || ''), 'danger')
        return name
      }
    } else {
      toast('Đã cất nháp bảng lương ' + name, 'success')
      pr.open = false
    }
    return name
  } catch (e) {
    toast('Không cất được bảng lương: ' + (e.message || ''), 'danger')
    return null
  } finally {
    pr.saving = false
  }
}
