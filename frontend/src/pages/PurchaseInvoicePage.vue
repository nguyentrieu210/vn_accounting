<script setup>
// PurchaseInvoicePage — WORKSPACE phân hệ Mua hàng (route /mua-hang), nhân bản 1:1 MISA.
// Thanh tab ngang: Quy trình | Biểu đồ | Đơn mua hàng | Hợp đồng mua | Mua hàng hóa, dịch vụ |
//   Nhận hóa đơn | Trả lại hàng mua | Giảm giá hàng mua | Khác ▼
// "Khác ▼" = menu 2 cột Nghiệp vụ (Xử lý HĐ đầu vào, Đối chiếu công nợ) | Tiện ích
//   (Đối trừ chứng từ, Bù trừ công nợ, Nhà cung cấp, Hàng hóa dịch vụ...) — đúng ảnh MISA.
// Tab "Mua hàng hóa, dịch vụ" giữ nguyên list + form gộp (Chứng từ mua hàng) WIRE THẬT.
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

const router = useRouter()

const TABS = [
  { key: 'quytrinh', label: 'Quy trình' },
  { key: 'bieudo', label: 'Biểu đồ' },
  { key: 'donmua', label: 'Đơn mua hàng' },
  { key: 'hopdongmua', label: 'Hợp đồng mua' },
  { key: 'muahang', label: 'Mua hàng hóa, dịch vụ' },
  { key: 'nhanhoadon', label: 'Nhận hóa đơn' },
  { key: 'tralaimua', label: 'Trả lại hàng mua' },
  { key: 'giamgiamua', label: 'Giảm giá hàng mua' }
]
const MENU = {
  nghiepvu: [
    { key: 'nv_xulyhd', label: 'Xử lý hóa đơn đầu vào', to: '/hoa-don' },
    { key: 'nv_doichieu', label: 'Đối chiếu công nợ', to: { path: '/bao-cao', query: { bcSel: 'S31-DN-PAY' } } }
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

    <!-- Đơn mua hàng -->
    <WorkspacePlaceholder
      v-else-if="activeTab === 'donmua'"
      title="Đơn mua hàng"
      desc="Lập đơn đặt mua gửi nhà cung cấp (Purchase Order): mặt hàng, số lượng, giá, ngày nhận. Theo dõi tiến độ hàng về rồi lập chứng từ mua hàng."
      wip="Đang phát triển"
      :ctas="[{ label: 'Sang Mua hàng hóa, dịch vụ', to: '' }]"
      @go="activeTab = 'muahang'"
    />

    <!-- Hợp đồng mua -->
    <WorkspacePlaceholder
      v-else-if="activeTab === 'hopdongmua'"
      title="Hợp đồng mua"
      desc="Quản lý hợp đồng khung với nhà cung cấp: điều khoản, hạn mức, tiến độ nhận hàng & hóa đơn theo hợp đồng."
      wip="Đang phát triển"
      :ctas="[{ label: 'Sang Mua hàng hóa, dịch vụ', to: '' }]"
      @go="activeTab = 'muahang'"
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
      :ctas="[{ label: 'Sang Mua hàng hóa, dịch vụ', to: '' }]"
      @go="activeTab = 'muahang'"
    />

    <!-- Trả lại hàng mua -->
    <WorkspacePlaceholder
      v-else-if="activeTab === 'tralaimua'"
      title="Trả lại hàng mua"
      desc="Lập chứng từ trả lại hàng mua cho nhà cung cấp (debit note đảo Nợ 331/Có 152,156...), giảm công nợ phải trả."
      wip="Đang phát triển"
      :ctas="[{ label: 'Sang Mua hàng hóa, dịch vụ', to: '' }]"
      @go="activeTab = 'muahang'"
    />

    <!-- Giảm giá hàng mua -->
    <WorkspacePlaceholder
      v-else-if="activeTab === 'giamgiamua'"
      title="Giảm giá hàng mua"
      desc="Ghi nhận giảm giá/chiết khấu nhà cung cấp cho sau khi mua, điều chỉnh giá trị hàng & công nợ phải trả 331."
      wip="Đang phát triển"
      :ctas="[{ label: 'Sang Mua hàng hóa, dịch vụ', to: '' }]"
      @go="activeTab = 'muahang'"
    />

    <!-- Tiện ích: Đối trừ chứng từ -->
    <DebtToolsPage v-else-if="activeTab === 'ti_doitru'" key="dt-reconcile" embedded initial-tab="reconcile" />

    <!-- Tiện ích: Bù trừ công nợ -->
    <DebtToolsPage v-else-if="activeTab === 'ti_butru'" key="dt-offset" embedded initial-tab="offset" />

    <!-- fallback -->
    <div v-else style="padding:40px;text-align:center;color:var(--faint);font-size:13px">Chọn một tab.</div>
  </ModuleWorkspace>
</template>
