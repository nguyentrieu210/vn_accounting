<script setup>
// AnalysisPage — màn "Phân tích tài chính" (/module/phan-tich-tai-chinh)
// Nguồn số liệu THẬT: Script Report 'Cac Chi So Tai Chinh' (báo cáo C13 — bảng chỉ số
// tài chính cơ bản) chạy qua frappe.desk.query_report.run như ReportViewer.
// Report trả rows dạng dict {indicator, uom, prev, cur, delta, benchmark} + dòng nhóm
// {indicator, bold:1} → parse thành nhóm (Cơ cấu tài chính / Thanh toán / Sinh lời),
// hiển thị card chỉ số chính + bảng chi tiết, badge màu theo ngưỡng an toàn CSTC.
import { computed, onMounted, reactive, ref } from 'vue'
import { useRouter } from 'vue-router'
import { getList, runReport } from '../api.js'
import { resolveCompany } from './gl/glUtil.js'

const router = useRouter()

const REPORT_NAME = 'Cac Chi So Tai Chinh'

// ---------- utils ngày tháng ----------
function pad(n) {
  return String(n).padStart(2, '0')
}
function iso(d) {
  return d.getFullYear() + '-' + pad(d.getMonth() + 1) + '-' + pad(d.getDate())
}
const today = new Date()

// ---------- bộ lọc: company + kỳ (mặc định = đầu năm → hôm nay, khớp default report) ----------
const companies = ref([])
const flt = reactive({
  company: '',
  from_date: today.getFullYear() + '-01-01',
  to_date: iso(today)
})

// preset kỳ nhanh: Năm nay / Quý này / Quý trước
const preset = ref('year')
function setRange(kind) {
  preset.value = kind
  const y = today.getFullYear()
  const cq = Math.ceil((today.getMonth() + 1) / 3)
  if (kind === 'year') {
    flt.from_date = y + '-01-01'
    flt.to_date = iso(today)
  } else if (kind === 'quarter') {
    flt.from_date = y + '-' + pad((cq - 1) * 3 + 1) + '-01'
    flt.to_date = iso(today)
  } else if (kind === 'prevQuarter') {
    const py = cq === 1 ? y - 1 : y
    const pq = cq === 1 ? 4 : cq - 1
    const endM = pq * 3
    flt.from_date = py + '-' + pad(endM - 2) + '-01'
    flt.to_date = py + '-' + pad(endM) + '-' + pad(new Date(py, endM, 0).getDate())
  }
  load()
}
function onDateChange() {
  preset.value = '' // sửa tay → bỏ đánh dấu preset
  load()
}

// ---------- ngưỡng đánh giá theo tên chỉ số (khớp cột "Tiêu chuẩn" của report) ----------
// dir: +1 = càng cao càng tốt, -1 = càng thấp càng tốt (để tô màu biến động +/-)
// eval(v) -> 'good' | 'warn' | 'bad' (ngưỡng chuẩn CSTC, ghi ở accounting_notes)
const RULES = {
  'Hệ số nợ': { dir: -1, eval: (v) => (v < 0 ? 'bad' : v <= 60 ? 'good' : v <= 70 ? 'warn' : 'bad') },
  'Hệ số vốn tự có (tự tài trợ)': { dir: 1, eval: (v) => (v >= 40 ? 'good' : v >= 30 ? 'warn' : 'bad') },
  'Hệ số nợ trên vốn chủ sở hữu': { dir: -1, eval: (v) => (v < 0 ? 'bad' : v <= 200 ? 'good' : v <= 300 ? 'warn' : 'bad') },
  'Hệ số nợ dài hạn trên tổng tài sản': { dir: -1, eval: (v) => (v < 0 ? 'warn' : v <= 50 ? 'good' : v <= 70 ? 'warn' : 'bad') },
  'Hệ số khả năng thanh toán hiện hành': { dir: 1, eval: (v) => (v >= 1.5 ? 'good' : v >= 1 ? 'warn' : 'bad') },
  'Hệ số khả năng thanh toán nhanh': { dir: 1, eval: (v) => (v >= 1 ? 'good' : v >= 0.5 ? 'warn' : 'bad') },
  'Tỷ suất sinh lời trên tài sản (ROA)': { dir: 1, eval: (v) => (v >= 5 ? 'good' : v >= 0 ? 'warn' : 'bad') },
  'Tỷ suất sinh lời trên vốn chủ (ROE)': { dir: 1, eval: (v) => (v >= 15 ? 'good' : v >= 0 ? 'warn' : 'bad') },
  'Tỷ suất sinh lời trên doanh thu (ROS)': { dir: 1, eval: (v) => (v >= 5 ? 'good' : v >= 0 ? 'warn' : 'bad') }
}
const STATUS = {
  good: { label: 'An toàn', cl: 'var(--success)', bg: 'var(--success-soft)' },
  warn: { label: 'Chú ý', cl: 'var(--warning)', bg: 'var(--warning-soft)' },
  bad: { label: 'Rủi ro', cl: 'var(--danger)', bg: 'var(--danger-soft)' },
  none: { label: 'Chưa có số', cl: 'var(--muted)', bg: 'var(--gray-soft)' }
}
function statusKey(item) {
  const r = RULES[item.name]
  if (!r || item.cur === null || item.cur === undefined) return 'none'
  return r.eval(Number(item.cur))
}
function badge(item) {
  return STATUS[statusKey(item)]
}

