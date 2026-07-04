// stockStore.js — state + wiring API THẬT cho phân hệ Kho (Stock Entry).
// Nguồn dữ liệu: vn_accounting.api.stock (get_stock_defaults / list_stock_entries).
// Ghi: insertDoc + submitDoc Stock Entry. In: /printview mẫu 01-VT / 02-VT.
// Ba chiều phiếu: nhập (Material Receipt) / xuất (Material Issue) / chuyển (Material Transfer).
import { reactive, computed } from 'vue'
import { callMethod, insertDoc, submitDoc, toast } from '../../api.js'
import { norm, isoDate } from '../../lib/format.js'
import { resolveCompany } from '../gl/glUtil.js'

// Ba chiều phiếu — map sang stock_entry_type ERPNext + vn_stock_voucher_type (kế toán VN)
// mặc định + mẫu in tương ứng. voucherOptions trùng NGUYÊN VĂN options docfield
// Custom Field Stock Entry.vn_stock_voucher_type (setup/fields_stock.py).
export const STOCK_MODES = {
  receipt: {
    key: 'receipt',
    title: 'Nhập kho',
    stock_entry_type: 'Material Receipt',
    dir: 'in', // kho đích (to_warehouse)
    print: 'Phieu Nhap Kho 01-VT',
    voucherOptions: [
      'Nhập kho thành phẩm sản xuất',
      'Nhập kho hàng bán bị trả lại',
      'Nhập kho khác'
    ]
  },
  issue: {
    key: 'issue',
    title: 'Xuất kho',
    stock_entry_type: 'Material Issue',
    dir: 'out', // kho nguồn (from_warehouse)
    print: 'Phieu Xuat Kho 02-VT',
    voucherOptions: [
      'Xuất kho bán hàng',
      'Xuất kho sản xuất',
      'Xuất kho cho chi nhánh khác',
      'Xuất kho khác'
    ]
  },
  transfer: {
    key: 'transfer',
    title: 'Chuyển kho',
    stock_entry_type: 'Material Transfer',
    dir: 'both', // cả from_warehouse + to_warehouse
    print: 'Phieu Xuat Kho 02-VT',
    voucherOptions: [
      'Xuất kho kiêm vận chuyển nội bộ',
      'Xuất kho gửi bán đại lý',
      'Xuất chuyển kho nội bộ'
    ]
  }
}

function newRow() {
  return { item_code: '', item_name: '', uom: '', qty: 1, basic_rate: 0 }
}

export const st = reactive({
  open: false,
  mode: 'receipt', // 'receipt' | 'issue' | 'transfer'
  company: '',
  // Danh mục dựng form (get_stock_defaults)
  defLoading: false,
  defError: '',
  warehouses: [], // [{name}]
  items: [], // [{item_code, item_name, stock_uom, valuation_rate}]
  // Giá trị nhập
  postingDate: isoDate(new Date()),
  voucherType: '',
  fromWarehouse: '',
  toWarehouse: '',
  rows: [newRow()],
  saving: false,
  // Danh sách phiếu (list_stock_entries) — dùng ở tab "Nhập / Xuất kho"
  listLoading: false,
  listError: '',
  entries: []
})

export const modeMeta = computed(() => STOCK_MODES[st.mode] || STOCK_MODES.receipt)
export const total = computed(() =>
  st.rows.reduce((a, r) => a + (Number(r.qty) || 0) * (Number(r.basic_rate) || 0), 0)
)

// Cần cả kho nguồn/đích tùy chiều phiếu để bật nút Cất
export const needFrom = computed(() => modeMeta.value.dir === 'out' || modeMeta.value.dir === 'both')
export const needTo = computed(() => modeMeta.value.dir === 'in' || modeMeta.value.dir === 'both')

// ---------------- Danh sách phiếu (list_stock_entries) ----------------
export async function loadEntries() {
  st.listLoading = true
  st.listError = ''
  try {
    if (!st.company) st.company = await resolveCompany()
    const rows = await callMethod('vn_accounting.api.stock.list_stock_entries', {
      company: st.company,
      limit: 50
    })
    st.entries = Array.isArray(rows) ? rows : []
  } catch (e) {
    st.entries = []
    st.listError = e.message || 'Không tải được danh sách phiếu kho'
  } finally {
    st.listLoading = false
  }
}

// ---------------- Danh mục dựng form (get_stock_defaults) ----------------
async function loadDefaults() {
  st.defLoading = true
  st.defError = ''
  try {
    if (!st.company) st.company = await resolveCompany()
    const res = await callMethod('vn_accounting.api.stock.get_stock_defaults', {
      company: st.company
    })
    st.warehouses = (res && res.warehouses) || []
    st.items = (res && res.items) || []
    const def = (res && res.default_warehouse) || (st.warehouses[0] && st.warehouses[0].name) || ''
    // Gợi ý kho theo chiều phiếu
    if (needTo.value && !st.toWarehouse) st.toWarehouse = def
    if (needFrom.value && !st.fromWarehouse) st.fromWarehouse = def
  } catch (e) {
    st.warehouses = []
    st.items = []
    st.defError = e.message || 'Không tải được danh mục kho / hàng hóa'
  } finally {
    st.defLoading = false
  }
}

// ---------------- Mở / đóng modal ----------------
export async function openStock(mode) {
  st.mode = STOCK_MODES[mode] ? mode : 'receipt'
  st.open = true
  st.saving = false
  st.postingDate = isoDate(new Date())
  st.voucherType = modeMeta.value.voucherOptions[0] || ''
  st.fromWarehouse = ''
  st.toWarehouse = ''
  st.rows = [newRow()]
  st.defError = ''
  await loadDefaults()
}

