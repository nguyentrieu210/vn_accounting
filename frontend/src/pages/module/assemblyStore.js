// assemblyStore.js — state + wiring API THẬT cho tab "Lắp ráp, tháo dỡ" (Stock Entry
// Repack) và "Lệnh sản xuất" (Stock Entry Manufacture — phiếu sản xuất giản đơn,
// không Work Order/BOM) của phân hệ Kho.
// Nguồn: vn_accounting.api.stock (get_stock_defaults / list_assembly_entries /
// create_assembly_entry / create_manufacture_entry).
import { reactive, computed } from 'vue'
import { callMethod, toast } from '../../api.js'
import { norm, isoDate } from '../../lib/format.js'
import { resolveCompany } from '../gl/glUtil.js'

// Ba chế độ phiếu của modal
export const ASSEMBLY_MODES = {
  assemble: {
    key: 'assemble',
    title: 'Lắp ráp',
    purpose: 'Repack',
    targetLabel: 'Thành phẩm lắp ráp',
    compLabel: 'Linh kiện xuất kho',
    hint: 'Xuất linh kiện + nhập thành phẩm trên CÙNG một phiếu (Stock Entry Repack). Giá thành phẩm = tổng giá trị linh kiện xuất.'
  },
  disassemble: {
    key: 'disassemble',
    title: 'Tháo dỡ',
    purpose: 'Repack',
    targetLabel: 'Thành phẩm tháo dỡ',
    compLabel: 'Linh kiện nhập lại kho',
    hint: 'Xuất thành phẩm + nhập lại linh kiện trên CÙNG một phiếu (Stock Entry Repack). Giá linh kiện nhập lại lấy theo giá vốn hiện tại của mặt hàng.'
  },
  manufacture: {
    key: 'manufacture',
    title: 'Lệnh sản xuất',
    purpose: 'Manufacture',
    targetLabel: 'Thành phẩm sản xuất',
    compLabel: 'Nguyên vật liệu xuất kho',
    hint: 'Phiếu sản xuất GIẢN ĐƠN (Stock Entry Manufacture, không qua Lệnh SX/BOM ERPNext): xuất NVL + nhập thành phẩm một bước. Giá thành phẩm = tổng giá trị NVL xuất.'
  }
}

function newRow() {
  return { item_code: '', qty: 1, warehouse: '' }
}

export const asb = reactive({
  open: false,
  mode: 'assemble', // 'assemble' | 'disassemble' | 'manufacture'
  company: '',
  // Danh mục dựng form (get_stock_defaults)
  defLoading: false,
  defError: '',
  warehouses: [],
  items: [],
  // Giá trị nhập
  postingDate: isoDate(new Date()),
  targetItem: '',
  targetQty: 1,
  targetWarehouse: '',
  rows: [newRow()],
  saving: false,
  // Danh sách phiếu theo purpose (tab Lắp ráp tháo dỡ = Repack; Lệnh SX = Manufacture)
  listLoading: false,
  listError: '',
  listPurpose: 'Repack',
  entries: []
})

export const asbMeta = computed(() => ASSEMBLY_MODES[asb.mode] || ASSEMBLY_MODES.assemble)

export async function loadAssemblyEntries(purpose) {
  asb.listPurpose = purpose === 'Manufacture' ? 'Manufacture' : 'Repack'
  asb.listLoading = true
  asb.listError = ''
  try {
    if (!asb.company) asb.company = await resolveCompany()
    const rows = await callMethod('vn_accounting.api.stock.list_assembly_entries', {
      company: asb.company,
      purpose: asb.listPurpose,
      limit: 50
    })
    asb.entries = Array.isArray(rows) ? rows : []
  } catch (e) {
    asb.entries = []
    asb.listError = e.message || 'Không tải được danh sách phiếu'
  } finally {
    asb.listLoading = false
  }
}

