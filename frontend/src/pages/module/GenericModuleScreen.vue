<script setup>
// GenericModuleScreen — màn "19 Module nghiệp vụ" (data-driven), port pixel-faithful
// từ design (dòng 2531-2589). SỐ LIỆU (metrics + rows) lấy THẬT qua GM_LOADERS
// (gmLoaders.js → doctype thật: Bin/Item, Vietnam Tool and Supplies, Asset, Budget).
//
// Thanh tab từng phân hệ bám 1:1 MISA (docs/MISA_Tab_Structure_Audit.md mục 6-9, 11):
//   Kho:        Quy trình | Biểu đồ | Nhập kho | Xuất kho | Chuyển kho | Lệnh sản xuất |
//               Lắp ráp, tháo dỡ | Kiểm kê | Báo cáo | Khác ▼ (Tồn kho hiện thời ·
//               Tính giá xuất kho BQGQ · Hàng hóa, dịch vụ)
//   CCDC:       Quy trình | Sổ theo dõi CCDC ('list') | Quản lý CCDC ('main') |
//               Chi phí trả trước | Báo cáo
//   TSCĐ:       Quy trình | Sổ tài sản ('list') | Ghi tăng | Tính khấu hao | Đánh giá lại |
//               Điều chuyển | Ghi giảm | Kiểm kê | Báo cáo
//   Tiền lương: Quy trình | Chấm công | Tổng hợp chấm công | Tính lương ('main') |
//               Hạch toán chi phí | Khấu trừ thuế TNCN | Báo cáo
//   Giá thành:  Quy trình | SX liên tục - Giản đơn | Hệ số, tỷ lệ | Phân bước | Công trình |
//               Đơn hàng | Hợp đồng | Báo cáo  (tab theo PHƯƠNG PHÁP — 5 phương pháp đã có
//               modal CostingPeriodModal, preset costing_method theo tab; Phân bước để v2)
//   Ngân sách:  giữ nguyên (MISA không có phân hệ tương ứng).
//
// Tab chưa dựng backend → WorkspacePlaceholder TRUNG THỰC (không toast giả); tab thao tác
// qua modal → GmGuideBlock (nút mở modal thật). 4 state dữ liệu: loading (skeleton) /
// empty (empty-state + CTA) / error (thử lại) / inactive (phân hệ chưa kích hoạt).
import { computed, onMounted, reactive, ref, watch } from 'vue'
import { useRouter } from 'vue-router'
import { callMethod, getList, toast } from '../../api.js'
import { norm, fmt, fmtDate } from '../../lib/format.js'
import { NAV } from '../../nav'
import { GM_CONFIG } from './gmData.js'
import { GM_LOADERS } from './gmLoaders.js'
import { resolveCompany } from '../gl/glUtil.js'
import StockEntryModal from './StockEntryModal.vue'
import { st as stockState, openStock, loadEntries, printEntry, modeOfEntry, STOCK_MODES } from './stockStore.js'
import StockCountModal from './StockCountModal.vue'
import { openStockCount } from './stockCountStore.js'
import AssemblyModal from './AssemblyModal.vue'
import { asb, openAssembly, loadAssemblyEntries } from './assemblyStore.js'
import AssetCountModal from './AssetCountModal.vue'
import { ak, openAssetCount, loadAssetCounts } from './assetCountStore.js'
import PeriodicValuationModal from './PeriodicValuationModal.vue'
import { openPeriodicVal } from './periodicValStore.js'
import CcdcFormModal from './CcdcFormModal.vue'
import { cc as ccdcState, openCcdc, loadCcdc } from './ccdcStore.js'
import AllocationRunModal from './AllocationRunModal.vue'
import { openAllocation } from './allocationStore.js'
import PrepaidFormModal from './PrepaidFormModal.vue'
import { openPrepaid } from './prepaidStore.js'
import AssetFormModal from './AssetFormModal.vue'
import AssetRevalueModal from './AssetRevalueModal.vue'
import AssetTransferModal from './AssetTransferModal.vue'
import AssetSellModal from './AssetSellModal.vue'
import { as as assetState, openAsset, loadAssets as loadAssetList, openScrap, closeScrap, doScrap, openRevalue, openTransfer, openSell, printAssetCard } from './assetStore.js'
import DocDetailPanel from './DocDetailPanel.vue'
import BudgetFormModal from './BudgetFormModal.vue'
import { openBudget } from './budgetStore.js'
import SalarySheetModal from './SalarySheetModal.vue'
import { openSalarySheet } from './payrollStore.js'
import PaySalaryModal from './PaySalaryModal.vue'
import { openPaySalary } from './payrollStore.js'
import CostingPeriodModal from './CostingPeriodModal.vue'
import { openCosting, gt as costingState, METHOD_SIMPLE, METHOD_COEFF, METHOD_ORDER, METHOD_PROJECT, METHOD_CONTRACT, methodHint } from './costingStore.js'
import ModuleWorkspace from '../workspace/ModuleWorkspace.vue'
import WorkspacePlaceholder from '../workspace/WorkspacePlaceholder.vue'
import GmGuideBlock from './GmGuideBlock.vue'
import GmReportShortcuts from './GmReportShortcuts.vue'
import ProcessFlowPage from '../ProcessFlowPage.vue'
import ModuleChartsPage from '../ModuleChartsPage.vue'

const props = defineProps({ modKey: { type: String, required: true } })
const router = useRouter()

function nowHHMM() {
  const d = new Date()
  return String(d.getHours()).padStart(2, '0') + ':' + String(d.getMinutes()).padStart(2, '0')
}
const asOf = ref(nowHHMM())

const q = ref('')
const cfg = computed(() => GM_CONFIG[props.modKey] || {})
const modName = computed(() => (NAV.find((n) => n.key === props.modKey) || {}).label || '')

// ---------------- State dữ liệu THẬT: loading / error / metrics / rows ----------------
const s = reactive({ loading: true, error: false, metrics: [], rows: [] })

const isKho = computed(() => props.modKey === 'inventory')
const isTools = computed(() => props.modKey === 'tools')
const isAssets = computed(() => props.modKey === 'assets')
const isBudget = computed(() => props.modKey === 'budget')
const isPayroll = computed(() => props.modKey === 'payroll')
const isCosting = computed(() => props.modKey === 'costing')

const CCDC_STATUS_BADGE = {
  'Đang sử dụng': ['success', 'Đang phân bổ'],
  'Đã phân bổ hết': ['gray', 'Đã phân bổ hết'],
  'Đã ghi giảm': ['danger', 'Đã ghi giảm']
}
const ccdcRows = computed(() =>
  (ccdcState.rows || []).map((r) => {
    const badge =
      r.docstatus === 0
        ? ['gray', 'Nháp']
        : CCDC_STATUS_BADGE[r.status] || ['gray', r.status || '—']
    return {
      name: r.name,
      toolName: r.tool_name || r.name,
      ngay: fmtDate(r.posting_date),
      total: fmt(Number(r.total_value) || 0),
      allocated: fmt(Number(r.allocated_value) || 0),
      remaining: fmt(Number(r.remaining_value) || 0),
      periods: Number(r.allocation_periods) || 0,
      st: badge[1],
      stKind: badge[0]
    }
  })
)

const ASSET_STATUS_BADGE = {
  Draft: ['gray', 'Nháp'],
  Submitted: ['success', 'Đang sử dụng'],
  'Partially Depreciated': ['success', 'Đang khấu hao'],
  'Fully Depreciated': ['gray', 'Đã khấu hao hết'],
  Scrapped: ['danger', 'Đã thanh lý'],
  Sold: ['gray', 'Đã bán'],
  'In Maintenance': ['warning', 'Đang bảo trì'],
  'Out of Order': ['danger', 'Hỏng']
}
const assetRows = computed(() =>
  (assetState.rows || []).map((r) => {
    const g = Number(r.purchase_amount) || 0
    const v = Number(r.value_after_depreciation) || 0
    const badge = ASSET_STATUS_BADGE[r.status] || ['gray', r.status || '—']
    const active = r.docstatus === 1 && !['Scrapped', 'Sold', 'Cancelled'].includes(r.status)
    return {
      name: r.name,
      assetName: r.asset_name || r.name,
      category: r.asset_category || '—',
      ngay: fmtDate(r.available_for_use_date),
      gross: fmt(g),
      accumulated: fmt(g - v),
      book: fmt(v),
      st: badge[1],
      stKind: badge[0],
      valueAfterDep: v,
      calculateDepreciation: r.calculate_depreciation,
      canScrap: active,
      canRevalue: active
    }
  })
)

const STOCK_STATUS = {
  0: ['gray', 'Nháp'],
  1: ['success', 'Đã ghi sổ'],
  2: ['danger', 'Đã hủy']
}
function stTypeLabel(row) {
  return row.vn_stock_voucher_type || row.stock_entry_type || '—'
}
const stockRows = computed(() =>
  (stockState.entries || []).map((r) => {
    const badge = STOCK_STATUS[r.docstatus] || ['gray', '—']
    return {
      name: r.name,
      ngay: fmtDate(r.posting_date),
      loai: stTypeLabel(r),
      amount: fmt(Number(r.total_amount) || 0),
      st: badge[1],
      stKind: badge[0],
      mode: modeOfEntry(r)
    }
  })
)

// ---------------- Kho: 3 tab Nhập / Xuất / Chuyển kho dùng CHUNG bảng Stock Entry ----------------
// (MISA tách 3 tab riêng — cùng danh sách nhưng LỌC theo loại phiếu + nút tạo đúng loại)
const STOCK_TAB_MODE = { nhap: 'receipt', xuat: 'issue', chuyen: 'transfer' }
const entriesMode = ref('receipt')
const stockTabMeta = computed(() => STOCK_MODES[entriesMode.value] || STOCK_MODES.receipt)
const stockRowsFiltered = computed(() => stockRows.value.filter((r) => r.mode === entriesMode.value))

function openStockEntry(mode) {
  openStock(mode)
}
function onPrintEntry(row) {
  printEntry(row.name, row.mode)
}

// ---------------- CCDC: tab "Chi phí trả trước" — list Vietnam Prepaid Expense THẬT ----------------
// Field đối chiếu doctype vietnam_prepaid_expense.json: expense_name, start_date, total_value,
// allocated_value, remaining_value, allocation_periods, status (cùng bộ trạng thái CCDC).
const pl = reactive({ loading: false, error: '', rows: [], loaded: false })
async function loadPrepaidList() {
  pl.loading = true
  pl.error = ''
  try {
    const company = await resolveCompany()
    const rows = await getList(
      'Vietnam Prepaid Expense',
      company ? { company } : {},
      ['name', 'expense_name', 'start_date', 'total_value', 'allocated_value', 'remaining_value', 'allocation_periods', 'status', 'docstatus'],
      50,
      'start_date desc, creation desc'
    )
    pl.rows = Array.isArray(rows) ? rows : []
  } catch (e) {
    pl.rows = []
    pl.error = e.message || 'Không tải được danh sách chi phí trả trước'
  } finally {
    pl.loading = false
  }
}
const prepaidRows = computed(() =>
  pl.rows.map((r) => {
    const badge =
      r.docstatus === 0
        ? ['gray', 'Nháp']
        : CCDC_STATUS_BADGE[r.status] || ['gray', r.status || '—']
    return {
      name: r.name,
      expName: r.expense_name || r.name,
      ngay: fmtDate(r.start_date),
      total: fmt(Number(r.total_value) || 0),
      allocated: fmt(Number(r.allocated_value) || 0),
      remaining: fmt(Number(r.remaining_value) || 0),
      periods: Number(r.allocation_periods) || 0,
      st: badge[1],
      stKind: badge[0]
    }
  })
)
function onPrepaidSaved() {
  if (pl.loaded) loadPrepaidList()
  load() // metrics 242 của phân hệ có thể đổi
}
function onAllocSaved() {
  loadCcdc()
  if (pl.loaded) loadPrepaidList()
}

// ---------------- TSCĐ: tab "Tính khấu hao" — lịch khấu hao + chạy khấu hao kỳ ----------------
// Backend vn_accounting.api.asset_ccdc.list_depreciation_schedule / run_depreciation
// (đang dựng song song — contract: list {asset, schedule_date, depreciation_amount,
// journal_entry}); FE xử lý error THẬT nếu endpoint chưa có.
const dep = reactive({ loading: false, error: '', rows: [], running: false, loaded: false })
async function loadDepSchedule() {
  dep.loading = true
  dep.error = ''
  try {
    const company = await resolveCompany()
    const rows = await callMethod('vn_accounting.api.asset_ccdc.list_depreciation_schedule', { company })
    dep.rows = Array.isArray(rows) ? rows : []
  } catch (e) {
    dep.rows = []
    dep.error = e.message || 'Không tải được lịch khấu hao'
  } finally {
    dep.loading = false
  }
}
const depRows = computed(() =>
  dep.rows.map((r, i) => ({
    key: (r.asset || 'dep') + '-' + (r.schedule_date || i),
    asset: r.asset || '—',
    ngay: fmtDate(r.schedule_date),
    amount: fmt(Number(r.depreciation_amount) || 0),
    je: r.journal_entry || ''
  }))
)
async function runDepreciation() {
  if (dep.running) return
  dep.running = true
  try {
    const company = await resolveCompany()
    await callMethod('vn_accounting.api.asset_ccdc.run_depreciation', { company })
    toast('Đã chạy tính khấu hao đến hôm nay — bút toán Nợ 6xxx / Có 214', 'success')
    await loadDepSchedule()
    if (assetsLoaded) loadAssetList() // hao mòn lũy kế trong Sổ tài sản đổi theo
  } catch (e) {
    toast('Không chạy được khấu hao: ' + (e.message || ''), 'danger')
  } finally {
    dep.running = false
  }
}

