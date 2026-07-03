// periodicValStore.js — state + wiring API THẬT cho phân hệ TÍNH GIÁ XUẤT KHO
// (Vietnam Periodic Valuation — bình quân gia quyền CUỐI KỲ, nhân bản MISA "Tính giá xuất kho").
// Nguồn gợi ý: vn_accounting.api.periodic_valuation.get_pv_defaults (leaf 632 + kỳ mặc định).
// Tính: insertDoc "Vietnam Periodic Valuation" (nháp) + run_doc_method collect → dựng bảng
// item/kho theo BQGQ cả kỳ từ Stock Ledger Entry (engine report tinh_gia_xuat_kho_dinh_ky).
// Kết chuyển: submitDoc → JE điều chỉnh giá vốn (gộp chênh lệch theo TK tồn: Nợ 632/Có 15x hoặc ngược lại).
// Khuôn theo costingStore.js / stockCountStore.js: defLoading/defError, saving; toast kết quả THẬT.
import { reactive } from 'vue'
import { callMethod, insertDoc, submitDoc, getDoc, toast } from '../../api.js'
import { isoDate } from '../../lib/format.js'
import { resolveCompany } from '../gl/glUtil.js'

export const pv = reactive({
  open: false,
  company: '',
  // Danh mục dựng form (get_pv_defaults)
  defLoading: false,
  defError: '',
  cogsAccounts: [], // [{name, account_number, account_name}] — TK 632
  defaultCogsAccount: '',
  // Kỳ tính giá
  fromDate: '',
  toDate: '',
  postingDate: '',
  cogsAccount: '',
  // Bảng tính BQGQ (collect)
  docName: '', // tên bản nháp Vietnam Periodic Valuation đã insert
  collecting: false,
  collectError: '',
  collected: false, // đã bấm "Tính giá BQGQ" ít nhất 1 lần
  // rows: [{item_code, item_name, warehouse, open_qty, open_val, in_qty, in_val,
  //         avg_rate, out_qty, out_val_bqgq, out_val_booked, diff, inventory_account}]
  rows: [],
  totalBqgq: 0,
  totalBooked: 0,
  totalDiff: 0,
  saving: false
})

// ---------------- Danh mục dựng form (get_pv_defaults) ----------------
async function loadDefaults() {
  pv.defLoading = true
  pv.defError = ''
  try {
    if (!pv.company) pv.company = await resolveCompany()
    const res = await callMethod('vn_accounting.api.periodic_valuation.get_pv_defaults', {
      company: pv.company
    })
    pv.cogsAccounts = (res && res.cogs_accounts) || []
    pv.defaultCogsAccount =
      (res && res.default_cogs_account) ||
      (pv.cogsAccounts[0] && pv.cogsAccounts[0].name) ||
      ''
    if (!pv.cogsAccount) pv.cogsAccount = pv.defaultCogsAccount
    // Kỳ mặc định gợi ý từ server (đầu → cuối tháng hiện tại)
    if (res && res.default_from_date && !pv.fromDate) pv.fromDate = res.default_from_date
    if (res && res.default_to_date && !pv.toDate) pv.toDate = res.default_to_date
  } catch (e) {
    pv.cogsAccounts = []
    pv.defError = e.message || 'Không tải được danh mục tài khoản giá vốn'
  } finally {
    pv.defLoading = false
  }
}

// ---------------- Mở / đóng modal ----------------
export async function openPeriodicVal() {
  const now = new Date()
  pv.open = true
  pv.saving = false
  // Kỳ mặc định: đầu tháng hiện tại → hôm nay; ngày hạch toán = cuối kỳ
  pv.fromDate = isoDate(new Date(now.getFullYear(), now.getMonth(), 1))
  pv.toDate = isoDate(now)
  pv.postingDate = pv.toDate
  pv.cogsAccount = ''
  pv.docName = ''
  pv.collected = false
  pv.collectError = ''
  pv.rows = []
  pv.totalBqgq = 0
  pv.totalBooked = 0
  pv.totalDiff = 0
  pv.defError = ''
  await loadDefaults()
}

export function closePeriodicVal() {
  if (pv.saving || pv.collecting) return
  pv.open = false
}

