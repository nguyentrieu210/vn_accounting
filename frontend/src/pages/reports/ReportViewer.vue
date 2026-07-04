<script setup>
// ReportViewer — panel phải Trung tâm báo cáo (port design dòng 1267-1318)
// WIRE THẬT: chạy frappe.desk.query_report.run qua runReport() cho report có props.report.report
// Filter gửi lên đối chiếu đúng định nghĩa report thật (xem reportCatalog.js):
//   - luôn: company + to_date; from_date trừ khi report.asOfOnly (B01 DN)
//   - account khi report.needsAccount (S03b, S07 — S07 giới hạn TK 111%)
import { onMounted, reactive, ref, watch } from 'vue'
import { getList, runReport, toast } from '../../api.js'
import { SAVED_FILTERS_KEY, loadSavedFilters } from './savedFilters.js'

const props = defineProps({
  report: { type: Object, required: true }, // {code, name, report, needsAccount?, accountNumberLike?, asOfOnly?}
  initialFilters: { type: Object, default: null } // bộ lọc đã lưu (tab Đã lưu) áp lại khi mở
})

function pad(n) { return String(n).padStart(2, '0') }
function iso(y, m, d) { return y + '-' + pad(m) + '-' + pad(d) }

// Kỳ mặc định = quý trước đã chốt (hôm nay 02/07/2026 → Quý 2/2026, khớp design)
function prevQuarterRange() {
  const now = new Date()
  const y = now.getFullYear()
  const cq = Math.ceil((now.getMonth() + 1) / 3)
  const py = cq === 1 ? y - 1 : y
  const pq = cq === 1 ? 4 : cq - 1
  const endM = pq * 3
  return {
    from: iso(py, endM - 2, 1),
    to: iso(py, endM, new Date(py, endM, 0).getDate())
  }
}

const defRange = prevQuarterRange()
const companies = ref([])
const accounts = ref([])
const items = ref([]) // danh sách mã hàng (report needsItem: So Chi Tiet Vat Tu Hang Hoa)
const warehouses = ref([]) // danh sách kho (report needsWarehouse: Thẻ kho)
const parties = ref([]) // [{name, label}] Khách hàng/NCC (report needsParty: các báo cáo công nợ)
const flt = reactive({
  company: localStorage.getItem('toka-company') || '', // theo topbar
  from_date: (props.initialFilters && props.initialFilters.from_date) || defRange.from,
  to_date: (props.initialFilters && props.initialFilters.to_date) || defRange.to,
  account: (props.initialFilters && props.initialFilters.account) || '',
  item_code: (props.initialFilters && props.initialFilters.item_code) || '',
  warehouse: (props.initialFilters && props.initialFilters.warehouse) || '',
  party: (props.initialFilters && props.initialFilters.party) || '' // '' = tất cả đối tượng
})
if (props.initialFilters && props.initialFilters.company) flt.company = props.initialFilters.company
const loading = ref(true)
const error = ref('')
const columns = ref([])
const rows = ref([])
const summary = ref([])
const asOf = ref('')

function stamp() {
  const d = new Date()
  asOf.value = `${pad(d.getDate())}/${pad(d.getMonth() + 1)}/${d.getFullYear()} ${pad(d.getHours())}:${pad(d.getMinutes())}`
}