// ---------------- Kho: tab "Lắp ráp, tháo dỡ" (SE Repack) + "Lệnh sản xuất" (SE Manufacture) ----------------
// Danh sách từ assemblyStore (list_assembly_entries theo purpose); loại phiếu suy từ
// remarks backend đặt ("Lắp ráp…" / "Tháo dỡ…" / "Lệnh sản xuất…").
function asbTypeLabel(r) {
  const rm = String(r.remarks || '')
  if (rm.indexOf('Tháo dỡ') === 0) return 'Tháo dỡ'
  if (rm.indexOf('Lắp ráp') === 0) return 'Lắp ráp'
  return r.purpose === 'Manufacture' ? 'Lệnh sản xuất' : 'Lắp ráp / tháo dỡ'
}
const assemblyRows = computed(() =>
  (asb.entries || []).map((r) => {
    const badge = STOCK_STATUS[r.docstatus] || ['gray', '—']
    return {
      name: r.name,
      ngay: fmtDate(r.posting_date),
      loai: asbTypeLabel(r),
      dienGiai: r.remarks || '—',
      amount: fmt(Number(r.total_incoming_value) || 0),
      st: badge[1],
      stKind: badge[0]
    }
  })
)

// ---------------- TSCĐ: tab "Kiểm kê" — biên bản Vietnam Asset Count ----------------
const AK_STATUS = {
  0: ['gray', 'Nháp'],
  1: ['success', 'Đã chốt'],
  2: ['danger', 'Đã hủy']
}
const assetCountRows = computed(() =>
  (ak.counts || []).map((r) => {
    const badge = AK_STATUS[r.docstatus] || ['gray', '—']
    return {
      name: r.name,
      ngay: fmtDate(r.posting_date),
      total: Number(r.total_assets) || 0,
      found: Number(r.found_count) || 0,
      missing: Number(r.missing_count) || 0,
      st: badge[1],
      stKind: badge[0]
    }
  })
)

// ---------------- Giá thành: tab theo PHƯƠNG PHÁP (MISA) — preset costing_method ----------------
const COSTING_TAB_METHOD = {
  giandon: METHOD_SIMPLE,
  heso: METHOD_COEFF,
  donhang: METHOD_ORDER,
  congtrinh: METHOD_PROJECT,
  hopdong: METHOD_CONTRACT
}
const costingMethodTab = computed(() => (isCosting.value && COSTING_TAB_METHOD[activeTab.value]) || '')
function openCostingWith(method) {
  // openCosting() KHÔNG nhận preset (đã kiểm costingStore.js) nhưng reset
  // gt.costingMethod = Giản đơn ĐỒNG BỘ trước `await loadDefaults()` → set đè
  // ngay sau khi gọi là an toàn; modal (v-model gt.costingMethod) nhận đúng preset.
  openCosting()
  if (method) costingState.costingMethod = method
}

async function load() {
  // Phân hệ chưa có hạ tầng thật → không gọi API
  if (cfg.value.inactive) {
    s.loading = false
    s.error = false
    s.metrics = []
    s.rows = []
    return
  }
  const loader = GM_LOADERS[props.modKey]
  if (!loader) {
    s.loading = false
    s.error = true
    return
  }
  s.loading = true
  s.error = false
  try {
    const data = await loader()
    s.metrics = data.metrics || []
    s.rows = data.rows || []
    asOf.value = nowHHMM()
  } catch (e) {
    s.error = true
    s.metrics = []
    s.rows = []
  }
  s.loading = false
}

onMounted(() => {
  resetActiveTab()
  load()
})
// Đổi module (cùng component, khác modKey) → tải lại + về tab mặc định; reset ô tìm kiếm
watch(
  () => props.modKey,
  () => {
    q.value = ''
    entriesMode.value = 'receipt'
    entriesLoaded = false
    ccdcLoaded = false
    assetsLoaded = false
    assemblyLoadedPurpose = ''
    assetCountsLoaded = false
    pl.loaded = false
    pl.rows = []
    pl.error = ''
    dep.loaded = false
    dep.rows = []
    dep.error = ''
    resetActiveTab()
    load()
  }
)

// Lọc theo từ khóa không dấu — copy logic design (dòng 4332-4333)
const rows = computed(() => {
  const nq = norm(q.value.trim())
  return s.rows.filter((r) => !nq || norm(r.map((c) => c.t).join(' ')).indexOf(nq) >= 0)
})

// ---------------- Workspace phân hệ (ModuleWorkspace) — thanh tab ngang + menu Khác 1:1 MISA ----------------
const slug = computed(() => {
  const navItem = NAV.find((n) => n.key === props.modKey)
  return navItem && navItem.path ? navItem.path.replace('/module/', '') : ''
})
// Phân hệ có sơ đồ Quy trình (flowConfig hỗ trợ)
const FLOW_SLUGS = ['kho', 'cong-cu-dung-cu', 'tai-san-co-dinh', 'tien-luong', 'gia-thanh']
const hasFlow = computed(() => FLOW_SLUGS.includes(slug.value))

const activeTab = ref('main')
let _prevTab = 'main'
let entriesLoaded = false
let ccdcLoaded = false
let assetsLoaded = false
let assemblyLoadedPurpose = '' // 'Repack' | 'Manufacture' — tab Lắp ráp/Lệnh SX đã tải
let assetCountsLoaded = false

// Tab workspace theo từng phân hệ — CẤU TRÚC 1:1 MISA (audit mục 6/7/8/9/11)
const wsTabs = computed(() => {
  const t = []
  if (hasFlow.value) t.push({ key: 'quytrinh', label: 'Quy trình' })
  if (isKho.value) {
    t.push({ key: 'bieudo', label: 'Biểu đồ' })
    t.push({ key: 'nhap', label: 'Nhập kho' })
    t.push({ key: 'xuat', label: 'Xuất kho' })
    t.push({ key: 'chuyen', label: 'Chuyển kho' })
    t.push({ key: 'lenhsx', label: 'Lệnh sản xuất' })
    t.push({ key: 'laprap', label: 'Lắp ráp, tháo dỡ' })
    t.push({ key: 'kiemke', label: 'Kiểm kê' })
    t.push({ key: 'baocao', label: 'Báo cáo' })
  } else if (isTools.value) {
    t.push({ key: 'list', label: 'Sổ theo dõi công cụ dụng cụ' })
    t.push({ key: 'main', label: 'Quản lý công cụ dụng cụ' })
    t.push({ key: 'cptt', label: 'Chi phí trả trước' })
    t.push({ key: 'baocao', label: 'Báo cáo' })
  } else if (isAssets.value) {
    t.push({ key: 'list', label: 'Sổ tài sản' })
    t.push({ key: 'ghitang', label: 'Ghi tăng' })
    t.push({ key: 'khauhao', label: 'Tính khấu hao' })
    t.push({ key: 'danhgia', label: 'Đánh giá lại' })
    t.push({ key: 'dieuchuyen', label: 'Điều chuyển' })
    t.push({ key: 'ghigiam', label: 'Ghi giảm' })
    t.push({ key: 'kiemke', label: 'Kiểm kê' })
    t.push({ key: 'baocao', label: 'Báo cáo' })
  } else if (isPayroll.value) {
    t.push({ key: 'chamcong', label: 'Chấm công' })
    t.push({ key: 'thchamcong', label: 'Tổng hợp chấm công' })
    t.push({ key: 'main', label: 'Tính lương' })
    t.push({ key: 'hachtoan', label: 'Hạch toán chi phí' })
    t.push({ key: 'tncn', label: 'Khấu trừ thuế TNCN' })
    t.push({ key: 'baocao', label: 'Báo cáo' })
  } else if (isCosting.value) {
    t.push({ key: 'giandon', label: 'SX liên tục - Giản đơn' })
    t.push({ key: 'heso', label: 'SX liên tục - Hệ số, tỷ lệ' })
    t.push({ key: 'phanbuoc', label: 'SX liên tục - Phân bước' })
    t.push({ key: 'congtrinh', label: 'Công trình' })
    t.push({ key: 'donhang', label: 'Đơn hàng' })
    t.push({ key: 'hopdong', label: 'Hợp đồng' })
    t.push({ key: 'baocao', label: 'Báo cáo' })
  } else {
    // Ngân sách (+ fallback): giữ cấu trúc cũ
    t.push({ key: 'main', label: cfg.value.tab || 'Tổng quan' })
  }
  return t
})

// Menu "Khác": chỉ Kho (thanh tab dài — Tồn kho hiện thời vào Nghiệp vụ đúng MISA)
// và Ngân sách (giữ nguyên cũ). CCDC / TSCĐ / Tiền lương / Giá thành: MISA KHÔNG có Khác.
const wsMenu = computed(() => {
  if (isKho.value) {
    return {
      nghiepvu: [{ key: 'main', label: 'Tồn kho hiện thời' }],
      tienich: [
        { key: 'act_giaxuat', label: 'Tính giá xuất kho (BQGQ)' },
        { key: 'nav_hanghoa', label: 'Hàng hóa, dịch vụ', to: '/danh-muc' }
      ]
    }
  }
  if (isBudget.value) {
    return {
      nghiepvu: [{ key: 'nav_baocao', label: 'Báo cáo', to: { path: '/bao-cao' } }],
      tienich: [{ key: 'nav_danhmuc', label: 'Danh mục', to: '/danh-muc' }]
    }
  }
  return null
})

function runActionKey(k) {
  if (k === 'act_giaxuat') openPeriodicVal()
  else if (k === 'act_kiemke') openStockCount()
  else if (k === 'act_phanbo') openAllocation()
  else if (k === 'act_prepaid') openPrepaid()
  else if (k === 'act_chitra') openPaySalary()
}

function go(to) {
  if (to) router.push(to)
}
function switchTab(k) {
  activeTab.value = k
}
// CTA của WorkspacePlaceholder: 'tab:<key>' → đổi tab trong workspace; còn lại → route
function goPh(to) {
  if (typeof to === 'string' && to.startsWith('tab:')) {
    activeTab.value = to.slice(4)
    return
  }
  go(to)
}

// v-model activeTab: item act_* → chạy modal rồi revert (không đổi nội dung); tab list → lazy-load
watch(activeTab, (t) => {
  if (t && t.startsWith('act_')) {
    runActionKey(t)
    activeTab.value = _prevTab
    return
  }
  const stockMode = STOCK_TAB_MODE[t]
  if (isKho.value && stockMode) {
    entriesMode.value = stockMode
    if (!entriesLoaded) { entriesLoaded = true; loadEntries() }
  }
  if (t === 'list' && isTools.value && !ccdcLoaded) { ccdcLoaded = true; loadCcdc() }
  if (t === 'list' && isAssets.value && !assetsLoaded) { assetsLoaded = true; loadAssetList() }
  if (t === 'cptt' && isTools.value && !pl.loaded) { pl.loaded = true; loadPrepaidList() }
  if (t === 'khauhao' && isAssets.value && !dep.loaded) { dep.loaded = true; loadDepSchedule() }
  // Kho: tab Lắp ráp tháo dỡ (Repack) / Lệnh sản xuất (Manufacture) — tải theo purpose
  if (isKho.value && (t === 'laprap' || t === 'lenhsx')) {
    const purpose = t === 'lenhsx' ? 'Manufacture' : 'Repack'
    if (assemblyLoadedPurpose !== purpose) {
      assemblyLoadedPurpose = purpose
      loadAssemblyEntries(purpose)
    }
  }
  // TSCĐ: tab Kiểm kê — danh sách biên bản Vietnam Asset Count
  if (t === 'kiemke' && isAssets.value && !assetCountsLoaded) { assetCountsLoaded = true; loadAssetCounts() }
  _prevTab = t
})

function resetActiveTab() {
  activeTab.value = hasFlow.value ? 'quytrinh' : 'main'
  _prevTab = activeTab.value
}

// ---------------- Placeholder TRUNG THỰC — CHỈ còn tab phụ thuộc dịch vụ ngoài / roadmap rõ ----------------
// (Lệnh SX, Lắp ráp tháo dỡ, Kiểm kê TSCĐ, Hợp đồng giá thành ĐÃ DỰNG THẬT — không còn placeholder)
const PH_TABS = {
  payroll: {
    chamcong: {
      title: 'Chấm công',
      desc: 'Bảng chấm công ngày công / giờ công từng nhân viên. Trên MISA, dữ liệu lấy từ AMIS Chấm công (hệ thống ngoài); app chưa tích hợp nguồn này — số công nhập trực tiếp trên bảng lương tại tab Tính lương.',
      wip: 'Cần kết nối AMIS Chấm công (dịch vụ ngoài) — chưa tích hợp đối tác, không giả lập dữ liệu',
      ctas: [{ label: 'Mở tab Tính lương', to: 'tab:main' }]
    },
    thchamcong: {
      title: 'Tổng hợp chấm công',
      desc: 'Tổng hợp công tháng từng nhân viên từ bảng chấm công làm căn cứ tính lương. Trên MISA, dữ liệu lấy từ AMIS Chấm công (hệ thống ngoài); app chưa tích hợp nguồn này — số công nhập trực tiếp trên bảng lương tại tab Tính lương.',
      wip: 'Cần kết nối AMIS Chấm công (dịch vụ ngoài) — chưa tích hợp đối tác, không giả lập dữ liệu',
      ctas: [{ label: 'Mở tab Tính lương', to: 'tab:main' }]
    }
  },
  costing: {
    phanbuoc: {
      title: 'Sản xuất liên tục - Phân bước',
      desc: 'Giá thành phân bước: tập hợp chi phí theo từng công đoạn, kết chuyển bán thành phẩm giữa các bước rồi tính giá thành phẩm cuối cùng. Engine hiện tính giá thành MỘT bước trên mỗi kỳ — chưa có kết chuyển bán thành phẩm tự động giữa các công đoạn.',
      wip: 'Chưa hỗ trợ tính nhiều công đoạn kết chuyển tự động — tạm khai mỗi công đoạn thành một đối tượng THCP và tính theo Giản đơn',
      ctas: [{ label: 'Dùng phương pháp Giản đơn', to: 'tab:giandon' }]
    }
  }
}
const placeholder = computed(() => (PH_TABS[props.modKey] || {})[activeTab.value] || null)