// ---------------- Tính giá BQGQ (insert nháp + collect) ----------------
// Insert 1 bản nháp Vietnam Periodic Valuation rồi run_doc_method collect (server
// dựng lại dòng theo BQGQ cả kỳ từ Stock Ledger Entry). Trả bảng item/kho + tổng chênh lệch.
export async function collectValuation() {
  if (pv.collecting) return
  if (!(pv.fromDate && pv.toDate)) {
    toast('Nhập đầy đủ Từ ngày và Đến ngày trước khi tính', 'warning')
    return
  }
  pv.collecting = true
  pv.collectError = ''
  try {
    if (!pv.company) pv.company = await resolveCompany()
    // Nếu đã có bản nháp trước đó (bấm tính lại) → cập nhật kỳ rồi collect lại.
    let name = pv.docName
    if (!name) {
      const doc = {
        doctype: 'Vietnam Periodic Valuation',
        company: pv.company,
        from_date: pv.fromDate,
        to_date: pv.toDate,
        posting_date: pv.postingDate,
        cogs_account: pv.cogsAccount || pv.defaultCogsAccount
      }
      const res = await insertDoc(doc)
      name = (res && res.name) || ''
      pv.docName = name
    } else {
      // Cập nhật kỳ / TK giá vốn của bản nháp hiện có trước khi collect lại
      await callMethod('frappe.client.set_value', {
        doctype: 'Vietnam Periodic Valuation',
        name,
        fieldname: {
          from_date: pv.fromDate,
          to_date: pv.toDate,
          posting_date: pv.postingDate,
          cogs_account: pv.cogsAccount || pv.defaultCogsAccount
        }
      })
    }
    if (!name) throw new Error('Không tạo được bản nháp kỳ tính giá')

    const res = await callMethod('run_doc_method', {
      dt: 'Vietnam Periodic Valuation',
      dn: name,
      method: 'collect'
    })
    pv.rows = ((res && res.lines) || []).map((r) => ({
      item_code: r.item_code,
      item_name: r.item_name || r.item_code,
      warehouse: r.warehouse,
      open_qty: Number(r.open_qty) || 0,
      open_val: Number(r.open_val) || 0,
      in_qty: Number(r.in_qty) || 0,
      in_val: Number(r.in_val) || 0,
      avg_rate: Number(r.avg_rate) || 0,
      out_qty: Number(r.out_qty) || 0,
      out_val_bqgq: Number(r.out_val_bqgq) || 0,
      out_val_booked: Number(r.out_val_booked) || 0,
      diff: Number(r.diff) || 0,
      inventory_account: r.inventory_account || ''
    }))
    pv.totalBqgq = Number(res && res.total_bqgq_cogs) || 0
    pv.totalBooked = Number(res && res.total_booked_cogs) || 0
    pv.totalDiff = Number(res && res.total_diff) || 0
    pv.collected = true
    toast('Đã tính giá BQGQ ' + pv.rows.length + ' dòng mặt hàng/kho', 'success')
  } catch (e) {
    pv.rows = []
    pv.collectError = e.message || 'Không tính được giá xuất kho BQGQ'
  } finally {
    pv.collecting = false
  }
}

// ---------------- Cất & Kết chuyển (submit → JE điều chỉnh giá vốn) ----------------
export async function saveValuation(onSaved) {
  if (pv.saving) return null
  if (!pv.docName) {
    toast('Bấm "Tính giá BQGQ" để đổ số liệu trước khi kết chuyển', 'warning')
    return null
  }
  if (!pv.rows.length) {
    toast('Kỳ này không có mặt hàng nào có phát sinh để tính giá', 'warning')
    return null
  }
  pv.saving = true
  try {
    // Đọc lại doc nháp (server đã lưu dòng khi collect) rồi submit.
    const doc = await getDoc('Vietnam Periodic Valuation', pv.docName)
    const sub = await submitDoc(doc)
    const name = (sub && sub.name) || pv.docName
    const je = sub && sub.journal_entry
    toast(
      je
        ? 'Đã kết chuyển ' + name + ' — JE điều chỉnh giá vốn ' + je
        : 'Đã kết chuyển ' + name + ' — tổng chênh lệch ≈ 0, không cần điều chỉnh',
      'success'
    )
    pv.open = false
    if (typeof onSaved === 'function') onSaved()
    return name
  } catch (e) {
    toast('Không kết chuyển được kỳ tính giá xuất kho: ' + (e.message || ''), 'danger')
    return null
  } finally {
    pv.saving = false
  }
}
