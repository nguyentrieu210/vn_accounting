<script setup>
// ScheduleTab — tab "Lịch gửi định kỳ" (port design dòng 1367-1390)
// WIRE THẬT: getList Auto Email Report (Frappe core) — scheduler gửi báo cáo qua email.
// "Lần gửi kế tiếp" suy ra từ frequency/day_of_week thật (scheduler chạy trong đêm).
import { onMounted, ref } from 'vue'
import { getList } from '../../api.js'

const loading = ref(true)
const error = ref('')
const rows = ref([])

const DOW = { Monday: 1, Tuesday: 2, Wednesday: 3, Thursday: 4, Friday: 5, Saturday: 6, Sunday: 0 }
const DOW_VN = { Monday: 'thứ 2', Tuesday: 'thứ 3', Wednesday: 'thứ 4', Thursday: 'thứ 5', Friday: 'thứ 6', Saturday: 'thứ 7', Sunday: 'chủ nhật' }

function pad(n) { return String(n).padStart(2, '0') }
function dmy(d) { return pad(d.getDate()) + '/' + pad(d.getMonth() + 1) + '/' + d.getFullYear() }

function freqLabel(r) {
  if (r.frequency === 'Daily') return 'Hàng ngày'
  if (r.frequency === 'Weekdays') return 'Ngày làm việc (T2–T6)'
  if (r.frequency === 'Weekly') return 'Hàng tuần · ' + (DOW_VN[r.day_of_week] || 'thứ 2')
  if (r.frequency === 'Monthly') return 'Hàng tháng · ngày 01'
  return r.frequency || '—'
}

// Ngày gửi kế tiếp suy từ chu kỳ thật (Auto Email Report gửi theo scheduler trong đêm)
function nextSend(r) {
  if (!r.enabled) return 'Đang tắt'
  const now = new Date()
  const d = new Date(now.getFullYear(), now.getMonth(), now.getDate())
  if (r.frequency === 'Daily') { d.setDate(d.getDate() + 1); return dmy(d) }
  if (r.frequency === 'Weekdays') {
    d.setDate(d.getDate() + 1)
    while (d.getDay() === 0 || d.getDay() === 6) d.setDate(d.getDate() + 1)
    return dmy(d)
  }
  if (r.frequency === 'Weekly') {
    const target = DOW[r.day_of_week] !== undefined ? DOW[r.day_of_week] : 1
    d.setDate(d.getDate() + 1)
    while (d.getDay() !== target) d.setDate(d.getDate() + 1)
    return dmy(d)
  }
  if (r.frequency === 'Monthly') return dmy(new Date(now.getFullYear(), now.getMonth() + 1, 1))
  return '—'
}

async function load() {
  loading.value = true
  error.value = ''
  try {
    rows.value =
      (await getList(
        'Auto Email Report',
        {},
        ['name', 'report', 'frequency', 'day_of_week', 'email_to', 'enabled'],
        50
      )) || []
  } catch (e) {
    error.value = (e && e.message) || 'Không tải được danh sách lịch gửi'
    rows.value = []
  } finally {
    loading.value = false
  }
}
onMounted(load)
</script>

<template>
  <div style="flex:1;overflow:auto;padding:20px 24px">
    <div style="max-width:860px">
      <!-- state loading -->
      <div v-if="loading" style="background:var(--surface);border:1px solid var(--border);border-radius:10px;box-shadow:var(--shadow);padding:36px 16px;text-align:center;color:var(--faint);font-size:12.5px">
        <span class="sched-spin" style="display:inline-block;width:14px;height:14px;border:2px solid var(--border2);border-top-color:var(--primary);border-radius:99px;vertical-align:-3px;margin-right:8px"></span>
        Đang tải lịch gửi định kỳ…
      </div>

      <!-- state lỗi + thử lại -->
      <div v-else-if="error" style="background:var(--surface);border:1px solid var(--border);border-radius:10px;box-shadow:var(--shadow);padding:32px 16px;text-align:center">
        <div style="color:var(--danger);font-size:12.5px">{{ error }}</div>
        <button class="sched-btn" style="margin-top:12px;height:30px;padding:0 14px;border:1px solid var(--border);border-radius:7px;background:var(--surface);color:var(--text);font-size:12.5px;font-weight:500;cursor:pointer" @click="load">Thử lại</button>
      </div>

      <!-- empty state + CTA -->
      <div v-else-if="!rows.length" style="border:1.5px dashed var(--border2);border-radius:12px;padding:44px 20px;text-align:center">
        <div style="width:46px;height:46px;border-radius:12px;background:var(--primary-soft);color:var(--primary);display:grid;place-items:center;margin:0 auto 12px"><svg viewBox="0 0 20 20" width="20" height="20" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"><path d="M3 5.5h14v9H3zM3 6l7 5 7-5"></path></svg></div>
        <div style="font-size:13.5px;font-weight:600">Chưa có lịch gửi báo cáo định kỳ</div>
        <div style="font-size:12.5px;color:var(--muted);margin-top:4px">Tạo Auto Email Report để hệ thống tự gửi báo cáo qua email theo chu kỳ.</div>
        <a href="/app/auto-email-report/new" target="_blank" rel="noopener" class="sched-cta" style="display:inline-block;margin-top:14px;height:32px;line-height:32px;padding:0 15px;border-radius:8px;background:var(--primary);color:#fff;font-size:12.5px;font-weight:600;text-decoration:none">Tạo lịch gửi (Auto Email Report)</a>
      </div>

      <!-- bảng thật -->
      <div v-else style="background:var(--surface);border:1px solid var(--border);border-radius:10px;box-shadow:var(--shadow);overflow:hidden">
        <table style="width:100%;border-collapse:separate;border-spacing:0;font-size:12.5px">
          <thead><tr>
            <th style="padding:7px 16px;background:var(--surface2);border-bottom:1px solid var(--border);text-align:left;font-size:11.5px;font-weight:600;color:var(--muted)">Báo cáo</th>
            <th style="padding:7px 12px;background:var(--surface2);border-bottom:1px solid var(--border);text-align:left;font-size:11.5px;font-weight:600;color:var(--muted)">Chu kỳ gửi</th>
            <th style="padding:7px 12px;background:var(--surface2);border-bottom:1px solid var(--border);text-align:left;font-size:11.5px;font-weight:600;color:var(--muted)">Người nhận</th>
            <th style="padding:7px 16px;background:var(--surface2);border-bottom:1px solid var(--border);text-align:left;font-size:11.5px;font-weight:600;color:var(--muted)">Lần gửi kế tiếp</th>
          </tr></thead>
          <tbody>
            <tr v-for="r in rows" :key="r.name" :style="{ opacity: r.enabled ? 1 : 0.55 }">
              <td style="padding:9px 16px;border-bottom:1px solid var(--border);font-weight:500">{{ r.report }}</td>
              <td style="padding:9px 12px;border-bottom:1px solid var(--border);color:var(--muted)">{{ freqLabel(r) }}</td>
              <td style="padding:9px 12px;border-bottom:1px solid var(--border);color:var(--muted);max-width:260px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap">{{ r.email_to || '—' }}</td>
              <td style="padding:9px 16px;border-bottom:1px solid var(--border);font-variant-numeric:tabular-nums">{{ nextSend(r) }}</td>
            </tr>
          </tbody>
        </table>
      </div>
    </div>
  </div>
</template>

<style scoped>
.sched-spin { animation: schedspin .7s linear infinite; }
@keyframes schedspin { to { transform: rotate(360deg); } }
.sched-btn:hover { border-color: var(--border2); }
.sched-cta:hover { background: var(--primary-h); }
</style>