async function loadDefaults() {
  asb.defLoading = true
  asb.defError = ''
  try {
    if (!asb.company) asb.company = await resolveCompany()
    const res = await callMethod('vn_accounting.api.stock.get_stock_defaults', {
      company: asb.company
    })
    asb.warehouses = (res && res.warehouses) || []
    asb.items = (res && res.items) || []
    const def = (res && res.default_warehouse) || (asb.warehouses[0] && asb.warehouses[0].name) || ''
    if (!asb.targetWarehouse) asb.targetWarehouse = def
    asb.rows.forEach((r) => {
      if (!r.warehouse) r.warehouse = def
    })
  } catch (e) {
    asb.warehouses = []
    asb.items = []
    asb.defError = e.message || 'Không tải được danh mục kho / hàng hóa'
  } finally {
    asb.defLoading = false
  }
}

export async function openAssembly(mode) {
  asb.mode = ASSEMBLY_MODES[mode] ? mode : 'assemble'
  asb.open = true
  asb.saving = false
  asb.postingDate = isoDate(new Date())
  asb.targetItem = ''
  asb.targetQty = 1
  asb.targetWarehouse = ''
  asb.rows = [newRow()]
  asb.defError = ''
  await loadDefaults()
}

export function closeAssembly() {
  if (asb.saving) return
  asb.open = false
}

export function addAsbRow() {
  const def = (asb.warehouses[0] && asb.warehouses[0].name) || ''
  asb.rows.push({ ...newRow(), warehouse: asb.rows[0] ? asb.rows[0].warehouse || def : def })
}
export function delAsbRow(i) {
  asb.rows.splice(i, 1)
  if (!asb.rows.length) addAsbRow()
}

// Gợi ý item (tìm theo mã + tên, không dấu)
export function asbItemMatches(q) {
  const n = norm(String(q || '').trim())
  const list = asb.items
  const out = !n
    ? list
    : list.filter((it) => norm(String(it.item_code) + ' ' + (it.item_name || '')).indexOf(n) >= 0)
  return out.slice(0, 8)
}

export async function saveAssembly(onSaved) {
  if (asb.saving) return null
  const m = asbMeta.value
  if (!(asb.targetItem || '').trim() || !(Number(asb.targetQty) > 0)) {
    toast('Chọn ' + m.targetLabel.toLowerCase() + ' và số lượng > 0', 'warning')
    return null
  }
  if (!asb.targetWarehouse) {
    toast('Chọn kho thành phẩm', 'warning')
    return null
  }
  const components = asb.rows
    .filter((r) => (r.item_code || '').trim() && Number(r.qty) > 0)
    .map((r) => ({ item_code: r.item_code.trim(), qty: Number(r.qty), warehouse: r.warehouse }))
  if (!components.length) {
    toast('Chưa có dòng ' + m.compLabel.toLowerCase() + ' nào (mã hàng + SL > 0)', 'warning')
    return null
  }
  if (components.some((c) => !c.warehouse)) {
    toast('Chọn kho cho từng dòng ' + m.compLabel.toLowerCase(), 'warning')
    return null
  }
  asb.saving = true
  try {
    const args = {
      company: asb.company,
      target_item: asb.targetItem.trim(),
      target_qty: Number(asb.targetQty),
      target_warehouse: asb.targetWarehouse,
      components,
      posting_date: asb.postingDate
    }
    let res
    if (asb.mode === 'manufacture') {
      res = await callMethod('vn_accounting.api.stock.create_manufacture_entry', args)
    } else {
      res = await callMethod('vn_accounting.api.stock.create_assembly_entry', {
        ...args,
        mode: asb.mode
      })
    }
    const name = (res && res.name) || ''
    toast('Đã ghi sổ phiếu ' + m.title.toLowerCase() + ' ' + name, 'success')
    asb.open = false
    await loadAssemblyEntries(m.purpose)
    if (typeof onSaved === 'function') onSaved()
    return name
  } catch (e) {
    toast('Không ghi sổ được phiếu: ' + (e.message || ''), 'danger')
    return null
  } finally {
    asb.saving = false
  }
}
