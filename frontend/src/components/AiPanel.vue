<script setup>
// AiPanel — port pixel-faithful từ design (dòng 2596-2647). Mở từ topbar, không popup.
// Nhận định: vn_accounting.api.dashboard.get_insights (rule-based từ số THẬT theo
// company + kỳ). Ô lệnh: vn_accounting.api.ai.parse_voucher_command → bản nháp,
// confidence < 0.5 hiển thị cảnh báo thật. Không còn dữ liệu mẫu.
import { computed, ref, watch } from 'vue'
import { useRouter } from 'vue-router'
import { callMethod, useToast } from '../api'

const props = defineProps({ open: { type: Boolean, default: false } })
const emit = defineEmits(['close'])

const router = useRouter()
const { toast } = useToast()

// ---- Nhận định nhanh (số thật theo company + kỳ) ----
const notes = ref([])
const notesLoading = ref(false)
const notesError = ref('')
const notesAsOf = ref('')
const noCompany = ref(false)
const NOTE_COLORS = ['var(--primary)', 'var(--warning)', 'var(--success)']

function pad(n) {
  return String(n).padStart(2, '0')
}
function fmtDate(d) {
  return d.getFullYear() + '-' + pad(d.getMonth() + 1) + '-' + pad(d.getDate())
}
// Kỳ nhận định: tháng hiện hành (đầu tháng → hôm nay), kẹp trong năm tài chính đã chọn
function insightPeriod() {
  let fy = null
  try {
    fy = JSON.parse(localStorage.getItem('toka-fiscal-year') || 'null')
  } catch (e) {
    fy = null
  }
  let to = new Date()
  if (fy && fy.year_end_date) {
    const end = new Date(fy.year_end_date + 'T00:00:00')
    if (!isNaN(end.getTime()) && end < to) to = end
  }
  if (fy && fy.year_start_date) {
    const start = new Date(fy.year_start_date + 'T00:00:00')
    if (!isNaN(start.getTime()) && to < start) to = start
  }
  const from = new Date(to.getFullYear(), to.getMonth(), 1)
  return { from_date: fmtDate(from), to_date: fmtDate(to) }
}

async function loadInsights() {
  const company = localStorage.getItem('toka-company') || ''
  noCompany.value = !company
  if (!company) {
    notes.value = []
    return
  }
  notesLoading.value = true
  notesError.value = ''
  try {
    const period = insightPeriod()
    const rows = await callMethod('vn_accounting.api.dashboard.get_insights', {
      company,
      from_date: period.from_date,
      to_date: period.to_date
    })
    notes.value = (rows || []).map((r, i) => ({
      cl: NOTE_COLORS[i % NOTE_COLORS.length],
      title: r.title,
      txt: r.text
    }))
    const now = new Date()
    notesAsOf.value = pad(now.getHours()) + ':' + pad(now.getMinutes())
  } catch (e) {
    notes.value = []
    notesError.value = e.message || 'Không tải được nhận định'
  } finally {
    notesLoading.value = false
  }
}

watch(
  () => props.open,
  (v) => {
    if (v) loadInsights()
  }
)

// ---- Tạo chứng từ bằng câu lệnh (parse_voucher_command rule-based) ----
const q = ref('')
const draft = ref(null)
const parsing = ref(false)

// Câu lệnh ví dụ (gợi ý cách gõ — không phải số liệu hệ thống)
const chips = [
  'Chi 2,5 triệu mua VPP trả Á Châu bằng tiền mặt',
  'Thu 5 triệu hoàn tạm ứng của Nguyễn Văn Long'
]

const draftAmountLabel = computed(() => {
  if (!draft.value || draft.value.amount == null) return '—'
  return new Intl.NumberFormat('vi-VN').format(draft.value.amount)
})
const lowConfidence = computed(() => draft.value && (draft.value.confidence || 0) < 0.5)

async function makeDraft() {
  const query = q.value.trim()
  if (!query) {
    toast('Nhập câu lệnh hoặc chọn ví dụ bên dưới', 'warning')
    return
  }
  parsing.value = true
  draft.value = null
  try {
    const r = await callMethod('vn_accounting.api.ai.parse_voucher_command', { text: query })
    if (!r || (!r.voucher_kind && r.amount == null && !r.party_guess)) {
      toast('AI chưa hiểu câu lệnh — thử diễn đạt như ví dụ bên dưới', 'warning')
      return
    }
    draft.value = r
    if ((r.confidence || 0) < 0.5) {
      toast('AI không chắc chắn — kiểm tra kỹ bản nháp trước khi dùng', 'warning')
    } else {
      toast('AI đã tạo bản nháp — chờ bạn duyệt, không tự Cất', 'success')
    }
  } catch (e) {
    toast('Không phân tích được câu lệnh — ' + (e.message || 'lỗi kết nối'), 'danger')
  } finally {
    parsing.value = false
  }
}