// ---------------- TSCĐ: tab nghiệp vụ thao tác theo TỪNG tài sản (mở từ Sổ tài sản) ----------------
const ASSET_ACTION_TABS = {
  danhgia: {
    title: 'Đánh giá lại tài sản',
    desc: 'Điều chỉnh nguyên giá / giá trị còn lại theo biên bản đánh giá lại (chênh lệch qua TK 412).',
    note: 'Thao tác theo TỪNG tài sản: mở Sổ tài sản, chọn dòng tài sản rồi bấm nút "Đánh giá lại" trên dòng đó.'
  },
  dieuchuyen: {
    title: 'Điều chuyển tài sản',
    desc: 'Đổi địa điểm / bộ phận sử dụng / trung tâm chi phí của tài sản — chi phí khấu hao các kỳ sau đi theo nơi nhận.',
    note: 'Thao tác theo TỪNG tài sản: mở Sổ tài sản, chọn dòng tài sản rồi bấm nút "Điều chuyển" trên dòng đó.'
  },
  ghigiam: {
    title: 'Ghi giảm / thanh lý tài sản',
    desc: 'Thanh lý hoặc nhượng bán: hệ thống book nốt khấu hao đến ngày ghi giảm rồi sinh bút toán Nợ 214 + Nợ 811 / Có 211 (nhượng bán ghi nhận thêm thu nhập).',
    note: 'Thao tác theo TỪNG tài sản: mở Sổ tài sản, chọn dòng tài sản rồi bấm nút "Ghi giảm" hoặc "Nhượng bán" trên dòng đó.'
  }
}
const assetActionInfo = computed(() => (isAssets.value && ASSET_ACTION_TABS[activeTab.value]) || null)

// ---------------- Tab "Báo cáo": CHỈ mã báo cáo THẬT trong reportCatalog.js ----------------
const REPORT_TAB = {
  inventory: {
    codes: ['THTK', 'S10-DN', 'S12-DN', 'TGXK'],
    note: 'Đối chiếu giá thành & giá trị nhập kho · Đối chiếu kho và sổ cái · Tiến độ sản xuất (MISA) chưa có trong Trung tâm báo cáo.'
  },
  tools: {
    codes: ['S-CCDC'],
    note: 'Bảng tính phân bổ CCDC / chi phí trả trước theo kỳ (MISA) chưa có trong Trung tâm báo cáo — theo dõi Đã phân bổ / Còn lại ngay tại tab Sổ theo dõi CCDC và Chi phí trả trước.'
  },
  assets: {
    codes: ['S21-DN'],
    note: 'Bảng tính khấu hao TSCĐ theo năm (MISA) chưa có trong Trung tâm báo cáo — Thẻ TSCĐ (S23-DN) in theo từng tài sản bằng nút "In thẻ" trong Sổ tài sản.'
  },
  payroll: {
    codes: ['S-TU'],
    note: 'Bảng tổng hợp thanh toán lương · TH lương nhân viên (MISA) chưa có trong Trung tâm báo cáo — xem chi tiết từng bảng lương tại tab Tính lương.'
  },
  costing: {
    codes: ['LL-HD'],
    note: 'Báo cáo đối chiếu giá thành & giá trị nhập kho (MISA) chưa có trong Trung tâm báo cáo — dùng Lãi lỗ theo hóa đơn bán hàng để soi giá vốn 632 đã nghiệm thu.'
  }
}
const reportTab = computed(() => REPORT_TAB[props.modKey] || { codes: [], note: '' })

function onCta() {
  // Kho: CTA "Nhập / Xuất kho" mở modal tạo phiếu (mặc định Nhập kho) thay vì toast
  if (isKho.value) {
    openStock('receipt')
    return
  }
  // CCDC: CTA "Ghi tăng CCDC" mở modal form thay vì toast
  if (isTools.value) {
    openCcdc()
    return
  }
  // TSCĐ: CTA "Ghi tăng tài sản" mở modal form thay vì toast
  if (isAssets.value) {
    openAsset()
    return
  }
  // Ngân sách: CTA "Lập ngân sách" mở modal form
  if (isBudget.value) {
    openBudget()
    return
  }
  // Tiền lương: CTA "Lập bảng lương" mở modal form
  if (isPayroll.value) {
    openSalarySheet()
    return
  }
  // Giá thành: CTA "Tính giá thành" mở modal Kỳ tính giá thành — preset theo tab phương pháp
  if (isCosting.value) {
    openCostingWith(costingMethodTab.value || METHOD_SIMPLE)
    return
  }
  toast(cfg.value.ctaMsg, 'info')
}
function onImport() {
  router.push('/nhap-excel')
}
function onExport() {
  if (!rows.value.length) {
    toast('Chưa có dòng nào để xuất', 'warning')
    return
  }
  toast('Đang xuất ' + rows.value.length + ' dòng ra Excel…', 'success')
}
// ---------------- Side-panel CHI TIẾT bản ghi (thay stub toast) ----------------
// Row là MẢNG cell nhưng gmLoaders gắn thêm _doctype/_name (withId) cho các row
// ứng với 1 chứng từ thật. Click → mở DocDetailPanel; row không có id (vd tồn kho
// tổng hợp) → giữ toast cũ làm fallback an toàn.
const detailOpen = ref(false)
const detailDoctype = ref('')
const detailName = ref('')
function onRow(row) {
  const dt = row && row._doctype
  const nm = row && row._name
  if (dt && nm) {
    detailDoctype.value = dt
    detailName.value = nm
    detailOpen.value = true
    return
  }
  toast('Chi tiết mở trang riêng / side-panel — cùng pattern toàn hệ thống', 'info')
}
function closeDetail() {
  detailOpen.value = false
  detailDoctype.value = ''
  detailName.value = ''
}
</script>

