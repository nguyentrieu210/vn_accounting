<script setup>
// ModuleChartsPage — /bieu-do — nhân bản màn "Biểu đồ" MISA: chọn phân hệ qua tab
// (Bán hàng / Mua hàng / Kho / Công nợ) → dashboard analytics riêng, SỐ THẬT.
// Số liệu wire qua vn_accounting.api.module_charts.* (server-side get_all/SQL).
// Chart vẽ SVG/div thuần theo khuôn DashboardPage — KHÔNG thư viện ngoài.
import { computed, onMounted, reactive, ref, watch } from 'vue'
import { callMethod, getList } from '../api.js'
import { fmt, isoDate, fmtDate } from '../lib/format.js'
import { buildBars, buildDonut, buildAging } from './charts/chartGeometry.js'
import ChartBarCard from './charts/ChartBarCard.vue'
import ChartDonutCard from './charts/ChartDonutCard.vue'
import ChartAgingCard from './charts/ChartAgingCard.vue'

// Nhúng được: khi là tab "Biểu đồ" trong ModuleWorkspace → lockModule='sales'|'purchase'|...
// khóa 1 phân hệ + ẩn tab chọn phân hệ + ẩn tiêu đề trang (embedded). Chạy /bieu-do độc lập
// thì hiện đủ 4 tab như cũ.
const props = defineProps({
  lockModule: { type: String, default: '' },
  embedded: { type: Boolean, default: false }
})

function nowHHMM() {
  const d = new Date()
  return String(d.getHours()).padStart(2, '0') + ':' + String(d.getMinutes()).padStart(2, '0')
}

// ---------------- 4 phân hệ (tab) — mỗi tab 1 endpoint ----------------
const TABS = [
  { key: 'sales', label: 'Bán hàng', method: 'vn_accounting.api.module_charts.sales_charts' },
  { key: 'purchase', label: 'Mua hàng', method: 'vn_accounting.api.module_charts.purchase_charts' },
  { key: 'inventory', label: 'Kho', method: 'vn_accounting.api.module_charts.inventory_charts' },
  { key: 'debt', label: 'Công nợ', method: 'vn_accounting.api.module_charts.debt_charts' }
]
const activeTab = ref(props.lockModule || 'sales')

// ---------------- Bộ chọn kỳ (giống DashboardPage) ----------------
const PERIODS = ['Tháng này', 'Quý này', 'Năm nay', 'Tùy chọn']
const period = ref('Tháng này')
const asOf = ref(nowHHMM())

const _now = new Date()
const customFrom = ref(isoDate(new Date(_now.getFullYear(), _now.getMonth(), 1)))
const customTo = ref(isoDate(_now))

function periodRange() {
  const now = new Date()
  if (period.value === 'Quý này') {
    const q = Math.floor(now.getMonth() / 3) * 3
    return { from: isoDate(new Date(now.getFullYear(), q, 1)), to: isoDate(now) }
  }
  if (period.value === 'Năm nay') {
    return { from: isoDate(new Date(now.getFullYear(), 0, 1)), to: isoDate(now) }
  }
  if (period.value === 'Tùy chọn') {
    return { from: customFrom.value, to: customTo.value }
  }
  return { from: isoDate(new Date(now.getFullYear(), now.getMonth(), 1)), to: isoDate(now) }
}

const periodSub = computed(() => {
  if (period.value === 'Tùy chọn') {
    const { from, to } = periodRange()
    return fmtDate(from) + ' – ' + fmtDate(to)
  }
  return period.value.toLowerCase()
})

// ---------------- State tải ----------------
const company = ref('')
const subtitle = ref('')
const companyLoading = ref(true)
const companyError = ref(false)

const s = reactive({ loading: true, error: false, data: null })

async function ensureCompany() {
  if (company.value) return true
  companyLoading.value = true
  companyError.value = false
  try {
    const rows = await getList('Company', {}, ['name', 'company_name'], 1)
    if (!rows || !rows.length) throw new Error('Chưa có Company')
    company.value = rows[0].name
    subtitle.value = (rows[0].company_name || rows[0].name) + ' · Dữ liệu năm ' + new Date().getFullYear()
  } catch (e) {
    companyError.value = true
  }
  companyLoading.value = false
  return !companyError.value
}

async function loadTab() {
  if (!(await ensureCompany())) return
  const tab = TABS.find((t) => t.key === activeTab.value)
  const { from, to } = periodRange()
  s.loading = true
  s.error = false
  try {
    s.data = await callMethod(tab.method, { company: company.value, from_date: from, to_date: to })
  } catch (e) {
    s.data = null
    s.error = true
  }
  s.loading = false
  asOf.value = nowHHMM()
}