// ---- chuẩn hóa columns Frappe (dict hoặc chuỗi "Label:Fieldtype/Options:Width") ----
const NUM_TYPES = ['Currency', 'Float', 'Int', 'Percent']
function normCols(cols) {
  return (cols || []).map((c, i) => {
    if (typeof c === 'string') {
      const parts = c.split(':')
      return { label: parts[0] || '', fieldname: 'col' + i, fieldtype: (parts[1] || '').split('/')[0], idx: i }
    }
    return { label: c.label || c.fieldname || '', fieldname: c.fieldname || 'col' + i, fieldtype: c.fieldtype || '', idx: i }
  })
}
function isNum(col) { return NUM_TYPES.includes(col.fieldtype) }
function cellRaw(row, col) {
  const v = Array.isArray(row) ? row[col.idx] : row[col.fieldname]
  return v === undefined || v === null ? '' : v
}
// căn phải chấm nghìn, số âm trong ngoặc (màu đỏ ở template)
function fmtNum(v) {
  if (v === '' || v === null || v === undefined) return ''
  const n = Number(v)
  if (Number.isNaN(n)) return String(v)
  const abs = Math.round(Math.abs(n)).toLocaleString('vi-VN')
  return n < 0 ? `(${abs})` : abs
}
function cellText(row, col) {
  const v = cellRaw(row, col)
  return isNum(col) || typeof v === 'number' ? fmtNum(v) : String(v)
}
function cellNeg(row, col) {
  const v = cellRaw(row, col)
  return (isNum(col) || typeof v === 'number') && Number(v) < 0
}
function rowIndent(row) {
  return !Array.isArray(row) && row && row.indent ? row.indent * 16 : 0
}

// ---- danh sách tài khoản cho filter (theo company + giới hạn của report, vd S07 chỉ TK 111%) ----
async function loadAccounts() {
  if (!props.report.needsAccount) return
  const filters = { is_group: 0 }
  if (flt.company) filters.company = flt.company
  if (props.report.accountNumberLike) filters.account_number = ['like', props.report.accountNumberLike]
  const as = await getList('Account', filters, ['name'], 500)
  accounts.value = (as || []).map((a) => a.name)
  if (!flt.account || !accounts.value.includes(flt.account)) {
    // mặc định: S03b ưu tiên TK 131 (như design), còn lại lấy TK đầu tiên
    flt.account = accounts.value.find((a) => a.indexOf('131') === 0) || accounts.value[0] || ''
  }
}

// ---- danh sách mã hàng cho filter (report needsItem: item_code reqd) ----
async function loadItems() {
  if (!props.report.needsItem) return
  const its = await getList('Item', { is_stock_item: 1 }, ['name'], 500)
  items.value = (its || []).map((i) => i.name)
  if (!flt.item_code || !items.value.includes(flt.item_code)) {
    flt.item_code = items.value[0] || ''
  }
}

// ---- danh sách Kho cho filter (report needsWarehouse: Thẻ kho — kho leaf theo company) ----
async function loadWarehouses() {
  if (!props.report.needsWarehouse) return
  const filters = { is_group: 0, disabled: 0 }
  if (flt.company) filters.company = flt.company
  const whs = await getList('Warehouse', filters, ['name'], 500)
  warehouses.value = (whs || []).map((w) => w.name)
  if (!flt.warehouse || !warehouses.value.includes(flt.warehouse)) {
    flt.warehouse = warehouses.value[0] || ''
  }
}

// ---- danh sách Khách hàng/NCC cho filter (report needsParty: báo cáo công nợ) ----
async function loadParties() {
  if (!props.report.needsParty) return
  const dt = props.report.partyType === 'Supplier' ? 'Supplier' : 'Customer'
  const nameField = dt === 'Supplier' ? 'supplier_name' : 'customer_name'
  const rows = await getList(dt, {}, ['name', nameField], 500)
  parties.value = (rows || []).map((r) => ({ name: r.name, label: r[nameField] || r.name }))
}

