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
  fgItems: [], // [{item_code, item_name, stock_uom}] — Item thành phẩm nhập kho
  warehouses: [], // [{name}] — kho nhập thành phẩm
  defaultCogsAccount: '',
  defaultWarehouse: '',
  hasDimension: true, // dimension đối tượng THCP đã cài trên GL chưa
  // Phương pháp tính giá thành (costing_method — Giản đơn / Hệ số, tỷ lệ / Đơn hàng / Công trình)
  costingMethod: 'Giản đơn',
  // Kỳ tính giá thành
  fromDate: '',
  toDate: '',
  postingDate: '',
  wipAccount: '',
  // Bảng tập hợp theo đối tượng (preview_costs)
  previewLoading: false,
  previewError: '',
  previewed: false, // đã bấm "Tập hợp chi phí" ít nhất 1 lần
  // rows: [{cost_object, cost_object_name, opening, period, overhead, ratio, acceptance,
  //         mode, cogs_account, fg_item, fg_warehouse, so_luong, unit_cost}]
  rows: [],
  totalOverhead: 0, // tổng CP chung 627* chưa phân bổ trong kỳ
  applyOverhead: false, // BẬT mới phân bổ CP chung 627→154 (mặc định tắt = chỉ CP trực tiếp)
  overheadBasis: 'Tỷ lệ chi phí trực tiếp', // tiêu thức phân bổ CP chung (overhead_basis)
  unassignedPeriod: 0, // phát sinh 154 trong kỳ CHƯA gắn đối tượng — cảnh báo
  saving: false
})

// Chế độ kết chuyển (khớp Select trên Vietnam Costing Period Line)
export const MODE_COGS = 'Nghiệm thu 632'
export const MODE_FG = 'Nhập kho thành phẩm 155'

// Tiêu thức phân bổ CP chung (khớp Select overhead_basis trên Vietnam Costing Period)
export const BASIS_DIRECT = 'Tỷ lệ chi phí trực tiếp'
export const BASIS_621 = 'Nguyên vật liệu trực tiếp (621)'
export const BASIS_622 = 'Nhân công trực tiếp (622)'
export const BASIS_HESO = 'Định mức (hệ số)'
export const BASIS_MANUAL = 'Nhập tay (%)'

