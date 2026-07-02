<script setup>
// DashboardPage — 01 Dashboard Tổng quan, port pixel-faithful từ design (dòng 153-304)
// TOÀN BỘ số liệu wire THẬT qua vn_accounting.api.dashboard.* — không còn dữ liệu design.
// Mỗi widget có 3 state: loading (skeleton) / empty (empty-state + CTA) / error (thử lại).
import { computed, onMounted, reactive, ref } from 'vue'
import { useRouter } from 'vue-router'
import { callMethod, getList, toast } from '../api.js'
import { fmt, viShort, spark, isoDate, fmtDate } from '../lib/format.js'
import { buildChart, buildDonut, AGING_COLORS, COST_COLOR } from './dashboard/dashGeometry.js'
import DashKpiCard from './dashboard/DashKpiCard.vue'
import DashChart from './dashboard/DashChart.vue'
import DashAgingCard from './dashboard/DashAgingCard.vue'
import DashDonutCard from './dashboard/DashDonutCard.vue'
import DashAiPanel from './dashboard/DashAiPanel.vue'
import DashChecklist from './dashboard/DashChecklist.vue'

const router = useRouter()

function nowHHMM() {
  const d = new Date()
  return String(d.getHours()).padStart(2, '0') + ':' + String(d.getMinutes()).padStart(2, '0')
}

// ---------------- Bộ chọn kỳ toàn cục — default 'Tháng này' đúng state design (dòng 2702) ----------------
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

// ---------------- State từng widget: loading / error / data ----------------
function section() {
  return reactive({ loading: true, error: false, data: null })
}
const sKpi = section()
const sSeries = section()
const sBreak = section()
const sAgeAR = section()
const sAgeAP = section()
const sAi = section()
const sCheck = section()

const company = ref('')
const subtitle = ref('')
const companyLoading = ref(true)
const companyError = ref(false)

async function run(s, fn) {
  s.loading = true
  s.error = false
  try {
    s.data = await fn()
  } catch (e) {
    s.data = null
    s.error = true
  }
  s.loading = false
}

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

async function refreshData() {
  if (!(await ensureCompany())) return
  const c = company.value
  const { from, to } = periodRange()
  await Promise.all([
    run(sKpi, () => callMethod('vn_accounting.api.dashboard.get_kpis', { company: c, from_date: from, to_date: to })),
    run(sSeries, () => callMethod('vn_accounting.api.dashboard.get_revenue_expense_series', { company: c, months: 12 })),
    run(sBreak, () => callMethod('vn_accounting.api.dashboard.get_expense_revenue_breakdown', { company: c, from_date: from, to_date: to })),
    run(sAgeAR, () => callMethod('vn_accounting.api.dashboard.get_aging', { company: c, party_type: 'Customer' })),
    run(sAgeAP, () => callMethod('vn_accounting.api.dashboard.get_aging', { company: c, party_type: 'Supplier' })),
    run(sAi, () => callMethod('vn_accounting.api.dashboard.get_insights', { company: c, from_date: from, to_date: to })),
    run(sCheck, () => callMethod('vn_accounting.api.dashboard.get_setup_checklist', { company: c }))
  ])
  asOf.value = nowHHMM()
}

function pickPeriod(p) {
  period.value = p
  if (p !== 'Tùy chọn') refreshData()
  // 'Tùy chọn' mở 2 ô ngày — bấm Áp dụng mới tải lại
}

function applyCustomRange() {
  if (!customFrom.value || !customTo.value) return
  if (customFrom.value > customTo.value) {
    toast('Từ ngày phải nhỏ hơn hoặc bằng Đến ngày', 'warning')
    return
  }
  refreshData()
}

function onRefresh() {
  refreshData().then(() => {
    const anyError =
      companyError.value || [sKpi, sSeries, sBreak, sAgeAR, sAgeAP, sAi, sCheck].some((s) => s.error)
    if (!anyError) toast('Đã làm mới số liệu lúc ' + asOf.value, 'success')
  })
}

function onAiDeep() {
  router.push('/bao-cao')
}

onMounted(refreshData)

// ---------------- 4 KPI card ----------------
const KPI_DEFS = [
  { key: 'cash', label: 'Tổng tiền (mặt + gửi)', sCl: 'var(--primary)', invert: false },
  { key: 'receivable', label: 'Phải thu khách hàng', sCl: 'var(--warning)', invert: false },
  { key: 'payable', label: 'Phải trả nhà cung cấp', sCl: 'var(--muted)', invert: true },
  { key: 'inventory', label: 'Giá trị tồn kho', sCl: 'var(--success)', invert: false }
]

function deltaTxt(d) {
  if (d === null || d === undefined) return '—'
  const sign = d > 0 ? '+' : d < 0 ? '−' : ''
  return sign + Math.abs(d).toFixed(1).replace('.', ',') + '%'
}

