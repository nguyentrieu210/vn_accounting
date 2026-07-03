<template>
  <!-- 05 Tổng hợp — Khóa sổ và Kết chuyển. Thanh tab dựng lại 1:1 MISA qua ModuleWorkspace
       (thanh tab ngang + menu "Khác ▼" 2 cột Nghiệp vụ | Tiện ích). Phân hệ Tổng hợp KHÔNG có
       sơ đồ Quy trình/Biểu đồ (flowConfig không hỗ trợ 'tong-hop') → không thêm 2 tab đó. -->
  <ModuleWorkspace
    v-model="tab"
    :tabs="TABS"
    :menu="MENU"
    note=""
    @navigate="go"
  >
    <!-- Tab Khóa sổ — :key theo companyEpoch để reload khi đổi công ty trên topbar -->
    <ClosingTab v-if="tab === 'khoaso'" :key="'ks-' + companyEpoch" />

    <!-- Tab Kết chuyển -->
    <AllocationTab v-else-if="tab === 'ketchuyen'" :key="'kc-' + companyEpoch" />

    <!-- Tab Chứng từ nghiệp vụ khác (Journal Entry đa dòng Nợ/Có) -->
    <NvkTab v-else-if="tab === 'nvk'" :key="'nvk-' + companyEpoch" />

    <!-- Tiện ích: Đối trừ chứng từ -->
    <DebtToolsPage v-else-if="tab === 'ti_doitru'" key="dt-rec" embedded initial-tab="reconcile" />

    <!-- Tiện ích: Bù trừ công nợ -->
    <DebtToolsPage v-else-if="tab === 'ti_butru'" key="dt-off" embedded initial-tab="offset" />

    <!-- fallback -->
    <div v-else style="padding:40px;text-align:center;color:var(--faint);font-size:13px">Chọn một tab.</div>
  </ModuleWorkspace>
</template>

<script setup>
import { ref, onMounted, onUnmounted } from 'vue'
import { useRouter } from 'vue-router'
import ModuleWorkspace from './workspace/ModuleWorkspace.vue'
import ClosingTab from './gl/ClosingTab.vue'
import AllocationTab from './gl/AllocationTab.vue'
import NvkTab from './gl/NvkTab.vue'
import DebtToolsPage from './DebtToolsPage.vue'

const router = useRouter()

// ---------------- Thanh tab MISA + menu Khác ----------------
const TABS = [
  { key: 'khoaso', label: 'Khóa sổ' },
  { key: 'ketchuyen', label: 'Kết chuyển lãi lỗ' },
  { key: 'nvk', label: 'Chứng từ nghiệp vụ khác' }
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
const tab = ref('khoaso')

function go(to) {
  if (to) router.push(to)
}

// ---- Reload cả 2 tab khi đổi công ty ----
// Shell (AppTopbar.vue) phát CustomEvent 'toka:company' khi đổi công ty và ghi
// localStorage 'toka-company'. Nghe cả 'toka:company' (đổi trong cùng tab) lẫn
// 'storage' (đổi công ty từ tab trình duyệt khác) — bump epoch để remount 2 tab.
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
