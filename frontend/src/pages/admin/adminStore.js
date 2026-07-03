// adminStore.js — state + wiring API THẬT cho trang Quản trị hệ thống /quan-tri.
// Nguồn: vn_accounting.api.admin.* (guard: System Manager / Vietnam Chief Accountant).
// Nhân bản khuôn payrollStore.js / stockStore.js: loading/error per khối, toast THẬT.
import { reactive } from 'vue'
import { callMethod, toast } from '../../api.js'
import { resolveCompany } from '../gl/glUtil.js'

// Nhãn tiếng Việt của role Vietnam * (đồng bộ setup/roles.py + setup/roles_misa.py)
export const ROLE_VI = {
  'Vietnam Director': 'Giám đốc',
  'Vietnam Chief Accountant': 'Kế toán trưởng',
  'Vietnam General Accountant': 'Kế toán tổng hợp',
  'Vietnam Cash Accountant': 'Kế toán tiền mặt',
  'Vietnam Bank Accountant': 'Kế toán ngân hàng',
  'Vietnam Debt Accountant': 'Kế toán công nợ',
  'Vietnam Purchase Accountant': 'Kế toán mua hàng',
  'Vietnam Sales Accountant': 'Kế toán bán hàng',
  'Vietnam Inventory Accountant': 'Kế toán kho',
  'Vietnam Asset Accountant': 'Kế toán TSCĐ',
  'Vietnam CCDC Accountant': 'Kế toán CCDC',
  'Vietnam Costing Accountant': 'Kế toán giá thành',
  'Vietnam Payroll Accountant': 'Kế toán tiền lương',
  'Vietnam Tax Accountant': 'Kế toán thuế',
  'Vietnam Cashier': 'Thủ quỹ',
  'Vietnam Storekeeper': 'Thủ kho'
}

export function roleVi(role) {
  return ROLE_VI[role] || String(role || '').replace(/^Vietnam /, '')
}

// ============================================================================
// Tab 1 — Người dùng & vai trò
// ============================================================================
export const usersTab = reactive({
  loading: false,
  error: '',
  users: [], // [{name, full_name, enabled, roles[], system_roles[]}]
  availableRoles: [],
  // Modal "Thêm người dùng"
  addOpen: false,
  addEmail: '',
  addFullName: '',
  addRoles: [], // role tick khi tạo
  saving: false,
  // Panel sửa vai trò 1 user
  editUser: '', // email đang sửa ('' = đóng panel)
  editRoles: [],
  toggling: '' // email đang khóa/mở (khóa nút)
})

export async function loadUsers() {
  usersTab.loading = true
  usersTab.error = ''
  try {
    const res = await callMethod('vn_accounting.api.admin.list_users')
    usersTab.users = (res && res.users) || []
    usersTab.availableRoles = (res && res.available_roles) || []
  } catch (e) {
    usersTab.users = []
    usersTab.error = e.message || 'Không tải được danh sách người dùng'
  } finally {
    usersTab.loading = false
  }
}

export function openAddUser() {
  usersTab.addOpen = true
  usersTab.addEmail = ''
  usersTab.addFullName = ''
  usersTab.addRoles = []
}

export function toggleAddRole(role) {
  const i = usersTab.addRoles.indexOf(role)
  if (i > -1) usersTab.addRoles.splice(i, 1)
  else usersTab.addRoles.push(role)
}

export async function createUser() {
  if (usersTab.saving) return
  const email = usersTab.addEmail.trim()
  const fullName = usersTab.addFullName.trim()
  if (!email || !fullName) {
    toast('Nhập đủ email và họ tên người dùng', 'warning')
    return
  }
  usersTab.saving = true
  try {
    const res = await callMethod('vn_accounting.api.admin.create_user', {
      email,
      full_name: fullName,
      roles: usersTab.addRoles
    })
    toast('Đã tạo người dùng ' + ((res && res.name) || email), 'success')
    usersTab.addOpen = false
    await loadUsers()
  } catch (e) {
    toast('Không tạo được người dùng: ' + (e.message || ''), 'danger')
  } finally {
    usersTab.saving = false
  }
}