const kpis = computed(() => {
  const d = sKpi.data
  if (!d) return []
  const meta = d.meta || {}
  const notes = {
    cash: meta.cash_note || '',
    receivable: (meta.customers_owing || 0) + ' khách hàng còn nợ',
    payable: (meta.suppliers_owing || 0) + ' nhà cung cấp',
    inventory: (meta.item_count || 0) + ' mặt hàng · ' + (meta.warehouse_count || 0) + ' kho'
  }
  return KPI_DEFS.map((def) => {
    const b = d[def.key] || {}
    const sp = spark(b.spark || [], 88, 30)
    const dp = b.delta_pct
    const neutral = dp === null || dp === undefined || dp === 0
    const good = def.invert ? dp < 0 : dp > 0
    return {
      label: def.label,
      value: fmt(b.value || 0),
      note: notes[def.key],
      sCl: def.sCl,
      pts: sp.pts,
      dx: sp.dx,
      dy: sp.dy,
      dTxt: deltaTxt(dp),
      dCl: neutral ? 'var(--muted)' : good ? 'var(--success)' : 'var(--danger)',
      dBg: neutral ? 'var(--gray-soft)' : good ? 'var(--success-soft)' : 'var(--danger-soft)'
    }
  })
})

// ---------------- Chart 12 tháng ----------------
const chart = computed(() => (sSeries.data ? buildChart(sSeries.data) : null))
const chartSub = computed(() => {
  if (!chart.value) return ''
  const u = chart.value.unitLabel
  return '12 tháng gần nhất · đơn vị: ' + (u === 'tỷ' ? 'tỷ đồng' : u === 'tr' ? 'triệu đồng' : 'nghìn đồng')
})

// ---------------- 2 donut ----------------
const donuts = computed(() => {
  const d = sBreak.data
  if (!d) return []
  return [
    { title: 'Doanh thu theo khoản mục', geom: buildDonut('Doanh thu theo khoản mục', periodSub.value, d.revenue) },
    { title: 'Chi phí theo khoản mục', geom: buildDonut('Chi phí theo khoản mục', periodSub.value, d.expense) }
  ]
})

// ---------------- Aging nợ ----------------
function mapAging(title, data) {
  if (!data) return null
  const total = data.total || 0
  return {
    title,
    total: fmt(total),
    isEmpty: !(total > 0),
    segs: (data.buckets || []).map((b, i) => ({
      label: b.label,
      val: viShort(b.value || 0),
      pct: (b.pct || 0) + '%',
      w: b.pct || 0,
      cl: AGING_COLORS[i % AGING_COLORS.length]
    }))
  }
}
const agings = computed(() =>
  [
    { s: sAgeAR, title: 'Nợ phải thu theo tuổi nợ' },
    { s: sAgeAP, title: 'Nợ phải trả theo tuổi nợ' }
  ].map(({ s, title }) => ({ title, loading: s.loading, error: s.error, ag: mapAging(title, s.data) }))
)

// ---------------- Panel Trợ lý AI ----------------
const AI_STYLE = [
  { cl: 'var(--primary)', br: '1px solid var(--border)' },
  { cl: 'var(--warning)', br: '1px solid var(--border)' },
  { cl: 'var(--success)', br: 'none' }
]
const aiItems = computed(() =>
  (sAi.data || []).map((it, i) => ({ t: it.title, txt: it.text, ...AI_STYLE[i % AI_STYLE.length] }))
)
</script>

