<script setup>
// SalesInvoicePage — WORKSPACE phân hệ Bán hàng (route /ban-hang), nhân bản 1:1 MISA.
// Thanh tab ngang: Quy trình | Biểu đồ | Báo giá | Đơn đặt hàng | Hợp đồng bán hàng |
//   Bán hàng | Hóa đơn | Tự động hạch toán HĐ | Trả lại hàng bán | Giảm giá hàng bán | Công nợ | Khác ▼
// "Khác ▼" = menu 2 cột Nghiệp vụ | Tiện ích (Đối trừ chứng từ / Bù trừ công nợ / Chính sách giá...).
// Tab "Bán hàng" giữ nguyên list + form gộp (Chứng từ bán hàng) WIRE THẬT như trước.
import { onMounted, ref, watch } from 'vue'
import { useRouter } from 'vue-router'
import { getDoc, submitDoc, toast } from '../api.js'
import { listDocs, countDocs, periodFilters } from './sales/salesUtils.js'
import ModuleWorkspace from './workspace/ModuleWorkspace.vue'
import WorkspacePlaceholder from './workspace/WorkspacePlaceholder.vue'
import ProcessFlowPage from './ProcessFlowPage.vue'
import ModuleChartsPage from './ModuleChartsPage.vue'
import DebtToolsPage from './DebtToolsPage.vue'
import PricingPage from './pricing/PricingPage.vue'
import SalesInvoiceList from './sales/SalesInvoiceList.vue'
import SalesInvoiceForm from './sales/SalesInvoiceForm.vue'
import QuotationTab from './sales/QuotationTab.vue'
import SalesOrderTab from './sales/SalesOrderTab.vue'
import SalesContractTab from './sales/SalesContractTab.vue'
import SalesReturnModal from './sales/SalesReturnModal.vue'
import SalesReturnTab from './sales/SalesReturnTab.vue'
import SalesDiscountTab from './sales/SalesDiscountTab.vue'
import SalesEInvoiceListTab from './sales/SalesEInvoiceListTab.vue'

const router = useRouter()

// ---------------- Thanh tab MISA + menu Khác ----------------
const TABS = [
  { key: 'quytrinh', label: 'Quy trình' },
  { key: 'bieudo', label: 'Biểu đồ' },
  { key: 'baogia', label: 'Báo giá' },
  { key: 'dondat', label: 'Đơn đặt hàng' },
  { key: 'hopdong', label: 'Hợp đồng bán hàng' },
  { key: 'banhang', label: 'Bán hàng' },
  { key: 'hoadon', label: 'Hóa đơn' },
  { key: 'tudong', label: 'Tự động hạch toán HĐ', badge: 'Mới' },
  { key: 'tralai', label: 'Trả lại hàng bán' },
  { key: 'giamgia', label: 'Giảm giá hàng bán' },
  { key: 'congno', label: 'Công nợ' }
]
const MENU = {
  nghiepvu: [
    { key: 'nv_doichieu', label: 'Đối chiếu công nợ', to: { path: '/bao-cao', query: { bcSel: 'S31-DN' } } }
  ],
  tienich: [
    { key: 'ti_doitru', label: 'Đối trừ chứng từ' },
    { key: 'ti_butru', label: 'Bù trừ công nợ' },
    { key: 'ti_gia', label: 'Chính sách giá' },
    { key: 'ti_khachhang', label: 'Khách hàng', to: '/danh-muc' },
    { key: 'ti_hanghoa', label: 'Hàng hóa, dịch vụ', to: '/danh-muc' }
  ]
}
const activeTab = ref('quytrinh')

function go(to) {
  if (to) router.push(to)
}

// ---------------- Tab "Bán hàng" — list + form gộp (WIRE THẬT) ----------------
const mode = ref('list') // 'list' | 'form'
const prefill = ref(null)
const duplicating = ref('')
const invoices = ref([])
const loading = ref(false)
const loadError = ref('')
const period = ref('thang')
const page = ref(1)
const pageSize = 20
const total = ref(0)
const loadedOnce = ref(false)

async function loadInvoices() {
  loading.value = true
  loadError.value = ''
  try {
    const filters = periodFilters(period.value)
    const [rows, count] = await Promise.all([
      listDocs('Sales Invoice', {
        filters,
        fields: [
          'name', 'customer', 'customer_name', 'posting_date', 'due_date',
          'grand_total', 'status', 'docstatus', 'vn_einvoice_status', 'is_return'
        ],
        orderBy: 'posting_date desc, creation desc',
        start: (page.value - 1) * pageSize,
        limit: pageSize
      }),
      countDocs('Sales Invoice', filters)
    ])
    invoices.value = Array.isArray(rows) ? rows : []
    total.value = Number(count) || 0
    loadedOnce.value = true
  } catch (e) {
    invoices.value = []
    total.value = 0
    loadError.value = 'Không tải được danh sách chứng từ bán hàng: ' + (e.message || 'lỗi không xác định')
  } finally {
    loading.value = false
  }
}

