<script setup>
// CashFlowForecast — tab "Dự báo dòng tiền" dùng chung 2 phân hệ Tiền mặt + Tiền gửi
// (MISA CA + BA đều có tab này; số liệu company-wide, không tách theo TK).
// 100% server: api/cashflow.forecast(company, 90) →
//   3 card số dư (Tiền mặt 111 / Tiền gửi 112 / Tổng) + bảng bucket TUẦN
//   (Kỳ · Dự kiến thu · Dự kiến chi · Thuần · Số dư cuối) + bar đơn giản (div width %).
// 3 state: loading (skeleton) / error (thử lại) / dữ liệu. Không mock.
import { computed, onMounted, ref } from 'vue'
import { callMethod } from '../../api.js'
import { resolveCompany } from '../gl/glUtil.js'

// fmt — dấu chấm ngăn cách nghìn, số âm bọc ngoặc (cùng convention toàn app)
function fmt(n) {
  const v = Number(n) || 0
  const neg = v < 0
  const s = Math.round(Math.abs(v)).toString().replace(/\B(?=(\d{3})+(?!\d))/g, '.')
  return neg ? '(' + s + ')' : s
}
function toDMY(iso) {
  if (!iso) return ''
  const p = String(iso).slice(0, 10).split('-')
  return p.length === 3 ? p[2] + '/' + p[1] + '/' + p[0] : String(iso)
}

const company = ref('')
const loading = ref(true)
const error = ref('')
const data = ref(null) // { as_of, opening_cash, opening_bank, opening_total, buckets }

async function load() {
  loading.value = true
  error.value = ''
  try {
    if (!company.value) company.value = await resolveCompany()
    if (!company.value) throw new Error('Chưa xác định được công ty làm việc')
    data.value = await callMethod('vn_accounting.api.cashflow.forecast', {
      company: company.value,
      days: 90
    })
  } catch (e) {
    data.value = null
    error.value = e.message || 'Lỗi không xác định'
  }
  loading.value = false
}
onMounted(load)

const buckets = computed(() => (data.value && data.value.buckets) || [])
const totIn = computed(() => buckets.value.reduce((a, b) => a + (Number(b.inflow) || 0), 0))
const totOut = computed(() => buckets.value.reduce((a, b) => a + (Number(b.outflow) || 0), 0))

// bar đơn giản: width % theo max(thu, chi) của mọi bucket (tối thiểu 1 tránh chia 0)
const maxFlow = computed(() =>
  Math.max(1, ...buckets.value.map((b) => Math.max(Number(b.inflow) || 0, Number(b.outflow) || 0)))
)
function barW(v) {
  const n = Number(v) || 0
  return Math.min(100, Math.max(n > 0 ? 2 : 0, Math.round((n / maxFlow.value) * 100))) + '%'
}

const CARDS = [
  { key: 'opening_cash', label: 'Tiền mặt (TK 111)' },
  { key: 'opening_bank', label: 'Tiền gửi ngân hàng (TK 112)' },
  { key: 'opening_total', label: 'Tổng tiền hiện có' }
]
</script>

