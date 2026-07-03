<script setup>
// ReportCenterPage — 06 Trung tâm báo cáo (port design dòng 1237-1419)
// 4 tab: Tất cả / Đã lưu / Lịch gửi định kỳ / Trợ lý AI
// Yêu thích ⭐ lưu localStorage; viewer wire runReport thật cho 6 report
import { computed, onMounted, onUnmounted, ref, watch } from 'vue'
import { useRoute } from 'vue-router'
import { toast } from '../api.js'
import ReportListPanel from './reports/ReportListPanel.vue'
import ReportViewer from './reports/ReportViewer.vue'
import SavedTab from './reports/SavedTab.vue'
import ScheduleTab from './reports/ScheduleTab.vue'
import AiTab from './reports/AiTab.vue'
import { REPORT_GROUPS, findReport, norm } from './reports/reportCatalog.js'

const TABS = [
  { k: 'all', label: 'Tất cả' },
  { k: 'saved', label: 'Đã lưu' },
  { k: 'sched', label: 'Lịch gửi định kỳ' },
  { k: 'ai', label: 'Trợ lý AI' }
]
const tab = ref('all')
const q = ref('')
watch(q, () => { if (q.value) tab.value = 'all' }) // gõ tìm kiếm → nhảy về tab Tất cả (như design)

// ---- Yêu thích ⭐ (localStorage) ----
const FAV_KEY = 'toka-bc-favs'
function loadFavs() {
  try { return JSON.parse(localStorage.getItem(FAV_KEY) || '{}') } catch (e) { return {} }
}
const favs = ref(loadFavs())
function toggleFav(code) {
  const f = { ...favs.value }
  f[code] = !f[code]
  if (!f[code]) delete f[code]
  favs.value = f
  localStorage.setItem(FAV_KEY, JSON.stringify(f))
}

// ---- báo cáo đang chọn (mặc định: report thật đầu tiên) ----
const sel = ref('S06-DN')
const selReport = computed(() => findReport(sel.value) || findReport('S06-DN'))

// bộ lọc đã lưu chờ áp vào viewer (từ tab Đã lưu) + epoch để remount viewer
const pendingFilters = ref(null)
const viewerEpoch = ref(0)

function onSelect(item) {
  if (!item.report) {
    toast('Báo cáo ' + item.code + ' — ' + item.name + ' sắp có', 'info')
    return
  }
  pendingFilters.value = null
  sel.value = item.code
  viewerEpoch.value++
}
// mở từ tab Đã lưu: item = {code, name, filters} (null = CTA "Mở tab Tất cả")
function openSaved(item) {
  tab.value = 'all'
  if (!item) return
  const it = findReport(item.code)
  if (it && it.report) {
    pendingFilters.value = item.filters || null
    sel.value = item.code
    viewerEpoch.value++
  } else {
    toast('Báo cáo ' + item.code + ' — sắp có', 'info')
  }
}

// ---- nhóm hiển thị: khu Yêu thích ⭐ đứng đầu + lọc theo từ khóa ----
const groups = computed(() => {
  const nq = norm(q.value.trim())
  const favItems = []
  REPORT_GROUPS.forEach((g) => g.items.forEach((it) => { if (favs.value[it.code]) favItems.push(it) }))
  let gs = [{ name: 'Yêu thích', star: true, items: favItems }]
    .concat(REPORT_GROUPS.map((g) => ({ name: g.name, star: false, items: g.items })))
  if (nq) {
    gs = gs
      .map((g) => ({ ...g, items: g.items.filter((it) => norm(it.code + ' ' + it.name).indexOf(nq) >= 0) }))
      .filter((g) => g.items.length)
  }
  return gs
})
const noResult = computed(() => !!norm(q.value.trim()) && groups.value.length === 0)

// ---- Đổi công ty ở topbar → remount cả 4 tab để chạy lại theo công ty mới ----
// Shell (AppTopbar.vue) phát CustomEvent 'toka:company' + ghi localStorage 'toka-company'.
const pageEpoch = ref(0)
function onCompanyChanged() {
  pageEpoch.value++
  viewerEpoch.value++
}
function onStorage(e) {
  if (e.key === 'toka-company') onCompanyChanged()
}
const route = useRoute()
onMounted(() => {
  window.addEventListener('toka:company', onCompanyChanged)
  window.addEventListener('storage', onStorage)
  // Shortcut từ ProcessFlowPage / BankPage: /bao-cao?bcSel=<code> → chọn sẵn báo cáo đó
  const code = route.query.bcSel
  if (code) {
    const it = findReport(String(code))
    if (it && it.report) {
      tab.value = 'all'
      pendingFilters.value = null
      sel.value = it.code
      viewerEpoch.value++
    }
  }
})
onUnmounted(() => {
  window.removeEventListener('toka:company', onCompanyChanged)
  window.removeEventListener('storage', onStorage)
})
</script>

<template>
  <div style="height:100%;display:flex;flex-direction:column">
    <!-- thanh tab + tìm kiếm -->
    <div style="display:flex;align-items:center;gap:2px;padding:0 24px;border-bottom:1px solid var(--border);background:var(--surface);flex:none">
      <button
        v-for="t in TABS"
        :key="t.k"
        class="bc-tab"
        @click="tab = t.k"
        :style="{
          height: '42px', padding: '0 13px', border: 'none', background: 'transparent',
          borderBottom: '2px solid ' + (tab === t.k ? 'var(--primary)' : 'transparent'),
          color: tab === t.k ? 'var(--primary)' : 'var(--muted)',
          fontSize: '13px', fontWeight: tab === t.k ? 600 : 500, cursor: 'pointer'
        }"
      >{{ t.label }}</button>
      <div style="flex:1"></div>
      <div style="display:flex;align-items:center;gap:7px;height:30px;padding:0 10px;border:1px solid var(--border);border-radius:7px;background:var(--bg);width:260px;margin:0 0 0 12px">
        <svg viewBox="0 0 20 20" width="13" height="13" style="flex:none;color:var(--faint)" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round"><path d="M9 14.5a5.5 5.5 0 100-11 5.5 5.5 0 000 11zM13 13l4 4"></path></svg>
        <input v-model="q" placeholder="Tìm theo tên hoặc mã (S03b, B01-DN)…" style="flex:1;border:none;outline:none;background:transparent;color:var(--text);font-size:12.5px;font-family:inherit;min-width:0">
      </div>
    </div>

    <!-- tab Tất cả: danh sách trái + viewer phải -->
    <div v-if="tab === 'all'" style="flex:1;display:flex;min-height:0">
      <ReportListPanel
        :groups="groups"
        :selected="sel"
        :favs="favs"
        :q="q"
        :no-result="noResult"
        @select="onSelect"
        @star="toggleFav"
      />
      <ReportViewer v-if="selReport" :report="selReport" :initial-filters="pendingFilters" :key="selReport.code + ':' + viewerEpoch" />
    </div>

    <SavedTab v-if="tab === 'saved'" :key="'saved-' + pageEpoch" @open="openSaved" />
    <ScheduleTab v-if="tab === 'sched'" :key="'sched-' + pageEpoch" />
    <AiTab v-if="tab === 'ai'" :key="'ai-' + pageEpoch" />
  </div>
</template>

<style scoped>
/* style-hover từ design → class :hover */
.bc-tab:hover { color: var(--text) !important; }
</style>
