// costingStore.js — state + wiring API THẬT cho phân hệ GIÁ THÀNH (Vietnam Costing Period).
// Nguồn danh mục: vn_accounting.api.costing.get_costing_defaults; preview tập hợp:
// preview_costs (GL Entry 154* theo dimension Đối tượng tập hợp chi phí).
// Ghi: insertDoc + submitDoc "Vietnam Costing Period" — server tự collect lại khi Cất,
// submit sinh JE nghiệm thu Nợ 632 / Có 154 từng đối tượng (gắn dimension cả 2 dòng).
// Nhân bản khuôn ccdcStore.js: defLoading/defError, saving; toast kết quả THẬT.
import { reactive } from 'vue'
import { callMethod, insertDoc, submitDoc, toast } from '../../api.js'
import { isoDate } from '../../lib/format.js'
import { resolveCompany } from '../gl/glUtil.js'

export const gt = reactive({
  open: false,
  company: '',
  // Danh mục dựng form (get_costing_defaults)
  defLoading: false,
  defError: '',
  costObjects: [], // [{name, object_name, object_type}] — đối tượng THCP
  wipAccounts: [], // [{name, account_number, account_name}] — TK 154
  cogsAccounts: [], // [{name, account_number, account_name}] — TK 632
  defaultCogsAccount: '',
  hasDimension: true, // dimension đối tượng THCP đã cài trên GL chưa
  // Kỳ tính giá thành
  fromDate: '',
  toDate: '',
  postingDate: '',
  wipAccount: '',
  // Bảng tập hợp theo đối tượng (preview_costs)
  previewLoading: false,
  previewError: '',
  previewed: false, // đã bấm "Tập hợp chi phí" ít nhất 1 lần
  rows: [], // [{cost_object, cost_object_name, opening, period, acceptance, cogs_account}]
  unassignedPeriod: 0, // phát sinh 154 trong kỳ CHƯA gắn đối tượng — cảnh báo
  saving: false
})

// ---------------- Danh mục dựng form (get_costing_defaults) ----------------
async function loadDefaults() {
  gt.defLoading = true
  gt.defError = ''
  try {
    if (!gt.company) gt.company = await resolveCompany()
    const res = await callMethod('vn_accounting.api.costing.get_costing_defaults', {
      company: gt.company
    })
    gt.costObjects = (res && res.cost_objects) || []
    gt.wipAccounts = (res && res.wip_accounts) || []
    gt.cogsAccounts = (res && res.cogs_accounts) || []
    gt.defaultCogsAccount =
      (res && res.default_cogs_account) ||
      (gt.cogsAccounts[0] && gt.cogsAccounts[0].name) ||
      ''
    gt.hasDimension = !res || res.has_dimension !== false
    if (!gt.wipAccount) {
      gt.wipAccount =
        (res && res.default_wip_account) ||
        (gt.wipAccounts[0] && gt.wipAccounts[0].name) ||
        ''
    }
  } catch (e) {
    gt.costObjects = []
    gt.wipAccounts = []
    gt.cogsAccounts = []
    gt.defError = e.message || 'Không tải được danh mục đối tượng / tài khoản'
  } finally {
    gt.defLoading = false
  }
}

// ---------------- Mở / đóng modal ----------------
export async function openCosting() {
  const now = new Date()
  gt.open = true
  gt.saving = false
  // Kỳ mặc định: đầu tháng hiện tại → hôm nay; ngày hạch toán = cuối kỳ
  gt.fromDate = isoDate(new Date(now.getFullYear(), now.getMonth(), 1))
  gt.toDate = isoDate(now)
  gt.postingDate = gt.toDate
  gt.wipAccount = ''
  gt.previewed = false
  gt.previewError = ''
  gt.rows = []
  gt.unassignedPeriod = 0
  gt.defError = ''
  await loadDefaults()
}

export function closeCosting() {
  if (gt.saving) return
  gt.open = false
}

