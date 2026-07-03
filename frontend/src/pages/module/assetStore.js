// assetStore.js — state + wiring API THẬT cho phân hệ TSCĐ (ERPNext Asset).
// Nguồn danh mục: vn_accounting.api.asset_ccdc.get_asset_defaults / list_assets.
// Ghi: insertDoc + submitDoc "Asset" (ghi tăng TSCĐ — is_existing_asset=1).
// Nhân bản khuôn stockStore.js: defLoading/defError, listLoading/listError, saving; toast THẬT.
import { reactive } from 'vue'
import { callMethod, insertDoc, submitDoc, toast } from '../../api.js'
import { isoDate } from '../../lib/format.js'
import { resolveCompany } from '../gl/glUtil.js'

// Ngày cuối tháng của 'YYYY-MM-DD' — ERPNext book khấu hao vào cuối kỳ, nên
// depreciation_start_date mặc định = cuối tháng đưa vào sử dụng.
function monthEnd(iso) {
  const p = String(iso || '').split('-')
  if (p.length !== 3) return iso
  const y = Number(p[0])
  const m = Number(p[1]) // 1-12
  const last = new Date(y, m, 0).getDate() // ngày 0 của tháng kế = cuối tháng này
  return `${y}-${String(m).padStart(2, '0')}-${String(last).padStart(2, '0')}`
}

export const as = reactive({
  open: false,
  company: '',
  // Danh mục dựng form (get_asset_defaults)
  defLoading: false,
  defError: '',
  categories: [], // [{name}] — Asset Category
  items: [], // [{name, item_name, asset_category}] — Item is_fixed_asset=1 (bắt buộc)
  locations: [], // [{name}] — Location (bắt buộc)
  // Giá trị nhập
  assetName: '',
  assetCategory: '',
  itemCode: '',
  location: '',
  purchaseAmount: 0,
  availableForUseDate: isoDate(new Date()),
  // Khấu hao (Asset Finance Book) — MISA: Ghi tăng TSCĐ là bật khấu hao theo thời gian SD
  calcDep: true, // có tính khấu hao không
  depMonths: 60, // Số kỳ khấu hao (total_number_of_depreciations) — mặc định 5 năm
  depFrequency: 1, // Tần suất (frequency_of_depreciation, số tháng/kỳ) — 1 = hàng tháng
  depStartDate: '', // Ngày bắt đầu tính khấu hao (depreciation_start_date)
  depMethod: 'Straight Line',
  openingAccumDep: 0, // Hao mòn lũy kế đầu kỳ (TSCĐ đã dùng trước khi lên phần mềm)
  bookedDeps: 0, // Số kỳ đã trích khấu hao
  saving: false,
  // Danh sách tài sản (list_assets) — dùng ở tab "Danh sách tài sản"
  listLoading: false,
  listError: '',
  rows: [],
  // Ghi giảm / thanh lý TSCĐ
  scrapOpen: false,
  scrapAsset: '',
  scrapAssetName: '',
  scrapDate: isoDate(new Date()),
  scrapSaving: false,
  // Đánh giá lại TSCĐ (revalue)
  revalOpen: false,
  revalAsset: '',
  revalAssetName: '',
  revalOldValue: 0, // giá trị hiện tại (value_after_depreciation)
  revalNewValue: 0, // giá trị đánh giá lại (nhập)
  revalDate: isoDate(new Date()),
  revalCalcDep: false, // tài sản có tính khấu hao không (cảnh báo không sửa Asset)
  revalSaving: false,
  // Điều chuyển TSCĐ (transfer) — đổi địa điểm / bộ phận / cost center
  transferOpen: false,
  transferAsset: '',
  transferAssetName: '',
  transferDate: isoDate(new Date()),
  transferDefLoading: false,
  transferDefError: '',
  transferLocations: [], // [{name}] — Location đích
  transferDepartments: [], // [{name}] — Department đích
  transferCostCenters: [], // [{name}] — Cost center đích
  transferToLocation: '',
  transferToDepartment: '',
  transferToCostCenter: '',
  transferSaving: false
})