<template>
  <div style="padding:18px 24px 60px;max-width:1200px;margin:0 auto">
    <!-- header -->
    <div style="display:flex;align-items:center;gap:10px;flex-wrap:wrap">
      <div>
        <div style="font-size:15px;font-weight:600;letter-spacing:-.01em">Dự báo dòng tiền 90 ngày tới</div>
        <div style="font-size:12px;color:var(--faint);margin-top:2px">
          Thu dự kiến theo hạn thanh toán hóa đơn bán ra còn nợ · chi dự kiến theo hóa đơn mua vào còn nợ
          <template v-if="data"> · số liệu đến {{ toDMY(data.as_of) }}</template>
        </div>
      </div>
      <div style="flex:1"></div>
      <button class="cf-bd" @click="load" :disabled="loading" style="display:flex;align-items:center;gap:6px;height:30px;padding:0 12px;border:1px solid var(--border);border-radius:7px;background:var(--surface);color:var(--text);font-size:12.5px;font-weight:500;cursor:pointer;font-family:inherit">
        <svg viewBox="0 0 20 20" width="13" height="13" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"><path d="M16.5 10a6.5 6.5 0 11-1.9-4.6M16.5 2.5v3h-3"></path></svg>
        {{ loading ? 'Đang tải…' : 'Tải lại' }}
      </button>
    </div>

    <!-- loading: skeleton 3 card + bảng -->
    <template v-if="loading">
      <div style="display:grid;grid-template-columns:repeat(auto-fit,minmax(220px,1fr));gap:12px;margin-top:14px">
        <div v-for="i in 3" :key="'skc' + i" style="padding:14px 16px;background:var(--surface);border:1px solid var(--border);border-radius:10px">
          <div class="skel" style="width:130px;height:10px"></div>
          <div class="skel" style="width:100px;height:18px;margin-top:10px"></div>
        </div>
      </div>
      <div style="margin-top:12px;background:var(--surface);border:1px solid var(--border);border-radius:10px;padding:6px 16px">
        <div v-for="i in 6" :key="'skr' + i" style="display:flex;gap:16px;align-items:center;padding:11px 0;border-bottom:1px solid var(--border)">
          <div class="skel" style="width:90px;height:11px"></div>
          <div style="flex:1"></div>
          <div class="skel" style="width:74px;height:11px"></div>
          <div class="skel" style="width:74px;height:11px"></div>
          <div class="skel" style="width:74px;height:11px"></div>
        </div>
      </div>
    </template>

    <!-- error: thử lại -->
    <div v-else-if="error" style="margin-top:14px;padding:40px 16px;text-align:center;background:var(--surface);border:1px solid var(--border);border-radius:10px">
      <div style="width:44px;height:44px;border-radius:12px;background:var(--danger-soft);color:var(--danger);display:grid;place-items:center;margin:0 auto 10px"><svg viewBox="0 0 20 20" width="19" height="19" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"><path d="M10 7v4M10 13.8v.1M2.5 16.5L10 3l7.5 13.5z"></path></svg></div>
      <div style="font-size:12.5px;font-weight:600">Không tải được dự báo dòng tiền</div>
      <div style="font-size:12px;color:var(--faint);margin-top:3px;max-width:420px;margin-left:auto;margin-right:auto">{{ error }}</div>
      <button class="cf-prim" @click="load" style="margin-top:12px;height:30px;padding:0 14px;border:none;border-radius:7px;background:var(--primary);color:#fff;font-size:12px;font-weight:600;cursor:pointer;font-family:inherit">Thử lại</button>
    </div>

    <!-- dữ liệu -->
    <template v-else-if="data">
      <!-- 3 card số dư hiện tại -->
      <div style="display:grid;grid-template-columns:repeat(auto-fit,minmax(220px,1fr));gap:12px;margin-top:14px">
        <div
          v-for="c in CARDS"
          :key="c.key"
          style="padding:14px 16px;background:var(--surface);border:1px solid var(--border);border-radius:10px"
          :style="c.key === 'opening_total' ? 'border-color:var(--primary)' : ''"
        >
          <div style="font-size:11.5px;font-weight:600;color:var(--muted)">{{ c.label }}</div>
          <div style="font-size:19px;font-weight:700;margin-top:6px;font-variant-numeric:tabular-nums" :style="{ color: c.key === 'opening_total' ? 'var(--primary)' : Number(data[c.key]) < 0 ? 'var(--danger)' : 'var(--text)' }">{{ fmt(data[c.key]) }}</div>
          <div style="font-size:11px;color:var(--faint);margin-top:2px">Số dư sổ kế toán đến {{ toDMY(data.as_of) }}</div>
        </div>
      </div>

      <!-- bảng bucket tuần -->
      <div style="margin-top:12px;background:var(--surface);border:1px solid var(--border);border-radius:10px;overflow:hidden">
        <div style="overflow:auto">
          <table style="width:100%;min-width:860px;border-collapse:separate;border-spacing:0;font-size:13px">
            <thead>
              <tr>
                <th style="position:sticky;top:0;background:var(--surface2);padding:8px 14px;border-bottom:1px solid var(--border);text-align:left;font-size:11.5px;font-weight:600;color:var(--muted);white-space:nowrap">Kỳ</th>
                <th style="position:sticky;top:0;background:var(--surface2);padding:8px 14px;border-bottom:1px solid var(--border);text-align:right;font-size:11.5px;font-weight:600;color:var(--muted);white-space:nowrap">Dự kiến thu</th>
                <th style="position:sticky;top:0;background:var(--surface2);padding:8px 14px;border-bottom:1px solid var(--border);text-align:right;font-size:11.5px;font-weight:600;color:var(--muted);white-space:nowrap">Dự kiến chi</th>
                <th style="position:sticky;top:0;background:var(--surface2);padding:8px 14px;border-bottom:1px solid var(--border);text-align:right;font-size:11.5px;font-weight:600;color:var(--muted);white-space:nowrap">Thuần</th>
                <th style="position:sticky;top:0;background:var(--surface2);padding:8px 14px;border-bottom:1px solid var(--border);text-align:right;font-size:11.5px;font-weight:600;color:var(--muted);white-space:nowrap">Số dư cuối</th>
                <th style="position:sticky;top:0;background:var(--surface2);padding:8px 14px;border-bottom:1px solid var(--border);text-align:left;font-size:11.5px;font-weight:600;color:var(--muted);min-width:170px">Thu / Chi</th>
              </tr>
            </thead>
            <tbody>
              <tr v-if="!buckets.length">
                <td colspan="6" style="padding:30px 16px;text-align:center;color:var(--faint);font-size:12.5px">Chưa có dữ liệu dự báo.</td>
              </tr>
              <tr v-for="(b, i) in buckets" :key="i">
                <td style="padding:8px 14px;border-bottom:1px solid var(--border);white-space:nowrap">
                  <span style="font-weight:600;font-variant-numeric:tabular-nums" :style="{ color: !b.from_date ? 'var(--danger)' : !b.to_date ? 'var(--faint)' : 'var(--text)' }">{{ b.label }}</span>
                  <span v-if="!b.from_date" style="margin-left:6px;font-size:10.5px;font-weight:600;padding:1px 7px;border-radius:99px;background:var(--danger-soft);color:var(--danger)">đã quá hạn thanh toán</span>
                </td>
                <td style="padding:8px 14px;border-bottom:1px solid var(--border);text-align:right;font-variant-numeric:tabular-nums;color:var(--success);font-weight:500">{{ b.inflow ? fmt(b.inflow) : '' }}</td>
                <td style="padding:8px 14px;border-bottom:1px solid var(--border);text-align:right;font-variant-numeric:tabular-nums;font-weight:500">{{ b.outflow ? fmt(b.outflow) : '' }}</td>
                <td style="padding:8px 14px;border-bottom:1px solid var(--border);text-align:right;font-variant-numeric:tabular-nums;font-weight:600" :style="{ color: b.net > 0 ? 'var(--success)' : b.net < 0 ? 'var(--danger)' : 'var(--faint)' }">{{ b.net ? fmt(b.net) : '0' }}</td>
                <td style="padding:8px 14px;border-bottom:1px solid var(--border);text-align:right;font-variant-numeric:tabular-nums;font-weight:600" :style="{ color: b.closing < 0 ? 'var(--danger)' : 'var(--text)' }">{{ fmt(b.closing) }}</td>
                <td style="padding:8px 14px;border-bottom:1px solid var(--border)">
                  <div style="display:flex;flex-direction:column;gap:3px;min-width:150px">
                    <div style="height:5px;border-radius:99px;background:var(--surface2);overflow:hidden"><div :style="{ width: barW(b.inflow) }" style="height:100%;border-radius:99px;background:var(--success)"></div></div>
                    <div style="height:5px;border-radius:99px;background:var(--surface2);overflow:hidden"><div :style="{ width: barW(b.outflow) }" style="height:100%;border-radius:99px;background:var(--danger)"></div></div>
                  </div>
                </td>
              </tr>
            </tbody>
          </table>
        </div>
        <div style="display:flex;align-items:center;justify-content:space-between;gap:16px;padding:9px 16px;border-top:1px solid var(--border);background:var(--surface2);font-size:12.5px;flex-wrap:wrap">
          <span style="color:var(--faint)">Giả định thu / chi đúng hạn thanh toán (due date) của hóa đơn — quá hạn cần thu / trả ngay.</span>
          <span style="display:flex;gap:18px;font-variant-numeric:tabular-nums">
            <span style="color:var(--muted)">Tổng dự kiến thu: <b style="font-weight:600;color:var(--success)">{{ fmt(totIn) }}</b></span>
            <span style="color:var(--muted)">Tổng dự kiến chi: <b style="font-weight:600;color:var(--text)">{{ fmt(totOut) }}</b></span>
            <span style="color:var(--muted)">Thuần: <b style="font-weight:600;color:var(--primary)">{{ fmt(totIn - totOut) }}</b></span>
          </span>
        </div>
      </div>
    </template>
  </div>
</template>

<style scoped>
.cf-prim:hover{background:var(--primary-h)!important}
.cf-bd:hover{border-color:var(--border2)!important}
.skel{background:var(--surface2);border-radius:4px;animation:skelPulse 1.1s ease-in-out infinite}
@keyframes skelPulse{0%,100%{opacity:.55}50%{opacity:1}}
</style>
