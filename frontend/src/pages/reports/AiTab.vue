<script setup>
// AiTab — tab "Trợ lý AI" (port design dòng 1392-1418)
// WIRE THẬT: vn_accounting.api.dashboard.get_insights(company, from_date, to_date)
// — 3 nhận định rule-based từ số liệu GL thật theo kỳ đang chọn (không LLM).
// Ô hỏi đáp tự do bằng ngôn ngữ tự nhiên: backend CHƯA có endpoint → hiển thị
// trạng thái thật "Chưa kết nối" + input/nút disabled, không trả lời mẫu.
import { computed, onMounted, ref } from 'vue'
import { callMethod, getList } from '../../api.js'

const company = ref('')
const loading = ref(false)
const error = ref('')
const insights = ref([]) // [{title, text}] từ get_insights
const asOf = ref('')

function pad(n) { return String(n).padStart(2, '0') }
function iso(y, m, d) { return y + '-' + pad(m) + '-' + pad(d) }
function lastDay(y, m) { return new Date(y, m, 0).getDate() }
function stamp() {
  const d = new Date()
  asOf.value = `${pad(d.getDate())}/${pad(d.getMonth() + 1)}/${d.getFullYear()} ${pad(d.getHours())}:${pad(d.getMinutes())}`
}

// Kỳ phân tích — tính động theo hôm nay (giống tab Kết chuyển)
const kyOpts = computed(() => {
  const now = new Date()
  const y = now.getFullYear()
  const m = now.getMonth() + 1
  const pmY = m === 1 ? y - 1 : y
  const pm = m === 1 ? 12 : m - 1
  const cq = Math.ceil(m / 3)
  const pqY = cq === 1 ? y - 1 : y
  const pq = cq === 1 ? 4 : cq - 1
  const pqEndM = pq * 3
  return [
    { label: 'Tháng ' + pm + '/' + pmY, from: iso(pmY, pm, 1), to: iso(pmY, pm, lastDay(pmY, pm)) },
    { label: 'Quý ' + pq + '/' + pqY, from: iso(pqY, pqEndM - 2, 1), to: iso(pqY, pqEndM, lastDay(pqY, pqEndM)) },
    { label: '6 tháng đầu năm ' + y, from: iso(y, 1, 1), to: iso(y, 6, 30) },
    { label: 'Năm ' + y, from: iso(y, 1, 1), to: iso(y, 12, 31) }
  ]
})
const ky = ref('')

async function resolveCompany() {
  const cached = localStorage.getItem('toka-company')
  if (cached) return cached
  const rows = await getList('Company', {}, ['name'], 1)
  return (rows && rows[0] && rows[0].name) || ''
}

async function analyze() {
  if (loading.value) return
  loading.value = true
  error.value = ''
  try {
    if (!company.value) company.value = await resolveCompany()
    const opt = kyOpts.value.find((o) => o.label === ky.value) || kyOpts.value[1]
    const res = await callMethod('vn_accounting.api.dashboard.get_insights', {
      company: company.value,
      from_date: opt.from,
      to_date: opt.to
    })
    insights.value = Array.isArray(res) ? res : []
    stamp()
  } catch (e) {
    error.value = (e && e.message) || 'Không lấy được nhận định'
    insights.value = []
  } finally {
    loading.value = false
  }
}

function pickKy(label) {
  ky.value = label
  analyze()
}

onMounted(() => {
  ky.value = kyOpts.value[1].label // mặc định quý trước đã chốt
  analyze()
})
</script>