<template>
  <!-- Phân hệ chưa kích hoạt (chưa có doctype thật) — empty-state đúng idiom design placeholder -->
  <div v-if="cfg.inactive" style="display:grid;place-items:center;height:100%">
    <div style="text-align:center;max-width:420px;padding:40px 20px">
      <div style="width:52px;height:52px;border-radius:14px;background:var(--surface);border:1px solid var(--border);display:grid;place-items:center;margin:0 auto 16px;color:var(--faint)">
        <svg viewBox="0 0 20 20" width="22" height="22" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"><path d="M6.5 9V6.5a3.5 3.5 0 117 0V9M4.5 9h11v7.5h-11z"></path></svg>
      </div>
      <div style="font-size:15px;font-weight:600">Phân hệ {{ modName }} chưa kích hoạt</div>
      <div style="font-size:12.5px;color:var(--muted);line-height:1.6;margin-top:6px">{{ cfg.inactiveText }}</div>
      <div style="display:flex;gap:8px;justify-content:center;margin-top:16px">
        <button class="btn-primary" @click="router.push('/tien-mat')">Xem module Tiền mặt</button>
        <button class="btn-ghost" @click="router.push('/')">Về Tổng quan</button>
      </div>
    </div>
  </div>

  <div v-else style="height:100%">
    <ModuleWorkspace v-model="activeTab" :tabs="wsTabs" :menu="wsMenu" :note="cfg.note" @navigate="go">
      <!-- Quy trình (nhúng inline, thay vì điều hướng /quy-trinh) -->
      <ProcessFlowPage v-if="activeTab === 'quytrinh'" :module-prop="slug" embedded />
      <!-- Biểu đồ (Kho — khóa phân hệ inventory) -->
      <ModuleChartsPage v-else-if="activeTab === 'bieudo'" lock-module="inventory" embedded />

      <!-- Tab phụ thuộc dịch vụ ngoài / roadmap → placeholder TRUNG THỰC (Chấm công AMIS, Phân bước) -->
      <WorkspacePlaceholder
        v-else-if="placeholder"
        :title="placeholder.title"
        :desc="placeholder.desc"
        :wip="placeholder.wip"
        :ctas="placeholder.ctas"
        @go="goPh"
      />

      <!-- Kho · tab Nhập kho / Xuất kho / Chuyển kho: CÙNG bảng Stock Entry, lọc theo loại phiếu -->
      <div v-else-if="isKho && STOCK_TAB_MODE[activeTab]" style="padding:18px 24px 60px;max-width:1440px;margin:0 auto">
        <div style="display:flex;align-items:center;gap:8px;margin-bottom:14px;flex-wrap:wrap">
          <button class="gm-cta" @click="openStockEntry(entriesMode)">
            <svg viewBox="0 0 20 20" width="13" height="13" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><path d="M10 4.5v11M4.5 10h11"></path></svg>{{ stockTabMeta.title }}
          </button>
          <div style="flex:1"></div>
          <button class="gm-ghost" @click="loadEntries" :disabled="stockState.listLoading">{{ stockState.listLoading ? 'Đang tải…' : 'Tải lại' }}</button>
        </div>

        <div style="background:var(--surface);border:1px solid var(--border);border-radius:10px;box-shadow:var(--shadow);overflow:hidden">
          <div style="overflow:auto;max-height:calc(100vh - 300px);min-height:260px">
            <table style="width:100%;min-width:760px;border-collapse:separate;border-spacing:0;font-size:13px">
              <thead>
                <tr>
                  <th style="position:sticky;top:0;z-index:3;padding:7px 12px;background:var(--surface2);border-bottom:1px solid var(--border);font-size:11.5px;font-weight:600;color:var(--muted);text-align:left">Số phiếu</th>
                  <th style="position:sticky;top:0;z-index:3;padding:7px 12px;background:var(--surface2);border-bottom:1px solid var(--border);font-size:11.5px;font-weight:600;color:var(--muted);text-align:left">Ngày</th>
                  <th style="position:sticky;top:0;z-index:3;padding:7px 12px;background:var(--surface2);border-bottom:1px solid var(--border);font-size:11.5px;font-weight:600;color:var(--muted);text-align:left">Loại phiếu</th>
                  <th style="position:sticky;top:0;z-index:3;padding:7px 12px;background:var(--surface2);border-bottom:1px solid var(--border);font-size:11.5px;font-weight:600;color:var(--muted);text-align:right">Giá trị</th>
                  <th style="position:sticky;top:0;z-index:3;padding:7px 12px;background:var(--surface2);border-bottom:1px solid var(--border);font-size:11.5px;font-weight:600;color:var(--muted);text-align:left">Trạng thái</th>
                  <th style="position:sticky;top:0;z-index:3;padding:7px 12px;background:var(--surface2);border-bottom:1px solid var(--border);text-align:right"></th>
                </tr>
              </thead>
              <tbody>
                <template v-if="stockState.listLoading">
                  <tr v-for="i in 6" :key="'se-skel-' + i">
                    <td v-for="c in 6" :key="c" style="padding:8px 12px;border-bottom:1px solid var(--border)"><div class="gm-skel" style="height:13px;border-radius:4px"></div></td>
                  </tr>
                </template>
                <tr v-else-if="stockState.listError">
                  <td colspan="6" style="padding:0;border-bottom:none">
                    <div class="gm-block-err" style="margin:16px">
                      <div style="font-size:13.5px;font-weight:600">Không tải được danh sách phiếu kho</div>
                      <div style="font-size:12.5px;color:var(--muted);margin-top:6px">{{ stockState.listError }}</div>
                      <button class="gm-retry" @click="loadEntries">Thử lại</button>
                    </div>
                  </td>
                </tr>
                <tr v-else-if="!stockRowsFiltered.length">
                  <td colspan="6" style="padding:0;border-bottom:none">
                    <div style="display:grid;place-items:center;min-height:220px;padding:32px 20px">
                      <div style="text-align:center;max-width:360px">
                        <div style="width:44px;height:44px;border-radius:12px;background:var(--surface2);display:grid;place-items:center;margin:0 auto 12px;color:var(--faint)">
                          <svg viewBox="0 0 20 20" width="20" height="20" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"><path d="M3 6.2L10 2.8l7 3.4v7.6l-7 3.4-7-3.4zM3 6.2l7 3.3 7-3.3M10 9.5v7.7"></path></svg>
                        </div>
                        <div style="font-size:13.5px;font-weight:600">Chưa có phiếu {{ stockTabMeta.title.toLowerCase() }}</div>
                        <div style="font-size:12.5px;color:var(--muted);line-height:1.6;margin-top:5px">Bấm "{{ stockTabMeta.title }}" ở trên để tạo phiếu đầu tiên.</div>
                        <div style="display:flex;gap:8px;justify-content:center;margin-top:14px">
                          <button class="gm-cta" @click="openStockEntry(entriesMode)">{{ stockTabMeta.title }}</button>
                        </div>
                      </div>
                    </div>
                  </td>
                </tr>
                <tr v-for="r in stockRowsFiltered" v-else :key="r.name" class="gm-row">
                  <td style="padding:8px 12px;border-bottom:1px solid var(--border);font-weight:600;color:var(--primary);font-variant-numeric:tabular-nums;white-space:nowrap">{{ r.name }}</td>
                  <td style="padding:8px 12px;border-bottom:1px solid var(--border);color:var(--muted);font-variant-numeric:tabular-nums;white-space:nowrap">{{ r.ngay }}</td>
                  <td style="padding:8px 12px;border-bottom:1px solid var(--border);white-space:nowrap;overflow:hidden;text-overflow:ellipsis;max-width:280px">{{ r.loai }}</td>
                  <td style="padding:8px 12px;border-bottom:1px solid var(--border);text-align:right;font-variant-numeric:tabular-nums">{{ r.amount }}</td>
                  <td style="padding:8px 12px;border-bottom:1px solid var(--border)">
                    <span style="display:inline-flex;align-items:center;gap:6px;height:22px;padding:0 9px;border-radius:99px;font-size:11.5px;font-weight:600;white-space:nowrap" :style="{ background: 'var(--' + r.stKind + '-soft)', color: r.stKind === 'gray' ? 'var(--muted)' : 'var(--' + r.stKind + ')' }">
                      <span style="width:6px;height:6px;border-radius:99px;background:currentColor"></span>{{ r.st }}
                    </span>
                  </td>
                  <td style="padding:6px 12px;border-bottom:1px solid var(--border);text-align:right">
                    <button class="gm-ghost" @click="onPrintEntry(r)" title="In phiếu (mẫu 01-VT / 02-VT)" style="height:28px;padding:0 10px">In</button>
                  </td>
                </tr>
              </tbody>
            </table>
          </div>
          <div style="display:flex;align-items:center;justify-content:space-between;gap:16px;padding:9px 16px;border-top:1px solid var(--border);background:var(--surface2);font-size:12px;color:var(--muted)">
            <span>Phiếu {{ stockTabMeta.title.toLowerCase() }} — Stock Entry ({{ stockTabMeta.stock_entry_type }}) của công ty hiện hành</span>
            <span style="font-variant-numeric:tabular-nums">{{ stockRowsFiltered.length }} phiếu</span>
          </div>
        </div>
      </div>

      <!-- Kho · tab "Lệnh sản xuất" (SE Manufacture giản đơn) + "Lắp ráp, tháo dỡ" (SE Repack) — THẬT -->
      <div v-else-if="isKho && (activeTab === 'lenhsx' || activeTab === 'laprap')" style="padding:18px 24px 60px;max-width:1440px;margin:0 auto">
        <div style="display:flex;align-items:center;gap:8px;margin-bottom:6px;flex-wrap:wrap">
          <template v-if="activeTab === 'lenhsx'">
            <button class="gm-cta" @click="openAssembly('manufacture')">
              <svg viewBox="0 0 20 20" width="13" height="13" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><path d="M10 4.5v11M4.5 10h11"></path></svg>Lập lệnh sản xuất
            </button>
          </template>
          <template v-else>
            <button class="gm-cta" @click="openAssembly('assemble')">
              <svg viewBox="0 0 20 20" width="13" height="13" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><path d="M10 4.5v11M4.5 10h11"></path></svg>Lắp ráp
            </button>
            <button class="gm-cta" @click="openAssembly('disassemble')" style="background:var(--muted)">
              <svg viewBox="0 0 20 20" width="13" height="13" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M4 7h9l-3-3M16 13H7l3 3"></path></svg>Tháo dỡ
            </button>
          </template>
          <div style="flex:1"></div>
          <button class="gm-ghost" @click="loadAssemblyEntries(activeTab === 'lenhsx' ? 'Manufacture' : 'Repack')" :disabled="asb.listLoading">{{ asb.listLoading ? 'Đang tải…' : 'Tải lại' }}</button>
        </div>
        <div style="font-size:12px;color:var(--muted);margin-bottom:12px;line-height:1.6">
          <template v-if="activeTab === 'lenhsx'">Phiếu sản xuất <b>giản đơn</b> (Stock Entry Manufacture, không qua Lệnh SX / BOM của ERPNext): xuất NVL + nhập thành phẩm một bước, giá thành phẩm = tổng giá trị NVL xuất.</template>
          <template v-else>Lắp ráp linh kiện thành thành phẩm hoặc tháo dỡ thành phẩm về linh kiện — xuất và nhập kho đồng thời trên MỘT chứng từ (Stock Entry Repack).</template>
        </div>

        <div style="background:var(--surface);border:1px solid var(--border);border-radius:10px;box-shadow:var(--shadow);overflow:hidden">
          <div style="overflow:auto;max-height:calc(100vh - 320px);min-height:260px">
            <table style="width:100%;min-width:760px;border-collapse:separate;border-spacing:0;font-size:13px">
              <thead>
                <tr>
                  <th style="position:sticky;top:0;z-index:3;padding:7px 12px;background:var(--surface2);border-bottom:1px solid var(--border);font-size:11.5px;font-weight:600;color:var(--muted);text-align:left">Số phiếu</th>
                  <th style="position:sticky;top:0;z-index:3;padding:7px 12px;background:var(--surface2);border-bottom:1px solid var(--border);font-size:11.5px;font-weight:600;color:var(--muted);text-align:left">Ngày</th>
                  <th style="position:sticky;top:0;z-index:3;padding:7px 12px;background:var(--surface2);border-bottom:1px solid var(--border);font-size:11.5px;font-weight:600;color:var(--muted);text-align:left">Loại</th>
                  <th style="position:sticky;top:0;z-index:3;padding:7px 12px;background:var(--surface2);border-bottom:1px solid var(--border);font-size:11.5px;font-weight:600;color:var(--muted);text-align:left">Diễn giải</th>
                  <th style="position:sticky;top:0;z-index:3;padding:7px 12px;background:var(--surface2);border-bottom:1px solid var(--border);font-size:11.5px;font-weight:600;color:var(--muted);text-align:right">Giá trị nhập</th>
                  <th style="position:sticky;top:0;z-index:3;padding:7px 12px;background:var(--surface2);border-bottom:1px solid var(--border);font-size:11.5px;font-weight:600;color:var(--muted);text-align:left">Trạng thái</th>
                </tr>
              </thead>
              <tbody>
                <template v-if="asb.listLoading">
                  <tr v-for="i in 6" :key="'asb-skel-' + i">
                    <td v-for="c in 6" :key="c" style="padding:8px 12px;border-bottom:1px solid var(--border)"><div class="gm-skel" style="height:13px;border-radius:4px"></div></td>
                  </tr>
                </template>
                <tr v-else-if="asb.listError">
                  <td colspan="6" style="padding:0;border-bottom:none">
                    <div class="gm-block-err" style="margin:16px">
                      <div style="font-size:13.5px;font-weight:600">Không tải được danh sách phiếu</div>
                      <div style="font-size:12.5px;color:var(--muted);margin-top:6px">{{ asb.listError }}</div>
                      <button class="gm-retry" @click="loadAssemblyEntries(activeTab === 'lenhsx' ? 'Manufacture' : 'Repack')">Thử lại</button>
                    </div>
                  </td>
                </tr>
                <tr v-else-if="!assemblyRows.length">
                  <td colspan="6" style="padding:0;border-bottom:none">
                    <div style="display:grid;place-items:center;min-height:220px;padding:32px 20px">
                      <div style="text-align:center;max-width:380px">
                        <div style="width:44px;height:44px;border-radius:12px;background:var(--surface2);display:grid;place-items:center;margin:0 auto 12px;color:var(--faint)">
                          <svg viewBox="0 0 20 20" width="20" height="20" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"><path d="M3 6.2L10 2.8l7 3.4v7.6l-7 3.4-7-3.4zM3 6.2l7 3.3 7-3.3M10 9.5v7.7"></path></svg>
                        </div>
                        <div style="font-size:13.5px;font-weight:600">{{ activeTab === 'lenhsx' ? 'Chưa có phiếu sản xuất' : 'Chưa có phiếu lắp ráp / tháo dỡ' }}</div>
                        <div style="font-size:12.5px;color:var(--muted);line-height:1.6;margin-top:5px">Bấm nút ở trên để lập phiếu đầu tiên — chọn thành phẩm và kê dòng {{ activeTab === 'lenhsx' ? 'nguyên vật liệu' : 'linh kiện' }}.</div>
                        <div style="display:flex;gap:8px;justify-content:center;margin-top:14px">
                          <button class="gm-cta" @click="openAssembly(activeTab === 'lenhsx' ? 'manufacture' : 'assemble')">{{ activeTab === 'lenhsx' ? 'Lập lệnh sản xuất' : 'Lắp ráp' }}</button>
                        </div>
                      </div>
                    </div>
                  </td>
                </tr>
                <tr v-for="r in assemblyRows" v-else :key="r.name" class="gm-row">
                  <td style="padding:8px 12px;border-bottom:1px solid var(--border);font-weight:600;color:var(--primary);font-variant-numeric:tabular-nums;white-space:nowrap">{{ r.name }}</td>
                  <td style="padding:8px 12px;border-bottom:1px solid var(--border);color:var(--muted);font-variant-numeric:tabular-nums;white-space:nowrap">{{ r.ngay }}</td>
                  <td style="padding:8px 12px;border-bottom:1px solid var(--border);white-space:nowrap">{{ r.loai }}</td>
                  <td style="padding:8px 12px;border-bottom:1px solid var(--border);color:var(--muted);white-space:nowrap;overflow:hidden;text-overflow:ellipsis;max-width:320px">{{ r.dienGiai }}</td>
                  <td style="padding:8px 12px;border-bottom:1px solid var(--border);text-align:right;font-variant-numeric:tabular-nums">{{ r.amount }}</td>
                  <td style="padding:8px 12px;border-bottom:1px solid var(--border)">
                    <span style="display:inline-flex;align-items:center;gap:6px;height:22px;padding:0 9px;border-radius:99px;font-size:11.5px;font-weight:600;white-space:nowrap" :style="{ background: 'var(--' + r.stKind + '-soft)', color: r.stKind === 'gray' ? 'var(--muted)' : 'var(--' + r.stKind + ')' }">
                      <span style="width:6px;height:6px;border-radius:99px;background:currentColor"></span>{{ r.st }}
                    </span>
                  </td>
                </tr>
              </tbody>
            </table>
          </div>
          <div style="display:flex;align-items:center;justify-content:space-between;gap:16px;padding:9px 16px;border-top:1px solid var(--border);background:var(--surface2);font-size:12px;color:var(--muted)">
            <span>{{ activeTab === 'lenhsx' ? 'Phiếu sản xuất — Stock Entry (Manufacture) của công ty hiện hành' : 'Phiếu lắp ráp / tháo dỡ — Stock Entry (Repack) của công ty hiện hành' }}</span>
            <span style="font-variant-numeric:tabular-nums">{{ assemblyRows.length }} phiếu</span>
          </div>
        </div>
      </div>

      <!-- Kho · tab "Kiểm kê": mở modal Stock Reconciliation đã có -->
      <GmGuideBlock
        v-else-if="isKho && activeTab === 'kiemke'"
        title="Kiểm kê kho"
        desc="Đối chiếu tồn kho thực tế với sổ sách (Stock Reconciliation): nhập số lượng kiểm đếm thực tế từng mặt hàng, hệ thống tự tính chênh lệch thừa / thiếu và sinh bút toán điều chỉnh khi ghi sổ."
        note="Sau khi ghi sổ, tồn kho cập nhật ngay — xem lại tại Tồn kho hiện thời (menu Khác) và Tổng hợp tồn kho (tab Báo cáo)."
      >
        <button class="gm-cta" @click="openStockCount">
          <svg viewBox="0 0 20 20" width="13" height="13" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M5 4.5h10v11H5zM8 8h4M8 11h4"></path></svg>Kiểm kê kho
        </button>
        <button class="gm-ghost" @click="switchTab('main')">Xem tồn kho hiện thời</button>
      </GmGuideBlock>

      <!-- CCDC · tab "Sổ theo dõi công cụ dụng cụ": danh sách Vietnam Tool and Supplies -->
      <div v-else-if="activeTab === 'list' && isTools" style="padding:18px 24px 60px;max-width:1440px;margin:0 auto">
        <div style="display:flex;align-items:center;gap:8px;margin-bottom:14px;flex-wrap:wrap">
          <button class="gm-cta" @click="openCcdc">
            <svg viewBox="0 0 20 20" width="13" height="13" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><path d="M10 4.5v11M4.5 10h11"></path></svg>Ghi tăng CCDC
          </button>
          <button class="gm-cta" @click="openAllocation" style="background:var(--muted)">
            <svg viewBox="0 0 20 20" width="13" height="13" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M4 7h9l-3-3M16 13H7l3 3"></path></svg>Phân bổ chi phí kỳ này
          </button>
          <div style="flex:1"></div>
          <button class="gm-ghost" @click="loadCcdc" :disabled="ccdcState.listLoading">{{ ccdcState.listLoading ? 'Đang tải…' : 'Tải lại' }}</button>
        </div>

        <div style="background:var(--surface);border:1px solid var(--border);border-radius:10px;box-shadow:var(--shadow);overflow:hidden">
          <div style="overflow:auto;max-height:calc(100vh - 300px);min-height:260px">
            <table style="width:100%;min-width:860px;border-collapse:separate;border-spacing:0;font-size:13px">
              <thead>
                <tr>
                  <th style="position:sticky;top:0;z-index:3;padding:7px 12px;background:var(--surface2);border-bottom:1px solid var(--border);font-size:11.5px;font-weight:600;color:var(--muted);text-align:left">Mã</th>
                  <th style="position:sticky;top:0;z-index:3;padding:7px 12px;background:var(--surface2);border-bottom:1px solid var(--border);font-size:11.5px;font-weight:600;color:var(--muted);text-align:left">Tên CCDC</th>
                  <th style="position:sticky;top:0;z-index:3;padding:7px 12px;background:var(--surface2);border-bottom:1px solid var(--border);font-size:11.5px;font-weight:600;color:var(--muted);text-align:left">Ngày ghi tăng</th>
                  <th style="position:sticky;top:0;z-index:3;padding:7px 12px;background:var(--surface2);border-bottom:1px solid var(--border);font-size:11.5px;font-weight:600;color:var(--muted);text-align:right">Nguyên giá</th>
                  <th style="position:sticky;top:0;z-index:3;padding:7px 12px;background:var(--surface2);border-bottom:1px solid var(--border);font-size:11.5px;font-weight:600;color:var(--muted);text-align:right">Đã phân bổ</th>
                  <th style="position:sticky;top:0;z-index:3;padding:7px 12px;background:var(--surface2);border-bottom:1px solid var(--border);font-size:11.5px;font-weight:600;color:var(--muted);text-align:right">Còn lại</th>
                  <th style="position:sticky;top:0;z-index:3;padding:7px 12px;background:var(--surface2);border-bottom:1px solid var(--border);font-size:11.5px;font-weight:600;color:var(--muted);text-align:right">Kỳ</th>
                  <th style="position:sticky;top:0;z-index:3;padding:7px 12px;background:var(--surface2);border-bottom:1px solid var(--border);font-size:11.5px;font-weight:600;color:var(--muted);text-align:left">Trạng thái</th>
                </tr>
              </thead>
              <tbody>
                <template v-if="ccdcState.listLoading">
                  <tr v-for="i in 6" :key="'cc-skel-' + i">
                    <td v-for="c in 8" :key="c" style="padding:8px 12px;border-bottom:1px solid var(--border)"><div class="gm-skel" style="height:13px;border-radius:4px"></div></td>
                  </tr>
                </template>
                <tr v-else-if="ccdcState.listError">
                  <td colspan="8" style="padding:0;border-bottom:none">
                    <div class="gm-block-err" style="margin:16px">
                      <div style="font-size:13.5px;font-weight:600">Không tải được danh sách CCDC</div>
                      <div style="font-size:12.5px;color:var(--muted);margin-top:6px">{{ ccdcState.listError }}</div>
                      <button class="gm-retry" @click="loadCcdc">Thử lại</button>
                    </div>
                  </td>
                </tr>
                <tr v-else-if="!ccdcRows.length">
                  <td colspan="8" style="padding:0;border-bottom:none">
                    <div style="display:grid;place-items:center;min-height:220px;padding:32px 20px">
                      <div style="text-align:center;max-width:360px">
                        <div style="width:44px;height:44px;border-radius:12px;background:var(--surface2);display:grid;place-items:center;margin:0 auto 12px;color:var(--faint)">
                          <svg viewBox="0 0 20 20" width="20" height="20" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"><path d="M6.5 9V6.5a3.5 3.5 0 117 0V9M4.5 9h11v7.5h-11z"></path></svg>
                        </div>
                        <div style="font-size:13.5px;font-weight:600">Chưa có chứng từ ghi tăng CCDC</div>
                        <div style="font-size:12.5px;color:var(--muted);line-height:1.6;margin-top:5px">Bấm Ghi tăng CCDC ở trên để khai báo công cụ dụng cụ đầu tiên.</div>
                        <div style="display:flex;gap:8px;justify-content:center;margin-top:14px">
                          <button class="gm-cta" @click="openCcdc">Ghi tăng CCDC</button>
                        </div>
                      </div>
                    </div>
                  </td>
                </tr>
                <tr v-for="r in ccdcRows" v-else :key="r.name" class="gm-row">
                  <td style="padding:8px 12px;border-bottom:1px solid var(--border);font-weight:600;color:var(--primary);font-variant-numeric:tabular-nums;white-space:nowrap">{{ r.name }}</td>
                  <td style="padding:8px 12px;border-bottom:1px solid var(--border);white-space:nowrap;overflow:hidden;text-overflow:ellipsis;max-width:280px">{{ r.toolName }}</td>
                  <td style="padding:8px 12px;border-bottom:1px solid var(--border);color:var(--muted);font-variant-numeric:tabular-nums;white-space:nowrap">{{ r.ngay }}</td>
                  <td style="padding:8px 12px;border-bottom:1px solid var(--border);text-align:right;font-variant-numeric:tabular-nums;font-weight:600">{{ r.total }}</td>
                  <td style="padding:8px 12px;border-bottom:1px solid var(--border);text-align:right;font-variant-numeric:tabular-nums;color:var(--muted)">{{ r.allocated }}</td>
                  <td style="padding:8px 12px;border-bottom:1px solid var(--border);text-align:right;font-variant-numeric:tabular-nums">{{ r.remaining }}</td>
                  <td style="padding:8px 12px;border-bottom:1px solid var(--border);text-align:right;font-variant-numeric:tabular-nums;color:var(--muted)">{{ r.periods || '—' }}</td>
                  <td style="padding:8px 12px;border-bottom:1px solid var(--border)">
                    <span style="display:inline-flex;align-items:center;gap:6px;height:22px;padding:0 9px;border-radius:99px;font-size:11.5px;font-weight:600;white-space:nowrap" :style="{ background: 'var(--' + r.stKind + '-soft)', color: r.stKind === 'gray' ? 'var(--muted)' : 'var(--' + r.stKind + ')' }">
                      <span style="width:6px;height:6px;border-radius:99px;background:currentColor"></span>{{ r.st }}
                    </span>
                  </td>
                </tr>
              </tbody>
            </table>
          </div>
          <div style="display:flex;align-items:center;justify-content:space-between;gap:16px;padding:9px 16px;border-top:1px solid var(--border);background:var(--surface2);font-size:12px;color:var(--muted)">
            <span>Sổ theo dõi CCDC — Vietnam Tool and Supplies của công ty hiện hành</span>
            <span style="font-variant-numeric:tabular-nums">{{ ccdcRows.length }} chứng từ</span>
          </div>
        </div>
      </div>

      <!-- CCDC · tab "Chi phí trả trước": list Vietnam Prepaid Expense (TK 242) + nút ghi tăng -->
      <div v-else-if="activeTab === 'cptt' && isTools" style="padding:18px 24px 60px;max-width:1440px;margin:0 auto">
        <div style="display:flex;align-items:center;gap:8px;margin-bottom:14px;flex-wrap:wrap">
          <button class="gm-cta" @click="openPrepaid">
            <svg viewBox="0 0 20 20" width="13" height="13" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><path d="M10 4.5v11M4.5 10h11"></path></svg>Ghi tăng CP trả trước
          </button>
          <button class="gm-cta" @click="openAllocation" style="background:var(--muted)">
            <svg viewBox="0 0 20 20" width="13" height="13" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M4 7h9l-3-3M16 13H7l3 3"></path></svg>Phân bổ chi phí kỳ này
          </button>
          <div style="flex:1"></div>
          <button class="gm-ghost" @click="loadPrepaidList" :disabled="pl.loading">{{ pl.loading ? 'Đang tải…' : 'Tải lại' }}</button>
        </div>

        <div style="background:var(--surface);border:1px solid var(--border);border-radius:10px;box-shadow:var(--shadow);overflow:hidden">
          <div style="overflow:auto;max-height:calc(100vh - 300px);min-height:260px">
            <table style="width:100%;min-width:860px;border-collapse:separate;border-spacing:0;font-size:13px">
              <thead>
                <tr>
                  <th style="position:sticky;top:0;z-index:3;padding:7px 12px;background:var(--surface2);border-bottom:1px solid var(--border);font-size:11.5px;font-weight:600;color:var(--muted);text-align:left">Mã</th>
                  <th style="position:sticky;top:0;z-index:3;padding:7px 12px;background:var(--surface2);border-bottom:1px solid var(--border);font-size:11.5px;font-weight:600;color:var(--muted);text-align:left">Tên khoản CP trả trước</th>
                  <th style="position:sticky;top:0;z-index:3;padding:7px 12px;background:var(--surface2);border-bottom:1px solid var(--border);font-size:11.5px;font-weight:600;color:var(--muted);text-align:left">Ngày bắt đầu</th>
                  <th style="position:sticky;top:0;z-index:3;padding:7px 12px;background:var(--surface2);border-bottom:1px solid var(--border);font-size:11.5px;font-weight:600;color:var(--muted);text-align:right">Tổng giá trị</th>
                  <th style="position:sticky;top:0;z-index:3;padding:7px 12px;background:var(--surface2);border-bottom:1px solid var(--border);font-size:11.5px;font-weight:600;color:var(--muted);text-align:right">Đã phân bổ</th>
                  <th style="position:sticky;top:0;z-index:3;padding:7px 12px;background:var(--surface2);border-bottom:1px solid var(--border);font-size:11.5px;font-weight:600;color:var(--muted);text-align:right">Còn lại</th>
                  <th style="position:sticky;top:0;z-index:3;padding:7px 12px;background:var(--surface2);border-bottom:1px solid var(--border);font-size:11.5px;font-weight:600;color:var(--muted);text-align:right">Kỳ</th>
                  <th style="position:sticky;top:0;z-index:3;padding:7px 12px;background:var(--surface2);border-bottom:1px solid var(--border);font-size:11.5px;font-weight:600;color:var(--muted);text-align:left">Trạng thái</th>
                </tr>
              </thead>
              <tbody>
                <template v-if="pl.loading">
                  <tr v-for="i in 6" :key="'pp-skel-' + i">
                    <td v-for="c in 8" :key="c" style="padding:8px 12px;border-bottom:1px solid var(--border)"><div class="gm-skel" style="height:13px;border-radius:4px"></div></td>
                  </tr>
                </template>
                <tr v-else-if="pl.error">
                  <td colspan="8" style="padding:0;border-bottom:none">
                    <div class="gm-block-err" style="margin:16px">
                      <div style="font-size:13.5px;font-weight:600">Không tải được danh sách chi phí trả trước</div>
                      <div style="font-size:12.5px;color:var(--muted);margin-top:6px">{{ pl.error }}</div>
                      <button class="gm-retry" @click="loadPrepaidList">Thử lại</button>
                    </div>
                  </td>
                </tr>
                <tr v-else-if="!prepaidRows.length">
                  <td colspan="8" style="padding:0;border-bottom:none">
                    <div style="display:grid;place-items:center;min-height:220px;padding:32px 20px">
                      <div style="text-align:center;max-width:380px">
                        <div style="width:44px;height:44px;border-radius:12px;background:var(--surface2);display:grid;place-items:center;margin:0 auto 12px;color:var(--faint)">
                          <svg viewBox="0 0 20 20" width="20" height="20" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"><path d="M4 5h12v10H4zM4 8h12M8 5v10"></path></svg>
                        </div>
                        <div style="font-size:13.5px;font-weight:600">Chưa có khoản chi phí trả trước</div>
                        <div style="font-size:12.5px;color:var(--muted);line-height:1.6;margin-top:5px">Ghi tăng khoản chi phí trả trước (treo TK 242) để hệ thống phân bổ dần vào chi phí từng kỳ.</div>
                        <div style="display:flex;gap:8px;justify-content:center;margin-top:14px">
                          <button class="gm-cta" @click="openPrepaid">Ghi tăng CP trả trước</button>
                        </div>
                      </div>
                    </div>
                  </td>
                </tr>
                <tr v-for="r in prepaidRows" v-else :key="r.name" class="gm-row">
                  <td style="padding:8px 12px;border-bottom:1px solid var(--border);font-weight:600;color:var(--primary);font-variant-numeric:tabular-nums;white-space:nowrap">{{ r.name }}</td>
                  <td style="padding:8px 12px;border-bottom:1px solid var(--border);white-space:nowrap;overflow:hidden;text-overflow:ellipsis;max-width:280px">{{ r.expName }}</td>
                  <td style="padding:8px 12px;border-bottom:1px solid var(--border);color:var(--muted);font-variant-numeric:tabular-nums;white-space:nowrap">{{ r.ngay }}</td>
                  <td style="padding:8px 12px;border-bottom:1px solid var(--border);text-align:right;font-variant-numeric:tabular-nums;font-weight:600">{{ r.total }}</td>
                  <td style="padding:8px 12px;border-bottom:1px solid var(--border);text-align:right;font-variant-numeric:tabular-nums;color:var(--muted)">{{ r.allocated }}</td>
                  <td style="padding:8px 12px;border-bottom:1px solid var(--border);text-align:right;font-variant-numeric:tabular-nums">{{ r.remaining }}</td>
                  <td style="padding:8px 12px;border-bottom:1px solid var(--border);text-align:right;font-variant-numeric:tabular-nums;color:var(--muted)">{{ r.periods || '—' }}</td>
                  <td style="padding:8px 12px;border-bottom:1px solid var(--border)">
                    <span style="display:inline-flex;align-items:center;gap:6px;height:22px;padding:0 9px;border-radius:99px;font-size:11.5px;font-weight:600;white-space:nowrap" :style="{ background: 'var(--' + r.stKind + '-soft)', color: r.stKind === 'gray' ? 'var(--muted)' : 'var(--' + r.stKind + ')' }">
                      <span style="width:6px;height:6px;border-radius:99px;background:currentColor"></span>{{ r.st }}
                    </span>
                  </td>
                </tr>
              </tbody>
            </table>
          </div>
          <div style="display:flex;align-items:center;justify-content:space-between;gap:16px;padding:9px 16px;border-top:1px solid var(--border);background:var(--surface2);font-size:12px;color:var(--muted)">
            <span>Chi phí trả trước (TK 242) — Vietnam Prepaid Expense của công ty hiện hành · phân bổ chung đợt với CCDC</span>
            <span style="font-variant-numeric:tabular-nums">{{ prepaidRows.length }} khoản</span>
          </div>
        </div>
      </div>

      <!-- TSCĐ · tab "Sổ tài sản": danh sách Asset + nút thao tác từng dòng -->
      <div v-else-if="activeTab === 'list' && isAssets" style="padding:18px 24px 60px;max-width:1440px;margin:0 auto">
        <div style="display:flex;align-items:center;gap:8px;margin-bottom:14px;flex-wrap:wrap">
          <button class="gm-cta" @click="openAsset">
            <svg viewBox="0 0 20 20" width="13" height="13" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><path d="M10 4.5v11M4.5 10h11"></path></svg>Ghi tăng tài sản
          </button>
          <div style="flex:1"></div>
          <button class="gm-ghost" @click="loadAssetList" :disabled="assetState.listLoading">{{ assetState.listLoading ? 'Đang tải…' : 'Tải lại' }}</button>
        </div>

        <div style="background:var(--surface);border:1px solid var(--border);border-radius:10px;box-shadow:var(--shadow);overflow:hidden">
          <div style="overflow:auto;max-height:calc(100vh - 300px);min-height:260px">
            <table style="width:100%;min-width:860px;border-collapse:separate;border-spacing:0;font-size:13px">
              <thead>
                <tr>
                  <th style="position:sticky;top:0;z-index:3;padding:7px 12px;background:var(--surface2);border-bottom:1px solid var(--border);font-size:11.5px;font-weight:600;color:var(--muted);text-align:left">Mã</th>
                  <th style="position:sticky;top:0;z-index:3;padding:7px 12px;background:var(--surface2);border-bottom:1px solid var(--border);font-size:11.5px;font-weight:600;color:var(--muted);text-align:left">Tên tài sản</th>
                  <th style="position:sticky;top:0;z-index:3;padding:7px 12px;background:var(--surface2);border-bottom:1px solid var(--border);font-size:11.5px;font-weight:600;color:var(--muted);text-align:left">Nhóm</th>
                  <th style="position:sticky;top:0;z-index:3;padding:7px 12px;background:var(--surface2);border-bottom:1px solid var(--border);font-size:11.5px;font-weight:600;color:var(--muted);text-align:left">Ngày sử dụng</th>
                  <th style="position:sticky;top:0;z-index:3;padding:7px 12px;background:var(--surface2);border-bottom:1px solid var(--border);font-size:11.5px;font-weight:600;color:var(--muted);text-align:right">Nguyên giá</th>
                  <th style="position:sticky;top:0;z-index:3;padding:7px 12px;background:var(--surface2);border-bottom:1px solid var(--border);font-size:11.5px;font-weight:600;color:var(--muted);text-align:right">Hao mòn lũy kế</th>
                  <th style="position:sticky;top:0;z-index:3;padding:7px 12px;background:var(--surface2);border-bottom:1px solid var(--border);font-size:11.5px;font-weight:600;color:var(--muted);text-align:right">Giá trị còn lại</th>
                  <th style="position:sticky;top:0;z-index:3;padding:7px 12px;background:var(--surface2);border-bottom:1px solid var(--border);font-size:11.5px;font-weight:600;color:var(--muted);text-align:left">Trạng thái</th>
                </tr>
              </thead>
              <tbody>
                <template v-if="assetState.listLoading">
                  <tr v-for="i in 6" :key="'as-skel-' + i">
                    <td v-for="c in 8" :key="c" style="padding:8px 12px;border-bottom:1px solid var(--border)"><div class="gm-skel" style="height:13px;border-radius:4px"></div></td>
                  </tr>
                </template>
                <tr v-else-if="assetState.listError">
                  <td colspan="8" style="padding:0;border-bottom:none">
                    <div class="gm-block-err" style="margin:16px">
                      <div style="font-size:13.5px;font-weight:600">Không tải được danh sách tài sản</div>
                      <div style="font-size:12.5px;color:var(--muted);margin-top:6px">{{ assetState.listError }}</div>
                      <button class="gm-retry" @click="loadAssetList">Thử lại</button>
                    </div>
                  </td>
                </tr>
                <tr v-else-if="!assetRows.length">
                  <td colspan="8" style="padding:0;border-bottom:none">
                    <div style="display:grid;place-items:center;min-height:220px;padding:32px 20px">
                      <div style="text-align:center;max-width:360px">
                        <div style="width:44px;height:44px;border-radius:12px;background:var(--surface2);display:grid;place-items:center;margin:0 auto 12px;color:var(--faint)">
                          <svg viewBox="0 0 20 20" width="20" height="20" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"><path d="M3 16.5h14M5 16.5V8l5-3.5L15 8v8.5M8.5 16.5v-4h3v4"></path></svg>
                        </div>
                        <div style="font-size:13.5px;font-weight:600">Chưa có chứng từ ghi tăng tài sản</div>
                        <div style="font-size:12.5px;color:var(--muted);line-height:1.6;margin-top:5px">Bấm Ghi tăng tài sản ở trên để khai báo tài sản cố định đầu tiên.</div>
                        <div style="display:flex;gap:8px;justify-content:center;margin-top:14px">
                          <button class="gm-cta" @click="openAsset">Ghi tăng tài sản</button>
                        </div>
                      </div>
                    </div>
                  </td>
                </tr>
                <tr v-for="r in assetRows" v-else :key="r.name" class="gm-row">
                  <td style="padding:8px 12px;border-bottom:1px solid var(--border);font-weight:600;color:var(--primary);font-variant-numeric:tabular-nums;white-space:nowrap">{{ r.name }}</td>
                  <td style="padding:8px 12px;border-bottom:1px solid var(--border);white-space:nowrap;overflow:hidden;text-overflow:ellipsis;max-width:280px">{{ r.assetName }}</td>
                  <td style="padding:8px 12px;border-bottom:1px solid var(--border);color:var(--muted);white-space:nowrap;overflow:hidden;text-overflow:ellipsis;max-width:180px">{{ r.category }}</td>
                  <td style="padding:8px 12px;border-bottom:1px solid var(--border);color:var(--muted);font-variant-numeric:tabular-nums;white-space:nowrap">{{ r.ngay }}</td>
                  <td style="padding:8px 12px;border-bottom:1px solid var(--border);text-align:right;font-variant-numeric:tabular-nums;font-weight:600">{{ r.gross }}</td>
                  <td style="padding:8px 12px;border-bottom:1px solid var(--border);text-align:right;font-variant-numeric:tabular-nums;color:var(--muted)">{{ r.accumulated }}</td>
                  <td style="padding:8px 12px;border-bottom:1px solid var(--border);text-align:right;font-variant-numeric:tabular-nums">{{ r.book }}</td>
                  <td style="padding:8px 12px;border-bottom:1px solid var(--border)">
                    <div style="display:flex;align-items:center;gap:8px">
                      <span style="display:inline-flex;align-items:center;gap:6px;height:22px;padding:0 9px;border-radius:99px;font-size:11.5px;font-weight:600;white-space:nowrap" :style="{ background: 'var(--' + r.stKind + '-soft)', color: r.stKind === 'gray' ? 'var(--muted)' : 'var(--' + r.stKind + ')' }">
                        <span style="width:6px;height:6px;border-radius:99px;background:currentColor"></span>{{ r.st }}
                      </span>
                      <button v-if="r.canRevalue" class="gm-ghost" @click="openRevalue({ name: r.name, asset_name: r.assetName, value_after_depreciation: r.valueAfterDep, calculate_depreciation: r.calculateDepreciation })" style="height:24px;padding:0 9px;font-size:11.5px">Đánh giá lại</button>
                      <button v-if="r.canRevalue" class="gm-ghost" @click="openTransfer({ name: r.name, asset_name: r.assetName })" style="height:24px;padding:0 9px;font-size:11.5px">Điều chuyển</button>
                      <button v-if="r.canScrap" class="gm-ghost" @click="openSell({ name: r.name, asset_name: r.assetName, value_after_depreciation: r.valueAfterDep })" style="height:24px;padding:0 9px;font-size:11.5px">Nhượng bán</button>
                      <button v-if="r.canScrap" class="gm-ghost" @click="openScrap({ name: r.name, asset_name: r.assetName })" style="height:24px;padding:0 9px;font-size:11.5px">Ghi giảm</button>
                      <button class="gm-ghost" @click="printAssetCard(r.name)" title="In Thẻ TSCĐ (Mẫu S23-DN)" style="height:24px;padding:0 9px;font-size:11.5px">In thẻ</button>
                    </div>
                  </td>
                </tr>
              </tbody>
            </table>
          </div>
          <div style="display:flex;align-items:center;justify-content:space-between;gap:16px;padding:9px 16px;border-top:1px solid var(--border);background:var(--surface2);font-size:12px;color:var(--muted)">
            <span>Sổ tài sản — Asset của công ty hiện hành · Đánh giá lại / Điều chuyển / Ghi giảm thao tác trên từng dòng</span>
            <span style="font-variant-numeric:tabular-nums">{{ assetRows.length }} tài sản</span>
          </div>
        </div>
      </div>

      <!-- TSCĐ · tab "Ghi tăng": mở modal AssetFormModal đã có -->
      <GmGuideBlock
        v-else-if="isAssets && activeTab === 'ghitang'"
        title="Ghi tăng tài sản cố định"
        desc="Khai báo TSCĐ (TK 211): nguyên giá, ngày đưa vào sử dụng, thời gian khấu hao — hệ thống tự sinh lịch khấu hao đường thẳng (TK 214) theo tháng."
        note="Tài sản sau khi ghi tăng xuất hiện trong Sổ tài sản; lịch khấu hao xem tại tab Tính khấu hao."
      >
        <button class="gm-cta" @click="openAsset">
          <svg viewBox="0 0 20 20" width="13" height="13" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><path d="M10 4.5v11M4.5 10h11"></path></svg>Ghi tăng tài sản
        </button>
        <button class="gm-ghost" @click="switchTab('list')">Mở Sổ tài sản</button>
      </GmGuideBlock>

      <!-- TSCĐ · tab "Tính khấu hao": lịch khấu hao + chạy khấu hao kỳ (backend asset_ccdc) -->
      <div v-else-if="isAssets && activeTab === 'khauhao'" style="padding:18px 24px 60px;max-width:1100px;margin:0 auto">
        <div style="display:flex;align-items:center;gap:8px;margin-bottom:6px;flex-wrap:wrap">
          <button class="gm-cta" @click="runDepreciation" :disabled="dep.running">
            <svg viewBox="0 0 20 20" width="13" height="13" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M3 4v12h14M6 12l3-4 3 3 4-6"></path></svg>{{ dep.running ? 'Đang tính khấu hao…' : 'Tính khấu hao đến hôm nay' }}
          </button>
          <div style="flex:1"></div>
          <button class="gm-ghost" @click="loadDepSchedule" :disabled="dep.loading">{{ dep.loading ? 'Đang tải…' : 'Tải lại' }}</button>
        </div>
        <div style="font-size:12px;color:var(--muted);margin-bottom:12px;line-height:1.6">Lịch khấu hao sinh từ chứng từ ghi tăng tài sản. Chạy khấu hao book bút toán <b>Nợ 6xxx / Có 214</b> cho các kỳ đến hôm nay; kỳ đã book hiển thị kèm số bút toán.</div>

        <div style="background:var(--surface);border:1px solid var(--border);border-radius:10px;box-shadow:var(--shadow);overflow:hidden">
          <div style="overflow:auto;max-height:calc(100vh - 320px);min-height:240px">
            <table style="width:100%;min-width:640px;border-collapse:separate;border-spacing:0;font-size:13px">
              <thead>
                <tr>
                  <th style="position:sticky;top:0;z-index:3;padding:7px 12px;background:var(--surface2);border-bottom:1px solid var(--border);font-size:11.5px;font-weight:600;color:var(--muted);text-align:left">Tài sản</th>
                  <th style="position:sticky;top:0;z-index:3;padding:7px 12px;background:var(--surface2);border-bottom:1px solid var(--border);font-size:11.5px;font-weight:600;color:var(--muted);text-align:left">Ngày khấu hao</th>
                  <th style="position:sticky;top:0;z-index:3;padding:7px 12px;background:var(--surface2);border-bottom:1px solid var(--border);font-size:11.5px;font-weight:600;color:var(--muted);text-align:right">Số tiền</th>
                  <th style="position:sticky;top:0;z-index:3;padding:7px 12px;background:var(--surface2);border-bottom:1px solid var(--border);font-size:11.5px;font-weight:600;color:var(--muted);text-align:left">Hạch toán</th>
                </tr>
              </thead>
              <tbody>
                <template v-if="dep.loading">
                  <tr v-for="i in 6" :key="'dp-skel-' + i">
                    <td v-for="c in 4" :key="c" style="padding:8px 12px;border-bottom:1px solid var(--border)"><div class="gm-skel" style="height:13px;border-radius:4px"></div></td>
                  </tr>
                </template>
                <tr v-else-if="dep.error">
                  <td colspan="4" style="padding:0;border-bottom:none">
                    <div class="gm-block-err" style="margin:16px">
                      <div style="font-size:13.5px;font-weight:600">Không tải được lịch khấu hao</div>
                      <div style="font-size:12.5px;color:var(--muted);margin-top:6px">{{ dep.error }}</div>
                      <button class="gm-retry" @click="loadDepSchedule">Thử lại</button>
                    </div>
                  </td>
                </tr>
                <tr v-else-if="!depRows.length">
                  <td colspan="4" style="padding:0;border-bottom:none">
                    <div style="display:grid;place-items:center;min-height:200px;padding:32px 20px">
                      <div style="text-align:center;max-width:380px">
                        <div style="width:44px;height:44px;border-radius:12px;background:var(--surface2);display:grid;place-items:center;margin:0 auto 12px;color:var(--faint)">
                          <svg viewBox="0 0 20 20" width="20" height="20" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"><path d="M3 4v12h14M6 12l3-4 3 3 4-6"></path></svg>
                        </div>
                        <div style="font-size:13.5px;font-weight:600">Chưa có lịch khấu hao</div>
                        <div style="font-size:12.5px;color:var(--muted);line-height:1.6;margin-top:5px">Ghi tăng tài sản có bật "Tính khấu hao" để hệ thống sinh lịch khấu hao hàng kỳ.</div>
                        <div style="display:flex;gap:8px;justify-content:center;margin-top:14px">
                          <button class="gm-cta" @click="openAsset">Ghi tăng tài sản</button>
                        </div>
                      </div>
                    </div>
                  </td>
                </tr>
                <tr v-for="r in depRows" v-else :key="r.key" class="gm-row">
                  <td style="padding:8px 12px;border-bottom:1px solid var(--border);font-weight:600;color:var(--primary);font-variant-numeric:tabular-nums;white-space:nowrap">{{ r.asset }}</td>
                  <td style="padding:8px 12px;border-bottom:1px solid var(--border);color:var(--muted);font-variant-numeric:tabular-nums;white-space:nowrap">{{ r.ngay }}</td>
                  <td style="padding:8px 12px;border-bottom:1px solid var(--border);text-align:right;font-variant-numeric:tabular-nums;font-weight:600">{{ r.amount }}</td>
                  <td style="padding:8px 12px;border-bottom:1px solid var(--border)">
                    <span v-if="r.je" style="display:inline-flex;align-items:center;gap:6px;height:22px;padding:0 9px;border-radius:99px;font-size:11.5px;font-weight:600;white-space:nowrap;background:var(--success-soft);color:var(--success)">
                      <span style="width:6px;height:6px;border-radius:99px;background:currentColor"></span>Đã ghi sổ · {{ r.je }}
                    </span>
                    <span v-else style="display:inline-flex;align-items:center;gap:6px;height:22px;padding:0 9px;border-radius:99px;font-size:11.5px;font-weight:600;white-space:nowrap;background:var(--gray-soft);color:var(--muted)">
                      <span style="width:6px;height:6px;border-radius:99px;background:currentColor"></span>Chưa hạch toán
                    </span>
                  </td>
                </tr>
              </tbody>
            </table>
          </div>
          <div style="display:flex;align-items:center;justify-content:space-between;gap:16px;padding:9px 16px;border-top:1px solid var(--border);background:var(--surface2);font-size:12px;color:var(--muted)">
            <span>Lịch khấu hao TSCĐ — Asset Depreciation Schedule của công ty hiện hành</span>
            <span style="font-variant-numeric:tabular-nums">{{ depRows.length }} kỳ</span>
          </div>
        </div>
      </div>

      <!-- TSCĐ · tab "Kiểm kê": biên bản kiểm kê TSCĐ (Vietnam Asset Count) — THẬT -->
      <div v-else-if="isAssets && activeTab === 'kiemke'" style="padding:18px 24px 60px;max-width:1100px;margin:0 auto">
        <div style="display:flex;align-items:center;gap:8px;margin-bottom:6px;flex-wrap:wrap">
          <button class="gm-cta" @click="openAssetCount">
            <svg viewBox="0 0 20 20" width="13" height="13" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M5 4.5h10v11H5zM8 8h4M8 11h4"></path></svg>Lập biên bản kiểm kê
          </button>
          <div style="flex:1"></div>
          <button class="gm-ghost" @click="loadAssetCounts" :disabled="ak.listLoading">{{ ak.listLoading ? 'Đang tải…' : 'Tải lại' }}</button>
        </div>
        <div style="font-size:12px;color:var(--muted);margin-bottom:12px;line-height:1.6">Biên bản đối chiếu hiện vật với Sổ tài sản: đánh dấu từng tài sản <b>Có mặt / thiếu</b> rồi ghi sổ để chốt. Biên bản KHÔNG sinh bút toán — tài sản thiếu xử lý bằng nghiệp vụ <b>Ghi giảm</b> trong Sổ tài sản.</div>

        <div style="background:var(--surface);border:1px solid var(--border);border-radius:10px;box-shadow:var(--shadow);overflow:hidden">
          <div style="overflow:auto;max-height:calc(100vh - 320px);min-height:240px">
            <table style="width:100%;min-width:640px;border-collapse:separate;border-spacing:0;font-size:13px">
              <thead>
                <tr>
                  <th style="position:sticky;top:0;z-index:3;padding:7px 12px;background:var(--surface2);border-bottom:1px solid var(--border);font-size:11.5px;font-weight:600;color:var(--muted);text-align:left">Số biên bản</th>
                  <th style="position:sticky;top:0;z-index:3;padding:7px 12px;background:var(--surface2);border-bottom:1px solid var(--border);font-size:11.5px;font-weight:600;color:var(--muted);text-align:left">Ngày kiểm kê</th>
                  <th style="position:sticky;top:0;z-index:3;padding:7px 12px;background:var(--surface2);border-bottom:1px solid var(--border);font-size:11.5px;font-weight:600;color:var(--muted);text-align:right">Tổng TS</th>
                  <th style="position:sticky;top:0;z-index:3;padding:7px 12px;background:var(--surface2);border-bottom:1px solid var(--border);font-size:11.5px;font-weight:600;color:var(--muted);text-align:right">Có mặt</th>
                  <th style="position:sticky;top:0;z-index:3;padding:7px 12px;background:var(--surface2);border-bottom:1px solid var(--border);font-size:11.5px;font-weight:600;color:var(--muted);text-align:right">Thiếu</th>
                  <th style="position:sticky;top:0;z-index:3;padding:7px 12px;background:var(--surface2);border-bottom:1px solid var(--border);font-size:11.5px;font-weight:600;color:var(--muted);text-align:left">Trạng thái</th>
                </tr>
              </thead>
              <tbody>
                <template v-if="ak.listLoading">
                  <tr v-for="i in 6" :key="'ak-skel-' + i">
                    <td v-for="c in 6" :key="c" style="padding:8px 12px;border-bottom:1px solid var(--border)"><div class="gm-skel" style="height:13px;border-radius:4px"></div></td>
                  </tr>
                </template>
                <tr v-else-if="ak.listError">
                  <td colspan="6" style="padding:0;border-bottom:none">
                    <div class="gm-block-err" style="margin:16px">
                      <div style="font-size:13.5px;font-weight:600">Không tải được danh sách biên bản kiểm kê</div>
                      <div style="font-size:12.5px;color:var(--muted);margin-top:6px">{{ ak.listError }}</div>
                      <button class="gm-retry" @click="loadAssetCounts">Thử lại</button>
                    </div>
                  </td>
                </tr>
                <tr v-else-if="!assetCountRows.length">
                  <td colspan="6" style="padding:0;border-bottom:none">
                    <div style="display:grid;place-items:center;min-height:200px;padding:32px 20px">
                      <div style="text-align:center;max-width:380px">
                        <div style="width:44px;height:44px;border-radius:12px;background:var(--surface2);display:grid;place-items:center;margin:0 auto 12px;color:var(--faint)">
                          <svg viewBox="0 0 20 20" width="20" height="20" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"><path d="M5 4.5h10v11H5zM8 8h4M8 11h4"></path></svg>
                        </div>
                        <div style="font-size:13.5px;font-weight:600">Chưa có biên bản kiểm kê TSCĐ</div>
                        <div style="font-size:12.5px;color:var(--muted);line-height:1.6;margin-top:5px">Bấm "Lập biên bản kiểm kê" — hệ thống điền sẵn danh sách tài sản đã ghi sổ để đánh dấu có mặt / thiếu.</div>
                        <div style="display:flex;gap:8px;justify-content:center;margin-top:14px">
                          <button class="gm-cta" @click="openAssetCount">Lập biên bản kiểm kê</button>
                        </div>
                      </div>
                    </div>
                  </td>
                </tr>
                <tr v-for="r in assetCountRows" v-else :key="r.name" class="gm-row">
                  <td style="padding:8px 12px;border-bottom:1px solid var(--border);font-weight:600;color:var(--primary);font-variant-numeric:tabular-nums;white-space:nowrap">{{ r.name }}</td>
                  <td style="padding:8px 12px;border-bottom:1px solid var(--border);color:var(--muted);font-variant-numeric:tabular-nums;white-space:nowrap">{{ r.ngay }}</td>
                  <td style="padding:8px 12px;border-bottom:1px solid var(--border);text-align:right;font-variant-numeric:tabular-nums">{{ r.total }}</td>
                  <td style="padding:8px 12px;border-bottom:1px solid var(--border);text-align:right;font-variant-numeric:tabular-nums;color:var(--muted)">{{ r.found }}</td>
                  <td style="padding:8px 12px;border-bottom:1px solid var(--border);text-align:right;font-variant-numeric:tabular-nums;font-weight:600" :style="{ color: r.missing ? 'var(--danger)' : 'var(--muted)' }">{{ r.missing }}</td>
                  <td style="padding:8px 12px;border-bottom:1px solid var(--border)">
                    <span style="display:inline-flex;align-items:center;gap:6px;height:22px;padding:0 9px;border-radius:99px;font-size:11.5px;font-weight:600;white-space:nowrap" :style="{ background: 'var(--' + r.stKind + '-soft)', color: r.stKind === 'gray' ? 'var(--muted)' : 'var(--' + r.stKind + ')' }">
                      <span style="width:6px;height:6px;border-radius:99px;background:currentColor"></span>{{ r.st }}
                    </span>
                  </td>
                </tr>
              </tbody>
            </table>
          </div>
          <div style="display:flex;align-items:center;justify-content:space-between;gap:16px;padding:9px 16px;border-top:1px solid var(--border);background:var(--surface2);font-size:12px;color:var(--muted)">
            <span>Biên bản kiểm kê TSCĐ — Vietnam Asset Count của công ty hiện hành</span>
            <span style="font-variant-numeric:tabular-nums">{{ assetCountRows.length }} biên bản</span>
          </div>
        </div>
      </div>

      <!-- TSCĐ · tab Đánh giá lại / Điều chuyển / Ghi giảm: thao tác theo từng tài sản trong Sổ tài sản -->
      <GmGuideBlock
        v-else-if="assetActionInfo"
        :title="assetActionInfo.title"
        :desc="assetActionInfo.desc"
        :note="assetActionInfo.note"
      >
        <button class="gm-cta" @click="switchTab('list')">Mở Sổ tài sản</button>
      </GmGuideBlock>

      <!-- Tiền lương · tab "Hạch toán chi phí": tự động khi Ghi sổ bảng lương (hành vi hiện có) -->
      <GmGuideBlock
        v-else-if="isPayroll && activeTab === 'hachtoan'"
        title="Hạch toán chi phí lương"
        desc="Bút toán chi phí lương sinh TỰ ĐỘNG khi Ghi sổ bảng lương — không cần thao tác riêng: Nợ 642 (lương + phụ cấp + BH doanh nghiệp) / Có 334 từng nhân viên · Có 338; khấu trừ Nợ 334 / Có 338, 3335."
        note="Kiểm tra bút toán đã sinh trong Sổ nhật ký chung sau khi ghi sổ bảng lương."
      >
        <button class="gm-cta" @click="switchTab('main')">Mở tab Tính lương</button>
        <button class="gm-ghost" @click="go({ path: '/bao-cao', query: { bcSel: 'S03a-DN' } })">Sổ nhật ký chung</button>
      </GmGuideBlock>

      <!-- Tiền lương · tab "Khấu trừ thuế TNCN": khấu trừ ngay trong bảng lương; tờ khai ở phân hệ Thuế -->
      <GmGuideBlock
        v-else-if="isPayroll && activeTab === 'tncn'"
        title="Khấu trừ thuế TNCN"
        desc="Thuế TNCN khấu trừ ngay trên từng dòng bảng lương khi ghi sổ (Nợ 334 / Có 3335). Tờ khai 05/QTT-TNCN và nộp thuế thực hiện ở phân hệ Thuế."
        note="Số TNCN đã khấu trừ xem trong từng bảng lương tại tab Tính lương."
      >
        <button class="gm-cta" @click="go('/thue')">Mở phân hệ Thuế</button>
        <button class="gm-ghost" @click="switchTab('main')">Mở tab Tính lương</button>
      </GmGuideBlock>

      <!-- Tab "Báo cáo": shortcut báo cáo THẬT từ reportCatalog → /bao-cao?bcSel=<code> -->
      <GmReportShortcuts v-else-if="activeTab === 'baocao'" :codes="reportTab.codes" :note="reportTab.note" />

      <!-- Tab chính ('main' + 4 tab phương pháp Giá thành): metrics + bảng dữ liệu THẬT -->
      <div v-else style="padding:18px 24px 60px;max-width:1440px;margin:0 auto">
        <!-- Lỗi tải: chặn cả màn, có nút thử lại -->
        <div v-if="s.error" class="gm-block-err">
          <div style="font-size:14px;font-weight:600">Không tải được số liệu {{ modName.toLowerCase() }}</div>
          <div style="font-size:12.5px;color:var(--muted);margin-top:6px">Kiểm tra kết nối / quyền truy cập rồi thử lại.</div>
          <button class="gm-retry" @click="load">Thử lại</button>
        </div>

        <template v-else>
          <!-- Giá thành: nhãn phương pháp theo tab (modal nhận preset costing_method) -->
          <div v-if="costingMethodTab" style="display:flex;align-items:flex-start;gap:8px;margin-bottom:14px;font-size:12.5px;color:var(--muted);background:var(--surface);border:1px solid var(--border);border-radius:10px;padding:10px 14px;line-height:1.6">
            <b style="color:var(--text);white-space:nowrap">Phương pháp: {{ costingMethodTab }}</b>
            <span>{{ methodHint(costingMethodTab) }} Danh sách kỳ tính giá thành bên dưới gồm mọi phương pháp.</span>
          </div>

          <!-- Metrics: skeleton khi loading -->
          <div style="display:grid;grid-template-columns:repeat(3,1fr);gap:14px">
            <template v-if="s.loading">
              <div v-for="i in 3" :key="'m-skel-' + i" class="gm-skel" style="height:70px;border-radius:10px"></div>
            </template>
            <div v-for="m in s.metrics" v-else :key="m.label" style="background:var(--surface);border:1px solid var(--border);border-radius:10px;padding:13px 16px;box-shadow:var(--shadow)">
              <div style="display:flex;justify-content:space-between;align-items:center;gap:8px">
                <span style="font-size:12.5px;font-weight:500;color:var(--muted);white-space:nowrap;overflow:hidden;text-overflow:ellipsis">{{ m.label }}</span>
                <span style="font-size:11px;color:var(--faint);white-space:nowrap">{{ asOf }} ↻</span>
              </div>
              <div style="display:flex;align-items:baseline;gap:8px;margin-top:6px">
                <span style="font-size:21px;font-weight:600;font-variant-numeric:tabular-nums;letter-spacing:-.01em;white-space:nowrap" :style="{ color: m.cl }">{{ m.value }}</span>
                <span style="font-size:11.5px;color:var(--faint);white-space:nowrap;overflow:hidden;text-overflow:ellipsis">{{ m.sub }}</span>
              </div>
            </div>
          </div>
          <div style="display:flex;align-items:center;gap:8px;margin-top:14px;flex-wrap:wrap">
            <button class="gm-cta" @click="onCta">
              <svg viewBox="0 0 20 20" width="13" height="13" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><path d="M10 4.5v11M4.5 10h11"></path></svg>{{ cfg.cta }}
            </button>
            <button class="gm-ghost" @click="onImport">Nhập từ Excel</button>
            <button v-if="isPayroll" class="gm-cta" @click="openPaySalary" style="background:var(--muted)">
              <svg viewBox="0 0 20 20" width="13" height="13" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M3 6.5h14v9H3zM3 9h14"></path></svg>Chi trả / nộp
            </button>
            <button v-if="isTools" class="gm-cta" @click="openAllocation" style="background:var(--muted)">
              <svg viewBox="0 0 20 20" width="13" height="13" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M4 7h9l-3-3M16 13H7l3 3"></path></svg>Phân bổ chi phí kỳ này
            </button>
            <div style="display:flex;align-items:center;gap:7px;height:32px;padding:0 10px;border:1px solid var(--border);border-radius:7px;background:var(--surface);width:250px">
              <svg viewBox="0 0 20 20" width="13" height="13" style="flex:none;color:var(--faint)" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round"><path d="M9 14.5a5.5 5.5 0 100-11 5.5 5.5 0 000 11zM13 13l4 4"></path></svg>
              <input v-model="q" placeholder="Tìm kiếm trong danh sách… (F3)" style="flex:1;border:none;outline:none;background:transparent;color:var(--text);font-size:12.5px;font-family:inherit;min-width:0">
            </div>
            <div style="flex:1"></div>
            <button class="gm-export" @click="onExport">
              <svg viewBox="0 0 20 20" width="14" height="14" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"><path d="M10 12V3M6 8.5L10 12.5l4-4M4 16.5h12"></path></svg>Xuất Excel
            </button>
          </div>
          <div style="margin-top:12px;background:var(--surface);border:1px solid var(--border);border-radius:10px;box-shadow:var(--shadow);overflow:hidden">
            <div style="overflow:auto;max-height:calc(100vh - 396px);min-height:260px">
              <table style="width:100%;min-width:1050px;border-collapse:separate;border-spacing:0;font-size:13px">
                <thead>
                  <tr>
                    <th
                      v-for="col in cfg.cols"
                      :key="col.label"
                      style="position:sticky;top:0;z-index:3;padding:7px 12px;background:var(--surface2);border-bottom:1px solid var(--border);font-size:11.5px;font-weight:600;color:var(--muted);white-space:nowrap"
                      :style="{ textAlign: col.al, minWidth: col.w + 'px' }"
                    >{{ col.label }}</th>
                  </tr>
                </thead>
                <tbody>
                  <!-- Loading: hàng skeleton -->
                  <template v-if="s.loading">
                    <tr v-for="i in 6" :key="'r-skel-' + i">
                      <td v-for="col in cfg.cols" :key="col.label" style="padding:8px 12px;border-bottom:1px solid var(--border)">
                        <div class="gm-skel" style="height:13px;border-radius:4px"></div>
                      </td>
                    </tr>
                  </template>
                  <!-- Empty-state THẬT: có cột nhưng không có bản ghi -->
                  <tr v-else-if="!rows.length">
                    <td :colspan="cfg.cols.length" style="padding:0;border-bottom:none">
                      <div style="display:grid;place-items:center;min-height:220px;padding:32px 20px">
                        <div style="text-align:center;max-width:360px">
                          <div style="width:44px;height:44px;border-radius:12px;background:var(--surface2);display:grid;place-items:center;margin:0 auto 12px;color:var(--faint)">
                            <svg viewBox="0 0 20 20" width="20" height="20" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"><path d="M3 6.2L10 2.8l7 3.4v7.6l-7 3.4-7-3.4zM3 6.2l7 3.3 7-3.3M10 9.5v7.7"></path></svg>
                          </div>
                          <div style="font-size:13.5px;font-weight:600">{{ q.trim() ? 'Không tìm thấy kết quả' : cfg.emptyTitle }}</div>
                          <div style="font-size:12.5px;color:var(--muted);line-height:1.6;margin-top:5px">{{ q.trim() ? 'Thử từ khóa khác hoặc xóa bộ lọc.' : cfg.emptyText }}</div>
                          <div v-if="!q.trim()" style="display:flex;gap:8px;justify-content:center;margin-top:14px">
                            <button class="gm-cta" @click="onCta">{{ cfg.cta }}</button>
                            <button class="gm-ghost" @click="onImport">Nhập từ Excel</button>
                          </div>
                        </div>
                      </div>
                    </td>
                  </tr>
                  <template v-else>
                  <tr v-for="(row, ri) in rows" :key="ri" class="gm-row" style="cursor:pointer" @click="onRow(row)">
                    <td
                      v-for="(c, ci) in row"
                      :key="ci"
                      style="padding:8px 12px;border-bottom:1px solid var(--border);font-variant-numeric:tabular-nums;white-space:nowrap;overflow:hidden;text-overflow:ellipsis"
                      :style="{ textAlign: c.al, color: c.cl, fontWeight: c.fw, maxWidth: c.mw + 'px' }"
                    >
                      <template v-if="c.isText">{{ c.t }}</template>
                      <span v-else-if="c.isBadge" style="display:inline-flex;align-items:center;gap:6px;height:22px;padding:0 9px;border-radius:99px;font-size:11.5px;font-weight:600;white-space:nowrap" :style="{ background: c.bg, color: c.bcl }">
                        <span style="width:6px;height:6px;border-radius:99px;background:currentColor"></span>{{ c.t }}
                      </span>
                      <span v-else-if="c.isBar" style="display:inline-flex;align-items:center;gap:8px">
                        <span style="width:86px;height:6px;border-radius:99px;background:var(--surface2);overflow:hidden;display:inline-block">
                          <span style="display:block;height:100%;border-radius:99px" :style="{ width: c.pct + '%', background: c.barCl }"></span>
                        </span>
                        <span style="font-size:12px;font-weight:600" :style="{ color: c.barCl }">{{ c.t }}</span>
                      </span>
                    </td>
                  </tr>
                  </template>
                </tbody>
              </table>
            </div>
            <div style="display:flex;align-items:center;justify-content:space-between;gap:16px;padding:9px 16px;border-top:1px solid var(--border);background:var(--surface2);font-size:12px;color:var(--muted)">
              <span>{{ cfg.foot }}</span>
              <span style="font-variant-numeric:tabular-nums">{{ rows.length }} dòng · click dòng để xem chi tiết</span>
            </div>
          </div>
        </template>
      </div>
    </ModuleWorkspace>

    <!-- Modal tạo phiếu Nhập / Xuất / Chuyển kho (chỉ dùng cho module Kho) -->
    <StockEntryModal v-if="isKho" />
    <!-- Modal Kiểm kê kho (Stock Reconciliation) -->
    <StockCountModal v-if="isKho" @saved="loadEntries" />
    <!-- Modal Tính giá xuất kho BQGQ cuối kỳ (Vietnam Periodic Valuation) -->
    <PeriodicValuationModal v-if="isKho" @saved="loadEntries" />
    <!-- Modal Lắp ráp / Tháo dỡ (SE Repack) + Lệnh sản xuất giản đơn (SE Manufacture) -->
    <AssemblyModal v-if="isKho" @saved="load" />
    <!-- Modal ghi tăng CCDC (chỉ dùng cho module Công cụ dụng cụ) -->
    <CcdcFormModal v-if="isTools" />
    <!-- Modal ghi tăng chi phí trả trước (TK 242) -->
    <PrepaidFormModal v-if="isTools" @saved="onPrepaidSaved" />
    <!-- Modal phân bổ chi phí kỳ này (CCDC + chi phí trả trước) -->
    <AllocationRunModal v-if="isTools" @saved="onAllocSaved" />
    <!-- Modal ghi tăng TSCĐ (chỉ dùng cho module Tài sản cố định) -->
    <AssetFormModal v-if="isAssets" />
    <!-- Modal đánh giá lại TSCĐ (TK 412) -->
    <AssetRevalueModal v-if="isAssets" />
    <!-- Modal điều chuyển TSCĐ (đổi địa điểm / bộ phận / cost center) -->
    <AssetTransferModal v-if="isAssets" />
    <AssetSellModal v-if="isAssets" />
    <!-- Modal Biên bản kiểm kê TSCĐ (Vietnam Asset Count) -->
    <AssetCountModal v-if="isAssets" />

    <!-- Modal lập ngân sách / bảng lương / kỳ tính giá thành (mỗi modal chỉ render đúng module) -->
    <BudgetFormModal v-if="isBudget" @saved="load" />
    <SalarySheetModal v-if="isPayroll" @saved="load" />
    <PaySalaryModal v-if="isPayroll" @saved="load" />
    <CostingPeriodModal v-if="isCosting" @saved="load" />

    <!-- Modal ghi giảm / thanh lý TSCĐ -->
    <div v-if="isAssets && assetState.scrapOpen" style="position:fixed;inset:0;z-index:130;background:rgba(16,24,40,.5);display:grid;place-items:center" @click.self="closeScrap">
      <div style="width:460px;max-width:calc(100vw - 40px);background:var(--surface);border:1px solid var(--border);border-radius:13px;box-shadow:var(--shadow-lg)">
        <div style="padding:16px 18px;border-bottom:1px solid var(--border)">
          <div style="font-size:15px;font-weight:600">Ghi giảm / thanh lý tài sản</div>
          <div style="font-size:12px;color:var(--faint);margin-top:2px">{{ assetState.scrapAsset }} — {{ assetState.scrapAssetName }}</div>
        </div>
        <div style="padding:16px 18px">
          <label style="display:block;margin-bottom:10px">
            <span style="font-size:11.5px;color:var(--muted);display:block;margin-bottom:4px">Ngày ghi giảm</span>
            <input v-model="assetState.scrapDate" type="date" style="width:100%;height:32px;padding:0 8px;border:1px solid var(--border);border-radius:7px;background:var(--surface);color:var(--text);font-size:12.5px;font-family:inherit;outline:none">
          </label>
          <div style="font-size:11.5px;color:var(--faint);line-height:1.6">Hệ thống book nốt khấu hao đến ngày ghi giảm rồi sinh bút toán thanh lý: <b>Nợ 214</b> (hao mòn lũy kế) + <b>Nợ 811</b> (giá trị còn lại) / <b>Có 211</b> (nguyên giá).</div>
        </div>
        <div style="display:flex;gap:8px;padding:12px 18px;border-top:1px solid var(--border);justify-content:flex-end">
          <button class="gm-ghost" @click="closeScrap" :disabled="assetState.scrapSaving">Đóng</button>
          <button class="gm-cta" @click="doScrap" :disabled="assetState.scrapSaving" style="background:var(--danger)">{{ assetState.scrapSaving ? 'Đang ghi giảm…' : 'Ghi giảm tài sản' }}</button>
        </div>
      </div>
    </div>

    <!-- Side-panel CHI TIẾT bản ghi (dùng chung mọi module) — chỉ đọc -->
    <DocDetailPanel v-if="detailOpen" :doctype="detailDoctype" :name="detailName" @close="closeDetail" />
  </div>