// Phương pháp tính giá thành (khớp Select costing_method — nhân bản MISA AMIS;
// Phân bước liên tục để v2)
export const METHOD_SIMPLE = 'Giản đơn'
export const METHOD_COEFF = 'Hệ số, tỷ lệ'
export const METHOD_ORDER = 'Đơn hàng'
export const METHOD_PROJECT = 'Công trình'
export const METHOD_CONTRACT = 'Hợp đồng'
// Danh sách + tooltip giải thích từng phương pháp (hiện trên select của modal)
export const COSTING_METHODS = [
  {
    value: METHOD_SIMPLE,
    hint: 'Tập hợp chi phí 154 theo MỌI đối tượng THCP, kết chuyển trực tiếp từng đối tượng (dịch vụ / sản xuất giản đơn).'
  },
  {
    value: METHOD_COEFF,
    hint: 'Tổng chi phí kỳ của NHÓM sản phẩm phân cho từng thành phẩm theo hệ số quy đổi × số lượng — nhập cột Hệ số SP + SL rồi bấm "Phân bổ theo hệ số".'
  },
  {
    value: METHOD_ORDER,
    hint: 'Chỉ tập hợp đối tượng THCP có Loại = Đơn hàng — giá thành theo từng đơn đặt hàng, hạch toán y hệt Giản đơn.'
  },
  {
    value: METHOD_PROJECT,
    hint: 'Chỉ tập hợp đối tượng THCP có Loại = Công trình — giá thành công trình/hạng mục, hạch toán y hệt Giản đơn.'
  },
  {
    value: METHOD_CONTRACT,
    hint: 'Chỉ tập hợp đối tượng THCP có Loại = Hợp đồng — giá thành riêng từng hợp đồng đã ký với khách hàng, hạch toán y hệt Giản đơn.'
  }
]
export function methodHint(method) {
  const m = COSTING_METHODS.find((x) => x.value === method)
  return (m && m.hint) || ''
}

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
    gt.fgItems = (res && res.fg_items) || []
    gt.warehouses = (res && res.warehouses) || []
    gt.defaultCogsAccount =
      (res && res.default_cogs_account) ||
      (gt.cogsAccounts[0] && gt.cogsAccounts[0].name) ||
      ''
    gt.defaultWarehouse =
      (res && res.default_warehouse) || (gt.warehouses[0] && gt.warehouses[0].name) || ''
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
    gt.fgItems = []
    gt.warehouses = []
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
  gt.totalOverhead = 0
  gt.overheadBasis = BASIS_DIRECT
  gt.costingMethod = METHOD_SIMPLE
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
      to_date: gt.toDate,
      apply_overhead: gt.applyOverhead ? 1 : 0,
      overhead_basis: gt.overheadBasis || BASIS_DIRECT,
      // Đơn hàng / Công trình: server chỉ trả đối tượng đúng loại; Giản đơn / Hệ số không lọc
      costing_method: gt.costingMethod || METHOD_SIMPLE
    })
    gt.hasDimension = !res || res.has_dimension !== false
    gt.unassignedPeriod = Number(res && res.unassigned_period) || 0
    gt.totalOverhead = Number(res && res.total_overhead) || 0
    gt.rows = ((res && res.rows) || []).map((r) => ({
      cost_object: r.cost_object,
      cost_object_name: r.cost_object_name || r.cost_object,
      opening: Number(r.opening_wip) || 0,
      period: Number(r.period_cost) || 0,
      overhead: Number(r.overhead_alloc) || 0, // CP chung phân bổ (mặc định theo tiêu thức)
      ratio: Number(r.allocation_ratio) || 0, // tỷ lệ phân bổ % (editable khi Nhập tay)
      he_so: Number(r.he_so_phan_bo) || 0, // hệ số phân bổ (editable khi Định mức hệ số)
      acceptance: Number(r.suggested_acceptance) || 0,
      mode: MODE_COGS, // chế độ kết chuyển: 632 / 155
      cogs_account: gt.defaultCogsAccount,
      fg_item: '',
      fg_warehouse: gt.defaultWarehouse,
      so_luong: 0,
      sp_he_so: 0 // hệ số quy đổi SP (chỉ dùng khi phương pháp Hệ số, tỷ lệ)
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

// ---------------- Phân bổ CP chung theo tỷ lệ (khi user sửa % ty_le) ----------------
// Nếu người dùng nhập tay ≥ 1 tỷ lệ → chia CP chung theo % nhập; ngược lại chia theo
// tỷ lệ CP trực tiếp (opening + period, chỉ phần dương). Cập nhật overhead + đề xuất
// kết chuyển của MỌI dòng (giữ nguyên số nghiệm thu người dùng đã sửa tay bằng cách
// chỉ đổi acceptance khi nó vẫn = available cũ). Server tính lại y hệt khi Cất.
export function reallocateOverhead() {
  const rows = gt.rows
  if (!rows.length) return
  const total = Number(gt.totalOverhead) || 0
  // Tiêu thức xem trước phía client:
  //  - "Nhập tay (%)": theo cột Tỷ lệ % người dùng nhập.
  //  - "Định mức (hệ số)": theo cột Hệ số người dùng nhập (chỉ phần dương; tổng > 0).
  // Các tiêu thức 621/622/CP trực tiếp do server tính lại khi Cất (cột chỉ hiển thị).
  const manual = gt.overheadBasis === BASIS_MANUAL
  const heSoBasis = gt.overheadBasis === BASIS_HESO
  const useOverride = manual && rows.some((r) => Number(r.ratio) > 0 && r._ratioTouched)
  const heSoSum = rows.reduce((t, r) => t + Math.max(Number(r.he_so) || 0, 0), 0)
  const useHeSo = heSoBasis && heSoSum > 0
  let ratios
  if (useOverride) {
    ratios = rows.map((r) => Number(r.ratio) || 0)
  } else if (useHeSo) {
    ratios = rows.map((r) => Math.max(Number(r.he_so) || 0, 0))
  } else {
    ratios = rows.map((r) => Math.max((Number(r.opening) || 0) + (Number(r.period) || 0), 0))
  }
  const sum = ratios.reduce((t, v) => t + v, 0)
  let allocated = 0
  let lastIdx = -1
  rows.forEach((r, i) => {
    const prevAvailable = (Number(r.opening) || 0) + (Number(r.period) || 0) + (Number(r.overhead) || 0)
    let amount = 0
    if (sum > 0.005 && ratios[i] > 0) {
      amount = Math.round((total * ratios[i]) / sum)
      lastIdx = i
    }
    allocated += amount
    r.overhead = amount
    if (!useOverride) r.ratio = sum > 0.005 ? Number(((ratios[i] / sum) * 100).toFixed(2)) : 0
    // Nếu số kết chuyển đang = available cũ (chưa sửa tay riêng) → cập nhật theo available mới
    const newAvailable = (Number(r.opening) || 0) + (Number(r.period) || 0) + amount
    if (Math.abs((Number(r.acceptance) || 0) - prevAvailable) < 0.5) {
      r.acceptance = Math.max(newAvailable, 0)
    }
  })
  // Dồn chênh lệch làm tròn vào dòng cuối có phân bổ để tổng khớp total
  if (lastIdx >= 0 && Math.abs(allocated - total) >= 0.5) {
    gt.rows[lastIdx].overhead += total - allocated
  }
}

// Giá thành đơn vị của 1 dòng (nhập kho 155) = giá trị kết chuyển / số lượng nhập
export function unitCost(r) {
  const qty = Number(r.so_luong) || 0
  if (qty <= 0) return 0
  return (Number(r.acceptance) || 0) / qty
}

// ---------------- Phương pháp "Hệ số, tỷ lệ": phân bổ theo hệ số quy đổi ----------------
// Pool = Σ phần dương (dở dang + tập hợp + CP chung) của MỌI dòng (thường 1 đối tượng
// NHÓM chứa tổng chi phí kỳ); dòng THÀNH PHẨM (hệ số SP > 0 và SL > 0) nhận phân bổ
// theo (SL × hệ số)/Σ(SL × hệ số); dòng nhóm kết chuyển = 0 (chi phí đi qua dòng SP).
// Server tính lại y hệt khi Cất (compute_coefficient_allocation) — đây chỉ là xem trước.
export function allocateByCoefficient() {
  const rows = gt.rows
  if (!rows.length) return false
  const pool = rows.reduce(
    (t, r) =>
      t + Math.max((Number(r.opening) || 0) + (Number(r.period) || 0) + (Number(r.overhead) || 0), 0),
    0
  )
  const weights = rows.map((r) => {
    const qty = Number(r.so_luong) || 0
    const heSo = Number(r.sp_he_so) || 0
    return qty > 0 && heSo > 0 ? qty * heSo : 0
  })
  const weightSum = weights.reduce((t, v) => t + v, 0)
  if (weightSum <= 0) {
    toast('Nhập Hệ số SP và Số lượng (> 0) trên các dòng thành phẩm trước khi phân bổ', 'warning')
    return false
  }
  let allocated = 0
  let lastIdx = -1
  rows.forEach((r, i) => {
    let amount = 0
    if (weights[i] > 0) {
      amount = Math.round((pool * weights[i]) / weightSum)
      lastIdx = i
    }
    allocated += amount
    r.acceptance = amount
  })
  // Dồn chênh lệch làm tròn vào dòng cuối có phân bổ để tổng khớp pool
  if (lastIdx >= 0) rows[lastIdx].acceptance += Math.round(pool - allocated)
  toast('Đã phân bổ ' + Math.round(pool).toLocaleString('vi-VN') + ' theo hệ số quy đổi', 'success')
  return true
}

// Thêm dòng THÀNH PHẨM (không có phát sinh 154 — chỉ nhận phân bổ theo hệ số).
// Chỉ dùng khi phương pháp = Hệ số, tỷ lệ; costObject phải chưa có trong bảng.
export function addCoeffProductRow(costObject) {
  if (!costObject) return
  if (gt.rows.some((r) => r.cost_object === costObject)) {
    toast('Đối tượng ' + costObject + ' đã có trong bảng', 'warning')
    return
  }
  const obj = gt.costObjects.find((o) => o.name === costObject)
  gt.rows.push({
    cost_object: costObject,
    cost_object_name: (obj && obj.object_name) || costObject,
    opening: 0,
    period: 0,
    overhead: 0,
    ratio: 0,
    he_so: 0,
    acceptance: 0,
    mode: MODE_COGS,
    cogs_account: gt.defaultCogsAccount,
    fg_item: '',
    fg_warehouse: gt.defaultWarehouse,
    so_luong: 0,
    sp_he_so: 1
  })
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
  const isCoeff = gt.costingMethod === METHOD_COEFF
  // Phương pháp Hệ số, tỷ lệ kiểm ở CẤP NHÓM (dòng SP available = 0 nhưng vẫn nhận
  // phân bổ) — server _validate_acceptance kiểm y hệt khi Cất.
  if (isCoeff) {
    const totalAvail = gt.rows.reduce(
      (t, r) =>
        t +
        Math.max((Number(r.opening) || 0) + (Number(r.period) || 0) + (Number(r.overhead) || 0), 0),
      0
    )
    const totalAcc = gt.rows.reduce((t, r) => t + (Number(r.acceptance) || 0), 0)
    if (totalAcc > totalAvail + 0.005) {
      toast('Tổng kết chuyển vượt quá tổng chi phí khả dụng toàn kỳ (nhóm sản phẩm)', 'warning')
      return null
    }
  }
  for (const r of gt.rows) {
    const acceptance = Number(r.acceptance) || 0
    if (acceptance < 0) {
      toast('Giá trị kết chuyển của ' + r.cost_object + ' không được âm', 'warning')
      return null
    }
    const available =
      (Number(r.opening) || 0) + (Number(r.period) || 0) + (Number(r.overhead) || 0)
    if (!isCoeff && acceptance > available + 0.005) {
      toast(
        'Kết chuyển của ' + r.cost_object + ' vượt quá dở dang + tập hợp + CP chung phân bổ',
        'warning'
      )
      return null
    }
    // Dòng nhập kho thành phẩm 155 (có kết chuyển) phải đủ Item + Kho + SL > 0
    if (r.mode === MODE_FG && acceptance > 0.005) {
      if (!r.fg_item) {
        toast('Đối tượng ' + r.cost_object + ': chọn Thành phẩm để nhập kho', 'warning')
        return null
      }
      if (!r.fg_warehouse) {
        toast('Đối tượng ' + r.cost_object + ': chọn Kho nhập thành phẩm', 'warning')
        return null
      }
      if ((Number(r.so_luong) || 0) <= 0) {
        toast('Đối tượng ' + r.cost_object + ': số lượng nhập kho phải lớn hơn 0', 'warning')
        return null
      }
    }
  }
  const doc = {
    doctype: 'Vietnam Costing Period',
    company: gt.company,
    from_date: gt.fromDate,
    to_date: gt.toDate,
    posting_date: gt.postingDate,
    costing_method: gt.costingMethod || METHOD_SIMPLE,
    apply_overhead: gt.applyOverhead ? 1 : 0,
    overhead_basis: gt.overheadBasis || BASIS_DIRECT,
    lines: gt.rows.map((r) => {
      const isFg = r.mode === MODE_FG
      const line = {
        cost_object: r.cost_object,
        ty_le_phan_bo: Number(r.ratio) || 0,
        he_so_phan_bo: Number(r.he_so) || 0,
        sp_he_so: Number(r.sp_he_so) || 0,
        acceptance_value: Number(r.acceptance) || 0,
        che_do_ket_chuyen: r.mode || MODE_COGS
      }
      if (isFg) {
        line.fg_item = r.fg_item
        line.fg_warehouse = r.fg_warehouse
        line.so_luong_nhap = Number(r.so_luong) || 0
      } else {
        line.cogs_account = r.cogs_account || gt.defaultCogsAccount
        // Hệ số, tỷ lệ: SL nhập cũng là SẢN LƯỢNG tính giá thành đơn vị cho dòng 632
        if (isCoeff) line.so_luong_nhap = Number(r.so_luong) || 0
      }
      return line
    })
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
        toast(
          'Đã kết chuyển kỳ tính giá thành ' +
            name +
            ' — phân bổ CP chung + Nợ 632/155 / Có 154',
          'success'
        )
      } catch (e) {
        toast('Đã cất nháp ' + name + ' nhưng kết chuyển lỗi: ' + (e.message || ''), 'danger')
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