// ---- chạy report thật ----
async function load() {
  if (!props.report || !props.report.report) return
  loading.value = true
  error.value = ''
  try {
    const filters = { company: flt.company, to_date: flt.to_date }
    if (!props.report.asOfOnly) filters.from_date = flt.from_date
    if (props.report.needsAccount) {
      if (!flt.account) await loadAccounts()
      filters.account = flt.account
    }
    if (props.report.needsItem) {
      if (!flt.item_code) await loadItems()
      filters.item_code = flt.item_code
    }
    if (props.report.needsWarehouse) {
      if (!flt.warehouse) await loadWarehouses()
      filters.warehouse = flt.warehouse
    }
    // needsParty: chỉ gửi khi chọn 1 đối tượng cụ thể ('' = tất cả). Key theo report.partyKey.
    if (props.report.needsParty && flt.party) {
      filters[props.report.partyKey || 'party'] = flt.party
    }
    // presetFilters: entry catalog khóa sẵn tham số engine (vd axis của report tham số hóa trục)
    // — 1 Script Report phủ nhiều báo cáo MISA. Ghi đè SAU CÙNG để không bị filter UI đè.
    if (props.report.presetFilters) Object.assign(filters, props.report.presetFilters)
    const m = await runReport(props.report.report, filters)
    columns.value = normCols(m && m.columns)
    rows.value = (m && m.result) || []
    summary.value = (m && m.report_summary) || []
    stamp()
  } catch (e) {
    error.value = (e && e.message) || 'Không chạy được báo cáo'
    columns.value = []
    rows.value = []
    summary.value = []
  } finally {
    loading.value = false
  }
}

async function onCompanyChange() {
  if (props.report.needsAccount) {
    flt.account = ''
    try { await loadAccounts() } catch (e) { /* lỗi hiện ở state error khi load() */ }
  }
  if (props.report.needsWarehouse) {
    flt.warehouse = ''
    try { await loadWarehouses() } catch (e) { /* lỗi hiện ở state error khi load() */ }
  }
  load()
}

onMounted(async () => {
  try {
    const cs = await getList('Company', {}, ['name'], 0)
    companies.value = (cs || []).map((c) => c.name)
    if (!flt.company || !companies.value.includes(flt.company)) {
      flt.company = companies.value[0] || flt.company
    }
  } catch (e) {
    // không đọc được Company → load() sẽ hiện state lỗi + nút thử lại
  }
  try {
    await loadAccounts()
  } catch (e) { /* như trên */ }
  try {
    await loadItems()
  } catch (e) { /* như trên */ }
  try {
    await loadWarehouses()
  } catch (e) { /* như trên */ }
  try {
    await loadParties()
  } catch (e) { /* như trên */ }
  load()
})
watch(() => props.report && props.report.code, async () => {
  // đổi report → tải lại danh mục đối tượng + reset lựa chọn party
  flt.party = ''
  try { await loadParties() } catch (e) { /* lỗi hiện ở state error */ }
  load()
})

// ---- Lưu bộ lọc (THẬT — localStorage, đọc lại ở tab "Đã lưu") ----
function saveFilter() {
  const list = loadSavedFilters()
  const item = {
    id: Date.now().toString(36),
    code: props.report.code,
    name: props.report.name,
    filters: {
      company: flt.company,
      from_date: props.report.asOfOnly ? null : flt.from_date,
      to_date: flt.to_date,
      account: props.report.needsAccount ? flt.account : null,
      item_code: props.report.needsItem ? flt.item_code : null,
      warehouse: props.report.needsWarehouse ? flt.warehouse : null,
      party: props.report.needsParty ? flt.party : null
    },
    savedAt: new Date().toISOString()
  }
  list.unshift(item)
  localStorage.setItem(SAVED_FILTERS_KEY, JSON.stringify(list.slice(0, 50)))
  toast('Đã lưu bộ lọc (cục bộ trên trình duyệt này) — xem tab Đã lưu', 'success')
}