function openForm() {
  const d = draft.value
  if (!d) return
  const query = { ai: '1' }
  if (d.voucher_kind) query.loai = d.voucher_kind === 'Phiếu thu' ? 'thu' : 'chi'
  if (d.amount != null) query.sotien = String(d.amount)
  if (d.party_guess) query.doituong = d.party_guess
  if (d.remark) query.diengiai = d.remark
  draft.value = null
  emit('close')
  router.push({ path: '/tien-mat/phieu', query })
  toast('Đã chuyển bản nháp sang form — kiểm tra rồi Cất', 'info')
}
function goAsk() {
  emit('close')
  router.push('/bao-cao')
}
</script>

<template>
  <div v-if="open" class="app-noprint" style="position:fixed;top:52px;right:0;bottom:0;width:396px;background:var(--surface);border-left:1px solid var(--border);box-shadow:var(--shadow-lg);z-index:95;display:flex;flex-direction:column;animation:popIn .16s ease">
    <div style="height:2.5px;background:var(--ai-grad);flex:none"></div>
    <div style="display:flex;align-items:center;gap:9px;padding:13px 16px;border-bottom:1px solid var(--border)">
      <svg viewBox="0 0 20 20" width="16" height="16" fill="none" stroke="var(--locked)" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"><path d="M10 2.5l1.8 5.7 5.7 1.8-5.7 1.8L10 17.5l-1.8-5.7-5.7-1.8 5.7-1.8zM16.5 2v3M18 3.5h-3"></path></svg>
      <span style="font-size:14px;font-weight:600;background:var(--ai-grad);-webkit-background-clip:text;background-clip:text;color:transparent">Trợ lý AI</span>
      <span style="font-size:10.5px;color:var(--faint);border:1px solid var(--border);border-radius:99px;padding:2px 8px">không tự bật popup</span>
      <div style="flex:1"></div>
      <button class="close-btn" title="Đóng (Esc)" @click="emit('close')"><svg viewBox="0 0 20 20" width="14" height="14" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round"><path d="M5 5l10 10M15 5L5 15"></path></svg></button>
    </div>
    <div style="flex:1;overflow-y:auto;padding:14px 16px">
      <div style="font-size:11px;font-weight:600;color:var(--faint);text-transform:uppercase;letter-spacing:.06em">Nhận định nhanh{{ notesAsOf && !notesLoading && !notesError ? ' — dữ liệu đến ' + notesAsOf : '' }}</div>
      <!-- Loading -->
      <div v-if="notesLoading" style="display:flex;flex-direction:column;gap:7px;margin-top:8px">
        <div v-for="i in 3" :key="i" style="height:44px;border:1px solid var(--border);border-radius:9px;background:var(--surface2);opacity:.55;animation:pulse 1.2s ease infinite"></div>
      </div>
      <!-- Error -->
      <div v-else-if="notesError" style="margin-top:8px;padding:12px;border:1px solid var(--border);border-radius:9px;background:var(--surface2);text-align:center">
        <div style="font-size:12px;color:var(--danger);line-height:1.5">Không tải được nhận định từ máy chủ</div>
        <button class="ai-retry" @click="loadInsights">Thử lại</button>
      </div>
      <!-- Chưa chọn công ty -->
      <div v-else-if="noCompany" style="margin-top:8px;padding:12px;border:1px solid var(--border);border-radius:9px;background:var(--surface2);font-size:12px;color:var(--muted);line-height:1.55;text-align:center">Chọn công ty ở thanh trên để xem nhận định theo số liệu thật.</div>
      <!-- Empty -->
      <div v-else-if="!notes.length" style="margin-top:8px;padding:12px;border:1px solid var(--border);border-radius:9px;background:var(--surface2);font-size:12px;color:var(--muted);line-height:1.55;text-align:center">Chưa có nhận định cho kỳ này — nhập chứng từ phát sinh để hệ thống phân tích.</div>
      <!-- Data -->
      <div v-else style="display:flex;flex-direction:column;gap:7px;margin-top:8px">
        <div v-for="(n, i) in notes" :key="i" style="display:flex;gap:8px;padding:9px 11px;border:1px solid var(--border);border-radius:9px;background:var(--surface2)">
          <span :style="{ width: '7px', height: '7px', borderRadius: '99px', background: n.cl, flex: 'none', marginTop: '5px' }"></span>
          <span style="font-size:12px;color:var(--muted);line-height:1.55">{{ n.txt }}</span>
        </div>
      </div>
      <div style="display:flex;align-items:center;gap:8px;margin:16px 0 8px"><div style="flex:1;height:1px;background:var(--border)"></div><span style="font-size:11px;font-weight:600;color:var(--faint);text-transform:uppercase;letter-spacing:.06em">Tạo chứng từ bằng câu lệnh</span><div style="flex:1;height:1px;background:var(--border)"></div></div>
      <div style="display:flex;gap:6px">
        <input v-model="q" class="ai-input" placeholder="VD: Chi 2,5 triệu mua VPP trả Á Châu bằng tiền mặt" :disabled="parsing" @keydown.enter="makeDraft">
        <button class="ai-submit" :disabled="parsing" @click="makeDraft">{{ parsing ? 'Đang phân tích…' : 'Tạo nháp' }}</button>
      </div>
      <div style="display:flex;gap:6px;margin-top:8px;flex-wrap:wrap">
        <button v-for="c in chips" :key="c" class="ai-chip" @click="q = c">{{ c }}</button>
      </div>
      <div v-if="draft" style="margin-top:14px;border:1.5px solid var(--locked);border-radius:11px;overflow:hidden;animation:popIn .15s ease">
        <div style="display:flex;align-items:center;gap:7px;padding:8px 13px;background:var(--locked-soft)">
          <svg viewBox="0 0 20 20" width="13" height="13" fill="none" stroke="var(--locked)" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"><path d="M12.8 3.7l3.5 3.5L7 16.5l-4.3.8.8-4.3zM11.3 5.2l3.5 3.5"></path></svg>
          <span style="font-size:11px;font-weight:700;color:var(--locked);letter-spacing:.05em">BẢN NHÁP AI — CHỜ BẠN DUYỆT</span>
        </div>
        <div style="padding:12px 13px;display:grid;grid-template-columns:96px 1fr;gap:7px 10px;font-size:12.5px">
          <span style="color:var(--faint)">Chứng từ</span><span style="font-weight:600">{{ draft.voucher_kind || 'Chưa xác định (thu/chi?)' }}</span>
          <span style="color:var(--faint)">Đối tượng</span><span>{{ draft.party_guess || '—' }}</span>
          <span style="color:var(--faint)">Diễn giải</span><span>{{ draft.remark || '—' }}</span>
          <span style="color:var(--faint)">Số tiền</span><span style="font-weight:600;font-size:15px;font-variant-numeric:tabular-nums">{{ draftAmountLabel }}</span>
        </div>
        <div v-if="lowConfidence" style="display:flex;gap:7px;align-items:flex-start;margin:0 13px 10px;padding:8px 10px;border:1px solid var(--warning);border-radius:8px;background:var(--surface2)">
          <svg viewBox="0 0 20 20" width="13" height="13" style="flex:none;margin-top:1px" fill="none" stroke="var(--warning)" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"><path d="M10 7v4M10 13.8v.1M2.5 16.5L10 3l7.5 13.5z"></path></svg>
          <span style="font-size:11.5px;color:var(--muted);line-height:1.5">Độ tin cậy thấp — AI chưa chắc về câu lệnh này, hãy kiểm tra kỹ từng trường trước khi Cất.</span>
        </div>
        <div style="display:flex;gap:8px;padding:0 13px 12px">
          <button class="ai-open-form" @click="openForm">Mở form để duyệt →</button>
          <button class="ai-discard" @click="draft = null">Bỏ nháp</button>
        </div>
      </div>
    </div>
    <div style="padding:10px 16px;border-top:1px solid var(--border);font-size:11px;color:var(--faint);line-height:1.5">AI chỉ tạo <b style="font-weight:600">bản nháp</b> và gợi ý — mọi thao tác Cất / Ghi sổ đều do bạn xác nhận. Hỏi số liệu tại <span style="color:var(--primary);cursor:pointer;font-weight:600" @click="goAsk">Báo cáo → Trợ lý AI</span>.</div>
  </div>