// Nạp danh sách lần đầu khi mở tab "Bán hàng"
watch(activeTab, (t) => {
  if (t === 'banhang' && !loadedOnce.value) loadInvoices()
})

function setPeriod(k) {
  if (period.value === k) return
  period.value = k
  page.value = 1
  loadInvoices()
}
function setPage(p) {
  const max = Math.max(1, Math.ceil(total.value / pageSize))
  const np = Math.min(Math.max(1, p), max)
  if (np === page.value) return
  page.value = np
  loadInvoices()
}

const SI_PRINT_FORMAT = 'Hoa Don Ban Hang Noi Bo'
function onPrint(name) {
  if (!name) return
  const url =
    '/printview?doctype=Sales%20Invoice&name=' +
    encodeURIComponent(name) +
    '&format=' +
    encodeURIComponent(SI_PRINT_FORMAT) +
    '&trigger_print=1'
  window.open(url, '_blank')
}

async function onDuplicate(name) {
  if (!name || duplicating.value) return
  duplicating.value = name
  try {
    const doc = await getDoc('Sales Invoice', name)
    prefill.value = doc
    mode.value = 'form'
  } catch (e) {
    toast('Không nhân bản được ' + name + ': ' + (e.message || 'lỗi không xác định'), 'danger')
  } finally {
    duplicating.value = ''
  }
}

function openNew() {
  prefill.value = null
  mode.value = 'form'
}
function closeForm() {
  prefill.value = null
  mode.value = 'list'
}
function onSaved() {
  prefill.value = null
  mode.value = 'list'
  page.value = 1
  loadInvoices()
}

const posting = ref('')
async function onPost(name) {
  if (!name || posting.value) return
  posting.value = name
  try {
    const doc = await getDoc('Sales Invoice', name)
    await submitDoc(doc)
    toast(`Đã ghi sổ chứng từ bán hàng ${name}`, 'success')
    loadInvoices()
  } catch (e) {
    toast('Không ghi sổ được ' + name + ': ' + (e.message || 'lỗi không xác định'), 'danger')
  } finally {
    posting.value = ''
  }
}

// Ghi sổ HÀNG LOẠT (emit bulk-post từ toolbar "Thực hiện hàng loạt" của list):
// submit TUẦN TỰ từng chứng từ nháp (tránh dồn request + lỗi khóa doc song song),
// gom kết quả rồi mới tải lại danh sách 1 lần.
async function onBulkPost(names) {
  if (!Array.isArray(names) || !names.length || posting.value) return
  let ok = 0
  let fail = 0
  for (const name of names) {
    posting.value = name // khóa nút Ghi sổ của dòng đang xử lý (prop posting)
    try {
      const doc = await getDoc('Sales Invoice', name)
      await submitDoc(doc)
      ok++
    } catch (e) {
      fail++
      toast('Không ghi sổ được ' + name + ': ' + (e.message || 'lỗi không xác định'), 'danger')
    }
  }
  posting.value = ''
  toast(
    'Ghi sổ hàng loạt: ' + ok + '/' + names.length + ' chứng từ thành công' + (fail ? ', ' + fail + ' lỗi' : ''),
    fail ? 'warning' : 'success'
  )
  loadInvoices()
}

const returnInvoice = ref('')
const returnTabRef = ref(null)
function onReturn(name) {
  if (!name) return
  returnInvoice.value = name
}
function onReturnDone() {
  returnInvoice.value = ''
  // Làm mới list ở tab đang mở: tab "Bán hàng" (hóa đơn) và/hoặc tab "Trả lại hàng bán".
  loadInvoices()
  if (returnTabRef.value && typeof returnTabRef.value.load === 'function') {
    returnTabRef.value.load()
  }
}

// Chuỗi bán hàng: Báo giá → Đơn hàng → Hóa đơn nháp (nhảy tab tương ứng)
function onOrdered() {
  activeTab.value = 'dondat'
}
// Hợp đồng bán → Đơn đặt hàng nháp: chuyển sang tab Đơn đặt hàng để hoàn thiện & ghi sổ
function onContractOrdered(soName) {
  activeTab.value = 'dondat'
  toast(`Đã tạo đơn đặt hàng nháp ${soName} từ hợp đồng — mở tab Đơn đặt hàng để ghi sổ`, 'success')
}
function onInvoiced() {
  activeTab.value = 'banhang'
  mode.value = 'list'
  page.value = 1
  loadInvoices()
}

onMounted(() => {
  // Tab mặc định Quy trình; nạp list khi người dùng mở tab Bán hàng (watch ở trên)
})
</script>

