<template>
  <!-- 05 Tổng hợp — workspace 1:1 MISA GL (/app/GL): thanh tab
       Quy trình | Chứng từ nghiệp vụ khác | Kết chuyển lãi lỗ | Lập báo cáo tài chính | Báo cáo
       + Khóa sổ giữ là TAB CUỐI (MISA đặt "Khóa sổ kỳ kế toán" trong flow Quy trình;
       giữ tab riêng để không mất truy cập 1 click). Menu Khác ▼ giữ Đối trừ / Bù trừ / Danh mục TK. -->
  <ModuleWorkspace
    v-model="tab"
    :tabs="TABS"
    :menu="MENU"
    note=""
    @navigate="go"
  >
    <!-- Quy trình — sơ đồ MISA GL (flowConfig 'tong-hop') -->
    <ProcessFlowPage v-if="tab === 'quytrinh'" module-prop="tong-hop" embedded />

    <!-- Chứng từ nghiệp vụ khác (Journal Entry đa dòng Nợ/Có) — :key theo companyEpoch để reload khi đổi công ty -->
    <NvkTab v-else-if="tab === 'nvk'" :key="'nvk-' + companyEpoch" />

    <!-- Kết chuyển lãi lỗ -->
    <AllocationTab v-else-if="tab === 'ketchuyen'" :key="'kc-' + companyEpoch" />

    <!-- Lập báo cáo tài chính — shortcut bộ BCTC (B01/B02/B03) sang Trung tâm báo cáo -->
    <WorkspacePlaceholder
      v-else-if="tab === 'lapbctc'"
      title="Lập báo cáo tài chính"
      desc="Bộ báo cáo tài chính theo Thông tư 200/2014/TT-BTC: Bảng cân đối kế toán (B01-DN), Báo cáo kết quả kinh doanh (B02-DN), Báo cáo lưu chuyển tiền tệ (B03-DN). Kết chuyển lãi lỗ và khóa sổ kỳ trước khi lập."
      :ctas="BCTC_CTAS"
      @go="go"
    />

    <!-- Báo cáo — shortcut sổ sách tổng hợp sang Trung tâm báo cáo -->
    <WorkspacePlaceholder
      v-else-if="tab === 'baocao'"
      title="Báo cáo tổng hợp"
      desc="Sổ sách kế toán tổng hợp: Sổ nhật ký chung, Sổ cái tài khoản, Bảng cân đối tài khoản, Sổ chi tiết tài khoản."
      :ctas="SOSACH_CTAS"
      @go="go"
    />

    <!-- Khóa sổ kỳ kế toán -->
    <ClosingTab v-else-if="tab === 'khoaso'" :key="'ks-' + companyEpoch" />

    <!-- Tiện ích: Đối trừ chứng từ -->
    <DebtToolsPage v-else-if="tab === 'ti_doitru'" key="dt-rec" embedded initial-tab="reconcile" />

    <!-- Tiện ích: Bù trừ công nợ -->
    <DebtToolsPage v-else-if="tab === 'ti_butru'" key="dt-off" embedded initial-tab="offset" />

    <!-- fallback -->
    <div v-else style="padding:40px;text-align:center;color:var(--faint);font-size:13px">Chọn một tab.</div>
  </ModuleWorkspace>
</template>

<script setup>
import { ref, watch, onMounted, onUnmounted } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import ModuleWorkspace from './workspace/ModuleWorkspace.vue'
import WorkspacePlaceholder from './workspace/WorkspacePlaceholder.vue'
import ProcessFlowPage from './ProcessFlowPage.vue'
import ClosingTab from './gl/ClosingTab.vue'
import AllocationTab from './gl/AllocationTab.vue'
import NvkTab from './gl/NvkTab.vue'
import DebtToolsPage from './DebtToolsPage.vue'

const route = useRoute()
const router = useRouter()