export async function toggleUser(u) {
  if (usersTab.toggling) return
  usersTab.toggling = u.name
  const next = u.enabled ? 0 : 1
  try {
    await callMethod('vn_accounting.api.admin.toggle_user', { email: u.name, enabled: next })
    u.enabled = next
    toast((next ? 'Đã mở khóa ' : 'Đã khóa ') + u.name, 'success')
  } catch (e) {
    toast('Không đổi được trạng thái: ' + (e.message || ''), 'danger')
  } finally {
    usersTab.toggling = ''
  }
}

export function openEditRoles(u) {
  usersTab.editUser = u.name
  usersTab.editRoles = [...(u.roles || [])]
}

export function toggleEditRole(role) {
  const i = usersTab.editRoles.indexOf(role)
  if (i > -1) usersTab.editRoles.splice(i, 1)
  else usersTab.editRoles.push(role)
}

export async function saveUserRoles() {
  if (usersTab.saving || !usersTab.editUser) return
  usersTab.saving = true
  try {
    const res = await callMethod('vn_accounting.api.admin.set_user_roles', {
      email: usersTab.editUser,
      roles: usersTab.editRoles
    })
    const u = usersTab.users.find((x) => x.name === usersTab.editUser)
    if (u) u.roles = (res && res.roles) || [...usersTab.editRoles]
    toast('Đã ghi vai trò cho ' + usersTab.editUser, 'success')
    usersTab.editUser = ''
  } catch (e) {
    toast('Không ghi được vai trò: ' + (e.message || ''), 'danger')
  } finally {
    usersTab.saving = false
  }
}

// ============================================================================
// Tab 2 — Ghi sổ / Bỏ ghi theo lô
// ============================================================================
function isoToday() {
  const d = new Date()
  return d.getFullYear() + '-' + String(d.getMonth() + 1).padStart(2, '0') + '-' + String(d.getDate()).padStart(2, '0')
}
function isoMonthStart() {
  const d = new Date()
  return d.getFullYear() + '-' + String(d.getMonth() + 1).padStart(2, '0') + '-01'
}

export const batchTab = reactive({
  company: '',
  groups: [], // [{label, doctypes[]}] từ get_batch_doctypes
  groupsLoading: false,
  groupsError: '',
  checked: {}, // {label: true}
  fromDate: isoMonthStart(),
  toDate: isoToday(),
  mode: 'submit', // 'submit' (lọc nháp) | 'cancel' (lọc đã ghi sổ)
  listLoading: false,
  listError: '',
  total: 0,
  truncated: false,
  rows: [], // [{doctype, name, date, docstatus, _sel}]
  running: false,
  // Kết quả lượt chạy gần nhất
  result: null // {ok:[], failed:[{doctype,name,error}]}
})

export async function loadBatchGroups() {
  if (batchTab.groups.length) return
  batchTab.groupsLoading = true
  batchTab.groupsError = ''
  try {
    if (!batchTab.company) batchTab.company = await resolveCompany()
    const groups = await callMethod('vn_accounting.api.admin.get_batch_doctypes')
    batchTab.groups = Array.isArray(groups) ? groups : []
    for (const g of batchTab.groups) if (batchTab.checked[g.label] === undefined) batchTab.checked[g.label] = false
  } catch (e) {
    batchTab.groups = []
    batchTab.groupsError = e.message || 'Không tải được danh sách phân hệ'
  } finally {
    batchTab.groupsLoading = false
  }
}

function checkedDoctypes() {
  const dts = []
  for (const g of batchTab.groups) {
    if (batchTab.checked[g.label]) for (const dt of g.doctypes) if (!dts.includes(dt)) dts.push(dt)
  }
  return dts
}

export async function loadBatchVouchers() {
  const doctypes = checkedDoctypes()
  if (!doctypes.length) {
    toast('Tick ít nhất một phân hệ trước khi lấy chứng từ', 'warning')
    return
  }
  batchTab.listLoading = true
  batchTab.listError = ''
  batchTab.result = null
  try {
    if (!batchTab.company) batchTab.company = await resolveCompany()
    const res = await callMethod('vn_accounting.api.admin.batch_get_vouchers', {
      company: batchTab.company,
      from_date: batchTab.fromDate,
      to_date: batchTab.toDate,
      doctypes,
      docstatus: batchTab.mode === 'submit' ? 0 : 1
    })
    batchTab.total = (res && res.total) || 0
    batchTab.truncated = !!(res && res.truncated)
    batchTab.rows = ((res && res.rows) || []).map((r) => ({ ...r, _sel: true }))
  } catch (e) {
    batchTab.rows = []
    batchTab.total = 0
    batchTab.listError = e.message || 'Không tải được danh sách chứng từ'
  } finally {
    batchTab.listLoading = false
  }
}

