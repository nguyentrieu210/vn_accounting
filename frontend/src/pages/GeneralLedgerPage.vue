<template>
  <!-- 05 Tổng hợp — Khóa sổ và Kết chuyển. Port pixel-faithful từ design/project/Toka Kế Toán.dc.html (dòng 1058-1232) -->
  <div style="height:100%;display:flex;flex-direction:column">
    <div style="display:flex;align-items:center;gap:2px;padding:0 24px;border-bottom:1px solid var(--border);background:var(--surface);flex:none">
      <button
        v-for="t in tabs"
        :key="t.k"
        class="th-tab"
        :disabled="t.disabled"
        :title="t.disabled ? 'Chứng từ nghiệp vụ khác — chưa có trong giai đoạn này' : ''"
        :style="{
          borderBottom: '2px solid ' + (tab === t.k ? 'var(--primary)' : 'transparent'),
          color: t.disabled ? 'var(--faint)' : tab === t.k ? 'var(--primary)' : 'var(--muted)',
          fontWeight: tab === t.k ? 600 : 500,
          cursor: t.disabled ? 'not-allowed' : 'pointer'
        }"
        style="height:42px;padding:0 13px;border:none;background:transparent;font-size:13px"
        @click="pick(t)"
      >{{ t.label }}<span v-if="t.disabled" style="font-size:10px;color:var(--faint);border:1px solid var(--border);border-radius:99px;padding:1px 6px;margin-left:6px">sắp có</span></button>
      <div style="flex:1"></div>
      <span style="font-size:11.5px;color:var(--faint)">Tổng hợp · Sổ cái và bút toán cuối kỳ</span>
    </div>

    <!-- Tab Khóa sổ — :key theo companyEpoch để reload khi đổi công ty trên topbar -->
    <ClosingTab v-if="tab === 'khoaso'" :key="'ks-' + companyEpoch" />

    <!-- Tab Kết chuyển -->
    <AllocationTab v-if="tab === 'ketchuyen'" :key="'kc-' + companyEpoch" />

    <!-- Tab Chứng từ nghiệp vụ khác (Journal Entry đa dòng Nợ/Có) -->
    <NvkTab v-if="tab === 'nvk'" :key="'nvk-' + companyEpoch" />
  </div>
</template>

<script setup>
import { ref, onMounted, onUnmounted } from 'vue'
import ClosingTab from './gl/ClosingTab.vue'
import AllocationTab from './gl/AllocationTab.vue'
import NvkTab from './gl/NvkTab.vue'

const tabs = [
  { k: 'khoaso', label: 'Khóa sổ' },
  { k: 'ketchuyen', label: 'Kết chuyển lãi lỗ' },
  { k: 'nvk', label: 'Chứng từ nghiệp vụ khác' }
]
const tab = ref('khoaso')

function pick(t) {
  if (t.disabled) return
  tab.value = t.k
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

<style scoped>
.th-tab:not(:disabled):hover { color: var(--text) !important; }
</style>
