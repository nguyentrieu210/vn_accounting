// openingStockStore.js — nhập tồn kho ĐẦU KỲ (Stock Reconciliation purpose 'Opening Stock').
// Chọn kho + thêm dòng (mặt hàng/SL/đơn giá) → api/stock.create_opening_stock tạo tồn thực.
import { reactive } from 'vue'
import { callMethod, toast } from '../../api.js'
import { isoDate } from '../../lib/format.js'
import { resolveCompany } from '../gl/glUtil.js'

export const os = reactive({
  open: false,
  company: '',
  defLoading: false,
  defError: '',
  warehouses: [],
  itemList: [], // [{item_code, item_name, valuation_rate}]
  warehouse: '',
  postingDate: isoDate(new Date()),
  rows: [], // [{item_code, qty, valuation_rate}]
  saving: false
})

function blankRow() {
  return { item_code: '', qty: 0, valuation_rate: 0 }
}

async function loadDefaults() {
  os.defLoading = true
  os.defError = ''
  try {
    if (!os.company) os.company = await resolveCompany()
    const res = await callMethod('vn_accounting.api.stock.get_stock_defaults', { company: os.company })
    os.warehouses = (res && res.warehouses) || []
    os.itemList = (res && res.items) || []
    os.warehouse = (res && res.default_warehouse) || (os.warehouses[0] && os.warehouses[0].name) || ''
  } catch (e) {
    os.defError = e.message || 'Không tải được kho / mặt hàng'
  } finally {
    os.defLoading = false
  }
}

export async function openOpeningStock() {
  os.open = true
  os.saving = false
  os.defError = ''
  os.postingDate = isoDate(new Date())
  os.rows = [blankRow(), blankRow()]
  await loadDefaults()
}
export function closeOpeningStock() {
  if (os.saving) return
  os.open = false
}
export function addRow() {
  os.rows.push(blankRow())
}
export function delRow(i) {
  os.rows.splice(i, 1)
  if (!os.rows.length) os.rows.push(blankRow())
}
// Gợi ý đơn giá theo item đã chọn (valuation_rate danh mục)
export function onItemChange(r) {
  const it = os.itemList.find((x) => x.item_code === r.item_code)
  if (it && !(Number(r.valuation_rate) > 0)) r.valuation_rate = Number(it.valuation_rate) || 0
}

export async function saveOpeningStock(onSaved) {
  if (os.saving) return null
  if (!os.warehouse) {
    toast('Chọn kho trước khi nhập tồn đầu kỳ', 'warning')
    return null
  }
  const rows = os.rows
    .filter((r) => r.item_code && (Number(r.qty) || 0) > 0)
    .map((r) => ({ item_code: r.item_code, qty: Number(r.qty) || 0, valuation_rate: Number(r.valuation_rate) || 0 }))
  if (!rows.length) {
    toast('Chưa có mặt hàng nào có số lượng > 0', 'warning')
    return null
  }
  os.saving = true
  try {
    const res = await callMethod('vn_accounting.api.stock.create_opening_stock', {
      company: os.company,
      warehouse: os.warehouse,
      posting_date: os.postingDate,
      rows
    })
    const name = (res && res.name) || ''
    toast('Đã nhập tồn kho đầu kỳ ' + name + ' — ' + rows.length + ' mặt hàng', 'success')
    os.open = false
    if (typeof onSaved === 'function') onSaved()
    return name
  } catch (e) {
    toast('Không nhập được tồn đầu kỳ: ' + (e.message || ''), 'danger')
    return null
  } finally {
    os.saving = false
  }
}