// ---------------- Ghi giảm (thanh lý) TSCĐ ----------------
export function openScrap(row) {
  as.scrapOpen = true
  as.scrapAsset = row.name
  as.scrapAssetName = row.asset_name || row.name
  as.scrapDate = isoDate(new Date())
  as.scrapSaving = false
}
export function closeScrap() {
  if (as.scrapSaving) return
  as.scrapOpen = false
}
export async function doScrap() {
  if (as.scrapSaving) return
  as.scrapSaving = true
  try {
    if (!as.company) as.company = await resolveCompany()
    const res = await callMethod('vn_accounting.api.asset_ccdc.scrap_asset', {
      company: as.company,
      asset: as.scrapAsset,
      scrap_date: as.scrapDate
    })
    const je = (res && res.journal_entry) || ''
    toast(
      'Đã ghi giảm ' + as.scrapAsset + (je ? ' — bút toán thanh lý ' + je + ' (Nợ 214 + Nợ 811 / Có 211)' : ''),
      'success'
    )
    as.scrapOpen = false
    await loadAssets()
  } catch (e) {
    toast('Không ghi giảm được tài sản: ' + (e.message || ''), 'danger')
  } finally {
    as.scrapSaving = false
  }
}

// ---------------- Đánh giá lại TSCĐ (revalue) ----------------
export function openRevalue(row) {
  as.revalOpen = true
  as.revalAsset = row.name
  as.revalAssetName = row.asset_name || row.name
  // Giá trị hiện tại lấy từ dòng danh sách (value_after_depreciation)
  const cur = Number(row.value_after_depreciation) || 0
  as.revalOldValue = cur
  as.revalNewValue = cur
  as.revalDate = isoDate(new Date())
  as.revalCalcDep = !!row.calculate_depreciation
  as.revalSaving = false
}
export function closeRevalue() {
  if (as.revalSaving) return
  as.revalOpen = false
}
export async function doRevalue() {
  if (as.revalSaving) return
  const nv = Number(as.revalNewValue) || 0
  if (!(nv > 0)) {
    toast('Giá trị đánh giá lại phải lớn hơn 0', 'warning')
    return
  }
  if (nv === Number(as.revalOldValue)) {
    toast('Giá trị đánh giá lại bằng giá trị hiện tại — không có chênh lệch', 'warning')
    return
  }
  as.revalSaving = true
  try {
    if (!as.company) as.company = await resolveCompany()
    const res = await callMethod('vn_accounting.api.asset_ccdc.revalue_asset', {
      company: as.company,
      asset: as.revalAsset,
      new_value: nv,
      revalue_date: as.revalDate
    })
    const je = (res && res.journal_entry) || ''
    const diff = Number((res && res.difference) || 0)
    const dir = diff > 0 ? 'Nợ 211 / Có 412' : 'Nợ 412 / Có 211'
    let msg = 'Đã đánh giá lại ' + as.revalAsset + (je ? ' — bút toán chênh lệch ' + je + ' (' + dir + ')' : '')
    if (res && res.asset_updated === false) {
      msg += ' · Lưu ý: tài sản có khấu hao — chỉ ghi bút toán, chưa cập nhật giá trị/lịch khấu hao (điều chỉnh thủ công)'
    }
    toast(msg, res && res.asset_updated === false ? 'warning' : 'success')
    as.revalOpen = false
    await loadAssets()
  } catch (e) {
    toast('Không đánh giá lại được tài sản: ' + (e.message || ''), 'danger')
  } finally {
    as.revalSaving = false
  }
}