function pickTab(k) {
  if (k === activeTab.value) return
  activeTab.value = k
}

function pickPeriod(p) {
  period.value = p
  if (p !== 'Tùy chọn') loadTab()
}

function applyCustomRange() {
  if (!customFrom.value || !customTo.value) return
  if (customFrom.value > customTo.value) return
  loadTab()
}

// Đổi tab → tải lại (kỳ giữ nguyên)
watch(activeTab, loadTab)

onMounted(loadTab)

// ---------------- KPI cards ----------------
const kpis = computed(() => {
  const d = s.data
  if (!d || !Array.isArray(d.kpis)) return []
  return d.kpis.map((k) => ({ label: k.label, value: fmt(k.value || 0) }))
})

// ---------------- Series → geometry theo type ----------------
// Danh sách "card" render cho tab hiện tại (đọc series theo thứ tự API trả về)
const cards = computed(() => {
  const d = s.data
  if (!d || !Array.isArray(d.series)) return []
  return d.series.map((ser) => {
    if (ser.type === 'donut') {
      return { kind: 'donut', title: ser.title, dn: buildDonut(ser.rows) }
    }
    if (ser.type === 'aging') {
      return { kind: 'aging', title: ser.title, ag: buildAging(ser.rows) }
    }
    return { kind: 'bar', title: ser.title, bars: buildBars(ser.rows) }
  })
})

// Số card → grid cột (2 hoặc 3 tùy phân hệ) để layout cân
const gridCols = computed(() => (cards.value.length >= 3 ? 'repeat(auto-fit,minmax(300px,1fr))' : '1fr 1fr'))
</script>

<template>
  <div :style="{ padding: embedded ? '16px 24px 28px' : '20px 24px 32px', maxWidth: embedded ? 'none' : '1440px', margin: embedded ? '0' : '0 auto' }">
    <!-- Header + bộ chọn kỳ -->
    <div style="display:flex;align-items:center;gap:14px;margin-bottom:16px;flex-wrap:wrap">
      <div v-if="!embedded" style="flex:1;min-width:220px">
        <h1 style="margin:0;font-size:20px;font-weight:600;letter-spacing:-.02em">Biểu đồ</h1>
        <div style="font-size:12.5px;color:var(--faint);margin-top:2px">{{ subtitle || ' ' }}</div>
      </div>
      <div v-else style="flex:1"></div>
      <div style="display:flex;background:var(--surface);border:1px solid var(--border);border-radius:8px;padding:3px;gap:2px">
        <button
          v-for="p in PERIODS"
          :key="p"
          style="height:26px;padding:0 12px;border:none;border-radius:6px;font-size:12.5px;cursor:pointer;white-space:nowrap;font-family:inherit"
          :style="{
            background: period === p ? 'var(--primary-soft)' : 'transparent',
            color: period === p ? 'var(--primary)' : 'var(--muted)',
            fontWeight: period === p ? 600 : 500
          }"
          @click="pickPeriod(p)"
        >{{ p }}</button>
      </div>
      <div v-if="period === 'Tùy chọn'" style="display:flex;align-items:center;gap:6px">
        <input v-model="customFrom" type="date" class="mc-date">
        <span style="font-size:12px;color:var(--faint)">→</span>
        <input v-model="customTo" type="date" class="mc-date">
        <button class="mc-apply" @click="applyCustomRange">Áp dụng</button>
      </div>
    </div>

    <!-- Tab phân hệ (ẩn khi khóa 1 phân hệ trong workspace) -->
    <div v-if="!lockModule" style="display:flex;gap:4px;border-bottom:1px solid var(--border);margin-bottom:16px;flex-wrap:wrap">
      <button
        v-for="t in TABS"
        :key="t.key"
        class="mc-tab"
        :style="{
          color: activeTab === t.key ? 'var(--primary)' : 'var(--muted)',
          fontWeight: activeTab === t.key ? 600 : 500,
          borderBottomColor: activeTab === t.key ? 'var(--primary)' : 'transparent'
        }"
        @click="pickTab(t.key)"
      >{{ t.label }}</button>
      <div style="flex:1"></div>
      <span style="align-self:center;font-size:11.5px;color:var(--faint)">Số liệu tính đến {{ asOf }} · {{ periodSub }}</span>
    </div>

    <!-- Lỗi tải Company -->
    <div v-if="companyError" class="mc-err" style="padding:40px 20px">
      <div style="font-size:14px;font-weight:600">Không tải được dữ liệu công ty</div>
      <div style="font-size:12.5px;color:var(--muted);margin-top:6px">Kiểm tra kết nối / đăng nhập rồi thử lại.</div>
      <button class="mc-retry" @click="loadTab">Thử lại</button>
    </div>

    <template v-else>
      <!-- KPI cards -->
      <div style="display:grid;grid-template-columns:repeat(auto-fit,minmax(210px,1fr));gap:14px">
        <template v-if="s.loading || companyLoading">
          <div v-for="i in 4" :key="'k-skel-' + i" class="mc-skel" style="height:82px;border-radius:10px"></div>
        </template>
        <div v-else-if="s.error" class="mc-err" style="grid-column:1/-1">
          <span style="font-size:12.5px;color:var(--muted)">Không tải được số liệu phân hệ.</span>
          <button class="mc-retry" @click="loadTab">Thử lại</button>
        </div>
        <template v-else-if="kpis.length">
          <div
            v-for="k in kpis"
            :key="k.label"
            style="background:var(--surface);border:1px solid var(--border);border-radius:10px;padding:14px 16px;box-shadow:var(--shadow)"
          >
            <div style="font-size:12px;color:var(--muted);margin-bottom:6px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap">{{ k.label }}</div>
            <div style="font-size:19px;font-weight:600;letter-spacing:-.02em;font-variant-numeric:tabular-nums">{{ k.value }}</div>
          </div>
        </template>
        <div v-else class="mc-err" style="grid-column:1/-1">
          <span style="font-size:12.5px;color:var(--muted)">Chưa có số liệu trong kỳ ({{ periodSub }}).</span>
        </div>
      </div>

      <!-- Charts theo tab -->
      <div style="display:grid;gap:14px;margin-top:14px" :style="{ gridTemplateColumns: gridCols }">
        <template v-if="s.loading">
          <div v-for="i in 2" :key="'c-skel-' + i" class="mc-skel" style="min-height:200px;border-radius:10px"></div>
        </template>
        <template v-else-if="!s.error">
          <template v-for="(c, i) in cards" :key="c.title + '-' + i">
            <ChartDonutCard v-if="c.kind === 'donut'" :title="c.title" :dn="c.dn" :as-of="asOf" />
            <ChartAgingCard v-else-if="c.kind === 'aging'" :title="c.title" :ag="c.ag" :as-of="asOf" />
            <ChartBarCard v-else :title="c.title" :bars="c.bars" :as-of="asOf" />
          </template>
        </template>
      </div>
    </template>
  </div>
