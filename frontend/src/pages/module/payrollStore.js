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
  const net = round2(gross + allowance - insEmp - (Number(l.pit) || 0) - (Number(l.other) || 0))
  return { base, insCo, insEmp, net }
}

// Tổng cột chân bảng
export const prTotals = computed(() => {
  const t = { gross: 0, allowance: 0, insCo: 0, insEmp: 0, pit: 0, other: 0, net: 0 }
  for (const l of pr.lines) {
    const c = lineCalc(l)
    t.gross += Number(l.gross) || 0
    t.allowance += Number(l.allowance) || 0
    t.insCo += c.insCo
    t.insEmp += c.insEmp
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