</template>

<style scoped>
.gm-tab{height:42px;padding:0 13px;border:none;background:transparent;border-bottom:2px solid transparent;color:var(--muted);font-size:13px;font-weight:500;cursor:pointer;white-space:nowrap;font-family:inherit}
.gm-tab:hover{color:var(--text)}
.gm-tab.on{border-bottom-color:var(--primary);color:var(--primary);font-weight:600}
.gm-tab.on:hover{color:var(--primary)}
.gm-cta{display:flex;align-items:center;gap:6px;height:32px;padding:0 12px;border:none;border-radius:7px;background:var(--primary);color:#fff;font-size:12.5px;font-weight:600;cursor:pointer;white-space:nowrap;font-family:inherit}
.gm-cta:hover{background:var(--primary-h)}
.gm-cta:disabled{opacity:.6;cursor:not-allowed}
.gm-ghost{height:32px;padding:0 11px;border:1px solid var(--border);border-radius:7px;background:var(--surface);color:var(--text);font-size:12.5px;font-weight:500;cursor:pointer;white-space:nowrap;font-family:inherit}
.gm-ghost:hover{border-color:var(--border2)}
.gm-export{display:flex;align-items:center;gap:6px;height:32px;padding:0 11px;border:1px solid var(--border);border-radius:7px;background:var(--surface);color:var(--muted);font-size:12.5px;font-weight:500;cursor:pointer;white-space:nowrap;font-family:inherit}
.gm-export:hover{color:var(--text);border-color:var(--border2)}
.gm-row:hover{background:var(--surface2)}
.gm-skel{background:var(--surface2);position:relative;overflow:hidden}
.gm-skel::after{content:'';position:absolute;inset:0;background:linear-gradient(90deg,transparent,var(--surface),transparent);animation:gmShimmer 1.2s infinite}
@keyframes gmShimmer{from{transform:translateX(-100%)}to{transform:translateX(100%)}}
.gm-block-err{display:flex;flex-direction:column;align-items:center;justify-content:center;gap:2px;background:var(--surface);border:1px dashed var(--border2);border-radius:10px;padding:40px 20px;text-align:center}
.gm-retry{margin-top:12px;height:28px;padding:0 14px;border:1px solid var(--border);border-radius:7px;background:var(--surface);color:var(--text);font-size:12px;font-weight:500;cursor:pointer;font-family:inherit}
.gm-retry:hover{border-color:var(--border2)}
.btn-primary{height:32px;padding:0 14px;border:none;border-radius:7px;background:var(--primary);color:#fff;font-size:12.5px;font-weight:600;cursor:pointer;font-family:inherit}
.btn-primary:hover{background:var(--primary-h)}
.btn-ghost{height:32px;padding:0 14px;border:1px solid var(--border);border-radius:7px;background:var(--surface);color:var(--text);font-size:12.5px;font-weight:500;cursor:pointer;font-family:inherit}
.btn-ghost:hover{border-color:var(--border2)}
</style>