<template>
  <div style="padding:20px 24px 32px;max-width:1440px;margin:0 auto">
    <div style="display:flex;align-items:center;gap:14px;margin-bottom:18px;flex-wrap:wrap">
      <div style="flex:1;min-width:220px">
        <h1 style="margin:0;font-size:20px;font-weight:600;letter-spacing:-.02em">Tổng quan</h1>
        <div style="font-size:12.5px;color:var(--faint);margin-top:2px">{{ subtitle || ' ' }}</div>
      </div>
      <div style="display:flex;background:var(--surface);border:1px solid var(--border);border-radius:8px;padding:3px;gap:2px">
        <button
          v-for="p in PERIODS"
          :key="p"
          style="height:26px;padding:0 12px;border:none;border-radius:6px;font-size:12.5px;cursor:pointer;box-shadow:none;white-space:nowrap;font-family:inherit"
          :style="{
            background: period === p ? 'var(--primary-soft)' : 'transparent',
            color: period === p ? 'var(--primary)' : 'var(--muted)',
            fontWeight: period === p ? 600 : 500
          }"
          @click="pickPeriod(p)"
        >{{ p }}</button>
      </div>
      <div v-if="period === 'Tùy chọn'" style="display:flex;align-items:center;gap:6px">
        <input v-model="customFrom" type="date" class="dash-date">
        <span style="font-size:12px;color:var(--faint)">→</span>
        <input v-model="customTo" type="date" class="dash-date">
        <button class="dash-apply" @click="applyCustomRange">Áp dụng</button>
      </div>
      <button class="dash-refresh" title="Làm mới số liệu" @click="onRefresh">
        <span>Số liệu tính đến <b style="font-weight:600;color:var(--text)">{{ asOf }}</b></span>
        <svg viewBox="0 0 20 20" width="13" height="13" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"><path d="M16 10a6 6 0 11-1.8-4.3M16 2.5V6h-3.5"></path></svg>
      </button>
    </div>

    <!-- Lỗi tải Company: chặn toàn trang, có nút thử lại -->
    <div v-if="companyError" class="dash-err" style="padding:40px 20px">
      <div style="font-size:14px;font-weight:600">Không tải được dữ liệu công ty</div>
      <div style="font-size:12.5px;color:var(--muted);margin-top:6px">Kiểm tra kết nối / đăng nhập rồi thử lại.</div>
      <button class="dash-retry" @click="refreshData">Thử lại</button>
    </div>

    <template v-else>
      <!-- 4 KPI -->
      <div style="display:grid;grid-template-columns:repeat(auto-fit,minmax(225px,1fr));gap:14px">
        <template v-if="sKpi.loading || companyLoading">
          <div v-for="i in 4" :key="'kpi-skel-' + i" class="dash-skel" style="height:108px;border-radius:10px"></div>
        </template>
        <div v-else-if="sKpi.error" class="dash-err" style="grid-column:1/-1">
          <span style="font-size:12.5px;color:var(--muted)">Không tải được số liệu KPI.</span>
          <button class="dash-retry" @click="refreshData">Thử lại</button>
        </div>
        <template v-else>
          <DashKpiCard v-for="k in kpis" :key="k.label" :k="k" />
        </template>
      </div>

      <!-- Chart + aging -->
      <div style="display:grid;grid-template-columns:minmax(0,2fr) minmax(290px,1fr);gap:14px;margin-top:14px">
        <div v-if="sSeries.loading" class="dash-skel" style="min-height:290px;border-radius:10px"></div>
        <div v-else-if="sSeries.error" class="dash-err" style="min-height:290px">
          <span style="font-size:12.5px;color:var(--muted)">Không tải được biểu đồ doanh thu — chi phí.</span>
          <button class="dash-retry" @click="refreshData">Thử lại</button>
        </div>
        <div v-else-if="!chart" style="background:var(--surface);border:1px solid var(--border);border-radius:10px;padding:16px 18px;box-shadow:var(--shadow);display:flex;flex-direction:column">
          <div style="font-size:14px;font-weight:600">Doanh thu — Chi phí — Lợi nhuận</div>
          <div style="flex:1;display:grid;place-items:center;padding:28px 0">
            <div style="text-align:center;max-width:340px">
              <div style="width:44px;height:44px;border-radius:12px;background:var(--surface2);display:grid;place-items:center;margin:0 auto 12px;color:var(--faint)">
                <svg viewBox="0 0 20 20" width="20" height="20" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round"><path d="M4.5 16.5v-6M9.5 16.5v-12M14.5 16.5v-8.5M2.5 18.2h15"></path></svg>
              </div>
              <div style="font-size:13.5px;font-weight:600">Chưa có phát sinh doanh thu, chi phí</div>
              <div style="font-size:12.5px;color:var(--muted);line-height:1.6;margin-top:5px">Biểu đồ 12 tháng sẽ hiển thị ngay khi có chứng từ được ghi sổ.</div>
              <div style="display:flex;gap:8px;justify-content:center;margin-top:14px">
                <button class="dash-cta" @click="router.push('/ban-hang')">Nhập chứng từ bán hàng</button>
                <button class="dash-ghost" @click="router.push('/nhap-excel')">Nhập từ Excel</button>
              </div>
            </div>
          </div>
        </div>
        <DashChart v-else :chart="chart" :sub="chartSub" :cost-color="COST_COLOR" :as-of="asOf" />

        <div style="display:flex;flex-direction:column;gap:14px">
          <template v-for="row in agings" :key="row.title">
            <div v-if="row.loading" class="dash-skel" style="flex:1;min-height:130px;border-radius:10px"></div>
            <div v-else-if="row.error" class="dash-err" style="flex:1">
              <span style="font-size:12.5px;color:var(--muted)">Không tải được {{ row.title.toLowerCase() }}.</span>
              <button class="dash-retry" @click="refreshData">Thử lại</button>
            </div>
            <DashAgingCard v-else-if="row.ag" :ag="row.ag" :as-of="asOf" />
          </template>
        </div>
      </div>

      <!-- 2 donut -->
      <div style="display:grid;grid-template-columns:1fr 1fr;gap:14px;margin-top:14px">
        <template v-if="sBreak.loading">
          <div v-for="i in 2" :key="'dn-skel-' + i" class="dash-skel" style="min-height:170px;border-radius:10px"></div>
        </template>
        <div v-else-if="sBreak.error" class="dash-err" style="grid-column:1/-1">
          <span style="font-size:12.5px;color:var(--muted)">Không tải được cơ cấu doanh thu / chi phí theo khoản mục.</span>
          <button class="dash-retry" @click="refreshData">Thử lại</button>
        </div>
        <template v-else>
          <template v-for="dn in donuts" :key="dn.title">
            <DashDonutCard v-if="dn.geom" :dn="dn.geom" :as-of="asOf" />
            <div v-else style="background:var(--surface);border:1px solid var(--border);border-radius:10px;padding:15px 18px;box-shadow:var(--shadow)">
              <div style="display:flex;align-items:baseline;justify-content:space-between">
                <span style="font-size:13.5px;font-weight:600">{{ dn.title }}</span>
                <span style="font-size:11px;color:var(--faint)">Số liệu tính đến {{ asOf }} ↻</span>
              </div>
              <div style="display:grid;place-items:center;min-height:128px">
                <div style="text-align:center">
                  <div style="font-size:12.5px;color:var(--muted)">Chưa có phát sinh trong kỳ ({{ periodSub }})</div>
                  <button class="dash-ghost" style="margin-top:10px" @click="router.push(dn.title.indexOf('Doanh thu') === 0 ? '/ban-hang' : '/mua-hang')">Nhập chứng từ</button>
                </div>
              </div>
            </div>
          </template>
        </template>
      </div>

      <!-- Panel Trợ lý AI -->
      <div v-if="sAi.loading" class="dash-skel" style="margin-top:14px;min-height:120px;border-radius:11px"></div>
      <div v-else-if="sAi.error" class="dash-err" style="margin-top:14px">
        <span style="font-size:12.5px;color:var(--muted)">Không tải được nhận định Trợ lý AI.</span>
        <button class="dash-retry" @click="refreshData">Thử lại</button>
      </div>
      <DashAiPanel v-else-if="aiItems.length" :items="aiItems" :as-of="asOf" @deep="onAiDeep" />

      <DashChecklist :data="sCheck.data" />
    </template>
  </div>
