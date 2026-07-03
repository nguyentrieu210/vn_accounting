// stockCountStore.js — WIRE THẬT màn Kiểm kê kho (Stock Reconciliation).
// get_stock_for_count điền sẵn tồn THEO SỔ → người dùng nhập số THEO KIỂM KÊ →
// create_stock_count sinh Stock Reconciliation (purpose 'Stock Reconciliation'),
// ERPNext tự sinh bút toán điều chỉnh chênh lệch thừa/thiếu (TK 1381/632).
import { reactive } from 'vue'
import { callMethod, toast } from '../../api.js'
import { isoDate } from '../../lib/format.js'
import { resolveCompany } from '../gl/glUtil.js'

export const kk = reactive({
  open: false,
  company: '',
  warehouses: [],
  warehouse: '',
  postingDate: isoDate(new Date()),
  loading: false, // đang tải tồn theo sổ
  defError: '',
  rows: [], // [{item_code, item_name, stock_uom, book_qty, counted_qty, valuation_rate}]
  saving: false
})

async function loadWarehouses() {
  const res = await callMethod('vn_accounting.api.stock.get_stock_defaults', { company: kk.company })
  kk.warehouses = (res && res.warehouses) || []
  kk.warehouse = (res && res.default_warehouse) || (kk.warehouses[0] && kk.warehouses[0].name) || ''
}

export async function loadStock() {
  if (!kk.warehouse) {
    kk.rows = []
    return
  }
  kk.loading = true
  kk.defError = ''
  try {
    const rows = await callMethod('vn_accounting.api.stock.get_stock_for_count', {
      company: kk.company,
      warehouse: kk.warehouse
    })
    kk.rows = (Array.isArray(rows) ? rows : []).map((r) => ({
      item_code: r.item_code,
      item_name: r.item_name || r.item_code,
      stock_uom: r.stock_uom || '',
      book_qty: Number(r.book_qty) || 0,
      counted_qty: Number(r.book_qty) || 0, // mặc định = tồn sổ; sửa lại nếu lệch
      valuation_rate: Number(r.valuation_rate) || 0
    }))
  } catch (e) {
    kk.rows = []
    kk.defError = e.message || 'Không tải được tồn kho theo sổ'
  } finally {
    kk.loading = false
  }
}

export async function openStockCount() {
  kk.open = true
  kk.saving = false
  kk.defError = ''
  kk.postingDate = isoDate(new Date())
  kk.rows = []
  try {
    if (!kk.company) kk.company = await resolveCompany()
    await loadWarehouses()
    await loadStock()
  } catch (e) {
    kk.defError = e.message || 'Không tải được danh mục kho'
  }
}
export function closeStockCount() {
  if (kk.saving) return
  kk.open = false
}
export function onWarehouseChange() {
  return loadStock()
}

// Số dòng chênh lệch (kiểm kê khác tồn sổ)
export function diffRows() {
  return kk.rows.filter((r) => (Number(r.counted_qty) || 0) !== (Number(r.book_qty) || 0))
}

export async function saveStockCount(onSaved) {
  if (kk.saving) return null
  if (!kk.warehouse) {
    toast('Chọn kho cần kiểm kê trước', 'warning')
    return null
  }
  if (!kk.rows.length) {
    toast('Kho này chưa có mặt hàng nào để kiểm kê', 'warning')
    return null
  }
  kk.saving = true
  try {
    const rows = kk.rows.map((r) => ({
      item_code: r.item_code,
      counted_qty: Number(r.counted_qty) || 0,
      valuation_rate: Number(r.valuation_rate) || 0
    }))
    const res = await callMethod('vn_accounting.api.stock.create_stock_count', {
      company: kk.company,
      warehouse: kk.warehouse,
      posting_date: kk.postingDate,
      rows
    })
    const name = (res && res.name) || ''
    const dc = (res && res.difference_count) || 0
    toast(
      'Đã ghi sổ kiểm kê ' + name + ' — ' + dc + ' mặt hàng chênh lệch (bút toán điều chỉnh tự sinh)',
      'success'
    )
    kk.open = false
    if (typeof onSaved === 'function') onSaved()
    return name
  } catch (e) {
    toast('Không ghi sổ được kiểm kê: ' + (e.message || ''), 'danger')
    return null
  } finally {
    kk.saving = false
  }
}