// ---------------- Điều chuyển TSCĐ (transfer) ----------------
export async function openTransfer(row) {
  as.transferOpen = true
  as.transferAsset = row.name
  as.transferAssetName = row.asset_name || row.name
  as.transferDate = isoDate(new Date())
  as.transferToLocation = ''
  as.transferToDepartment = ''
  as.transferToCostCenter = ''
  as.transferSaving = false
  as.transferDefError = ''
  as.transferDefLoading = true
  try {
    if (!as.company) as.company = await resolveCompany()
    const res = await callMethod('vn_accounting.api.asset_ccdc.get_transfer_defaults', {
      company: as.company
    })
    as.transferLocations = (res && res.locations) || []
    as.transferDepartments = (res && res.departments) || []
    as.transferCostCenters = (res && res.cost_centers) || []
  } catch (e) {
    as.transferLocations = []
    as.transferDepartments = []
    as.transferCostCenters = []
    as.transferDefError = e.message || 'Không tải được danh mục điều chuyển'
  } finally {
    as.transferDefLoading = false
  }
}
export function closeTransfer() {
  if (as.transferSaving) return
  as.transferOpen = false
}
export async function doTransfer() {
  if (as.transferSaving) return
  // Cần ít nhất 1 đích được chọn
  if (!as.transferToLocation && !as.transferToDepartment && !as.transferToCostCenter) {
    toast('Chọn ít nhất một đích điều chuyển (địa điểm / bộ phận / cost center)', 'warning')
    return
  }
  as.transferSaving = true
  try {
    if (!as.company) as.company = await resolveCompany()
    const res = await callMethod('vn_accounting.api.asset_ccdc.transfer_asset', {
      company: as.company,
      asset: as.transferAsset,
      transfer_date: as.transferDate,
      to_location: as.transferToLocation || null,
      to_department: as.transferToDepartment || null,
      to_cost_center: as.transferToCostCenter || null
    })
    const changes = (res && res.changes) || {}
    const n = Object.keys(changes).length
    const mv = (res && res.movement) || ''
    let msg = 'Đã điều chuyển ' + as.transferAsset + ' — ' + n + ' thay đổi'
    if (mv) msg += ' · phiếu điều chuyển ' + mv
    toast(msg, 'success')
    as.transferOpen = false
    await loadAssets()
  } catch (e) {
    toast('Không điều chuyển được tài sản: ' + (e.message || ''), 'danger')
  } finally {
    as.transferSaving = false
  }
}

// ---------------- Danh sách tài sản (list_assets) ----------------
export async function loadAssets() {
  as.listLoading = true
  as.listError = ''
  try {
    if (!as.company) as.company = await resolveCompany()
    const rows = await callMethod('vn_accounting.api.asset_ccdc.list_assets', {
      company: as.company,
      limit: 50
    })
    as.rows = Array.isArray(rows) ? rows : []
  } catch (e) {
    as.rows = []
    as.listError = e.message || 'Không tải được danh sách tài sản'
  } finally {
    as.listLoading = false
  }
}

// ---------------- Danh mục dựng form (get_asset_defaults) ----------------
async function loadDefaults() {
  as.defLoading = true
  as.defError = ''
  try {
    if (!as.company) as.company = await resolveCompany()
    const res = await callMethod('vn_accounting.api.asset_ccdc.get_asset_defaults', {
      company: as.company
    })
    as.categories = (res && res.categories) || []
    as.items = (res && res.items) || []
    as.locations = (res && res.locations) || []
    if (!as.assetCategory) {
      as.assetCategory = (as.categories[0] && as.categories[0].name) || ''
    }
    if (!as.itemCode) {
      as.itemCode =
        (res && res.default_item_code) || (as.items[0] && as.items[0].name) || ''
    }
    if (!as.location) {
      as.location =
        (res && res.default_location) || (as.locations[0] && as.locations[0].name) || ''
    }
    if (res && res.default_available_for_use_date) {
      as.availableForUseDate = res.default_available_for_use_date
    }
  } catch (e) {
    as.categories = []
    as.items = []
    as.locations = []
    as.defError = e.message || 'Không tải được danh mục nhóm tài sản'
  } finally {
    as.defLoading = false
  }
}

// ---------------- Mở / đóng modal ----------------
export async function openAsset() {
  as.open = true
  as.saving = false
  as.assetName = ''
  as.assetCategory = ''
  as.itemCode = ''
  as.location = ''
  as.purchaseAmount = 0
  as.availableForUseDate = isoDate(new Date())
  as.calcDep = true
  as.depMonths = 60
  as.depFrequency = 1
  as.depMethod = 'Straight Line'
  as.openingAccumDep = 0
  as.bookedDeps = 0
  as.defError = ''
  await loadDefaults()
  // Ngày bắt đầu khấu hao mặc định = cuối tháng đưa vào sử dụng
  as.depStartDate = monthEnd(as.availableForUseDate)
}

export function closeAsset() {
  if (as.saving) return
  as.open = false
}