</template>

<style scoped>
.dash-refresh{display:flex;align-items:center;gap:7px;height:32px;padding:0 11px;border:1px solid var(--border);border-radius:7px;background:var(--surface);color:var(--muted);font-size:12px;cursor:pointer;white-space:nowrap;font-family:inherit}
.dash-refresh:hover{color:var(--text);border-color:var(--border2)}
.dash-date{height:30px;padding:0 8px;border:1px solid var(--border);border-radius:7px;background:var(--surface);color:var(--text);font-size:12px;font-family:inherit}
.dash-apply{height:30px;padding:0 11px;border:none;border-radius:7px;background:var(--primary);color:#fff;font-size:12px;font-weight:600;cursor:pointer;font-family:inherit}
.dash-apply:hover{background:var(--primary-h)}
.dash-skel{background:var(--surface);border:1px solid var(--border);position:relative;overflow:hidden}
.dash-skel::after{content:'';position:absolute;inset:0;background:linear-gradient(90deg,transparent,var(--surface2),transparent);animation:dashShimmer 1.2s infinite}
@keyframes dashShimmer{from{transform:translateX(-100%)}to{transform:translateX(100%)}}
.dash-err{display:flex;flex-direction:column;align-items:center;justify-content:center;gap:4px;background:var(--surface);border:1px dashed var(--border2);border-radius:10px;padding:22px 18px;text-align:center}
.dash-retry{margin-top:8px;height:28px;padding:0 14px;border:1px solid var(--border);border-radius:7px;background:var(--surface);color:var(--text);font-size:12px;font-weight:500;cursor:pointer;font-family:inherit}
.dash-retry:hover{border-color:var(--border2)}
.dash-cta{height:30px;padding:0 13px;border:none;border-radius:7px;background:var(--primary);color:#fff;font-size:12.5px;font-weight:600;cursor:pointer;font-family:inherit}
.dash-cta:hover{background:var(--primary-h)}
.dash-ghost{height:30px;padding:0 12px;border:1px solid var(--border);border-radius:7px;background:var(--surface);color:var(--text);font-size:12.5px;font-weight:500;cursor:pointer;font-family:inherit}
.dash-ghost:hover{border-color:var(--border2)}
</style>