// ---------- gọi report thật ----------
const loading = ref(true)
const error = ref('')
const groups = ref([]) // [{name, items:[{name, uom, prev, cur, delta, benchmark}]}]
const asOf = ref('')

function stamp() {
  const d = new Date()
  asOf.value = pad(d.getDate()) + '/' + pad(d.getMonth() + 1) + '/' + d.getFullYear() + ' ' + pad(d.getHours()) + ':' + pad(d.getMinutes())
}

// rows report → nhóm chỉ số (dòng bold=1 là header nhóm, còn lại là chỉ số con)
function parseRows(rows) {
  const gs = []
  let g = null
  for (const r of rows || []) {
    if (r.bold) {
      g = { name: String(r.indicator || '').trim(), items: [] }
      gs.push(g)
      continue
    }
    if (!g) {
      g = { name: 'Chỉ số', items: [] }
      gs.push(g)
    }
    g.items.push({
      name: String(r.indicator || '').trim(),
      uom: r.uom || '',
      prev: r.prev === undefined ? null : r.prev,
      cur: r.cur === undefined ? null : r.cur,
      delta: r.delta === undefined ? null : r.delta,
      benchmark: r.benchmark || ''
    })
  }
  return gs
}

async function load() {
  if (!flt.company) {
    error.value = 'Chưa xác định được công ty làm việc'
    loading.value = false
    return
  }
  loading.value = true
  error.value = ''
  try {
    const filters = { company: flt.company, to_date: flt.to_date }
    if (flt.from_date) filters.from_date = flt.from_date // bỏ trống → report không tính kỳ trước
    const m = await runReport(REPORT_NAME, filters)
    groups.value = parseRows(m && m.result)
    stamp()
  } catch (e) {
    error.value = (e && e.message) || 'Không chạy được báo cáo chỉ số tài chính'
    groups.value = []
  }
  loading.value = false
}

onMounted(async () => {
  try {
    const cs = await getList('Company', {}, ['name'], 0)
    companies.value = (cs || []).map((c) => c.name)
  } catch (e) {
    /* lỗi hiện ở state error khi load() */
  }
  flt.company = await resolveCompany()
  if (flt.company && companies.value.length && !companies.value.includes(flt.company)) {
    flt.company = companies.value[0]
  }
  load()
})

// ---------- trình bày ----------
// tất cả chỉ số đều null → chưa có phát sinh sổ cái trong/đến kỳ → empty-state
const hasData = computed(() => groups.value.some((g) => g.items.some((it) => it.cur !== null && it.cur !== undefined)))