export async function runBatch() {
  if (batchTab.running) return
  const vouchers = batchTab.rows.filter((r) => r._sel).map((r) => ({ doctype: r.doctype, name: r.name }))
  if (!vouchers.length) {
    toast('Chọn ít nhất một chứng từ trong danh sách', 'warning')
    return
  }
  batchTab.running = true
  batchTab.result = null
  const isSubmit = batchTab.mode === 'submit'
  try {
    const res = await callMethod(
      isSubmit ? 'vn_accounting.api.admin.batch_submit' : 'vn_accounting.api.admin.batch_cancel',
      { vouchers }
    )
    batchTab.result = res || { ok: [], failed: [] }
    const nOk = (res && res.ok && res.ok.length) || 0
    const nFail = (res && res.failed && res.failed.length) || 0
    if (nFail) {
      toast((isSubmit ? 'Ghi sổ' : 'Bỏ ghi') + ' xong: ' + nOk + ' thành công, ' + nFail + ' lỗi', 'warning')
    } else {
      toast('Đã ' + (isSubmit ? 'ghi sổ' : 'bỏ ghi') + ' ' + nOk + ' chứng từ', 'success')
    }
    await loadBatchVouchers() // refresh danh sách theo docstatus mới
    batchTab.result = res || { ok: [], failed: [] } // giữ lại kết quả sau khi refresh (loadBatchVouchers reset)
  } catch (e) {
    toast('Không chạy được lô: ' + (e.message || ''), 'danger')
  } finally {
    batchTab.running = false
  }
}

// ============================================================================
// Tab 3 — Nhật ký truy cập
// ============================================================================
export const logTab = reactive({
  loading: false,
  error: '',
  rows: [], // [{time, user, operation, subject, ip}]
  user: '',
  fromDate: '',
  toDate: '',
  limit: 100
})

export async function loadActivityLog() {
  logTab.loading = true
  logTab.error = ''
  try {
    const rows = await callMethod('vn_accounting.api.admin.get_activity_log', {
      limit: logTab.limit,
      user: logTab.user || undefined,
      from_date: logTab.fromDate || undefined,
      to_date: logTab.toDate || undefined
    })
    logTab.rows = Array.isArray(rows) ? rows : []
  } catch (e) {
    logTab.rows = []
    logTab.error = e.message || 'Không tải được nhật ký truy cập'
  } finally {
    logTab.loading = false
  }
}

// ============================================================================
// Tab 4 — Phục hồi chứng từ đã xóa
// ============================================================================
export const deletedTab = reactive({
  loading: false,
  error: '',
  rows: [], // [{name, deleted_doctype, deleted_name, restored, new_name, owner, creation}]
  restoring: '' // name Deleted Document đang phục hồi
})

export async function loadDeleted() {
  deletedTab.loading = true
  deletedTab.error = ''
  try {
    const rows = await callMethod('vn_accounting.api.admin.list_deleted_documents', { limit: 100 })
    deletedTab.rows = Array.isArray(rows) ? rows : []
  } catch (e) {
    deletedTab.rows = []
    deletedTab.error = e.message || 'Không tải được danh sách chứng từ đã xóa'
  } finally {
    deletedTab.loading = false
  }
}

export async function restoreDeleted(row) {
  if (deletedTab.restoring) return
  deletedTab.restoring = row.name
  try {
    const res = await callMethod('vn_accounting.api.admin.restore_deleted_document', { name: row.name })
    toast(
      'Đã phục hồi ' + row.deleted_doctype + ' ' + row.deleted_name +
        (res && res.restored_name ? ' → ' + res.restored_name : ''),
      'success'
    )
    await loadDeleted()
  } catch (e) {
    toast('Không phục hồi được: ' + (e.message || ''), 'danger')
  } finally {
    deletedTab.restoring = ''
  }
}
