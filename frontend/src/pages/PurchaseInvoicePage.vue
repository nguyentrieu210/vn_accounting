<script setup>
// PurchaseInvoicePage — WORKSPACE phân hệ Mua hàng (route /mua-hang), nhân bản 1:1 MISA.
// Thanh tab ngang (đúng MISA mục 3): Quy trình | Biểu đồ | Đơn mua hàng | Hợp đồng mua hàng |
//   Mua hàng | Nhận hóa đơn | Trả lại hàng mua | Đối chiếu công nợ (Mới) | Giảm giá hàng mua | Khác ▼
// "Khác ▼" = menu 2 cột Nghiệp vụ (Xử lý HĐ đầu vào, Đối chiếu công nợ) | Tiện ích
//   (Đối trừ chứng từ, Bù trừ công nợ, Nhà cung cấp, Hàng hóa dịch vụ...) — đúng ảnh MISA.
// Tab "Mua hàng" (nhãn MISA; key 'muahang') giữ nguyên list + form gộp (Chứng từ mua hàng) WIRE THẬT.
import { onMounted, ref, watch } from 'vue'
import { useRouter } from 'vue-router'
import { getDoc, toast } from '../api.js'
import { listDocs, countDocs, periodFilters } from './purchase/purchaseUtils.js'
import ModuleWorkspace from './workspace/ModuleWorkspace.vue'
import WorkspacePlaceholder from './workspace/WorkspacePlaceholder.vue'
import ProcessFlowPage from './ProcessFlowPage.vue'
import ModuleChartsPage from './ModuleChartsPage.vue'
import DebtToolsPage from './DebtToolsPage.vue'
import PurchaseInvoiceList from './purchase/PurchaseInvoiceList.vue'
import PurchaseInvoiceForm from './purchase/PurchaseInvoiceForm.vue'
import PurchaseOrderTab from './purchase/PurchaseOrderTab.vue'
import PurchaseContractTab from './purchase/PurchaseContractTab.vue'
import PurchaseReturnTab from './purchase/PurchaseReturnTab.vue'
import PurchaseDiscountTab from './purchase/PurchaseDiscountTab.vue'

const router = useRouter()

const TABS = [
  { key: 'quytrinh', label: 'Quy trình' },
  { key: 'bieudo', label: 'Biểu đồ' },
  { key: 'donmua', label: 'Đơn mua hàng' },
  { key: 'hopdongmua', label: 'Hợp đồng mua hàng' },
  { key: 'muahang', label: 'Mua hàng' },
  { key: 'nhanhoadon', label: 'Nhận hóa đơn' },
  { key: 'tralaimua', label: 'Trả lại hàng mua' },
  { key: 'doichieu', label: 'Đối chiếu công nợ', badge: 'Mới' },
  { key: 'giamgiamua', label: 'Giảm giá hàng mua' }
]
const MENU = {
  nghiepvu: [
    { key: 'nv_xulyhd', label: 'Xử lý hóa đơn đầu vào', to: '/hoa-don' },
    // Đối chiếu công nợ cũng nằm ở Khác (MISA giữ cả 2 khi tab tràn) → mở tab 'doichieu'
    { key: 'doichieu', label: 'Đối chiếu công nợ' }
  ],
  tienich: [
    { key: 'ti_doitru', label: 'Đối trừ chứng từ' },
    { key: 'ti_doitru_nhieu', label: 'Đối trừ chứng từ nhiều đối tượng', disabled: true },
    { key: 'ti_bo_doitru', label: 'Bỏ đối trừ', disabled: true },
    { key: 'ti_bo_doitru_nhieu', label: 'Bỏ đối trừ chứng từ nhiều đối tượng', disabled: true },
    { key: 'ti_butru', label: 'Bù trừ công nợ' },
    { key: 'ti_ncc', label: 'Nhà cung cấp', to: '/danh-muc' },
    { key: 'ti_hanghoa', label: 'Hàng hóa, dịch vụ', to: '/danh-muc' }
  ]
}
const activeTab = ref('quytrinh')

function go(to) {
  if (to) router.push(to)
}

// ---------------- Tab "Mua hàng hóa, dịch vụ" — list + form gộp ----------------
const mode = ref('list')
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
      listDocs('Purchase Invoice', {
        filters,
        fields: [
          'name', 'supplier', 'supplier_name', 'posting_date', 'due_date',
          'grand_total', 'status', 'docstatus', 'vn_einvoice_number'
        ],
        orderBy: 'posting_date desc, creation desc',
        start: (page.value - 1) * pageSize,
        limit: pageSize
      }),
      countDocs('Purchase Invoice', filters)
    ])
    invoices.value = Array.isArray(rows) ? rows : []
    total.value = Number(count) || 0
    loadedOnce.value = true
  } catch (e) {
    invoices.value = []
    total.value = 0
    loadError.value = 'Không tải được danh sách chứng từ mua hàng: ' + (e.message || 'lỗi không xác định')
  } finally {
    loading.value = false
  }
}