<template>
  <!-- Form gộp mở TOÀN MÀN (ẩn thanh tab như MISA khi soạn chứng từ) -->
  <SalesInvoiceForm
    v-if="activeTab === 'banhang' && mode === 'form'"
    :prefill="prefill"
    @saved="onSaved"
    @close="closeForm"
  />

  <ModuleWorkspace
    v-else
    v-model="activeTab"
    :tabs="TABS"
    :menu="MENU"
    note="Đơn vị tính: Đồng (VND)"
    @navigate="go"
  >
    <!-- Quy trình -->
    <ProcessFlowPage v-if="activeTab === 'quytrinh'" module-prop="ban-hang" embedded />

    <!-- Biểu đồ -->
    <ModuleChartsPage v-else-if="activeTab === 'bieudo'" lock-module="sales" embedded />

    <!-- Báo giá -->
    <QuotationTab v-else-if="activeTab === 'baogia'" @ordered="onOrdered" />

    <!-- Đơn đặt hàng -->
    <SalesOrderTab v-else-if="activeTab === 'dondat'" @invoiced="onInvoiced" />

    <!-- Hợp đồng bán hàng (Blanket Order Selling) — WIRE THẬT api.contract -->
    <SalesContractTab v-else-if="activeTab === 'hopdong'" @open-so="onContractOrdered" />

    <!-- Bán hàng — Chứng từ bán hàng (list + ghi sổ + trả lại) -->
    <template v-else-if="activeTab === 'banhang'">
      <SalesInvoiceList
        :invoices="invoices"
        :loading="loading"
        :load-error="loadError"
        :period="period"
        :page="page"
        :page-size="pageSize"
        :total="total"
        :duplicating="duplicating"
        :posting="posting"
        @refresh="loadInvoices"
        @create="openNew"
        @print="onPrint"
        @duplicate="onDuplicate"
        @post="onPost"
        @bulk-post="onBulkPost"
        @return="onReturn"
        @set-period="setPeriod"
        @set-page="setPage"
      />
    </template>

    <!-- Hóa đơn — WIRE THẬT: list inline SI đã ghi sổ + trạng thái HĐĐT + nút mở /hoa-don -->
    <SalesEInvoiceListTab v-else-if="activeTab === 'hoadon'" />

    <!-- Tự động hạch toán HĐ (Mới) — external meInvoice, mô tả CHÍNH XÁC (không giả lập) -->
    <WorkspacePlaceholder
      v-else-if="activeTab === 'tudong'"
      title="Tự động hạch toán hóa đơn"
      desc="Tự động sinh chứng từ bán hàng & bút toán từ hóa đơn điện tử (đối soát mã tra cứu, khớp khách hàng/mặt hàng). Trên MISA, tính năng chạy trên nền tảng meInvoice / dịch vụ HĐĐT đầu vào — app chưa tích hợp đối tác này, không giả lập dữ liệu."
      wip="Cần kết nối meInvoice / nhà cung cấp HĐĐT (dịch vụ ngoài) — chưa tích hợp đối tác"
      :ctas="[{ label: 'Mở Quản lý hóa đơn', to: '/hoa-don' }]"
      @go="go('/hoa-don')"
    />

    <!-- Trả lại hàng bán — list phiếu trả + picker chọn hóa đơn gốc rồi mở modal trả -->
    <SalesReturnTab
      v-else-if="activeTab === 'tralai'"
      ref="returnTabRef"
      @return="onReturn"
    />

    <!-- Giảm giá hàng bán — form JE 5213/3331/131 (chiết khấu sau bán, không trả hàng) -->
    <SalesDiscountTab v-else-if="activeTab === 'giamgia'" />

    <!-- Công nợ — màn nhắc nợ / công nợ phải thu quá hạn (tab MISA "Công nợ") -->
    <DebtToolsPage v-else-if="activeTab === 'congno'" key="dt-sales-congno" embedded initial-tab="overdue" />

    <!-- Tiện ích: Đối trừ chứng từ -->
    <DebtToolsPage v-else-if="activeTab === 'ti_doitru'" key="dt-reconcile" embedded initial-tab="reconcile" />

    <!-- Tiện ích: Bù trừ công nợ -->
    <DebtToolsPage v-else-if="activeTab === 'ti_butru'" key="dt-offset" embedded initial-tab="offset" />

    <!-- Tiện ích: Chính sách giá -->
    <PricingPage v-else-if="activeTab === 'ti_gia'" embedded />

    <!-- fallback -->
    <div v-else style="padding:40px;text-align:center;color:var(--faint);font-size:13px">Chọn một tab.</div>
  </ModuleWorkspace>

  <!-- Modal Trả lại hàng bán -->
  <SalesReturnModal
    v-if="returnInvoice"
    :invoice="returnInvoice"
    @close="returnInvoice = ''"
    @done="onReturnDone"
  />
</template>