<template>
  <div style="flex:1;overflow:auto;padding:20px 24px">
    <div style="max-width:720px">
      <div style="border-radius:11px;padding:1px;background:var(--ai-grad)">
        <div style="background:var(--surface);border-radius:10px;padding:16px 18px">
          <div style="display:flex;align-items:center;gap:8px"><svg viewBox="0 0 20 20" width="15" height="15" fill="none" stroke="var(--locked)" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"><path d="M10 2.5l1.8 5.7 5.7 1.8-5.7 1.8L10 17.5l-1.8-5.7-5.7-1.8 5.7-1.8z"></path></svg><span style="font-size:13.5px;font-weight:600;background:var(--ai-grad);-webkit-background-clip:text;background-clip:text;color:transparent">Nhận định tự động từ số liệu thật</span></div>
          <!-- Hỏi đáp tự do: backend chưa có endpoint — trạng thái thật, disabled -->
          <div style="display:flex;gap:8px;margin-top:12px">
            <input disabled placeholder="Hỏi đáp tự do — chưa kết nối AI (giai đoạn sau)" style="flex:1;height:36px;border:1px solid var(--border);border-radius:8px;padding:0 12px;font-size:13px;font-family:inherit;background:var(--surface2);color:var(--faint);outline:none;cursor:not-allowed">
            <button disabled title="Chưa kết nối endpoint AI hỏi đáp tự do" style="height:36px;padding:0 15px;border:none;border-radius:8px;background:var(--locked);color:#fff;font-size:12.5px;font-weight:600;cursor:not-allowed;opacity:.5">Hỏi</button>
          </div>
          <!-- Kỳ phân tích (thật) — chip chọn kỳ, gọi get_insights ngay -->
          <div style="display:flex;align-items:center;gap:6px;margin-top:9px;flex-wrap:wrap">
            <span style="font-size:11.5px;color:var(--faint)">Kỳ phân tích:</span>
            <button
              v-for="o in kyOpts"
              :key="o.label"
              class="ai-chip"
              :style="ky === o.label ? { color: 'var(--locked)', borderColor: 'var(--locked)', fontWeight: 600 } : {}"
              style="height:24px;padding:0 10px;border:1px solid var(--border);border-radius:99px;background:var(--surface2);color:var(--muted);font-size:11.5px;cursor:pointer"
              @click="pickKy(o.label)"
            >{{ o.label }}</button>
          </div>
        </div>
      </div>

      <!-- state loading -->
      <div v-if="loading" style="margin-top:12px;background:var(--surface);border:1px solid var(--border);border-radius:10px;padding:22px 18px;box-shadow:var(--shadow);text-align:center;color:var(--faint);font-size:12.5px">
        <span class="ai-spin" style="display:inline-block;width:14px;height:14px;border:2px solid var(--border2);border-top-color:var(--locked);border-radius:99px;vertical-align:-3px;margin-right:8px"></span>
        Đang tổng hợp số liệu kỳ {{ ky }}…
      </div>

      <!-- state lỗi + thử lại -->
      <div v-else-if="error" style="margin-top:12px;background:var(--surface);border:1px solid var(--border);border-radius:10px;padding:22px 18px;box-shadow:var(--shadow);text-align:center">
        <div style="color:var(--danger);font-size:12.5px">{{ error }}</div>
        <button class="ai-retry" style="margin-top:12px;height:30px;padding:0 14px;border:1px solid var(--border);border-radius:7px;background:var(--surface);color:var(--text);font-size:12.5px;font-weight:500;cursor:pointer" @click="analyze">Thử lại</button>
      </div>

      <!-- nhận định thật (get_insights luôn trả 3 mục — kỳ trống thì text nói rõ điều đó) -->
      <div v-else-if="insights.length" style="margin-top:12px;background:var(--surface);border:1px solid var(--border);border-radius:10px;padding:15px 18px;box-shadow:var(--shadow);animation:popIn .16s ease">
        <div style="font-size:12px;color:var(--faint)">Nhận định cho kỳ: <i>{{ ky }}</i></div>
        <div v-for="(it, i) in insights" :key="i" :style="{ marginTop: i === 0 ? '10px' : '12px' }">
          <div style="font-size:12px;font-weight:600;color:var(--locked)">{{ it.title }}</div>
          <div style="font-size:13px;line-height:1.65;margin-top:3px;color:var(--text)">{{ it.text }}</div>
        </div>
        <div style="font-size:11.5px;color:var(--faint);margin-top:12px">Nguồn: Sổ cái (GL Entry) · nhận định rule-based từ số liệu thật, dữ liệu đến {{ asOf }} · AI chỉ đọc số liệu, không tự ghi sổ</div>
      </div>
    </div>
  </div>
</template>

<style scoped>
/* style-focus / style-hover từ design → :focus / :hover */
.ai-chip:hover { color: var(--locked) !important; border-color: var(--locked) !important; }
.ai-retry:hover { border-color: var(--border2); }
.ai-spin { animation: aispin .7s linear infinite; }
@keyframes aispin { to { transform: rotate(360deg); } }
</style>