export function closeStock() {
  if (st.saving) return
  st.open = false
}

// Đổi chiều phiếu ngay trong modal → cập nhật voucherType + kho gợi ý
export function setMode(mode) {
  if (!STOCK_MODES[mode] || st.mode === mode) return
  st.mode = mode
  st.voucherType = modeMeta.value.voucherOptions[0] || ''
  const def = st.warehouses[0] && st.warehouses[0].name
  if (needTo.value && !st.toWarehouse) st.toWarehouse = def || ''
  if (needFrom.value && !st.fromWarehouse) st.fromWarehouse = def || ''
}

// ---------------- Lưới hàng ----------------
export function addRow() {
  st.rows.push(newRow())
}
export function delRow(i) {
  st.rows.splice(i, 1)
  if (!st.rows.length) st.rows.push(newRow())
}

// Chọn item_code → tự điền tên + ĐVT + đơn giá (valuation_rate) từ danh mục items
export function fillItem(i, code) {
  const r = st.rows[i]
  if (!r) return
  r.item_code = code
  const it = st.items.find((x) => x.item_code === code)
  if (it) {
    r.item_name = it.item_name || ''
    r.uom = it.stock_uom || ''
    if (!(Number(r.basic_rate) > 0)) r.basic_rate = Number(it.valuation_rate) || 0
  }
}

// Gợi ý item cho ô chọn (tìm theo mã + tên, không dấu)
export function itemMatches(q) {
  const n = norm(String(q || '').trim())
  const list = st.items
  const out = !n
    ? list
    : list.filter((it) => norm(String(it.item_code) + ' ' + (it.item_name || '')).indexOf(n) >= 0)
  return out.slice(0, 8)
}

// ---------------- Dựng doc Stock Entry ----------------
function buildDoc() {
  const m = modeMeta.value
  const lines = st.rows.filter((r) => (r.item_code || '').trim() && Number(r.qty) > 0)
  if (!lines.length) {
    toast('Chưa có dòng hàng nào có mã hàng và số lượng > 0', 'warning')
    return null
  }
  if (needFrom.value && !st.fromWarehouse) {
    toast('Chọn kho xuất (kho nguồn) trước khi cất', 'warning')
    return null
  }
  if (needTo.value && !st.toWarehouse) {
    toast('Chọn kho nhập (kho đích) trước khi cất', 'warning')
    return null
  }
  const items = lines.map((r) => {
    const row = {
      item_code: r.item_code.trim(),
      qty: Number(r.qty) || 0,
      basic_rate: Number(r.basic_rate) || 0
    }
    if (needFrom.value) row.s_warehouse = st.fromWarehouse
    if (needTo.value) row.t_warehouse = st.toWarehouse
    return row
  })
  const doc = {
    doctype: 'Stock Entry',
    company: st.company,
    posting_date: st.postingDate,
    stock_entry_type: m.stock_entry_type,
    vn_stock_voucher_type: st.voucherType || undefined,
    items
  }
  if (needFrom.value) doc.from_warehouse = st.fromWarehouse
  if (needTo.value) doc.to_warehouse = st.toWarehouse
  return doc
}

// ---------------- Cất (insert) / Cất và ghi sổ (insert + submit) ----------------
export async function save(alsoSubmit) {
  if (st.saving) return null
  const doc = buildDoc()
  if (!doc) return null
  st.saving = true
  const m = modeMeta.value
  try {
    const res = await insertDoc(doc)
    let name = (res && res.name) || ''
    if (alsoSubmit && name) {
      try {
        const sub = await submitDoc({ ...res })
        name = (sub && sub.name) || name
        toast('Đã cất và ghi sổ ' + m.title.toLowerCase() + ' ' + name, 'success')
      } catch (e) {
        // Đã insert được nháp nhưng submit lỗi — báo THẬT, không nuốt
        toast('Đã cất nháp ' + name + ' nhưng ghi sổ lỗi: ' + (e.message || ''), 'danger')
        await loadEntries()
        return name
      }
    } else {
      toast('Đã cất nháp ' + m.title.toLowerCase() + ' ' + name, 'success')
    }
    await loadEntries()
    st.open = false
    return name
  } catch (e) {
    toast('Không cất được phiếu: ' + (e.message || ''), 'danger')
    return null
  } finally {
    st.saving = false
  }
}

// In phiếu — mở /printview theo mẫu 01-VT (nhập) / 02-VT (xuất/chuyển).
// Cần phiếu đã cất (có name); nếu chưa cất thì cất trước rồi in.
export async function saveAndPrint() {
  const name = await save(false)
  if (name) printEntry(name, st.mode)
}

export function printEntry(name, mode) {
  if (!name) return
  const m = STOCK_MODES[mode] || modeMeta.value
  const url =
    '/printview?doctype=Stock%20Entry&name=' +
    encodeURIComponent(name) +
    '&format=' +
    encodeURIComponent(m.print) +
    '&no_letterhead=0&_lang=vi'
  window.open(url, '_blank')
}

// Chiều phiếu suy từ vn_stock_voucher_type / stock_entry_type của 1 dòng list —
// để chọn đúng mẫu in khi in từ danh sách. Phiếu Repack (lắp ráp/tháo dỡ) và
// Manufacture (lệnh SX) có tab riêng → mode 'assembly' để KHÔNG lẫn vào 3 tab
// Nhập / Xuất / Chuyển kho.
export function modeOfEntry(row) {
  const t = String((row && row.stock_entry_type) || '')
  if (t === 'Material Receipt') return 'receipt'
  if (t === 'Material Transfer') return 'transfer'
  if (t === 'Repack' || t === 'Manufacture') return 'assembly'
  return 'issue'
}