function fmtVal(v) {
  if (v === null || v === undefined || v === '') return '—'
  const n = Number(v)
  if (Number.isNaN(n)) return String(v)
  return n.toLocaleString('vi-VN', { minimumFractionDigits: 2, maximumFractionDigits: 2 })
}
function fmtDelta(v) {
  if (v === null || v === undefined || v === '') return ''
  const n = Number(v)
  if (Number.isNaN(n)) return String(v)
  return (n > 0 ? '+' : '') + n.toLocaleString('vi-VN', { minimumFractionDigits: 2, maximumFractionDigits: 2 })
}
// màu biến động: tăng/giảm là tốt hay xấu tùy chiều dir của từng chỉ số
function deltaColor(item) {
  if (item.delta === null || item.delta === undefined) return 'var(--faint)'
  const d = Number(item.delta)
  if (!d) return 'var(--muted)'
  const r = RULES[item.name]
  const better = (r ? r.dir : 1) * d > 0
  return better ? 'var(--success)' : 'var(--danger)'
}

// 4 chỉ số chính đưa lên card hero (tên rút gọn để card không tràn)
const HERO_DEFS = [
  { name: 'Hệ số khả năng thanh toán hiện hành', short: 'Thanh toán hiện hành' },
  { name: 'Hệ số nợ', short: 'Hệ số nợ' },
  { name: 'Tỷ suất sinh lời trên vốn chủ (ROE)', short: 'ROE — sinh lời trên vốn chủ' },
  { name: 'Tỷ suất sinh lời trên doanh thu (ROS)', short: 'ROS — sinh lời trên doanh thu' }
]
function findItem(name) {
  for (const g of groups.value) {
    const it = g.items.find((i) => i.name === name)
    if (it) return it
  }
  return null
}
const heroes = computed(() =>
  HERO_DEFS.map((h) => {
    const it = findItem(h.name)
    return it ? Object.assign({ short: h.short }, it) : null
  }).filter(Boolean)
)

// icon nhóm theo thứ tự report: A cơ cấu (cột), B thanh toán (giọt), C sinh lời (mũi tên)
const GROUP_ICONS = [
  'M4.5 16.5v-6M9.5 16.5v-12M14.5 16.5v-8.5M2.5 18.2h15',
  'M10 2.8s5.2 5.6 5.2 9a5.2 5.2 0 11-10.4 0c0-3.4 5.2-9 5.2-9z',
  'M3 15l4.5-4.5 3 3L17 7M13.2 7H17v3.8'
]

function openSourceReport() {
  // mở report gốc ở Trung tâm báo cáo (đã đăng ký code CSTC trong reportCatalog)
  router.push({ path: '/bao-cao', query: { bcSel: 'CSTC' } })
}
function goOpening() {
  router.push('/so-du-ban-dau')
}
function goCash() {
  router.push('/tien-mat')
}
</script>