function escHtml(s) {
  return String(s).replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;')
}
function exportExcel() {
  if (!columns.value.length) { toast('Chưa có dữ liệu để xuất', 'warning'); return }
  let html = '<table border="1"><tr>' + columns.value.map((c) => '<th>' + escHtml(c.label) + '</th>').join('') + '</tr>'
  for (const r of rows.value) {
    html += '<tr>' + columns.value.map((c) => '<td>' + escHtml(cellText(r, c)) + '</td>').join('') + '</tr>'
  }
  html += '</table>'
  const blob = new Blob(['﻿<html><head><meta charset="utf-8"></head><body>' + html + '</body></html>'], { type: 'application/vnd.ms-excel' })
  const a = document.createElement('a')
  a.href = URL.createObjectURL(blob)
  a.download = props.report.code.replace(/[\\/]/g, '-') + '.xls'
  a.click()
  URL.revokeObjectURL(a.href)
  toast('Đang xuất ' + props.report.code + ' ra Excel…', 'success')
}
// PDF server-side chưa có Print Format cho query report — nút disabled, trạng thái thật
function doPrint() {
  // In qua window.print() — @media print bên dưới chỉ in vùng báo cáo
  window.print()
}
</script>

<template>
  <div style="flex:1;overflow-y:auto;min-width:0">
    <div style="padding:18px 24px 40px;max-width:1100px">
      <div style="display:flex;align-items:center;gap:10px;flex-wrap:wrap">
        <span style="font-size:10.5px;font-weight:600;color:var(--primary);background:var(--primary-soft);border-radius:5px;padding:3px 8px;font-variant-numeric:tabular-nums">{{ report.code }}</span>
        <h2 style="margin:0;font-size:17px;font-weight:600;letter-spacing:-.01em">{{ report.name }}</h2>
        <div style="flex:1"></div>
        <button class="btn-ghost" @click="saveFilter" style="height:30px;padding:0 11px;border:1px solid var(--border);border-radius:7px;background:var(--surface);color:var(--muted);font-size:12px;font-weight:500;cursor:pointer">Lưu bộ lọc</button>
        <button class="btn-ghost" @click="exportExcel" style="height:30px;padding:0 11px;border:1px solid var(--border);border-radius:7px;background:var(--surface);color:var(--muted);font-size:12px;font-weight:500;cursor:pointer">Xuất Excel</button>
        <button disabled title="Chưa kết nối mẫu in PDF server — dùng nút In (Ctrl+P chọn Save as PDF)" style="height:30px;padding:0 11px;border:1px solid var(--border);border-radius:7px;background:var(--surface);color:var(--faint);font-size:12px;font-weight:500;cursor:not-allowed;opacity:.6">PDF</button>
        <button class="btn-primary" @click="doPrint" style="display:flex;align-items:center;gap:6px;height:30px;padding:0 12px;border:none;border-radius:7px;background:var(--primary);color:#fff;font-size:12px;font-weight:600;cursor:pointer"><svg viewBox="0 0 20 20" width="13" height="13" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"><path d="M6 7V3h8v4M6 14H3.5V7h13V14H14M6 11.5h8V17H6z"></path></svg>In</button>
      </div>

      <!-- filter bar: Company / kỳ / TK — theo định nghĩa filter thật của từng report -->
      <div style="display:flex;align-items:center;gap:8px;margin-top:12px;flex-wrap:wrap">
        <span style="display:flex;align-items:center;gap:6px;height:30px;padding:0 11px;border:1px solid var(--border);border-radius:7px;background:var(--surface);font-size:12px;color:var(--text)">
          <span style="color:var(--faint)">Công ty:</span>
          <select v-model="flt.company" @change="onCompanyChange" style="border:none;outline:none;background:transparent;color:var(--text);font-size:12px;font-family:inherit;max-width:220px;cursor:pointer">
            <option v-for="c in companies" :key="c" :value="c">{{ c }}</option>
          </select>
        </span>
        <span style="display:flex;align-items:center;gap:6px;height:30px;padding:0 11px;border:1px solid var(--border);border-radius:7px;background:var(--surface);font-size:12px;color:var(--text)">
          <span style="color:var(--faint)">{{ report.asOfOnly ? 'Đến ngày:' : 'Kỳ:' }}</span>
          <template v-if="!report.asOfOnly">
            <input type="date" v-model="flt.from_date" @change="load" style="border:none;outline:none;background:transparent;color:var(--text);font-size:12px;font-family:inherit">
            →
          </template>
          <input type="date" v-model="flt.to_date" @change="load" style="border:none;outline:none;background:transparent;color:var(--text);font-size:12px;font-family:inherit">
        </span>
        <span v-if="report.needsAccount" style="display:flex;align-items:center;gap:6px;height:30px;padding:0 11px;border:1px solid var(--border);border-radius:7px;background:var(--surface);font-size:12px;color:var(--text)">
          <span style="color:var(--faint)">Tài khoản:</span>
          <select v-model="flt.account" @change="load" style="border:none;outline:none;background:transparent;color:var(--text);font-size:12px;font-family:inherit;max-width:240px;cursor:pointer">
            <option v-for="a in accounts" :key="a" :value="a">{{ a }}</option>
          </select>
        </span>
        <span v-if="report.needsItem" style="display:flex;align-items:center;gap:6px;height:30px;padding:0 11px;border:1px solid var(--border);border-radius:7px;background:var(--surface);font-size:12px;color:var(--text)">
          <span style="color:var(--faint)">Mã hàng:</span>
          <select v-model="flt.item_code" @change="load" style="border:none;outline:none;background:transparent;color:var(--text);font-size:12px;font-family:inherit;max-width:240px;cursor:pointer">
            <option v-for="i in items" :key="i" :value="i">{{ i }}</option>
          </select>
        </span>
        <span v-if="report.needsWarehouse" style="display:flex;align-items:center;gap:6px;height:30px;padding:0 11px;border:1px solid var(--border);border-radius:7px;background:var(--surface);font-size:12px;color:var(--text)">
          <span style="color:var(--faint)">Kho:</span>
          <select v-model="flt.warehouse" @change="load" style="border:none;outline:none;background:transparent;color:var(--text);font-size:12px;font-family:inherit;max-width:240px;cursor:pointer">
            <option v-for="w in warehouses" :key="w" :value="w">{{ w }}</option>
          </select>
        </span>
        <span v-if="report.needsParty" style="display:flex;align-items:center;gap:6px;height:30px;padding:0 11px;border:1px solid var(--border);border-radius:7px;background:var(--surface);font-size:12px;color:var(--text)">
          <span style="color:var(--faint)">{{ report.partyType === 'Supplier' ? 'Nhà cung cấp:' : 'Khách hàng:' }}</span>
          <select v-model="flt.party" @change="load" style="border:none;outline:none;background:transparent;color:var(--text);font-size:12px;font-family:inherit;max-width:260px;cursor:pointer">
            <option value="">Tất cả</option>
            <option v-for="p in parties" :key="p.name" :value="p.name">{{ p.name }} — {{ p.label }}</option>
          </select>
        </span>
        <span style="font-size:11.5px;color:var(--faint)">Số liệu tính đến {{ asOf || '—' }} ↻</span>
      </div>

      <!-- bảng kết quả generic từ runReport — id bc-print-area: vùng duy nhất được in -->
      <div id="bc-print-area" style="margin-top:14px;background:var(--surface);border:1px solid var(--border);border-radius:10px;box-shadow:var(--shadow);overflow:hidden">
        <!-- state loading -->
        <div v-if="loading" style="padding:40px 16px;text-align:center;color:var(--faint);font-size:12.5px">
          <span class="bc-spin" style="display:inline-block;width:14px;height:14px;border:2px solid var(--border2);border-top-color:var(--primary);border-radius:99px;vertical-align:-3px;margin-right:8px"></span>
          Đang chạy báo cáo {{ report.code }}…
        </div>
        <!-- state lỗi + thử lại -->
        <div v-else-if="error" style="padding:36px 16px;text-align:center">
          <div style="color:var(--danger);font-size:12.5px">{{ error }}</div>
          <button class="btn-ghost" style="margin-top:12px;height:30px;padding:0 14px;border:1px solid var(--border);border-radius:7px;background:var(--surface);color:var(--text);font-size:12.5px;font-weight:500;cursor:pointer" @click="load">Thử lại</button>
        </div>
        <div v-else-if="!columns.length" style="padding:40px 16px;text-align:center;color:var(--faint);font-size:12.5px">Báo cáo không trả về cột dữ liệu — thử đổi bộ lọc rồi chạy lại</div>
        <div v-else style="overflow:auto;max-height:calc(100vh - 320px)">
          <table style="width:100%;min-width:860px;border-collapse:separate;border-spacing:0;font-size:13px">
            <thead>
              <tr>
                <th
                  v-for="c in columns"
                  :key="c.fieldname"
                  :style="{
                    position: 'sticky', top: 0, zIndex: 3, padding: '7px 12px',
                    background: 'var(--surface2)', borderBottom: '1px solid var(--border)',
                    textAlign: isNum(c) ? 'right' : 'left',
                    fontSize: '11.5px', fontWeight: 600, color: 'var(--muted)', whiteSpace: 'nowrap'
                  }"
                >{{ c.label }}</th>
              </tr>
            </thead>
            <tbody>
              <tr v-for="(r, ri) in rows" :key="ri" class="bc-row">
                <td
                  v-for="(c, ci) in columns"
                  :key="c.fieldname"
                  :style="{
                    padding: '8px 12px',
                    paddingLeft: ci === 0 ? (12 + rowIndent(r)) + 'px' : '12px',
                    borderBottom: '1px solid var(--border)',
                    textAlign: isNum(c) ? 'right' : 'left',
                    fontVariantNumeric: 'tabular-nums',
                    fontWeight: isNum(c) ? 500 : 400,
                    color: cellNeg(r, c) ? 'var(--danger)' : 'var(--text)',
                    whiteSpace: 'nowrap', maxWidth: '340px', overflow: 'hidden', textOverflow: 'ellipsis'
                  }"
                >{{ cellText(r, c) }}</td>
              </tr>
              <!-- state rỗng -->
              <tr v-if="!rows.length">
                <td :colspan="columns.length" style="padding:26px 16px;text-align:center;color:var(--faint);font-size:12.5px;border-bottom:1px solid var(--border)">Không có số liệu trong kỳ đã chọn — đổi kỳ hoặc nhập chứng từ trước</td>
              </tr>
            </tbody>
          </table>
        </div>
        <!-- footer tổng (report_summary từ Frappe, nếu report trả về) -->
        <div v-if="!loading && !error && summary.length" style="display:flex;justify-content:space-between;padding:9px 16px;border-top:1px solid var(--border);background:var(--surface2);font-size:12.5px">
          <span style="display:flex;gap:18px;font-variant-numeric:tabular-nums;flex-wrap:wrap">
            <span v-for="(s, si) in summary" :key="si" style="color:var(--muted)">{{ s.label }}: <b style="font-weight:600;color:var(--text)">{{ typeof s.value === 'number' ? fmtNum(s.value) : s.value }}</b></span>
          </span>
        </div>
      </div>
    </div>
  </div>
</template>

<style scoped>
/* style-hover từ design → class :hover */
.btn-ghost:hover { color: var(--text) !important; border-color: var(--border2) !important; }
.btn-primary:hover { background: var(--primary-h) !important; }
.bc-row:hover td { background: var(--surface2); }
.bc-spin { animation: bcspin .7s linear infinite; }
@keyframes bcspin { to { transform: rotate(360deg); } }
</style>

<style>
/* In: chỉ in vùng báo cáo (#bc-print-area) — ẩn shell/sidebar/filter khi window.print() */
@media print {
  body * { visibility: hidden !important; }
  #bc-print-area, #bc-print-area * { visibility: visible !important; }
  #bc-print-area {
    position: absolute !important;
    left: 0 !important;
    top: 0 !important;
    width: 100% !important;
    border: none !important;
    box-shadow: none !important;
  }
  #bc-print-area > div { max-height: none !important; overflow: visible !important; }
}
</style>
