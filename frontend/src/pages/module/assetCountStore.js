// assetCountStore.js — WIRE THẬT tab "Kiểm kê" TSCĐ (Vietnam Asset Count).
// get_asset_count_rows điền sẵn tài sản THEO SỔ (Asset docstatus=1) → người dùng
// đánh dấu Có mặt / thiếu → create_asset_count sinh + ghi sổ biên bản KKTS-
// (chỉ chốt biên bản, KHÔNG sinh bút toán — chênh lệch xử lý bằng Ghi tăng/Ghi giảm).
import { reactive } from 'vue'
import { callMethod, toast } from '../../api.js'
import { isoDate } from '../../lib/format.js'
import { resolveCompany } from '../gl/glUtil.js'

export const ak = reactive({
  open: false,
  company: '',
  postingDate: isoDate(new Date()),
  remarks: '',
  loading: false, // đang tải danh sách tài sản theo sổ
  defError: '',
  rows: [], // [{asset, asset_name, book_status, physical_found, note}]
  saving: false,
  // Danh sách biên bản (tab Kiểm kê TSCĐ)
  listLoading: false,
  listError: '',
  counts: []
})

export async function loadAssetCounts() {
  ak.listLoading = true
  ak.listError = ''
  try {
    if (!ak.company) ak.company = await resolveCompany()
    const rows = await callMethod('vn_accounting.api.asset_ccdc.list_asset_counts', {
      company: ak.company,
      limit: 50
    })
    ak.counts = Array.isArray(rows) ? rows : []
  } catch (e) {
    ak.counts = []
    ak.listError = e.message || 'Không tải được danh sách biên bản kiểm kê'
  } finally {
    ak.listLoading = false
  }
}

export async function loadAssetRows() {
  ak.loading = true
  ak.defError = ''
  try {
    if (!ak.company) ak.company = await resolveCompany()
    const rows = await callMethod('vn_accounting.api.asset_ccdc.get_asset_count_rows', {
      company: ak.company
    })
    ak.rows = (Array.isArray(rows) ? rows : []).map((r) => ({
      asset: r.asset,
      asset_name: r.asset_name || r.asset,
      book_status: r.book_status || '',
      physical_found: true, // mặc định có mặt; bỏ tích nếu kiểm đếm thiếu
      note: ''
    }))
  } catch (e) {
    ak.rows = []
    ak.defError = e.message || 'Không tải được danh sách tài sản theo sổ'
  } finally {
    ak.loading = false
  }
}

export async function openAssetCount() {
  ak.open = true
  ak.saving = false
  ak.defError = ''
  ak.postingDate = isoDate(new Date())
  ak.remarks = ''
  ak.rows = []
  await loadAssetRows()
}

export function closeAssetCount() {
  if (ak.saving) return
  ak.open = false
}

export function missingRows() {
  return ak.rows.filter((r) => !r.physical_found)
}

export async function saveAssetCount(onSaved) {
  if (ak.saving) return null
  if (!ak.rows.length) {
    toast('Chưa có tài sản nào để kiểm kê — ghi tăng tài sản trước', 'warning')
    return null
  }
  ak.saving = true
  try {
    const lines = ak.rows.map((r) => ({
      asset: r.asset,
      physical_found: r.physical_found ? 1 : 0,
      note: r.note || ''
    }))
    const res = await callMethod('vn_accounting.api.asset_ccdc.create_asset_count', {
      company: ak.company,
      posting_date: ak.postingDate,
      lines,
      remarks: ak.remarks || undefined
    })
    const name = (res && res.name) || ''
    const missing = (res && res.missing_count) || 0
    toast(
      'Đã ghi sổ biên bản kiểm kê ' + name + ' — ' + missing + ' tài sản thiếu sau kiểm kê',
      'success'
    )
    ak.open = false
    await loadAssetCounts()
    if (typeof onSaved === 'function') onSaved()
    return name
  } catch (e) {
    toast('Không ghi sổ được biên bản: ' + (e.message || ''), 'danger')
    return null
  } finally {
    ak.saving = false
  }
}