watch(activeTab, (t) => {
  if (t === 'muahang' && !loadedOnce.value) loadInvoices()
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

function onPrint(name) {
  if (!name) return
  const url =
    '/printview?doctype=Purchase%20Invoice&name=' +
    encodeURIComponent(name) +
    '&trigger_print=1'
  window.open(url, '_blank')
}

async function onDuplicate(name) {
  if (!name || duplicating.value) return
  duplicating.value = name
  try {
    const doc = await getDoc('Purchase Invoice', name)
    prefill.value = doc
    mode.value = 'form'
  } catch (e) {
    toast('Không nhân bản được ' + name + ': ' + (e.message || 'lỗi không xác định'), 'danger')
  } finally {
    duplicating.value = ''
  }
}

// Từ tab Đơn mua hàng: make_invoice_from_po đã tạo PI NHÁP — mở nó trong form
// gộp của tab "Mua hàng hóa, dịch vụ" để người dùng hoàn thiện + ghi sổ.
async function openInvoiceFromPO(piName) {
  if (!piName) return
  try {
    const doc = await getDoc('Purchase Invoice', piName)
    prefill.value = doc
    activeTab.value = 'muahang'
    mode.value = 'form'
  } catch (e) {
    toast('Không mở được hóa đơn nháp ' + piName + ': ' + (e.message || 'lỗi không xác định'), 'danger')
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

onMounted(() => {
  // Tab mặc định Quy trình; nạp list khi mở tab Mua hàng hóa, dịch vụ (watch)
})
</script>

<template>
  <!-- Form gộp mở TOÀN MÀN -->
  <PurchaseInvoiceForm
    v-if="activeTab === 'muahang' && mode === 'form'"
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
    <ProcessFlowPage v-if="activeTab === 'quytrinh'" module-prop="mua-hang" embedded />

    <!-- Biểu đồ -->
    <ModuleChartsPage v-else-if="activeTab === 'bieudo'" lock-module="purchase" embedded />

    <!-- Đơn mua hàng (Purchase Order) — WIRE THẬT -->
    <PurchaseOrderTab
      v-else-if="activeTab === 'donmua'"
      @open-invoice="openInvoiceFromPO"
    />

    <!-- Hợp đồng mua (Blanket Order Buying) — WIRE THẬT -->
    <PurchaseContractTab
      v-else-if="activeTab === 'hopdongmua'"
      @open-po="() => { activeTab = 'donmua' }"
    />

    <!-- Mua hàng hóa, dịch vụ — Chứng từ mua hàng (list + form) -->
    <template v-else-if="activeTab === 'muahang'">
      <PurchaseInvoiceList
        :invoices="invoices"
        :loading="loading"
        :load-error="loadError"
        :period="period"
        :page="page"
        :page-size="pageSize"
        :total="total"
        :duplicating="duplicating"
        @refresh="loadInvoices"
        @create="openNew"
        @print="onPrint"
        @duplicate="onDuplicate"
        @set-period="setPeriod"
        @set-page="setPage"
      />
    </template>

    <!-- Nhận hóa đơn -->
    <WorkspacePlaceholder
      v-else-if="activeTab === 'nhanhoadon'"
      title="Nhận hóa đơn"
      desc="Ghi nhận hóa đơn mua vào khi hàng đã về nhưng hóa đơn đến sau (hoặc ngược lại), tách nghiệp vụ nhập kho và nhận hóa đơn."
      wip="Đang phát triển"
      :ctas="[{ label: 'Sang Mua hàng', to: '' }]"
      @go="activeTab = 'muahang'"
    />

    <!-- Trả lại hàng mua (debit note) — WIRE THẬT -->
    <PurchaseReturnTab v-else-if="activeTab === 'tralaimua'" />

    <!-- Đối chiếu công nợ (Mới) — shortcut báo cáo công nợ phải trả (code THẬT reportCatalog) -->
    <WorkspacePlaceholder
      v-else-if="activeTab === 'doichieu'"
      title="Đối chiếu công nợ"
      desc="Biên bản đối chiếu & xác nhận công nợ phải trả với nhà cung cấp: chốt số dư từng NCC theo kỳ, in gửi NCC ký xác nhận. Tạm thời dùng báo cáo công nợ phải trả để đối chiếu."
      wip="Mẫu biên bản đối chiếu in sẵn — đang phát triển"
      :ctas="[
        { label: 'Tổng hợp công nợ phải trả', to: { path: '/bao-cao', query: { bcSel: 'THCN-PTR' } } },
        { label: 'Sổ chi tiết công nợ phải trả', to: { path: '/bao-cao', query: { bcSel: 'S32-DN' } } }
      ]"
      @go="go"
    />

    <!-- Giảm giá hàng mua (JE) — WIRE THẬT -->
    <PurchaseDiscountTab v-else-if="activeTab === 'giamgiamua'" />

    <!-- Tiện ích: Đối trừ chứng từ -->
    <DebtToolsPage v-else-if="activeTab === 'ti_doitru'" key="dt-reconcile" embedded initial-tab="reconcile" />

    <!-- Tiện ích: Bù trừ công nợ -->
    <DebtToolsPage v-else-if="activeTab === 'ti_butru'" key="dt-offset" embedded initial-tab="offset" />

    <!-- fallback -->
    <div v-else style="padding:40px;text-align:center;color:var(--faint);font-size:13px">Chọn một tab.</div>
  </ModuleWorkspace>
</template>