</template>

<style scoped>
.mc-tab {
  height: 36px;
  padding: 0 14px;
  border: none;
  border-bottom: 2px solid transparent;
  background: transparent;
  font-size: 13px;
  cursor: pointer;
  font-family: inherit;
}
.mc-tab:hover {
  color: var(--text);
}
.mc-date {
  height: 30px;
  padding: 0 8px;
  border: 1px solid var(--border);
  border-radius: 7px;
  background: var(--surface);
  color: var(--text);
  font-size: 12px;
  font-family: inherit;
}
.mc-apply {
  height: 30px;
  padding: 0 11px;
  border: none;
  border-radius: 7px;
  background: var(--primary);
  color: #fff;
  font-size: 12px;
  font-weight: 600;
  cursor: pointer;
  font-family: inherit;
}
.mc-apply:hover {
  background: var(--primary-h);
}
.mc-skel {
  background: var(--surface);
  border: 1px solid var(--border);
  position: relative;
  overflow: hidden;
}
.mc-skel::after {
  content: '';
  position: absolute;
  inset: 0;
  background: linear-gradient(90deg, transparent, var(--surface2), transparent);
  animation: mcShimmer 1.2s infinite;
}
@keyframes mcShimmer {
  from {
    transform: translateX(-100%);
  }
  to {
    transform: translateX(100%);
  }
}
.mc-err {
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  gap: 4px;
  background: var(--surface);
  border: 1px dashed var(--border2);
  border-radius: 10px;
  padding: 22px 18px;
  text-align: center;
}
.mc-retry {
  margin-top: 8px;
  height: 28px;
  padding: 0 14px;
  border: 1px solid var(--border);
  border-radius: 7px;
  background: var(--surface);
  color: var(--text);
  font-size: 12px;
  font-weight: 500;
  cursor: pointer;
  font-family: inherit;
}
.mc-retry:hover {
  border-color: var(--border2);
}
</style>