// ---------------- Tập hợp chi phí theo đối tượng (preview_costs) ----------------
export async function previewCosts() {
  if (gt.previewLoading) return
  if (!(gt.fromDate && gt.toDate)) {
    toast('Nhập đầy đủ Từ ngày và Đến ngày trước khi tập hợp', 'warning')
    return
  }
  gt.previewLoading = true
  gt.previewError = ''
  try {
    if (!gt.company) gt.company = await resolveCompany()
    const res = await callMethod('vn_accounting.api.costing.preview_costs', {
      company: gt.company,
      from_date: gt.fromDate,
      to_date: gt.toDate
    })
    gt.hasDimension = !res || res.has_dimension !== false
    gt.unassignedPeriod = Number(res && res.unassigned_period) || 0
    gt.rows = ((res && res.rows) || []).map((r) => ({
      cost_object: r.cost_object,
      cost_object_name: r.cost_object_name || r.cost_object,
      opening: Number(r.opening_wip) || 0,
      period: Number(r.period_cost) || 0,
      acceptance: Number(r.suggested_acceptance) || 0,
      cogs_account: gt.defaultCogsAccount
    }))
    gt.previewed = true
    if (gt.rows.length) {
      toast('Đã tập hợp chi phí ' + gt.rows.length + ' đối tượng từ sổ cái TK 154', 'success')
    }
  } catch (e) {
    gt.rows = []
    gt.previewError = e.message || 'Không tập hợp được chi phí theo đối tượng'
  } finally {
    gt.previewLoading = false
  }
}

// ---------------- Dựng doc Vietnam Costing Period ----------------
function buildDoc() {
  if (!(gt.fromDate && gt.toDate && gt.postingDate)) {
    toast('Nhập đầy đủ Từ ngày / Đến ngày / Ngày hạch toán trước khi cất', 'warning')
    return null
  }
  if (!gt.rows.length) {
    toast('Bấm "Tập hợp chi phí" để đổ số liệu theo đối tượng trước khi cất', 'warning')
    return null
  }
  for (const r of gt.rows) {
    const acceptance = Number(r.acceptance) || 0
    if (acceptance < 0) {
      toast('Giá trị nghiệm thu của ' + r.cost_object + ' không được âm', 'warning')
      return null
    }
    if (acceptance > r.opening + r.period + 0.005) {
      toast(
        'Nghiệm thu của ' + r.cost_object + ' vượt quá dở dang đầu kỳ + tập hợp trong kỳ',
        'warning'
      )
      return null
    }
  }
  const doc = {
    doctype: 'Vietnam Costing Period',
    company: gt.company,
    from_date: gt.fromDate,
    to_date: gt.toDate,
    posting_date: gt.postingDate,
    lines: gt.rows.map((r) => ({
      cost_object: r.cost_object,
      acceptance_value: Number(r.acceptance) || 0,
      cogs_account: r.cogs_account || gt.defaultCogsAccount
    }))
  }
  if (gt.wipAccount) doc.wip_account = gt.wipAccount
  return doc
}

// ---------------- Cất (insert — server tự collect lại) / Cất & Nghiệm thu ----------------
export async function saveCosting(alsoSubmit) {
  if (gt.saving) return null
  const doc = buildDoc()
  if (!doc) return null
  gt.saving = true
  try {
    const res = await insertDoc(doc)
    let name = (res && res.name) || ''
    if (alsoSubmit && name) {
      try {
        const sub = await submitDoc({ ...res })
        name = (sub && sub.name) || name
        toast('Đã nghiệm thu kỳ tính giá thành ' + name + ' — sinh JE Nợ 632 / Có 154', 'success')
      } catch (e) {
        toast('Đã cất nháp ' + name + ' nhưng nghiệm thu lỗi: ' + (e.message || ''), 'danger')
        return name
      }
    } else {
      toast('Đã cất nháp kỳ tính giá thành ' + name, 'success')
    }
    gt.open = false
    return name
  } catch (e) {
    toast('Không cất được kỳ tính giá thành: ' + (e.message || ''), 'danger')
    return null
  } finally {
    gt.saving = false
  }
}