<template>
  <div style="height:100%;overflow-y:auto">
    <div style="padding:18px 24px 60px;max-width:1240px;margin:0 auto">
      <!-- header -->
      <div style="display:flex;align-items:flex-start;gap:10px;flex-wrap:wrap">
        <div>
          <h2 style="margin:0;font-size:17px;font-weight:600;letter-spacing:-.01em">Phân tích tài chính</h2>
          <div style="font-size:12px;color:var(--muted);margin-top:3px">Bộ chỉ số tài chính cơ bản (CSTC) tính từ sổ cái — kỳ trước = khoảng liền trước cùng độ dài để so sánh</div>
        </div>
        <div style="flex:1"></div>
        <button class="btn-ghost" style="height:30px;padding:0 11px;border:1px solid var(--border);border-radius:7px;background:var(--surface);color:var(--muted);font-size:12px;font-weight:500;cursor:pointer;white-space:nowrap" @click="openSourceReport">Mở báo cáo nguồn (CSTC)</button>
      </div>

      <!-- filter bar: company + kỳ + preset -->
      <div style="display:flex;align-items:center;gap:8px;margin-top:13px;flex-wrap:wrap">
        <span style="display:flex;align-items:center;gap:6px;height:30px;padding:0 11px;border:1px solid var(--border);border-radius:7px;background:var(--surface);font-size:12px;color:var(--text)">
          <span style="color:var(--faint)">Công ty:</span>
          <select v-model="flt.company" @change="load" style="border:none;outline:none;background:transparent;color:var(--text);font-size:12px;font-family:inherit;max-width:220px;cursor:pointer">
            <option v-for="c in companies" :key="c" :value="c">{{ c }}</option>
          </select>
        </span>
        <span style="display:flex;align-items:center;gap:6px;height:30px;padding:0 11px;border:1px solid var(--border);border-radius:7px;background:var(--surface);font-size:12px;color:var(--text)">
          <span style="color:var(--faint)">Kỳ:</span>
          <input type="date" v-model="flt.from_date" @change="onDateChange" style="border:none;outline:none;background:transparent;color:var(--text);font-size:12px;font-family:inherit">
          →
          <input type="date" v-model="flt.to_date" @change="onDateChange" style="border:none;outline:none;background:transparent;color:var(--text);font-size:12px;font-family:inherit">
        </span>
        <button
          v-for="p in [['year', 'Năm nay'], ['quarter', 'Quý này'], ['prevQuarter', 'Quý trước']]"
          :key="p[0]"
          class="btn-ghost"
          :style="{
            color: preset === p[0] ? 'var(--primary)' : 'var(--muted)',
            borderColor: preset === p[0] ? 'var(--primary)' : 'var(--border)',
            background: preset === p[0] ? 'var(--primary-soft)' : 'var(--surface)',
            fontWeight: preset === p[0] ? 600 : 500
          }"
          style="height:30px;padding:0 11px;border:1px solid var(--border);border-radius:7px;font-size:12px;cursor:pointer;white-space:nowrap"
          @click="setRange(p[0])"
        >{{ p[1] }}</button>
        <div style="flex:1"></div>
        <span style="font-size:11.5px;color:var(--faint)">Số liệu tính đến {{ asOf || '—' }}</span>
        <button class="btn-ghost" style="height:30px;padding:0 11px;border:1px solid var(--border);border-radius:7px;background:var(--surface);color:var(--muted);font-size:12px;font-weight:500;cursor:pointer" @click="load">↻ Làm mới</button>
      </div>

      <!-- state loading -->
      <div v-if="loading" style="margin-top:14px;background:var(--surface);border:1px solid var(--border);border-radius:10px;box-shadow:var(--shadow);padding:44px 16px;text-align:center;color:var(--faint);font-size:12.5px">
        <span class="pt-spin" style="display:inline-block;width:14px;height:14px;border:2px solid var(--border2);border-top-color:var(--primary);border-radius:99px;vertical-align:-3px;margin-right:8px"></span>
        Đang tính bộ chỉ số tài chính…
      </div>

      <!-- state lỗi + thử lại -->
      <div v-else-if="error" style="margin-top:14px;background:var(--surface);border:1px solid var(--border);border-radius:10px;box-shadow:var(--shadow);padding:38px 16px;text-align:center">
        <div style="color:var(--danger);font-size:12.5px">{{ error }}</div>
        <button class="btn-ghost" style="margin-top:12px;height:30px;padding:0 14px;border:1px solid var(--border);border-radius:7px;background:var(--surface);color:var(--text);font-size:12.5px;font-weight:500;cursor:pointer" @click="load">Thử lại</button>
      </div>

      <!-- empty-state: chưa có phát sinh sổ cái nào để tính chỉ số -->
      <div v-else-if="!hasData" style="margin-top:14px;background:var(--surface);border:1px solid var(--border);border-radius:10px;box-shadow:var(--shadow);padding:46px 20px;text-align:center">
        <div style="width:52px;height:52px;border-radius:14px;background:var(--surface2);border:1px solid var(--border);display:grid;place-items:center;margin:0 auto 14px;color:var(--faint)">
          <svg viewBox="0 0 20 20" width="22" height="22" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"><path d="M3 15l4.5-4.5 3 3L17 7M13.2 7H17v3.8"></path></svg>
        </div>
        <div style="font-size:14.5px;font-weight:600">Chưa có số liệu để phân tích</div>
        <div style="font-size:12.5px;color:var(--muted);line-height:1.6;margin-top:6px;max-width:440px;margin-left:auto;margin-right:auto">Kỳ đã chọn chưa có phát sinh sổ cái (hoặc chưa nhập số dư ban đầu) nên các chỉ số chưa tính được. Nhập số dư ban đầu hoặc ghi sổ chứng từ rồi quay lại.</div>
        <div style="display:flex;gap:8px;justify-content:center;margin-top:16px">
          <button class="btn-primary" style="height:32px;padding:0 14px;border:none;border-radius:7px;background:var(--primary);color:#fff;font-size:12.5px;font-weight:600;cursor:pointer" @click="goOpening">Nhập số dư ban đầu</button>
          <button class="btn-ghost" style="height:32px;padding:0 14px;border:1px solid var(--border);border-radius:7px;background:var(--surface);color:var(--text);font-size:12.5px;font-weight:500;cursor:pointer" @click="goCash">Ghi sổ chứng từ</button>
        </div>
      </div>

      <!-- nội dung chính -->
      <template v-else>
        <!-- card chỉ số chính -->
        <div style="display:grid;grid-template-columns:repeat(auto-fit,minmax(230px,1fr));gap:12px;margin-top:14px">
          <div v-for="h in heroes" :key="h.name" style="background:var(--surface);border:1px solid var(--border);border-radius:10px;box-shadow:var(--shadow);padding:13px 15px">
            <div style="display:flex;align-items:center;gap:8px">
              <span style="font-size:11.5px;font-weight:600;color:var(--muted);overflow:hidden;text-overflow:ellipsis;white-space:nowrap">{{ h.short }}</span>
              <div style="flex:1"></div>
              <span :style="{ color: badge(h).cl, background: badge(h).bg }" style="font-size:10.5px;font-weight:600;border-radius:5px;padding:2px 7px;white-space:nowrap">{{ badge(h).label }}</span>
            </div>
            <div style="display:flex;align-items:baseline;gap:5px;margin-top:8px">
              <span style="font-size:22px;font-weight:700;letter-spacing:-.02em;font-variant-numeric:tabular-nums" :style="{ color: statusKey(h) === 'bad' ? 'var(--danger)' : 'var(--text)' }">{{ fmtVal(h.cur) }}</span>
              <span style="font-size:11.5px;color:var(--faint)">{{ h.uom }}</span>
            </div>
            <div style="font-size:11.5px;margin-top:5px;font-variant-numeric:tabular-nums" :style="{ color: deltaColor(h) }">
              <template v-if="h.delta !== null && h.delta !== undefined">{{ Number(h.delta) > 0 ? '▲' : Number(h.delta) < 0 ? '▼' : '•' }} {{ fmtDelta(h.delta) }} so với kỳ trước</template>
              <template v-else>Chưa có kỳ trước để so sánh</template>
            </div>
            <div style="font-size:11px;color:var(--faint);margin-top:4px">Tiêu chuẩn: {{ h.benchmark || '—' }}</div>
          </div>
        </div>

        <!-- bảng chi tiết theo nhóm -->
        <div v-for="(g, gi) in groups" :key="g.name" style="margin-top:14px;background:var(--surface);border:1px solid var(--border);border-radius:10px;box-shadow:var(--shadow);overflow:hidden">
          <div style="display:flex;align-items:center;gap:9px;padding:11px 16px;border-bottom:1px solid var(--border);background:var(--surface2)">
            <span style="width:26px;height:26px;border-radius:7px;background:var(--primary-soft);display:grid;place-items:center;color:var(--primary)">
              <svg viewBox="0 0 20 20" width="14" height="14" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"><path :d="GROUP_ICONS[gi % GROUP_ICONS.length]"></path></svg>
            </span>
            <span style="font-size:13px;font-weight:600">{{ g.name }}</span>
            <span style="font-size:11.5px;color:var(--faint)">{{ g.items.length }} chỉ số</span>
          </div>
          <div style="overflow-x:auto">
            <table style="width:100%;min-width:780px;border-collapse:separate;border-spacing:0;font-size:13px">
              <thead>
                <tr>
                  <th style="padding:7px 16px;text-align:left;font-size:11.5px;font-weight:600;color:var(--muted);border-bottom:1px solid var(--border);white-space:nowrap">Chỉ số</th>
                  <th style="padding:7px 12px;text-align:left;font-size:11.5px;font-weight:600;color:var(--muted);border-bottom:1px solid var(--border);white-space:nowrap">ĐVT</th>
                  <th style="padding:7px 12px;text-align:right;font-size:11.5px;font-weight:600;color:var(--muted);border-bottom:1px solid var(--border);white-space:nowrap">Kỳ trước</th>
                  <th style="padding:7px 12px;text-align:right;font-size:11.5px;font-weight:600;color:var(--muted);border-bottom:1px solid var(--border);white-space:nowrap">Kỳ này</th>
                  <th style="padding:7px 12px;text-align:right;font-size:11.5px;font-weight:600;color:var(--muted);border-bottom:1px solid var(--border);white-space:nowrap">+/-</th>
                  <th style="padding:7px 12px;text-align:left;font-size:11.5px;font-weight:600;color:var(--muted);border-bottom:1px solid var(--border);white-space:nowrap">Tiêu chuẩn</th>
                  <th style="padding:7px 16px;text-align:left;font-size:11.5px;font-weight:600;color:var(--muted);border-bottom:1px solid var(--border);white-space:nowrap">Đánh giá</th>
                </tr>
              </thead>
              <tbody>
                <tr v-for="it in g.items" :key="it.name" class="pt-row">
                  <td style="padding:9px 16px;border-bottom:1px solid var(--border);white-space:nowrap;max-width:340px;overflow:hidden;text-overflow:ellipsis">{{ it.name }}</td>
                  <td style="padding:9px 12px;border-bottom:1px solid var(--border);color:var(--muted);white-space:nowrap">{{ it.uom }}</td>
                  <td style="padding:9px 12px;border-bottom:1px solid var(--border);text-align:right;font-variant-numeric:tabular-nums;color:var(--muted)">{{ fmtVal(it.prev) }}</td>
                  <td style="padding:9px 12px;border-bottom:1px solid var(--border);text-align:right;font-variant-numeric:tabular-nums;font-weight:600" :style="{ color: statusKey(it) === 'bad' ? 'var(--danger)' : 'var(--text)' }">{{ fmtVal(it.cur) }}</td>
                  <td style="padding:9px 12px;border-bottom:1px solid var(--border);text-align:right;font-variant-numeric:tabular-nums" :style="{ color: deltaColor(it) }">{{ fmtDelta(it.delta) || '—' }}</td>
                  <td style="padding:9px 12px;border-bottom:1px solid var(--border);color:var(--muted);white-space:nowrap">{{ it.benchmark || '—' }}</td>
                  <td style="padding:9px 16px;border-bottom:1px solid var(--border)">
                    <span :style="{ color: badge(it).cl, background: badge(it).bg }" style="font-size:10.5px;font-weight:600;border-radius:5px;padding:2px 8px;white-space:nowrap">{{ badge(it).label }}</span>
                  </td>
                </tr>
              </tbody>
            </table>
          </div>
        </div>

        <!-- chú thích ngưỡng đánh giá -->
        <div style="font-size:11.5px;color:var(--faint);line-height:1.7;margin-top:12px">
          Ngưỡng đánh giá tham chiếu cột "Tiêu chuẩn" của báo cáo CSTC: thanh toán hiện hành &lt;1 rủi ro, 1–1,5 chú ý, ≥1,5 an toàn; thanh toán nhanh mốc 0,5 và 1; hệ số nợ an toàn ≤60%, rủi ro &gt;70%; vốn tự có an toàn ≥40%; nợ/VCSH an toàn ≤200%; ROA/ROS mốc 5%, ROE mốc 15% (&lt;0 = rủi ro). Ngưỡng chỉ mang tính tham khảo — cần xét thêm đặc thù ngành.
        </div>
      </template>
    </div>
  </div>
</template>

<style scoped>
.btn-ghost:hover { color: var(--text) !important; border-color: var(--border2) !important; }
.btn-primary:hover { background: var(--primary-h) !important; }
.pt-row:hover td { background: var(--surface2); }
.pt-spin { animation: ptspin .7s linear infinite; }
@keyframes ptspin { to { transform: rotate(360deg); } }
</style>