// ---------------- Dựng doc Asset ----------------
function buildDoc() {
  const name = (as.assetName || '').trim()
  if (!name) {
    toast('Nhập tên tài sản trước khi cất', 'warning')
    return null
  }
  if (!as.assetCategory) {
    toast('Chọn nhóm tài sản (Asset Category) trước khi cất', 'warning')
    return null
  }
  if (!as.itemCode) {
    toast('Chọn hàng hóa TSCĐ (Item) trước khi cất', 'warning')
    return null
  }
  if (!as.location) {
    toast('Chọn địa điểm (Location) trước khi cất', 'warning')
    return null
  }
  if (!(Number(as.purchaseAmount) > 0)) {
    toast('Nguyên giá phải lớn hơn 0', 'warning')
    return null
  }
  if (!as.availableForUseDate) {
    toast('Chọn ngày đưa vào sử dụng trước khi cất', 'warning')
    return null
  }
  const amount = Number(as.purchaseAmount) || 0
  const doc = {
    doctype: 'Asset',
    company: as.company,
    asset_name: name,
    asset_category: as.assetCategory,
    item_code: as.itemCode,
    location: as.location,
    gross_purchase_amount: amount,
    net_purchase_amount: amount,
    purchase_amount: amount,
    // Asset (ERPNext) bắt buộc purchase_date. Với tài sản hiện có (is_existing_asset),
    // ngày mua = ngày đưa vào sử dụng (đồng nhất với demo seeder).
    purchase_date: as.availableForUseDate,
    available_for_use_date: as.availableForUseDate,
    is_existing_asset: 1
  }
  // Khấu hao: tạo dòng Asset Finance Book để ERPNext sinh Lịch khấu hao (Depreciation
  // Schedule) — bút toán Nợ 627/641/642 chi phí KH / Có 214 hao mòn hàng kỳ. Nếu tắt
  // (calcDep=false) thì tài sản chỉ theo dõi, không trích khấu hao.
  if (as.calcDep) {
    const months = Number(as.depMonths) || 0
    const freq = Number(as.depFrequency) || 1
    if (!(months > 0)) {
      toast('Số kỳ khấu hao phải lớn hơn 0 (hoặc tắt "Tính khấu hao")', 'warning')
      return null
    }
    if (!as.depStartDate) {
      toast('Chọn ngày bắt đầu tính khấu hao', 'warning')
      return null
    }
    doc.calculate_depreciation = 1
    const fb = {
      depreciation_method: as.depMethod || 'Straight Line',
      total_number_of_depreciations: months,
      frequency_of_depreciation: freq,
      depreciation_start_date: as.depStartDate,
      expected_value_after_useful_life: 0
    }
    // TSCĐ đã dùng trước khi lên phần mềm: nhập hao mòn lũy kế + số kỳ đã trích
    const opening = Number(as.openingAccumDep) || 0
    const booked = Number(as.bookedDeps) || 0
    if (opening > 0) doc.opening_accumulated_depreciation = opening
    if (booked > 0) fb.total_number_of_booked_depreciations = booked
    doc.finance_books = [fb]
  } else {
    doc.calculate_depreciation = 0
  }
  return doc
}

// ---------------- Cất (insert) / Cất và ghi sổ (insert + submit) ----------------
export async function saveAsset(alsoSubmit) {
  if (as.saving) return null
  const doc = buildDoc()
  if (!doc) return null
  as.saving = true
  try {
    const res = await insertDoc(doc)
    let name = (res && res.name) || ''
    if (alsoSubmit && name) {
      try {
        const sub = await submitDoc({ ...res })
        name = (sub && sub.name) || name
        toast('Đã cất và ghi sổ ghi tăng TSCĐ ' + name, 'success')
      } catch (e) {
        toast('Đã cất nháp ' + name + ' nhưng ghi sổ lỗi: ' + (e.message || ''), 'danger')
        await loadAssets()
        return name
      }
    } else {
      toast('Đã cất nháp ghi tăng TSCĐ ' + name, 'success')
    }
    await loadAssets()
    as.open = false
    return name
  } catch (e) {
    toast('Không cất được tài sản: ' + (e.message || ''), 'danger')
    return null
  } finally {
    as.saving = false
  }
}