// ---------------- Thanh tab MISA + menu Khác ----------------
const TABS = [
  { key: 'quytrinh', label: 'Quy trình' },
  { key: 'nvk', label: 'Chứng từ nghiệp vụ khác' },
  { key: 'ketchuyen', label: 'Kết chuyển lãi lỗ' },
  { key: 'lapbctc', label: 'Lập báo cáo tài chính' },
  { key: 'baocao', label: 'Báo cáo' },
  { key: 'khoaso', label: 'Khóa sổ' }
]
const MENU = {
  nghiepvu: [
    { key: 'nv_baocao', label: 'Sổ sách & báo cáo', to: { path: '/bao-cao' } }
  ],
  tienich: [
    { key: 'ti_doitru', label: 'Đối trừ chứng từ' },
    { key: 'ti_butru', label: 'Bù trừ công nợ' },
    { key: 'ti_danhmuc', label: 'Danh mục tài khoản', to: '/danh-muc' }
  ]
}
const tab = ref('quytrinh')

// Shortcut BCTC (code THẬT trong reportCatalog.js) → /bao-cao?bcSel=<code>
const BCTC_CTAS = [
  { label: 'B01-DN — Bảng cân đối kế toán', to: { path: '/bao-cao', query: { bcSel: 'B01-DN' } } },
  { label: 'B02-DN — Báo cáo kết quả kinh doanh', to: { path: '/bao-cao', query: { bcSel: 'B02-DN' } } },
  { label: 'B03-DN — Báo cáo lưu chuyển tiền tệ', to: { path: '/bao-cao', query: { bcSel: 'B03-DN' } } },
  { label: 'Tất cả báo cáo', to: '/bao-cao' }
]
const SOSACH_CTAS = [
  { label: 'S03a-DN — Sổ nhật ký chung', to: { path: '/bao-cao', query: { bcSel: 'S03a-DN' } } },
  { label: 'S03b-DN — Sổ cái tài khoản', to: { path: '/bao-cao', query: { bcSel: 'S03b-DN' } } },
  { label: 'S06-DN — Bảng cân đối tài khoản', to: { path: '/bao-cao', query: { bcSel: 'S06-DN' } } },
  { label: 'S38-DN — Sổ chi tiết tài khoản', to: { path: '/bao-cao', query: { bcSel: 'S38-DN' } } },
  { label: 'Tất cả báo cáo', to: '/bao-cao' }
]

function go(to) {
  if (to) router.push(to)
}

// ---- Query ?glTab=<key>: node trong sơ đồ Quy trình (flowConfig 'tong-hop') trỏ
// /tong-hop?glTab=nvk|ketchuyen|khoaso → mở đúng tab. Watch để đổi tab cả khi đã ở /tong-hop.
const VALID_GL_TABS = ['quytrinh', 'nvk', 'ketchuyen', 'lapbctc', 'baocao', 'khoaso', 'ti_doitru', 'ti_butru']
function applyQueryTab() {
  const q = String(route.query.glTab || '')
  if (q && VALID_GL_TABS.includes(q)) tab.value = q
}
applyQueryTab()
watch(() => route.query.glTab, applyQueryTab)

// ---- Reload các tab nghiệp vụ khi đổi công ty ----
// Shell (AppTopbar.vue) phát CustomEvent 'toka:company' khi đổi công ty và ghi
// localStorage 'toka-company'. Nghe cả 'toka:company' (đổi trong cùng tab) lẫn
// 'storage' (đổi công ty từ tab trình duyệt khác) — bump epoch để remount tab.
const companyEpoch = ref(0)
function onCompanyChanged() {
  companyEpoch.value++
}
function onStorage(e) {
  if (e.key === 'toka-company') companyEpoch.value++
}
onMounted(() => {
  window.addEventListener('toka:company', onCompanyChanged)
  window.addEventListener('storage', onStorage)
})
onUnmounted(() => {
  window.removeEventListener('toka:company', onCompanyChanged)
  window.removeEventListener('storage', onStorage)
})
</script>