</template>

<style scoped>
.close-btn{display:grid;place-items:center;width:28px;height:28px;border:none;border-radius:7px;background:transparent;color:var(--faint);cursor:pointer;font-family:inherit}
.close-btn:hover{background:var(--gray-soft);color:var(--text)}
.ai-input{flex:1;min-width:0;height:36px;border:1px solid var(--border);border-radius:9px;padding:0 11px;font-size:12.5px;font-family:inherit;background:var(--surface);color:var(--text);outline:none}
.ai-input:focus{border-color:var(--locked);box-shadow:0 0 0 3px var(--locked-soft)}
.ai-input:disabled{opacity:.6}
.ai-submit{height:36px;padding:0 13px;flex:none;border:none;border-radius:9px;background:var(--locked);color:#fff;font-size:12.5px;font-weight:600;cursor:pointer;font-family:inherit}
.ai-submit:hover{opacity:.92}
.ai-submit:disabled{opacity:.55;cursor:default}
.ai-chip{padding:4px 10px;border:1px solid var(--border);border-radius:99px;background:var(--surface2);color:var(--muted);font-size:11px;cursor:pointer;text-align:left;font-family:inherit}
.ai-chip:hover{color:var(--locked);border-color:var(--locked)}
.ai-open-form{flex:1;height:32px;border:none;border-radius:7px;background:var(--primary);color:#fff;font-size:12.5px;font-weight:600;cursor:pointer;font-family:inherit}
.ai-open-form:hover{background:var(--primary-h)}
.ai-discard{height:32px;padding:0 12px;border:1px solid var(--border);border-radius:7px;background:var(--surface);color:var(--muted);font-size:12.5px;cursor:pointer;font-family:inherit}
.ai-discard:hover{color:var(--text)}
.ai-retry{margin-top:8px;height:26px;padding:0 12px;border:1px solid var(--border);border-radius:6px;background:var(--surface);color:var(--text);font-size:12px;font-weight:500;cursor:pointer;font-family:inherit}
.ai-retry:hover{background:var(--surface2)}
@keyframes pulse{0%,100%{opacity:.4}50%{opacity:.7}}
</style>
